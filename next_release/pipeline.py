import copy
import json
import time
import threading
import enrichment
import research
import services
import storage
import providers
import site_match

CACHE={}
LOCK=threading.Lock()


def check(db,c,x,audit,diagnostic,refresh=False):
    prefs=providers.company.load(db,c.get("company",""))
    use_remote=bool(providers.firecrawl_enabled(prefs) and c.get("remote_research",True))
    remote_pages=[]
    def can_research(cost):
        nonlocal use_remote
        if not use_remote:
            return False
        try:
            providers.firecrawl_client.available(db,cost)
            return True
        except ValueError:
            diagnostic("Continuing locally within the research budget.","Firecrawl credit cap")
            if cost==1:
                use_remote=False
            return False
    original_site=x.get("website","")
    if not site_match.usable(original_site):
        known=site_match.known(db,x)
        if known:
            x["website"]=known
            diagnostic("Using recent search results.","Previously confirmed site · identity recheck")
    if not site_match.usable(x.get("website","")) and c.get("find_sites",False) and use_remote:
        try:
            diagnostic("Looking for an official website.","Firecrawl search")
            possible=providers.candidate(db,x,diagnostic)
            if possible and not db.execute("SELECT 1 FROM leads WHERE identity<>? AND lower(json_extract(data,'$.website'))=lower(?) LIMIT 1",
                                            (x["source"],possible)).fetchone():
                x["website"]=possible
        except ValueError as exc:
            diagnostic("Continuing locally within the research budget." if "budget" in str(exc) or "exhausted" in str(exc) else "Using local website research.",type(exc).__name__)
        except Exception as exc:
            diagnostic("Using local website research.",type(exc).__name__)
    profile=dict(company=c.get("company",""),services=c.get("services",""),disabled=prefs["disabled"])
    other=[v for v in services.options(profile) if v not in c["offers"] and services.checks(v)!=["review"]]
    def local(url,main):
        key=(url,x["name"],x.get("source"),x.get("location"),x.get("address"),x.get("phone"),c.get("sample_request"),c.get("qa_scenario"),tuple(c["offers"]),tuple(other) if main else ())
        if url and not refresh:
            with LOCK:
                when,prior=CACHE.get(key,(0,None))
                if prior and time.monotonic()-when<1800:
                    diagnostic("Using recent search results.","Website cache")
                    return copy.deepcopy(prior)
        result=audit(url,c["offers"],research=(other if main and other else True),business=x["name"])
        if result.get("audit") in ("HTTP 502 or non-HTML","HTTP 503 or non-HTML","HTTP 504 or non-HTML","Network, TLS or parsing failure"):
            diagnostic("Trying again in 3 seconds…","Website retry")
            time.sleep(3)
            result=audit(url,c["offers"],research=(other if main and other else True),business=x["name"])
        if result.get("_records"):
            with LOCK:
                if len(CACHE)>=60:
                    CACHE.pop(next(iter(CACHE)))
                CACHE[key]=(time.monotonic(),copy.deepcopy(result))
        return result
    def page(url,main=False):
        result=local(url,main)
        dest=result.get("final_url","")
        if (use_remote and result.get("remote_allowed") and result.get("_records") and
                research.domain(dest)==research.domain(x["website"]) and providers.permitted(dest) and can_research(1)):
            try:
                enhanced=providers.enhanced(db,dest,x["name"],c["offers"])
                if enhanced:
                    result["_records"].append(enhanced)
                    remote_pages.append(dest)
                    diagnostic("Reviewing published business information.","Firecrawl HTML")
            except Exception as exc:
                diagnostic("Using local website research.",type(exc).__name__)
        return result
    try:
        if research.shared(research.domain(x["website"])):
            checked=dict(audit="Third-party directory or social profile")
        else:
            checked=page(x["website"],True)
        enrichment.enrich(x,checked,page,min(6,max(1,c.get("depth",2))))
        if not x.get("identity_verified"):
            checked.pop("alternatives",None)
    except Exception as exc:
        diagnostic("One website could not be checked.",type(exc).__name__)
        checked=dict(audit="Website check failed")
    if original_site!=x.get("website") and x.get("website"):
        if x.get("identity_verified"):
            x["sources"]["website"]=x["website"]
        else:
            x["website"]=original_site
            x["verification"]["website"]="Public listing" if original_site else "Unknown"
            checked=dict(audit="Candidate website unconfirmed",findings="",score=None,final_url="")
    if remote_pages:
        x["extra_provider"]="Firecrawl"
        x["firecrawl_pages"]=list(dict.fromkeys(remote_pages))
    for key,value in checked.items():
        if key not in ("phone","whatsapp_link") or not x.get(key):
            x[key]=value
    x["checked_at"]=providers.now()
    research.assess(x,c)


def retry(db,run,rows,progress,candidate=""):
    from audit import audit
    c=dict(run["config"])
    c["offers"]=c.get("offers") or services.names(c["service"])
    c["depth"]=max(4,c.get("depth",2))
    rid=run["id"]
    missing=[dict(x) for x in rows if not x.get("website")]
    if missing:
        enrichment.wikidata(missing,lambda *_:None)
    found={x["source"]:x for x in missing if x.get("website")}
    saved=0
    comparisons=[]
    for i,old in enumerate(rows):
        progress(i,len(rows),old["name"])
        if research.qualifies(old):
            continue
        x={k:v for k,v in old.items() if k in ("name","address","category","location","source","provider","service","attribution","channel","coordinates","consent","wikidata","service_sources","discovered_at","rating","reviews","operating_status","corroboration",*research.FIELDS)}
        x.setdefault("provider",c["provider"])
        x.setdefault("location",c["city"]+", "+c["country"])
        x.update(score=None,findings="",final_url="",draft="",whatsapp_draft="",draft_status="Not requested",whatsapp_status="Not requested")
        research.prepare(x)
        x["sources"]=dict(old.get("sources",{}))
        for field in research.FIELDS:
            x.setdefault(field,"")
            if x[field]:
                x["sources"].setdefault(field,x["source"])
        if x["source"] in found:
            match=found[x["source"]]
            x["website"]=match["website"]
            x["sources"]["website"]=match["sources"]["website"]
        if candidate and len(rows)==1:
            x["website"]=candidate
            x["sources"]["website"]=candidate
        log=[]
        with providers.firecrawl_client.attributed(run["id"]):
            check(db,c,x,audit,lambda m,d:log.append(m+" · "+d),True)
        if candidate and (not x.get("researched") or not (research.norm(old.get("phone")) and
                research.norm(old.get("phone"))==research.norm(x.get("phone")) and x["verification"]["phone"]=="Business site")):
            continue
        with db:
            current=db.execute("SELECT data FROM leads WHERE run=? AND identity=?",(rid,x["source"])).fetchone()
            if not current or dict(json.loads(current[0]),campaign=rid)!=old:
                continue
            if old.get("draft") or old.get("whatsapp_draft"):
                db.execute("INSERT INTO research_history(run,identity,data) VALUES(?,?,?)",(rid,x["source"],json.dumps(x)))
                comparisons.append(x)
            elif not old.get("researched") or x.get("researched"):
                updated=db.execute("UPDATE leads SET data=? WHERE run=? AND identity=? AND data=?",(json.dumps(x),rid,x["source"],current[0]))
                if updated.rowcount:
                    saved+=1
                    db.execute("INSERT INTO research_history(run,identity,data) VALUES(?,?,?)",(rid,x["source"],current[0]))
            db.execute("UPDATE runs SET log=log||? WHERE id=?",("\\n".join(log+["Research again · "+x["name"]+" · "+x["audit"]+"\\n"]),rid))
    if run["status"]=="Incomplete" and not any(x.get("audit")=="Check pending" for x in storage.rows(db,rid)):
        storage.record(db,rid,"Research resumed and completed.","Saved")
    return saved,comparisons
