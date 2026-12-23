import requests
import time
import pipeline
import site_match
import providers

import discovery
import voyage
import storage
import services
import json
import research
import enrichment
from audit import audit
from drafts import draft, selected, CHANNELS


fixture_session=None


def run(db, config, progress=lambda value,msg: None):
    if config.get("simulated") and not fixture_session:
        raise ValueError("Simulated QA campaigns are available only in the isolated fixture environment.")
    config=dict(config,icp=config.get("icp",{"threshold":60}),
                offers=config.get("offers") or services.names(config["service"]))
    config.pop("research_stats",None)
    started=time.monotonic()
    config.pop("qa_failure",None)
    if fixture_session:
        config.setdefault("qa_scenario","Normal discovery")
    rid = storage.start(db,config)
    qa=fixture_session(config,rid) if fixture_session else None
    raw=[]
    stage="Discovery"
    def log(value,msg,state="Incomplete"):
        if state!="Incomplete":
            storage.record(db,rid,f"Research elapsed {time.monotonic()-started:.1f}s")
        storage.record(db,rid,msg,state)
        progress(value,msg)
    def diagnostic(message,detail):
        storage.record(db,rid,message+" · "+detail)
        progress(0,message)
    log(0,"Looking up listings…")
    if config["provider"]!="Apify":
        diagnostic("Apify skipped.","Not selected")
    if not config.get("remote_research",True):
        diagnostic("Research skipped.","Firecrawl disabled")
    count = config["limit"]
    try:
        if config["provider"]=="Manual":
            raw = []
            for line in config["manual"].splitlines():
                if not line.strip():
                    continue
                name,_,url = line.partition("|")
                if not name.strip() or not url.strip().startswith(("https://","http://")):
                    raise ValueError("Enter business | https://website on each line.")
                raw.append(dict(name=name.strip(),website=url.strip(),source=url.strip(),
                                email="",phone="",coordinates="",address="",location=config["city"]+", "+config["country"],
                                attribution="Manual entry"))
        else:
            args=(config["country"],config["city"],config["category"],count)
            raw=[]
            if config["provider"]=="Apify" and providers.apify_enabled(db,config):
                try:
                    raw=providers.listings(db,config,diagnostic)
                    diagnostic("Apify dataset read.",str(len(raw)))
                except Exception as exc:
                    diagnostic("Apify unavailable. Continuing with public maps.",type(exc).__name__)
            if raw and research.select(db,raw,config)[0]:
                diagnostic("Checking approved listings.",str(len(raw)))
                selected_rows=research.select(db,raw,config)[0]
                if (sum(site_match.usable(row.get("website","")) for row in selected_rows)<count
                        and (qa or not providers.dataset()) and config.get("supplement_maps")):
                    prior=research.history(db)
                    try:
                        extra=discovery.discover(*args,log=diagnostic,geo=config.get("geo"),expand=True,
                            eligible=lambda row:research.relevant(row,config) and not prior.intersection(research.keys(row)))
                        raw.extend(dict(row,provider="OpenStreetMap") for row in extra if site_match.usable(row.get("website","")))
                    except (requests.RequestException,ValueError,KeyError,TypeError,IndexError,AttributeError) as exc:
                        diagnostic("Supplemental maps unavailable. Keeping accepted listings.",type(exc).__name__)
            elif config["provider"]=="Wikivoyage":
                legacy_automatic="automatic" not in config
                fallback={"Shopping":"Shopping","Accommodation":"Accommodation","Dining":"Restaurant","Bars & drinks":"Bar"}.get(config["category"]) if (config.get("automatic") or legacy_automatic) else None
                try:
                    raw=voyage.discover(*args,log=diagnostic,geo=config.get("geo"))
                except (ValueError,KeyError,TypeError,requests.RequestException) as exc:
                    if not fallback:
                        raise
                    diagnostic("The travel guide search ended early.",type(exc).__name__)
                guide_matches=[row.copy() for row in raw if not config.get("keywords") or
                    config["keywords"].casefold() in (row["name"]+" "+config["category"]).casefold()]
                if fallback and not research.select(db,guide_matches,config)[0]:
                    diagnostic("Checking matching map categories.",fallback)
                    prior=research.history(db)
                    raw.extend(dict(item,provider="OpenStreetMap") for item in discovery.discover(
                        args[0],args[1],fallback,count,log=diagnostic,geo=config.get("geo"),expand=True,
                        eligible=lambda item:research.relevant(item,config) and not prior.intersection(research.keys(item))))
            else:
                prior=research.history(db)
                raw.extend(discovery.discover(*args,log=diagnostic,geo=config.get("geo"),expand=True,
                                       eligible=lambda x:research.relevant(x,config) and not prior.intersection(research.keys(x))))
        if config["provider"]!="Manual":
            if config.get("keywords"):
                raw=[v for v in raw if config["keywords"].casefold() in (v["name"]+" "+config["category"]).casefold()]
            stage="Listing enrichment"
            try:
                enrichment.wikidata(raw,diagnostic)
            except (requests.RequestException,ValueError,KeyError,TypeError) as exc:
                diagnostic("Listing enrichment unavailable. Keeping original listings.",type(exc).__name__)
            try:
                site_match.supplement(raw)
            except (OSError,ValueError):
                diagnostic("Checking other available listings.","Local places file unavailable")
        stage="Listing checks"
        leads,stats=research.select(db,raw,config)
        if qa:
            qa.finish(raw,leads,stats)
        with db:
            db.execute("UPDATE runs SET config=? WHERE id=?",(json.dumps(dict(config,research_stats=stats)),rid))
        if leads:
            diagnostic("Checking individual businesses…",str(stats))
    except Exception as exc:
        if qa:
            from qa_sources import SimulatedOutage
            reason="Scenario outage" if isinstance(exc,SimulatedOutage) else "Application error"
            config["qa_failure"]=dict(stage=stage,category=reason,error=type(exc).__name__)
            with db:
                db.execute("UPDATE runs SET config=? WHERE id=?",(json.dumps(dict(config,research_stats=dict(sources=qa.trace,duplicates=0,irrelevant=0,candidates=len(raw)))),rid))
            log(1,f"{stage} · {reason} · {type(exc).__name__}","Failed")
            return rid
        if isinstance(exc,ValueError):
            log(1,str(exc),"Failed")
            return rid
        if not isinstance(exc,(requests.RequestException,KeyError,TypeError,IndexError,AttributeError)):
            raise
        storage.record(db,rid,"Discovery response error: "+type(exc).__name__)
        log(1,"Discovery unavailable. Check the connection or try another provider.","Failed")
        return rid
    log(0.05,f"{len(raw)} listings returned · {len(leads)} selected after duplicate checks and limit")
    for lead in leads:
        source="Wikivoyage" if lead["source"].startswith("https://en.wikivoyage.org/") else lead.get("provider","OpenStreetMap" if config["provider"]=="Apify" else config["provider"])
        lead.setdefault("discovered_at",providers.now())
        lead.update(service=config["service"],category=config["category"],provider=source,
                    score=None,findings="",audit="Check pending",final_url="",
                    draft="",draft_status="Not requested")
        if config.get("offers"):
            lead["service_sources"]=config.get("service_sources",{})
        research.prepare(lead)
        lead.update(channel=config.get("channel","Email"), whatsapp_draft="", whatsapp_status="Not requested",
                    consent="Unknown", whatsapp_link=lead.get("whatsapp_link",""))
        storage.save(db,rid,lead)
    for i,lead in enumerate(leads):
        with providers.firecrawl_client.attributed(rid,diagnostic):
            pipeline.check(db,config,lead,audit,diagnostic)
        storage.save(db,rid,lead)
        storage.record(db,rid,lead["name"]+" · "+lead["audit"])
        progress((i+1)/len(leads),f"Checked {i+1} of {len(leads)} · {lead['name']}")
    log(1,f"Saved {len(leads)} of {count} requested. Review audit status before drafting.",
        "Saved" if leads else "No matches")
    return rid


def generate(db,rid,config,lead):
    if not research.qualifies(lead):
        return
    for channel in selected(config):
        body,status = CHANNELS[channel]
        if lead.get(body):
            continue
        lead[body],lead[status] = draft(config,lead,channel)
        storage.save(db,rid,lead)
        storage.record(db,rid,f"{lead['name']} · {channel} · {lead[status]}","Saved")
