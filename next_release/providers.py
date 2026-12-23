"""Optional, gated discovery and website research."""
import apify_actor
import json,hashlib,site_match
import firecrawl_client
import os
import re
import time
from datetime import datetime,timezone
from threading import Lock
import requests
from dotenv import load_dotenv
import company
import research
from contacts import whatsapp_link
from enrichment import ROLE_EMAIL

load_dotenv()
LOCK=Lock()
KEYS={"Apify":"APIFY_TOKEN","Firecrawl":"FIRECRAWL_API_KEY","Gemini":"GEMINI_API_KEY"}
LAST={}


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def configured(name):
    return bool(os.getenv(KEYS[name])) and os.getenv(name.upper()+"_FREE_ONLY")=="true"


def apify_enabled(db,config):
    return company.load(db,config["company"]).get("Apify")


def firecrawl_enabled(prefs):
    return prefs.get("Firecrawl") and configured("Firecrawl")


def used(db,name):
    return db.execute("select count(*) from usage_log where provider=? and day=?",(name,now()[:10])).fetchone()[0]


def reserve(db,name):
    if not configured(name):
        raise ValueError("Provider unavailable")
    budget=min(100,max(0,int(os.getenv(name.upper()+"_DAILY_LIMIT","10"))))
    with LOCK:
        wait=6-(time.monotonic()-LAST.get(name,0))
        if wait>6:
            raise ValueError("Provider cooling down")
        if wait>0:
            time.sleep(wait)
        LAST[name]=time.monotonic()
        with db:
            db.execute("BEGIN IMMEDIATE")
            if used(db,name)>=budget:
                raise ValueError("Daily limit reached")
            db.execute("insert into usage_log values(?,?)",(name,now()[:10]))


def call(db,name,test=False,site=None):
    if name=="Firecrawl":
        return firecrawl_client.call(db,test=test,site=site)
    if name!="Apify":
        raise ValueError("Unknown provider")
    reserve(db,name)
    if name=="Apify" and test:
        if not dataset() and apify_actor.PIN.is_file():
            apify_actor.approved(db)
        else:
            apify_actor.preflight(db)
        return []
    headers={"Authorization":"Bearer "+os.environ[KEYS[name]]}
    opts=dict(timeout=25,allow_redirects=False,headers=headers)
    if name=="Apify":
        url="https://api.apify.com/v2/datasets/"+apify_actor.ident(os.environ["APIFY_DATASET_ID"])+"/items"
        response=requests.get(url,params=dict(limit=1 if test else 500,clean="true",fields="title,name,website,address,city,state,countryCode,categoryName,phone,email,whatsapp,url,totalScore,reviewsCount,operatingStatus"),**opts)
    if response.status_code!=200:
        if response.status_code==429:
            LAST[name]=time.monotonic()+60
        raise ValueError("Provider did not return a usable result")
    return response.json()


def dataset():
    value=os.getenv("APIFY_DATASET_ID","").strip()
    return value if value and not value.lower().startswith("your_") else ""


def listings(db,c,log=lambda *_:None):
    if not dataset():
        reserve(db,"Apify")
        rows=apify_actor.launch(db,c,log)
        for row in rows:
            row["discovered_at"]=now()
        return rows
    result=[]
    for data in call(db,"Apify"):
        if not isinstance(data,dict):
            continue
        get=lambda k:str(data.get(k) or "").strip()
        name=get("title") or get("name")
        geo=c.get("geo") or {}
        area=geo.get("name") or c["city"].split(",")[0]
        if (not name or get("countryCode").upper()!=c["country"] or
            research.norm(area)!=research.norm(get("state" if geo.get("kind")=="region" else "city")) or
            research.norm(c["category"]).rstrip("s")!=research.norm(get("categoryName")).rstrip("s")
            or not company.valid(get("url"))):
            continue
        if c.get("keywords") and c["keywords"].casefold() not in (name+" "+get("categoryName")).casefold():
            continue
        result.append(dict(name=name,source=get("url"),website=get("website") if company.valid(get("website")) else "",
            location=c["city"]+", "+c["country"],address=get("address"),coordinates="",
            email=get("email") if ROLE_EMAIL.fullmatch(get("email")) else "",
            phone=get("phone") if re.fullmatch(r"\+?[\d ().-]{7,28}",get("phone")) else "",
            whatsapp_link=whatsapp_link(get("whatsapp")),listing_category=get("categoryName"),
            rating=data.get("totalScore"),reviews=data.get("reviewsCount"),operating_status=get("operatingStatus"),
            attribution="Apify · approved business dataset",provider="Apify",discovered_at=now()))
    return result


def permitted(url):
    allowed={v.strip().lower() for v in os.getenv("FIRECRAWL_ALLOWED_DOMAINS","").split(",") if v.strip()}
    return (not allowed or research.domain(url) in allowed) and company.valid(url) and url.startswith("https://") and not research.shared(research.domain(url))


def candidate(db,row,log=lambda *_:None):
    """Suggest a domain only. A search result never supplies contacts or scoring evidence."""
    name=row["name"].strip()
    if len(site_match.core(name))<3:
        return ""
    address=row.get("address","")[:80]
    query=f'"{name[:100]}" {row["location"][:100]} {address} official website'
    fp=hashlib.sha256(json.dumps([query,row.get("category"),site_match.telephone(row.get("phone"))]).encode()).hexdigest()
    cached=db.execute("SELECT urls FROM site_search_cache WHERE fingerprint=? AND expires>unixepoch()",(fp,)).fetchone()
    if cached:
        log("Search cached.","Firecrawl")
        urls=json.loads(cached[0])
    else:
        data=firecrawl_client.call(db,query=query)["data"]
        urls=site_match.rank(row,data.get("web",[])[:5])
        with db:
            db.execute("DELETE FROM site_search_cache WHERE expires<=unixepoch()")
            db.execute("INSERT OR REPLACE INTO site_search_cache VALUES(?,?,unixepoch()+?)",(fp,json.dumps(urls),604800 if urls else 1800))
    return next((url for url in urls if permitted(url)),"")


def enhanced(db,url,business,offers):
    from audit import inspect_html
    if not permitted(url):
        return None
    data=call(db,"Firecrawl",site=url)["data"]
    meta=data.get("metadata",{})
    if (meta.get("statusCode",200)!=200 or meta.get("url",url).rstrip("/")!=url.rstrip("/")
            or len(data["html"])>2000000):
        return None
    parsed=inspect_html(data["html"],url,offers,True,business)
    record=parsed["_records"][0]
    # Only positive observations. Rendered HTML omissions are not technical issues.
    record[0]["published_workflows"]=[
        (offer,item,parsed["points"][item]) for offer,items in parsed["evidence"].items()
        for item in items if item.startswith(("The page directs visitors","The page mentions a form download"))]
    record[0].pop("roles",None)
    return record
