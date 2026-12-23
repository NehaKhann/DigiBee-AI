"""Isolated browser test harness. Never import the real database or call providers."""
import os,time,runpy
from pathlib import Path
from unittest.mock import patch
import streamlit as st

assert os.getenv("DIGIBEE_FIXTURE")=="isolated"
root=Path.cwd()
path=Path(os.environ["DIGIBEE_DB"])
assert path.parent.parent==root and path.name=="fixture.db" and path.parent.name.startswith("qa-")
import campaign,drafts,providers,discovery,voyage,enrichment
import qa_sources as qa
from qa_sources import write
def refuse(*a,**kw):
    raise AssertionError("External request blocked")
st.markdown('<div style="position:fixed;top:0;right:0;z-index:9999999;background:#ffe080;color:#183831;padding:2px 12px;font-size:12px;pointer-events:none">SIMULATED REVIEW · LOCAL FIXTURES</div>',unsafe_allow_html=True)
def short_summary(name,offer,facts):
    if not facts:
        return ""
    return f"Simulated summary · {name} — {facts[0]}. Check this observation with the business before proposing {offer or 'a service'}."

def intro(name,company,offer,observations,benefit,report):
    time.sleep(.85)
    return f"Which page should {name} review first with {company}? "+(observations[0] if observations else benefit)

def rewrite(c,x,kind):
    time.sleep(.8)
    return write(c,x,kind)

def section(task,text,business,company,public):
    time.sleep(.5)
    if task=="Shorten":
        return " ".join(text.split()[:8])
    if task=="Personalize call to action":
        return "Explore "+public["service"]+" for "+business
    if task=="Expand":
        return text+" "+public["benefit"]
    return "Would "+business+" like a suggestion about "+public["service"]+"?"

# Dedicated fixture process only. Stable adapters survive overlapping Streamlit reruns.
import requests,audit,pipeline
requests.sessions.Session.request=refuse
drafts.revise_section=section
drafts.document_intro=intro
drafts.draft=rewrite
drafts.summary=short_summary
drafts.ready=lambda:True
campaign.draft=write
voyage.discover=qa.guide
discovery.discover=qa.maps
campaign.audit=audit.audit=qa.audit
enrichment.wikidata=lambda *_:None
providers.apify_enabled=lambda *_:True
providers.listings=qa.apify
providers.firecrawl_enabled=lambda *_:True
providers.firecrawl_client.available=qa.available
providers.enhanced=qa.enhanced
campaign.fixture_session=qa.Session
if not hasattr(pipeline,"original_retry"):
    pipeline.original_retry=pipeline.retry
def retry(db,run,rows,*args,**kwargs):
    session=qa.Session(run["config"],run["id"])
    session.records={row["website"]:(row,index) for index,row in enumerate(rows) if row.get("website")}
    return pipeline.original_retry(db,run,rows,*args,**kwargs)
pipeline.retry=retry
runpy.run_path("app.py",run_name="__main__")
