# DigiBee AI

**A local business prospect research and outreach-preparation workspace built with Streamlit.**

## About

DigiBee AI helps a small team research public business listings, inspect publicly accessible websites, assess lead evidence, prepare review-ready email and WhatsApp drafts, and export campaign results. It is designed as a local proof of concept: campaign data stays in a SQLite database on the user's computer, and no prospect messages are sent automatically.

The application combines location-aware discovery, public listing sources, website auditing, B2B qualification, optional free-tier AI integrations, and downloadable reports. Every public contact or verified observation is retained with source context, and AI drafts are clearly marked for manual review.

### Key features

- Campaign-based prospect discovery for configurable locations and industries
- Wikivoyage, OpenStreetMap, Photon, manual, and optional Apify discovery sources
- Public website checks for relevant HTML and commercial evidence
- Fit, need, contact, and technical-signal scoring
- Evidence-based qualification with weak-evidence safeguards
- Optional Gemini draft preparation for email and WhatsApp
- Review-ready HTML, PDF, CSV, and Excel exports
- Company profiles, branding, services, qualification criteria, and campaign snapshots
- Local SQLite storage and verified test-data backups
- Offline review builds and n8n workflow-preview support

### Safety and privacy

- No outbound email or WhatsApp sending
- No inferred marketing consent or account activity
- Public contacts are retained as publicly sourced, not confirmed deliverable
- Provider credentials are kept in an ignored local `.env`
- Local databases and exports may contain unencrypted public or internal data
- External AI and research providers are optional and disabled unless configured
- Manual verification remains required for identity, claims, contacts, and outreach

> DigiBee AI is a research tool, not an automated sales or messaging system.

## Maintainer

Maintained by [Neha Khann](https://github.com/NehaKhann).

## Technology

- Python 3.12
- Streamlit
- SQLite
- Requests and Beautiful Soup
- ReportLab and PyPDFium2
- OpenPyXL
- Optional Gemini, Apify, and Firecrawl integrations

## Project structure

- `app.py` — Streamlit UI and page routing
- `campaign.py` — campaign orchestration
- `discovery.py` / `voyage.py` — public listing discovery
- `research.py` — deduplication and lead qualification
- `pipeline.py` — website research and provider augmentation
- `drafts.py` — guarded AI draft generation
- `storage.py` — SQLite persistence
- `next_release/` — isolated review and release-preview build
- `workflows/` — n8n workflow preview definitions

## Testing

Run the main unittest and Streamlit AppTest suite:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -v
```

## Start on this PC

Open PowerShell in this folder and run

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Open http://127.0.0.1:8501 and press Ctrl+C in PowerShell to stop. The first startup may take a minute.

## Fresh Windows setup

Install Python 3.12 or uv. With uv run the following in this folder.

```powershell
uv venv --python 3.12
uv pip install -r requirements.txt
```

Alternatively run `py -3.12 -m venv .venv` then `.\.venv\Scripts\python.exe -m pip install -r requirements.txt`. Run tests with `.\.venv\Scripts\python.exe -m unittest -v`.

AI Agent can prepare drafts during a campaign if you tick the option. Otherwise open Inbox to draft individually. Settings > Advanced settings controls the source for this session. Drafting is optional. If .env is missing, copy .env.example to .env. Use a [Google AI Studio](https://aistudio.google.com/) project with billing disabled. Put the key after GEMINI_API_KEY= in .env only. Set GEMINI_FREE_ONLY=true after confirming billing is off. Restart the app. This flag is your confirmation. The app cannot inspect billing. Confirm [current model eligibility](https://ai.google.dev/gemini-api/docs/pricing) before use. Free inputs may be used for product improvement. Only enter public profile information.

## Owner demo

1. Choose Campaigns and open the saved Malacca campaign on the original PC or use AI Agent with Malaysia / Malacca / Accommodation / SEO / 8. Stay on the page while checks run. Listings can change.
2. Inspect Campaign activity, open Leads and filter to Qualified. Review the source, URL and HTML evidence. Check the live site and business identity before relying on any observation.
3. Select a prospect with findings. Generate a Gemini draft on demand. This shares business name, findings, offer, company and public knowledge with Google. Review wording manually. Nothing is sent to prospects.
4. Export filtered CSV. Clear filters for all rows. Spreadsheet-sensitive values may have a protective apostrophe.
5. Open Settings to edit the company profile or save under a new name. Campaigns retain profile snapshots. All local users share the same history.

## Sources and limits

- [English Wikivoyage](https://en.wikivoyage.org/) listings by guide section, with Wikidata P17/P297 country check. Use exact article titles. Country mismatches or ambiguous mappings stop discovery. Sections can include adjacent areas or non-business entries. Retain article attribution and [CC BY-SA](https://creativecommons.org/licenses/by-sa/4.0/) terms.
- [OpenStreetMap](https://www.openstreetmap.org/copyright) via [public Overpass](https://dev.overpass-api.de/overpass-doc/en/preface/commons.html). Use exact local or English administrative names and category values such as dentist or car_repair. Coverage varies. Overload may cause 502 or 429. Wait before retrying. Retain attribution and follow ODbL for reuse. Manual accepts known names and URLs without discovery or location verification.
- Small interactive runs only. Respect website and provider terms. No bulk automation. Only use permitted public business listings. Verify contacts and consent independently. Contacts come from listings. Duplicate domains or matching names and addresses are collapsed within each campaign, potentially combining branches. Past campaigns remain separate.
- Scores describe the fetched HTML only. No JavaScript rendering, search ranking, revenue prediction or site-wide diagnosis. HTTP responses do not rule out HTTPS. Block pages may escape detection. Missing checks remain unscored. Prioritize manual review, especially for unrelated offers.
- Local SQLite digibee.db and CSV exports contain unencrypted data. Restrict access and remove old records when no longer needed. Keep the app on localhost. No scheduled work, outbound messaging, authentication, billing or external CRM sync.
- Company defaults draw from the brief and direct reviews of [DigiBee](https://digibee.com.my/) and [KL Freelance Designer](https://www.klfreelancedesigner.com/). Indexed maintenance and verification pages differed from direct HTML. No performance claims or client endorsements were verified.

## Outreach preparation

Choose Email, WhatsApp or Both before running a campaign. Existing campaigns default to Email. Select a scored prospect and generate drafts. A failed channel can be retried without overwriting the successful one. Hover over each message and use its copy icon. Both drafts are exported with the lead. The draft column is email and whatsapp_draft is WhatsApp.

The app keeps the first available listed phone or tel link and explicit WhatsApp contact links from supported listings and checked HTML. It never infers WhatsApp availability or permission from a phone. Consent remains unknown. No delivery integrations are enabled.

Restart from any PowerShell directory after stopping the previous instance with Ctrl+C in its terminal, or after rebooting.

    Set-Location 'C:\Users\Nemochan\Desktop\DigiBee-AI'
    .\.venv\Scripts\python.exe -m streamlit run app.py --server.port 8501 --server.headless false


## Retrying discovery

Open Campaigns, choose a failed search and click Retry discovery. This starts a separate campaign. Use Inbox to prepare drafts after review. Campaign activity contains technical details. Use a specific name such as Soho, London with United Kingdom selected.

For this local demo only, use occasional manual searches. [Photon](https://github.com/komoot/photon#demo-server) permits very occasional searches. Do not schedule or scale this demo. Map queries use [VK Maps](https://wiki.openstreetmap.org/wiki/Overpass_API#Public_Overpass_API_instances) and [Private.coffee](https://overpass.private.coffee/) with serial requests and bounded retries. Restaurant searches can use Wikivoyage or tagged Photon results when maps are unavailable. Keep the supplied attribution with exports. Place lookups cache for 24 hours and listing responses for 30 minutes in the running process. Restart clears the cache.

## Location selection

AI Agent loads places from locations.zip on this computer. Choose a country, then type in City or region. Use the state, county or identifier to distinguish similar names. Changing country clears the selection. For unlisted places choose Custom location, enter a name such as Soho, London and click Check location. The location must be confirmed before starting. Custom checks and live discovery require internet access.

The bundled index adapts [GeoNames cities500 and administrative names](https://download.geonames.org/export/dump/) dated 22 December 2026 under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Names, IDs, coordinates and administrative labels were selected, combined and compressed by country. This data covers populated places above the source threshold and smaller administrative seats. Places may be missing. Not every local name has an exact match in English guide articles or maps. No paid geocoder is required.

To refresh the index, download cities500.zip, admin1CodesASCII.txt and admin2Codes.txt from GeoNames into one folder. Run the project Python with build_locations.py and the folder path as argument, then restart Streamlit. No rebuild is needed to use the bundled file.

## Campaign services

Choose one or more services under AI Agent > Select your offer. Search by category or service. DigiBee includes the [verified catalogue and comparison](SERVICE_CATALOG.md). Settings > Company profiles accepts additional services separated by commas or line breaks. Other profiles use only their own list. The service picker displays the profile list plus any built-in DigiBee options. Select Service sources to check the original pages.

New campaigns save the selected offers and source links. Existing campaigns retain their original configuration, results and scoring. Results are ranked within the chosen location and industry. Public page signals may indicate relevant topics without establishing a business need. Services marked for manual review do not trigger automatic qualification. Custom offers match exact phrases. Verify every claim and delivery capability before use.

## Sales research

Open AI Agent and expand Ideal customer & qualification. The campaign area and industry define the audience. Add buyer roles, employee bounds, buying signals, excluded words or domains and a minimum sales threshold (default 60). Unknown size or roles earn no extra fit points. A known size outside the chosen bounds blocks qualification.

- Fit up to 40. A matching public listing earns 30, a linked business identity match adds 5, a preferred published role adds 3 and an eligible published employee count adds 2.
- Need up to 40. Only matched observations for enabled signals and selected offers count. Evidence is counted once, with a gate against isolated minor findings. A score without meaningful verified evidence cannot qualify.
- Public contacts up to 20. Business-site role email 10, phone 5, published WhatsApp link 5. Directory-only email 5, phone 2 and WhatsApp 0. No delivery, consent or account validity check is implied.
- Technical score reflects page-title, description, text heading, viewport and HTTP issues separately. Older campaigns keep their original audit and drafts and have no retrospective sales qualification.

Check Leads > Qualification & sources for reasons and links. Ask Gemini about other offers separately from the campaign. Only qualified leads are eligible for new drafts. Website checks are limited to publicly accessible HTML and at most one related page. A missing site or failed check is never treated as a verified need. Normalized domains and business name plus locality are used across campaigns, so branches can be grouped. Public data can be incomplete or stale. Public directories include [Wikidata](https://www.wikidata.org/) in addition to the above listed sources.

## Optional Apify discovery
Under Settings → AI & Integrations, enable Apify for the company and test access. In AI Agent choose Use Apify for this search. Leave APIFY_DATASET_ID blank for the approved private Actor. No Actor launches on a connection test. See INTEGRATIONS.md for free-plan controls and deployment details.
