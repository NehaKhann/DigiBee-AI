import business_tables
import maintenance
import activity
import company as brands
import insights
import settings_ui
import providers
import recipient
import review
import composer
from pathlib import Path
import os
import sqlite3
from html import escape

import pycountry
import streamlit as st

import campaign
import discovery
import drafts
import storage
import voyage
import presentation as ui
import widgets
import locations
import services as catalog
import service_ui
import research
import research_ui
from public_data import Unavailable

st.set_page_config(page_title="DigiBee AI",page_icon="🐝",layout="wide")
st.html(Path("style.css"))
s = st.session_state
simulated=os.getenv("DIGIBEE_FIXTURE")=="isolated" and os.path.basename(os.getenv("DIGIBEE_DB",""))=="fixture.db"
s.setdefault("page","Dashboard")
s.setdefault("source","Automatic")
if "gemini" not in s:
    s.gemini = "Configured · untested" if drafts.ready() else "Setup needed"
db = storage.connect(os.getenv("DIGIBEE_DB","digibee.db"))
profiles = {r["company"]:dict(r) for r in db.execute("SELECT * FROM profiles ORDER BY company")}
runs = ui.load(db)
all_rows = sorted([x for r in runs.values() for x in r["leads"]],key=ui.rank,reverse=True)
if "selection" not in s:
    s.selection=st.query_params.get("prospect")
    if s.selection and st.query_params.get("view") in ("Inbox","Leads"):
        s.page="Details" if st.query_params["view"]=="Leads" else "Inbox"
        s.focus=next((x["campaign"] for x in all_rows if recipient.key(x)==s.selection),None)


def go(page, rid=None, source=None):
    if page=="Leads" and source is not None:
        page="Details"
    if page=="Details" and source is None and s.page=="Leads" and not s.get("review_Leads"):
        s.selection=None
    if s.page in ("Leads","Inbox"):
        s["last_selection_"+s.page]=s.get("selection")
    for key in ("reset_arm","reset_phrase","reset_version"):
        s.pop(key,None)
    s.scroll_top=True
    s.page = page
    s.focus = rid
    s.selection=recipient.key(dict(campaign=rid,source=source)) if source is not None else (None if rid else s.get("last_selection_"+page))
    if page=="Details":
        s.selection=s.selection if source is not None else s.get("last_selection_Leads")
        s.last_selection_Leads=s.selection
    if rid and page in ("Inbox","Leads"):
        for prefix in ("scope_","query_","filter_","review_"):
            s.pop(prefix+page,None)
    for param in ("prospect","view"):
        if param in st.query_params:
            del st.query_params[param]
    if page=="Campaigns" and rid:
        s.next_history=rid
    s.visit=s.get("visit",0)+1


def action(label,page,rid=None,source=None,primary=False,key=None):
    st.button(label,icon=f":material/{ui.PAGES.get(page,'person_search')}:",type="primary" if primary else "secondary",
              width="stretch",on_click=go,args=(page,rid,source),key=key)


views={"Campaigns":"Campaign Overview","Leads":"All Leads","Details":"Lead Details"}
if s.get("pending_detail"):
    target=s.pop("pending_detail")
    go("Details")
    s.selection=s.last_selection_Leads=target
if s.page=="Details":
    s.last_selection_Details=s.selection
with st.sidebar:
    st.html('<div class="brand"><b>≋</b>DigiBee <span>AI</span></div>')
    st.html('<div class="eyebrow">Workspace</div>')
    for page in ui.PAGES:
        if page=="Campaigns":
            action("Campaigns & Leads",page,primary=s.page in views)
        elif page!="Leads":
            action(page,page,primary=page==s.page)
    st.divider()
    st.caption("Gemini")
    st.badge("Simulated" if simulated else s.gemini,color="green" if s.gemini=="Connected" and not simulated else "gray")
    st.caption("Drafts only · Nothing is sent")

with st.container(key="navigation_scroll"):
    if s.pop("scroll_top",False):
        widgets.reset_scroll()
st.title("Campaigns & Leads" if s.page in views else s.page,anchor=False)
if s.get("delete_done"):
    st.success("Campaign deleted. Backup created · "+s.pop("delete_done"))
if s.page in views:
    for col,(dest,title) in zip(st.columns(3),views.items()):
        with col:
            st.button(title,type="primary" if dest==s.page else "secondary",width="stretch",
                      on_click=go,args=(dest,),disabled=dest==s.page)
if s.get("reset_done"):
    st.success("Test history cleared. Verified local backup · "+s.pop("reset_done"))


def metrics(rows):
    with st.container(key="metrics"):
        for col,(label,value) in zip(st.columns(4),ui.stats(rows).items()):
            col.metric(label,value,border=True)
    review.metrics(rows)
    st.caption("Unique businesses · Qualified requires verified evidence and the campaign threshold. Contactable includes publicly listed contacts. Historical audits are unassessed.")


def empty():
    st.info("Your first campaign will appear here. Choose a location and an offer to get started.")
    action("Create a campaign","AI Agent",primary=True)


def summary(r):
    c = r["config"]
    return {"Campaign":f"#{r['id']}  {ui.title(r)}","Company":c["company"],
            "Status":{"Saved":"Completed","Incomplete":"Interrupted"}.get(r["status"],r["status"]),
            **ui.stats(r["leads"]),**review.totals(r["leads"]),"Offer":c["service"],"Channel":c.get("channel","Email"),"Started":activity.local_time(r)}


def dashboard():
    stats = ui.stats(all_rows)
    st.html(f"""<div class="hero"><small>SALES OVERVIEW &nbsp; / &nbsp; ALL PROFILES</small>
    <strong>{stats['Qualified']} qualified prospects across {len(runs)} campaign{'s' if len(runs)!=1 else ''}</strong>
    <div>{stats['Drafts']} messages prepared for review. Choose a new audience or pick up where you left off.</div></div>""")
    for col,(label,page) in zip(st.columns(3),[("New campaign","AI Agent"),("Review leads","Leads"),("View drafts","Inbox")]):
        with col:
            action(label,page,primary=page=="AI Agent")
    metrics(all_rows)
    if not runs:
        return st.info("Start your first campaign to see results here.")
    st.subheader("Recent campaigns")
    for r in list(runs.values())[:4]:
        with st.container(border=True):
            a,b,c=st.columns([2.6,2,1.6],vertical_alignment="center")
            a.text(ui.title(r))
            a.caption(f"#{r['id']}  ·  {r['config']['company']}  ·  {activity.local_time(r)}")
            b.badge(summary(r)["Status"],color="green" if r["status"]=="Saved" else "orange")
            result=f"{ui.stats(r['leads'])['Qualified']} qualified" if any(x.get("sales_score") is not None for x in r["leads"]) else "Not assessed"
            b.caption(f"{len(r['leads'])} prospects  ·  {result}")
            with c:
                action("View","Campaigns",r["id"],key=f"open{r['id']}")
    st.caption("Business counts group matching entries. Drafts count individual messages.")


def execute(config,auto):
    try:
        with maintenance.exclusive(),st.spinner("Researching businesses…",show_time=True):
            run_campaign(config,auto)
    except ValueError:
        st.warning("Please check the campaign settings and any active search before retrying.")


def run_campaign(config,auto):
    config=dict(config,icp=config.get("icp",{"threshold":60}),offers=config.get("offers") or catalog.names(config["service"]))
    config.pop("research_stats",None)
    config.update(simulated=simulated,ai_requested=auto)
    bar = st.empty()
    bar.info("Discovering businesses…")
    detail = st.empty()
    history=[("info","Searching business listings","")]
    def update(value,msg):
        stage = "Discovering businesses" if value==0 else "Analyzing websites"
        bar.info("Checking contacts and qualifying leads…" if msg.startswith("Checked ") else stage+"…")
        event=activity.step(msg)
        if event:
            history.append((*event,""))
        elif msg.startswith("Checked "):
            history.append(("info","Checking websites and public contacts",msg.split(" · ")[0]))
        elif msg.startswith("Checking individual"):
            history.append(("info","Filtering listings and duplicates",""))
        detail.html(activity.markup(history[-4:]))
    rid = campaign.run(db,config,update)
    rows = storage.rows(db,rid)
    if rows:
        bar.success(f"{len(rows)} entries saved")
    qualified = [x for x in rows if research.qualifies(x)]
    if auto and config.get("gemini",True) and drafts.ready() and qualified:
        for i,x in enumerate(qualified):
            bar.info(f"Generating messages · {i+1} of {len(qualified)}")
            detail.html(activity.markup([("ok",f"{len(qualified)} qualified",""),("info","Preparing drafts",x["name"])]))
            campaign.generate(db,rid,config,x)
            if any("HTTP 429" in x.get(k,"") for _,k in drafts.CHANNELS.values()):
                storage.record(db,rid,"Free usage limit reached. Retry missing drafts in Inbox later.","Saved")
                break
    if any(ui.count(x) for x in qualified) and not simulated:
        s.gemini="Connected"
    go("Campaigns",rid)
    s.just_finished = rid
    st.rerun()


def reset_location():
    for key in ("place_choice","custom_input","verified_place"):
        s.pop(key,None)


def location_picker():
    countries=dict(sorted([(c.name,c.alpha_2) for c in pycountry.countries]+[("Kosovo","XK")]))
    left,right=st.columns(2)
    country=left.selectbox("Country",list(countries),index=list(countries).index("Malaysia"),
                           key="target_country",on_change=reset_location)
    code=countries[country]
    with st.spinner("Loading cities and regions…"):
        places=locations.options(code)
    choice=right.selectbox("City or region",[locations.CUSTOM,*places],index=None,
                           placeholder="Search or choose a custom location",key="place_choice")
    st.caption("Places from [GeoNames](https://www.geonames.org/) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Can't find yours? Choose Custom location.")
    if choice!=locations.CUSTOM:
        return code,country,choice,places.get(choice)
    entry=st.text_input("Town, district or neighbourhood",placeholder="Soho, London",
                        key="custom_input",max_chars=140).strip()
    if st.button("Check location",icon=":material/location_on:",disabled=not entry):
        s.pop("verified_place",None)
        try:
            with st.spinner("Checking the place and country…"):
                feature=discovery.resolve(code,entry,lambda *_:None)
            p=feature["properties"]
            lon,lat=feature["geometry"]["coordinates"]
            parent=p.get("city") if p["type"]=="district" else None
            guide=f"{parent}/{p['name']}" if parent else p["name"]
            display=", ".join(dict.fromkeys(v for v in [p["name"],parent,p.get("state")] if v))
            s.verified_place=dict(name=entry,country=code,kind="custom",display=display,guide=guide,
                                  osm_type=p["osm_type"],osm_id=p["osm_id"],longitude=lon,latitude=lat)
        except ValueError as error:
            st.error(str(error))
        except (Unavailable,KeyError,TypeError,IndexError):
            st.error("Location checks are temporarily unavailable. Try again or select a listed place.")
    geo=s.get("verified_place",{})
    if geo.get("name")!=entry or geo.get("country")!=code:
        return code,country,None,None
    st.success(f"Confirmed · {geo['display']}, {country}")
    return code,country,geo["display"],geo


def agent():
    st.write("Choose who to find and what to offer. Review every message before you use it.")
    company=s.get("company",next(iter(profiles)))
    if len(profiles)>1:
        company=st.selectbox("Company profile",list(profiles),index=list(profiles).index(company))
        s.company=company
    else:
        st.badge("Active profile · "+company,icon=":material/business:",color="green")
    prefs=brands.load(db,company)
    if s.source=="Apify" and not (prefs.get("Apify") and providers.configured("Apify")):
        s.source="Automatic"
    p = dict(profiles[company],timezone=prefs.get("timezone"),disabled=prefs["disabled"],language=prefs["language"],tone=prefs["tone"],gemini=prefs.get("gemini",True))
    with st.container(key="launch"):
        st.subheader("1   Choose your audience")
        code,country,city,geo=location_picker()
        source=s.source
        a,b=st.columns(2)
        apify_available=simulated or bool(prefs.get("Apify") and providers.configured("Apify") and source in ("Automatic","OpenStreetMap","Apify"))
        fire_available=simulated or bool(prefs.get("Firecrawl") and providers.configured("Firecrawl"))
        suffix=" · simulated" if simulated else ""
        use_apify=a.toggle("Apify discovery"+suffix,value=source=="Apify",disabled=not apify_available,key="apify_"+company+source) and apify_available
        remote=b.toggle("Firecrawl research"+suffix,value=fire_available and not simulated,disabled=not fire_available,key="fire_"+company) and fire_available
        if not apify_available:
            a.caption("Unavailable · check Settings and discovery source")
        if not fire_available:
            b.caption("Disabled · local website checks only")
        if simulated:
            from qa_sources import SCENARIOS
            p["qa_scenario"]=st.selectbox("QA scenario",SCENARIOS,key="qa_case",help="Synthetic businesses only. No live requests. Provider outages apply when that provider is selected.")
            if p["qa_scenario"] in (SCENARIOS[3],SCENARIOS[10]) and not use_apify:
                st.info("Enable Apify to exercise map fallback.")
            if p["qa_scenario"]==SCENARIOS[4] and not remote:
                st.info("Enable Firecrawl to exercise local fallback.")
        if use_apify:
            source="Apify"
        elif source=="Apify":
            source="Automatic"
        choices=list(voyage.SECTIONS) if source=="Wikivoyage" else discovery.CATEGORIES
        if source=="Automatic" or (simulated and source=="Apify"):
            choices=list(voyage.SECTIONS)+choices
        category=st.selectbox("Industry",list(dict.fromkeys(choices)),accept_new_options=source!="Wikivoyage" and (source!="Apify" or bool(providers.dataset())))
        manual=st.text_area("Enter one business per line",placeholder="Business name | https://website") if s.source=="Manual" else ""
        st.subheader("2   Select your offer")
        offers,sources=service_ui.choose(p)
        service=", ".join(offers)
        icp=research_ui.criteria(prefs)
        with st.expander("Research options",key="agent_research"):
            depth=st.slider("Maximum pages per business",1,6,3)
            p["supplement_maps"]=p.get("qa_scenario")=="Partial results and fallback unavailable" or (source=="Apify" and not simulated and st.checkbox("Check more public listings when Apify returns few websites",True))
            find_sites=remote and st.checkbox("Search for missing official websites",value=False,
                help="Uses public business name and location. Reserves two credits per search.")
            keywords=st.text_input("Optional words in business name or category").strip()
        st.subheader("3   Choose how to reach out")
        channel=st.radio("Communication channel",["Email","WhatsApp","Both"],horizontal=True)
        with st.container(key="choice"):
            auto=st.checkbox("Prepare AI drafts for qualified leads",value=False,disabled=not drafts.ready() or not p["gemini"])
            st.caption("Optional. Gemini receives business names, findings, offer and public profile text. Free inputs may be used for model improvement. Nothing is sent to prospects.")
            if not drafts.ready():
                st.info("Check Gemini in Settings to enable drafts.")
        st.subheader("4   Set your campaign size")
        limit=st.slider("Prospects to find",1,20,5)
        st.caption("Results depend on public listings. Stay on this page until the campaign finishes.")
        info=f"{limit} prospects · {category} · {city or 'Choose a location'}, {country}"
        offer=f"{company} · {service} · {channel} · "+("AI drafts enabled" if auto else "Research only")
        st.html(f'<div class="summary"><b>Campaign summary</b><br>{escape(info)}<br>{escape(offer)}</div>')
        estimate=limit*(depth+2*int(find_sites)) if remote else 0
        plan="Travel guide with map fallback" if source=="Automatic" and category in voyage.SECTIONS else "OpenStreetMap" if source=="Automatic" else source
        st.caption(plan+(" · Firecrawl selected" if remote else " · Local website checks")+(" · Simulated only, zero live credits" if simulated else ""))
        business_tables.balances(db,estimate,source=="Apify",simulated)
        submit=st.button("Start campaign",icon=":material/play_arrow:",type="primary",width="stretch",disabled=not geo or not offers)
    if submit:
        if icp["max_size"] and icp["max_size"]<icp["min_size"]:
            return st.error("Maximum employees must be at least the minimum.")
        if not city or not category or not service or (s.source=="Manual" and not manual.strip()):
            return st.error("Complete your audience, offer and any manual listings before starting.")
        provider=source
        if provider=="Automatic":
            provider="Wikivoyage" if category in voyage.SECTIONS else "OpenStreetMap"
        execute(dict(p,automatic=source=="Automatic",depth=depth,remote_research=remote,find_sites=find_sites,reuse_discovery=True,keywords=keywords,country=code,city=city,geo=geo,category=category,manual=manual,provider=provider,
                     service=service,offers=offers,service_sources=sources,icp=icp,channel=channel,limit=limit),auto)


def label(rid):
    return business_tables.campaign_label(runs[rid]) if rid else "All campaigns"


def campaigns():
    if not runs:
        return empty()
    ids=list(runs)
    requested=s.pop("next_history",None)
    if requested in runs:
        s.history=requested
    elif s.get("history") is None and s.get("last_history") in runs:
        s.history=s.last_history
    with st.expander(f"Compare campaigns · {len(ids)}",key="campaign_compare"):
        business_tables.campaigns(db,list(runs.values()),"campaign-history")
    select_col,delete_col=st.columns([4,1],vertical_alignment="bottom")
    rid=select_col.selectbox("Campaign history",ids,index=0,
                     format_func=label,key="history",persist_state="session")
    delete_col.button("Delete campaign",icon=":material/delete:",type="secondary",
                      key=f"delete_open_{rid}",on_click=lambda: s.update(delete_campaign_arm=rid))
    if rid not in runs:
        return st.info("Select a campaign to review its results.")
    s.last_history=rid
    r=runs[rid]
    c=r["config"]
    st.caption(f"{c['company']} · {c['service']} · {c.get('channel','Email')} · {c['provider']} · {activity.local_time(r)}")
    if s.get("delete_campaign_arm")==rid:
        with st.container(border=True):
            st.error(f"Delete campaign #{rid}? This cannot be undone.")
            st.caption("A private backup is created before campaign, leads, drafts and workflow records are removed.")
            phrase=st.text_input("Type DELETE CAMPAIGN "+str(rid),key=f"delete_phrase_visible_{rid}")
            cancel,confirm=st.columns(2)
            if cancel.button("Cancel delete",key=f"delete_cancel_{rid}"):
                s.pop("delete_campaign_arm",None)
                st.rerun()
            if confirm.button("Confirm delete",disabled=phrase!="DELETE CAMPAIGN "+str(rid),
                              type="primary",key=f"delete_confirm_{rid}"):
                try:
                    path=maintenance.delete_campaign(db,rid,phrase)
                    s.pop("delete_campaign_arm",None)
                    s.delete_done=path.name
                    st.rerun()
                except (ValueError,sqlite3.Error,OSError):
                    st.error("Campaign was not deleted. Check the confirmation and campaign state.")
    if s.pop("just_finished",None)==rid and r["status"]=="Saved":
        st.progress(100,text="Research finished")
    if simulated and c.get("qa_scenario"):
        st.caption("QA scenario · "+c["qa_scenario"])
    if r["status"]=="Saved":
        st.info(activity.summary(r))
    elif r["status"]=="Incomplete":
        st.warning("This campaign stopped early. Any results below are saved.")
    elif r["status"]=="No matches":
        st.info(activity.zero(r))
    else:
        st.error(activity.failure(r))
    if (r["status"] in ("Failed","No matches","Incomplete") or simulated and len(r["leads"])<c["limit"]) and c["provider"]!="Manual":
        business_tables.balances(db,c["limit"]*(c.get("depth",3)+2*int(bool(c.get("find_sites")))) if c.get("remote_research") else 0,c["provider"]=="Apify")
        retry_config=c
        if c["provider"]=="Wikivoyage" and c["category"] in voyage.SECTIONS and not c.get("automatic"):
            if st.checkbox("Include public maps if the guide has no new matches",value="automatic" not in c,key=f"maps_retry_{rid}"):
                retry_config=dict(c,provider="OpenStreetMap",automatic=True)
        st.caption("Retry keeps the original settings and saves a separate campaign." if simulated else "Retry repeats discovery. Prepare drafts separately in Inbox.")
        if st.button("Retry discovery",icon=":material/refresh:",type="primary"):
            execute(retry_config,simulated and bool(c.get("ai_requested")))
    rows=r["leads"]
    if rows:
        insights.campaign_result(db,r)
        with st.expander("Channel readiness",key=f"totals_{rid}"):
            review.metrics(rows)
        if any("Not requested"!=x.get(k,"Not requested") and not x.get(b) for x in rows for b,k in drafts.CHANNELS.values()):
            st.warning("Some drafts were skipped or failed. Open Inbox to review and retry.")
        a,b=st.columns(2)
        with a:
            action("Review leads","Leads",rid)
        with b:
            candidates=[x for x in rows if ui.count(x) or research.qualifies(x)]
            action("Review drafts","Inbox",rid,candidates[0]["source"] if len(candidates)==1 else None)
        if c.get("research_stats"):
            research_ui.report(rows,[r],expanded=False)

        for credit in sorted({x["attribution"] for x in rows}):
            st.caption(credit)
    else:
        action("New campaign","AI Agent")
    activity.timeline(r)




def messages(x,r):
    brand=brands.load(db,r["config"]["company"])
    c=dict(r["config"],brand=brand,gemini=brand.get("gemini",True),tone=brand["tone"],language=brand["language"])
    kinds=drafts.selected(c)
    pending=[]
    for tab,kind in zip(st.tabs(kinds,key="channels_"+recipient.key(x)),kinds):
        body,status=drafts.CHANNELS[kind]
        with tab:
            if x.get(body):
                origin="Simulated" if c.get("simulated") else "Gemini" if "Gemini" in str(x.get(status,"")) else "Saved draft"
                edited=" · Edited" if composer.saved(db,x,kind)[0] else ""
                st.badge(origin+edited+" · Draft only",color="gray" if c.get("simulated") else "green")
                composer.compose(x,c,kind,db)
            else:
                pending.append(kind)
                reason=x.get(status,"Not requested")
                if reason=="Not requested":
                    st.info("Ready to prepare a draft." if research.qualifies(x) else "New drafts require sales qualification.")
                else:
                    st.warning("No draft was saved. Check the service fit or retry later.")
                    with st.expander("Advanced Diagnostics"):
                        st.text(reason)
    if pending and research.qualifies(x):
        st.caption("Gemini uses the company profile, offer, business name and findings. No fallback templates are used.")
        if not drafts.ready() or not c["gemini"]:
            st.warning("Open Settings to check your Gemini setup.")
        elif st.button("Generate "+" and ".join(pending),type="primary",icon=":material/auto_awesome:"):
            with st.spinner("Preparing drafts…"):
                original={k:v for k,v in x.items() if k!="campaign"}
                campaign.generate(db,r["id"],c,original)
                if any(original.get(drafts.CHANNELS[k][0]) for k in pending):
                    s.gemini="Connected"
            st.rerun()


def database(inbox=False):
    if not runs:
        return empty()
    if not inbox:
        versions=db.execute("SELECT count(*) FROM research_history").fetchone()[0]
        st.caption(f"{len(all_rows)} campaign entries · {len(list(research.distinct(all_rows)))} unique relevant businesses · {versions} earlier research versions")
    ids=[None,*runs]
    visit=s.page
    a,b,c=st.columns([2,2,1.5])
    rid=a.selectbox("Campaign",ids,index=ids.index(s.get("focus")) if s.get("focus") in runs else 0,
                    format_func=label,key="scope_"+visit,persist_state="session")
    query=b.text_input("Search",placeholder="Business, city or contact",key="query_"+visit,live="250ms",type="search",persist_state="session").strip().casefold()
    filters={"All":lambda x:True,"Qualified":research.qualifies,"Contactable":ui.contact,
             "Email ready":lambda x:recipient.readiness(x)["email_ready"],
             "WhatsApp ready":lambda x:recipient.readiness(x)["whatsapp_ready"],
             "Needs contact research":lambda x:recipient.readiness(x)["needs"],
             "Needs research":lambda x:not x.get("researched"),
             "With email":lambda x:x["email"],"With phone":lambda x:x["phone"],
             "With WhatsApp link":lambda x:x.get("whatsapp_link"),"Unchecked":lambda x:x["score"] is None,
             "Drafted":ui.count,"Needs drafts":lambda x:research.qualifies(x) and ui.count(x)<len(drafts.selected(runs[x["campaign"]]["config"]))}
    mode=c.selectbox("Show",list(filters),key="filter_"+visit,persist_state="session")
    rows=[x for x in all_rows if (not rid or x["campaign"]==rid) and filters[mode](x)
          and query in " ".join(str(x.get(k,"")) for k in ("name","email","phone","address","location","website","whatsapp_link")).casefold()
          and (not inbox or research.qualifies(x) or ui.count(x))]
    if not rows and not inbox:
        st.info("No prospects match. Try a different search or campaign.")
        business_tables.leads(db,runs,[],"prospects",all_rows,None,rid)
        return
    if not rows:
        return st.info("No matches. Clear the filters or choose another campaign. Inbox shows qualified leads and saved messages." if inbox else "No prospects match. Try a different search or campaign.")
    if inbox:
        rows.sort(key=ui.count,reverse=True)
    choices={recipient.key(x):x for x in rows}
    def describe(k):
        x=choices[k]
        suffix=x.get("address") or x.get("location","")
        if sum(y["campaign"]==x["campaign"] and y["name"]==x["name"] and y.get("address")==x.get("address") for y in rows)>1:
            suffix+=" · "+k[:8]
        return f"{x['name']}   ·   #{x['campaign']}   ·   {ui.count(x)} drafts   ·   {suffix}"
    current=s.selection
    notice=st.empty()
    if current and current not in choices:
        notice.caption("Your previous selection is hidden by these filters. Clear filters or select another business.")
    widget=f"review_{visit}"
    def choose():
        if s.get(widget) in choices:
            s.selection=s[widget]
    if s.get(widget)!=current:
        s[widget]=current if current in choices else None
    pick=st.container()
    selected=pick.selectbox("Select a business",list(choices),format_func=describe,
                            index=None,key=widget,on_change=choose,placeholder="Choose a business")
    if inbox:
        st.caption(f"{len(rows)} matching "+("business" if len(rows)==1 else "businesses"))
    if not inbox:
        st.caption(f"{len(rows)} matching "+("entry" if len(rows)==1 else "entries")+" · Select a row to open Lead Details.")
        business_tables.leads(db,runs,rows,"prospects",all_rows,selected,rid)
    else:
        with st.expander("Table & downloads",key="export_"+visit):
            business_tables.leads(db,runs,rows,"drafts",picked=selected,rid=rid)
    if not selected or selected!=current or selected not in choices:
        return
    x=choices[selected]
    if not recipient.bound(db,x):
        return st.error("This record changed. Refresh before continuing.")
    s.selection=selected
    if not inbox:
        s.last_selection_Details=selected
        with st.container(border=True):
            st.text("Selected business · "+x["name"]+f" · #{x['campaign']}")
            review.scorecard(x,compact=True)
            action("Open Lead Details","Details",x["campaign"],x["source"],primary=True)
        return
    if st.query_params.get("prospect")!=selected or st.query_params.get("view")!=s.page:
        st.query_params.update(prospect=selected,view=s.page)
    r=runs[x["campaign"]]
    with st.container(key="details"):
        st.html(f"<h3>{escape(x['name'])}</h3>")
        st.caption(f"{r['config']['company']}   /   {r['config']['service']}   /   {x.get('location','')}")
        st.badge(ui.status(x),color="green" if research.qualifies(x) else "gray")
        review.contacts(x)
        action("Open Lead Details","Details",x["campaign"],x["source"])
        messages(x,r)
    for attribution in sorted({x["attribution"] for x in rows}):
        st.caption(attribution)


def details():
    selected=s.selection
    x=next((item for item in all_rows if recipient.key(item)==selected),None)
    if not x or not recipient.bound(db,x):
        return st.info("Select a business in All Leads to see its details.")
    r=runs[x["campaign"]]
    if st.query_params.get("prospect")!=selected or st.query_params.get("view")!="Leads":
        st.query_params.update(prospect=selected,view="Leads")
    with st.container(key="details"):
        st.subheader(x["name"])
        st.caption(f"#{r['id']} · {r['config']['company']} · {r['config']['service']} · {x.get('location','')}")
        review.lead(x,r,db,go)
        insights.again(db,r,[x],selected)
        action("Open campaign","Campaigns",r["id"])


def reports():
    if not runs:
        return empty()
    business_tables.balances(db)
    insights.reports(db,list(runs.values()),None,go)


def settings():
    settings_ui.show(db,profiles,integrations)
    maintenance.panel(db)


def integrations(name):
    settings_ui.cards(db,name)
    st.subheader("Gemini connection")
    st.badge(s.gemini,color="green" if s.gemini=="Connected" else "orange")
    if drafts.ready():
        if st.button("Check connection",icon=":material/sync:"):
            with st.spinner("Checking Gemini…",show_time=True):
                s.gemini="Connected" if ui.check_connection() else "Connection failed"
            st.rerun()
        st.caption("Checks access to the model. Generation still depends on free quota. Drafts use Gemini only.")
    else:
        st.info("Drafting is unavailable. Configure a billing-disabled Gemini project in the local .env file and restart.")
    with st.expander("Advanced settings · Discovery sources"):
        options=["Automatic","Wikivoyage","OpenStreetMap","Manual"]+(["Apify"] if providers.configured("Apify") and brands.load(db,name).get("Apify") else [])
        s.source=st.selectbox("Discovery source",options,index=options.index(s.source) if s.source in options else 0)
        st.caption("This browser session only. Automatic uses Wikivoyage for Accommodation, Dining, Shopping and Bars & drinks. Other industries use OpenStreetMap. Manual accepts your own list.")
        st.caption("Use English guide titles for Wikivoyage. For OpenStreetMap use the exact local administrative name and a category like dentist or car_repair.")
        st.text(drafts.MODEL)


try:
    with st.spinner("Opening "+s.page+"…",show_time=True):
        {"Dashboard":dashboard,"AI Agent":agent,"Campaigns":campaigns,"Leads":database,"Details":details,
         "Inbox":lambda:database(True),"Reports":reports,"Settings":settings}[s.page]()
finally:
    db.close()
