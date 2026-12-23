"""Presentation rules for saved campaigns, including older email-only rows."""
import json
import requests
import os

import drafts
from research import distinct,qualifies

PAGES = {"Dashboard":"space_dashboard", "AI Agent":"auto_awesome", "Campaigns":"campaign",
         "Leads":"groups", "Inbox":"inbox", "Reports":"bar_chart", "Settings":"settings"}

FINDINGS = {
    "No populated title":"Add a page title so visitors can recognize the business in browser tabs.",
    "No populated meta description":"Add a short page summary that search engines can use in results.",
    "No text H1":"Add a clear main heading to explain what the business offers.",
    "No viewport metadata":"Check the mobile layout. The page lacks a screen sizing instruction.",
    "Page served via HTTP":"This visit used HTTP. Check whether visitors can use a secure HTTPS address."
}


def load(db):
    runs = {}
    for row in db.execute("SELECT * FROM runs ORDER BY id DESC"):
        runs[row["id"]] = dict(row, config=json.loads(row["config"]), leads=[])
    for row in db.execute("SELECT run,identity,data FROM leads ORDER BY run DESC"):
        lead = json.loads(row["data"])
        if lead.get("source")!=row["identity"]:
            raise ValueError("Prospect identity mismatch. Review campaign storage.")
        lead["campaign"] = row["run"]
        runs[row["run"]]["leads"].append(lead)
    for run in runs.values():
        run["leads"].sort(key=rank, reverse=True)
    return runs


def rank(x):
    return (qualifies(x),x.get("sales_score") or 0,x.get("score") or 0)


def contact(x):
    return any(x.get(k) for k in ("email","phone","whatsapp_link"))


def count(x):
    return sum(bool(x.get(body)) for body,_ in drafts.CHANNELS.values())


def stats(rows):
    unique=list(distinct(rows))
    return {"Discovered":len(unique), "Qualified":sum(qualifies(x) for x in unique),
            "Contactable":sum(contact(x) for x in unique), "Drafts":sum(map(count,rows))}


def status(x):
    if "qualified" not in x:
        return "Legacy audit"
    if qualifies(x):
        return "Qualified"
    if x.get("qualified"):
        return "Previously qualified · limited evidence"
    return "Below criteria" if x.get("researched") else "Needs research"


def title(run):
    c = run["config"]
    return f"{c['category']} · {c['city']}, {c['country']}"


def check_connection():
    try:
        response = requests.get(f"https://generativelanguage.googleapis.com/v1beta/models/{drafts.MODEL}",
                                headers={"x-goog-api-key":os.environ["GEMINI_API_KEY"]},
                                timeout=8,allow_redirects=False)
        return response.status_code == 200 and bool(response.json().get("name"))
    except (requests.RequestException, ValueError, KeyError):
        return False
