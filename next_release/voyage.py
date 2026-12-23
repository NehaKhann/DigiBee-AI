from urllib.parse import quote, unquote
import re

from bs4 import BeautifulSoup

from discovery import inside
from public_data import fetch, Unavailable
from contacts import contacts
from locations import distance_km

SECTIONS = {"Accommodation":"Sleep", "Dining":"Eat", "Shopping":"Buy", "Bars & drinks":"Drink"}


def api(url, log=lambda msg,detail:None, **params):
    field="parse" if params["action"]=="parse" else "entities"
    try:
        return fetch(url,dict(format="json", **params),field,log,ttl=300 if field=="parse" else 1800)
    except Unavailable:
        raise ValueError("The travel guide is unavailable or the place name could not be verified.")


def discover(country, city, category, limit,log=lambda msg,detail:None,geo=None):
    title=geo.get("guide",geo["name"]) if geo else city
    page = api("https://en.wikivoyage.org/w/api.php", action="parse", page=title,
               prop="text|properties", redirects=1,log=log).get("parse")
    if not page:
        raise ValueError("No matching English Wikivoyage page. Try the exact article title.")
    def entity(qid):
        return api("https://www.wikidata.org/w/api.php", action="wbgetentities",
                   ids=qid, props="claims",log=log)["entities"][qid]["claims"]
    def values(claims, key):
        return [c["mainsnak"]["datavalue"]["value"] for c in claims.get(key,[])
                if c["rank"]!="deprecated" and "datavalue" in c["mainsnak"]]
    qid = next((p["*"] for p in page["properties"] if p["name"]=="wikibase_item"), None)
    claims=entity(qid) if qid else {}
    countries = values(claims,"P17")
    if len(countries)!=1 or country not in values(entity(countries[0]["id"]), "P297"):
        raise ValueError("Wikidata could not verify this city and country. Try another article.")
    if geo:
        ids=values(claims,"P1566")
        coordinates=values(claims,"P625")
        if geo.get("geonames_id") and ids:
            verified=geo["geonames_id"] in ids
        else:
            verified=geo.get("latitude") is not None and any(
                distance_km(geo,v["longitude"],v["latitude"])<5 for v in coordinates)
        if not verified:
            raise ValueError("The travel guide could not confirm this exact place. Try a more specific industry.")
    rows=listings(page,category,country)
    log("Travel guide checked.",f"{category} · {len(rows)} structured listings in {SECTIONS[category]}")
    for row in rows:
        row["location"]=f"{city}, {country}"
    return rows


def listings(page,category,country,place=None):
    soup = BeautifulSoup(page["text"]["*"],"html.parser")
    results = []
    for item in soup.select(".vcard"):
        heading = item.find_previous("h2")
        if not heading or re.sub(r"\[edit\]$","",heading.get_text(strip=True),flags=re.I).strip().casefold()!=SECTIONS[category].casefold():
            continue
        def field(key):
            el = item.select_one(".listing-"+key)
            return el.get_text(" ",strip=True) if el else ""
        if not field("name"):
            continue
        if place:
            # "Eat" includes markets and pubs. Require independent category text and coordinates.
            if not re.search(r"\b(?:restaurant|restoran)\b",field("name")+" "+field("content"),re.I):
                continue
            try:
                lat,lon=[float(item.select_one("."+axis).get_text()) for axis in ("latitude","longitude")]
            except (AttributeError,ValueError):
                continue
            if not inside(place,lat,lon):
                continue
        link = item.select_one(".listing-name a.external[href^=http]")
        entity=item.select_one('a[href*="wikidata.org/wiki/Q"]')
        coords=[a.get_text(strip=True) for a in item.select(".latitude,.longitude")]
        results.append(dict(name=field("name"), website=link["href"] if link else "",
                            email=field("email"), phone=field("phone"), address=field("address"),
                            whatsapp_link=contacts(item).get("whatsapp_link",""),
                            location=f"{page['title']}, {country}", coordinates=", ".join(coords[:2]),
                            wikidata=entity["href"].split("/wiki/")[-1].split("#")[0] if entity else "",
                            source="https://en.wikivoyage.org/wiki/"+quote(page["title"])+"#"+quote(item.select_one(".listing-name").get("id") or field("name")),
                            attribution="Adapted from Wikivoyage contributors CC BY-SA 4.0 https://creativecommons.org/licenses/by-sa/4.0/"))
    return sorted(results,key=lambda r:not r["website"])


def restaurants(place,country,city,limit,log):
    p=place["properties"]
    district=p["type"]=="district"
    if district and not p.get("city"):
        return
    root=p["city"] if district else p["name"]
    title=root+"/"+p["name"] if district else root
    queue=[title]
    found=0
    for name in queue:
        try:
            page=fetch("https://en.wikivoyage.org/w/api.php",
                       dict(action="parse",page=name,prop="text",format="json"),
                       "parse",log,attempts=1)["parse"]
        except Unavailable:
            continue
        if page["title"].casefold()!=name.casefold():
            continue
        if name==root:
            soup=BeautifulSoup(page["text"]["*"],"html.parser")
            for a in soup.select('a[href^="/wiki/"]'):
                sub=unquote(a["href"][6:]).replace("_"," ").split("#")[0]
                if sub.startswith(root+"/") and sub not in queue and len(queue)<7:
                    queue.append(sub)
        for row in listings(page,"Dining",country,place):
            row["location"]=f"{city}, {country}"
            yield row
            found+=1
        log(f"Found {found} restaurant listings in travel guides.",f"Wikivoyage {name}")
        if found>=limit:
            break
