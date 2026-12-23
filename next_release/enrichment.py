"""Conservative public contact and commercial signals from a matched business site."""
import json
import re
from urllib.parse import urljoin,unquote,urlsplit

from bs4 import BeautifulSoup
from contacts import contacts
from research import norm,domain,shared,FIELDS
from public_data import fetch,Unavailable
from locations import distance_km


def wikidata(rows,log):
    """Resolve only linked establishments. Brand-level records are unsuitable."""
    # Three exact-name lookups at most. Never accept a namesake without a coordinate match.
    searches=0
    for row in rows:
        if searches>=3:
            break
        if row.get("website") or row.get("wikidata") or not row.get("coordinates"):
            continue
        searches+=1
        try:
            results=fetch("https://www.wikidata.org/w/api.php",dict(action="wbsearchentities",
                          search=row["name"],language="en",limit=4,format="json"),"search",log,attempts=1)
            exact=[r["id"] for r in results["search"] if norm(r.get("label"))==norm(row["name"])]
            if len(exact)==1:
                row["wikidata"]=exact[0]
        except (Unavailable,ValueError,KeyError,TypeError,AttributeError):
            continue
    ids=list(dict.fromkeys(x["wikidata"] for x in rows if re.fullmatch(r"Q[0-9]+",x.get("wikidata",""))))[:30]
    if not ids:
        return
    log("Checking linked business records…",f"Wikidata batch of {len(ids)}")
    try:
        records=fetch("https://www.wikidata.org/w/api.php",dict(action="wbgetentities",ids="|".join(ids),
                      props="claims|labels",languages="en",format="json"),"entities",log)["entities"]
    except Unavailable:
        return
    for row in rows:
        try:
            entity=records[row["wikidata"]]
            if norm(entity["labels"]["en"]["value"])!=norm(row["name"]):
                continue
            lat,lon=map(float,row["coordinates"].split(","))
            def values(prop):
                return [v["mainsnak"]["datavalue"]["value"] for v in entity["claims"].get(prop,[])
                        if v["rank"]!="deprecated" and "P582" not in v.get("qualifiers",{}) and "datavalue" in v["mainsnak"]]
            if not any(distance_km(dict(latitude=lat,longitude=lon),p["longitude"],p["latitude"])<.4 for p in values("P625")):
                continue
            src="https://www.wikidata.org/wiki/"+row["wikidata"]
            row["sources"]={k:row["source"] for k in FIELDS if row.get(k)}
            row["corroboration"]=src
            for prop,key in (("P856","website"),("P1329","phone"),("P968","email")):
                candidates=values(prop)
                if row.get(key) or len(candidates)!=1:
                    continue
                value=candidates[0].removeprefix("mailto:")
                if key=="email" and not ROLE_EMAIL.fullmatch(value):
                    continue
                if key=="website" and not value.startswith(("https://","http://")):
                    continue
                row[key]=value
                row["sources"][key]=src
        except (KeyError,TypeError,ValueError,AttributeError):
            continue

ROLE_EMAIL=re.compile(r"\b(?:info|hello|sales|contact|office|enquiries|inquiries|bookings?|reservations?|marketing|support|admin|events|general|business|team|management|reception|orders?|enquiry|welcome|service)@[\w.-]+\.[a-z]{2,}\b",re.I)


def parse(page,url,business=None):
    details=contacts(page)
    roles=[]
    orgs=[]
    for script in page.select('script[type="application/ld+json"]'):
        try:
            data=json.loads(script.get_text())
        except (ValueError,RecursionError):
            continue
        nodes=data if isinstance(data,list) else [data]
        for node in nodes[:100]:
            if not isinstance(node,dict):
                continue
            if isinstance(node.get("@graph"),list):
                for n in node["@graph"][:100]:
                    if isinstance(n,dict):
                        orgs.append(n)
            orgs.append(node)
    for node in orgs:
        if not business or norm(node.get("name","") if isinstance(node.get("name"),str) else "")!=norm(business):
            continue
        for field in ("founder","employee"):
            members=node.get(field,[])
            for member in members if isinstance(members,list) else [members]:
                if not isinstance(member,dict) or not isinstance(member.get("name"),str):
                    continue
                role=member.get("jobTitle") or ("Founder" if field=="founder" else "")
                if isinstance(role,str) and re.search(r"owner|founder|chief|director|manager|\bCEO\b|\bCTO\b|\bCMO\b",role,re.I):
                    roles.append(f"{role[:60]} · {member['name'][:85]}")
        size=node.get("numberOfEmployees")
        if isinstance(size,dict):
            size=size.get("value")
        if str(size).isdigit() and 0<int(size)<10000000:
            details["employees"]=int(size)
    if roles:
        details["roles"]=list(dict.fromkeys(roles))[:5]
    for tag in page(["script","style","template","noscript"]):
        tag.decompose()
    text=page.get_text(" ",strip=True)
    emails=" ".join(unquote(a["href"][7:]).split("?")[0] for a in page.select('a[href^="mailto:"]'))
    match=ROLE_EMAIL.search(emails+" "+text)
    if match:
        details["email"]=match[0]
    signals={}
    request=re.search(r"\b(?:request for proposals? for|seeking (?:a |an )?(?:supplier|agency|partner) for) ([\w &-]{3,65})",text,re.I)
    if request:
        signals["Supplier requests"]=f'Public request: “{request[0]}”. Confirm the closing date.'
    for kind,pattern in (("Hiring",r"\b(?:we are hiring|we.re hiring|now hiring|join our growing team)\b"),
                         ("Expansion",r"\b(?:we are expanding|our new (?:location|branch|store) opens|opening our (?:second|third|new) (?:location|branch|store))\b")):
        found=re.search(pattern,text,re.I)
        if found:
            signals[kind]=f'Public page says “{found[0]}”. Confirm timing and relevance.'
    details["signals"]=signals
    pages=[]
    for anchor in page.select("a[href]"):
        dest=urljoin(url,anchor["href"]).split("#")[0]
        if domain(dest) in ("instagram.com","facebook.com","linkedin.com","youtube.com","tiktok.com") and dest.startswith("https://"):
            public=dest.split("?")[0]
            if urlsplit(public).path.strip("/") and len(details.get("social_links",[]))<8:
                details.setdefault("social_links",[]).append(public)
        if domain(dest)!=domain(url) or urlsplit(dest).scheme!="https" or dest.rstrip("/")==url.rstrip("/"):
            continue
        if not urlsplit(dest).query and re.search(r"contact|about|our-team|leadership|service|product|book|order|news|career|appointment|reservation|menu|kontak|tentang|hubungi|perkhidmatan|produk|tempah|berita|kontakt|servicio|contacto|予約|联系|服务|产品|关于",urlsplit(dest).path+" "+anchor.get_text(" ",strip=True),re.I):
            pages.append(dest)
    return details,text,sorted(set(pages),key=lambda u:("contact" not in u.lower(),"about" not in u.lower(),len(u),u))[:5]


def identity(row,text,details):
    from site_match import match
    return match(row,text,details)


def merge(row,details,url):
    for key,value in details.items():
        if key=="published_workflows":
            for offer,item,n in value:
                info=row.setdefault("observed_workflows",{}).setdefault(item,dict(offers=[],source=url,points=n))
                if offer not in info["offers"]:
                    info["offers"].append(offer)
        elif key=="social_links":
            row[key]=list(dict.fromkeys(row.get(key,[])+value))[:8]
        elif key=="signals":
            for kind,quote in value.items():
                row["signals"][kind]=quote
                row["sources"][kind]=url
        elif value and row["verification"].get(key)!="Business site":
            row[key]=value
            row["sources"][key]=url
            row["verification"][key]="Business site"


def enrich(row,checked,secondary,depth=2):
    url=checked.get("final_url","")
    records=checked.pop("_records",[])
    if not records or not domain(url) or shared(domain(url)) or domain(url)!=domain(row["website"]):
        return
    details,text,extra=records[0]
    evidence=[(details,url)]
    match=identity(row,text,details)
    if len(records)>1:
        additional,more,links=records[1]
        match=match or identity(row,more,additional)
        evidence.append((additional,url))
        extra=list(dict.fromkeys(extra+links))
    for target in extra[:max(0,depth-1)]:
        try:
            result=secondary(target)
            dest=result.get("final_url","")
            if domain(dest)==domain(url) and result.get("_records"):
                for other,more,_ in result["_records"]:
                    text+=" "+more
                    match=match or identity(row,text,other)
                    evidence.append((other,dest))
        except Exception:
            pass
    if match:
        row["identity_verified"]=True
        row["sources"]["identity"]=evidence[-1][1]
        row["verification"]["website"]="Business site"
        row["checked_pages"]=list(dict.fromkeys(source for _,source in evidence))
        for details,source in evidence:
            merge(row,details,source)
        for item,info in row.get("observed_workflows",{}).items():
            for offer in info["offers"]:
                findings=checked.setdefault("evidence",{}).setdefault(offer,[])
                if item not in findings:
                    findings.append(item)
            checked.setdefault("points",{})[item]=info["points"]
    else:
        row["verification"]["website"]="Identity unconfirmed"
