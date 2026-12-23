"""Draft-scoped visual email editor. Only validated blocks reach the renderer."""
import copy,json,sqlite3
import streamlit as st
import email_design as model
import email_import
import attachments,drafts,recipient,research,company

def blank(kind,c):
    brand=company.brand(c)
    defaults={"Logo":c["company"],"Heading":"{business}","Button":"Learn more","Header":"{company}",
        "Footer":company.footer(brand),"Contact":company.footer(brand),"Signature":brand.get("signature",""),
        "Service highlight":"{service}\n{benefit}","Subheading":"What we noticed","Bullets":"First point\nSecond point",
        "Columns":"Left column","Paragraph":"New paragraph"}
    b=model.block(kind,defaults.get(kind,""))
    if kind=="Button":
        b.update(link=next(iter(brand["sites"]),""),color="#ffffff",align="Center")
    if kind=="Columns":
        b["right"]="Right column"
    if kind=="Logo":
        b["image"]=brand.get("logo","")
    return b

def toolbox(db,x,c,d,k,reopen,source_message):
    s=st.session_state
    options=model.templates(db,c["company"])
    with st.expander("Templates & brand",key=k+"templates"):
        a,b=st.columns([3,1],vertical_alignment="bottom")
        chosen=a.selectbox("Choose a template",model.PRESETS+list(options),key=k+"preset",
                            format_func=lambda v:options[v]["name"] if v in options else v)
        current=options.get(chosen)
        message=next((r["text"] for r in d["blocks"] if r.get("main")),source_message)
        if b.button("Apply template",key=k+"apply",width="stretch"):
            new=model.apply_template(current["design"],message,current["name"]) if current else model.starter(c,x,d["subject"],message,chosen)
            s[k+"undo"]=copy.deepcopy(d)
            reopen(new)
        if k+"undo" in s and st.button("Undo template change",key=k+"back"):
            reopen(s.pop(k+"undo"))
        st.caption("Applying a template replaces the layout. Review all content and links before saving.")
        cols=st.columns(3)
        for group,(title,f) in zip(cols,[("Buttons","primary"),("Accent","accent"),("Background","background")]):
            d[f]=group.color_picker(title,d[f],key=k+f)
        st.markdown("**Company templates**")
        mode=st.radio("Template action",["Save as new"]+(["Update selected","Duplicate selected","Rename selected"] if current else []),
                      horizontal=True,key=k+"mode",label_visibility="collapsed")
        name=st.text_input("Template name",key=k+"name")
        keep=False
        if mode in ("Save as new","Update selected"):
            keep=st.checkbox("Reuse the main wording",key=k+"keep",help="Leave off to use each prospect’s own draft.")
            st.caption("Shared with this company, including images and links. Remove all private details first.")
        if st.button("Save template",key=k+"store"):
            original=mode in ("Duplicate selected","Rename selected")
            target=current if mode in ("Update selected","Rename selected") else None
            try:
                layout=json.loads(current["design"]) if original else model.reusable(d,x,c,keep)
                saved=model.store_template(db,c["company"],name or (current["name"] if mode=="Update selected" else ""),layout,target)
                s[k+"pick_template"]=saved
                st.rerun()
            except sqlite3.IntegrityError:
                st.warning("Choose another name. This company already uses it.")
            except ValueError as error:
                st.warning(str(error))
    with st.expander("Import HTML · Advanced",key=k+"import"):
        st.caption("Paste or edit simple HTML. Import replaces sections with clean text, headings, lists and safe links. Images, styles, scripts and complex layouts are discarded.")
        uploaded=st.file_uploader("HTML file",type=["html","htm"],max_upload_size=1,key=k+"htmlsource")
        source=st.text_area("HTML source",key=k+"source",height=140,placeholder="<h1>Hello {business}</h1><p>Welcome</p>")
        if st.button("Import as editable sections",key=k+"convert"):
            try:
                rows=email_import.read(source or (uploaded.getvalue().decode("utf-8-sig") if uploaded else ""))
                s[k+"undo"]=copy.deepcopy(d)
                reopen(dict(d,blocks=rows,template="Imported layout"))
            except (ValueError,UnicodeError,RecursionError):
                st.warning("Choose simple UTF-8 HTML under 150 KB with up to 40 sections.")

def format_block(b,key,reopen,d):
    kind=b["kind"]
    if kind=="Space":
        b["size"]=st.slider("Space height",10,64,b["size"],key=key+"space")
        return
    if kind=="Divider":
        st.caption("Uses the accent colour in Templates & brand.")
        return
    if kind in model.PICTURES:
        upload=st.file_uploader("Choose a PNG or JPG",type=["png","jpg","jpeg"],max_upload_size=3,key=key+"pic")
        if upload and st.button("Use image",key=key+"use"):
            try:
                b["image"]=model.picture(upload.getvalue())
                reopen(d,b["id"])
            except ValueError as exc:
                st.warning(str(exc))
        b["text"]=st.text_input("Image description",b["text"],key=key+"text")
    elif kind=="Button":
        b["text"]=st.text_input("Button label",b["text"],key=key+"text")
    elif kind=="Columns":
        left,right=st.columns(2)
        b["text"]=left.text_area("Left column",b["text"],key=key+"text")
        b["right"]=right.text_area("Right column",b["right"],key=key+"right")
    else:
        label="Message" if b.get("main") else "One point per line" if kind=="Bullets" else kind+" text"
        b["text"]=st.text_area(label,b["text"],key=key+"text",height=145 if b.get("main") else 100)
        if b.get("main") and b["text"]!=b.get("original",""):
            d["message_override"]=True
    if kind in (*model.PICTURES,"Button"):
        b["link"]=st.text_input("Destination URL",b["link"],key=key+"link",placeholder="https://")
    with st.expander("Style & links",key=key+"style"):
        opts=["Left","Center","Right"]
        b["align"]=st.radio("Alignment",opts,index=opts.index(b["align"]),horizontal=True,key=key+"align")
        cols=st.columns(3)
        b["bg"]=cols[0].color_picker("Background",b["bg"],key=key+"bg")
        if kind not in model.PICTURES:
            b["color"]=cols[1].color_picker("Text colour",b["color"],key=key+"color")
            b["size"]=cols[2].number_input("Font size",10,64,b["size"],key=key+"size")
            for col,f in zip(st.columns(3),("bold","italic","underline")):
                b[f]=col.checkbox(f.title(),value=b[f],key=key+f)
            if kind!="Button":
                phrase=st.text_input("Words to format",key=key+"phrase",placeholder="Copy words from the section above")
                style=st.selectbox("Format",["Bold","Italic","Underline","Link"],key=key+"mark")
                url=st.text_input("Link address",key=key+"url") if style=="Link" else ""
                if st.button("Format words",key=key+"format"):
                    try:
                        if not phrase or phrase not in b["text"] or style=="Link" and not model.link(url):
                            raise ValueError("Use words from this section and a valid link if needed.")
                        b["marks"]=[m for m in b["marks"] if m["phrase"]!=phrase]+[dict(phrase=phrase,style=style,url=url)]
                    except ValueError as exc:
                        st.warning(str(exc))
                for i,m in enumerate(b["marks"]):
                    if st.button("Remove "+m["style"]+" · "+m["phrase"][:40],key=key+"rm"+str(i)):
                        b["marks"].pop(i)
                        reopen(d,b["id"])

def assist(db,c,x,d,b,key,reopen,split):
    if not (c.get("gemini",True) and drafts.ready() and research.qualifies(x)):
        return
    simulated=c.get("simulated")
    with st.expander("Writing assistant"+(" · simulated" if simulated else " · Gemini"),key=key+"assistant"):
        st.caption("Review suggestions before applying. Only the selected text and public campaign facts are used. Keep private details out of rewritten sections.")
        full="Full message and subject"
        options=[full]
        if b["kind"] not in (*model.PICTURES,"Divider","Space"):
            options+=["Rewrite this section","Improve grammar and tone","Shorten","Expand","Personalize call to action"]
        task=st.selectbox("Writing task",options,key=key+"task")
        label=("Regenerate Email · simulated" if simulated else "Regenerate Email with Gemini") if task==full else "Suggest revision"
        state=st.session_state
        pending=key+"proposal"
        if st.button(label,key=key+"ask"):
            state.pop(pending,None)
            if not recipient.bound(db,x):
                return st.warning("Refresh to check the selected business.")
            with st.spinner("Writing a revised message…",show_time=True):
                if task==full:
                    result,_=drafts.draft(c,x,"Email")
                    subject,text=split(result or "")
                    if not subject or not recipient.matches(x,result or ""):
                        text=""
                else:
                    subject=""
                    text=drafts.revise_section(task,b["text"],x["name"],c["company"],model.fields(x,c))
            if text:
                state[pending]=(task,subject,text,model.encode(d))
            else:
                st.info("No usable suggestion. Your draft is unchanged.")
        proposal=state.get(pending)
        if proposal and proposal[0]==task and proposal[3]==model.encode(d):
            _,subject,text,_=proposal
            st.text((subject+"\n\n" if subject else "")+text)
            st.caption("Replaces only the subject and main message. Other sections stay as they are." if subject else "Replaces the selected text only.")
            if st.button("Apply suggestion",key=key+"accept",disabled=bool(subject and len(d["blocks"])>=40 and not any(r.get("main") for r in d["blocks"]))):
                if subject:
                    d["subject"]=subject
                    target=next((row for row in d["blocks"] if row.get("main")),None)
                    if not target:
                        target=model.block("Paragraph",main=True)
                        d["blocks"].insert(d["blocks"].index(b)+1,target)
                else:
                    target=b
                target["text"]=text
                state.pop(pending,None)
                reopen(d,target["id"])
            if st.button("Discard suggestion",key=key+"discard"):
                state.pop(pending,None)
                reopen(d,b["id"])

def edit(db,x,c,k,baseline,split):
    s=st.session_state
    d=s.setdefault(k+"layout",copy.deepcopy(baseline))
    serial=k+str(s.get(k+"changes",0))
    def reopen(value,focus=None):
        if len(value["blocks"])>40:
            raise ValueError("Keep up to 40 sections.")
        s[k+"layout"]=value
        s[k+"changes"]=s.get(k+"changes",0)+1
        s[k+"focus"]=focus
        st.rerun()
    if k+"pick_template" in s:
        s[k+"preset"]=s.pop(k+"pick_template")
        s[k+"mode"]="Save as new"
        st.success("Company template saved.")
    d["subject"]=st.text_input("Subject",d["subject"],key=serial+"subject")
    st.caption("Layout · "+d["template"]+"   /   "+str(len(d["blocks"]))+" sections")
    rows=d["blocks"]
    ids=[r["id"] for r in rows]
    first=next((r["id"] for r in rows if r.get("main")),ids[0])
    if s.get(k+"focus") in ids:
        first=s[k+"focus"]
    def describe(i):
        pos=ids.index(i)
        row=rows[pos]
        return str(pos+1)+" · "+("Main message" if row.get("main") else row["kind"])
    a,b,add=st.columns([2,1.6,1],vertical_alignment="bottom")
    chosen=a.selectbox("Edit section",ids,index=ids.index(first),format_func=describe,key=serial+"choice")
    kind=b.selectbox("Add section",model.TYPES,key=serial+"type")
    pos=ids.index(chosen)
    current=rows[pos]
    s[k+"focus"]=chosen
    if add.button("Add",key=serial+"insert",disabled=len(rows)>=40,width="stretch"):
        row=blank(kind,c)
        rows.insert(pos+1,row)
        reopen(d,row["id"])
    editor,preview=st.columns([1,1.08],gap="medium")
    with editor:
        key=serial+chosen
        format_block(current,key,reopen,d)
        a=b=dup=remove=st.container(horizontal=True,gap="small")
        if a.button("↑ Up",disabled=pos==0,key=key+"up"):
            rows.insert(pos-1,rows.pop(pos))
            reopen(d,chosen)
        if b.button("↓ Down",disabled=pos==len(rows)-1,key=key+"down"):
            rows.insert(pos+1,rows.pop(pos))
            reopen(d,chosen)
        if dup.button("Duplicate",key=key+"duplicate",disabled=len(rows)>=40):
            row=dict(copy.deepcopy(current),id=model.uid(),main=False)
            rows.insert(pos+1,row)
            reopen(d,row["id"])
        if remove.button("Delete",key=key+"remove",disabled=len(rows)==1):
            rows.pop(pos)
            reopen(d,rows[min(pos,len(rows)-1)]["id"])
        assist(db,c,x,d,current,key,reopen,split)
        toolbox(db,x,c,d,k,reopen,split(x["draft"])[1])
        st.caption("Personalize with {business}, {company}, {service} or {finding}.")
    try:
        model.encode(d)
        subject,body,html=model.render(d,x,c)
    except ValueError as exc:
        with db:
            attachments.invalidate(db,x)
        preview.warning(str(exc))
        st.warning("Unsaved changes · Finish this layout to preview and save.")
        return None
    with preview:
        st.caption("Branded preview")
        st.iframe(html,height=455)
    return d,subject,body,html
