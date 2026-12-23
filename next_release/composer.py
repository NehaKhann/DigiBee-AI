import io
import copy
import base64
import re
import zipfile
from html import escape
import streamlit as st
import drafts
import materials
import recipient
import widgets
import research
import attachments,attachment_ui
import email_design,email_studio


def saved(db,x,kind):
    row=db.execute("SELECT original,body,revision FROM draft_edits WHERE run=? AND identity=? AND channel=?",
                   (x["campaign"],x["source"],kind)).fetchone()
    if row and row[0]==recipient.message_id(x,kind,x[drafts.CHANNELS[kind][0]]) and recipient.matches(x,row[1]):
        return row[1],row[2]
    return "",0


def save_edit(db,x,kind,text,revision,design=None,c=None):
    with db:
        db.execute("BEGIN IMMEDIATE")
        original=x.get(drafts.CHANNELS[kind][0])
        if not original or not recipient.bound(db,x) or not recipient.matches(x,text) or saved(db,x,kind)[1]!=revision:
            raise ValueError("This draft changed. Refresh and check the business before saving.")
        if kind=="Email":
            if c is not None and design is not None:
                canonical=email_design.canonical_text(design,x,c)
                if canonical!=text:
                    raise ValueError("The subject and plain-text preview no longer match the visual design.")
            if text!=saved(db,x,kind)[0] or email_design.load(db,x,revision)!=design:
                attachments.invalidate(db,x)
            if design is not None:
                db.execute("INSERT OR REPLACE INTO email_designs VALUES(?,?,?)",(attachments.draft(x),revision+1,email_design.encode(design)))
        db.execute("INSERT OR REPLACE INTO draft_edits(run,identity,channel,original,body,revision) VALUES(?,?,?,?,?,?)",
                   (x["campaign"],x["source"],kind,recipient.message_id(x,kind,original),text,revision+1))


def split(text):
    header=re.match(r"^\s*\**Subject\s*:\**\s*([^\r\n]+)",text,re.I)
    return (header[1].strip("* "),text[header.end():].strip()) if header else ("",text)


def compose(x,c,kind,db):
    key=recipient.key(x)
    k=recipient.message_id(x,kind,x[drafts.CHANNELS[kind][0]])+kind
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
    baseline=restored or original
    if kind=="Email" and signature:
        title,content=split(baseline)
        if content.endswith(signature):
            content=content[:-len(signature)].rstrip()
        baseline="Subject: "+title+"\n\n"+content
    if kind=="Email":
        title,content=split(baseline)
        baseline=f"Subject: {title}\n\n{content}"
    if state.setdefault("version_"+k,version)!=version:
        st.warning("A newer edit was saved elsewhere. Refresh before continuing.")
        return
    design=None
    if kind=="Email":
        base=state.get(k+"base")
        base_revision=state.get(k+"base_revision")
        if base is None or base_revision!=version:
            base=email_design.load(db,x,version) or email_design.starter(c,x,title,content)
            state[k+"base"]=copy.deepcopy(base)
            state[k+"base_revision"]=version
        else:
            base=copy.deepcopy(base)
        result=email_studio.edit(db,x,c,k,base,split)
        if result is None:
            return
        design,subject,body,html=result
        text=f"Subject: {subject}\n\n{body}"
        dirty=design!=base or bool(restored and text!=restored)
    else:
        working=state.setdefault("work_"+k,baseline)
        if re.search(r"\brank(?:ing)?s?\b|\bguarantee\w*",working,re.I):
            st.warning("Review the wording before use. Page checks cannot establish rankings or promise outcomes.")
        if c.get("gemini",True) and drafts.ready() and research.qualifies(x):
            if st.button("Regenerate "+kind+(" · simulated" if c.get("simulated") else " with Gemini"),key=k+"regen"):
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
        subject,body="",working
        body=st.text_area("Message",body,height=190,key=k+"body")
        text=body
        state["work_"+k]=text
        dirty=text!=baseline
    if kind=="Email" and re.search(r"\brank(?:ing)?s?\b|\bguarantee\w*",body,re.I):
        st.warning("Check for unsupported claims before approval.")
    if kind=="Email" and dirty:
        with db:
            attachments.invalidate(db,x)
    revision=recipient.message_id(x,kind,text)
    with st.expander("Technical diagnostics",key=k+"diagnostics"):
        st.text(revision)
    if not body.strip() or not recipient.matches(x,text) or (kind=="Email" and not subject.strip()):
        st.warning("Include the selected business name and complete all fields to preview or download.")
        return
    notice=st.empty()
    if dirty:
        notice.warning("Unsaved changes · Previews and downloads show your current edit.")
    elif restored:
        notice.caption("Saved on this computer")
    if st.button("Save draft",key=k+"save",disabled=not dirty and bool(restored),type="primary"):
        try:
            with st.spinner("Saving your changes…"):
                save_edit(db,x,kind,text,state["version_"+k],design,c)
                if design:
                    state[k+"base"]=copy.deepcopy(design)
                    state[k+"base_revision"]=state["version_"+k]+1
            state["version_"+k]+=1
            dirty=False
            notice.success("Draft saved for this business.")
        except ValueError as exc:
            st.warning(str(exc))
            return
    if kind!="Email":
        widgets.message(kind,text)
        st.download_button("Download WhatsApp",text,prefix+"-WhatsApp.txt",key=k+"download",on_click="ignore")
        return
    files={prefix+".txt":text.encode("utf-8")}
    files[prefix+".html"]=html.encode("utf-8")
    plain,brand=st.tabs(["Plain Text","Branded Email"],key=k+"preview")
    with plain:
        widgets.message(kind,text)
        st.download_button("Download text",files[prefix+".txt"],prefix+".txt","text/plain",key=k+"plain",on_click="ignore")
    with brand:
        st.text("Subject · "+subject)
        mode=st.radio("Preview",["Desktop","Mobile"],horizontal=True,key=k+"size")
        st.iframe(html,width=375 if mode=="Mobile" else "stretch",height=650)
        encoded=base64.b64encode(html.encode("utf8")).decode("ascii")
        fallback=base64.b64encode(body.encode("utf8")).decode("ascii")
        st.html(f'<button class="copyDraft" data-formatted="{fallback}" data-b64="{encoded}">Copy formatted email</button><span role="status"></span> <button class="copyDraft" data-b64="{encoded}">Copy HTML</button><span role="status"></span>')
        st.download_button("Download HTML",html,prefix+".html","text/html",key=k+"html",on_click="ignore")
        st.caption("Some email clients hide embedded logos. Check the final rendering before use.")
    import email_review
    try:
        chosen=attachment_ui.manager(db,c,x,prefix)
        if chosen is None:
            return
        files.update(chosen)
        email_review.panel(db,c,x,subject,body,html,files,dirty)
    except ValueError as exc:
        st.warning(str(exc))
        return
    with st.spinner("Building email package…"):
        archive=io.BytesIO()
        with zipfile.ZipFile(archive,"w",zipfile.ZIP_DEFLATED) as package:
            for path,data in files.items():
                package.writestr(path,data)
        st.download_button("Download email package",archive.getvalue(),prefix+".zip","application/zip",
                           key=k+"package",type="primary",on_click="ignore")
