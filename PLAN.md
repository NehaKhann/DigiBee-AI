# Phase 1
1. Establish isolated Python environment, Git and source policy.
2. Build campaign persistence, public business discovery and evidence checks.
3. Add optional free Gemini drafting and Streamlit campaign review.
4. Verify with offline tests and live smoke checks. Document gaps before owner demo.

Defer sending, scheduling, integration adapters and multi-tenant deployment until separately approved.
Phase 1 extension: channel-specific draft preparation and public contact extraction. Keep Gmail and official WhatsApp Business delivery as separate future adapters requiring consent checks.

## Discovery reliability milestone

The pre-change campaigns 3 and 4 recorded HTTP 502. Replaying the original London search reached its 55-second timeout. Soho returned an explicit full-worker-queue response. The old exact administrative relation test also could not resolve a comma-separated district and city. No evidence proves the broad query itself caused the 502.

1. Resolve the country and geographic hierarchy independently. Use a small central search window intersected with the OSM relation and exact category tags.
2. Use bounded backoff, provider cooldowns, caching and eligible secondary sources. Keep failures visible in campaign activity.
3. Persist results before audits and allow a new search from a failed campaign. Keep historical records unchanged.
4. Verified live in isolated tests: London 10/10, Soho 5/5, Kuala Lumpur 10/10. Verified both draft channels on London. Sixteen offline tests passed.
5. Remaining limits: shared servers can fail, guide entries may be stale, not every location resolves, and KL WhatsApp drafting failed once. Before any increase in usage, replace demo geocoding with a suitable hosted or self-managed service.
Geographic selection integrated with discovery. Local GeoNames search, administrative labels and country resets are implemented. Validate custom places on demand, cross-check map and guide identities and preserve the original retry format.
Service alignment complete within Phase 1. Reviewed official service pages, compared the five legacy options, and added a sourced profile catalogue and evidence-based multi-offer selection. Preserve the three-day demo focus and defer integrations.

## B2B research milestone · 22 December 2026

1. Preserve existing runs and qualify new searches with explicit campaign criteria. Group duplicate business identities before spending the website audit budget.
2. Prefer location- and industry-matched businesses that publish websites. Enrich listings using additional permitted sources, then verify identity before accepting website evidence.
3. Keep the 40/40/20 sales model independent of the HTML audit. Require a meaningful match and display evidence, verification state, and exclusions.
4. Test real KL restaurants, London restaurants and London hotels separately from synthetic fixtures. Keep the requested KL SEO repeat in the dashboard.
5. Remaining work depends on owner review of the score and research gaps. No subscriptions, messaging, automated follow-ups or production scaling.

Completed this iteration. See PROGRESS.md for measured results and limits.

## Campaign review
Delivered responsive contact cards, direct prospect review, activity timeline, collapsed diagnostics and separate qualification outcomes. Preserve the original log and avoid inferring missing timestamps or channel availability.

## Recipient integrity, readiness and demonstration materials
Use the existing campaign and source key throughout Leads, Inbox, working copies and downloads. Separate the evidence gate from the numerical score and channel readiness. Preserve historical records and original messages. Keep working edits local to the session. Use official DigiBee branding and verified DigiBee offers for local PDFs. Future sending requires separate consent, approval and destination checks. No queue exists.

## Campaign research, company settings and reporting
- Keep current qualification gates, score history and provider alternatives. Use one outcome per entry and preserve snapshots during rechecks.
- Measure source quality separately from website coverage. Test enhanced depth on a fixed cohort, and report fresh discovery without substituting older results.
- Keep company settings, logo and private PDF library in local SQLite. AI requests use the approved public text or aggregate counts only.
- Optional Apify dataset import and domain-restricted Firecrawl enhancement require explicitly configured free-only accounts. See INTEGRATIONS.md for request caps. No paid Actor or billing setup.
- The local n8n bridge registers review requests only. Before enabling execution, test a permitted dataset and the n8n template with owner-provided credentials. Future jobs need a scoped worker and an approval ledger. Sending remains disabled.

## Dynamic Apify execution
Complete for the private OpenStreetMap Actor. Preserve existing dataset mode. Check website coverage separately from imported listing volume. Do not enable paid Actors or automatically rerun chargeable operations after a timeout.

## Firecrawl research
Implemented credit-guarded page and optional official website search adapters with local fallback. Next validate an entire new Actor discovery with website-bearing results and compare identical cohorts with and without the remote research adapter. Preserve free budgets and manual approvals before considering a workflow worker.
