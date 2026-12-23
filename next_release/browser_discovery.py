"""Explicit operator-only browser matrix against the isolated 8505 QA server."""
import json,re,sqlite3,sys
from pathlib import Path
from playwright.sync_api import sync_playwright
from qa_sources import SCENARIOS
import research

def run(path,cases):
    db=sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True)
    assert path.name=="fixture.db" and path.parent.name.startswith("qa-manual-")
    out=path.parent/"proof"
    out.mkdir(exist_ok=True)
    url="http://127.0.0.1:8505/"
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel="chrome",headless=True)
        p=browser.new_page(viewport={"width":1440,"height":1020})
        p.route("**/*",lambda r:r.continue_() if r.request.url.startswith(url) else r.abort())
        p.set_default_timeout(10000)
        def wait(ms=650):
            p.wait_for_timeout(ms)
            if p.locator('[data-testid=stException]').count():
                raise RuntimeError(p.locator('[data-testid=stException]').first.inner_text()[:190])
        def click(t):
            p.get_by_text(t,exact=True).first.click()
            wait()
        def nav(t):
            p.locator('[data-testid=stSidebar]').get_by_text(t,exact=True).first.click()
            wait(900)
        def choose(label,v):
            b=p.get_by_role("combobox",name=re.compile("^"+label)).first
            b.click()
            b.fill(v)
            p.get_by_role("option",name=re.compile("^"+re.escape(v)+"(,|$)")).first.click()
            wait(850)
        def capture(name,focus=None):
            if focus:
                p.get_by_text(focus,exact=True).first.evaluate("e=>e.scrollIntoView({block:'center'})")
            wait(350)
            p.screenshot(path=out/(name+".png"))
        try:
            p.goto(url)
            p.get_by_text("SIMULATED REVIEW",exact=False).first.wait_for(timeout=35000)
            for tag in cases:
                if tag!=cases[0]:
                    p.goto(url+"?check="+tag)
                    p.get_by_text("SIMULATED REVIEW",exact=False).first.wait_for(timeout=20000)
                scenario=int(tag) if tag.isdigit() else 0
                apify=tag not in ("B","D","E")
                remote=tag not in ("B","C","E")
                nav("AI Agent")
                if apify:click("Apify discovery · simulated")
                if remote:click("Firecrawl research · simulated")
                if scenario:choose("QA scenario",SCENARIOS[scenario])
                choose("City or region","Malacca" if tag=="E" else "Kuala Lumpur")
                if tag!="E":choose("Industry","Restaurant")
                click("Both")
                click("Prepare AI drafts for qualified leads")
                if tag=="A":capture("A-settings","QA scenario")
                before=db.execute("SELECT max(id) FROM runs").fetchone()[0]
                click("Start campaign")
                p.get_by_text("Campaign history",exact=True).first.wait_for(timeout=40000)
                wait(1050)
                rid,status,c=db.execute("SELECT id,status,config FROM runs ORDER BY id DESC LIMIT 1").fetchone()
                c=json.loads(c)
                rows=[json.loads(t[0]) for t in db.execute("SELECT data FROM leads WHERE run=?",(rid,))]
                count=len(rows)
                qualified=sum(map(research.qualifies,rows))
                emails=sum(bool(x.get("draft")) for x in rows)
                wa=sum(bool(x.get("whatsapp_draft")) for x in rows)
                pages=sum(bool(x.get("firecrawl_pages")) for x in rows)
                contacts=sum(bool(x.get("email")) for x in rows)
                result=[tag,rid,c["provider"],remote,status,count,qualified,contacts,emails,wa,pages]
                print(result,flush=True)
                assert rid>before and c["simulated"] and c["qa_scenario"]==SCENARIOS[scenario]
                assert c["limit"]==5 and c["depth"]==3 and c["icp"]["threshold"]==60 and c["channel"]=="Both" and c["ai_requested"]
                assert c["country"]=="MY" and c["category"]==("Accommodation" if tag=="E" else "Restaurant") and c["service"]=="SEO"
                assert (c["provider"]=="Apify")==apify and c["remote_research"]==remote
                assert count=={1:2,2:3,5:0,10:2}.get(scenario,5)
                assert status==("Failed" if scenario==5 else "Saved")
                assert qualified==(0 if scenario==7 else count)
                assert emails==wa==(0 if scenario==8 else qualified)
                assert contacts==(0 if scenario==6 else count)
                assert pages==(count if remote and scenario not in (4,9) else 0)
                capture(tag+"-results","Campaign history")
                capture(tag+"-activity","Campaign activity")
                if not scenario:
                    click("Review leads")
                    p.get_by_text("5 matching entries",exact=False).first.wait_for()
                    if tag=="A":capture("A-leads","Visible columns")
                    nav("Inbox")
                    choose("Campaign","#"+str(rid)+" · "+c["category"]+" · "+c["city"]+" · "+__import__("activity").local_time(dict(config=c,started=db.execute("select started from runs where id=?",(rid,)).fetchone()[0]))[:10])
                    p.get_by_text("5 matching businesses",exact=True).first.wait_for()
                    b=p.get_by_role("combobox",name=re.compile("^Select a business")).first
                    b.click()
                    p.get_by_role("option").first.click()
                    wait(1100)
                    subject=p.get_by_role("textbox",name="Subject",exact=True).first.input_value()
                    assert any(x["name"] in subject for x in rows)
                    if tag=="A":capture("A-inbox","Subject")
                    nav("Dashboard")
                    assert "#"+str(rid) in p.locator("body").inner_text()
                    if tag=="A":capture("A-dashboard","Recent campaigns")
                    nav("Reports")
                    b=p.get_by_role("combobox",name=re.compile("^Campaign")).first
                    b.click()
                    p.get_by_role("option",name=re.compile("^#"+str(rid)+r"\s")).first.click()
                    p.keyboard.press("Escape")
                    wait(1050)
                    assert p.locator('[data-testid=stMetricValue]').first.inner_text()=="5"
                    if tag=="A":capture("A-report","Saved entries")
                (out/(tag+".json")).write_text(json.dumps(result))
                print("verified",tag,flush=True)
        except Exception:
            p.screenshot(path=path.parent/"qa-debug.png")
            print(ascii(p.locator("body").inner_text()[:600]))
            raise
        finally:
            browser.close()
if __name__=="__main__":
    run(Path(sys.argv[1]),sys.argv[2:])
