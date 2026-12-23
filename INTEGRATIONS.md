# Optional connections

DigiBee works without these accounts. No keys are entered into Streamlit. Keep values in the ignored local .env file and restart after changing them. Use only accounts with billing disabled and data you are authorised to process. The free-only flags are operator confirmations, not checks of remote billing. A request cap cannot guarantee a provider's charges.

## Discovery

Apify is optional. Configure APIFY_TOKEN and APIFY_FREE_ONLY=true in the ignored local .env. Leave APIFY_DATASET_ID blank for dynamic execution. Enable Apify for the selected company under Settings → AI & Integrations, use Test Apify for read-only account validation and select Apify under Advanced settings → Discovery sources. The default Automatic option continues using the public sources directly. New searches create new datasets, so skip retries unless you intend to use more allowance.

The private digibee-osm-discovery Actor takes a validated OpenStreetMap relation, a bounded search area, category and prospect limit. Only the two files under actor/ are uploaded during explicit setup. Preserve the ignored .apify-private.json file which pins the approved private build. Setup for a fresh account is a separate, one-time operation with the project Python interpreter running apify_actor.py. It creates and builds an Actor using included usage. The normal app does not provision Actors, enable billing or run marketplace Actors. [Actor creation](https://docs.apify.com/api/v2/actors-post) and [run details](https://docs.apify.com/api/v2/actor-run-get) describe the provider lifecycle.

Before a launch, verify account plan, included credits, provider spending ceiling, current usage, private ownership, limited permissions, absence of paid pricing and pinned build. Local APIFY_MONTHLY_BUDGET_USD defaults to 1.00 with 0.10 in reserve. APIFY_DAILY_LIMIT defaults to 10 operations including connection tests. An operation can use several HTTP calls. Usage reporting may lag. The preflight budget is not a hard per-run billing cap. The provider account must stay on the Free plan with its monthly ceiling at or below the included allowance. [Apify pricing](https://apify.com/pricing) currently lists $5 monthly usage. Builds and storage also consume credits.

[Private.coffee Overpass](https://overpass.private.coffee/) is used for small OpenStreetMap queries. A successful run supplies defaultDatasetId. DigiBee retrieves that dataset and checks geographic bounds and category before applying local keywords, exclusions, duplicate checks, service prioritization and prospect quantity. When the provider is blocked, unavailable or produces no eligible results, the original public discovery adapters remain available. No company knowledge or credentials are included in campaign payloads.

Optional existing dataset mode reads up to 500 approved records instead of launching an Actor. Required fields are title or name, countryCode, city (state for regions), categoryName and a public source url without query parameters. Use business data only.

## Website research

- Firecrawl uses the ignored local FIRECRAWL_API_KEY with FIRECRAWL_FREE_ONLY=true. Use a free account without payment or recharge enabled. [Pricing](https://www.firecrawl.dev/pricing) lists 1,000 monthly credits. The [balance endpoint](https://docs.firecrawl.dev/api-reference/endpoint/credit-usage) gives plan credits and balance, not billing settings. The client rejects unconfirmed and above-free allocations, retains a reserve for any initial surplus and uses no premium extraction, paid search lanes or billing endpoints.
- FIRECRAWL_DAILY_LIMIT defaults to 10 credit units per UTC day. FIRECRAWL_CYCLE_LIMIT defaults to 50 for the account cycle. Zero disables requests. Limits apply across profiles using the same database. Requests reserve one unit per basic HTML page or two per optional instant search. Failed requests keep reservations. The app does not query the balance once either cap is reached. Balance display is the last check, not necessarily the current balance. The in-memory cache lasts 30 minutes. Settings → AI & Integrations shows the credit snapshot and provides a connection test.
- Firecrawl can review the homepage and relevant same-domain public links up to the research depth after local robots and HTML checks pass. Set FIRECRAWL_ALLOWED_DOMAINS to a comma-separated list of permitted domains to restrict use. With no list, eligible public HTTPS pages are allowed. Respect site terms and disable external research on campaigns without permission. Local HTML remains the source for technical scores. Firecrawl is used for published contacts, social links and explicit commercial evidence only. A source match does not confer consent.
- The optional missing-site search sends only the public business name and location. Search snippets never supply contact data or scores. A candidate must pass the website identity checks. If Apify fails, a matching private dataset less than 24 hours old can be reused for the same build and query before trying public sources.
- Gemini uses the existing GEMINI_API_KEY with GEMINI_FREE_ONLY=true. [Free allowances](https://ai.google.dev/gemini-api/docs/pricing) and model availability vary. Public profile text, selected services and verified observations can go into requested drafts. Report summaries send aggregate counts only. Keep private knowledge, offers not intended for disclosure and credentials out of public fields. Uploaded documents are local SQLite content and must be protected with the database.

## Local review bridge

Use the [self-hosted Community edition](https://docs.n8n.io/hosting/community-edition-features/) for internal review subject to the [n8n licence](https://docs.n8n.io/sustainable-use-license/). Revisit licensing before offering hosted automation to customers.

Set DIGIBEE_BRIDGE_TOKEN to a separate random secret of at least 32 characters. Start .\\.venv\\Scripts\\python.exe workflow_bridge.py on the same computer as n8n. Keep it loopback-only. Import n8n-review.json as an inactive manual workflow. Configure an n8n Header Auth credential named Authorization with value Bearer followed by a space and the token. Replace the request ID and campaign ID before running. Containers have their own loopback network. Do not expose this bridge publicly.

POST /v1/requests takes request_id (8 to 100 alphanumeric, underscore or hyphen characters), stage, campaign_id and optionally prospect_id. Retry the same work with the same request_id. The SQLite workflow_requests ledger rejects duplicate IDs. HTTP 202 only records a request for review. It does not execute or schedule a job.

| Stage | Scope | State |
|---|---|---|
| discovery, daily-report | Campaign | Request only |
| research, qualification, drafts | Campaign and prospect digest from recipient.key | Request only |
| email-send, whatsapp-send | Approved message revision and destination required in future | Disabled |
| replies, follow-ups, meetings | Future provider events | Disabled |

Keep WordPress, Sheets and calendar disconnected. A future authenticated dashboard needs tenant access control, a worker, a versioned approval and consent ledger and provider-side idempotency. No requests are sent to live DigiBee websites by this bridge.

The DigiBee profile can opt in per campaign from AI Agent using Use Apify for this search. The private Actor reserves at most one occasional city fallback per UTC day per local database to [Photon](https://github.com/komoot/photon). Failed launches may use this reservation. If Overpass is unavailable after the reservation, use existing local providers. Photon generally supplies names and location rather than contact data. Keep the original private build and its local pin together.
