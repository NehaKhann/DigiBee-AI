import math
import re
import json
import time
from urllib.parse import urlsplit

import pycountry
import locations

from contacts import whatsapp_link
from public_data import AGENT, Unavailable, fetch

CATEGORIES = ["Restaurant", "Cafe", "Hotel", "Dentist", "Clinic", "Pharmacy", "Hairdresser", "Bakery", "Lawyer", "Car repair"]
TAGS = dict(restaurant="amenity", cafe="amenity", hotel="tourism", dentist="amenity", clinic="amenity",
            pharmacy="amenity", hairdresser="shop", bakery="shop", lawyer="office", car_repair="shop")
ENDPOINTS = ("https://maps.vk.com/osm/tools/overpass/api/interpreter",
             "https://overpass.private.coffee/api/interpreter")
PHOTON="https://photon.komoot.io/api/"
CREDIT="© OpenStreetMap contributors, ODbL https://osm.org/copyright"


def resolve(country,city,log,geo=None):
    record=pycountry.countries.get(alpha_2=country)
    nation="Kosovo" if country=="XK" else getattr(record,"name",None)
    if geo and geo["country"]!=country:
        raise ValueError("Select a location in the chosen country.")
    search=geo["name"] if geo else city
    parts=[v.strip() for v in search.split(",") if v.strip()]
    if geo and geo["kind"]!="custom":
        parts=[search]
    if not nation or not parts:
        raise ValueError("Choose a country and enter a place name.")
    if parts[-1].casefold() in (country.lower(),nation.casefold()) and len(parts)>1:
        parts.pop()
    log("Checking the location…",f"Photon {country} {parts}")
    terms=parts.copy()
    params=dict(lang="en",limit=8)
    if geo and geo["kind"]=="city":
        params.update(lat=geo["latitude"],lon=geo["longitude"])
        if geo["region"] and geo["region"]!=search:
            terms.append(geo["region"])
    params["q"]=", ".join(terms+[nation])
    features=fetch(PHOTON,params,"features",log,ttl=86400)
    matches={}
    for f in features["features"]:
        p=f["properties"]
        if p.get("countrycode")!=country or p.get("name","").casefold()!=parts[0].casefold():
            continue
        parents={p.get(k,"").casefold() for k in ("city","state","county","district","locality")}
        if any(x.casefold() not in parents for x in parts[1:]):
            continue
        if p.get("type") not in ("city","district","locality","county","state"):
            continue
        if geo and not locations.corresponds(geo,f):
            continue
        if not p.get("extent"):
            if p["type"] not in ("city","district","locality"):
                continue
            # A search window for point-only places, never an administrative boundary.
            lon,lat=f["geometry"]["coordinates"]
            p["extent"]=[lon-.015,lat+.015,lon+.015,lat-.015]
            p["point_only"]=True
        matches[p["osm_type"],p["osm_id"]]=f
    if len(matches)!=1:
        raise ValueError("We couldn't identify one place. Try the local name or add the city after a comma.")
    f=next(iter(matches.values()))
    p=f["properties"]
    log("Location confirmed.",f"{p['name']} {p['osm_type']}{p['osm_id']} {p['extent']}")
    return f


def bounds(place):
    west,north,east,south=place["properties"]["extent"]
    lon,lat=place["geometry"]["coordinates"]
    dx=.025/max(.15,math.cos(math.radians(lat)))
    return max(south,lat-.025),max(west,lon-dx),min(north,lat+.025),min(east,lon+dx)


def inside(place,lat,lon):
    w,n,e,s=place["properties"]["extent"]
    return s<=lat<=n and w<=lon<=e


def query_for(place,tag,limit):
    p=place["properties"]
    box=",".join(f"{v:.6f}" for v in bounds(place))
    clause=f'["{TAGS[tag]}"="{tag}"]' if tag in TAGS else f'[~"^(shop|office|tourism|amenity|craft|healthcare|leisure|industrial)$"~"^{tag}$"]'
    if tag=="shopping":
        clause='["shop"]["shop"!~"^(vacant|no|closed|disused)$"]'
    if tag=="accommodation":
        clause='["tourism"~"^(hotel|hostel|motel|guest_house|apartment|resort|chalet)$"]'
    return (f'[out:json][timeout:10];area({3600000000+int(p["osm_id"])})->.a;'
            f'nwr{clause}["name"]({box})(area.a);out center {max(40,limit*5)};')


def osm_row(item,city,country,tag,place):
    t=item.get("tags",{})
    coords=item.get("center",item)
    if not t.get("name") or not inside(place,coords.get("lat",-999),coords.get("lon",-999)):
        return
    if tag in TAGS and t.get(TAGS[tag])!=tag:
        return
    if tag=="shopping" and (not t.get("shop") or t["shop"] in ("vacant","no","closed","disused")):
        return
    if tag=="accommodation" and t.get("tourism") not in ("hotel","hostel","motel","guest_house","apartment","resort","chalet"):
        return
    if item.get("type") not in ("node","way","relation") or not isinstance(item.get("id"),int):
        return
    def field(key):
        return t.get("contact:"+key) or t.get(key,"")
    url=field("website") or t.get("url","")
    if url.casefold() in ("no","none","unknown","n/a","-"):
        url=""
    if url and "://" not in url:
        url="https://"+url
    signals=set()
    for key,targets in (("reservation","workflow support booking"),("delivery","orders shop"),
                        ("takeaway","orders shop"),("online_shop","shop orders"),
                        ("facebook","social"),("instagram","social"),("whatsapp","support")):
        if field(key) and field(key)!="no":
            signals.update(targets.split())
    return dict(name=t["name"],website=url,email=field("email"),phone=field("phone"),
                wikidata=t.get("wikidata",""),
                listing_signals=" ".join(sorted(signals)),
                whatsapp_link=whatsapp_link(field("whatsapp")),
                address=", ".join(t[k] for k in ("addr:housenumber","addr:street","addr:city","addr:postcode") if t.get(k)),
                location=f"{city}, {country}",coordinates=f"{coords['lat']}, {coords['lon']}",
                source=f"https://www.openstreetmap.org/{item['type']}/{item['id']}",attribution=CREDIT)


def photon_rows(country,city,place,tag,log):
    p=place["properties"]
    w,n,e,s=p["extent"]
    data=fetch(PHOTON,dict(q=tag.replace("_"," "),osm_tag=TAGS[tag]+":"+tag,lang="en",
                           bbox=f"{w},{s},{e},{n}",limit=30),"features",log,attempts=1)
    for ft in data["features"]:
        info=ft["properties"]
        if info.get("countrycode")!=country or info.get("osm_key")!=TAGS[tag] or info.get("osm_value")!=tag:
            continue
        if info.get(p["type"])!=p["name"] or (p.get("city") and info.get("city")!=p["city"]):
            continue
        lon,lat=ft["geometry"]["coordinates"]
        item=dict(type={"N":"node","W":"way","R":"relation"}.get(info["osm_type"]),id=info["osm_id"],
                  lon=lon,lat=lat,tags={TAGS[tag]:tag,"name":info.get("name"),
                  **{"addr:"+k:info.get(k) for k in ("housenumber","street","city","postcode")}})
        row=osm_row(item,city,country,tag,place)
        if row:
            yield row


def discover(country,city,category,limit,log=lambda msg,detail:None,geo=None,expand=False,eligible=None):
    tag=re.sub(r"\s+","_",category.strip().lower())
    if tag.endswith("s") and tag[:-1] in TAGS:
        tag=tag[:-1]
    if not re.fullmatch(r"[\w-]+",tag):
        raise ValueError("Enter an industry such as Restaurant or Dentist.")
    try:
        place=resolve(country,city,log,geo)
    except (Unavailable,KeyError,TypeError,IndexError):
        raise ValueError("The location service is temporarily unavailable. Please retry later.")
    rows=[]
    complete=False
    p=place["properties"]
    if expand and tag in TAGS and p["type"]=="city":
        box=",".join(f"{v:.6f}" for v in bounds(place))
        name=json.dumps(p["name"],ensure_ascii=False)
        query=(f'[out:json][timeout:10];nwr["{TAGS[tag]}"="{tag}"]["name"]["addr:city"={name}]'
               f'[~"^(website|contact:website)$"~"."]({box});out center {max(40,limit*5)};')
        log("Looking for local businesses with published websites…",query)
        try:
            data=fetch(ENDPOINTS[0],{"data":query},"elements",log,post=True,attempts=2)
            for item in data["elements"]:
                if item.get("tags",{}).get("addr:city")!=p["name"]:
                    continue
                row=osm_row(item,city,country,tag,place)
                if row and row["website"]:
                    rows.append(row)
            available=[r for r in rows if eligible is None or eligible(r)]
            complete=not data.get("remark") and len(unique(available,limit*2))>=limit*2
        except (Unavailable,KeyError,TypeError,IndexError,ValueError) as exc:
            log("Checking other local sources.",type(exc).__name__)
    if not complete and p["osm_type"]=="R" and not p.get("point_only"):
        query=query_for(place,tag,limit)
        for i,url in enumerate(ENDPOINTS):
            if i:
                log("Trying another map service…","Switching server after 4s")
                time.sleep(4)
            log("Searching for businesses…",f"{url} {query}")
            try:
                data=fetch(url,{"data":query},"elements",log,post=True,attempts=1 if i else 2)
                for item in data["elements"]:
                    row=osm_row(item,city,country,tag,place)
                    if row:
                        rows.append(row)
                log(f"Found {len(rows)} map listings.",f"{len(rows)} rows. {data.get('remark','')[:160]}")
                if not data.get("remark") and rows:
                    complete=True
                    break
            except (Unavailable,KeyError,TypeError,IndexError,ValueError) as exc:
                log("Checking other available listings.",type(exc).__name__)
    usable=[x for x in rows if eligible is None or eligible(x)]
    if not complete or (expand and sum(bool(x["website"] and (x["email"] or x["phone"])) for x in usable)<limit):
        import voyage
        if tag=="restaurant":
            log("Checking restaurant listings in travel guides…","Wikivoyage fallback")
            try:
                rows.extend(voyage.restaurants(place,country,city,limit*2,log))
            except (Unavailable,KeyError,TypeError,IndexError,ValueError) as exc:
                log("The travel guide search ended early.",type(exc).__name__)
        usable=[x for x in rows if eligible is None or eligible(x)]
        if tag in TAGS and len(unique(usable,limit*2))<limit*2:
            log("Checking another business index…","Photon POI fallback")
            try:
                rows.extend(photon_rows(country,city,place,tag,log))
            except (Unavailable,KeyError,TypeError,IndexError,ValueError) as exc:
                log("The extra search ended early.",type(exc).__name__)
    if not rows:
        raise ValueError("No matching listings could be verified. Try again later or check the area and industry.")
    return sorted(rows,key=lambda r:not r["website"])


def unique(results, limit):
    found, seen = [], set()
    for r in results:
        try:
            host = (urlsplit(r["website"]).hostname or "").lower().removeprefix("www.")
        except ValueError:
            host = ""
        keys = {r["source"], (r["name"].casefold(), r["address"] or r["coordinates"])}
        if host:
            keys.add(host)
        if keys & seen:
            continue
        seen.update(keys)
        found.append(r)
    return found[:limit]





