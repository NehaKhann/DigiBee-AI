import base64
import streamlit as st
import company
import services
import storage
import research


def show(db,profiles,integrations):
    s=st.session_state
    names=sorted(profiles,key=str.casefold)
    create=st.radio("Company profiles",["Edit profile","New profile"],horizontal=True,label_visibility="collapsed")=="New profile"
    if create:
        with st.form("create"):
            name=st.text_input("Company name").strip()
            offers=services.names(st.text_area("Custom services · one per line"))
            if st.form_submit_button("Create profile",type="primary"):
                if not name or not offers or name.casefold() in {n.casefold() for n in names}:
                    return st.error("Use a new company name and add a service.")
                storage.profile(db,dict(company=name,services=", ".join(offers),knowledge=""))
                s.company=name
                st.success("Profile created. Choose Edit profile to add company details.")
        return
    name=st.selectbox("Select company",names,index=names.index(s.get("company",names[0])))
    p=profiles[name]
    b=company.load(db,name)
    key=name+"::"
    st.caption("Save each section before switching company. Private notes and uploads stay on this computer.")
    sections=st.tabs(["Company Profile","Services","Branding","Knowledge Base","AI & Integrations","Automation Preferences"],key=key+"settings")
    def commit(*fields):
        # Never persist values submitted by a different form, including rejected inputs.
        updated=company.load(db,name)
        updated.update({field:b[field] for field in fields if field in b})
        with st.spinner("Saving company settings…"):
            company.save(db,updated)
        s.company=name
        st.success("Saved for "+name)
    with sections[0],st.form(key+"profile"):
        b["tagline"]=st.text_input("Tagline",b.get("tagline",""))
        b["description"]=st.text_area("Business description",b.get("description",""))
        sites=st.text_area("Official websites · one per line","\n".join(b["sites"]))
        b["address"]=st.text_input("Business address",b.get("address",""))
        for col,k,label in zip(st.columns(3),["email","phone","whatsapp"],["Business email","Phone","WhatsApp link"]):
            b[k]=col.text_input(label,b.get(k,""))
        if st.form_submit_button("Save company profile",type="primary"):
            b["sites"]=[v.strip() for v in sites.splitlines() if v.strip()]
            if not all(company.valid(u) for u in b["sites"]) or (b["whatsapp"] and not company.valid(b["whatsapp"])):
                st.error("Use public web links beginning with https:// without tracking or sign-in information.")
            else:
                commit("tagline","description","sites","address","email","phone","whatsapp")
    with sections[1],st.form(key+"services"):
        disabled=[]
        known=set()
        if name=="DigiBee":
            known={v.casefold() for v in services.CATALOG}
            st.caption("169 distinct catalogue options · WordPress includes WordPress website development. The secondary site uses Kash Designs branding. Confirm fulfilment before quoting.")
            for group in dict.fromkeys(v[0] for v in services.CATALOG.values()):
                nameset=[n for n,v in services.CATALOG.items() if v[0]==group and n!="WordPress website development"]
                with st.expander(f"{group} · {len(nameset)}"):
                    for url in dict.fromkeys(services.CATALOG[n][1] for n in nameset):
                        st.markdown(f"[{'DigiBee' if url.startswith(services.D) else 'KL Freelance Designer'} · verified source]({url})")
                        for n in nameset:
                            if services.CATALOG[n][1]==url and not st.checkbox(n,n not in b["disabled"],key=key+"enable"+n):
                                disabled.append(n)
        extras=[v for v in services.names(p["services"]) if v.casefold() not in known]
        custom=services.names(st.text_area("Custom services · company supplied, one per line","\n".join(extras)))
        off=st.multiselect("Disabled custom services",extras,[v for v in extras if v in b["disabled"]])
        if st.form_submit_button("Save services",type="primary"):
            custom=[v for v in custom if v.casefold() not in known]
            b["disabled"]=disabled+[v for v in off if v in custom]
            existing=[v for v in services.names(p["services"]) if v.casefold() in known]
            storage.profile(db,dict(p,services=", ".join(existing+custom)))
            s.pop("offers_"+name,None)
            commit("disabled")
    with sections[2],st.form(key+"branding"):
        current=company.brand(dict(company=name,brand=b))
        if current.get("logo"):
            st.image(base64.b64decode(current["logo"]),width=165)
        upload=st.file_uploader("Company logo · PNG or JPEG",type=["png","jpg","jpeg"],key=key+"logo")
        a,d=st.columns(2)
        b["primary"]=a.color_picker("Primary colour",b["primary"])
        b["accent"]=d.color_picker("Accent colour",b["accent"])
        st.caption("Choose a dark primary colour for white headings and a lighter accent.")
        if st.form_submit_button("Save branding",type="primary"):
            try:
                if upload:
                    b["logo"]=company.logo(upload.getvalue())
                commit("logo","primary","accent")
            except (ValueError,OSError):
                st.error("Choose a valid PNG or JPEG up to 12 megapixels.")
    with sections[3]:
        import attachments
        with st.form(key+"knowledge"):
            mb=st.number_input("Inbox attachment limit per file (MB)",1,20,attachments.limit(db,name),help="Up to 25 MB of selected files per email, before encoding.")
            st.caption("Local reference only. These fields and files are never included in Gemini requests.")
            for field,title in [("descriptions","Service descriptions"),("portfolio","Portfolio"),("faq","Frequently asked questions")]:
                b[field]=st.text_area(title,b.get(field,""))
            file=st.file_uploader("Existing company brochure · PDF up to 10 MB",type=["pdf"],key=key+"file")
            if st.form_submit_button("Save knowledge base",type="primary"):
                try:
                    if file:
                        company.save_document(db,name,file)
                    with db:
                        db.execute("INSERT OR REPLACE INTO inbox_limits VALUES(?,?)",(name,mb))
                    commit("descriptions","portfolio","faq")
                except ValueError as error:
                    st.error(str(error))
        for filename,data in db.execute("SELECT filename,content FROM knowledge_files WHERE company=?",(name,)):
            st.download_button("Download "+filename,data,filename,"application/pdf",key=key+"doc"+filename,on_click="ignore")
    with sections[4]:
        with st.form(key+"writing"):
            st.caption("Only enter approved public information here. These instructions accompany new Gemini drafts.")
            knowledge=st.text_area("Approved public company information",p["knowledge"])
            b["language"]=st.text_input("Communication language",b["language"])
            b["tone"]=st.text_input("Tone",b["tone"])
            b["signature"]=st.text_area("Email signature · added locally",b["signature"])
            if st.form_submit_button("Save writing preferences",type="primary"):
                storage.profile(db,dict(p,knowledge=knowledge))
                commit("language","tone","signature")
        integrations(name)
        import email_review
        email_review.preferences(db,name)
        with st.expander("Local workflow activity"):
            st.caption("Manual previews only · no schedule or external sending")
            rows=db.execute("""SELECT w.ticket AS reference,w.stage,w.run AS campaign,s.status,s.updated
                FROM workflow_requests w JOIN workflow_state s ON w.ticket=s.ticket
                JOIN runs r ON r.id=w.run WHERE json_extract(r.config,'$.company')=?
                ORDER BY s.updated DESC LIMIT 30""",(name,)).fetchall()
            if rows:
                st.dataframe([dict(row) for row in rows],hide_index=True)
            else:
                st.caption("No workflow previews recorded.")

    with sections[5],st.form(key+"defaults"):
        st.subheader("Ideal customer defaults")
        b["roles"]=st.text_input("Preferred buyer roles",b.get("roles",""))
        b["exclude"]=st.text_input("Exclude business names or domains",b.get("exclude",""))
        a,d=st.columns(2)
        b["min_size"]=a.number_input("Minimum employees",0,value=b.get("min_size",0))
        b["max_size"]=d.number_input("Maximum employees · 0 for unlimited",0,value=b.get("max_size",0))
        b["signals"]=st.multiselect("Buying signals",research.SIGNALS,b.get("signals",research.SIGNALS))
        b["threshold"]=st.slider("Qualification threshold",1,100,b["threshold"])
        st.subheader("Future outreach · inactive")
        st.caption("Preferences only. Nothing is scheduled or sent. Permission checks remain mandatory.")
        b["limit"]=st.number_input("Daily outreach limit",0,value=b.get("limit",0))
        b["approval"]=st.checkbox("Require individual approval",b.get("approval",True))
        b["followups"]=st.number_input("Maximum follow-ups",0,value=b.get("followups",0))
        b["interval"]=st.number_input("Days between follow-ups",1,value=b.get("interval",7))
        if st.form_submit_button("Save preferences",type="primary"):
            if b["max_size"] and b["min_size"]>b["max_size"]:
                st.error("Maximum size must be at least the minimum.")
            else:
                commit("roles","exclude","min_size","max_size","signals","threshold","limit","approval","followups","interval")


def cards(db,name):
    import providers
    prefs=company.load(db,name)
    st.subheader("Integrations")
    for i,pair in enumerate([("Gemini","Apify"),("Firecrawl","n8n"),("Email provider","WhatsApp Business"),("Google Calendar","Google Sheets"),("WordPress","Customer dashboard")]):
        for col,provider in zip(st.columns(2),pair):
            with col,st.container(border=True):
                st.markdown("**"+provider+"**")
                if provider not in providers.KEYS:
                    if provider=="n8n":
                        st.caption("Live automation editor · local loopback")
                        st.link_button("Open n8n workflows", "http://127.0.0.1:5678", width="stretch")
                        st.caption("12 workflows imported · master review + send stages disabled")
                    else:
                        st.caption({"Email provider":"Offline email tests available"}.get(provider,"Planned · unavailable"))
                    continue
                is_ai=provider=="Gemini"
                flag="gemini" if is_ai else provider
                available=providers.configured(provider)
                k=name+"_"+provider
                enabled=st.toggle("Enable "+provider,value=prefs.get(flag,is_ai) and available,key=k,disabled=not available)
                if available and enabled!=prefs.get(flag,is_ai):
                    prefs[flag]=enabled
                    company.save(db,prefs)
                state=st.session_state.gemini if is_ai else st.session_state.get("state"+k,"Available")
                if provider=="Firecrawl" and state=="Available" and providers.firecrawl_client.snapshot(db):
                    state="Connected at last check"
                st.caption("Not configured" if not available else state if enabled else "Disabled")
                if provider=="Apify" and available:
                    if providers.dataset():
                        st.caption("Existing dataset · read only")
                    elif providers.apify_actor.PIN.exists():
                        st.caption("Private OpenStreetMap Actor · new dataset per search")
                    else:
                        st.caption("Token configured · private Actor setup required. Public maps remain available.")
                if not is_ai:
                    if provider=="Firecrawl":
                        fc=providers.firecrawl_client
                        u,d,cycle,cap=fc.usage(db)
                        st.caption(f"Credit reservations · {u}/{d} today (UTC) · {cycle}/{cap} this cycle")
                        with st.expander("Shared Firecrawl limits"):
                            with st.form("fc_budget"):
                                daily=st.number_input("Daily credits",0,50,d)
                                monthly=st.number_input("Credits per billing cycle",0,500,cap)
                                st.caption("Shared by every profile. Zero pauses external research. Apify stays separate.")
                                if st.form_submit_button("Save limits"):
                                    try:
                                        fc.set_limits(db,daily,monthly)
                                        st.rerun()
                                    except ValueError as error:
                                        st.error(str(error))
                        info=fc.snapshot(db)
                        if info:
                            st.caption(f"Last balance · {info['remaining']:,} remaining · {info['plan']:,} plan credits")
                            st.caption(f"Checked {info['checked'][:16].replace('T',' ')} UTC · Resets {info['end'][:10]}")
                        if u>=d or cycle>=cap:
                            st.info("Local research only until the limit resets.")
                    else:
                        st.caption(f"{providers.used(db,provider)} provider operations today · UTC")
                    paused=provider=="Firecrawl" and (u>=d or cycle>=cap)
                    if st.button("Test "+provider,disabled=not enabled or paused,key="test"+k):
                        try:
                            with st.spinner("Checking "+provider+"…",show_time=True):
                                result=providers.call(db,provider,test=True)
                            ok=isinstance(result,list) if provider=="Apify" else result.get("success")
                            st.session_state["state"+k]="Connected" if ok else "Check setup"
                        except Exception:
                            st.session_state["state"+k]="Check access or usage limit"
                        st.rerun()
    with st.expander("Advanced provider setup"):
        st.caption("Credentials stay in the local .env file. Connection tests do not launch Actors. Failed requests keep their reservation.")
