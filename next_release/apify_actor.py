"""Free-plan gate and execution of a single pinned, owner-controlled Actor."""
import hashlib
from datetime import datetime,timezone
import json
import math
import os
from pathlib import Path
import re
import time
from threading import Lock
import requests
import discovery
from dotenv import load_dotenv

load_dotenv()
ROOT=Path(__file__).parent
PIN=ROOT/".apify-private.json"
NAME="digibee-osm-discovery"
LOCK=Lock()


def require(condition,message="Free usage could not be confirmed"):
    if not condition:
        raise ValueError(message)


def api(path,body=None,**params):
    require(os.getenv("APIFY_FREE_ONLY")=="true" and os.getenv("APIFY_TOKEN"))
    try:
        r=requests.request("GET" if body is None else "POST","https://api.apify.com/v2/"+path,
            headers={"Authorization":"Bearer "+os.environ["APIFY_TOKEN"]},params=params,
            json=body,timeout=(6,40),allow_redirects=False)
        require(r.status_code in (200,201),f"Apify HTTP {r.status_code}")
        result=r.json()
        return result if isinstance(result,list) or path.endswith("/records/INPUT") else result["data"]
    except (requests.RequestException,KeyError,TypeError):
        raise ValueError("Apify request unavailable") from None


def preflight(db=None):
    user=api("users/me")
    plan=user["plan"]
    require(plan["id"]=="FREE" and plan["monthlyBasePriceUsd"]==0,"Free plan required")
    limits=api("users/me/limits")
    included=plan["monthlyUsageCreditsUsd"]
    cap=limits["limits"]["maxMonthlyUsageUsd"]
    used=limits["current"]["monthlyUsageUsd"]
    budget=float(os.getenv("APIFY_MONTHLY_BUDGET_USD","1"))
    if db is not None and 0<cap<=included<=5 and 0<=used and math.isfinite(used):
        with db:
            db.execute("INSERT OR REPLACE INTO apify_balance VALUES(1,?,?,?,CURRENT_TIMESTAMP)",(used,included,cap))
    require(0<cap<=included<=5 and 0<=used and math.isfinite(budget) and used+.10<=min(budget,cap,1),
            "Free usage reserve unavailable")
    return user["id"]


def files():
    return [dict(name=name,format="TEXT",content=(ROOT/"actor"/name).read_text(encoding="utf8"))
            for name in ("Dockerfile","main.py")]


def digest():
    return hashlib.sha256(json.dumps(files(),sort_keys=True).encode()).hexdigest()


def ident(value):
    require(isinstance(value,str) and re.fullmatch(r"[A-Za-z0-9_-]{1,80}",value),"Invalid provider identifier")
    return value


def verify(actor,owner):
    require(actor["userId"]==owner and actor["name"]==NAME and actor["isPublic"] is False
            and actor.get("actorPermissionLevel")=="LIMITED_PERMISSIONS"
            and not actor.get("pricingInfos") and not actor.get("pricingInfo"),"Actor not approved")


def pin():
    data=json.loads(PIN.read_text(encoding="utf8"))
    require(data["source"]==digest() and re.fullmatch(r"\d+\.\d+\.\d+",data["number"]),"Unapproved build")
    ident(data["actor"])
    ident(data["build"])
    return data


def approved(db=None):
    require(PIN.is_file(),"Private Actor setup required")
    data=pin()
    actor=api("actors/"+data["actor"])
    verify(actor,preflight(db))
    require(actor["id"]==data["actor"])
    build=actor["taggedBuilds"]["latest"]
    require(build["buildId"]==data["build"] and build["buildNumber"]==data["number"],"Build changed")
    return data


def install(update=False):
    require(PIN.exists()==update,"Check the local build pin before setup")
    owner=preflight()
    number="0.2" if update else "0.1"
    version=dict(versionNumber=number,sourceType="SOURCE_FILES",sourceFiles=files(),buildTag="latest")
    if update:
        old=json.loads(PIN.read_text(encoding="utf8"))
        actor=api("actors/"+ident(old["actor"]))
        verify(actor,owner)
        require(actor["taggedBuilds"]["latest"]["buildId"]==old["build"])
        api("actors/"+ident(actor["id"])+"/versions",version)
    else:
        actor=api("actors",dict(name=NAME,isPublic=False,actorPermissionLevel="LIMITED_PERMISSIONS",
                  versions=[version],defaultRunOptions=dict(build="latest",memoryMbytes=256,timeoutSecs=60)))
    verify(actor,owner)
    aid=ident(actor["id"])
    require(preflight()==owner)
    build=api("actors/"+aid+"/builds",{},version=number,tag="latest",waitForFinish=25)
    for _ in range(5):
        if build["status"] not in ("READY","RUNNING"):
            break
        build=api("actor-builds/"+ident(build["id"]),waitForFinish=20)
    require(build["status"]=="SUCCEEDED" and build["actId"]==aid,"Private build not ready")
    PIN.write_text(json.dumps(dict(actor=aid,build=ident(build["id"]),number=build["buildNumber"],source=digest())),encoding="utf8")


def recent(cfg,payload):
    for prev in api("actors/"+cfg["actor"]+"/runs",limit=4,desc="true")["items"]:
        if prev["status"]!="SUCCEEDED" or prev["actId"]!=cfg["actor"] or prev["buildId"]!=cfg["build"]:
            continue
        age=datetime.now(timezone.utc)-datetime.fromisoformat(prev["startedAt"].replace("Z","+00:00"))
        if not 0<=age.total_seconds()<=86400:
            continue
        inputs=api("key-value-stores/"+ident(prev["defaultKeyValueStoreId"])+"/records/INPUT")
        if all(inputs.get(k)==(list(v) if isinstance(v,tuple) else v) for k,v in payload.items() if k!="occasionalFallback"):
            return prev
    raise ValueError("No matching recent discovery")


def launch(db,c,log):
    category=c["category"].lower().replace(" ","_")
    if category.endswith("s") and category[:-1] in discovery.TAGS:
        category=category[:-1]
    require(category in discovery.TAGS and 1<=c["limit"]<=20,"Category unavailable")
    place=discovery.resolve(c["country"],c["city"],log,c.get("geo"))
    p=place["properties"]
    require(p["osm_type"]=="R" and not p.get("point_only") and p["countrycode"]==c["country"])
    bounds=discovery.bounds(place)
    require(all(map(math.isfinite,bounds)) and bounds[0]<bounds[2] and bounds[1]<bounds[3])
    payload=dict(bounds=list(bounds),relation=int(p["osm_id"]),category=category,limit=c["limit"])
    with LOCK:
        cfg=approved(db)
        if c.get("recent_only"):
            run=recent(cfg,payload)
            log("Using recent search results.","Apify matched input · "+run["startedAt"])
        else:
            run=execute(db,c,log,p,payload,cfg)
        dataset=ident(run["defaultDatasetId"])
        items=api("datasets/"+dataset+"/items",limit=100,clean="true",format="json")
    return normalize(items,c,place,category,log,run.get("startedAt"))


def execute(db,c,log,p,payload,cfg):
        if p.get("type")=="city":
            with db:
                db.execute("BEGIN IMMEDIATE")
                if not db.execute("SELECT 1 FROM usage_log WHERE provider='Apify Photon' AND day=date('now')").fetchone():
                    db.execute("INSERT INTO usage_log VALUES('Apify Photon',date('now'))")
                    payload.update(occasionalFallback=True,city=p["name"],country=c["country"],extent=p["extent"])
        log("Searching approved OpenStreetMap listings…","Private Apify Actor")
        run=api("actors/"+cfg["actor"]+"/runs",payload,build=cfg["number"],memory=256,timeout=60,
                maxItems=100,waitForFinish=20)
        rid=ident(run["id"])
        for _ in range(3):
            if run["status"] not in ("RUNNING","READY"):
                break
            time.sleep(1)
            run=api("actor-runs/"+rid,waitForFinish=20)
        if run["status"] in ("FAILED","TIMED-OUT") and c.get("reuse_discovery") and run["id"]==rid and run["buildId"]==cfg["build"]:
            run=recent(cfg,payload)
            rid=run["id"]
            log("Using recent search results.","Apify matched input · "+run["startedAt"])
        require(run["status"]=="SUCCEEDED" and run["id"]==rid and run["actId"]==cfg["actor"]
                and run["buildId"]==cfg["build"],"Run did not complete")
        return run


def normalize(items,c,place,category,log,started=None):
    log("Importing business listings…",f"{len(items)} returned from Apify")
    if any(item.get("via")=="Photon" for item in items):
        log("Checking another business index…","Apify · Photon fallback")
    rows=[]
    for item in items:
        row=discovery.osm_row(item,c["city"],c["country"],category,place)
        if row:
            row.update(provider="Apify")
            if started:
                row["listing_run_started"]=started
            if item.get("via")=="Photon":
                row["attribution"]+=" · Photon"
            rows.append(row)
    return rows


if __name__=="__main__":
    try:
        install()
        approved()
        print("Private build verified")
    except Exception as e:
        print("Setup stopped",type(e).__name__,str(e) if isinstance(e,(ValueError,KeyError)) else "")
        raise SystemExit(1)
