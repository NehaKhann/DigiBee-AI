"""DigiBee's private OpenStreetMap lookup. No arbitrary URLs, queries or proxies."""
import json
import os
import re
from urllib.parse import urlencode
from urllib.request import Request,build_opener,HTTPRedirectHandler,ProxyHandler


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args):
        return None


def request(url,body=None,internal=False):
    headers={"User-Agent":"DigiBeeAI/1.1 (https://digibee.com.my/)"}
    if internal:
        headers["Authorization"]="Bearer "+os.environ["APIFY_TOKEN"]
        headers["Content-Type"]="application/json"
    with build_opener(ProxyHandler({}),NoRedirect).open(Request(url,data=body,headers=headers),timeout=22) as response:
        raw=response.read(2500001)
        if len(raw)>2500000:
            raise ValueError()
        if internal and body is not None:
            return {}
        return json.loads(raw) if raw.strip() else {}


TAGS=dict(restaurant="amenity",cafe="amenity",hotel="tourism",dentist="amenity",
          clinic="amenity",pharmacy="amenity",hairdresser="shop",bakery="shop",lawyer="office",car_repair="shop")


def photon(data,key,category):
    w,n,e,s=map(float,data["extent"])
    if not (-90<=s<n<=90 and -180<=w<e<=180 and n-s<1 and e-w<1):
        return []
    query=urlencode(dict(q=category.replace("_"," "),osm_tag=key+":"+category,lang="en",
                         bbox=f"{w},{s},{e},{n}",limit=30))
    rows=[]
    for feature in request("https://photon.komoot.io/api/?"+query)["features"][:30]:
        prop=feature["properties"]
        if (prop.get("countrycode")!=data["country"] or
            prop.get("osm_key")!=key or prop.get("osm_value")!=category or
            prop.get("city")!=data["city"] or not prop.get("name")):
            continue
        lon,lat=feature["geometry"]["coordinates"]
        if w<=lon<=e and s<=lat<=n:
            tags={"name":prop["name"],key:category}
            for field in ("street","city","postcode","housenumber"):
                if prop.get(field):
                    tags["addr:"+field]=prop[field]
            rows.append(dict(type={"N":"node","W":"way","R":"relation"}.get(prop["osm_type"]),
                             id=prop["osm_id"],lat=lat,lon=lon,tags=tags,via="Photon"))
    return rows


def lookup(data):
    category=data["category"]
    key=TAGS[category]
    s,w,n,e=map(float,data["bounds"])
    region=int(data["relation"])
    limit=int(data["limit"])
    if not (-90<=s<n<=90 and -180<=w<e<=180 and n-s<=.06 and e-w<=.34 and
            0<region<1000000000 and 1<=limit<=20):
        raise ValueError()
    query=(f'[out:json][timeout:14];area({3600000000+region})->.a;'
           f'nwr["{key}"="{category}"]["name"]({s:f},{w:f},{n:f},{e:f})(area.a);'
           f'out center {min(100,max(20,limit*5))};')
    try:
        result=request("https://overpass.private.coffee/api/interpreter",urlencode({"data":query}).encode())
        if not result.get("elements"):
            raise ValueError()
    except (ValueError,OSError):
        if data.get("occasionalFallback") is True:
            return photon(data,key,category)
        raise
    allowed={"name",key,"addr:housenumber","addr:street","addr:city","addr:postcode","wikidata",
             "website","url","phone","email","whatsapp","reservation","takeaway","delivery","online_shop"}
    items=[]
    for record in result["elements"][:100]:
        tags=record.get("tags",{})
        if tags.get(key)!=category or not tags.get("name"):
            continue
        kept={}
        for field,value in tags.items():
            tag=field.removeprefix("contact:")
            if tag not in allowed or not isinstance(value,str) or len(value)>400:
                continue
            if tag=="email" and not re.fullmatch(r"(?:office|hello|sales|info|contact|bookings?|reservations?|support|admin|orders|enquiries|team)@[\w.-]+\.[a-z]+",value,re.I):
                continue
            kept[field]=value
        items.append({**{k:record[k] for k in ("id","type","lat","lon","center") if k in record},"tags":kept})
    return items


def main():
    base="https://api.apify.com/v2/"
    store=os.environ["ACTOR_DEFAULT_KEY_VALUE_STORE_ID"]
    dataset=os.environ["ACTOR_DEFAULT_DATASET_ID"]
    data=request(base+"key-value-stores/"+store+"/records/INPUT",internal=True)
    items=lookup(data)
    if items:
        request(base+"datasets/"+dataset+"/items",json.dumps(items).encode(),True)
    print("OpenStreetMap listings saved:",len(items))


if __name__=="__main__":
    try:
        main()
    except Exception as error:
        print("Lookup unavailable:",type(error).__name__)
        raise SystemExit(1)
