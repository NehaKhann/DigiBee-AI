"""Rank website candidates. Positive identity is decided only on the website."""
import json
import re
import os
from pathlib import Path
from urllib.parse import urlsplit
import research
import company

DIRECTORIES=("yelp.com","google.com","maps.app.goo.gl","restaurantguru.com","waze.com",
             "trip.com","youtube.com","openstreetmap.org","wikipedia.org","foursquare.com",
             "linkedin.com","grab.com","foodpanda.com","tiktok.com","mapquest.com",
             "tripadvisor.com.my","opentable.com","wanderlog.com","yellowpages.com",
             "linktr.ee","agoda.com","findglocal.com","restaurants10.com","whatsapp.com")
GENERIC={"restaurant","restoran","cafe","hotel","shop","clinic","the","bar","company","store","ltd","inc","sdn","bhd"}


def words(text):
    return [research.norm(t) for t in re.findall(r"\w+",text.casefold()) if research.norm(t) not in GENERIC]


def core(name):
    return "".join(words(name))


def usable(url):
    host=research.domain(url)
    return bool(company.valid(url) and not research.shared(host) and
                not any(host==d or host.endswith("."+d) for d in DIRECTORIES))


def telephone(number):
    return re.sub(r"\D","",number or "")


def same_phone(a,b):
    first,second=telephone(a),telephone(b)
    if min(len(first),len(second))<8:
        return False
    return first==second or (first.startswith("0") and second.endswith(first[1:]) and len(first)>8) or (
        second.startswith("0") and first.endswith(second[1:]) and len(second)>8)


def street(address):
    return research.norm(" ".join((address or "").split(",")[:2]))


def match(row,text,details):
    content=research.norm(text)
    name=research.norm(row["name"])
    brand=core(row["name"])
    city=research.norm(row["location"].split(",")[0])
    address=street(row.get("address"))
    phone=same_phone(row.get("phone"),details.get("phone"))
    found_address=len(address)>9 and address in content
    if row.get("phone") and details.get("phone") and not phone and not found_address:
        return False
    if len(name)>=3 and name in content and (phone or found_address or len(city)>=3 and city in content):
        return True
    return len(brand)>=4 and brand in content and (phone or found_address) and (not city or city in content or phone)


def rank(row,hits):
    name=core(row["name"])
    city=research.norm(row["location"].split(",")[0])
    address=street(row.get("address"))
    options={}
    for hit in hits:
        url=hit.get("url","")
        if not usable(url) or not url.startswith("https://"):
            continue
        text=(hit.get("title") or "")+" "+(hit.get("description") or "")
        desc=research.norm(text)
        host=research.domain(url)
        exact=bool(name and len(name)>=3 and name in desc)
        domain_match=len(name)>=4 and name in research.norm(host.split(".")[0])
        has_phone=any(same_phone(row.get("phone"),v) for v in re.findall(r"\+?\d[\d ().-]{7,20}",text))
        has_street=len(address)>9 and address in desc
        place=len(city)>=3 and city in desc
        if not ((exact and (domain_match or place or has_street or has_phone)) or domain_match and (has_phone or has_street)):
            continue
        score=5*has_phone+4*has_street+3*domain_match+2*exact+place
        if host not in options or options[host][0]<score:
            options[host]=(score,url)
    return [v for _,v in sorted(options.values(),reverse=True)[:2]]


def known(db,row):
    """Reuse verified URLs as hints only. Never copy contacts or prior scores."""
    brand=core(row["name"])
    if len(brand)<4:
        return ""
    for raw, in db.execute("SELECT data FROM leads ORDER BY run DESC"):
        prev=json.loads(raw)
        if not prev.get("identity_verified") or not usable(prev.get("website","")) or core(prev["name"])!=brand:
            continue
        same_place=research.norm(row.get("location",""))==research.norm(prev.get("location",""))
        same_street=street(row.get("address"))
        if row["source"]==prev["source"] or (same_place and (same_phone(row.get("phone"),prev.get("phone")) or
           len(same_street)>9 and same_street==street(prev.get("address")))):
            return prev["website"]
    return ""


def supplement(rows,path=None):
    """Optional local, licensed Overture GeoJSON sequence. Never assume a name alone identifies a branch."""
    path=path or os.getenv("OVERTURE_PLACES_PATH")
    if not path or not Path(path).is_file():
        return
    lookup={}
    for row in rows:
        if not usable(row.get("website","")) and len(core(row["name"]))>=4:
            lookup.setdefault(core(row["name"]),[]).append(row)
    if not lookup:
        return
    matches={}
    with open(path,encoding="utf-8-sig") as src:
        for line in src:
            try:
                feat=json.loads(line.lstrip("\x1e"))
                p=feat["properties"]
                key=core(p["names"]["primary"])
                if key not in lookup or p.get("operating_status") in ("permanently_closed","temporarily_closed"):
                    continue
                website=next((u for u in p.get("websites") or [] if usable(u)),None)
                if not website:
                    continue
                for row in lookup[key]:
                    location=row["location"].split(",")
                    for address in p.get("addresses") or []:
                        if address.get("country")!=location[-1].strip() or research.norm(address.get("locality"))!=research.norm(location[0]):
                            continue
                        line1=research.norm(address.get("freeform"))
                        same=len(line1)>8 and line1 in research.norm(row.get("address"))
                        if same or any(same_phone(row.get("phone"),n) for n in p.get("phones") or []):
                            matches.setdefault(id(row),{})[website]=p.get("id") or feat["id"]
            except (KeyError,TypeError,ValueError,AttributeError):
                continue
    for row in rows:
        found=matches.get(id(row),{})
        if len(found)==1:
            url,ref=next(iter(found.items()))
            row["website"]=url
            row["overture_id"]=ref
            row.setdefault("sources",{f:row["source"] for f in research.FIELDS if row.get(f)})["website"]="https://explore.overturemaps.org/?id="+str(ref)
            row["attribution"]+=" | Overture Maps · https://docs.overturemaps.org/attribution/"
