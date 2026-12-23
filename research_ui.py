"""Small research additions to the existing campaign and lead views."""
import streamlit as st

import drafts
import research
import services
import storage
import widgets
import company


def criteria(defaults=None):
    d=defaults or {}
    with st.expander("Ideal customer & qualification"):
        st.caption("Industry and location come from step 1. Each campaign targets one industry and area.")
        roles=services.names(st.text_input("Preferred buyer roles",d.get("roles",""),placeholder="Owner, Marketing Director"))
        a,b=st.columns(2)
        low=a.number_input("Minimum employees",min_value=0,value=d.get("min_size",0))
        high=b.number_input("Maximum employees",min_value=0,value=d.get("max_size",0))
        st.caption("Zero means no limit. Unknown size or role earns no points. Known sizes outside your range cannot qualify.")
        signals=st.multiselect("Relevant buying signals",research.SIGNALS,default=d.get("signals",research.SIGNALS))
        exclude=services.names(st.text_input("Exclude business names or domains containing",d.get("exclude",""),placeholder="Separate terms with commas"))
        threshold=st.slider("Minimum sales score",1,100,d.get("threshold",60))
        st.caption("Fit 40 · Need 40 · Contacts 20. A score alone cannot qualify a business.")
    return dict(roles=roles,min_size=low,max_size=high,signals=signals,exclude=exclude,threshold=threshold)


def totals(rows,runs):
    unique=list(research.distinct(rows))
    stats=[r["config"].get("research_stats",{}) for r in runs]
    return {"Unique":len(unique),"Researched":sum(bool(x.get("researched")) for x in unique),
            "Qualified":sum(research.qualifies(x) for x in unique),
            "Email":sum(bool(x.get("email")) for x in unique),
            "Public phone":sum(bool(x.get("phone")) for x in unique),
            "WhatsApp links on matched sites":sum(x.get("verification",{}).get("whatsapp_link")=="Business site" for x in unique),
            "Needs research":sum(not x.get("researched") for x in unique),
            "Duplicates skipped":sum(r.get("duplicates",0) for r in stats),
            "Irrelevant or excluded":sum(r.get("irrelevant",0) for r in stats),
            "AI drafts":sum(bool(x.get(field)) for x in rows for field,_ in drafts.CHANNELS.values())}


def report(rows,runs,expanded=True):
    with st.expander("Research results & contact coverage",expanded=expanded):
        values=totals(rows,runs)
        cols=st.columns(2)
        for i,(label,n) in enumerate(values.items()):
            cols[i%2].write(f"**{n}**  {label}")
        st.caption("Researched means a public page matched the listing and location or published contact. WhatsApp counts published business-site links only. Account activity, email delivery and marketing consent are unknown.")


def channel(x,kind):
    field="email" if kind=="Email" else "whatsapp_link"
    if not x.get(field):
        st.caption(f"{kind} contact unavailable · Draft only")
    else:
        st.caption(f"{kind} · "+x.get("verification",{}).get(field,"Public listing")+" · Draft only")


def detail(x,r,db):
    if x.get("sales_score") is None:
        st.caption("No sales assessment is available for this entry.")
        return
    with st.expander("Qualification & sources"):
        if x.get("signals"):
            st.caption("Public announcements are observations. Check dates before assuming the opportunity is current.")
        for key in research.FIELDS:
            widgets.contact(key.replace("_"," ").title()+" · "+x["verification"][key],x.get("sources",{}).get(key),True)
        if x.get("corroboration"):
            widgets.contact("Additional public record",x["corroboration"],True)
        for key,url in x["sources"].items():
            if key not in research.FIELDS:
                widgets.contact(key.title(),url,True)
        st.text("Public buyer roles · "+(" / ".join(x["roles"]) or "Unknown"))
        st.text("Employees · "+str(x["employees"] or "Unknown"))
        for signal in x["signals"].values():
            st.text(signal)
    if x.get("alternatives"):
        with st.expander("Other services to consider"):
            st.caption("Suggestions are separate from this campaign and never added to drafts or scores.")
            if x.get("suggestion"):
                st.text("Gemini suggestion · "+x["suggestion"])
                st.text(x["alternatives"][x["suggestion"]][0])
            elif drafts.ready() and company.load(db,r["config"]["company"]).get("gemini",True) and st.button("Ask Gemini to suggest a service",key=f"suggest{x['campaign']}{x['source']}"):
                choice=drafts.recommend(x["alternatives"])
                if choice:
                    x["suggestion"]=choice
                    storage.save(db,r["id"],{k:v for k,v in x.items() if k!="campaign"})
                    st.rerun()
                else:
                    st.info("No additional recommendation available.")
    technical=x.get("technical_score")
    if technical is not None:
        st.caption(f"Technical audit · {technical}/100 issue points. Higher means more page issues. This is separate from the sales score.")
