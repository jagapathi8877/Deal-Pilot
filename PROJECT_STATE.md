# DealPilot AI implementation record

The final implementation PDF dated 3 December 2026 is the specification. Section 9.1 and the supplied stack inventory govern libraries. The full product includes the five-agent academic demonstration and five advanced specialists. Dates, prices, margins and dialogues in this demonstration belong to a fictional business. Supplier confirmations are required for actual commitments.

## Source review and acceptance checklist

| Section, pages | Required deliverable and data | Evidence required |
|---|---|---|
| 1 · 3–5 | Preserve finalized abstract, problem, objectives and existing-system comparison in original PDFs | Compare retained originals and source page references |
| 2 · 5–6 | Godavari Events tenant, approved partners, confidential pricing | Scoped queries and isolated customer response |
| 3 · 7 | Customer, owner, desk, venue and vendor interfaces | Auth, sender mapping and resource access tests |
| 4 · 7–9 | Supervisor and nine scoped specialists | Actual routed node traces |
| 5 · 10–27 | Requirements, score, venue filter/rank, optimizer, bookings, vendor selection, negotiation, follow-ups, incident recovery, BI | Exercise each through its entry point and verify saved results |
| 6 · 28–34 | Ten turns, Kadiyam family, 14 February 2027, two quotes, visit, approval, event tasks | Replay customer messages and inspect owner records |
| 7 · 35 | Observe, reason, delegate, verify, adapt | Trace changed capacity, costs and infeasible floor |
| 8 · 36–38 | Thirteen desk modules, private KPIs, original illustrative chart/pipeline | Role tests, live aggregates distinct from printed metrics |
| 9 · 39–51 | Python/FastAPI, Next.js, Groq, Supabase, E5, messaging, voice, documents, Redis/Celery/Beat, deferred gateways | Build, service-specific probes and local adapter tests |
| 10 · 52–55 | SQL truth, six memory types, approved multilingual page-level retrieval | E5 384 dimensions, scoped pgvector search and empty evidence case |
| 11 · 56–60 | Tenant FKs, memberships, documents, RLS, exact slots, approvals, payments, outbox, audit | Inspect and migrate retained DB, isolate tenants, race and rollback |
| 12 · 61–66 | Stateful graph, locked conversation, bounded routing, versioned interrupt/resume | Restart, duplicate turn, stale approval, offer floors |
| 13 · 67–69 | Backend/frontend, migrations, fixtures, compose, lockfiles, tests, README | Clean build and documented entry points |
| 14 · 69–70 | Eleven independent permissions, seven enabled; policy checks at action time | Owner change, denied action and version invalidation |
| 15 · 70–72 | Foundation → intake → venue/RAG → pricing → booking → interfaces → advanced roles | Checkpoint ledger below |
| 16 · 72–74 | Approved synthetic profile, sample hall and decorator; suggested larger dataset and pilot distinguished | Seed twice, verify counts, provenance and idempotency |
| 17 · 75–78 | Workflow, security, concurrency, provider and browser evaluation | Actual commands, pass/fail and external dependencies |
| 18 · 78–80 | Starter ₹1,499, Professional ₹3,999, Enterprise ₹9,999; illustrative economics and pilot approach | Preserve original assumptions and recompute default example |
| 19 · 80–81 | Seven business propositions and differentiation | Preserve presentation pages, distinguish claims from measured outcomes |
| 20 · 81 | Future features and regional expansion | Preserve roadmap as future work |
| 21 · 82–85 | All 17 viva answers and technology follow-ups | Preserve original review material |
| 22 · 85–86 | Fifteen academic requirements, five functional agents and integration acceptance gates | Exercise the five-agent path and separate external gates |
| 23 · 87–90 | Original pitch, final specification and edition notes | Preserve original presentation pages |

## Verified checkpoints

- Source review — extracted pages 1–90 using pypdf and rendered every page using Poppler. All 90 had searchable content, with diagrams and widgets drawn as page elements. Telugu ligatures in the extracted text are damaged; consult rendered pages for those conversations.
- Foundation inspection — live Psycopg catalogue and migration-history queries returned 15 existing migrations, 32 dealpilot tables, four private checkpoint tables, and seven private Storage buckets. Exported the retained migration statements into supabase/migrations. Existing provider settings and Auth account retained. WhatsApp pairing, Calendar OAuth and Razorpay remain deferred by the user.

- Database and dataset — .venv/Scripts/python scripts/migrate.py applied product workflow tables, scoped RLS and backend-only identity functions. .venv/Scripts/python scripts/seed.py --link-demo-owner succeeded with the authorized demo owner. A second seed completed with five fictional venues.

- Pricing and orchestration — backend pytest passed 3 tests including PDF arithmetic, input validation and CP-SAT. scripts/index_demo.py indexed the reviewed sample profile using local E5 into live pgvector. scripts/replay.py passed all ten turns and duplicate-message replay on Supabase using fixture interpretations. The first run exposed concurrent use of one connection by PostgresSaver and business queries. Separate bounded pools fixed it. See evals/replay-trace.json.

- Booking acceptance — scripts/acceptance_db.py passed against the live Supabase project in GODAVARI_EVENTS_ACCEPTANCE. Independent connections competed for a buffered slot. Exactly one passed, a new graph instance resumed each stored interrupt, duplicate synthetic payment was idempotent, four event tasks were created, and Calendar remained disabled. QA reservations were released after verification.
- Interface checkpoint — pnpm build passed, Vitest passed 2 tests and Playwright passed 2 browser flows. The mobile form originally overflowed below the viewport and now fits. Backend pytest passed 8 tests, including local signed payment and WAHA contracts.

### Hosted and workflow checkpoints · 5 December 2026

| Verification | Result observed |
|---|---|
| Supabase MCP project, migrations, tables and aggregate SQL | DealPilot AI Development reported healthy. At the initial MCP check all 50 application tables had RLS, seven buckets were private, pgvector was present, and the migration ledger contained 28 versions. Later incremental migrations implement standing authority, channel media, signed order receipts and Calendar dispatch. |
| `scripts/replay.py --keep` repeated | One persistent ten-turn case in the fictional Godavari Events tenant. The second seed recognized the existing case. |
| `scripts/check_advanced.py` | Local E5 and hosted pgvector retrieved Morampudi's reviewed brochure, including the six guest rooms. Checked missing date, explicit visit confirmation, opt-out, stale approval and the decorator comparison. |
| `scripts/policy_acceptance.py` | Policy changes invalidated unconfirmed quotes. A ₹4,27,500 offer passed the applicable floor when allowed. An expired hold routed a late payment to reconciliation. |
| `scripts/authority_acceptance.py` | Live QA tenant denied standing authorization by default. The owner enabled booking and expense permissions. Verified partner evidence, staff attribution, active hold and payment gates. The fixture identity and business transactions were cleaned up. |
| `scripts/ingress_acceptance.py`, `scripts/job_acceptance.py` | Signed offline WhatsApp message persisted before interpretation, and replay returned the same answer. A due SQL job completed once despite repeat execution. |
| `scripts/evaluate_language.py` | Four fresh PDF-domain phrasings, 15 of 15 checked fields matched, and 3 of 3 questions retrieved the reviewed source page in the top three. Inference latency on these four samples was 4.53 seconds p50 and 9.20 seconds nearest-rank p95. These samples do not establish the PDF's deployment-wide targets. |
| `scripts/provider_acceptance.py` | Three configured Groq routes visible and both Telegram bot identities authenticated. English synthetic speech preserved 500 guests. Telugu synthesis/transcription returned “మూరం” and lost the count. The customer must confirm or correct the transcript. Field-tested noisy or mixed speech quality remains open. |
| `scripts/restore_drill.py` | Private application schemas restored to an isolated pgvector container. Matched ten venue and ten venue-rate rows across the synthetic tenants. Auth credentials and Storage bytes were outside this drill. |
| `pnpm exec playwright test` | Three browser flows passed: 700-guest demo, reachable mobile login, and a signed-in approval/calendar flow with fixture Auth/API responses. Live end-user browser sign-in is a separate gate. |

The linked demo owner was authorized by the user. Both Telegram pollers are enabled for incoming private messages. The MCP check found zero delivered customer workflow replies in the current build. The earlier bot account setup evidence is not a customer conversation through this rebuilt application. WAHA and Calendar are disconnected and Razorpay is deferred. All sample supplier confirmations, payment signatures and Calendar event IDs created by tests are fixtures.

## Final acceptance · 5 December 2026

**14 of 14 check groups passed** in `scripts/acceptance.py --live`. The machine-readable record is [evals/acceptance.json](evals/acceptance.json). The full [section and agent map](docs/TRACEABILITY.md) covers all 23 PDF sections and ten implemented agent roles.

| Command or service | Final outcome |
|---|---|
| `uv run --frozen pytest -q` and `ruff check app tests` in backend | 27 tests passed. Ruff passed. Includes the local WAHA private-media routes and idempotent Calendar cancellation. |
| `scripts/check_security.py`, `scripts/api_acceptance.py` | Four role types, two tenants, denied direct CRUD, private Storage object visibility, positive and negative Realtime topic policies, invalid Auth token denial, planner/partner separation and all 13 desk modules. Positive desk API checks supplied a verified test subject. |
| `scripts/check_advanced.py`, `scripts/policy_acceptance.py`, `scripts/authority_acceptance.py` | Reviewed Telugu retrieval, confirmed visit, opt-out, stale quotes, owner query, policy revalidation, standing authorization and late-payment reconciliation. The signed test-order contract was exercised with an offline HTTP transport. Four supplier tasks were approved, accepted and completed. Open incident blocked close until owner resolution. Expense and realized contribution reconciled in the rolled-back QA transaction. |
| `scripts/ingress_acceptance.py`, `scripts/acceptance_db.py`, `scripts/job_acceptance.py` | Durable signed receipt and duplicate suppression, media confirmation, overlapping booking race with one winner, four vendor holds, payment and Calendar idempotency, incident and reporting, and a due job handled once. |
| `scripts/replay.py` and separately `scripts/replay.py --live` | Ten original turns passed with reviewed interpretations and with actual Groq inference. Live turns committed individually in the isolated QA tenant. The persistent Owner Desk demo is the separate, idempotently seeded printed case. See [live transcript](evals/live-trace.json). |
| `pnpm test`, `pnpm exec eslint .`, `pnpm build`, `pnpm exec playwright test` in frontend | Two Vitest tests, ESLint, the optimized Next.js/TypeScript build and all three browser flows passed. |
| Container quotation rendering, `scripts/restore_drill.py`, Bruno health collection | One-page bilingual [customer quotation](evals/GE-2027-001.pdf) includes the printed quote reference and ₹4,50,000 total. Internal cost and margin are absent. Private schema restore passed. Bruno's live health request and assertion passed. |
| Supabase MCP and local Compose | 34 hosted migration versions match the local migration inventory. All 51 business tables have RLS. Seven Storage buckets are private. The temporary staff and vendor fixtures were removed. Backend readiness, frontend HTTP 200, Celery ping, and both Telegram getMe calls succeeded. |

The full run exposed a 15-client limit on the retained Supabase session pool. Application and checkpoint traffic now use the verified transaction-pool port with independent small pools. A later host connectivity interruption briefly marked the local API unhealthy. Its readiness query and Docker health check both recovered. The local demo requires the computer, Docker and network connection to stay available.

### Interpretation of the result

- **PDF example.** 500 guests cost ₹3,50,000 and sell for ₹4,50,000. At 700 guests the original hall fails capacity, and ₹4,35,000 direct cost implies a ₹5,11,765 minimum whole-rupee price. Preserving catering and simplifying the mandapam gives ₹4,25,000 direct cost, ₹5,00,000 price and exactly 15% margin. ₹4,85,000 goes to a manager. Customer acceptance alone leaves the booking pending.
- **Live boundaries.** Database, pgvector, Groq, bot identities, and the synthetic Deepgram round trips were exercised. No completed original-owner sign-in, real user-token Storage upload/signed download, browser WebSocket reconnect, or new private conversation delivered by the rebuilt Telegram bots was observed. Role and browser fixtures cover those paths to the extent specified above.
- **Provider boundaries.** WhatsApp pairing and engine media support, Google Calendar OAuth/free-busy and remote event delivery, and Razorpay account/test-webhook delivery await authorization. No real payment or supplier reservation was created. Future scheduled vendor/customer notifications require verified recipients, consent and delivery evidence.
- **Quality and data boundaries.** The Telugu audio sample lost its guest count. The small held-out text and retrieval results do not establish noisy-audio accuracy, extraction accuracy in a population, commercial KPIs, or a pilot outcome. The larger suggested dataset, supplier rates, confirmations and external calendar of record require actual partners. The printed demo's operating-hour, buffer, hold-duration and advance assumptions are identified in the README.

## Telegram audit remediation · 5 December 2026

- Applied the 35th migration, `20261205030000_telegram_reply_recovery.sql`. Supabase MCP confirmed it in the hosted migration ledger. Legacy processed customer messages were classified without re-sending.
- `uv run --frozen pytest -q` passed 43 tests. Ruff passed. The former audit expected failures now pass as ordinary tests. Synthetic Telegram delivery checks cover accepted, rate-limited and uncertain outcomes.
- `scripts/telegram_remediation_acceptance.py` passed in a rolled-back hosted QA transaction. Findings checked include venue-only discovery, alternate dates, staying out of follow-up scheduling, normalizing ₹5 lakh, generating the ₹4,50,000 PDF-example quote, preserving package scope, and invalid, valid and repeated quote-bound confirmation.
- `scripts/replay.py --live` passed all ten PDF turns against live Groq and Supabase. Two earlier runs exposed lookup-induced service loss and a missing amount on acceptance. The final run retained all original 500-guest services, issued the ₹5,00,000 revised package at 700 guests, escalated ₹4,85,000, and ended at pending approval.
- `scripts/acceptance.py --live` passed all 15 groups on the final rerun, including Supabase security, booking concurrency, owner policy, adapter contracts and the three browser workflows. The post-fix Groq evidence check returned both approved Morampudi facts with a page citation.
- Compose rebuilt the API, worker and both pollers. API health passed and both running bots returned HTTP 200 from Telegram getMe. The authenticated Telegram Web tab became unavailable during post-fix checks. Successful PDF receipt inside Telegram remains open.
- Full issue mapping, changed files and remaining release gates are in [docs/telegram-audit/REMEDIATION.md](docs/telegram-audit/REMEDIATION.md).
