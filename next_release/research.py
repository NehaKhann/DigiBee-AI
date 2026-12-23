"""Candidate identity, provenance and qualification. No network or sending."""
import json
import re
import unicodedata
from urllib.parse import urlsplit
import services

FIELDS=("website","email","phone","whatsapp_link")
SIGNALS=["Hiring","Expansion","Supplier requests","Booking or ordering","Website improvements"]
SHARED=("facebook.com","instagram.com","tiktok.com","tripadvisor.com","wa.me","linktr.ee",
        "google.com","booking.com","grab.com","foodpanda.my","linkedin.com","x.com","youtube.com")


def norm(value):
    value=unicodedata.normalize("NFKD",value or "").casefold()
    return "".join(c for c in value if c.isalnum())


def domain(url):
    try:
        return (urlsplit(url).hostname or "").casefold().removeprefix("www.").rstrip(".")
    except ValueError:
        return ""


def shared(host):
    return any(host==s or host.endswith("."+s) for s in SHARED)


def keys(row):
    identity=set()
    host=domain(row.get("website",""))
    if host and not shared(host):
        identity.add(("domain",host))
    if row.get("source"):
        identity.add(("source",row["source"]))
    loc=[norm(p) for p in row.get("location","").split(",")]
    if loc and loc[0] and norm(row["name"]):
        identity.add(("business",norm(row["name"]),loc[0],loc[-1]))
        phone=re.sub(r"\D","",row.get("phone") or "")
        if len(phone)>=8:
            from site_match import core
            if len(core(row["name"]))>=4:
                identity.add(("phone",phone,core(row["name"]),loc[0],loc[-1]))
    return identity


def history(db):
    previous=set()
    for r in db.execute("SELECT data FROM leads"):
        previous.update(keys(json.loads(r[0])))
    return previous


def distinct(rows):
    seen=set()
    for x in rows:
        if not relevant(x,{"category":x.get("category","")}):
            continue
        match=keys(x)
        skip=bool(match & seen)
        seen.update(match)
        if not skip:
            yield x


def relevant(row,cfg):
    name=row["name"].strip()
    tag=cfg["category"].casefold().rstrip("s")
    if not norm(name) or norm(name) in {norm(tag),"unknown","unnamed","restaurant","restaurants","shop","hotel","cafe","foodcourt"}:
        return False
    if re.search(r"\b(food stalls|hawker stalls|street food stalls|various restaurants|food courts?|night markets?|street vendors|permanently closed|closed down)\b",name,re.I):
        return False
    if tag=="restaurant" and re.search(r"\b(attractions|supermarket|food street|shopping mall|train station)\b",name,re.I):
        return False
    excluded=cfg.get("icp",{}).get("exclude",[])
    return not any(norm(v) and norm(v) in norm(name+" "+domain(row.get("website",""))) for v in excluded)


def select(db,rows,cfg):
    stats={"duplicates":0,"irrelevant":0,"candidates":len(rows)}
    previous=history(db)
    current={}
    result=[]
    for row in rows:
        if not relevant(row,cfg):
            stats["irrelevant"]+=1
            continue
        ids=keys(row)
        if previous & ids:
            stats["duplicates"]+=1
            continue
        prior=next((current[k] for k in ids if k in current),None)
        if prior is not None:
            stats["duplicates"]+=1
            # Never transplant contacts between different branches of a shared domain.
            same_address=norm(row.get("address"))==norm(prior.get("address"))
            same_number=bool(row.get("phone") and norm(row["phone"])==norm(prior.get("phone")))
            if (norm(row["name"])==norm(prior["name"]) and row.get("location")==prior.get("location")
                    and (row["source"]==prior["source"] or same_address and (norm(row.get("address")) or same_number))):
                for k in FIELDS:
                    if not prior.get(k) and row.get(k):
                        prior[k]=row[k]
                        prior["sources"][k]=row.get("sources",{}).get(k,row["source"])
                prior["corroboration"]=row["source"]
                if row.get("attribution") and row["attribution"] not in prior["attribution"]:
                    prior["attribution"]+=" | "+row["attribution"]
            continue
        row.setdefault("sources",{k:row["source"] for k in FIELDS if row.get(k)})
        for k in ids:
            current[k]=row
        result.append(row)
    if cfg["provider"]!="Manual":
        result=services.prioritize(result,cfg.get("offers",[]))
        from site_match import usable
        result.sort(key=lambda x:(usable(x.get("website","")),bool(x.get("phone") or x.get("email") or x.get("whatsapp_link")),bool(x.get("address"))),reverse=True)
    return result[:cfg["limit"]],stats


def prepare(x):
    x["verification"]={k:("Public listing" if x.get(k) else "Unknown") for k in FIELDS}
    x.update(researched=False,qualified=False,sales_score=None,need=0,fit=0,contact_points=0,
             technical_score=None,signals={},roles=[],employees=None,alternatives={},rationale=[])


def meaningful(weights):
    minor=("No text H1","No populated meta description","No populated title","No JSON-LD",
           "No social preview","Page served via HTTP","No viewport metadata",
           "At least one image","The checked local business")
    return any(not item.startswith(minor) and weights[item]>0 for item in weights)


def qualifies(x):
    return x.get("qualified",False) and ("need_points" not in x or meaningful(x["need_points"]))


def assess(x,cfg):
    icp=cfg.get("icp",{})
    threshold=icp.get("threshold",60)
    verified=x.get("identity_verified",False)
    researched=verified and x.get("audit")=="Checked"
    reasons=[]
    fit=0
    if x["provider"]!="Manual":
        fit=30
        reasons.append("Industry and area match the public listing (+30).")
    if verified:
        fit+=5
        reasons.append("Business identity and location matched on the linked site (+5).")
    else:
        reasons.append("Identity not cross-checked. Missing fields and failed visits do not establish a need.")
    roles=icp.get("roles",[])
    role_match=any(norm(role) in norm(entry.split(" · ")[0]) for role in roles for entry in x.get("roles",[]) if norm(role))
    if verified and role_match:
        fit+=3
        reasons.append("Published buyer role matches (+3).")
    elif roles:
        reasons.append("Target role unverified or unmatched.")
    size=x.get("employees")
    low,high=icp.get("min_size",0),icp.get("max_size",0)
    size_mismatch=bool(size and ((low and size<low) or (high and size>high)))
    if size and verified and not size_mismatch:
        fit+=2
        reasons.append("Published employee count fits (+2).")
    elif low or high:
        reasons.append("Outside size range." if size_mismatch else "Employee count unknown.")
    allowed=icp.get("signals",SIGNALS)
    evidence={}
    weights={}
    if researched:
        for offer,items in x.get("evidence",{}).items():
            for item in items:
                # Mentions, FAQs and missing social links alone do not establish a need.
                if item.startswith(("The page references","The page explicitly","The page includes FAQs","No links to the five","Some image tags")):
                    continue
                kind="Booking or ordering" if item.startswith(("The page directs","The page mentions a form")) else "Website improvements"
                if kind in allowed:
                    evidence.setdefault(offer,[]).append(item)
                    weights[item]=x["points"][item]
        for kind,quote in x.get("signals",{}).items():
            if kind not in allowed:
                continue
            for offer in cfg["offers"]:
                if kind=="Supplier requests":
                    if not re.search(r"(?<!\w)"+re.escape(offer)+r"(?!\w)",quote,re.I):
                        continue
                    evidence.setdefault(offer,[]).append(quote)
                    weights[quote]=35
                elif set(services.checks(offer)) & {"social","action","workflow","support","local","orders","booking"}:
                    evidence.setdefault(offer,[]).append(quote)
                    weights[quote]=20
    # Technical housekeeping cannot by itself establish a buying need.
    need=min(40 if meaningful(weights) else 15,sum(weights.values()))
    if need:
        reasons.append(f"Selected offer evidence (+{need}).")
    else:
        reasons.append("No verified buying signal or matching need.")
    contact=0
    for field,points in (("email",10),("phone",5),("whatsapp_link",5)):
        if x.get(field) and x["verification"].get(field)=="Business site":
            contact+=points
        elif x.get(field) and field in ("email","phone"):
            contact+=points//2
    if contact:
        reasons.append(f"Public contacts (+{contact}). No marketing consent inferred.")
    score=fit+need+contact
    if need and not meaningful(weights):
        reasons.append("Only minor website issues found. More evidence is needed.")
    eligible=bool(researched and meaningful(weights) and not size_mismatch and score>=threshold)
    x.update(researched=researched,fit=fit,need=need,contact_points=contact,sales_score=score,need_points=weights,
             threshold=threshold,qualified=eligible,rationale=reasons,sales_evidence=evidence)
