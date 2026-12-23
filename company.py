"""Profile settings and assets live locally outside campaign snapshots."""
import base64
import io
import json
import re
from urllib.parse import urlsplit
from pathlib import Path
from PIL import Image
import services


def defaults(name):
    digi=name=="DigiBee"
    return dict(company=name,sites=[services.D,services.K] if digi else [],
                phone="+60 18 204 4350" if digi else "",primary="#075644",accent="#FFCF37",
                language="English",tone="Professional",signature="",disabled=[],threshold=60)


def load(db,name):
    cfg=defaults(name)
    row=db.execute("SELECT settings FROM company_settings WHERE company=?",(name,)).fetchone()
    if row:
        cfg.update(json.loads(row[0]))
    return cfg


def save(db,cfg):
    with db:
        db.execute("INSERT OR REPLACE INTO company_settings VALUES(?,?)",(cfg["company"],json.dumps(cfg)))


def logo(data):
    with Image.open(io.BytesIO(data)) as im:
        if im.width*im.height>12000000 or im.format not in ("PNG","JPEG"):
            raise ValueError("Choose a smaller PNG or JPEG.")
        im.thumbnail((600,250))
        buf=io.BytesIO()
        im.convert("RGBA").save(buf,"PNG")
        return base64.b64encode(buf.getvalue()).decode()


def valid(url):
    try:
        p=urlsplit(url)
        return bool(p.scheme in ("https","http") and p.hostname and not p.username and not p.password
                    and not p.query and not p.fragment and not re.search(r"[\s\\]",url))
    except ValueError:
        return False


def brand(c):
    b=defaults(c["company"])
    b.update(c.get("brand",{}))
    if b["company"]!=c["company"]:
        raise ValueError("Brand mismatch")
    if not b.get("logo") and b["company"]=="DigiBee":
        b["logo"]=base64.b64encode(Path(__file__).with_name("digibee-logo.png").read_bytes()).decode()
    return b


def footer(b):
    return "  /  ".join(v for v in [b["company"],next(iter(b["sites"]),"").removeprefix("https://").rstrip("/"),b.get("phone"),b.get("email")] if v)


def save_document(db,name,file):
    data=file.getvalue()
    if len(data)>10000000 or not data.startswith(b"%PDF-"):
        raise ValueError("Choose a PDF up to 10 MB.")
    with db:
        db.execute("INSERT OR REPLACE INTO knowledge_files VALUES(?,?,?)",(name,file.name,data))
