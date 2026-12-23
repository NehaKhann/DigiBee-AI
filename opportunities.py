"""Offer-specific observations on one public HTML response, not a site-wide diagnosis."""
import re

from services import checks


def evaluate(page,html,offers,base):
    observed={label:n for n,missing,label in base if missing}
    text=page.body.get_text(" ",strip=True).casefold()
    links=" ".join(str(a.get("href","")) for a in page.select("a[href]")).casefold()
    source=html.lower()
    wp=any(k in source for k in ("/wp-content/","/wp-includes/","wordpress.org"))
    woo="woocommerce" in source
    triggers={}
    weights={}

    def record(groups,label,points):
        weights[label]=points
        for key in groups.split():
            triggers.setdefault(key,[]).append(label)

    for label,points in observed.items():
        record("seo",label,points)
        if label=="No text H1":
            record("heading",label,points)
        if label=="No viewport metadata":
            record("mobile maintenance",label,points)
        if label=="Page served via HTTP":
            record("maintenance http",label,points)
        if wp:
            record("wordpress",label,points)
    if any(not img.has_attr("alt") for img in page.select("img[src]")):
        record("access seo","At least one image in the page HTML has no alt attribute.",15)
    if any(not img.get("width") or not img.get("height") for img in page.select("img[src]")):
        record("performance","Some image tags omit dimensions. Review layout stability before making performance claims.",10)
    if not page.find("form") and not re.search(r"tel:|mailto:|wa\.me|whatsapp|contact|book|reserve|enquir|quote|checkout|order|signup|sign-up",links+" "+text):
        record("action","No form or common contact or ordering prompt was detected in this page's HTML.",25)
    if not page.select_one('meta[property="og:image"][content],meta[name="twitter:image"][content]'):
        record("social","No social preview image tag was found on the page.",20)
    if not re.search(r"(facebook|instagram|tiktok|linkedin|youtube)\.com/",links):
        record("social","No links to the five checked social networks were found on this page.",10)
    if not re.search(r"localbusiness|schema.org/(restaurant|hotel|store)|['\"]@type['\"]\s*:\s*['\"](restaurant|hotel|store)",source):
        record("local","The checked local business markup was not found in this HTML. Verify the listing separately.",10)
    ordering=re.search(r"\b(?:call|email|whatsapp|phone|contact us) (?:us )?(?:to|for) (?:an? |your )?(?:order|book|reserv|appoint|quote|enquir|schedul)\w*",text)
    if ordering:
        extra="orders" if "order" in ordering[0] else "booking" if "book" in ordering[0] or "reserv" in ordering[0] else ""
        record("workflow support "+extra,f"The page directs visitors to “{ordering[0]}”. Ask about the current process.",30)
    if "application/ld+json" not in source and "schema.org/" not in source:
        record("schema","No JSON-LD or schema.org markup was detected on this page.",15)
    if re.search(r"add to (?:cart|basket)|buy now",text) and not re.search(r"schema\.org/product|['\"]@type['\"]\s*:\s*['\"]product",source):
        record("shop product","A purchase prompt is visible but no standard Product markup was detected on this page.",25)
    if re.search(r"\bfaq\b|frequently asked questions",text):
        record("support","The page includes FAQs. Ask which questions customers repeat.",15)
    if ".pdf" in links and re.search(r"application form|download (?:the )?form",text):
        record("workflow","The page mentions a form download and links to a PDF. Confirm how submissions are handled.",20)
    if "No viewport metadata" in observed and re.search(r"cart|checkout|add to basket",links+" "+text):
        record("shop","No viewport metadata",observed["No viewport metadata"])
    triggers.setdefault("shop",[]).extend(triggers.get("orders",[]))
    if wp:
        triggers["wp_seo"]=triggers.get("seo",[])
        triggers["wp_speed"]=triggers.get("performance",[])
    if woo:
        triggers["woo"]=triggers.get("shop",[])+triggers.get("wordpress",[])
    for key,pattern in (("hotel",r"\bhotel\b|guest rooms"),("venue",r"venue hire|event venue"),
                        ("hospital",r"\bhospital\b|patient portal"),("education",r"online courses|staff training"),
                        ("travel",r"tour packages|travel agency"),("app",r"apps\.apple\.com|play\.google\.com/store/apps"),
                        ("blockchain",r"\bweb3\b|\bblockchain\b|\bnft\b|connect wallet")):
        match=re.search(pattern,text+" "+links)
        if match:
            record(key,f"The page references “{match[0]}”. Confirm priorities before proposing changes.",10)
    mapped={}
    for offer in offers:
        keys=checks(offer)
        if keys==["custom"] and re.search(r"(?<!\w)"+re.escape(offer.casefold())+r"(?!\w)",text):
            mapped[offer]=[f"The page explicitly mentions {offer}. Confirm relevance before proposing anything."]
            weights[mapped[offer][0]]=10
        else:
            evidence=list(dict.fromkeys(label for k in keys for label in triggers.get(k,[])))
            if evidence:
                mapped[offer]=evidence
    matched={label:weights[label] for labels in mapped.values() for label in labels}
    return dict(score=min(100,sum(matched.values())),findings=" | ".join(matched),
                evidence=mapped,points=matched)
