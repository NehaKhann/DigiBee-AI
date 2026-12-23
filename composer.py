import io
import re
import zipfile
from html import escape
import streamlit as st
import drafts
import materials
import recipient
import widgets


def saved(db,x,kind):
    row=db.execute("SELECT original,body,revision FROM draft_edits WHERE run=? AND identity=? AND channel=?",
                   (x["campaign"],x["source"],kind)).fetchone()
    if row and row[0]==recipient.message_id(x,kind,x[drafts.CHANNELS[kind][0]]) and recipient.matches(x,row[1]):
        return row[1],row[2]
    return "",0


def save_edit(db,x,kind,text,revision):
    with db:
        db.execute("BEGIN IMMEDIATE")
        original=x.get(drafts.CHANNELS[kind][0])
        if not original or not recipient.bound(db,x) or not recipient.matches(x,text) or saved(db,x,kind)[1]!=revision:
            raise ValueError("This draft changed. Refresh and check the business before saving.")
        db.execute("INSERT OR REPLACE INTO draft_edits(run,identity,channel,original,body,revision) VALUES(?,?,?,?,?,?)",
                   (x["campaign"],x["source"],kind,recipient.message_id(x,kind,original),text,revision+1))


def split(text):
    header=re.match(r"^\s*\**Subject\s*:\**\s*([^\r\n]+)",text,re.I)
    return (header[1].strip("* "),text[header.end():].strip()) if header else ("",text)


def documents(x,c,k,prefix,files):
    if not materials.offers(x,c):
        st.caption("Brochures require a verified DigiBee offer.")
        return
    st.markdown("**Optional attachments**")
    st.caption("Leave both off for a lightweight first email. Selected PDFs go into the download package only.")
    for report,label in [(False,"Service brochure"),(True,"Personalized report")]:
        if report and not materials.recommendations(x,c):
            st.caption("Report unavailable without findings from a matched site and a verified offer.")
            continue
        if st.checkbox(label,key=k+label):
            with st.spinner("Preparing your document…",show_time=True):
                data=materials.pdf(x,c,report)
            filename=prefix+("-review.pdf" if report else "-brochure.pdf")
            files[filename]=data
            with st.expander("Preview "+label.lower()):
                for image in materials.previews(data):
                    st.image(image,width="stretch")
            st.download_button("Download "+label.lower(),data,filename,"application/pdf",key=k+filename,on_click="ignore")


def compose(x,c,kind,db):
    key=recipient.key(x)
    k=key+kind
    prefix=f"campaign-{x['campaign']}-{key[:12]}"
    bodyfield,status=drafts.CHANNELS[kind]
    original=x[bodyfield]
    if not recipient.matches(x,original):
        st.warning("The draft does not identify this exact business. Check the original record before use.")
        with st.expander("Advanced Diagnostics"):
            st.text(x.get(status,""))
        return
    state=st.session_state
    signature=c.get("brand",{}).get("signature","") if kind=="Email" else ""
    restored,version=saved(db,x,kind)
    state.setdefault("version_"+k,version)
    baseline=restored or original
    if kind=="Email" and signature:
        title,content=split(baseline)
        if content.endswith(signature):
            content=content[:-len(signature)].rstrip()
        baseline="Subject: "+title+"\n\n"+content
    working=state.setdefault("work_"+k,baseline)
    if working!=original:
        st.caption("Working copy · Original preserved")
    st.caption("Edits stay in this session. Download or copy before refreshing.")
    if re.search(r"\brank(?:ing)?s?\b|\bguarantee\w*",working,re.I):
        st.warning("Review the wording before use. Page checks cannot establish rankings or promise outcomes.")
    if c.get("gemini",True) and drafts.ready() and x.get("qualified"):
        if st.button("Regenerate "+kind+" with Gemini",key=k+"regen"):
            if not recipient.bound(db,x):
                st.error("The business record changed. Refresh to continue.")
                return
            with st.spinner("Writing a revised message…",show_time=True):
                new,reason=drafts.draft(c,x,kind)
            if new and recipient.matches(x,new):
                working=state["work_"+k]=new+("\n\n"+signature if signature else "")
                for part in ("subject","body"):
                    state.pop(k+part,None)
            else:
                st.warning("No matching replacement was produced. Your previous draft is unchanged.")
                with st.expander("Generation details"):
                    st.text(reason)
    subject,body=split(working) if kind=="Email" else ("",working)
    if kind=="Email":
        subject=st.text_input("Subject",subject,key=k+"subject")
    body=st.text_area("Message",body,height=190,key=k+"body")
    text=f"Subject: {subject}\n\n{body}" if kind=="Email" else body
    state["work_"+k]=text
    revision=recipient.message_id(x,kind,text)
    with st.expander("Advanced message details"):
        st.text(revision)
    if not body.strip() or not recipient.matches(x,text) or (kind=="Email" and not subject.strip()):
        st.warning("Include the selected business name and complete all fields to preview or download.")
        return
    if st.button("Save draft",key=k+"save",disabled=restored==text):
        try:
            with st.spinner("Saving your changes…"):
                save_edit(db,x,kind,text,state["version_"+k])
            state["version_"+k]+=1
            st.success("Draft saved for this business.")
        except ValueError as exc:
            st.warning(str(exc))
            return
    if kind!="Email":
        widgets.message(kind,text)
        st.download_button("Download WhatsApp",text,prefix+"-WhatsApp.txt",key=k+"download",on_click="ignore")
        return
    files={prefix+".txt":text.encode("utf-8")}
    dirty=bool(restored and text!=restored) or working!=original
    with st.spinner("Preparing email preview…"):
        html=materials.email(x,c,subject,body,include_note=not dirty)
    files[prefix+".html"]=html.encode("utf-8")
    plain,brand=st.tabs(["Plain Text","Branded Email"])
    with plain:
        widgets.message(kind,text)
        st.download_button("Download text",files[prefix+".txt"],prefix+".txt","text/plain",key=k+"plain",on_click="ignore")
    with brand:
        mode=st.radio("Preview",["Desktop","Mobile"],horizontal=True,key=k+"size")
        st.iframe(html,width=375 if mode=="Mobile" else "stretch",height=650)
        st.html(f'<button class="copyDraft" data-message="{escape(html)}">Copy HTML</button><span role="status"></span>')
        st.download_button("Download HTML",html,prefix+".html","text/html",key=k+"html",on_click="ignore")
        st.caption("Some email clients hide embedded logos. Check the final rendering before use.")
    documents(x,c,k,prefix,files)
    import email_review
    email_review.panel(db,c,x,subject,body,html,files)
    if len(files)>2:
        archive=io.BytesIO()
        with zipfile.ZipFile(archive,"w",zipfile.ZIP_DEFLATED) as package:
            for path,data in files.items():
                package.writestr(path,data)
        st.download_button("Download email and selected PDFs",archive.getvalue(),prefix+".zip","application/zip",
                           key=k+"package",type="primary",on_click="ignore")
