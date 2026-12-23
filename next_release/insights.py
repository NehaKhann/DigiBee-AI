import business_tables
"""Reports count saved entries separately from the unique business cohort."""
from collections import Counter
from datetime import date
import streamlit as st
import pycountry

import services
import company
import materials
import recipient
import research
import presentation as ui
import drafts
import pipeline

FUTURE_EVENTS=("delivery","reply","follow_up","meeting","conversion")


def bucket(x):
    if x.get("sales_score") is None:
        return "Unassessed"
    if research.qualifies(x):
        return "Qualified"
    if not x.get("researched") or (x.get("need") and not research.meaningful(x.get("need_points",{}))):
        return "Research needed"
    return "No confirmed need" if not x.get("need") else "Below criteria"


def again(db,r,rows,key):
    if st.session_state.pop("result"+key,None):
        st.info(st.session_state.pop("retry_note"+key))
    for item in st.session_state.get("comparisons"+key,[]):
        with st.expander("Repeat research · "+item["name"]):
            st.text(bucket(item))
            st.caption("Separate research copy. Your original draft and evidence are unchanged.")
            for finding in item.get("need_points",{}):
                st.text(ui.FINDINGS.get(finding,finding))
            if item.get("checked_pages"):
                st.text("\n".join(item["checked_pages"]))
    candidates=[x for x in rows if bucket(x) in ("Research needed","Unassessed")]
    if not candidates:
        return
    if any(ui.count(x) for x in candidates):
        st.caption("Businesses with saved drafts receive a separate research copy to protect the original evidence.")
    candidate=""
    if len(rows)==1 and candidates[0].get("phone"):
        with st.expander("Check a possible official website"):
            st.caption("A replacement must match the public phone number and business identity. Use only permitted public pages.")
            candidate=st.text_input("Website to verify",key="candidate"+key).strip()
            if candidate and not company.valid(candidate):
                st.warning("Enter a public website without tracking parameters.")
                return
    if len(candidates)>1:
        with st.expander("Choose businesses to research again"):
            choices={recipient.key(x):x for x in candidates}
            picks=st.multiselect("Businesses",list(choices),default=list(choices),format_func=lambda k:choices[k]["name"]+" · "+k[:5],key="picks"+key)
            candidates=[choices[k] for k in picks]
    if st.button("Research Again",key="retry"+key,disabled=not candidates):
        bar=st.progress(0)
        changed,comparisons=pipeline.retry(db,r,candidates,lambda i,n,name:bar.progress(i/n,text=f"Checking {i+1} of {n} · {name}"),candidate)
        st.session_state["comparisons"+key]=comparisons
        st.session_state["result"+key]=True
        st.session_state["retry_note"+key]=f"Updated {changed} records · {len(comparisons)} separate research copies. Check the evidence before proceeding." if changed or comparisons else "No reliable replacement found. The original records were kept."
        st.rerun()


def campaign_result(db,r):
    rows=r["leads"]
    counts=Counter(map(bucket,rows))
    st.subheader("Business results")
    for col,(name,value) in zip(st.columns(4),ui.stats(rows).items()):
        col.metric(name,value,border=True)
    for label in ("Qualified","Research needed","No confirmed need","Below criteria","Unassessed"):
        if not counts[label] or label=="Qualified":
            continue
        st.progress(counts[label]/len(rows),text=f"{label} · {counts[label]}")
    if counts["Qualified"]:
        st.success("Next step · Review qualified prospects and confirm contact permission.")
    elif counts["Research needed"] or counts["Unassessed"]:
        st.info("Next step · Check incomplete records for evidence of a business need.")
    else:
        st.info("Next step · Review the fit between your offer and this audience.")
    again(db,r,rows,str(r["id"]))


def offers(r):
    return r["config"].get("offers") or services.names(r["config"]["service"])


def summarize(runs):
    rows=sorted([x for r in runs for x in r["leads"]],key=ui.rank,reverse=True)
    valid=[x for x in rows if research.relevant(x,{"category":x.get("category","")})]
    businesses=list(research.distinct(rows))
    assessed=[x for x in businesses if x.get("sales_score") is not None]
    groups={"Saved entries":rows,"Unique businesses":businesses,"Assessed":assessed,
            "Qualified":[x for x in assessed if research.qualifies(x)],
            "Unassessed":[x for x in businesses if x.get("sales_score") is None],
            "Research needed":[x for x in assessed if bucket(x)=="Research needed"],
            "Excluded listings":[x for x in rows if x not in valid],
            "Repeated entries":[x for x in valid if x not in businesses]}
    for label,test in [("Public contacts",ui.contact),("Site-confirmed contact",lambda x:any(x.get(k) and x.get("verification",{}).get(k)=="Business site" for k in ("email","phone","whatsapp_link"))),
                       ("Email ready",lambda x:recipient.readiness(x)["email_ready"]),("WhatsApp ready",lambda x:recipient.readiness(x)["whatsapp_ready"]),
                       ("Permission recorded",lambda x:False),("Matched website",lambda x:x.get("researched")),
                       ("Contact research",lambda x:recipient.readiness(x)["needs"])]:
        groups[label]=[x for x in businesses if test(x)]
    return groups


def stats(runs):
    return {k:len(v) for k,v in summarize(runs).items()}


def rate(m):
    return f"{100*m['Qualified']/m['Assessed']:.1f}%" if m["Assessed"] else "Unassessed"


def country(code):
    p=pycountry.countries.get(alpha_2=code)
    return p.name if p else code


def reports(db,runs,export,go):
    from activity import local_time
    st.caption("Campaign dates use local time · Results reflect current qualification rules.")
    dates=[date.fromisoformat(local_time(r)[:10]) for r in runs]
    with st.container(border=True):
        a,b,c=st.columns(3)
        span=a.date_input("Date range",(min(dates),max(dates)),format="DD/MM/YYYY",key="report_dates",persist_state="session")
        filters={}
        for col,key,label in [(b,"company","Company profile"),(c,"country","Country")]:
            values=sorted({r["config"][key] for r in runs})
            filters[key]=col.multiselect(label,values,format_func=country if key=="country" else str,placeholder="All",key="report_"+key,persist_state="session")
        a,b,c=st.columns(3)
        filters["category"]=a.multiselect("Industry",sorted({r["config"]["category"] for r in runs}),placeholder="All",key="report_industry",persist_state="session")
        selected=b.multiselect("Service",sorted({o for r in runs for o in offers(r)}),placeholder="All",key="report_service",persist_state="session")
        index={r["id"]:r for r in runs}
        ids=c.multiselect("Campaign",sorted(index,reverse=True),format_func=lambda k:business_tables.campaign_label(index[k]),placeholder="All",key="report_runs",persist_state="session")
    if len(span)!=2:
        return st.info("Choose both dates.")
    runs=[r for r,d in zip(runs,dates) if span[0]<=d<=span[1] and (not ids or r["id"] in ids)
          and all(not v or r["config"][k] in v for k,v in filters.items()) and (not selected or set(selected)&set(offers(r)))]
    if not runs:
        return st.info("No campaigns match. Widen the dates or clear a filter.")
    groups=summarize(runs)
    m={k:len(v) for k,v in groups.items()}
    status=Counter(r["status"] for r in runs)
    line=f"{status['Saved']+status['No matches']} completed   ·   {status['Failed']} failed   ·   {status['Incomplete']} interrupted"
    st.subheader("Sales overview")
    st.caption(line)
    for col,label in zip(st.columns(4),("Saved entries","Unique businesses","Qualified","Research needed")):
        col.metric(label,m[label],border=True)
        if col.button("Inspect "+label.lower(),key="see"+label,width="stretch"):
            st.session_state.inspect_group=label
    st.caption(f"{m['Saved entries']} saved − {m['Excluded listings']} excluded listings − {m['Repeated entries']} repeated entries = {m['Unique businesses']} unique businesses.")
    with st.expander("Inspect underlying records",expanded=bool(st.session_state.get("inspect_group")),key="inspect_records"):
        group=st.selectbox("Record group",list(groups),key="inspect_group")
        items=groups[group]
        if items:
            business_tables.leads(db,index,items,"report-leads")
            by_id={recipient.key(v):v for v in items}
            x=st.selectbox("Open a prospect",list(by_id),format_func=lambda i:f"#{by_id[i]['campaign']} · {by_id[i]['name']} · {by_id[i].get('address','')}",index=None)
            if x is not None:
                st.button("View in Leads",on_click=go,args=("Leads",by_id[x]["campaign"],by_id[x]["source"]))
        else:
            st.caption("No records in this group.")
    st.subheader("Executive summary")
    overview=f"{m['Qualified']} of {m['Assessed']} assessed businesses qualified ({rate(m)}). {m['Unassessed']} remain unassessed."
    st.write(overview)
    actions=[]
    if status["Failed"]+status["Incomplete"]:
        actions.append("Review failed or interrupted searches in Campaigns.")
    if m["Research needed"]+m["Unassessed"]:
        actions.append("Research incomplete records before judging demand.")
    if m["Qualified"]:
        actions.append("Review qualified businesses and confirm permission before outreach.")
    if not actions:
        actions.append("Review the offer and search area.")
    st.info(" ".join(actions))
    companies=sorted({r["config"]["company"] for r in runs})
    prefs=[company.load(db,n) for n in companies]
    scope=str(([r["id"] for r in runs],m,line))
    if drafts.ready() and all(p.get("gemini",True) for p in prefs):
        if st.button("Explain results with Gemini",help="Sends aggregate counts only"):
            result=drafts.performance(m,line)
            if result:
                st.session_state.brief=(scope,result)
            else:
                st.info("AI summary unavailable. The figures above are calculated locally.")
        if st.session_state.get("brief",("",))[0]==scope:
            st.caption("Gemini interpretation · review against the counts")
            st.text(st.session_state.brief[1])
    left,right=st.columns(2)
    with left:
        st.subheader("Research coverage")
        for label in ("Assessed","Matched website","Unassessed","Qualified"):
            total=m["Assessed" if label=="Qualified" else "Unique businesses"]
            st.progress(m[label]/max(1,total),text=f"{label} · {m[label]} of {total}"+(f" ({m[label]/total:.0%})" if total else " · No denominator"))
    with right:
        st.subheader("Contacts & readiness")
        for label in ("Public contacts","Site-confirmed contact","Email ready","WhatsApp ready","Permission recorded","Contact research"):
            st.write(f"**{m[label]}**  {label}")
    st.caption("Email readiness requires qualification and a business-site address. WhatsApp also needs consent. No permissions recorded. Contact groups may overlap.")
    st.subheader("Discovery & campaign performance")
    data=[]
    for r in runs:
        values=stats([r])
        data.append({"ID":r["id"],"Campaign":ui.title(r),"Status":{"Saved":"Completed","Incomplete":"Interrupted"}.get(r["status"],r["status"]),
                     **values,"Qualification":rate(values),"Drafts":sum(map(ui.count,r["leads"])),"Company":r["config"]["company"],
                     "Offers":r["config"]["service"],"Started":local_time(r)})
    import pandas as pd
    frame=pd.DataFrame(data[::-1])
    frame["Run"]="#"+frame.ID.astype(str)
    st.bar_chart(frame,x="Run",y=["Saved entries","Unique businesses","Qualified"],stack=False,color=["#f4c748","#097459","#29483f"],height=245)
    business_tables.campaigns(db,runs,"campaign-performance")
    st.caption("Each campaign counts its own businesses. Qualification uses assessed businesses only. Multi-service campaigns appear under each selected offer.")
    breakdown=[]
    for tab,label,key in zip(st.tabs(["Country","Industry","Service"],key="market_tabs"),["Country","Industry","Service"],["country","category","service"]):
        options=lambda r:offers(r) if key=="service" else [r["config"][key]]
        table=[]
        for value in sorted({v for r in runs for v in options(r)}):
            sub=stats([r for r in runs if value in options(r)])
            title=country(value) if key=="country" else value
            table.append({label:title,"Unique":sub["Unique businesses"],"Assessed":sub["Assessed"],"Qualified":sub["Qualified"],"Rate":rate(sub)})
            breakdown.append(f"{title} · "+(f"{sub['Qualified']} qualified from {sub['Assessed']} assessed" if sub["Assessed"] else "No assessments"))
        with tab:
            st.dataframe([{k:business_tables.files.safe(v) for k,v in item.items()} for item in table],width="stretch",hide_index=True)
            for v in table:
                if v["Assessed"]:
                    st.progress(v["Qualified"]/v["Assessed"],text=f"{v[label]} · {v['Rate']} qualified")
    brand=prefs[0] if len(prefs)==1 else company.defaults("All companies")
    blocks=[(f"{span[0]} to {span[1]} local time",line+" · Campaigns "+", ".join("#"+str(r["id"]) for r in runs)),
            ("Business discovery",f"Saved entries {m['Saved entries']} · Excluded listings {m['Excluded listings']} · Repeats {m['Repeated entries']} · Unique businesses {m['Unique businesses']}"),
            ("Qualification",overview),("Contact readiness","  /  ".join(f"{k} {m[k]}" for k in list(m)[8:13])),
            ("Recommended next steps"," ".join(actions)),("Performance by market and offer","  |  ".join(breakdown))]
    pdf=materials.pdf(dict(name=brand["company"]),dict(company=brand["company"],brand=brand,offers=[],service=""),False,blocks)
    a,b=st.columns(2)

    b.download_button("Download performance PDF",pdf,"performance.pdf","application/pdf",on_click="ignore")
    st.caption("Coming soon · Deliveries, replies, follow-ups, meetings and conversions")
