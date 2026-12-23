import streamlit as st
import services as catalog
from presentation import FINDINGS


def choose(profile):
    options=list(dict.fromkeys(catalog.options(profile)))
    company=profile["company"]
    offers=st.multiselect("Services or products",options,default=["SEO"] if "SEO" in options else options[:1],
                          format_func=catalog.label if company=="DigiBee" else lambda n:"Custom · "+n,key="offers_"+company,
                          placeholder="Search by service or category")
    offers=[name for name in offers if name in options]
    st.caption("Choose one or more offers. Add custom services in Settings.")
    manual=[name for name in offers if catalog.checks(name)==["review"]]
    if manual:
        st.info("Manual review required for "+", ".join(manual)+". Public HTML cannot verify these needs. They won’t earn points or generate pitches.")
    if any(name not in catalog.CATALOG for name in offers):
        st.caption("Custom offers use exact mentions in the page text as discussion points only.")
    sources={name:catalog.CATALOG[name][1] for name in offers if name in catalog.CATALOG and company=="DigiBee"}
    if sources:
        with st.expander("Service sources"):
            for name,url in sources.items():
                st.markdown(f"[{name}]({url})")
    return offers,sources


def catalogue():
    with st.expander("Verified services and sources"):
        st.caption("DigiBee includes these offers automatically. The secondary site identifies itself as Kash Designs. Confirm the delivery team before using its offers.")
        for group in dict.fromkeys(v[0] for v in catalog.CATALOG.values()):
            st.markdown(f"**{group}**")
            for url in dict.fromkeys(v[1] for v in catalog.CATALOG.values() if v[0]==group):
                items=[k for k,v in catalog.CATALOG.items() if v[:2]==(group,url)]
                st.write(" · ".join(items))
                st.caption(url)


def findings(x):
    if "evidence" not in x:
        for finding in x["findings"].split(" | "):
            st.text(FINDINGS.get(finding,finding or "No issues found in these checks."))
        return
    for offer,observations in x["evidence"].items():
        st.text(offer)
        for finding in observations:
            st.text(FINDINGS.get(finding,finding))
    if not x["evidence"]:
        st.caption("No matching evidence for the selected services on this page.")
    else:
        st.caption("These observations apply to the checked page only. Confirm the business need before outreach.")
