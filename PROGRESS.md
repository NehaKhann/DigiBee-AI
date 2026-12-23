# Progress
Initialized empty repository. Found uv, no system Python or Gemini key. Next install and verify dependencies.
Installed Python environment. Added storage and OSM discovery. First live Overpass request returned 502. Indexed secondary services reviewed, primary site under maintenance.
Implemented audit and Gemini. Live SQLite page scored 45 and returned a Gemini draft. Direct checks retrieved both company sites. Overpass main at capacity, alternate database unavailable. Added manual fallback to plan.
Dashboard and campaign pipeline implemented. Live Malacca run: 27 listings, 8 saved, 3 checked, 2 with findings, 1 Gemini draft. Pending UI and export checks.
Five unittest checks passed including Streamlit AppTest with an isolated fixture. Live SQLite campaign CSV parsed eight rows. Confirmed scored business page titles and regenerated draft after prompt refinement. Local Streamlit health returned ok.
Blockers and next steps: retry OpenStreetMap when capacity returns. Review draft manually, including whether HTTPS is already available. Check listing freshness. Future integrations deferred per PLAN.
Channels complete. Live campaign 2 saved five listings with phones, zero explicit WhatsApp links, two checked pages and two Gemini drafts for one prospect. Seven tests passed. Verified both draft blocks and export columns. No sending. Legacy campaigns remain email-only.
Redesign in progress. Added seven owner-facing pages, automatic routing, optional campaign drafts, plain-language findings and cross-campaign views. Backend and schema unchanged.
All eight tests passed including isolated campaign runs with mocked sources and drafts. Read-only live checks confirmed two saved campaigns, 13 entries, both draft panels, and Gemini model access. Restarted Streamlit and opened the dashboard. No production campaign added. Existing provider coverage limitations remain. Next: owner review before any further development.
UI refinement complete. Reviewed seven pages at 1200, 820 and 390 px. All 21 navigation checks opened at top without page overflow. Eight tests passed. Checked model access, CSV, quick actions, sidebar collapse and both copy payloads with a clipboard stub. Narrow tables scroll internally. No campaign data or scoring changes. Restarted on port 8501.

## Discovery incident and validation

- Campaigns 3 and 4 recorded Overpass 502 with no body. Replay of the old GB requests produced a 55-second read timeout for London and HTTP 502 with all workers busy and the queue full for Soho. This confirms availability problems. Exact historical HTTP causes cannot be reconstructed. Old country-wide administrative name matching and generic tag regex were also fragile. Photon identified London R175342, Soho in London R17710512 and Kuala Lumpur R2939672.
- Removed dependency on the main public endpoint. Bounded VK Maps and Private.coffee POST queries use OSM area IDs, a central box, exact tags for known industries, a 10-second query budget and 14-second read timeout. Up to three map attempts with 2s/4s waits, Retry-After, per-host spacing, cooldown and process-local caching. HTML error responses are failures even on HTTP 200. Server details stay in campaign activity.
- Restaurant fallback checks English Wikivoyage Eat cards for explicit restaurant wording, matching article hierarchy and coordinates inside the resolved extent. Photon POIs require matching country, location hierarchy, extent and industry. These are partial sources, not exhaustive business directories. Listings are sourced, not guarantees of continuing operation. The fallback uses a bounding rectangle, not an exact street boundary. PSA: Photon demo use is limited to very occasional searches.
- Live validation used separate memory databases or local test captures. London 10/10 selected from 14 guide matches in City of London and Bloomsbury, 9 with contacts, 3 sites checked, 2 scored above zero. Salaam Namaste scored 45 and both Gemini drafts returned. Soho 5/5 after both servers failed, 4 guide entries and 1 Photon result (OSM node 5497947506). Two checked sites scored zero and three had no website. No Soho drafts attempted. Kuala Lumpur 10/10 selected from 50 VK map matches with individual OSM URLs, 4 websites and 2 listed contacts. Separate live checks on captured listings found a robots restriction on Pelita and a missing text heading at La Chica Mexicana. Its email draft returned but WhatsApp was unavailable or blocked. No messages sent.
- 16 offline tests passed including simulated 502/504, retry limits, rate limiting, location rejection, source switching, cache, partial results, audit failure, and retry from a failed campaign. These tests use fixtures and are separate from the live counts. Verified original runs 1 and 2 still have 8 and 5 entries and 3 and 4 remain failed. Retry creates a separate research run and leaves drafting to the Inbox.
- Remaining risks: delays and outages at public endpoints, ambiguous or unmapped areas, old guide URLs, coverage gaps, and model availability. No billing or automated outreach.

## Geographic selection

Bundled a country-indexed GeoNames snapshot with 237,880 settlements and 3,803 administrative entries across 247 codes. ISO countries plus Kosovo are selectable. Antarctica, Bouvet Island and Heard Island and McDonald Islands have no bundled results and show the custom option. New campaigns store the selected geographic metadata with the existing configuration. Historical campaigns without these fields still use the original lookup path.

All 18 offline tests passed. Browser searches confirmed Kuala Lumpur, switching to United Kingdom with a cleared city and disabled Start button, London and Springfield, Missouri. Live validation resolved London R175342, Soho R17710512 from both its local entry and custom Soho, London, Kuala Lumpur R2939672, and distinct Springfield areas in Illinois and Missouri. The Malacca guide still returned 27 listings. A separate in-memory London restaurant campaign with the local GeoNames record found two requested businesses through fallback. Both returned robots redirects and were left unscored. No user data or existing campaigns were modified. Restarted on port 8501.

Limits: individual map or travel guide names may differ from the dataset. Fail closed if an identity cannot be confirmed. Point-only places use a small search window and restricted fallback sources. Custom validation requires internet. Fresh geographic coverage depends on periodic snapshot refresh.

## Profile-specific service catalogue

Direct HTTP review succeeded for both supplied homepages and 20 linked pages despite web preview restrictions. The secondary site uses Kash Designs branding. See SERVICE_CATALOG.md for 170 normalized offers and components across nine groups, the five legacy options, source links and exclusions. 49 entries require manual review. No outreach is enabled.

New campaigns rank eligible listings using selected service signals, score distinct relevant observations once, and pass matched offers to Gemini. Custom offers use literal mentions. The selected profile controls available options. No migration or historical rescoring was performed. During verification campaign 5 showed Incomplete after read timeouts and campaign 6 had ten saved entries. Neither was retried or modified.

24 offline tests passed. Browser testing confirmed SEO plus AI chatbots in the summary and no page exceptions in Campaigns, Leads, Inbox or Settings. A live multi-offer test on SQLite's public page scored 65 across three matching offers and excluded unmatched e-commerce. Gemini returned an email draft. Restarted local Streamlit. No paid services or new dependencies.

## B2B research and qualification · 22 December 2026

Rechecked the readable direct responses of both company homepages and every distinct catalogue source page against the prior review. Their text matched. The web preview still had a verification screen or access error. SERVICE_CATALOG.md retains the 170 normalized offers, components, manual checks and URLs. The profile-specific catalogue, multi-select and custom offers remain active.

Campaign 6 had mixed travel guide and map results including a food stall area and failed audits. Added city-tagged website-first searches, bounded supplementation, generic listing exclusions, cross-run matching and source-level contact records. Wikidata lookups match label and nearby coordinates. One linked HTTPS contact/about page can supplement a matching business page. Public role inboxes, structured organization roles, employee counts, published WhatsApp links and commercial signals are recorded where available. Missing evidence is unknown.

Live internet tests, using local test DB copies seeded with existing history. Results below use the final evidence gate. London website responses were rescored from the saved live research after rejecting single minor page signals. No simulated success was used.

| Search | Unique | Identity matched | Qualified | Email | Phone | Matched-site WhatsApp links | Needs research | Duplicates skipped | Irrelevant skipped | Drafts |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| KL SEO fallback with map outages | 10 | 0 | 0 | 0 | 3 | 0 | 10 | 10 | 1 | 0 |
| KL SEO website-first repeat | 10 | 4 | 1 | 6 | 10 | 2 | 6 | 0 | 0 | 2 |
| London restaurants, five offers | 10 | 6 | 2 | 6 | 10 | 0 | 4 | 1 | 0 | 2 |
| London hotels, five offers | 5 | 1 | 1 | 2 | 5 | 0 | 4 | 11 | 0 | 2 |

London offers were SEO, website development, website redesign, e-commerce and digital marketing. Live draft tests used one qualifying business per successful run. No confirmed buyer roles, employee counts or hiring/expansion signals in these samples. A draft initially mentioned unsubstantiated past work. Revised the prompt, added wording checks and regenerated both messages for each tested prospect. Human review remains necessary. The model separately selected accessibility improvements for Ciccio.

Only the verified KL website-first repeat was added to the main database as campaign 7 with ten non-overlapping records. Runs 1–6 stayed intact. Ciccio scored 35 fit + 40 need + 20 contacts = 95 sales points. Its separate technical issue score was 45. Six directory emails or site addresses and ten phone numbers are public listings, not proof of deliverability. Live checks did not send anything.

32 offline tests passed. Tests for structured decision-makers, commercial announcements, cross-source enrichment and weak evidence use fixtures. Browser verification confirmed campaign 7 metrics 10/1/10/2, a ten-row CSV, separate scores, both draft controls, Reports, and qualification settings. Streamlit restarted and health returned OK.

Limits include variable provider availability, imperfect matching of brands and branches, pages requiring JavaScript, incomplete public data, and no automated verification of mailbox delivery, WhatsApp account activity, consent, or true absence of a website. One campaign targets one industry and location. No paid service or automated outreach was enabled.

## Campaign review and contact usability
Campaigns, Leads and Inbox display actual public details with source confidence and copy controls. Campaigns shows five prospects per page with expandable evidence and direct navigation. Activity groups research and drafting by stage, counting saved messages once. Original logs remain under Advanced Diagnostics. Historic runs have no individual event timestamps. Unassessed audits are distinguished from failed qualification.

35 offline tests passed, including simulated retries, zero qualification and unsafe link handling. Checked timeline generation for all seven saved campaigns. Chrome verified campaign 7 counts, first-page copy payloads using an intercepted clipboard, details expansion, navigation to Sassorosso and contact grid widths at 1280, 820 and 390 px with no grid overflow. No new live discovery or outreach in this UI pass. Restarted Streamlit and confirmed healthy.

## 2026-12-22 · Inbox integrity, readiness and materials

The old selector used a position in a filtered and sorted list, matched by source alone and defaulted to position zero. Shared Streamlit controls could also restore campaign 8 after changing views. The new selector uses a stable digest of the leads primary key (run and identity), per-visit filter keys, an explicit unavailable selection state, a refresh link and a DB equality check. Draft content requires the business name. Working copies are scoped by prospect and channel. The queue guard always denies sending. No data migration or update of existing scores, records or messages.

Osteria Gamberoni scored 35 fit, 20 for the missing main heading and 12 for contacts. The old minor-issue list missed headings and descriptions. Under the corrected evidence gate Osteria (67) and The Hungry Tapir (62, missing description) retain original scores and drafts with limited-evidence warnings. Campaign 8 has 0 currently qualified, 0 email ready, 0 WhatsApp ready and 9 needing contact research. Campaign 7 has 1 currently qualified, 1 email ready, 0 WhatsApp ready and 9 needing contact research. Email readiness requires a sourced matched-site address and qualification. It cannot establish deliverability or permission. WhatsApp requires consent unavailable in this version.

New checks describe HTML indicators, including same-page link targets. External link destinations, rendered mobile layout, ranking and speed are untested. Earlier pages were not re-audited. The Gemini opportunity summary is on demand. Draft edits and regeneration are session working copies, export before refresh. Attachments are optional local downloads or a ZIP. No sending or attachment upload. Verified logo from https://digibee.com.my/wp-content/uploads/2025/04/digibee-logo-trans.png and phone from https://digibee.com.my/ . Brochures use DigiBee-domain catalogue entries only. Email clients may suppress embedded images.

39 automated tests passed, including synthetic channel combinations, cross-campaign duplicate source IDs, filters, repeated selection, edits and PDF content. Chrome with real data verified Osteria from Leads to Inbox, mobile branded preview, edited package with HTML, text and both PDFs, Tapir warning, refresh, repeated selection across campaigns and switching to Ciccio WhatsApp. Generated and inspected PDF text for all three businesses. Visually reviewed sample layouts. Live free Gemini generated a summary and replacement email for Ciccio without replacing the original. Local Streamlit restarted and health checked.

## 22 December 2026 · Sales dashboard and company configuration
Reports now filter by UTC start date, company, country, industry, service and campaign. Tables and charts use one selected cohort. Before run 9, 43 saved entries included Jalan Alor Food Stalls, excluded as a collective rather than one business. Five repeats across runs 1 and 2 reduce 42 eligible entries to 37 distinct businesses. After run 9 the corresponding figures are 53, 52 and 47. Of 47 unique businesses, 30 are assessed, 17 unassessed, 1 qualified under current rules and 25 require research. No sales or permission events inferred. The 33 public contact records include 5 with matched-site contacts. One is email ready and zero WhatsApp ready.

Company profile, services, colours and logo, private notes and PDF library, public writing preferences, integration controls, customer defaults and inert automation preferences are separate. Checked all 17 existing catalogue source pages for availability and page titles (HTTP 200). The 170 prior entries retain historical names. WordPress website development is grouped under WordPress, leaving 169 active catalogue choices by default. Source-level checks do not re-certify every capability. Secondary-site branding differs from DigiBee. Live sites unchanged. Tested settings changes in an isolated database, including a tagline, disabled SEO and 5 to 100 employee defaults.

## 22 December 2026 · Research and integration iteration
Live campaign 9, Kuala Lumpur restaurants, SEO, 60 threshold, 4-page limit. Two HTTP 504 responses and an unreadable response prevented the primary map searches. Public travel guide and Photon fallback yielded 30 candidates, 10 repeats and 1 exclusion. The configured limit retained 10 businesses (five guide references, five OpenStreetMap URLs). Two directory phone contacts, no verified emails or WhatsApp links, no qualified prospects or drafts. Eight listings had no website, one social profile, one unverified robots redirect. A possible replacement for Devi's Corner had a different address and phone and was not attached. No website absence or business need inferred.

Separate live comparison using the 10 website URLs from run 7 reproduced 4 identity matches out of 10 with one qualified business. The earlier contacts were not used as verified evidence. No demonstrated increase. A live isolated repeat on Ciccio verified an email, phone and WhatsApp link, 95 sales points, two Gemini drafts matching the name, record binding, branded HTML and two PDFs. No messages sent. Gemini performance interpretation was live and used counts only.

Research Again is available individually and in batches. Research copies protect existing drafts. Interrupted runs with pending saved rows can resume. Discovery without saved rows still requires a retry. The in-process 30-minute cache only stores successful parsed checks. Optional Apify reads authorised datasets, not Actor execution. Firecrawl supplements approved HTML, not robots failures. No credentials supplied. Adapter results were tested with fixtures only. The local bridge returned 401 for missing credentials, 202 for a review request and 409 for replay. n8n itself was not connected. No email, WhatsApp, calendar, Sheets or WordPress connection was made.
Final validation: 47 unittest and AppTest cases passed. Chrome verified 53/47/1/25 overall and 10/10/0/10 for campaign 9, record inspection, six settings tabs, Research Again and campaign 7 to Ciccio in Inbox. Downloaded and rendered the branded one-page performance PDF. Streamlit restarted with healthy loopback status.

## 23 December · Dynamic Apify discovery
APIFY_DATASET_ID is optional. The owner approved a private, limited-permission Actor using only included Free usage. Created and updated the private build using the two standalone files under actor/. No local credentials uploaded. The local pin and .env are ignored. Profile enabled for DigiBee. Use the opt-in checkbox on AI Agent. Before each launch check free status, billing ceiling, allowance, approved owner and build, source restrictions, category, area, quantity, daily operation budget and reserve. No marketplace Actor execution.

First live run failed on invalid Overpass JSON. Second live run succeeded using the occasional Photon fallback. Retrieved defaultDatasetId and 21 real KL restaurant listings, all with OpenStreetMap source URLs. Detected 12 duplicates against existing records and saved three selected rows by replaying the returned batch through an isolated campaign. None had a website listed. No production campaign added or outreach sent. Apify monthly usage read approximately USD 0.00055 of USD 5 at last check. Reporting may lag. 52 tests passed, including simulated pricing and identity gate failures, forbidden fallback, successful job polling, dynamic dataset import and SQLite persistence. Streamlit restarted and health OK.

## 23 December 2026 · Firecrawl
Enabled for DigiBee via local .env and company controls. Local robots and technical HTML checks remain separate. Rendered HTML contributes business contacts, public activity signals, social links and positive booking or form evidence on matched pages. Missing-site search is opt-in. Reports of availability and readiness retain the original definitions. Firecrawl daily limit 10 credits, cycle 50, currently at the daily cap. No purchases or outreach.

Live Firecrawl credit endpoint HTTP 200. Initial balance 1,025, plan 1,000, surplus 25 reserved. Live basic HTML on digibee.com.my and Ciccio used one credit each. Ciccio retained identity, business email, phone, WhatsApp link, two social links and a 95 score. These combined local and rendered results do not establish an incremental contact gain. Four instant business searches used eight credits. Last observed balance 1,017, then a two-credit search receipt. Estimated 1,015 remaining. Stopped Firecrawl calls at 10/10, including balance reads.

Campaign 10 attempted a fresh Apify run. The Actor failed and a tuple/list comparison initially prevented recent dataset reuse. Public map fallback saved three KL restaurants. Three live Firecrawl searches yielded no confirmed website. Fixed coordinate representation. Campaign 11 used the pinned matching Apify dataset under 24 hours old, 21 returned, 15 duplicates, three saved. One live search then two local fallbacks. Neither campaign yielded a matched website, site-confirmed contact or qualified lead. No verified improvement over campaign 9. Campaigns 7 and 8 each had four matched sites out of ten in different cohorts. No fresh successful Actor to verified website chain demonstrated. Recheck after daily reset with website-bearing prospects.

60 tests passed including simulated blocked robots, rate limits, credit gates, candidate rejection, booking evidence, secondary-page contact extraction and cache matching. Streamlit restarted and health OK. AppTest verified daily and cycle reservations and a disabled connection test at the cap. n8n remains a request-registration bridge, no unattended execution.

## 2026-12-23 | Isolated next release, pending coordinated promotion

The running application, credentials, Actor, campaign history and database were left in place. Staged files live in next_release. See next_release/README.md for build, manual review, controls and local n8n setup. Review files and dependencies are under ignored .ui-review. No new campaign, paid service, delivery, deployment or restart.

Discovery investigation found website-poor listings and early stopping when any eligible Apify listing existed. Campaign 10 saved three OpenStreetMap fallback entries after 17 duplicate exclusions. Campaign 11 saved three Apify entries after 15 exclusions. Neither had a website. Changes prioritize eligible website-bearing listings, allow additional public map checks, rank Firecrawl candidates using name, location, address and phone evidence, cache positive and negative lookups, and reuse confirmed website hints with identity rechecks. Missing websites remain research candidates. Masking the input URL on eight previously verified entries in campaigns 7 and 8 recovered all eight hints from the same history. Zero of six in 10 and 11 matched. This is cache replay only. No new verified coverage or sales lift demonstrated. Optional local Overture Places matching passed a fixture. Windows application control blocked a dependency of the download tool. No live Overture import.

Firecrawl read-only account verification returned 1,000 plan credits and 1,015 remaining. The reported period ends 2027-01-22 16:03 UTC. Excess credits are reserved. Approved 50 daily and 500 per cycle staged with lower configurable limits. Live 10/50 unchanged. Apify remains USD 1 maximum. Provider balances are saved observations only. Future campaign-specific Firecrawl receipts are recorded separately. Earlier account totals cannot be assigned to individual campaigns. Gemini connectivity checks now require explicit action.

Added searchable tables with configurable columns, all, qualified, campaign and filtered lead downloads, campaign summary exports, UTF-8 CSV and formatted Excel with guides. Data is allowlisted. Verified read-only exports on 59 entries in 13 campaigns, 53 unique relevant businesses, five repeated entries and one excluded listing. 36 assessed, 17 unassessed, one currently qualified, seven drafts. Campaign 8 historical minor-issue qualifications remain stored but require research under current rules. Verified 38 public phone values, three WhatsApp links and nine exported email values. Seven ambiguous mailboxes withheld, no named contacts invented. Both workbooks reopened and CSV parsed with field comparisons. Native Excel and Google Sheets UI not tested. CSV protection may display an apostrophe.

66 unittest tests passed including Streamlit AppTest. Separate temporary database replay visited all seven pages, searched and exercised all four lead download scopes with zero HTTP requests observed through requests. All eleven inactive JSON workflows imported into a disposable local n8n 2.50.18 profile. Six bridge previews passed on an in-memory copy including PDF rendering. Loopback authentication, duplicate protection and five blocked stages tested. n8n to bridge execution with a configured credential remains untested. SMTP preparation, recipient-free EML, reviews, duplicate and limit checks, suppression and history are local only. No unattended work, remote sending, inbox monitoring or calendar actions. Next milestone is coordinated promotion and one small controlled website discovery comparison.

## 2026-12-23 | QA review build 193618e24901

Staged under next_release. Original server health returned HTTP 200 on 127.0.0.1 port 8501. No deployment, restart, live campaign reset, external dataset deletion, paid usage or outreach. The local SQLite backup local_backups/digibee-20261223T033651132222Z.db restored to memory, passed integrity and foreign-key checks and matched table contents. Live records and backup both contained 13 campaigns and 59 lead entries at final verification. Settings reset is global and requires acknowledgement, exact phrase, unchanged record signature and a new verified backup. Only disposable fixtures were cleared. Usage ledgers, settings, profile data, opt-outs and delivery safeguards remain. Future IDs cannot alias cleared campaigns.

Campaigns 12 and 13 used Wikivoyage Shopping and Accommodation. Both had zero raw structured listings before duplicate filtering. Campaign 13 reused a cached city page. Saved logs cannot establish whether the page lacked listings or markup prevented extraction. Automatic mode now handles guide headings with edit links and tries mapped retail or lodging listings on OpenStreetMap when the guide has no usable results. Added bounded cache periods, category-aware candidate keys, source events, clearer outcome text and no invented campaign percentages. No live improvement demonstrated.

Stable campaign labels and report navigation, prospect selection after menu dismissal, clearer unique counts, draft revision checks, persistently edited email and chat, download preparation feedback and confirmation controls. Replayed read-only historical records. Of 59 entries, one was excluded and five repeated, leaving 53 unique businesses. Qualification thresholds unchanged.

73 project tests passed. Isolated Chrome and Streamlit flow exercised two simulated prospects, one duplicate, draft editing and refresh, document downloads, simulated failure and disposable reset. All seven pages captured at desktop and mobile widths. Browser review covers representative controls, not every combination or provider state. The archive passed ZIP checks including nested files and a scan for credential patterns and known customer identifiers. No new live Apify, Gemini or Firecrawl requests. Live QA remains pending owner coordination and separate approval before any clean reset.

DigiBee_Review_Package and DigiBee_Review_Package.zip contain 64 screenshots, 12 simulated downloads, review documents and diagrams. Rebuild after changes with .\.venv\Scripts\python.exe next_release\regenerate.py. See next_release/README.md.

## 2026-12-23 | Coordinated deployment f19a781898df

Deployed tested modules and workflows to the project root, installed openpyxl 3.1.5, restarted the dedicated Streamlit listener at http://127.0.0.1:8501/ and confirmed HTTP 200. The deployed files match the tested release. Chrome opened all seven live pages and returned to Dashboard without a Streamlit exception. Reset Test Data is visible and was not invoked on production.

Backup local_backups/digibee-20261223T035159835728Z.db verified by in-memory recovery, integrity and row checks. All nine original tables match after restart. Twelve additive tables support the new build. All 13 runs and 59 lead entries preserved. Local credentials and private Actor configuration unchanged, free-only flags confirmed. No account calls, campaigns, sends or live reset. Firecrawl daily 0/10 and cycle 10/50, Apify daily 0/10 and USD 1 monthly ceiling. Explicit 10/50 settings are no longer automatically raised. Provider balances remain historical.

73 project tests passed. Playwright generated DigiBee_Review_Package.zip with 64 simulated screenshots, 12 sample downloads, 11 inactive workflow JSON files, documentation and diagrams. ZIP integrity and workflow file equality verified. Next step is owner manual testing. No automatic reset.

## 2026-12-23 | Owner QA build b38ebd3163c5

Local-only QA. All 82 project tests passed. Headless Chrome captured desktop and narrow views of all seven pages. The browser verified draft save, refresh and business switching, isolated clipboard payloads, the 50-column guide, filtered CSV, summary counts, PDF identity, standalone and bundled file equality, the recipient-free EML and simulated failure and disposable reset. A temporary historical replay covered all 13 campaign selectors, 13 filters on each of Leads and Inbox, four download scopes and four report drill-downs without HTTP calls. Read-only exports reconciled 59 lead entries, 13 campaigns, one excluded listing, five repeats and 53 distinct relevant businesses. No changes to original table signatures, credential fingerprints or API budgets.

Staged fixes in next_release cover old guide-only retry settings, keyword and duplicate exclusions before map fallback, preventing contact transfer between conflicting addresses, form-specific Settings writes, current qualification checks for regeneration and saved draft references in the workflow preview. Copy HTML previously reported success without the HTML payload. UTF-8 decoding now passes byte-for-byte browser checks with the downloaded HTML. Original Shopping and Accommodation logs had zero guide candidates before qualification. Neither the original guide markup nor live fallback yield was verified.

ZIP and review folder matched file for file. 73 screenshots, 13 sample files, 11 inactive workflow templates and detailed AUTOMATION_READINESS.md with remaining work. Six Python preview stages tested using a database copy. Communications and scheduling remain disabled. The package checks are simulated and do not establish live provider performance. No additional Apify, Gemini or Firecrawl credits used.

Existing server on 8501 stays on the deployed release. Separate simulated test server on 8502 uses new disposable records and blocked provider access. Both local health checks returned 200. Use the QA instructions in next_release/README.md. Coordinate deployment before promoting the fixes to 8501. No production reset, delivery or automation was performed.

## 2026-12-23 — Campaigns & Leads QA build 0736e445de9d

The next_release overlay combines campaign history and activity, a searchable All Leads table and individual Lead Details. Stable campaign and source IDs bind row selection, export scope, contact panels and Inbox. The simulated preview runs separately on 8503. Health checks returned HTTP 200 on 8501, 8502 and 8503. Neither existing app was restarted.

The fixture previously assigned one phone to both examples. Distinct test numbers and a more specific branch cache key now support regression testing. Minor page checks alone earn at most 15 need points on new assessments. Applying the stronger evidence requirement to the historical snapshot changes one currently qualified business to zero without editing stored scores or drafts.

88 project tests passed, including Streamlit AppTest. A temporary copy exercised 13 history selections, 59 detail IDs, 13 status filters per list, five export scopes and four report groups with no HTTP calls. Chrome tested desktop and narrow screens, row navigation, focused live search, persistent Downloads, columns, clipboard values, draft edits and download contents. Review ZIP matched the folder byte for byte across 126 files including 85 screenshots, 14 sample outputs and 11 inactive workflows.

Limits include session-local UI state, variable scroll position across navigation, simulated provider results and unverified real-world branch identity. No live performance or delivery claim. Only disposable synthetic data was used for the reset rehearsal. No paid calls, budget changes, sending, active schedules or production deployment.

## 2026-12-23 — Inbox QA build a43a1d07efd6

Staged next_release into .ui-review/inbox-preview. Isolated 8504 fixture starts with Sample Orchard and Sample Willow only. Ports 8501–8504 returned HTTP 200. Existing sessions and records were left intact. No provider credits, sending, paid activation or automation. Reset regression affected disposable synthetic records only.

Draft-local files, explicit selections, profile limits, local PDF and image previews, regenerated introductions, formatted copy and review invalidation are implemented. The ZIP and recipient-free EML use the same selected files. Attachments stay local and can be retained in database backups. Optional AI writes an introduction from public facts. Layout and verified sections are generated locally.

94 unittest and AppTest checks passed. A separate two-profile library replay verified profile filtering and explicit inclusion with zero requests. Browser checks covered regeneration and document loading indicators, both edited channels, rich clipboard payloads, PDF and image selection, individual downloads, removal, approval changes, prospect isolation and desktop/mobile views. The regenerated archive matched all 134 files byte for byte including 92 screenshots, 20 Inbox screenshots and 14 sample outputs.

Limits include trusted uploads only, format validation without malware scanning, first three PDF pages, download-only Office documents and browser-dependent clipboard support. Native mail clients, Word and PowerPoint rendering, live Gemini output and delivery were not tested. Coordinate rollout before deploying.

## 2026-12-23 — Visual email editor QA build 2a32940e2297

The next_release overlay now assembles into .ui-review/studio-preview. Simulated preview on 8505 uses a new copy of two synthetic records. All five health checks returned HTTP 200. Existing environments were not restarted. No live provider calls, sending or production changes. Reset testing used disposable synthetic records only.

Added 16 section types with move controls, inline phrase formatting, local imagery, colours, reusable company templates, six starter layouts, restricted HTML conversion and reviewable AI suggestions. HTML and plain text share one layout. Designs are stored atomically with matching draft revisions. Attachments remain scoped to the original email and do not transfer with company templates. Design changes cancel prior content review.

100 project tests passed. Chrome exercised full-message suggestions, arranging blocks, inline styling, template creation, persistence, desktop and narrow previews, HTML and attachment package comparisons. Separate simulated browser checks confirmed a targeted CTA rewrite preserved the URL and script markup was absent after HTML import, save and refresh. Template privacy tests caught contact detection after placeholder substitution and the check now precedes replacement.

The ZIP matches all 142 files in the published folder including 99 screenshots, 27 Inbox views, 14 sample outputs and 05_Inbox/BUILDER_GUIDE.md. Limits include 40 blocks and 6 MB per design, basic HTML conversion without arbitrary styling or remote imagery, and phrase formatting instead of a word processor. Real Gemini quality, native clipboard paste and email client rendering remain unverified.

## 2026-12-23 — QA discovery investigation, port 8505

The earlier fixture returned Orchard twice and Willow once independently of the audience. Replaying the stored campaigns against QA history reproduced 3 duplicates out of 3 in #2, #3 and #5. The map mock always threw an exception, including direct discovery in #4. The earlier editor and Inbox harnesses used the same design. Their blank-database walkthrough and expected map failure did not cover a second successful discovery. The website cache could also cross simulation scenarios.

Updated next_release/qa_sources.py, fixture_app.py, campaign.py, pipeline.py, activity.py, app.py, business_tables.py, insights.py and review.py. The QA-only scenario picker defaults to fresh records. The real local filtering, enrichment, assessment and persistence logic still runs. Synthetic contacts and evidence are for exercising the interface only. Local campaign timestamps use Asia/Kuala_Lumpur by default. UTC budget windows and interchange files stay explicit. Regression and evidence scripts are test_qa_discovery.py, browser_discovery.py, capture_review.py and review_docs.py.

Verified a QA-only backup before updating 8505. No port 8501 deployment. 106 tests passed. Headless Chrome exercised AI Agent on 8505 with 5 prospects, both channels, SEO, 60 points and a 3-page cap. A–E passed with 5 leads and 10 drafts each (#6, #7, #9, #10, #11). #8 was also saved, then repeated because the browser retained the prior Reports filter. #12–21 exercised all ten additional scenarios. #21 preserved two prospects and four drafts after supplemental map failure. Retry of #2 saved #22 with no changed original settings, five leads and ten drafts. Original QA records and settings matched the pre-update backup and usage_log remained empty.

Review build c8ad37377cbb. The verified ZIP includes 38 new 8505 screenshots and 13_Discovery_QA/RESULTS.md. The previous walkthrough is retained and identified separately. The first browser matrix preceded final local-time and diagnostics refinements. Retry and fallback diagnostics were checked on the final server. No claim about live provider availability or lead quality. No external delivery or paid calls.

## 23 December 2026 — Stabilization and synchronization pass

Investigated and corrected the highest-priority review-build failures.

- Legacy Wikivoyage campaigns with no `automatic` key now have an explicit public-map fallback path on retry. A new campaign with `automatic=False` remains provider-specific.
- Simulated campaign configurations are rejected outside the isolated fixture process.
- Email visual designs are now the authoritative content model. Saved plain-text text is generated from the same subject, blocks and personalization expansion, and repeated saves do not append old sections.
- Added a replacement regression for the exact plain-text/HTML synchronization scenario. The test verifies that old message content is absent after replacement and that repeated saving retains one copy.
- Brochure and personalized-report filenames and PDF types remain prospect-scoped and distinct. Browser capture verified both files are generated and included separately.
- Stabilized the browser capture spinner wait and post-removal rerun timing.

Validation:
- 108 unittest and AppTest cases passed in the first clean assembled run.
- The next run exposed one transient loopback transport failure that passed immediately in isolation.
- An isolated browser capture completed end-to-end across campaign discovery, Inbox editing, brochure/report generation, attachments, WhatsApp, Reports, Settings, reset and mobile layouts.
- The current review package is [DigiBee_Review_Package.zip](DigiBee_Review_Package.zip).

Remaining work is recorded in `CONTINUATION.md`. QA URL: http://127.0.0.1:8505. n8n is not running on port 5678. No live provider credentials or external server were used.

## 24 December 2026 — Live and QA deployment

- Backed up the live SQLite database before restart.
- Promoted the legacy campaign retry fallback and plain-text signature safeguards to the live root application.
- Rebuilt the QA preview and restarted both Streamlit servers.
- Live app: http://127.0.0.1:8501
- QA app: http://127.0.0.1:8505
- Both endpoints and browser smoke checks returned HTTP 200 with no Streamlit exceptions.
## 24 December 2026 — Message replacement fix

- Replacing the visual email main message no longer reuses previous main-message text.
- Template-generated service highlights, subheadings and buttons are excluded after an intentional message replacement.
- Live branded HTML no longer adds an automatic service-highlight block for a customized/replaced message.
- Added replacement regressions for plain-text, HTML and shared template metadata.
- Live suite passed 73/73 tests.
- QA suite passed 108/108 tests.
- Live and QA applications were restarted and both return HTTP 200.
- Live and QA browser smoke checks remain healthy.

## 24 December 2026 — Campaign deletion and master n8n flow

- Added guarded campaign deletion in Campaigns & Leads.
- Deletion creates a private SQLite backup, confirms by exact campaign ID phrase, and removes campaign records, leads, drafts and workflow requests.
- Live browser verification found the Delete campaign control with no Streamlit exception.
- Created `DigiBee 12 · Master automation review` as a genuine inactive n8n workflow.
- The master workflow has a manual trigger, campaign input, authenticated bridge HTTP preview, and result review node.
- The schedule node is disabled and no provider or delivery action is executed.
- n8n now shows exactly 12 workflows after duplicate master cleanup.

## 24 December 2026 — Live website review and final mobile fixes

- Reviewed every live navigation page at a 390px viewport and 1440px dashboard width.
- Confirmed no document-level horizontal overflow or Streamlit exceptions on any page.
- Corrected mobile Settings tabs so labels wrap into a two-column layout instead of extending off-screen.
- Corrected secondary dashboard metric grids to use two columns on phone widths.
- Added a mobile stylesheet regression assertion.
- Final live suite passed 74/74 tests.
- Final QA suite passed 109/109 tests.

## 24 December 2026 — Local n8n automation setup

- Installed n8n 2.50.18 locally under `.ui-review/n8n-local`.
- Started the editor on http://127.0.0.1:5678.
- Started the DigiBee loopback bridge on port 8512 against the live SQLite database.
- Imported the local `DigiBee local bridge` Header Auth credential.
- Imported exactly 11 inactive DigiBee workflow previews.
- Attached the bridge credential to HTTP nodes in all workflow JSON files.
- Verified live campaign 11 through `/v1/preview`; the result was `previewed`.
- Live Settings now includes an n8n workflow editor link.
- All email, WhatsApp, reply, follow-up, and meeting stages remain disabled.

## 24 December 2026 — Mobile live layout

- Added 768px and 420px responsive breakpoints for the live application.
- Stacked controls and content at phone widths while preserving 2-column metric cards.
- Enlarged mobile inputs and buttons to touch-friendly 44px heights.
- Added horizontal overflow protection for tabs, dataframes, previews and nested controls.
- Reduced mobile title, card, sidebar, hero and spacing sizes.
- Browser validation at 390px and 1440px reported no horizontal overflow and no Streamlit exceptions.
- QA and live suites passed; the mobile stylesheet is protected by a unittest regression.

## 24 December 2026 — Gmail test automation

- Created `DigiBee 13 · Gmail test automation` as an inactive manual n8n workflow.
- Added a local Gmail SMTP credential template for n.nehakhan333@gmail.com.
- Added authenticated bridge endpoints for test-send reservation and confirmation.
- Enforced a default 2-email UTC-daily limit for test sending.
- Added unit coverage for reservation, confirmation and third-test rejection.
- No email is sent until n8n has a real Gmail App Password credential and the workflow is manually executed.
- n8n now contains 13 workflow records; the Gmail test remains inactive.
