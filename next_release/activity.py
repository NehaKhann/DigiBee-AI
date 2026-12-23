"""Only approved display strings reach the timeline. Original run logs stay intact."""
import re,json,os
from datetime import datetime,timezone,timedelta
from zoneinfo import ZoneInfo,ZoneInfoNotFoundError
from html import escape

import streamlit as st

import presentation as ui
import research

ICONS={"info":"•","ok":"✓","warn":"!","fail":"×"}


def step(line):
    if line.startswith("Supplemental maps unavailable"):
        return "warn","Map fallback failed · earlier listings retained"
    if line.startswith("Apify skipped."):
        return "info","Apify skipped · not selected"
    if line.startswith("Apify dataset read."):
        return "info","Apify · dataset received"
    for prefix,text in [("Received a live response","Received fresh public listings data"),
                        ("Travel guide checked","Reviewed the travel guide"),
                        ("Checking matching map","No usable guide entries · checking public maps"),
                        ("Search cached","Reused a recent website search"),
                        ("Search live","Requested a new Firecrawl search"),
                        ("Website live","Requested a public page from Firecrawl"),
                        ("Cached provider response","Used a saved Firecrawl response"),
                        ("Research skipped","Firecrawl skipped · using local checks"),
                        ("Checking individual","Checking websites and public contacts")]:
        if line.startswith(prefix):
            return "info",text
    if line.startswith("Continuing locally within"):
        return "info","Credit limit reached · continuing with local research"
    if line.startswith("Looking for an official website"):
        return "info","Looking for official websites"
    if line.startswith("Reviewing published business information"):
        return "ok","Reviewed public business information"
    if line.startswith("Apify unavailable"):
        return "warn","Apify unavailable. Continuing with public maps."
    if line.startswith("Searching approved OpenStreetMap"):
        return "info","Searching OpenStreetMap with Apify"
    if line.startswith("Importing business listings"):
        return "info","Importing Apify results"
    if line.startswith("Checking approved listings"):
        return "info","Checking approved business listings"
    if line.startswith(("Using local website","Checking other available","Checking other local")):
        return "info","Continuing with alternative research sources"
    if line.startswith("Checking the location"):
        return "info","Checking the search area"
    if line.startswith("Location confirmed"):
        return "ok","Search area confirmed"
    if line.startswith("The listing service"):
        return "warn","A listing service was unavailable"
    if line.startswith("Trying again"):
        match=re.search(r"(\d+) seconds",line)
        return "warn","Automatic retry"+(f" after {match[1]} seconds" if match else "")
    for prefix,title in (("Trying another map","Switching to another map provider"),
                         ("Checking restaurant listings","Checking restaurant listings in Wikivoyage"),
                         ("Checking another business index","Checking additional map listings through Photon"),
                         ("Checking linked business","Cross-checking business records with Wikidata"),
                         ("Using recent search","Reusing recent search results"),
                         ("Looking for local businesses","Prioritizing businesses with published websites"),
                         ("Searching for businesses","Searching local map listings")):
        if line.startswith(prefix):
            return "info",title
    if line.startswith("Found "):
        n=re.match(r"Found (\d+) (map listings|restaurant listings in travel guides)",line)
        if n:
            return ("ok" if int(n[1]) else "warn"),f"{n[1]} {n[2]} in this search"
    if line.startswith(("This source needs","The extra search","The travel guide search")):
        return "warn","One source could not finish its search"
    if line.startswith("Free usage limit"):
        return "warn","Free drafting limit reached. Retry missing drafts later."
    return None


def local_time(run):
    name=run["config"].get("timezone") or os.getenv("DIGIBEE_TIMEZONE") or "Asia/Kuala_Lumpur"
    try:
        when=datetime.fromisoformat(run["started"])
    except ValueError:
        return run["started"]
    try:
        zone=ZoneInfo(name)
    except (ZoneInfoNotFoundError,ValueError):
        zone=timezone(timedelta(hours=8))
        name="Asia/Kuala_Lumpur"
    if not when.tzinfo:
        when=when.replace(tzinfo=timezone.utc)
    return when.astimezone(zone).strftime("%Y-%m-%d %H:%M:%S")+" "+name


def failure(run):
    reason=run["config"].get("qa_failure",{})
    if reason.get("category")=="Scenario outage":
        return "Discovery stopped · The selected test scenario made the requested sources unavailable."
    if reason:
        return reason["stage"]+" · Application error. Check Advanced Diagnostics."
    if "Simulated source unavailable" in run["log"]:
        return "Discovery stopped · The earlier QA map adapter always failed." + (" The original sample listings were already saved." if "Simulated listings" in run["log"] else "")
    return "Discovery stopped. Check the search settings and source activity."


def zero(run):
    stats=run["config"].get("research_stats",{})
    log=run["log"]
    if stats.get("sources"):
        sources=stats["sources"]
        return f"No usable listings · {sum(v['duplicates'] for v in sources)} duplicates, {sum(v['invalid'] for v in sources)} invalid, {sum(v['excluded'] for v in sources)} excluded. Check keywords and prior results."
    if stats.get("candidates"):
        return f"{stats['candidates']} listings reviewed · {stats.get('duplicates',0)} repeats · {stats.get('irrelevant',0)} outside your criteria."
    if any(t in log for t in ("unavailable","ended early","Checking other available","HTTP ","source needs a break")):
        return "A source could not finish. Retry later before concluding there are no matches."
    if run["config"]["provider"]=="Wikivoyage" and "Checking matching map" not in log:
        return "No usable entries in this travel guide section. Try Automatic to include public maps."
    if run["config"].get("keywords"):
        return "No usable results after filtering. Try removing optional keywords."
    return "No matching listings were confirmed in the selected area. Try a nearby area or broader industry."


def outcome(run):
    rows=run["leads"]
    status=run["status"]
    if status=="Failed":
        return "fail","Search failed · discovery",failure(run)
    if status=="Incomplete":
        return "warn","Search interrupted",f"{len(rows)} saved. Review partial results or retry discovery."
    if not rows:
        return "warn","Search finished without new businesses",zero(run)
    assessed=[x for x in rows if x.get("sales_score") is not None]
    if not assessed:
        return "info","Sales qualification unavailable","No sales scores were recorded. Earlier campaigns used website audits only."
    passed=sum(map(research.qualifies,assessed))
    if passed:
        return "ok",f"{passed} of {len(rows)} qualified","Review the evidence and confirm contact permission before outreach."
    missing=sum(not x.get("researched") for x in assessed)
    weak=sum(x.get("researched",False) and not x.get("need") for x in assessed)
    other=len(assessed)-missing-weak
    details=[]
    if missing:
        details.append(f"{missing} could not be verified. Check public websites or try another source.")
    if weak:
        details.append(f"{weak} had no verified need for these offers. Review the service match.")
    if other:
        details.append(f"{other} did not meet the score, evidence or fit requirements. Review their score breakdowns.")
    historical=sum(bool(x.get("qualified")) for x in assessed)
    if historical:
        details.insert(0,f"{historical} originally qualified on limited evidence. Minor checks alone require more research.")
    return "warn","No leads qualified under current criteria"," ".join(details)


def summary(run):
    c=run["config"]
    rows=run["leads"]
    n=len(rows)
    stats=c.get("research_stats",{})
    message=f"{n} of {c['limit']} requested prospects saved."
    if n>=c["limit"]:
        return message
    if stats.get("sources"):
        src=stats["sources"]
        invalid=sum(v["invalid"] for v in src)
        excluded=sum(v["excluded"] for v in src)
        repeats=sum(v["duplicates"] for v in src)
        short="The fallback source was unavailable." if any("unavailable" in v["outcome"] for v in src) else "The scenario supplied fewer matching listings."
        return f"Completed with partial results · {message} {repeats} duplicates, {excluded} excluded, {invalid} invalid. {short}"
    if "candidates" in stats:
        message+=f" {stats['candidates']} listings reviewed, {stats.get('duplicates',0)} repeats and {stats.get('irrelevant',0)} excluded."
    if any(word in run["log"] for word in ("unavailable","ended early","source needs a break","HTTP 5")):
        message+=" A source could not complete its search."
    else:
        message+=" Too few new matching listings were available."
    if "Continuing locally within" in run["log"]:
        message+=" The credit limit restricted website research only."
    return message


def events(run):
    rows=run["leads"]
    cfg=run["config"]
    provider={"OpenStreetMap":"OpenStreetMap","Wikivoyage":"Wikivoyage","Manual":"manual entries","Apify":"approved dataset"}.get(cfg["provider"],"public listings")
    elapsed=re.search(r"^Research elapsed ([0-9.]+s)$",run["log"],re.M)
    result=[("info","Search started",f"{local_time(run)} · {cfg['limit']} requested · {provider}"+(" · research took "+elapsed[1] if elapsed else ""))]
    draft_failures=0
    for line in run["log"].splitlines():
        event=step(line)
        if line.startswith("Using recent search results.") and "Website cache" in line:
            event=("info","Website research · cached page")
        if line.startswith("Using local website research."):
            event=("warn","Firecrawl unavailable · using local checks")
        if line.startswith("Reviewing published business information"):
            event=("info","Firecrawl · reviewed a sample page" if cfg.get("simulated") else "Firecrawl · reviewed a public page")
        if line.startswith("Research skipped."):
            event=("info","Firecrawl skipped · local checks selected")
        if event and not line.startswith("Free usage limit") and (not result or event!=result[-1][:2]):
            result.append((*event,""))
        found=re.match(r"(\d+) listings returned .*? (\d+) selected",line)
        if found:
            stats=cfg.get("research_stats",{})
            detail=f"{found[1]} returned · {found[2]} selected"
            if stats:
                detail+=f" · {stats['duplicates']} duplicates · {stats['irrelevant']} excluded"
            result.append(("ok" if int(found[2]) else "warn","Discovery results",detail))
        if re.search(r" · (Email|WhatsApp) · ",line) and "Gemini · review required" not in line.replace("Â",""):
            draft_failures+=1
    if cfg.get("qa_scenario"):
        unique=[]
        for entry in result:
            if entry not in unique:
                unique.append(entry)
        result=unique
    if rows and any(x.get("audit")!="Check pending" for x in rows):
        checked=sum(x.get("audit")=="Checked" for x in rows)
        result.append(("info","Official websites identified",f"{sum(bool(x.get('identity_verified')) for x in rows)} matched to a business"))
        result.append(("ok" if checked==len(rows) else "warn","Website research",
                       f"{checked} pages checked · {len(rows)-checked} unavailable or pending"))
        mail=sum(bool(x.get("email")) for x in rows)
        phone=sum(bool(x.get("phone")) for x in rows)
        wa=sum(x.get("verification",{}).get("whatsapp_link")=="Business site" for x in rows)
        result.append(("ok" if mail or phone or wa else "warn","Contact enrichment · public details found" if mail or phone or wa else "Contact enrichment · no confirmed channels",
                       f"{mail} emails · {phone} phone numbers · {wa} WhatsApp links on matched sites"))
    if rows and run["status"]=="Saved" and any(x.get("sales_score") is not None for x in rows):
        result.append(("ok" if any(map(research.qualifies,rows)) else "info","Qualification reviewed",
                       f"{sum(x.get('sales_score') is not None for x in rows)} assessed · {sum(map(research.qualifies,rows))} qualified · {sum(x.get('sales_score') is None for x in rows)} unassessed"))
    else:
        result.append(outcome(run))
    if rows:
        emails=sum(bool(x.get("draft")) for x in rows)
        chats=sum(bool(x.get("whatsapp_draft")) for x in rows)
        if "Free usage limit reached" in run["log"]:
            result.append(("warn","Free drafting limit reached during this run","Check Inbox for any missing drafts."))
        if draft_failures:
            result.append(("warn",f"{draft_failures} draft attempts failed or were skipped","Check the saved drafts in Inbox."))
        if emails+chats:
            result.append(("ok","Gemini · drafts prepared",f"{emails} email · {chats} WhatsApp · Nothing sent"))
        elif run["status"]=="Saved":
            hint="Prepare drafts in Inbox for qualified leads." if any(map(research.qualifies,rows)) else "Drafting requires a qualified lead."
            if not any(x.get("sales_score") is not None for x in rows):
                hint="Start a new campaign to assess sales potential."
            result.append(("info","No drafts saved",hint))
    if run["status"]=="Saved":
        result.append(("ok" if len(rows)==cfg["limit"] else "warn","Campaign completed",
                       f"{len(rows)} of {cfg['limit']} requested prospects saved · {sum(map(ui.count,rows))} drafts"))
    if cfg.get("simulated"):
        return [("info" if k=="ok" else k,"Simulated · "+title,detail) for k,title,detail in result]
    return result


def markup(items):
    return '<ol class="eventList">'+''.join(
        f'<li class="event-{kind}"><b>{ICONS[kind]}</b><div><strong>{escape(title)}</strong><div>{escape(detail)}</div></div></li>'
        for kind,title,detail in items)+'</ol>'


def timeline(run):
    st.subheader("Campaign activity",anchor=False)
    entries=events(run)
    if run["config"].get("simulated"):
        entries=[(kind,title.removeprefix("Simulated · "),info) for kind,title,info in entries]
    st.html(markup(entries))
    cfg=run["config"]
    sources=cfg.get("research_stats",{}).get("sources",[])
    if sources:
        table=[{"Source":v["provider"],"Stage":v["outcome"],"Received":v["received"],"Accepted":v["accepted"],
                "Invalid":v["invalid"],"Excluded":v["excluded"],"Duplicates":v["duplicates"]} for v in sources]
        st.dataframe(table,hide_index=True,width="stretch")
        if len(sources)==1:
            st.caption("No fallback attempted.")
        if run["leads"]:
            rows=run["leads"]
            remote=sum(bool(row.get("firecrawl_pages")) for row in rows)
            reason="disabled" if not cfg.get("remote_research") else "budget exhausted" if "Firecrawl credit cap" in run["log"] else "unavailable, used local checks" if "Using local website research." in run["log"] else "website research"
            st.caption(f"Firecrawl · {remote} of {len(rows)} businesses · {reason}")
    with st.expander("Advanced Diagnostics",key="log_"+str(run["id"])):
        st.text(run["config"]["provider"])
        lines=[]
        for line in run["log"].splitlines():
            if line.startswith("Checking individual businesses"):
                lines.append("Listing checks")
                lines.append(json.dumps(cfg.get("research_stats",{}),indent=2,ensure_ascii=False))
            else:
                lines.append(line)
        st.code("\n".join(lines),language=None)
        if cfg.get("qa_failure"):
            st.code(json.dumps(cfg["qa_failure"],indent=2),language="json")
        if run["config"].get("geo"):
            st.code(json.dumps(cfg["geo"],indent=2,ensure_ascii=False),language="json")
        for x in run["leads"]:
            st.text(" · ".join(str(x.get(k,"")) for k in ("name","coordinates","audit","draft_status","whatsapp_status")))
