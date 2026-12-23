"""Bind a review to the database primary key, independently of display order."""
import hashlib
import json
import re

from contacts import whatsapp_link
import research


def key(row):
    return hashlib.sha256(json.dumps([row["campaign"],row["source"]]).encode()).hexdigest()


def message_id(row,channel,text):
    """A revision belongs to one prospect, campaign and destination."""
    destination=row.get({"Email":"email","WhatsApp":"whatsapp_link"}[channel],"")
    return hashlib.sha256(json.dumps([key(row),channel,destination,text]).encode()).hexdigest()


def bound(db,row):
    stored=db.execute("SELECT data FROM leads WHERE run=? AND identity=?",
                      (row["campaign"],row["source"])).fetchone()
    return bool(stored and dict(json.loads(stored[0]),campaign=row["campaign"])==row)


def matches(row,text):
    normalize=lambda s:" ".join(re.findall(r"\w+",s.casefold()))
    name=normalize(row["name"])
    return bool(name and f" {name} " in f" {normalize(text)} ")


def verified(row,field):
    value=row.get(field) or ""
    source=row.get("sources",{}).get(field,"")
    if not (row.get("identity_verified") and row.get("verification",{}).get(field)=="Business site"
            and source.startswith(("https://","http://"))):
        return False
    if field=="email":
        return bool(re.fullmatch(r"[\w.+%-]+@[\w.-]+\.[a-zA-Z]{2,}",value))
    return bool(whatsapp_link(value))


def readiness(row):
    email=verified(row,"email")
    wa=verified(row,"whatsapp_link")
    channel=row.get("channel","Email")
    needs=(channel in ("Both","Email") and not email) or (channel in ("Both","WhatsApp") and not wa)
    return dict(email=email,whatsapp=wa,needs=needs,
                email_ready=email and research.qualifies(row),
                whatsapp_ready=False)  # No verified consent records in this version.


def can_queue(db,row,channel,text):
    if channel not in ("Email","WhatsApp") or not bound(db,row) or not matches(row,text):
        return False
    if text!=row.get("draft" if channel=="Email" else "whatsapp_draft"):
        return False
    if not readiness(row)[channel.lower()+"_ready"]:
        return False
    return False  # No permission registry, recipient approval or sending adapter yet.
