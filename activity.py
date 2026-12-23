"""Only approved display strings reach the timeline. Original run logs stay intact."""
import re
from html import escape

import streamlit as st

import presentation as ui
import research

ICONS={"info":"•","ok":"✓","warn":"!","fail":"×"}


def step(line):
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


def zero(run):
    stats=run["config"].get("research_stats",{})
    log=run["log"]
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
        return "fail","Search failed","Check the location or retry discovery when the source is available."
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
        details.insert(0,f"{historical} originally qualified on limited evidence. A single minor issue now requires further research.")
    return "warn","No leads qualified under current criteria"," ".join(details)


def events(run):
    rows=run["leads"]
    cfg=run["config"]
    provider={"OpenStreetMap":"OpenStreetMap","Wikivoyage":"Wikivoyage","Manual":"manual entries","Apify":"approved dataset"}.get(cfg["provider"],"public listings")
    result=[("info","Search started",f"{run['started']} UTC · {cfg['limit']} requested · {provider}")]
    draft_failures=0
    for line in run["log"].splitlines():
        event=step(line)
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
            result.append(("ok","Drafts prepared",f"{emails} email · {chats} WhatsApp · Nothing sent"))
        elif run["status"]=="Saved":
            hint="Prepare drafts in Inbox for qualified leads." if any(map(research.qualifies,rows)) else "Drafting requires a qualified lead."
            if not any(x.get("sales_score") is not None for x in rows):
                hint="Start a new campaign to assess sales potential."
            result.append(("info","No drafts saved",hint))
    if run["status"]=="Saved":
        result.append(("ok" if len(rows)==cfg["limit"] else "warn","Campaign completed",
                       f"{len(rows)} of {cfg['limit']} requested prospects saved · {sum(map(ui.count,rows))} drafts"))
    return result


def markup(items):
    return '<ol class="eventList">'+''.join(
        f'<li class="event-{kind}"><b>{ICONS[kind]}</b><div><strong>{escape(title)}</strong><div>{escape(detail)}</div></div></li>'
        for kind,title,detail in items)+'</ol>'


def timeline(run):
    st.subheader("Campaign activity",anchor=False)
    st.html(markup(events(run)))
    with st.expander("Advanced Diagnostics"):
        st.text(run["config"]["provider"])
        st.text(run["log"])
        if run["config"].get("geo"):
            st.json(run["config"]["geo"],expanded=False)
        for x in run["leads"]:
            st.text(" · ".join(str(x.get(k,"")) for k in ("name","coordinates","audit","draft_status","whatsapp_status")))
