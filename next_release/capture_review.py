"""Run only from assembled isolated preview. Real browser, simulated providers."""
import csv,os,time,sys,subprocess,tempfile,sqlite3,zipfile,socket,hashlib,io
from pathlib import Path
from datetime import datetime,timezone
from urllib.request import urlopen
from playwright.sync_api import sync_playwright
import openpyxl
import pypdfium2 as pdf
import re

root=Path.cwd()
assert root.name=="studio-preview" and root.parent.name==".ui-review"
work=Path(tempfile.mkdtemp(prefix="qa-",dir=root))
folder=work/"DigiBee_Review_Package"
names="00_START_HERE 01_Dashboard 02_AI_Agent 03_Campaigns 04_Leads 05_Inbox 06_Reports 07_Settings 08_End_to_End_Flows 09_Sample_Exports 10_Test_Results 11_Architecture_and_n8n 12_Known_Issues".split()
dirs=[folder/name for name in names]
for d in dirs:d.mkdir(parents=True)
env=dict(os.environ,DIGIBEE_FIXTURE="isolated",DIGIBEE_DB=str(work/"fixture.db"))
for k in list(env):
    if k.startswith(("APIFY","FIRECRAWL","GEMINI","DIGIBEE_SMTP","DIGIBEE_BRIDGE","OVERTURE")):
        env[k]=""
with socket.socket() as sock:
    sock.bind(("127.0.0.1",0))
    port=sock.getsockname()[1]
url=f"http://127.0.0.1:{port}"
print(work,flush=True)
shots=[]
def wait(ms=550):
    p.wait_for_timeout(ms)
    if p.locator('[data-testid=stException]').count():
        raise RuntimeError(p.locator('[data-testid=stException]').first.inner_text()[:350])

def shot(i,name,focus=None):
    if focus:
        focus.first.evaluate("e=>e.scrollIntoView({block:'center'})")
    wait(230)
    path=dirs[i]/(name+".png")
    p.screenshot(path=path,animations="disabled")
    shots.append(path.relative_to(folder).as_posix())
    print(name,flush=True)

def text(v):
    return p.get_by_text(v,exact=True).first
def button(v):
    return p.get_by_role("button",name=v,exact=True).first
def click(v):
    button(v).click()
    wait()
def top():
    p.locator('[data-testid=stMain]').evaluate("e=>e.scrollTop=0")
def nav(i):
    label=names[i][3:].replace("_"," ")
    if i in (3,4):label="Campaigns & Leads"
    p.locator('[data-testid=stSidebar]').get_by_text(label,exact=True).first.click()
    p.get_by_role("heading",name=label,exact=True).first.wait_for()
    wait(800)
    if i==4:
        click("All Leads")
        wait(600)
    top()
def openbox(label):
    p.locator("summary").filter(has_text=label).first.click()
    wait(320)
def reset_panel():
    def ensure():
        if not p.locator("details").filter(has=p.locator("summary").filter(has_text="Reset test data")).first.evaluate("el=>el.open"):
            openbox("Reset test data")
    ensure()
    check=p.get_by_role("checkbox",name="I understand this clears local test history")
    if not check.is_checked():
        text("I understand this clears local test history").click()
        wait(850)
    ensure()
    text("Type RESET TEST DATA to confirm").wait_for()
def combo(label):
    return p.get_by_role("combobox",name=re.compile("^"+label)).first
def dropdown(label,i,name,search="",choose=False):
    box=combo(label)
    box.click()
    if search:box.fill(search)
    p.get_by_role("option").first.wait_for()
    shot(i,name)
    if choose:
        p.get_by_role("option").first.click()
        wait(850)
    else:p.keyboard.press("Escape")
def tab(v):
    p.get_by_role("tab",name=v,exact=True).first.click()
    wait(240)
def check_copy(label,expected):
    p.evaluate("window.fixtureClip = ''")
    text(label).click()
    wait(300)
    copied=p.evaluate("window.fixtureClip")
    assert expected in copied and "Sample Willow" not in copied,label

def enter(label,value):
    field=p.get_by_role("textbox",name=label,exact=True).first
    field.fill(value)
    field.press("Tab")
    wait(800)
def download(label,name):
    with p.expect_download(timeout=8000) as event:
        button(label).click()
    path=dirs[9]/name
    event.value.save_as(path)
    data=path.read_bytes()
    assert len(data)>30
    if name.endswith(".pdf"):
        doc=pdf.PdfDocument(data)
        assert len(doc)
        if name=="Personalized-report.pdf":
            pages=" ".join(page.get_textpage().get_text_range() for page in doc)
            assert "Sample Orchard" in pages and "Sample Willow" not in pages and "sales score" not in pages.casefold()
        doc.close()
    elif name.endswith(".csv"):
        assert data.startswith(b"\xef\xbb\xbf")
        with path.open(encoding="utf-8-sig") as f:
            records=list(csv.DictReader(f))
        assert records
        if name=="Guide.csv":
            with (dirs[9]/"Leads.csv").open(encoding="utf-8-sig") as leads:
                assert next(csv.reader(leads))==[r["Column"] for r in records]
                assert len(records)==50 and all(r["Meaning"] for r in records)
        if name in ("Filtered.csv","Selected.csv"):
            assert len(records)==1 and records[0]["Business name"]=="Sample Orchard"
        if name=="Campaigns.csv":
            assert len(records)==1 and records[0]["Saved entries"]=="2" and records[0]["Duplicates"]=="1"
        if name in ("Leads.csv","Simple.csv"):
            assert {r["Business name"] for r in records}=={"Sample Orchard","Sample Willow"}
            assert all(r["Campaign ID"]=="1" for r in records)
    elif name.endswith(".xlsx"):
        book=openpyxl.load_workbook(path)
        assert "Column guide" in book.sheetnames
        assert not any(cell.data_type=="f" for row in book.active for cell in row)
    elif name.endswith(".html"):
        assert b"Sample Orchard" in data and b"Sample Willow" not in data
    elif name.endswith(".zip"):
        with zipfile.ZipFile(path) as archive:
            assert len(archive.namelist())==5 and "Example.png" in archive.namelist() and "Unselected.png" not in archive.namelist()
            for suffix,standalone in [(".html","Message.html"),("-review.pdf","Personalized-report.pdf"),("-brochure.pdf","Service-brochure.pdf")]:
                key=next(k for k in archive.namelist() if k.endswith(suffix))
                assert archive.read(key)==(dirs[9]/standalone).read_bytes()
    return path

def browse():
    p.goto(url)
    text("Dashboard").wait_for(timeout=30000)
    wait(1100)
    shot(1,"01-empty")
    for i in (3,4,5,6):
        nav(i)
        shot(i,"01-empty")
    nav(2)
    shot(2,"01-overview")
    dropdown("Country",2,"02-country","Malaysia")
    dropdown("City or region",2,"03-city","Malacca",True)
    dropdown("Industry",2,"04-industry")
    dropdown("Services or products",2,"05-services")
    text("Apify discovery · simulated").click()
    wait()
    text("Firecrawl research · simulated").click()
    wait()
    dropdown("QA scenario",2,"10-scenario","Two-business",True)
    wait()
    shot(2,"09-provider-selection",text("Apify discovery · simulated"))
    openbox("Research options")
    shot(2,"06-options",text("Research options"))
    text("Both").click()
    wait()
    text("Prepare AI drafts for qualified leads").click()
    wait()
    shot(2,"07-confirm",text("Start campaign"))
    openbox("Provider usage")
    shot(2,"08-provider-usage",text("Start campaign"))
    openbox("Provider usage")
    text("Start campaign").click()
    wait(600)
    shot(8,"01-discovery",text("Discovering businesses…"))
    wait(1600)
    shot(8,"02-research")
    wait(1200)
    shot(8,"03-drafting")
    text("Campaign history").wait_for(timeout=20000)
    wait(950)
    top()
    shot(3,"02-results")
    dropdown("Campaign history",3,"03-history")
    shot(3,"05-activity",text("Campaign activity"))
    openbox("Advanced Diagnostics")
    shot(3,"06-diagnostics",text("Advanced Diagnostics"))
    text("Review leads").click()
    wait(1050)
    shot(4,"02-overview")
    dropdown("Show",4,"03-filters")
    dropdown("Select a business",4,"04-business","Orchard",True)
    openbox("Downloads")
    wait(700)
    section=p.locator("details").filter(has=p.locator("summary").filter(has_text="Downloads")).first
    search=p.locator('input[type="search"]').first
    def live(value,expected):
        search.fill(value)
        p.get_by_text(expected,exact=False).first.wait_for()
        wait(800)
        assert search.evaluate("el=>document.activeElement===el")
    shot(4,"05-export",text("Download scope"))
    for label,name in [("Simple CSV","Simple.csv"),("Evidence CSV","Leads.csv"),("Excel","Leads.xlsx"),("Column guide","Guide.csv")]:
        download(label,name)
    text("Selected business").click()
    wait(800)
    download("Evidence CSV","Selected.csv")
    shot(4,"13-selected",text("Download scope"))
    text("Filtered results").click()
    wait(700)
    live("Orchard","1 matching")
    assert section.evaluate("el=>el.open")
    shot(4,"09-filtered",search)
    download("Evidence CSV","Filtered.csv")
    combo("Visible columns").click()
    p.get_by_role("option",name="Address",exact=True).first.click()
    p.keyboard.press("Escape")
    wait(850)
    assert section.evaluate("el=>el.open")
    shot(4,"14-columns-and-download",text("Visible columns"))
    live("zzzzz","No prospects match")
    shot(4,"11-live-empty",search)
    live("","2 matching")
    shot(4,"15-cleared",search)
    assert "Address" in p.locator('[data-testid=stMultiSelect]').first.inner_text()
    p.set_viewport_size(dict(width=390,height=844))
    wait()
    live("Willow","1 matching")
    shot(4,"16-mobile-search",search)
    live("","2 matching")
    shot(4,"17-mobile-card",p.locator(".beeScore").first)
    p.set_viewport_size(dict(width=1440,height=1020))
    wait()
    live("Willow","1 matching")
    def open_row(business,phone):
        p.locator('[data-testid=stDataFrame] .dvn-scroller').first.click(position={"x":18,"y":55})
        p.get_by_role("heading",name="Sample "+business,exact=True).first.wait_for(timeout=9000)
        wait(900)
        button("Copy Phone for Sample "+business).click()
        wait(350)
        assert p.evaluate("window.fixtureClip")==phone
    open_row("Willow","+12025550146")
    shot(4,"18-willow",text("Contacts & readiness"))
    click("All Leads")
    wait(900)
    assert search.input_value()=="Willow" and section.evaluate("el=>el.open")
    shot(4,"19-return",search)
    live("","2 matching")
    live("Orchard","1 matching")
    open_row("Orchard","+12025550123")
    click("Summarize opportunity with Gemini")
    p.get_by_text("Simulated summary · Sample Orchard",exact=False).first.wait_for()
    shot(4,"21-summary",text("Summarize opportunity with Gemini"))
    shot(4,"20-opportunity",text("Business opportunities"))
    shot(4,"06-score",text("How the sales score was calculated"))
    shot(4,"12-visual-score",p.locator(".beeScore:visible").first)
    openbox("How the sales score was calculated")
    shot(4,"07-breakdown",text("How the sales score was calculated"))
    shot(4,"08-evidence",text("Supporting evidence & sources"))
    text("Open in Inbox").click()
    wait(1250)
    shot(5,"02-inbox")
    dropdown("Select a business",5,"03-picker")
    box=p.get_by_role("textbox",name="Subject",exact=True).first
    wait(950)
    shot(5,"21-builder",text("Branded preview"))
    openbox("Writing assistant")
    button("Regenerate Email · simulated").click()
    p.get_by_text("Writing a revised message…",exact=False).first.wait_for(timeout=5000)
    wait(1800)
    shot(5,"22-suggestion",text("Apply suggestion"))
    button("Apply suggestion").press("Enter")
    wait(1050)
    def press_control(label):
        button(label).press("Enter")
        wait(950)
    def expand_control(label):
        control=p.locator("details").filter(has=p.locator("summary").filter(has_text=label)).first
        if not control.evaluate("el=>el.open"):
            openbox(label)
    press_control("Add")
    enter("Heading text","A practical idea for {business}")
    expand_control("Style & links")
    enter("Words to format","practical idea")
    dropdown("Format",5,"23-format","Italic",True)
    press_control("Format words")
    shot(5,"24-styles",text("Words to format"))
    press_control("Duplicate")
    press_control("↑ Up")
    press_control("↓ Down")
    press_control("Delete")
    expand_control("Templates & brand")
    enter("Template name","Personal introduction")
    press_control("Save template")
    text("Company template saved.").wait_for()
    shot(5,"25-templates",text("Choose a template"))
    expand_control("Import HTML")
    shot(5,"26-import",text("HTML source"))
    p.set_viewport_size(dict(width=390,height=844))
    wait(550)
    shot(5,"27-mobile-builder",text("Edit section"))
    p.set_viewport_size(dict(width=1440,height=1020))
    wait(650)
    box.fill("A clearer welcome for Sample Orchard")
    box.press("Tab")
    wait()
    p.get_by_text("Unsaved changes",exact=False).first.wait_for()
    shot(5,"14-unsaved",box)
    click("Save draft")
    text("Draft saved for this business.").wait_for()
    p.reload()
    box.wait_for(timeout=18000)
    wait(750)
    assert box.input_value()=="A clearer welcome for Sample Orchard"
    shot(5,"04-saved",box)
    shot(5,"05-plain",text("Plain Text"))
    check_copy("Copy Email","A clearer welcome for Sample Orchard")
    tab("Branded Email")
    shot(5,"06-desktop",p.locator('iframe:visible').last)
    text("Mobile").click()
    wait(750)
    shot(5,"07-mobile-preview",p.locator('iframe:visible').last)
    download("Download HTML","Message.html")
    assert b"<em>practical idea</em> for Sample Orchard" in (dirs[9]/"Message.html").read_bytes()
    check_copy("Copy HTML","Sample Orchard")
    assert p.evaluate("window.fixtureClip").encode("utf8")== (dirs[9]/"Message.html").read_bytes()
    text("Copy formatted email").click()
    wait(450)
    assert p.evaluate("window.fixtureHtml").encode()==(dirs[9]/"Message.html").read_bytes()
    assert "Sample Orchard" in p.evaluate("window.fixturePlain")
    shot(5,"15-rich-copy",text("Copy formatted email"))
    openbox("Create a brochure")
    text("Simulate AI introduction").click()
    wait(800)
    for index,label in enumerate(("Service brochure","Personalized report")):
        button("Create "+label.lower()).click()
        p.get_by_text("Preparing "+label.lower()+"…",exact=False).first.wait_for(timeout=5000)
        if not index:
            shot(5,"16-generating",text("Create service brochure"))
        wait(2050)
        boxfile=p.get_by_text(re.compile("^Include campaign-.*"+("review" if index else "brochure")+r"\.pdf$")).first
        boxfile.evaluate("e=>e.scrollIntoView({block:'center'})")
        wait(350)
        p.get_by_role("checkbox",name=re.compile("^Include campaign-.*"+("review" if index else "brochure")+r"\.pdf$")).first.press("Space")
        wait(1100)
        p.get_by_text(f"{index+1} selected ·",exact=False).first.wait_for()
        with p.expect_download(timeout=8000) as event:
            p.get_by_role("button",name="Download",exact=True).nth(index).click()
        out=dirs[9]/(label.replace(" ","-")+".pdf")
        event.value.save_as(out)
        doc=pdf.PdfDocument(out)
        content=" ".join(page.get_textpage().get_text_range() for page in doc)
        doc.close()
        assert "Sample Orchard" in content and "Willow" not in content and "sales score" not in content.lower()
        openbox("-review.pdf" if index else "-brochure.pdf")
        wait(950)
        shot(5,"17-report" if index else "18-guide",p.locator('[data-testid="stImage"]:visible').last)
        openbox("-review.pdf" if index else "-brochure.pdf")
        wait(700)
    openbox("Company documents & uploads")
    p.locator('input[type=file][multiple]').first.set_input_files([dict(name=n,mimeType="image/png",buffer=(root/"digibee-logo.png").read_bytes()) for n in ["Example.png","Unselected.png"]])
    wait(850)
    button("Save uploads to draft").evaluate("e=>e.scrollIntoView({block:'center'})")
    wait(400)
    button("Save uploads to draft").press("Enter")
    wait(900)
    text("Include Example.png").wait_for()
    p.get_by_role("checkbox",name="Include Example.png").press("Space")
    wait(1200)
    shot(5,"08-attachments",text("Include Example.png"))
    download("Download email package","Email-bundle.zip")
    openbox("Email review & offline test")
    download("Download test email","Offline.eml")
    from email import policy
    from email.parser import BytesParser
    msg=BytesParser(policy=policy.default).parsebytes((dirs[9]/"Offline.eml").read_bytes())
    assert not msg["To"] and len(list(msg.iter_attachments()))==3
    assert msg["Subject"]=="A clearer welcome for Sample Orchard"
    assert msg.get_body(preferencelist=("html",)).get_content().replace("\r\n","\n").strip()==(dirs[9]/"Message.html").read_text(encoding="utf8").strip()
    with zipfile.ZipFile(dirs[9]/"Email-bundle.zip") as bundle:
        raw=bundle.read(next(name for name in bundle.namelist() if name.endswith(".txt"))).decode()
        assert raw=="Subject: "+msg["Subject"]+"\n\n"+msg.get_body(preferencelist=("plain",)).get_content().replace("\r\n","\n").strip()
    with zipfile.ZipFile(dirs[9]/"Email-bundle.zip") as archive:
        for part in msg.iter_attachments():
            assert archive.read(part.get_filename())==part.get_payload(decode=True)
    button("Approve content only").press("Enter")
    wait(950)
    text("Content reviewed · sending remains disabled").wait_for()
    shot(5,"19-approved",text("Email review & offline test"))
    p.get_by_role("checkbox",name="Include Example.png").press("Space")
    wait(1350)
    button("Approve content only").wait_for()
    shot(5,"20-review-required",text("Email review & offline test"))
    p.get_by_role("button",name="Remove",exact=True).last.press("Enter")
    wait(1000)
    assert text("Include Unselected.png").count()==0
    p.get_by_role("checkbox",name="Include Example.png").press("Space")
    wait(1100)
    tab("WhatsApp")
    chat=p.get_by_role("textbox",name="Message",exact=True).first
    enter("Message","Hello Sample Orchard, may we share a short suggestion for your page heading?")
    click("Save draft")
    p.reload()
    p.get_by_role("tab",name="WhatsApp",exact=True).wait_for(timeout=16000)
    tab("WhatsApp")
    assert "may we share a short suggestion" in chat.input_value()
    check_copy("Copy WhatsApp","Sample Orchard")
    shot(5,"09-whatsapp",text("Download WhatsApp"))
    download("Download WhatsApp","WhatsApp.txt")
    assert b"Sample Orchard" in (dirs[9]/"WhatsApp.txt").read_bytes()
    tab("Email")
    dropdown("Select a business",5,"11-switch","Willow",True)
    assert "Sample Willow" in box.input_value()
    assert text("Include Example.png").count()==0
    assert p.locator('a[href="tel:+12025550146"]:visible').count()==1
    assert p.locator('a[href="tel:+12025550123"]:visible').count()==0
    shot(5,"12-other-business",box)
    dropdown("Select a business",5,"13-restore","Orchard",True)
    assert box.input_value()=="A clearer welcome for Sample Orchard"
    assert p.locator('a[href="tel:+12025550123"]:visible').count()==1
    assert p.get_by_text("3 selected ·",exact=False).count()==1
    nav(6)
    shot(6,"02-performance")
    for label in ("Country","Industry","Service","Company profile"):
        dropdown(label,6,"08-"+label.replace(" ","-"))
    dropdown("Campaign",6,"03-campaigns")
    openbox("Inspect underlying records")
    shot(6,"04-records",text("Record group"))
    openbox("Inspect underlying records")
    shot(6,"05-research",text("Contacts & readiness"))
    shot(6,"06-campaigns",text("Campaign CSV"))
    report_search=p.locator('input[type="search"]:visible').last
    report_search.fill("zzzzz")
    p.get_by_text("No matching records",exact=False).first.wait_for()
    shot(6,"09-empty-table",report_search)
    report_search.fill("")
    text("Campaign CSV").wait_for()
    download("Campaign CSV","Campaigns.csv")
    download("Download performance PDF","Performance.pdf")
    for label in ("Country","Industry","Service"):
        tab(label)
        shot(6,"07-"+label,p.get_by_role("tab",name=label,exact=True))
    nav(7)
    for i,label in enumerate(["Company Profile","Services","Branding","Knowledge Base","AI & Integrations","Automation Preferences"]):
        tab(label)
        shot(7,f"0{i+1}-"+label.replace(" ","-"),p.get_by_role("tab",name=label,exact=True))
        if i==4:
            openbox("Advanced settings")
            dropdown("Discovery source",7,"07-source")
    tab("Company Profile")
    enter("Tagline","A simulated profile for local review")
    click("Save company profile")
    assert p.get_by_role("tab",name="Company Profile",exact=True).get_attribute("aria-selected")=="true"
    shot(7,"09-profile-saved",text("Save company profile"))
    reset_panel()
    shot(7,"08-confirm-reset",text("Type RESET TEST DATA to confirm"))
    nav(1)
    shot(1,"02-populated")
    for i in (1,2,3,4,5,6,7):
        nav(i)
        p.set_viewport_size(dict(width=390,height=844))
        wait(550)
        top()
        shot(i,"10-mobile")
        p.set_viewport_size(dict(width=1440,height=1020))
        wait(480)
    nav(2)
    dropdown("City or region",8,"04-retry-city","Malacca",True)
    dropdown("Industry",8,"05-retry-industry","Dentist",True)
    dropdown("QA scenario",8,"08-outage","All discovery",True)
    text("Start campaign").click()
    wait(1700)
    top()
    shot(8,"06-simulated-error")
    assert "Retry discovery" in p.locator("body").inner_text()
    nav(7)
    reset_panel()
    phrase=p.get_by_role("textbox",name="Type RESET TEST DATA to confirm")
    phrase.fill("RESET TEST DATA")
    phrase.press("Tab")
    wait()
    p.locator('[data-testid=stButton]').get_by_text("Reset test data",exact=True).click()
    wait(1100)
    top()
    shot(8,"07-reset-complete")
    with sqlite3.connect(env["DIGIBEE_DB"]) as db:
        assert db.execute("select count(*) from runs").fetchone()[0]==0
        assert db.execute("select count(*) from leads").fetchone()[0]==0
    assert list((work/"local_backups").glob("*.db"))

def run():
    global p
    log=(work/"server.log").open("w")
    proc=subprocess.Popen([sys.executable,"-m","streamlit","run","fixture_app.py","--server.headless=true","--server.address=127.0.0.1","--server.fileWatcherType=none",f"--server.port={port}"],stdout=log,stderr=log,env=env)
    try:
        for _ in range(60):
            try:
                with urlopen(url+"/_stcore/health",timeout=1) as check:break
            except OSError:time.sleep(.3)
        with sync_playwright() as pw:
            browser=pw.chromium.launch(channel="chrome",headless=True)
            p=browser.new_page(viewport=dict(width=1440,height=1020),accept_downloads=True)
            p.add_init_script("Object.defineProperty(navigator,'clipboard',{value:{writeText:async text=>{window.fixtureClip=text},write:async ([item])=>{window.fixtureHtml=await (await item.getType('text/html')).text();window.fixturePlain=await (await item.getType('text/plain')).text()}}})")
            p.set_default_timeout(6000)
            p.route("**/*",lambda route: route.continue_() if route.request.url.startswith(url+"/") else route.abort())
            try:
                browse()
            except Exception:
                p.screenshot(path=work/"failed.png")
                print(ascii(p.locator("body").inner_text()[-950:]),flush=True)
                raise
            finally:
                browser.close()
    finally:
        proc.terminate()
        proc.wait(timeout=15)
        log.close()
    from review_docs import publish
    publish(folder,dirs,shots)
if __name__=="__main__":
    run()
