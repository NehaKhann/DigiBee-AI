import csv
import io
import json
import sqlite3

DEFAULT = dict(company="DigiBee", services="Website development, WordPress, SEO, E-commerce, Digital marketing",
               knowledge="Mobile-first website development, custom web applications, technical and local SEO, social media marketing, responsive web design, WordPress development, keyword research and on-page SEO. https://digibee.com.my/ | https://www.klfreelancedesigner.com/")


def connect(path="digibee.db"):
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.executescript("""
    CREATE TABLE IF NOT EXISTS email_test_requests(request_id TEXT PRIMARY KEY,sender TEXT,recipient TEXT,subject TEXT,body TEXT,status TEXT,created TEXT DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS profiles(company TEXT PRIMARY KEY, services TEXT, knowledge TEXT);
    CREATE TABLE IF NOT EXISTS company_settings(company TEXT PRIMARY KEY, settings TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS usage_log(provider TEXT, day TEXT);
    CREATE TABLE IF NOT EXISTS run_floor(slot INTEGER PRIMARY KEY,last_id INTEGER);
    CREATE TABLE IF NOT EXISTS inbox_files(draft TEXT,asset TEXT,name TEXT,content BLOB,origin TEXT,PRIMARY KEY(draft,asset));
    CREATE TABLE IF NOT EXISTS inbox_choices(draft TEXT,asset TEXT,PRIMARY KEY(draft,asset));
    CREATE TABLE IF NOT EXISTS inbox_limits(company TEXT PRIMARY KEY,mb INTEGER);
    CREATE TABLE IF NOT EXISTS email_designs(draft TEXT PRIMARY KEY,revision INTEGER,design TEXT);
    CREATE TABLE IF NOT EXISTS email_templates(id TEXT PRIMARY KEY,company TEXT,name TEXT COLLATE NOCASE,design TEXT,revision INTEGER,UNIQUE(company,name));
    CREATE TABLE IF NOT EXISTS draft_edits(run INTEGER,identity TEXT,channel TEXT,original TEXT,body TEXT,revision INTEGER,updated TEXT DEFAULT CURRENT_TIMESTAMP,PRIMARY KEY(run,identity,channel));
    CREATE TABLE IF NOT EXISTS apify_balance(slot INTEGER PRIMARY KEY,spent REAL,included REAL,cap REAL,checked TEXT);
    CREATE TABLE IF NOT EXISTS research_budget(slot INTEGER PRIMARY KEY CHECK(slot=1), daily INTEGER, cycle INTEGER);
    CREATE TABLE IF NOT EXISTS site_search_cache(fingerprint TEXT PRIMARY KEY, urls TEXT, expires INTEGER);
    CREATE TABLE IF NOT EXISTS email_suppression(company TEXT, address TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY(company,address));
    CREATE TABLE IF NOT EXISTS mail_reviews(revision TEXT PRIMARY KEY, company TEXT, run INTEGER, prospect TEXT, address TEXT, status TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS mail_events(id INTEGER PRIMARY KEY, company TEXT, revision TEXT, event TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS mail_outbox(company TEXT, run INTEGER, prospect TEXT, address TEXT, revision TEXT UNIQUE, status TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY(company,run,address));
    CREATE TABLE IF NOT EXISTS workflow_state(ticket TEXT PRIMARY KEY, status TEXT, result TEXT, updated TEXT DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS workflow_requests(ticket TEXT PRIMARY KEY,stage TEXT,run INTEGER,prospect TEXT,created TEXT DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS campaign_receipts(run INTEGER,kind TEXT,credits INTEGER);
    CREATE TABLE IF NOT EXISTS firecrawl_receipts(kind TEXT, credits INTEGER, received TEXT DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS firecrawl_balance(slot INTEGER PRIMARY KEY, plan INTEGER, remaining INTEGER,
        start TEXT, end TEXT, reserve INTEGER, checked TEXT);
    CREATE TABLE IF NOT EXISTS research_history(run INTEGER, identity TEXT, saved TEXT DEFAULT CURRENT_TIMESTAMP, data TEXT);
    CREATE TABLE IF NOT EXISTS knowledge_files(company TEXT, filename TEXT, content BLOB, PRIMARY KEY(company,filename));
    CREATE TABLE IF NOT EXISTS runs(id INTEGER PRIMARY KEY, started TEXT DEFAULT CURRENT_TIMESTAMP,
        config TEXT, status TEXT DEFAULT 'Incomplete', log TEXT DEFAULT '');
    CREATE TABLE IF NOT EXISTS leads(run INTEGER, identity TEXT, data TEXT, PRIMARY KEY(run, identity));
    """)
    if not db.execute("SELECT 1 FROM profiles").fetchone():
        profile(db, DEFAULT)
    return db


def profile(db, p):
    with db:
        db.execute("INSERT OR REPLACE INTO profiles VALUES(:company,:services,:knowledge)", p)


def start(db, config):
    with db:
        return db.execute("""INSERT INTO runs(id,config) SELECT max(coalesce(max(id),0),
            coalesce((SELECT last_id FROM run_floor),0))+1,? FROM runs""",(json.dumps(config),)).lastrowid


def record(db, run, message, state="Incomplete"):
    with db:
        db.execute("UPDATE runs SET log=log||?||char(10), status=? WHERE id=?", (message, state, run))


def save(db, run, lead):
    with db:
        db.execute("INSERT OR REPLACE INTO leads VALUES(?,?,?)", (run, lead["source"], json.dumps(lead)))


def rows(db, run):
    return sorted([json.loads(r[0]) for r in db.execute("SELECT data FROM leads WHERE run=?", (run,))],
                  key=lambda r: r["score"] if r["score"] is not None else -1, reverse=True)


def export(rows):
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(rows[0])
    for row in rows:
        writer.writerow("'" + v if isinstance(v, str) and v.lstrip().startswith(("=", "+", "-", "@")) else v
                        for v in row.values())
    return out.getvalue().encode("utf-8-sig")

