"""Local rendering only. Brand assets and phone from https://digibee.com.my/."""
import base64
import io
from pathlib import Path
from html import escape
from threading import Lock

from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.utils import simpleSplit
import pypdfium2 as pdfium

import services
import company
from reportlab.lib.utils import ImageReader
import recipient

LOGO=Path(__file__).with_name("digibee-logo.png")
PHONE="+60 18 204 4350"
LOCK=Lock()
GREEN="#075644"
YELLOW="#FFCF37"
FINDINGS={"No text H1":"We found no main heading with readable text on the page checked.",
          "No populated title":"The checked page had no readable browser title.",
          "No populated meta description":"The page did not include a written search description.",
          "No viewport metadata":"The page did not specify how it should fit smaller screens.",
          "Page served via HTTP":"The page we checked loaded over HTTP. Secure access needs a separate check."}


def offers(x,c):
    if c["company"]!="DigiBee":
        return list(c.get("offers",services.names(c["service"])))
    return [o for o in c.get("offers",services.names(c["service"])) if o in services.CATALOG
            and services.CATALOG[o][1].startswith(services.D)]


def benefit(offer):
    tags=set(services.checks(offer))
    if tags & {"seo","heading","schema","local"}:
        return "Clear headings and page descriptions can help visitors and search engines understand what a page offers."
    if tags & {"product","shop","orders"}:
        return "Clear product details and ordering steps can make it easier for customers to complete a purchase."
    if tags & {"social","ads"}:
        return "A consistent message can help customers recognise the business and decide how to enquire."
    if tags & {"workflow","support","booking"}:
        return "A clearer enquiry process can help staff respond consistently and reduce repeated questions."
    return "A focused review can identify where visitors need clearer information or a simpler next step."


def recommendations(x,c):
    if not x.get("identity_verified"):
        return []
    return [o for o in offers(x,c) if x.get("sales_evidence",{}).get(o)]


def findings(x,offer):
    return [FINDINGS.get(item,item) for item in x.get("sales_evidence",{}).get(offer,[])]


def email(x,c,subject,body):
    if not recipient.matches(x,subject+" "+body):
        raise ValueError("Check the recipient and profile.")
    b=company.brand(c)
    GREEN,YELLOW=b["primary"],b["accent"]
    brand=escape(b["company"])
    mark=f'<img alt="{brand}" width="146" src="data:image/png;base64,{b["logo"]}">' if b.get("logo") else brand
    link=f'<a href="{escape(b["sites"][0])}" style="color:{GREEN};font-weight:bold">Explore {brand} services</a>' if b["sites"] else ""
    contact=escape(company.footer(b))
    note=""
    recommended=recommendations(x,c)
    if recommended:
        offer=recommended[0]
        note=f'<div style="background:#eff7f3;border-left:4px solid {YELLOW};padding:16px;margin:20px 0"><strong>{escape(offer)}</strong><br>{escape(benefit(offer))}</div>'
    paragraphs="".join('<p style="margin:0 0 16px">'+escape(v).replace("\n","<br>")+"</p>" for v in body.split("\n\n"))
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{escape(subject)}</title></head>
<body style="margin:0;background:#edf3ef"><table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr><td align="center" style="padding:14px">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:620px;background:white;border-radius:16px;overflow:hidden;text-align:left;font:16px/1.55 Arial,sans-serif;color:#213d36;overflow-wrap:anywhere">
<tr><td style="padding:22px 6%;border-top:6px solid {YELLOW}">{mark}</td></tr>
<tr><td style="background:{GREEN};padding:24px 6%;color:white"><small style="color:{YELLOW};letter-spacing:2px">PREPARED FOR</small><br><strong style="font-size:25px">{escape(x['name'])}</strong></td></tr>
<tr><td style="padding:26px 6%">{paragraphs}{note}{link}</td></tr>
<tr><td style="padding:18px 6%;font-size:14px;background:#f8f7ee">{contact}</td></tr></table></td></tr></table></body></html>"""


def pdf(x,c,report,performance=None,intro=""):
    b=company.brand(c)
    GREEN,YELLOW=b["primary"],b["accent"]
    selected=recommendations(x,c) if report else offers(x,c)
    if not selected and not performance:
        raise ValueError("No verified service matched.")
    buf=io.BytesIO()
    doc=Canvas(buf,pagesize=A4,invariant=1)
    title="Campaign performance" if performance else "Website review" if report else "Service guide"
    doc.setTitle(title+" | "+x["name"])
    doc.setAuthor(b["company"])
    w,h=A4
    regular,bold="Helvetica","Helvetica-Bold"
    font=Path("C:/Windows/Fonts/arial.ttf")
    if font.exists():
        regular,bold="DBRegular","DBBold"
        for face,file in [(regular,font),(bold,font.with_name("arialbd.ttf"))]:
            if face not in pdfmetrics.getRegisteredFontNames():
                pdfmetrics.registerFont(TTFont(face,str(file)))
    def page():
        if b.get("logo"):
            doc.drawImage(ImageReader(io.BytesIO(base64.b64decode(b["logo"]))),42,h-75,127,39,mask="auto",preserveAspectRatio=True)
        else:
            doc.drawString(42,h-55,b["company"][:40])
        doc.setFillColor(HexColor(GREEN))
        doc.setFont(bold,10)
        doc.drawRightString(w-42,h-57,title.upper())
        doc.rect(0,h-210,w,115,fill=1,stroke=0)
        doc.setFillColor(HexColor(YELLOW))
        doc.drawString(42,h-126,"PREPARED FOR")
        doc.setFillColorRGB(1,1,1)
        size=23
        while size>9 and pdfmetrics.stringWidth(x["name"],bold,size)>w-88:
            size-=1
        doc.setFont(bold,size)
        for i,line in enumerate(simpleSplit(x["name"],bold,size,w-88)[:2]):
            doc.drawString(42,h-163-i*24,line)
        doc.setFillColor(HexColor(GREEN))
        doc.setFont(bold,10)
        doc.drawString(42,36,company.footer(b)[:78])
        doc.drawRightString(w-42,36,str(doc.getPageNumber()).zfill(2))
        doc.setStrokeColor(HexColor(YELLOW))
        doc.setLineWidth(3)
        doc.line(42,61,w-42,61)
        return h-247
    y=page()
    def block(label,content):
        nonlocal y
        if y<152:
            doc.showPage()
            y=page()
        if not performance:
            doc.setFillColor(HexColor(YELLOW))
            doc.circle(52,y+5,10,stroke=0,fill=1)
            doc.setStrokeColor(HexColor(GREEN))
            doc.setLineWidth(1.6)
            if label.startswith("What"):
                doc.circle(51,y+6,4,stroke=1,fill=0)
                doc.line(54,y+3,58,y-1)
            else:
                doc.line(47,y+5,51,y+1)
                doc.line(51,y+1,57,y+9)
        for text,face,size in [(label,bold,14),(content,regular,11)]:
            left=42 if performance else 72
            text=" ".join(text.split())
            while text:
                if y<(126 if face==bold else 84):
                    doc.showPage()
                    y=page()
                line=simpleSplit(text,face,size,w-left-44)[0]
                while pdfmetrics.stringWidth(line,face,size)>w-left-44:
                    line=line[:-1]
                doc.setFillColor(HexColor(GREEN if face==bold else "#354942"))
                doc.setFont(face,size)
                doc.drawString(left,y,line)
                y-=size+6
                text=text[len(line):].strip()
        y-=17
    if performance:
        for label,value in performance:
            block(label,value)
        doc.save()
        return buf.getvalue()
    if report:
        block("At a glance",intro or "Our review of one public page suggests a closer look at "+", ".join(selected)+". These observations do not measure traffic, rankings or sales.")
        block("Page reviewed",x.get("final_url") or x["website"])
    else:
        block("Your service options",intro or "Which part of the customer journey would "+x["name"]+" like to improve? Start with "+selected[0]+" and agree on one practical goal with "+b["company"]+".")
    for offer in selected:
        if report:
            block("What we noticed"," ".join(findings(x,offer)))
        if c["company"]!="DigiBee":
            block(offer,"Discuss the scope, priorities and expected benefits with "+b["company"]+".")
            continue
        entry=services.CATALOG[offer]
        related=[o for o,v in services.CATALOG.items() if v[1]==entry[1] and o!=offer][:4]
        block(offer,benefit(offer))
        if not report and related:
            block("Related services","  /  ".join(related))
        block("Service information",entry[1])
    block("A suggested next step","Which page matters most to your customers? Share it with "+b["company"]+" and we can discuss one practical improvement.")
    doc.save()
    return buf.getvalue()


def previews(data):
    with LOCK:
        pdfdoc=pdfium.PdfDocument(data)
        try:
            return [pdfdoc[i].render(scale=min(1.1,1100/max(pdfdoc.get_page_size(i)))).to_pil().copy() for i in range(min(len(pdfdoc),3))]
        finally:
            pdfdoc.close()
