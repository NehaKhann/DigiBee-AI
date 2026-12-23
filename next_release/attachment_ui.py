"""Inbox controls. All document sources share one draft-local list."""
import io,re
import streamlit as st
import attachments as store
import drafts,materials,recipient

def manager(db,c,x,prefix):
    company=c["company"]
    key=store.draft(x)
    mb=store.limit(db,company)
    st.subheader("Attachments")
    st.caption(f"Stored locally · {mb} MB per file · 25 MB selected. Only checked files go into the email.")

    offers=materials.offers(x,c)
    with st.expander("Create a brochure or report",key=key+"create"):
        if not offers:
            st.info("No verified service is available for this offer.")
        else:
            ai=False
            if drafts.ready() and c.get("gemini",True):
                ai=st.checkbox("Simulate AI introduction" if c.get("simulated") else "Use Gemini for the introduction",key=key+"ai")
                if ai:
                    st.caption("Uses public names, the service and matched findings only. Review generated wording before use.")
            for report,label in [(False,"Service brochure"),(True,"Personalized report")]:
                choices=materials.recommendations(x,c) if report else offers
                if not choices:
                    st.caption("A report needs findings on a matched business site.")
                    continue
                if st.button("Create "+label.lower(),key=key+label):
                    with st.spinner("Preparing "+label.lower()+"…",show_time=True):
                        intro=""
                        if ai:
                            offer=choices[0]
                            intro=drafts.document_intro(x["name"],company,offer,materials.findings(x,offer) if report else [],materials.benefit(offer),report)
                        if ai and not intro:
                            st.warning("No usable introduction returned. Try again or create a local PDF.")
                        else:
                            data=materials.pdf(x,c,report,intro=intro)
                            friendly=re.sub(r"[^\w-]+","-",x["name"])[:56].strip("-") or "business"
                            filename=f"campaign-{x['campaign']}-{friendly}"+("-review.pdf" if report else "-brochure.pdf")
                            origin=("Simulated AI" if c.get("simulated") else "Gemini")+" introduction" if ai else "Local PDF"
                            store.store(db,x,company,filename,data,origin)
                            st.success("Document ready. Check the file below to include it.")
    with st.expander("Company documents & uploads",key=key+"upload"):
        library=dict(db.execute("SELECT filename,content FROM knowledge_files WHERE company=? ORDER BY filename",(company,)))
        if library:
            name=st.selectbox("Knowledge base",list(library),index=None,key=key+"library")
            if st.button("Add company document",key=key+"add",disabled=not name):
                store.store(db,x,company,name,library[name],"Company copy")
                st.success("Local copy added. Select it below.")
        else:
            st.caption("Add company PDFs in Settings → Knowledge Base.")
        with st.form(key+"uploads",clear_on_submit=True):
            uploads=st.file_uploader("Upload files",type=list(store.MIME),accept_multiple_files=True,max_upload_size=mb,key=key+"uploader")
            st.caption("PDF, JPG, PNG, DOCX, XLSX or PPTX. Upload trusted files only. Files are never sent to Gemini.")
            if st.form_submit_button("Save uploads to draft"):
                with st.spinner("Checking files…"):
                    for file in uploads:
                        try:
                            store.store(db,x,company,file.name,file.getvalue())
                            st.success("Added "+file.name)
                        except ValueError as error:
                            st.warning(str(error))
    change=st.session_state.pop(key+"change",None)
    if change:
        try:
            store.select(db,x,company,*change)
        except ValueError as exc:
            st.warning(str(exc))
    def changed(asset,widget):
        st.session_state[key+"change"]=(asset,st.session_state[widget])
    rows=store.items(db,x)
    for asset,name,data,origin,picked in rows:
        item=key+asset
        ext=name.rsplit(".",1)[1].lower()
        with st.container(border=True):
            col,download,remove=st.columns([3,1,1],vertical_alignment="center")
            with col:
                widget=item+"include"
                st.session_state[widget]=bool(picked)
                st.checkbox("Include "+name,key=widget,on_change=changed,args=(asset,widget))
                st.caption(f"{origin} · {len(data):,} bytes")
            download.download_button("Download",data,name,store.MIME[ext],key=item+"download",on_click="ignore")
            if remove.button("Remove",key=item+"remove",help="Remove this local copy from this draft only"):
                store.select(db,x,company,asset,False,remove=True)
                st.rerun()
            if ext in ("pdf","png","jpeg","jpg"):
                with st.expander("Preview "+name,key=item+"preview",on_change="rerun") as preview:
                    if preview.open:
                        with st.spinner("Opening preview…"):
                            if ext=="pdf":
                                st.caption("First three pages at most")
                                for image in materials.previews(data):
                                    st.image(image,width="stretch")
                            else:
                                st.image(io.BytesIO(data),width="stretch")
            else:
                st.caption("Download to review in your Office application.")
    chosen=store.selected(db,x,company)
    st.caption(f"{len(chosen)} selected · {sum(map(len,chosen.values())):,} bytes" if chosen else "No files selected · Message only")
    return chosen
