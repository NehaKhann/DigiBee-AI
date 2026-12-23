import re
import streamlit as st
import drafts
import recipient
import research
import presentation as ui
import widgets
import research_ui
import company
import service_ui
from html import escape


def scorecard(x,compact=False):
    score=x.get("sales_score")
    if score is None:
        st.caption("Sales assessment pending")
        return
    good=research.qualifies(x)
    threshold=x.get("threshold")
    status="Qualified" if good else "More research needed" if not x.get("researched") or not research.meaningful(x.get("need_points",{})) else "Below criteria"
    sections=[]
    for label,k,n,why in [
        ("Customer fit","fit",40,"Match with your audience and location"),
        ("Verified business need","need",40,"Evidence tied to your selected services"),
        ("Contactability","contact_points",20,"Published business contact details")]:
        value=x.get(k)
        if not isinstance(value,(float,int)):
            continue
        explanation="" if compact else f"<small>{why}</small>"
        sections.append(f'<div><div style="display:flex;justify-content:space-between;gap:8px"><span>{label}</span><b>{value}/{n}</b></div><div style="height:7px;background:#e2ece9;border-radius:10px;margin:5px 0"><div style="width:{min(100,max(0,value/n*100))}%;height:100%;border-radius:10px;background:{"#d69909" if k=="need" else "#087567"}"></div></div>{explanation}</div>')
    size=82 if compact else 114
    st.html(f"""<section class="beeScore" style="display:flex;flex-wrap:wrap;align-items:center;gap:16px;color:#174c42;padding:14px;border-radius:16px;background:#f5faf8">
      <div style="width:{size}px;height:{size}px;border-radius:50%;background:conic-gradient({'#087567' if good else '#e7b63c'} {int(score)}%,#deebe6 0);display:grid;place-items:center">
      <div style="width:84%;height:84%;border-radius:50%;display:grid;place-content:center;text-align:center;background:white;line-height:1.12"><b style="font-size:{size//3}px">{int(score)}</b><small>of 100</small></div></div>
      <div style="flex:1 1 110px"><small>Sales score</small><br><strong>{status}</strong><br><small>Threshold {escape(str(threshold)) if threshold is not None else 'unknown'}</small></div>
      <div style="flex:4 1 295px;display:grid;gap:10px;font-size:14px">{''.join(sections)}</div></section>""")


def channel_status(x,kind):
    field="email" if kind=="Email" else "whatsapp_link"
    if not x.get(field):
        return "Email address missing" if kind=="Email" else "WhatsApp contact missing"
    if not recipient.verified(x,field):
        return kind+" verification needed"
    if kind=="WhatsApp":
        return "WhatsApp verified · consent required"
    return "Email verified · ready for review" if research.qualifies(x) else "Email verified · sales review needed"


def channels(x):
    for col,(kind,body) in zip(st.columns(2),[("Email","draft"),("WhatsApp","whatsapp_draft")]):
        col.caption(channel_status(x,kind)+" · "+("Draft available" if x.get(body) else "No draft"))


def totals(rows):
    states=[recipient.readiness(x) for x in research.distinct(rows)]
    return {label:sum(r[flag] for r in states) for label,flag in [
        ("Email ready","email_ready"),("WhatsApp ready","whatsapp_ready"),("Needs contact research","needs")]}


def metrics(rows):
    for col,(label,value) in zip(st.columns(3),totals(rows).items()):
        col.metric(label,value,border=True)
    st.caption("Email ready means qualified with a business-site email. WhatsApp also requires consent. Contact research covers missing or unverified campaign channels. No sending is enabled.")


def contacts(x):
    widgets.clipboard()
    widgets.public_contacts(x)
    channels(x)
    st.caption("Outreach permission · Unconfirmed. Site publication does not prove delivery, account activity or consent.")


def calculation(x,context="detail"):
    with st.expander("How the sales score was calculated",key="score_"+context+"_"+recipient.key(x)):
        fit=[("Industry and area from public listing",30,x.get("provider")!="Manual"),
             ("Website identity matched",5,x.get("identity_verified")),
             ("Requested buyer role matched",3,any("buyer role matches" in r for r in x["rationale"])),
             ("Employee count verified and in range",2,any("employee count fits" in r for r in x["rationale"]))]
        for name,maximum,yes in fit:
            st.caption(f"{name} · {maximum if yes else 0} of {maximum}"+("" if yes else " · Unconfirmed or unmatched"))
        for item,n in x.get("need_points",{}).items():
            st.text(f"{n} points before cap · {ui.FINDINGS.get(item,item)}")
        st.caption("Repeated findings count once. New assessments award at most 15 points for minor website checks alone. These checks cannot qualify a business without stronger evidence.")
        for field,n in (("email",10),("phone",5),("whatsapp_link",5)):
            site=x["verification"].get(field)=="Business site"
            points=(n if site else 0 if field=="whatsapp_link" else n//2) if x.get(field) else 0
            st.caption(f"{field.replace('_link','').title()} · {points} of {n} · "+x["verification"].get(field,"Unknown"))
        for reason in x["rationale"]:
            st.text(re.sub(r" \(\+\d+\)","",reason))


def observations(x):
    groups={}
    for source in ("sales_evidence","evidence"):
        for service,items in x.get(source,{}).items():
            for item in items:
                groups.setdefault(item,set()).add(service)
    for item,info in x.get("observed_workflows",{}).items():
        groups.setdefault(item,set()).update(info.get("offers",[]))
    signals={v:k for k,v in x.get("signals",{}).items()}
    for item,offers in groups.items():
        kind=signals.get(item)
        url=x.get("observed_workflows",{}).get(item,{}).get("source") or (x.get("sources",{}).get(kind) if kind else x.get("final_url"))
        impact,solution="Business impact is unknown.","Check whether this affects customers before proposing work."
        for term,a,b in [
            ("h1","Visitors may find the page topic harder to identify.","Check the visible heading and add a clear main heading if needed."),
            ("description","Search previews may show an unintended summary.","Review the page summary and write an accurate description."),
            ("title","Visitors may find the page harder to recognise in browser tabs.","Check the title against the actual service and location."),
            ("image","Visitors using screen readers may miss image context.","Check meaningful images for useful descriptions."),
            ("booking","Customers may need help completing a booking.","Walk through the booking process and confirm any friction.")]:
            if term in item.lower():
                impact,solution=a,b
                break
        if kind:
            impact,solution="The request may no longer be current.","Verify the date, scope and whether the announcement still applies."
        yield item,sorted(offers),url,impact,solution


def lead(x,r,db,go):
    evidence=x.get("sales_evidence",{})
    offer=next(iter(evidence),None)
    facts=[ui.FINDINGS.get(f,f) for f in x.get("need_points",{})]
    good=research.qualifies(x)
    assessed=x.get("sales_score") is not None
    scorecard(x)
    if assessed:
        calculation(x)
    if x.get("qualified") and not good:
        st.warning("Historical score preserved. Minor website issues alone need more research under current criteria.")
    st.text("Recommended service · "+offer if good and offer else "Confirm the business need before recommending a service.")
    if facts and drafts.ready() and company.load(db,r["config"]["company"]).get("gemini",True):
        key="summary_"+recipient.key(x)
        if st.button("Summarize opportunity with Gemini",key="ask_"+key):
            s=drafts.summary(x["name"],offer,facts)
            if s:
                st.session_state[key]=s
            else:
                st.info("Summary unavailable. Review the observations above.")
        if st.session_state.get(key):
            st.caption("Simulated summary" if r["config"].get("simulated") else "Gemini summary · Review against the evidence")
            st.text(st.session_state[key])
    st.subheader("Contacts & readiness")
    contacts(x)
    widgets.contact("Address",x.get("address"))
    st.subheader("Business opportunities")
    sources={}
    def cite(url,label):
        if url:
            sources.setdefault(url,[]).append(label)
    cite(x.get("source"),"Listing")
    cite(x.get("final_url"),"Checked page")
    findings=list(observations(x))
    if not findings:
        if x.get("findings"):
            service_ui.findings(x)
        else:
            st.info("No matching finding recorded. An unchecked website does not prove a business need.")
    for i,(item,offers,url,impact,solution) in enumerate(findings,1):
        cite(url,f"Finding {i}")
        with st.container(border=True):
            st.text(f"{i}. "+ui.FINDINGS.get(item,item))
            st.caption("Evidence · "+item+(" · See sources below" if url else " · Source not recorded"))
            st.write("**Potential impact**",impact)
            st.write("**Suggested check**",solution)
            st.text("Related services · "+(", ".join(offers) or "Not established"))
    st.subheader("Recommended next action")
    if not x.get("identity_verified"):
        st.write("Match the website to the listing using the business address or a published phone number.")
    elif not good:
        st.write(findings[0][-1] if findings else "Check the official services page for a need tied to this campaign.")
    else:
        for channel in drafts.selected(r["config"]):
            status=channel_status(x,channel)
            st.write(status+" · "+("Check the official contact page." if "missing" in status or "verification" in status else "Review the draft and record permission before any outreach."))
    if good or ui.count(x):
        st.button("Open in Inbox",key="inbox_"+recipient.key(x),on_click=go,args=("Inbox",x["campaign"],x["source"]))
    st.subheader("Supporting evidence & sources")
    from activity import local_time
    st.caption(("Website matched" if x.get("identity_verified") else "Website unconfirmed")+" · "+
               ("Simulated research" if r["config"].get("simulated") else x.get("extra_provider") or ("Local website checks" if x.get("checked_at") else "Provider unknown"))+
               " · "+(local_time(dict(r,started=x["checked_at"])) if x.get("checked_at") else "Date unavailable"))
    for field,url in x.get("sources",{}).items():
        cite(url,field.replace("_"," ").title())
    cite(x.get("corroboration"),"Additional record")
    for field,title in [("checked_pages","Checked page"),("social_links","Social profile"),("firecrawl_pages","Research page")]:
        for url in x.get(field,[]):
            if isinstance(url,str):
                cite(url,title)
    for url,labels in sources.items():
        widgets.contact(" · ".join(dict.fromkeys(labels)),url,True)
    research_ui.detail(x,r,db)
    st.text(x["attribution"])
    with st.expander("Advanced Diagnostics"):
        st.caption("Prospect ID")
        st.text(recipient.key(x))
        st.text(x["audit"])
        if not x.get("page_checks"):
            st.caption("Extended checks unavailable for this record.")
        for label,value in x.get("page_checks",{}).items():
            st.text(f"{label} · {value}")
