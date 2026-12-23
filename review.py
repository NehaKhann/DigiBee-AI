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


def totals(rows):
    states=[recipient.readiness(x) for x in research.distinct(rows)]
    return {label:sum(r[flag] for r in states) for label,flag in [
        ("Email ready","email_ready"),("WhatsApp ready","whatsapp_ready"),("Needs contact research","needs")]}


def metrics(rows):
    for col,(label,value) in zip(st.columns(3),totals(rows).items()):
        col.metric(label,value,border=True)
    st.caption("Email ready means qualified with a business-site email. WhatsApp also requires consent. Contact research covers missing or unverified campaign channels. No sending is enabled.")


def contacts(x):
    state=recipient.readiness(x)
    widgets.clipboard()
    widgets.public_contacts(x)
    for col,(label,flag) in zip(st.columns(2),[("Email","email"),("WhatsApp","whatsapp")]):
        ready=state[flag+"_ready"]
        why="Ready for review" if ready else ("Contact verification required" if not state[flag] else
             ("Consent required" if flag=="whatsapp" else "Sales review required"))
        col.badge(label+" · "+why,color="green" if ready else "orange")
        col.caption("Draft prepared — contact details required." if x.get("draft" if flag=="email" else "whatsapp_draft") and not state[flag]
                    else "Draft available" if x.get("draft" if flag=="email" else "whatsapp_draft") else "No draft")
    st.caption("Outreach permission · Unconfirmed. Site publication does not prove delivery, account activity or consent.")


def calculation(x):
    with st.expander("How the sales score was calculated"):
        fit=[("Industry and area from public listing",30,x.get("provider")!="Manual"),
             ("Website identity matched",5,x.get("identity_verified")),
             ("Requested buyer role matched",3,any("buyer role matches" in r for r in x["rationale"])),
             ("Employee count verified and in range",2,any("employee count fits" in r for r in x["rationale"]))]
        for name,maximum,yes in fit:
            st.caption(f"{name} · {maximum if yes else 0} of {maximum}"+("" if yes else " · Unconfirmed or unmatched"))
        for item,n in x.get("need_points",{}).items():
            st.text(f"{n} points before cap · {ui.FINDINGS.get(item,item)}")
        st.caption("Need is capped at 40. Repeated findings count once. One minor page issue cannot qualify a business.")
        for field,n in (("email",10),("phone",5),("whatsapp_link",5)):
            site=x["verification"].get(field)=="Business site"
            points=(n if site else 0 if field=="whatsapp_link" else n//2) if x.get(field) else 0
            st.caption(f"{field.replace('_link','').title()} · {points} of {n} · "+x["verification"].get(field,"Unknown"))
        for reason in x["rationale"]:
            st.text(re.sub(r" \(\+\d+\)","",reason))


def lead(x,r,db,go):
    evidence=x.get("sales_evidence",{})
    offer=next(iter(evidence),None)
    facts=[ui.FINDINGS.get(f,f) for f in x.get("need_points",{})]
    good=research.qualifies(x)
    assessed=x.get("sales_score") is not None
    if assessed:
        st.metric("Sales score",f"{x['sales_score']} / 100",border=True)
        st.caption(f"Campaign threshold · {x['threshold']}/100 · "+("Strong evidence" if good else "Limited evidence" if x.get("researched") else "Further research required"))
    if x.get("qualified") and not good:
        st.warning("Originally qualified. The saved score is unchanged, but a single minor finding now requires further research.")
    st.text("Recommended service · "+(offer or "Confirm the need first"))
    st.text(facts[0] if facts else "No verified opportunity for this offer yet.")
    if facts and drafts.ready() and company.load(db,r["config"]["company"]).get("gemini",True):
        key="summary_"+recipient.key(x)
        if st.button("Summarize opportunity with Gemini",key="ask_"+key):
            s=drafts.summary(x["name"],offer,facts)
            if s:
                st.session_state[key]=s
            else:
                st.info("Summary unavailable. Review the observations above.")
        if st.session_state.get(key):
            st.caption("Gemini summary · Review against the evidence")
            st.text(st.session_state[key])
    st.subheader("Contacts & readiness")
    contacts(x)
    widgets.contact("Address",x.get("address"))
    st.subheader("Sales qualification")
    if assessed:
        for label,k,n,why in [
            ("Customer fit","fit",40,"Industry, location, identity, buyer role and team size"),
            ("Verified business need","need",40,"Distinct observations tied to the selected services"),
            ("Contactability","contact_points",20,"Matched website contacts earn more than directory listings")]:
            st.progress(x[k]/n,text=f"{label} · {x[k]}/{n}")
            st.caption(why)
        calculation(x)
    else:
        st.info("No sales assessment recorded.")
    st.subheader("Business opportunities")
    if x.get("score") is not None:
        if not x.get("identity_verified"):
            st.warning("Website identity unconfirmed. These observations require review.")
        service_ui.findings(x)
    else:
        st.info("Website check unavailable. This does not establish a business problem.")
    st.subheader("Recommended next action")
    st.write("Confirm another relevant need before approaching this business." if not good else
             "Find and verify the missing campaign contact on an official page." if recipient.readiness(x)["needs"] else
             "Review the message and confirm permission for each channel.")
    if good or ui.count(x):
        st.button("Open in Inbox",key="inbox_"+recipient.key(x),on_click=go,args=("Inbox",x["campaign"],x["source"]))
    st.subheader("Supporting evidence & sources")
    widgets.contact("Listing source",x["source"],True)
    widgets.contact("Checked page",x.get("final_url"),True)
    if not x.get("website"):
        st.info("Website unknown. Verify whether the business needs a website before proposing development.")
    if x.get("firecrawl_pages"):
        st.caption(f"Firecrawl reviewed {len(x['firecrawl_pages'])} pages. Technical checks used local HTML.")
        for observation,info in x.get("observed_workflows",{}).items():
            st.text(observation)
            widgets.contact(", ".join(info["offers"]),info["source"],True)
    for url in x.get("checked_pages",[])[1:]:
        widgets.contact("Supporting page",url,True)
    for url in x.get("social_links",[]):
        widgets.contact("Published social link",url,True)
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
