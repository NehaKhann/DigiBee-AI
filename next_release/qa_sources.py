"""Synthetic provider adapters. Installed only by fixture_app in its isolated process."""
from contextvars import ContextVar
import time
import research

SCENARIOS=("Normal discovery","Partial results","Duplicates and exclusions","Apify unavailable",
           "Firecrawl unavailable","All discovery sources unavailable","Missing contacts",
           "Insufficient evidence","AI generation failure","Provider budget exhausted",
           "Partial results and fallback unavailable","Two-business walkthrough")
current=ContextVar("fixture_campaign",default=None)

class SimulatedOutage(ValueError):
    pass

class Session:
    def __init__(self,c,rid):
        self.cfg=c
        self.number=rid
        self.case=c.get("qa_scenario",SCENARIOS[0])
        self.trace=[]
        self.records={}
        current.set(self)

    def source(self,provider):
        c=self.cfg
        n=c["limit"]
        counts=dict(provider=provider,received=0,accepted=0,invalid=0,excluded=0,duplicates=0,
                    outcome="Fallback" if self.trace else "Primary")
        self.trace.append(counts)
        time.sleep(.9 if self.case==SCENARIOS[-1] else .12)
        if self.case==SCENARIOS[5] or self.case==SCENARIOS[3] and provider=="Apify" or self.case==SCENARIOS[10] and len(self.trace)>1:
            counts["outcome"]+=" unavailable"
            raise SimulatedOutage(provider+" unavailable in this scenario")
        if self.case==SCENARIOS[9] and provider=="Apify":
            counts["outcome"]+=" blocked by budget"
            raise SimulatedOutage("Simulated Apify budget exhausted")
        size=max(1,n//2) if self.case in (SCENARIOS[1],SCENARIOS[10]) else n
        demo=self.case==SCENARIOS[-1]
        if demo:
            size=min(2,n)
        if self.case==SCENARIOS[2]:
            size=max(1,n-2)
        rows=[]
        for i in range(size):
            slug=f"qa-{self.number}-{i+1}"
            name=f"Sample {('Cedar','Maple','Iris','Jade','Lotus')[i%5]} {c['category']} {self.number}-{i+1}"
            if demo and self.number==1:
                name=("Sample Orchard","Sample Willow")[i]
                slug=("orchard","willow")[i]
            web="https://"+slug+".example"
            row=dict(name=name,source="https://directory.example/"+slug,website=web,provider=provider,
                     location=c["city"]+", "+c["country"],address=f"{i+1} Example Square, "+c["city"],
                     email="",phone="",attribution="Simulated listing · local QA only")
            rows.append(row)
            self.records[web]=(row,i)
        if demo or self.case==SCENARIOS[2]:
            rows.append(rows[0].copy())
        if self.case==SCENARIOS[2]:
            rows.extend([dict(rows[0],name="Permanently closed"),dict(rows[0],name="")])
        counts["received"]=len(rows)
        return rows

    def finish(self,raw,leads,stats):
        accepted={id(x) for x in leads}
        for counts in self.trace:
            candidates=[r for r in raw if r.get("provider")==counts["provider"]]
            counts["accepted"]=sum(id(r) in accepted for r in candidates)
            counts["invalid"]=sum(not r.get("name","").strip() or not r.get("source") for r in candidates)
            counts["excluded"]=counts["received"]-len(candidates)+sum(not research.relevant(r,self.cfg) for r in candidates)-counts["invalid"]
            counts["duplicates"]=max(0,counts["received"]-sum(counts[k] for k in ("accepted","invalid","excluded")))
        stats["sources"]=self.trace

def maps(*args,**kw):
    return current.get().source("OpenStreetMap")

def guide(*args,**kw):
    return current.get().source("Wikivoyage")

def apify(db,c,log):
    return current.get().source("Apify")

def available(*args):
    if current.get() and current.get().case==SCENARIOS[9]:
        raise ValueError("Simulated Firecrawl budget exhausted")

def enhanced(db,url,business,offers):
    if current.get().case==SCENARIOS[4]:
        raise SimulatedOutage("Simulated Firecrawl unavailable")
    return ({},business+" "+current.get().cfg["city"],[])

def audit(url,offers,research=True,business=""):
    session=current.get()
    row,i=session.records[url]
    demo=session.case==SCENARIOS[-1] and session.number==1
    time.sleep(.58 if demo else .05)
    facts=["No text H1"] if session.case==SCENARIOS[7] else ["The sample website explicitly requests help with "+offers[0]+"."]
    info={}
    if session.case!=SCENARIOS[6]:
        info.update(email="info@"+url.split("//")[1],phone=("+12025550123","+12025550146")[i] if demo else f"+120255501{(session.number*7+i)%100:02d}")
    return dict(score=20,audit="Checked",findings=" | ".join(facts),final_url=url,remote_allowed=True,
        evidence={offers[0]:facts},points={facts[0]:15 if session.case==SCENARIOS[7] else 30},
        _records=[(info,business+" "+row["address"]+" "+row["location"],[])])

def write(c,x,ch):
    if c.get("qa_scenario")==SCENARIOS[8]:
        return "","Simulated AI generation failure"
    if c.get("qa_scenario")==SCENARIOS[-1]:
        time.sleep(.35)
    text=x["name"]+", is your request for "+c["offers"][0]+" support still current? "+c["company"]+" can share a suggestion for review."
    return (("Subject: A clearer introduction for "+x["name"]+"\n\n" if ch=="Email" else "")+text,"Gemini · review required")
