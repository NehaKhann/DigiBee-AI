"""Extract editable sections only. Never render caller HTML, CSS, URLs or attributes directly."""
from bs4 import BeautifulSoup, NavigableString
import email_design as design

def read(source):
    if len(source.encode())>150000:
        raise ValueError("Choose an HTML file under 150 KB.")
    soup=BeautifulSoup(source,"html.parser")
    for tag in soup.select("head,script,style,form,iframe,template,object,embed,video,audio,svg,math,img,link,meta,noscript,base"):
        tag.decompose()
    for br in soup.find_all("br"):
        br.replace_with("\n")
    rows=[]
    kinds={"h1":"Heading","h2":"Subheading","h3":"Subheading","header":"Header","footer":"Footer","li":"Bullets","hr":"Divider"}
    def walk(el,depth=0):
        if depth>30:
            raise ValueError("Simplify deeply nested HTML first.")
        if isinstance(el,NavigableString):
            if type(el)==NavigableString and el.strip():
                rows.append(design.block("Paragraph",str(el).strip()))
            return
        if el.name=="hr":
            rows.append(design.block("Divider"))
            return
        if el.find(["table","div","tr","td","p","h1","h2","h3","hr","header","footer","ul","li","section"]):
            for child in el.children:
                walk(child,depth+1)
            return
        text=el.get_text().strip()
        if not text:
            return
        marks=[]
        for tag in ([el] if el.name=="a" else [])+el.find_all(["b","strong","i","em","u","a"]):
            style={"b":"Bold","strong":"Bold","i":"Italic","em":"Italic","u":"Underline","a":"Link"}[tag.name]
            url=""
            if style=="Link":
                try:
                    url=design.link(tag.get("href",""))
                except ValueError:
                    continue
                if not url:
                    continue
            phrase=tag.get_text().strip()
            if phrase:
                marks.append(dict(style=style,url=url,phrase=phrase))
        rows.append(design.block(kinds.get(el.name,"Paragraph"),text,marks=marks))
    walk(soup.body or soup)
    if not rows or len(rows)>40:
        raise ValueError("Import 1 to 40 simple text sections.")
    return rows
