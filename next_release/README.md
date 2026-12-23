# DigiBee review build

This folder is an overlay. Production code, credentials, private Actor pin, stored campaigns and running Streamlit sessions stay in the original folder. The review tree is disposable. Do not use it to run real campaigns alongside production.

## Local preview

Run from the project root in PowerShell after coordinating manual testing. The builder checks the baseline before assembling files. It never copies the production database or .env. The review build uses the existing virtual environment plus a local Excel dependency.

```powershell
.\.venv\Scripts\python.exe next_release\assemble.py
uv pip install --target .ui-review/studio-preview openpyxl==3.1.5
$python = Join-Path $PWD '.venv\Scripts\python.exe'
Set-Location .ui-review\studio-preview
$env:DIGIBEE_FIXTURE='isolated'
$env:PYTHON_DOTENV_DISABLED='1'
$dir=New-Item -ItemType Directory -Path ('qa-manual-'+[guid]::NewGuid().ToString('N'))
$env:DIGIBEE_DB=Join-Path $dir.FullName 'fixture.db'
foreach ($key in 'GEMINI_API_KEY','APIFY_TOKEN','FIRECRAWL_API_KEY','DIGIBEE_BRIDGE_TOKEN','DIGIBEE_SMTP_PASSWORD','DIGIBEE_SMTP_USERNAME','OVERTURE_PLACES_PATH'){[Environment]::SetEnvironmentVariable($key,$null,'Process')}
& $python -m streamlit run fixture_app.py --server.address 127.0.0.1 --server.port 8505 --server.fileWatcherType none
```

Use http://127.0.0.1:8505. The preview starts empty. Avoid inherited provider credentials and use the local sample exports in .ui-review/export-review to review actual results. Keep this folder private. For a release, first finish all active campaigns, coordinate downtime, close production and back up the database. Reconcile any changed baseline files and promote reviewed modules and the openpyxl requirement together. Preserve the original local .env, Actor pin, assets and database. Never replace production with the preview tree or its database.

## Owner QA session

The existing 8505 server runs fixture_app.py with a separate, persistent QA database. Check for the yellow SIMULATED REVIEW label. Use AI Agent → QA scenario → Normal discovery for fresh listings. Choose Malaysia, Kuala Lumpur, Restaurant, SEO and Both, then enable draft preparation. Default settings request five prospects with a 60 point threshold and a maximum of three research pages. Select the explicit outage scenarios to test failures. To reproduce the earlier two-business demonstration choose Two-business walkthrough. Historical Orchard and Willow records remain in campaign 1. Do not replace the manual QA database or run the manual browser matrix against a production server.

Do not enter real credentials or upload sensitive files in the preview. It is not a quality benchmark for live discovery. The original server on port 8501 remains on its previously deployed release pending coordination.

## Reviewing saved records

Use Campaigns & Leads → All Leads. Search and select a row to visit Lead Details. Under Downloads, Filtered results exports matching rows and Selected business exports one visible selection. All leads and All qualified leads span every profile and campaign. Selected campaign uses the active campaign or asks for one. Reports → Discovery & campaign performance respects the report scope. The table controls affect the matching downloads, not the report PDF. Click headers to sort on screen. Exports keep saved order. Select a business to use contact links and copy controls.

The simple CSV has 21 fields. Evidence CSV and Excel have 50. Campaign summaries have 25. Use Excel for exact phone text. CSV uses quoted UTF-8 with BOM and protective apostrophes for formula-like or numeric-looking text. Import phone and ID columns as text in spreadsheets. Unknown means missing metadata. Not researched means no recorded check. Not found means no value returned by the recorded check. Not applicable marks inactive workflows. Withheld means an ambiguous mailbox or sensitive value. No marketing consent can be inferred. Names and job titles are not collected. Campaign names default to industry and target area.

## Research limits

Settings → AI & Integrations → Firecrawl exposes shared daily and cycle ceilings. The current 10/50 limits remain unchanged on promotion. Saved lower settings take priority. Zero pauses paid-in-credits operations. Account checks and the local ledger gate requests. Search requires explicit selection and reserves two credits. A basic page reserves one. Firecrawl's last reported cycle end is not a promise that credits will renew. Apify has a hard USD 1 application ceiling and an additional reserve before launching. Cached snapshots are historical. Only actual campaign-linked Firecrawl receipts appear in summaries going forward. Campaign comparisons never infer charges from shared balances.

Website search hits are suggestions. An official website needs on-page identity evidence. Search results are cached locally for seven days and misses for one day. Optional OVERTURE_PLACES_PATH accepts a small local GeoJSON sequence of permitted Places features with names, addresses, IDs and website URLs. Review [Overture sources and licensing](https://docs.overturemaps.org/guides/places/) and keep source-specific attribution before importing or sharing data. No automatic download. Existing Wikidata support remains bounded. See [Wikidata access guidance](https://www.wikidata.org/wiki/Wikidata:Data_access).

## Local n8n configuration

Use a separate disposable review profile. Install a compatible Node.js version following the [n8n npm guide](https://docs.n8n.io/hosting/installation/npm/). Import was tested with Node 24 and n8n 2.50.18. The npm package is already installed in the ignored local test directory on this PC. The following commands are for a fresh profile, starting at the project root. Skip installation if present. Never expose either service to the public internet.

```powershell
npm.cmd install --prefix .ui-review/n8n-local n8n@2.50.18 --no-fund --no-audit
$env:N8N_USER_FOLDER = Join-Path $PWD '.ui-review\n8n-review'
$env:N8N_LISTEN_ADDRESS = '127.0.0.1'
$env:N8N_DIAGNOSTICS_ENABLED = 'false'
$env:N8N_VERSION_NOTIFICATIONS_ENABLED = 'false'
$cli = Join-Path $PWD '.ui-review\n8n-local\node_modules\.bin\n8n.cmd'
& $cli import:workflow --separate --input=next_release/workflows/
& $cli start
```

Follow the [n8n CLI guide](https://docs.n8n.io/hosting/cli-commands/). Open http://127.0.0.1:5678 and create a local owner. Keep its encryption key and profile private. Do not publish workflows. No cloud account or provider secrets are needed in n8n.

In the review tree's .env set DIGIBEE_BRIDGE_TOKEN to a fresh random value of at least 32 characters generated in a password manager. Do not share it. In another PowerShell window from the project root run

```powershell
$python = Join-Path $PWD '.venv\Scripts\python.exe'
Set-Location .ui-review\studio-preview
$env:DIGIBEE_DB = Join-Path $PWD 'review.db'
& $python workflow_bridge.py
```

Set one n8n Header Auth credential with name Authorization and value Bearer followed by a space and the local token. Assign it to each DigiBee local preview node. The HTTP node only posts to 127.0.0.1 port 8512. Use a populated review database. Replace campaign_id with the numeric Campaign ID, request_id with a unique 8–100 character reference using letters, numbers, underscores or hyphens, and prospect_id where shown with the full Lead ID from Excel. Keep the same reference on retries. A changed input requires a fresh reference.

01 and 02 inspect saved discovery results. 03 and 04 inspect matched research and existing qualification. 05 checks message references and renders eligible PDFs locally for fingerprinting. 11 groups campaigns by company and UTC date. 06–10 return blocked for email, WhatsApp, replies, follow-ups and meetings. These are manual previews. They do not start campaigns or invoke providers. Disabled schedules remain disconnected. Settings shows local workflow activity. POST /v1/status with request_id to read a result. POST /v1/requests registers a review only. A 401 means check the credential, 404 means check campaign, 409 means check prospect or reference. The HTTP node allows three attempts. If interrupted while registered, check status before starting a new review. Stop each terminal with Ctrl+C after testing.

## Offline email

Use Inbox → Email review & offline test. The local EML contains text, HTML and selected prospect PDFs with no destination. Content approval is tied to the exact message, destination and files. Opt-outs revoke approvals. Reviews are distinct from delivery history. No sender or queue is enabled. No SMTP credentials are needed. Future SMTP over TLS requires separate provider configuration and approval. Do not enter email credentials in n8n or export files.

## Browser regression and package regeneration

From the project root, use the existing .venv and installed Chrome. The isolated preview already has its local tools on this machine. On a fresh machine install the free review dependencies separately.

```powershell
uv pip install --target .ui-review/studio-preview openpyxl==3.1.5 playwright
.\.venv\Scripts\python.exe next_release\regenerate.py
```

Run the second command after each change. It checks the baseline, assembles the review tree, runs project tests, starts a fixture-only Streamlit server on an ephemeral loopback port and drives headless Chrome. It creates a new database under .ui-review, downloads synthetic documents and tests reset there. A successful run publishes DigiBee_Review_Package and DigiBee_Review_Package.zip. The package includes a build fingerprint, UTC timestamp and screenshot index. Keep manual annotations elsewhere because regeneration replaces the generated folder. No live provider key is needed. The regular server on 8501 is never restarted by this command.

Reset test data is global. Stop campaign work before using it. Only after explicit approval, open Settings, review counts, arm the confirmation, type RESET TEST DATA and submit. A local backup in local_backups must pass restoration, integrity and content checks before any deletion. Keep backups private. Do not replace a running SQLite database. If recovery is needed, stop all writers first and restore into a separate database for reconciliation. Never roll back usage counters to bypass limits.

## Inbox QA

Files are saved in the draft database and can be included in local backups. Upload only trusted test documents. Set the per-file limit in Settings → Knowledge Base. The attachment list starts empty. Create a service guide or report, optionally using a simulated AI introduction. Check the desired files and compare Download email package with Download test email. Changing the selected attachments or message requires fresh content review. Downloaded EML has no recipient. Approval does not grant permission to contact anyone.

Browser QA needs Playwright and local Chrome in addition to the Excel dependencies. Use regenerate.py from the project root only in a separate build workspace after coordinating manual testing.
## Email studio

Use Inbox → Email → Templates & brand. Template content is shared within a company. Remove private text and imagery. Keep reusable tokens such as {business} or {finding}. Images are embedded locally. HTML imports are converted to supported block types. Save draft persists subject, content and design under the same original email identity. Switching a design leaves the attachment list alone. See 05_Inbox/BUILDER_GUIDE.md in the generated package.
