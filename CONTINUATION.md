and once chec# DigiBee AI stabilization continuation

## Completed in this pass

- Restored a legacy Wikivoyage retry fallback path.
- Prevented simulated campaign configurations from entering the live campaign runner.
- Unified visual email and plain-text output around the same design model.
- Added plain-text replacement and no-duplication regression coverage.
- Verified brochure/report attachment separation through browser capture.
- Regenerated the review package with screenshots and sample documents.

## Highest-priority remaining work

1. Start and verify n8n 2.50.18 on loopback port 5678.
2. Connect the existing workflow definitions to the real DigiBee bridge and run simulated executions.
3. Complete Linux deployment files, including Compose, reverse proxy, authentication and backup/restore automation.
4. Add a dedicated Compose-based email/WhatsApp step and UI copy for the five-step Inbox workflow.
5. Improve brochure and report templates with richer evidence, sources and action-plan sections.
6. Run a fresh browser matrix against each provider-enabled scenario after updating the active QA server.
7. Obtain explicit authorization before live Apify, Firecrawl, Gemini, DNS or external server changes.

## Verification status

- Unit and AppTest: 108 tests passed in the latest stable assembled run.
- Browser: end-to-end capture completed through campaign, Inbox, attachments, Reports, Settings and reset flows.
- QA URL: http://127.0.0.1:8505
- n8n URL: unavailable; no process listening on port 5678
- Live provider calls: not used
- Outreach: not enabled
- Linux server: not modified

## Manual verification

1. Open http://127.0.0.1:8505.
2. Confirm the yellow `SIMULATED REVIEW · LOCAL FIXTURES` indicator.
3. Launch a Normal discovery campaign for Kuala Lumpur restaurants with Apify and Firecrawl enabled.
4. Open the campaign, inspect saved leads and generate email/WhatsApp drafts.
5. Replace an email section in the visual editor and verify the plain-text tab contains no old or duplicated content.
6. Generate a brochure and personalized report for one prospect.
7. Confirm their filenames and PDF text differ.
8. Download the EML and ZIP with no recipient and no delivery actions enabled.
