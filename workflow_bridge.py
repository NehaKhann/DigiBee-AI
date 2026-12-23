"""Opt-in loopback bridge. Records workflow requests, never executes outbound actions."""
import hmac
import json
import os
import re
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from dotenv import load_dotenv
import recipient
import storage

STAGES={"campaign","discovery","research","qualification","drafts","daily-report"}
PLANNED={"email-send","whatsapp-send","replies","follow-ups","meetings"}


def register(db,event):
    stage=event.get("stage")
    if not isinstance(stage,str) or not isinstance(event.get("prospect_id",""),str):
        return 400,{"status":"invalid"}
    if stage in PLANNED:
        return 403,{"status":"disabled"}
    ticket=event.get("request_id","")
    run=event.get("campaign_id")
    if stage not in STAGES or not isinstance(ticket,str) or not re.fullmatch(r"[A-Za-z0-9_-]{8,100}",ticket):
        return 400,{"status":"invalid"}
    if type(run)!=int or not 0<run<2**63 or not db.execute("SELECT 1 FROM runs WHERE id=?",(run,)).fetchone():
        return 404,{"status":"campaign unavailable"}
    key=event.get("prospect_id")
    if stage in {"research","qualification","drafts"} or key:
        if not key or key not in {recipient.key(dict(row,campaign=run)) for row in storage.rows(db,run)}:
            return 409,{"status":"check recipient"}
    with db:
        db.execute("CREATE TABLE IF NOT EXISTS workflow_requests(ticket TEXT PRIMARY KEY, stage TEXT, run INTEGER, prospect TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP)")
        saved=db.execute("INSERT OR IGNORE INTO workflow_requests(ticket,stage,run,prospect) VALUES(?,?,?,?)",
                         (ticket,stage,run,key)).rowcount
        if saved:
            db.execute("INSERT INTO workflow_state(ticket,status) VALUES(?,'registered')",(ticket,))
    return (202 if saved else 409),{"status":"recorded for review" if saved else "duplicate request"}


def status(db,ticket):
    row=db.execute("SELECT status,result,updated FROM workflow_state WHERE ticket=?",(ticket,)).fetchone()
    if not row:
        return 404,{"status":"unknown"}
    return 200,dict(reference=ticket,status=row["status"],updated=row["updated"],result=json.loads(row["result"] or "{}"))


def preview(db,data):
    import presentation
    import insights
    import research
    stage=data.get("stage")
    if not isinstance(stage,str):
        return 400,dict(status="invalid")
    if stage in PLANNED:
        return 200,dict(status="blocked",stage=stage,reason="External actions disabled")
    code,result=register(db,data)
    ticket=data.get("request_id")
    if code==409:
        previous=db.execute("SELECT stage,run,prospect FROM workflow_requests WHERE ticket=?",(ticket,)).fetchone()
        if previous and tuple(previous)==(stage,data["campaign_id"],data.get("prospect_id")):
            return status(db,ticket)
    if code!=202:
        return code,result
    try:
        runs=presentation.load(db)
        r=runs[data["campaign_id"]]
        rows=r["leads"]
        if stage in ("campaign","discovery"):
            report=dict(provider=r["config"].get("provider"),requested=r["config"].get("limit"),
                        saved=len(rows),website_hints=sum(bool(x.get("website")) for x in rows),
                        duplicates=r["config"].get("research_stats",{}).get("duplicates",0))
        elif stage=="daily-report":
            day=r["started"][:10]
            cohort=[v for v in runs.values() if v["started"][:10]==day and
                    v["config"]["company"]==r["config"]["company"]]
            report=dict(day=day,campaigns=len(cohort),metrics=insights.stats(cohort))
        else:
            x=next(v for v in rows if recipient.key(v)==data["prospect_id"])
            report=dict(assessment=insights.bucket(x),score=x.get("sales_score"),qualified=research.qualifies(x),
                        matched=bool(x.get("identity_verified")),readiness=recipient.readiness(x))
            if stage=="drafts":
                import materials,company,hashlib
                config=dict(r["config"],brand=company.load(db,r["config"]["company"]))
                if research.qualifies(x) and materials.offers(x,config):
                    report["document_hashes"]={
                        label:hashlib.sha256(materials.pdf(x,config,personal)).hexdigest()
                        for label,personal in (("brochure",False),("review",True))
                        if not personal or materials.recommendations(x,config)}
                report["messages"]=[recipient.message_id(x,ch,x[k]) for ch,k in
                    (("Email","draft"),("WhatsApp","whatsapp_draft")) if x.get(k) and recipient.matches(x,x[k])]
        state="previewed"
    except Exception:
        state,report="failed",{"reason":"Review the campaign record locally"}
    with db:
        db.execute("UPDATE workflow_state SET status=?,result=?,updated=CURRENT_TIMESTAMP WHERE ticket=?",
            (state,json.dumps(report),ticket))
    return status(db,ticket)


class Bridge(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def do_POST(self):
        result={}
        code=401
        authorized=hmac.compare_digest(
            self.headers.get("Authorization","").encode(),
            getattr(self.server,"auth",b"")
        )
        if self.path not in ("/v1/requests","/v1/preview","/v1/status"):
            code=404
            result={"status":"unknown endpoint"}
        elif not authorized:
            code=401
            result={"status":"unauthorized"}
        else:
            try:
                length=int(self.headers.get("Content-Length","0"))
                if not 0<length<=4096:
                    raise ValueError("invalid body length")
                data=json.loads(self.rfile.read(length))
                if not isinstance(data,dict):
                    raise TypeError("json body must be an object")
                allowed={"request_id","stage","campaign_id","prospect_id"}
                if set(data)-allowed:
                    raise TypeError("unknown payload fields")
                db=storage.connect(os.getenv("DIGIBEE_DB","digibee.db"))
                try:
                    if self.path=="/v1/status":
                        code,result=status(db,data.get("request_id"))
                    elif self.path=="/v1/preview":
                        code,result=preview(db,data)
                    else:
                        code,result=register(db,data)
                finally:
                    db.close()
            except json.JSONDecodeError:
                code=400
                result={"status":"invalid json"}
            except (ValueError,TypeError) as exc:
                code=400
                result={"status":"invalid", "detail":str(exc)}
            except Exception:
                code=503
                result={"status":"unavailable"}
        self.send_response(code)
        self.send_header("Content-Type","application/json")
        self.end_headers()
        self.wfile.write(json.dumps(result).encode())


if __name__=="__main__":
    load_dotenv()
    token=os.getenv("DIGIBEE_BRIDGE_TOKEN","")
    if len(token)<32:
        raise SystemExit("Configure a long random local bridge token first.")
    server=ThreadingHTTPServer(("127.0.0.1",8512),Bridge)
    server.auth=("Bearer "+token).encode()
    server.serve_forever()
