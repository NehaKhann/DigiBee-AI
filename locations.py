"""Local search labels and map validation for GeoNames places."""
from collections import Counter
from functools import lru_cache
import json
import math
from pathlib import Path
from zipfile import ZipFile

CUSTOM="Custom location…"


@lru_cache(maxsize=8)
def options(country):
    with ZipFile(Path(__file__).with_name("locations.zip")) as bundle:
        try:
            rows=json.loads(bundle.read(country+".json"))
        except KeyError:
            return {}
    def title(row):
        _,name,state,_,lat,_=row
        if lat is None:
            return name+" · Region"
        return name+", "+state if state and state!=name else name
    totals=Counter(title(row) for row in rows)
    def label(row):
        key=title(row)
        if totals[key]>1 and row[3]:
            key+=", "+row[3]
        return key
    counts=Counter(label(row) for row in rows)
    output={}
    for row in sorted(rows,key=lambda r:label(r).casefold()):
        identifier,name,state,county,lat,lon=row
        key=label(row)
        if counts[key]>1:
            key+=f" · #{identifier}"
        output[key]=dict(country=country,name=name,region=state,geonames_id=identifier,
                         latitude=lat,longitude=lon,kind="region" if lat is None else "city",
                         ambiguous=totals[title(row)]>1)
    return output


def distance_km(hint,lon,lat):
    y1,y2=map(math.radians,(hint["latitude"],lat))
    dx=math.radians(lon-hint["longitude"])
    a=math.sin((y2-y1)/2)**2+math.cos(y1)*math.cos(y2)*math.sin(dx/2)**2
    return 12742*math.asin(min(1,math.sqrt(a)))


def corresponds(hint,feature):
    p=feature["properties"]
    if p["countrycode"]!=hint["country"]:
        return False
    if hint["kind"]=="custom":
        return (p["osm_type"],p["osm_id"])==(hint["osm_type"],hint["osm_id"])
    if hint["kind"]=="region":
        return p["type"] in ("state","county") or p.get("extra",{}).get("admin_level")=="4"
    if p["type"] in ("country","state","county"):
        return False
    lon,lat=feature["geometry"]["coordinates"]
    if distance_km(hint,lon,lat)>20:
        return False
    if p.get("extent"):
        w,n,e,s=p["extent"]
        return w<=hint["longitude"]<=e and s<=hint["latitude"]<=n
    return distance_km(hint,lon,lat)<3
