"""Data-only email blocks. Imported markup is never passed through to a browser."""
import base64,copy,io,json,re,uuid
from urllib.parse import urlsplit
from html import escape
from PIL import Image
import company,materials,attachments

TYPES=["Heading","Subheading","Paragraph","Bullets","Button","Service highlight","Columns","Logo","Image","Banner","Header","Signature","Contact","Footer","Divider","Space"]
PICTURES=("Logo","Image","Banner")
PRESETS=["Initial introduction","Service promotion","Personalized business audit","Follow-up","Proposal","Consultation invitation"]
SIZES={"Heading":26,"Subheading":20,"Footer":13,"Contact":14,"Header":14,"Space":24}
def uid():
    return uuid.uuid4().hex

def block(kind,text="",**fields):
    if kind not in TYPES:
        raise ValueError("Unknown section type.")
    b=dict(id=uid(),kind=kind,text=text,right="",link="",align="Left",size=SIZES.get(kind,16),
           color="#203d37",bg="#ffffff",bold=kind in ("Heading","Subheading","Button","Header"),
           italic=False,underline=False,marks=[],image="",original="")
    b.update(fields)
    return b

def link(url):
    if not url:
        return ""
    try:
        p=urlsplit(url)
        if (p.scheme in ("https","http") and p.hostname and not p.username and not p.password
                and not re.search(r'[\s\\<>"\x00-\x1f\x7f]',url) and not re.search("%0[ad]",url,re.I)):
            _=p.port
            return url
    except ValueError:
        pass
    if re.fullmatch(r"(?:mailto:[\w.+-]+@[\w.-]+\.[A-Za-z]+|tel:\+?[0-9-]+)",url):
        return url
    raise ValueError("Enter a complete https:// address, mailto: email or tel: number.")

def color(v):
    if not re.fullmatch("#[0-9a-fA-F]{6}",v):
        raise ValueError("Choose a valid colour.")
    return v

def picture(data):
    if len(data)>3_000_000:
        raise ValueError("Use an image under 3 MB.")
    try:
        with Image.open(io.BytesIO(data)) as im:
            if im.format not in ("PNG","JPEG") or im.width*im.height>12_000_000:
                raise ValueError()
            im.thumbnail((1200,1000))
            out=io.BytesIO()
            im.convert("RGBA").save(out,format="PNG")
            if out.tell()>2_000_000:
                raise ValueError()
            return base64.b64encode(out.getvalue()).decode()
    except Exception as exc:
        raise ValueError("Choose a smaller PNG or JPEG up to 12 megapixels.") from exc

def starter(c,x,subject,body,preset=PRESETS[0]):
    b=company.brand(c)
    primary=color(b["primary"])
    title=["{business}","{service} for {business}","A closer look at {business}","A question for {business}","A proposal for {business}","An invitation for {business}"][PRESETS.index(preset)]
    rows=[block("Logo",b["company"],image=b.get("logo","") or ""),
          block("Heading",title,bg=primary,color="#ffffff")]
    if preset==PRESETS[2]:
        rows.append(block("Service highlight","{finding}",bg="#edf6f3"))
    if b.get("signature") and body.endswith("\n\n"+b["signature"]):
        body=body[:-len(b["signature"])].rstrip()
    rows.append(block("Paragraph",body,main=True))
    if preset==PRESETS[1] or preset==PRESETS[0] and materials.recommendations(x,c):
        rows.append(block("Service highlight","{service}\n{benefit}",bg="#edf6f3"))
    if preset in PRESETS[3:]:
        rows.append(block("Subheading",["Is this still a priority?","What would a useful first step look like?","Would a short conversation help?"][PRESETS.index(preset)-3]))
    if b.get("sites"):
        rows.append(block("Button","Explore {company}" if preset!=PRESETS[-1] else "Visit {company}",link=b["sites"][0],color="#ffffff",align="Center"))
    if b.get("signature"):
        rows.append(block("Signature",b["signature"]))
    rows.append(block("Footer",company.footer(b),bg="#f7f7ee"))
    for row in rows:
        if row.get("main"):
            row["original"]=row["text"]
    return dict(subject=subject,template=preset,primary=primary,accent=color(b["accent"]),background="#edf3ef",blocks=rows,message_override=False)

def fields(x,c):
    offers=materials.recommendations(x,c)
    service=offers[0] if offers else c.get("service","")
    facts=materials.findings(x,service) if offers else []
    return dict(business=x["name"],company=c["company"],service=service,
                finding=facts[0] if facts else "",benefit=materials.benefit(service) if service else "")

def expand(value,values):
    def replace(m):
        result=values.get(m[1])
        if not result:
            raise ValueError("No verified value for "+m[0]+". Edit that section before saving.")
        return result
    return re.sub(r"\{(business|company|service|finding|benefit)\}",replace,value)

def rich(text,marks):
    result=[]
    plain=[]
    while text:
        candidates=[(text.find(m["phrase"]),i) for i,m in enumerate(marks) if m["phrase"] and m["phrase"] in text]
        if not candidates:
            result.append(escape(text))
            plain.append(text)
            break
        pos,index=min(candidates)
        mark=marks[index]
        phrase=mark["phrase"]
        result.append(escape(text[:pos]))
        plain.append(text[:pos]+phrase)
        text=text[pos+len(phrase):]
        tag={"Bold":"strong","Italic":"em","Underline":"u","Link":"a"}[mark["style"]]
        attr=""
        if tag=="a":
            url=link(mark["url"])
            if not url:
                raise ValueError("Add a destination for the link.")
            attr=' href="'+escape(url)+'"'
            plain.append(" ("+url+")")
        result.append(f"<{tag}{attr}>{escape(phrase)}</{tag}>")
    return "".join(result).replace("\n","<br>"),"".join(plain)

def render(d,x,c):
    values=fields(x,c)
    subject=expand(d["subject"],values).strip()
    if not subject or re.search(r"[\r\n\x00]",subject):
        raise ValueError("Add a one-line subject.")
    primary,accent,background=[color(d[f]) for f in ("primary","accent","background")]
    rows=[]
    alternative=[]
    for b in d["blocks"]:
        kind=b["kind"]
        if d.get("message_override") and kind in ("Service highlight","Subheading","Button"):
            continue
        align={"Left":"left","Center":"center","Right":"right"}[b["align"]]
        size=max(10,min(64,int(b["size"])))
        fg,bg=color(b["color"]),color(b["bg"])
        style=f"font-family:Arial,sans-serif;font-size:{size}px;line-height:1.5;color:{fg};text-align:{align};overflow-wrap:anywhere;"
        if b["bold"]:style+="font-weight:bold;"
        if b["italic"]:style+="font-style:italic;"
        if b["underline"]:style+="text-decoration:underline;"
        raw=expand(b["text"],values).strip()
        url=link(b["link"].strip())
        content,plain=rich(raw,b["marks"])
        padding="12px 6%"
        if kind=="Divider":
            content=f'<div style="border-top:2px solid {accent};font-size:1px">&nbsp;</div>'
            plain=""
        elif kind=="Space":
            content="&nbsp;"
            padding="0"
            style=f"font-size:1px;line-height:{size}px;height:{size}px"
            plain=""
        elif kind in PICTURES:
            if b["image"]:
                uri=b["image"]
                if not re.fullmatch(r"[A-Za-z0-9+/]+={0,2}",uri):
                    raise ValueError("Invalid image.")
                width={"Logo":155,"Image":340,"Banner":548}[kind]
                content=f'<img alt="{escape(raw)}" width="{width}" style="max-width:100%;height:auto;border:0" src="data:image/png;base64,{uri}">'
            elif kind!="Logo":
                raise ValueError("Upload an image for the "+kind.lower()+" section.")
            if url:
                content=f'<a href="{escape(url)}">{content}</a>'
                plain+=" ("+url+")"
        elif kind=="Button":
            if not url or not raw:
                raise ValueError("Add a button label and destination.")
            content=f'<a href="{escape(url)}" style="background:{primary};border:12px solid {primary};border-radius:6px;display:inline-block;color:{fg};text-decoration:none">{escape(raw)}</a>'
            plain=raw+" — "+url
        elif kind=="Columns":
            second=expand(b["right"],values)
            content=f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr><td width="50%" valign="top" style="{style}padding-right:8px">{content}</td><td valign="top" style="{style}">{escape(second).replace(chr(10),"<br>")}</td></tr></table>'
            plain+="\n"+second
        elif kind=="Bullets":
            content='<ul style="margin:0;padding-left:22px">'+"".join("<li>"+v+"</li>" for v in content.split("<br>") if v)+"</ul>"
            plain="\n".join("• "+v for v in plain.splitlines() if v)
        elif kind=="Service highlight":
            style+="border-left:4px solid "+accent+";"
        if plain.strip():
            alternative.append(plain.strip())
        rows.append(f'<tr><td align="{align}" bgcolor="{bg}" style="{style}padding:{padding}">{content}</td></tr>')
    body="\n\n".join(alternative)
    html=f"""<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{escape(subject)}</title></head>
<body style="margin:0"><table role="presentation" width="100%" bgcolor="{background}" cellpadding="0" cellspacing="0"><tr><td align="center" style="padding:12px">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:620px;background:#ffffff;border-top:6px solid {accent}">{''.join(rows)}</table></td></tr></table></body></html>"""
    return subject,body,html

def encode(d):
    if len(d["blocks"])>40:
        raise ValueError("Keep up to 40 sections.")
    raw=json.dumps(d,ensure_ascii=False)
    if len(raw.encode())>6_000_000:
        raise ValueError("The design is too large. Remove or shrink an image.")
    return raw

def canonical_text(d,x,c):
    subject,body,_=render(d,x,c)
    return "Subject: "+subject+"\n\n"+body

def load(db,x,revision):
    row=db.execute("SELECT design FROM email_designs WHERE draft=? AND revision=?",(attachments.draft(x),revision)).fetchone()
    return json.loads(row[0]) if row else None

def templates(db,name):
    return {r["id"]:dict(r) for r in db.execute("SELECT * FROM email_templates WHERE company=? ORDER BY name",(name,))}

def store_template(db,company_name,name,d,prior=None):
    name=name.strip()
    if not name or len(name)>70 or name in PRESETS:
        raise ValueError("Choose a different template name up to 70 characters.")
    with db:
        if prior:
            if not db.execute("UPDATE email_templates SET name=?,design=?,revision=revision+1 WHERE id=? AND company=? AND revision=?",
                    (name,encode(d),prior["id"],company_name,prior["revision"])).rowcount:
                raise ValueError("This template changed. Reopen it before editing.")
            return prior["id"]
        identity=uid()
        db.execute("INSERT INTO email_templates VALUES(?,?,?,?,1)",(identity,company_name,name,encode(d)))
        return identity

def reusable(d,x,c,keep_message=False):
    template=copy.deepcopy(d)
    template["message_override"]=False
    for b in template["blocks"]:
        b["original"]=""
        if b.get("main") and not keep_message:
            b["text"]="{message}"
            b["marks"]=[]
    raw=encode(template).casefold()
    for field in ("email","phone","whatsapp_link","website","address","final_url"):
        value=x.get(field)
        if value and len(value)>5 and value.casefold() in raw:
            raise ValueError("Remove the prospect’s "+field.replace("_"," ")+" before sharing this layout.")
    for b in template["blocks"]:
        for f in ("text","right"):
            b[f]=re.sub(re.escape(x["name"]),"{business}",b[f],flags=re.I)
        for m in b["marks"]:
            m["phrase"]=re.sub(re.escape(x["name"]),"{business}",m["phrase"],flags=re.I)
    template["subject"]=re.sub(re.escape(x["name"]),"{business}",template["subject"],flags=re.I)
    return template

def apply_template(raw,message,name):
    d=json.loads(raw)
    d["template"]=name
    d["message_override"]=False
    for b in d["blocks"]:
        b["id"]=uid()
        b["text"]=b["text"].replace("{message}",message)
        if b.get("main"):
            b["original"]=b["text"]
    return d
