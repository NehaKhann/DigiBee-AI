"""Basic HTML and instant business search only. No billing, paid lanes or retries."""
from contextvars import ContextVar
from contextlib import contextmanager
import hashlib

CURRENT_RUN=ContextVar("research_campaign",default=None)
EVENT=ContextVar("research_event",default=None)


def event(message):
    if EVENT.get():
        EVENT.get()(message,"Firecrawl")

@contextmanager
def attributed(run,diagnostic=None):
    token=CURRENT_RUN.set(run)
    callback=EVENT.set(diagnostic)
    try:
        yield
    finally:
        EVENT.reset(callback)
        CURRENT_RUN.reset(token)

import os
import time
from datetime import datetime,timezone
from threading import Lock
import requests
from dotenv import load_dotenv

load_dotenv()
LOCK=Lock()
CACHE={}
LAST=0
PAUSE=0
BASE="https://api.firecrawl.dev/v2/"


def enabled():
    return bool(os.getenv("FIRECRAWL_API_KEY")) and os.getenv("FIRECRAWL_FREE_ONLY")=="true"


def limits(db=None):
    if db is not None:
        row=db.execute("SELECT daily,cycle FROM research_budget WHERE slot=1").fetchone()
        if row:
            return tuple(row)
    try:
        pair=tuple(max(0,min(int(os.getenv("FIRECRAWL_"+key,str(n))),cap))
                   for key,n,cap in [("DAILY_LIMIT",10,50),("CYCLE_LIMIT",50,500)])
        return pair
    except ValueError:
        return 0,0


def set_limits(db,daily,cycle):
    if not (0<=daily<=50 and daily<=cycle<=500):
        raise ValueError("Choose up to 50 daily and 500 per cycle. Daily cannot exceed the cycle total.")
    with db:
        db.execute("INSERT OR REPLACE INTO research_budget VALUES(1,?,?)",(daily,cycle))


def snapshot(db):
    row=db.execute("SELECT * FROM firecrawl_balance WHERE slot=1").fetchone()
    return dict(row) if row else {}


def usage(db):
    daily,monthly=limits(db)
    info=snapshot(db)
    start=info.get("start","0000-00-00")
    if info and datetime.now(timezone.utc)>=datetime.fromisoformat(info["end"].replace("Z","+00:00")):
        start=info["end"]
    used,cycle=db.execute("""SELECT COALESCE(SUM(day=date('now')),0),
        COALESCE(SUM(day>=?),0) FROM usage_log WHERE provider='Firecrawl'""",
        (start[:10],)).fetchone()
    return used,daily,cycle,monthly


def available(db,cost):
    u,d,c,m=usage(db)
    if not enabled() or u+cost>d or c+cost>m:
        raise ValueError("Free research budget reached")


def request(endpoint,body=None):
    global LAST,PAUSE
    if time.monotonic()<PAUSE:
        raise ValueError("Provider cooling down")
    time.sleep(max(0,3.2-(time.monotonic()-LAST)))
    LAST=time.monotonic()
    try:
        res=requests.request("POST" if body else "GET",BASE+endpoint,
            headers={"Authorization":"Bearer "+os.environ["FIRECRAWL_API_KEY"]},
            json=body,allow_redirects=False,timeout=(6,35))
        if res.status_code in (401,402,403,429):
            PAUSE=time.monotonic()+max(60,int(res.headers.get("Retry-After","60")) if res.headers.get("Retry-After","").isdigit() else 60)
        if res.status_code!=200:
            raise ValueError("Firecrawl unavailable")
        response=res.json()
        if response.get("success") is not True:
            raise ValueError("No results")
        return response
    except (requests.RequestException,KeyError,TypeError,AttributeError):
        raise ValueError("Firecrawl unavailable") from None


def balance(db,cost):
    data=request("team/credit-usage")["data"]
    plan,left=data["planCredits"],data["remainingCredits"]
    start,end=data["billingPeriodStart"],data["billingPeriodEnd"]
    now=datetime.now(timezone.utc)
    if not (type(plan) is int and 0<plan<=1000 and type(left) is int and left>=0
            and datetime.fromisoformat(start.replace("Z","+00:00"))<=now<datetime.fromisoformat(end.replace("Z","+00:00"))):
        raise ValueError("Free allowance unconfirmed")
    previous=snapshot(db)
    floor=max(0,left-plan,previous.get("reserve",0) if previous.get("start")==start else 0)
    with db:
        db.execute("INSERT OR REPLACE INTO firecrawl_balance VALUES(1,?,?,?,?,?,?)",
                   (plan,left,start,end,floor,now.isoformat(timespec="seconds")))
    if left-floor<cost:
        raise ValueError("Free allowance exhausted")
    return data


def call(db,test=False,site=None,query=None):
    cost=2 if query else 1
    if not enabled():
        raise ValueError("Free account required")
    key=(hashlib.sha256(os.environ["FIRECRAWL_API_KEY"].encode()).digest(),site,query)
    with LOCK:
        if not test and key in CACHE and time.monotonic()-CACHE[key][0]<1800:
            event("Cached provider response.")
            return CACHE[key][1]
        available(db,cost)
        info=balance(db,0 if test else cost)
        if test:
            return dict(success=True,data=info)
        with db:
            db.execute("BEGIN IMMEDIATE")
            available(db,cost)
            db.executemany("INSERT INTO usage_log VALUES('Firecrawl',date('now'))",[()]*cost)
        event("Search live." if query else "Website live.")
        if query:
            result=request("search",dict(query=query,limit=5,sources=["web"]))
        else:
            result=request("scrape",dict(url=site,formats=["html"],onlyMainContent=False,
                      proxy="basic",maxAge=3600000,timeout=25000))
        data=result.get("data",{})
        if isinstance(data,dict):
            actual=result.get("creditsUsed",data.get("creditsUsed",data.get("metadata",{}).get("creditsUsed")))
            if type(actual) is int and actual>=0:
                with db:
                    db.execute("INSERT INTO firecrawl_receipts(kind,credits) VALUES(?,?)",("search" if query else "scrape",actual))
                    if CURRENT_RUN.get() is not None:
                        db.execute("INSERT INTO campaign_receipts(run,kind,credits) VALUES(?,?,?)",
                                   (CURRENT_RUN.get(),"search" if query else "scrape",actual))
                    if actual>cost:
                        db.executemany("INSERT INTO usage_log VALUES('Firecrawl',date('now'))",[()]*min(actual-cost,1000))
        if len(CACHE)>=24:
            CACHE.pop(next(iter(CACHE)))
        CACHE[key]=(time.monotonic(),result)
        return result
