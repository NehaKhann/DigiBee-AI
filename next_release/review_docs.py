"""Publish only reviewed fixture artifacts. Never copy DB or runtime directories."""
import hashlib,datetime,zipfile,shutil,os
from pathlib import Path
from html import escape

def diagram(path,title,lines):
    shapes=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1080 590" width="1080" height="590"><rect width="1080" height="590" fill="#f2f7f5"/><g font-family="Segoe UI, sans-serif" fill="#0b503e">',
        '<rect width="1080" height="85" fill="#075644"/><text x="40" y="54" fill="#ffda54" font-size="28" font-weight="700">DigiBee AI   /   '+escape(title)+'</text>']
    for i,(a,b) in enumerate(lines):
        y=110+i*91
        shapes.append(f'<rect x="35" y="{y}" width="1010" height="72" rx="14" fill="white"/><text x="60" y="{y+44}" font-size="21" font-weight="600">{escape(a)}</text><text x="350" y="{y+44}" font-size="18">{escape(b)}</text>')
    path.write_text("".join(shapes)+"</g></svg>",encoding="utf8")

def publish(folder,d,shots):
    root=Path.cwd()
    project=root.parent.parent
    tests=(root/"qa-count.txt").read_text().strip()
    assert tests.isdigit()
    stamp=datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    build=hashlib.sha256(b"".join(x.read_bytes() for x in sorted([*root.glob("*.py"),root/"style.css",*root.glob("workflows/*.json")]))).hexdigest()[:12]
    def doc(i,name,title,body):
        dest=folder if i is None else d[i]
        (dest/(name+".md")).write_text(f"# {title}\n\nBuild {build} · {stamp} · SIMULATED DATA ONLY\n\n"+body+"\n",encoding="utf8")
    if os.getenv("DIGIBEE_DISCOVERY_PROOF"):
        import json
        from qa_sources import SCENARIOS
        base=Path(os.environ["DIGIBEE_DISCOVERY_PROOF"])
        dest=folder/"13_Discovery_QA"
        dest.mkdir(exist_ok=True)
        lines=["# Discovery verification on port 8505","","These browser runs used the existing QA server and database. The earlier 01–08 screenshots preserve the prior editor walkthrough and its disposable reset. Use this folder for current discovery results. No live service performance is inferred.","",
               "Campaigns 2, 3 and 5 received the Orchard and Willow fixture already stored in campaign 1. Replay classified all three rows as repeats, including a second Orchard. The old map mock always raised an error. Campaign 4 hit it directly. Previous tests used a clean database and treated map failure as expected. The site cache now also separates scenarios.","",
               "A through D are Kuala Lumpur restaurants. E is Malacca accommodation. All use DigiBee SEO, both channels, a 60 point threshold, five requested businesses, three pages maximum and simulated AI drafting. Each normal case checked the matching leads, Inbox subject, Dashboard campaign and isolated Reports count. Campaign 8 was repeated after a previous Reports filter remained selected.","",
               "| Scenario | Campaign | Discovery | Firecrawl selected | Result | Saved | Qualified | Emails found | Email drafts | WhatsApp drafts | Firecrawl matches |","|---|---|---|---|---|---|---|---|---|---|---|"]
        for tag in list("ABCDE")+[str(i) for i in range(1,11)]:
            record=json.loads((base/(tag+".json")).read_text())
            record[0]=SCENARIOS[int(tag)] if tag.isdigit() else tag
            lines.append("| "+" | ".join(map(str,record))+" |")
            for suffix in ["results","activity"]+(["settings","dashboard","leads","inbox","report"] if tag=="A" else []):
                target=dest/(tag+"-"+suffix+".png")
                shutil.copyfile(base/target.name,target)
                shots.append(target.relative_to(folder).as_posix())
        for filename in ["Retry.png","Fallback.png","Diagnostics.png"]:
            if (base/filename).exists():
                shutil.copyfile(base/filename,dest/filename)
                shots.append((dest/filename).relative_to(folder).as_posix())
        lines+=["","The browser retry of campaign 2 created campaign 22, preserving every original configuration field and adding five businesses with ten drafts. The backup comparison found no lost or changed existing campaign, prospect, profile or draft edit. The 106 project tests passed. See Retry.png, Fallback.png and Diagnostics.png. Screenshots of discovery scenarios precede final diagnostic formatting and report time adjustments.","","Provider outage and credit scenarios are deliberate. The final partial case retains the initial Apify rows despite a map outage. The normal scenario generates fresh identities per run. Qualification reflects deliberately strong fictional evidence. This does not measure real search quality. Exports preserve UTC for interoperability."]
        (dest/"RESULTS.md").write_text("\n".join(lines),encoding="utf8")
    doc(None,"README","DigiBee AI discovery review",f"""Start with 13_Discovery_QA/RESULTS.md when included for the current browser matrix. Sections 01–08 document the separate two-business demonstration. Follow FLOW_GUIDE.md, then inspect {len(shots)} browser captures with SCREENSHOT_INDEX.md. All business names, provider states, scores, messages and sample downloads here are simulated. No testimonials or real prospects. The screenshots show the isolated build, not a live campaign. No sending or scheduling.

The seven numbered sections contain desktop and narrow-screen views. Folder 08 covers the processing, failure and reset journey. Folder 09 contains actual browser downloads from synthetic records. Open documents locally. Do not send the message files. See folders 10–12 for tests, architecture and limitations.""")
    doc(0,"APP_OVERVIEW","Sales research workspace","Dashboard summarizes activity. AI Agent defines the audience. Campaigns & Leads combines Campaign Overview, All Leads and Lead Details. Inbox prepares drafts. Reports groups distinct businesses. Settings manages profiles and safety controls. A listing, an assessed business, a qualified opportunity and a permitted recipient are different states.")
    doc(0,"FLOW_GUIDE","Review journey","""1. Compare 01_Dashboard/01-empty.png and 02-populated.png.
2. Follow 02_AI_Agent/02-country.png through 07-confirm.png. The fixture requests five listings.
3. Inspect 08_End_to_End_Flows/01-discovery.png through 03-drafting.png. Two distinct businesses remain after removing one repeated listing.
4. Open 03_Campaigns/05-activity.png and 06-diagnostics.png.
5. Review 04_Leads/04-business.png, 05-export.png, 07-breakdown.png and 08-evidence.png.
6. Start with 05_Inbox/BUILDER_GUIDE.md and compare 05_Inbox/04-saved.png, 06-desktop.png, 07-mobile-preview.png, 08-attachments.png and 09-whatsapp.png. The subject survived a refresh.
7. Compare 06_Reports/06-campaigns.png with 09_Sample_Exports/Campaigns.csv and Leads.xlsx.
8. Review all six settings tabs in 07_Settings. Compare 08-confirm-reset.png with 08_End_to_End_Flows/07-reset-complete.png. Only disposable fixture records were reset.""")
    doc(0,"SCREENSHOT_INDEX","Screenshot index","\n".join(f"- [{p.replace('_',' ')}](../{p})" for p in shots))
    doc(0,"FUNCTIONALITY_STATUS","Feature status","""Implemented and tested locally — navigation, identity binding, selection, scoring, editable drafts, offline packages, CSV and Excel, reporting, verified backup and reset.
    
Simulated — public listings, website observations, drafting and provider failures. Local qualification calculations and file generation are real.

Pending — live source quality comparison, delivery permissions, external delivery and calendar integration. See KNOWN_ISSUES.md for boundaries.""")
    doc(11,"INTEGRATION_STATUS","Integration safeguards","Apify stays capped at USD 1 monthly. Firecrawl local limits remain 10 daily and 50 per cycle. Local checks fall back without purchases. Gemini uses explicit actions. No provider balance was refreshed during this review. The 11 n8n imports are inactive manual previews. Six use saved local records and five communication stages are blocked.")
    doc(5,"BUILDER_GUIDE","Build a branded email","""1. Open Inbox, select a business and choose Email. Edit the subject, select a section and change its wording. Move the focus away from the field to update the preview.
2. Pick a new section and press Add. It appears below the selected one. Use Up, Down, Duplicate and Delete to arrange the email. Use one line per bullet. For an image, choose a local PNG or JPG and press Use image. Links accept web addresses, mailto and tel destinations.
3. Under Style & links choose colour, alignment and size. To format part of a paragraph, enter its exact words, choose a format and press Format words. This applies to matching phrases. Review the result before saving.
4. Templates & brand offers six starter layouts. Applying a layout replaces sections. Use Undo template change to restore the previous layout. New company templates reuse each prospect's own main message by default. Review shared wording, links and images for private details. Attachments stay with their original draft. Apply a company template, edit it and choose Update selected to save a new version. You can also rename or duplicate it.
5. The writing assistant proposes changes. Apply a full suggestion to the subject and main message or target just the current section. Discard unwanted suggestions. Review every claim. Simulated examples do not establish Gemini performance.
6. Advanced import turns basic HTML into editable text, headings, lists and safe links. It removes active content, CSS and external images. Complex designs require manual adjustment. The editor allows 40 sections and a 6 MB design, including embedded images.
7. Save draft. Compare Plain Text, Branded Email, Desktop and Mobile. Review again after design, message or file changes. Some email clients hide embedded images. Test the downloaded EML in your client without sending.

See 21-builder to 27-mobile-builder for the editing journey. All screenshots use synthetic businesses.""")
    doc(5,"INBOX_GUIDE","Review a draft and its files","""Open a business from Lead Details or choose it in Inbox. Check the company, channel and recipient. Save the subject and message before refreshing. Unsaved edits are included in current previews. Use the formatted copy option with rich text editors or Copy HTML with source editors.

Create a service guide or a report. Optional AI writes the introduction using selected public facts. Service descriptions, evidence and PDF layout use local rules. QA uses simulated responses. Inspect the PDF before selecting it.

Add a copy of a company PDF from Settings or upload trusted PDF, JPG, PNG, DOCX, XLSX or PPTX files. Files stay in the local database and may be present in backups. Changing a company file does not replace earlier copies. Select only the versions intended for this business. Remove discards the draft copy only. Preview images and up to three PDF pages locally. Review Office documents in your own application.

The default limit is 10 MB per file, configurable in Settings → Knowledge Base from 1 to 20 MB. Each original email stores at most 20 files and 50 MB, with 25 MB selected before encoding. Validation is not a virus scan.

Compare 14-unsaved, 04-saved, 15-rich-copy, 16-generating, 17-report, 18-guide and 08-attachments. Only checked files accompany the ZIP and recipient-free EML. Compare 19-approved and 20-review-required. Approval applies to the reviewed content only. No sending or permission is granted.""")
    doc(0,"CHANGELOG","Changes","Live search commits after a 250 ms pause. Table column and export changes run inside a Streamlit fragment. Short campaign labels retain unique run numbers. Score rings and category bars distinguish sales qualification from contact readiness. Simulated provider options, distinct fixture phone numbers and separate contact, draft and permission statuses are included.")
    doc(0,"INTERACTION_GUIDE","Campaign interaction review","""1. Inspect 02_AI_Agent/09-provider-selection.png. The test selects simulated Apify and Firecrawl. No live balances are read.
2. The original two sample businesses shared a hardcoded phone. Their test numbers now end in 0123 and 0146. New research checks use separate cache identities for branch, phone and address.
3. Choose Review leads in Campaign Overview or select All Leads for the whole database. Compare 04_Leads/09-filtered.png, 11-live-empty.png, 14-columns-and-download.png and 15-cleared.png. Select a row to open Lead Details. See 18-willow.png and 19-return.png. Selected.csv contains one business. Leads.csv contains both. See 16-mobile-search.png and 17-mobile-card.png for mobile.
4. See 04_Leads/12-visual-score.png. Only minor technical issues earn at most 15 need points on new assessments and cannot qualify a prospect by themselves. This is a conservative scoring choice, not a measured conversion rate. Existing stored scores are retained. Applying the evidence gate to the 59-entry historical snapshot changed one qualified business to zero.
5. Select Normal discovery for fresh records or Insufficient evidence for minor findings only. The earlier walkthrough used a supplier request checkbox. Neither scenario demonstrates real customer intent.
6. Review the timeline for three listings, one repeat and two saved prospects against five requested. Reported research time excludes subsequent message editing and drafting.""")
    doc(11,"AUTOMATION_READINESS","What the workflows actually do","""The 11 JSON files are inactive. Each manual path uses an input node and a header-authenticated HTTP request to the local Python preview endpoint. Campaign ID and Lead ID identify saved data. A request ID prevents replay with conflicting inputs. The registered status and completed preview can be inspected locally. The bridge is not a worker. Reusing an ID returns the old snapshot, so use a new ID after revising a draft.

| Workflow | Available locally | Missing before automation |
|---|---|---|
| 01 Campaigns | Saved campaign counts | Approved schedule, concurrency lock, time zone and cancellation |
| 02 Discovery | Saved provider, results and duplicates | Authenticated job dispatch, per-run provider budget reservation and resumption |
| 03 Website research | Saved match and readiness | Fetch queue, source permission checks per page, retry windows and evidence persistence |
| 04 Qualification | Existing rule-based score and qualification | Versioned assessment execution and grounded AI explanation with human review |
| 05 Materials | Eligible document hashes and recipient-bound draft references | Immutable approved content and attachment versions, expiry and revocation |
| 06 Email | Blocked. Local EML, content review and opt-outs in the app | Verified permission, final approval, duplicate-safe delivery, quota enforcement and delivery events |
| 07 WhatsApp | Blocked. Draft review only | Official integration, verifiable consent, approved templates and opt-outs |
| 08 Replies | Blocked | Signed incoming events, deduplication, thread identity and human escalation |
| 09 Follow-ups | Blocked | Time windows, immediate stop on reply or opt-out, review before every send |
| 10 Meetings | Blocked | Calendar authorization, availability, time zones and explicit confirmation |
| 11 Reporting | Saved company totals by UTC day | Approved schedule, delivery destination, reconciliation and failure alerts |

Provider behavior in this QA run used local examples and mocks. A successful preview is not evidence of delivery, a live API call or a new campaign. Before any unattended run, add durable workers, stale-job recovery, bounded retry policies, auditing and an emergency stop. Keep external actions disabled until separately authorized.""")
    doc(10,"MANUAL_TESTS","Suggested owner checks","""1. Leave the database intact. Inspect campaigns 12 and 13. Both saved zero raw candidates, so qualification and duplicates did not cause the original empty result. The saved guide response is unavailable. An empty guide section and an unsupported page layout remain possible. A shared city article can be cached across sections.
2. With external credits disabled, compare Shopping and Accommodation in Automatic mode. Check the map fallback, actual category, city, listing source and any official website evidence. Avoid launching a live test until you are ready.
3. Filter prospects by campaign and business. Inspect one email-only record and one with missing contacts. Check evidence, readiness and permission separately.
4. On disposable records, save both messages, refresh, switch businesses and return. Compare the subject, body, HTML and attached report. Never send.
5. Compare the saved entry and distinct business counts. Open filtered CSV and Excel downloads in your own spreadsheet client. Confirm phone text and missing values.
6. Review profile isolation with two test profiles. Leave delivery and schedules disabled. No production reset is required.""")
    doc(10,"TEST_RESULTS","Validation",f"""{tests} project tests passed. Browser checks used local Streamlit with headless Chrome at 1440 × 1020 and 390 × 844. The run exercised empty and populated pages, navigation, filtering, two channels, draft editing and refresh, document selection, download parsing, source failure and disposable reset. The browser downloaded {len(list(d[9].iterdir()))} files. Website checks and AI responses are fixtures. No external provider requests were needed.

The browser built and rearranged sections, applied inline formatting, saved a company template and verified saved formatting in the HTML download after refresh. The browser verified the 50 detailed lead columns against their definitions, selected-business and filtered CSV exports, campaign duplicate counts, the saved email subject and WhatsApp edit after refresh, and switching businesses and back. Copy Email, Copy formatted email, Copy HTML and Copy WhatsApp used an isolated clipboard substitute. The HTML payload matched the download byte for byte. The native operating system clipboard was untouched. Test pasting into your mail client manually. The selected ZIP and EML files were compared byte for byte at the attachment level.

During the December 2026 owner audit, a separate temporary copy exercised 13 campaign selections, 13 status choices in Leads and Inbox, four download scopes and four report drill-downs. No HTTP request was observed by the requests library in that replay. Six Python bridge previews were exercised on an in-memory copy. This is not an n8n live execution test.

Separate historical audit — 59 campaign entries less one excluded listing and five repeated entries gave 53 distinct relevant businesses. Earlier research versions are not added to these counts. No historical records are included in this package.""")
    doc(9,"README","Sample exports","All files here are simulated. The CSV files use UTF-8 with a byte order mark. Open Excel for typed phone values. Protective apostrophes may appear in CSV readers. The offline email has no recipient and must not be sent.")
    doc(12,"KNOWN_ISSUES","Boundaries","Browser captures are representative, not every possible menu value, loading transition, provider state or screen width. Public sources can omit official websites or return empty sections. No live improvement is claimed. Native Excel, Google Sheets and mail client rendering were not tested. Schedules and sending are disabled. Reset must only be used after campaigns finish and approval is obtained.")
    doc(12,"ROADMAP","Next steps","1. Review this build and coordinate rollout.\n2. Follow the owner checklist in 10_Test_Results without clearing history.\n3. Compare Shopping and Accommodation manually in Automatic mode within approved limits.\n4. Evaluate official website matches before considering local n8n execution tests.")
    diagram(d[11]/"Architecture.svg","Application architecture",[
        ("Streamlit","Campaign Overview → All Leads → Lead Details"),
        ("Discovery","Guide or approved Actor → map fallback → identity checks"),
        ("Research","Website evidence → qualification → channel readiness"),
        ("Local storage","SQLite → campaign records, budgets, edits and backups"),
        ("Outputs","Human review → CSV, Excel, HTML, PDFs and offline email")])
    diagram(d[11]/"n8n.svg","Manual workflow paths",[
        ("01–02   Discovery","Manual trigger → saved campaign and discovery totals"),
        ("03–05   Research","Prospect key → research, qualification and documents"),
        ("06–10   Disabled","Email, WhatsApp, replies, follow-ups and meetings blocked"),
        ("11   Daily report","Selected profile and date → saved performance totals"),
        ("Local bridge","Bearer token → request ID → duplicate check → status")])
    import json
    jobs=list((root/"workflows").glob("*.json"))
    assert len(jobs)==11
    for path in jobs:
        job=json.loads(path.read_text(encoding="utf8"))
        assert job["active"] is False and all("credentials" not in node for node in job["nodes"])
        requests=[node for node in job["nodes"] if node["type"].endswith(".httpRequest")]
        assert len(requests)==1 and requests[0]["parameters"]["url"]=="http://127.0.0.1:8512/v1/preview"
        assert requests[0]["parameters"]["genericAuthType"]=="httpHeaderAuth" and requests[0]["maxTries"]==3
        assert all(node.get("disabled") for node in job["nodes"] if node["type"].endswith(".scheduleTrigger"))
        shutil.copyfile(path,d[11]/path.name)
    assert len(shots)>=99 and len(shots)==len(set(shots))
    for section in d[1:8]:
        assert (section/"10-mobile.png").is_file()
    for i,name in [(1,"01-empty"),(2,"07-confirm"),(3,"05-activity"),(4,"09-filtered"),(5,"07-mobile-preview"),(6,"02-performance"),(7,"08-confirm-reset"),(8,"07-reset-complete")]:
        assert (d[i]/(name+".png")).is_file()
    dest=project/folder.name
    archive=dest.with_suffix(".zip")
    temp=folder.with_suffix(".zip")
    with zipfile.ZipFile(temp,"w",zipfile.ZIP_DEFLATED) as package:
        for path in folder.rglob("*"):
            if path.is_file():
                assert path.suffix.lower() in {".md",".svg",".png",".csv",".xlsx",".html",".pdf",".eml",".txt",".zip",".json"}
                assert not path.name.startswith(".")
                package.write(path,path.relative_to(folder.parent))
    with zipfile.ZipFile(temp) as z:assert z.testzip() is None
    if dest.exists():
        if not (dest/"00_START_HERE"/"SCREENSHOT_INDEX.md").is_file():
            raise RuntimeError("Unrecognized package directory")
        dest.rename(folder.parent/"previous-review")
    shutil.copytree(folder,dest)
    os.replace(temp,archive)
    print(build,stamp,len(shots),archive,flush=True)
