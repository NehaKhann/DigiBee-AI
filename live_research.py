"""Explicit local verification. Uses an isolated database and never sends messages."""
import json
import sys
from pathlib import Path
import storage
import locations
import services
import campaign


def run(country,city,industry,n):
    Path(".ui-review").mkdir(exist_ok=True)
    db=storage.connect(".ui-review/"+("repeat" if "--seo" in sys.argv else "research")+".db")
    if not db.execute("select 1 from runs").fetchone():
        production=storage.connect()
        production.backup(db)
        production.close()
    offers=["SEO","Website development","Website redesign","E-commerce","Digital marketing"]
    if "--seo" in sys.argv:
        offers=["SEO"]
    cfg=dict(storage.DEFAULT,city=city,country=country,geo=locations.options(country)[city],
             category=industry,provider="OpenStreetMap",limit=n,channel="Both",icp={"threshold":60},
             service=", ".join(offers),offers=offers,service_sources={x:services.CATALOG[x][1] for x in offers})
    rid=campaign.run(db,cfg,lambda f,msg:print(msg.encode("ascii","replace"),flush=True))
    data=storage.rows(db,rid)
    print("RUN",rid,len(data),json.loads(db.execute("select config from runs where id=?",(rid,)).fetchone()[0]).get("research_stats"))
    for x in sorted(data,key=lambda x:x["sales_score"],reverse=True):
        print(x["name"].encode("ascii","replace"),x["sales_score"],x["qualified"],x["audit"],x.get("identity_verified"))
    for x in data:
        if x["qualified"]:
            campaign.generate(db,rid,cfg,x)
            print("Gemini",x["draft_status"],x["whatsapp_status"])
            break
    db.close()


if __name__=="__main__":
    run(sys.argv[1],sys.argv[2],sys.argv[3],int(sys.argv[4]))
