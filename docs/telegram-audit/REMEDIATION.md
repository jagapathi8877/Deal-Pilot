# Telegram remediation ledger

Baseline `972eb77`. Reference sections include PDF §6 worked conversations, §12 persistence and approvals, §14 agent permissions and §17 acceptance. Existing acceptance evidence stays in PROJECT_STATE.md.

| Audit ID | Owning implementation and database boundary |
|---|---|
| TG-01, TG-02, TG-19, TG-21 | intake.py and sales_graph.py sanitize tenant catalogue geography, normalize explicit money, and store versioned requirements. Existing conversations and wedding_requirements. |
| TG-03 | sales_graph.py and catalogue.py use an explicit alternate-date action and retain it in the scoped inbound response. Existing venue_availability and inbound_events. |
| TG-04, TG-05, TG-07, TG-15 | telegram.py command parser, owner query and transport rendering. Existing action_requests stays canonical. |
| TG-06, TG-17 | ingress.py, delivery.py and celery_app.py own durable results, claim/retry and delivery telemetry. Incremental inbox migration. |
| TG-08, TG-09, TG-20 | sales_graph.py, quotations.py and quote_attachment.py handle scoped status, PDF and offer comparisons. |
| TG-10 | sales_graph.py with booking.py, quotations.py and scoped inbound results bind an explicit confirmation to a current quote. |
| TG-11 | voice_receipts.py, voice.py and telegram.py. Existing expiring voice receipts. Provider accuracy requires measured audio. |
| TG-12 | evidence.py and retriever.py validate evidence before publishing source-attributed facts. |
| TG-13 | observability.py and intake provider boundaries. Retention of customer records requires an approved retention policy. |
| TG-14 | telegram.py and Celery dispatch. Bounded work and transaction changes need isolated failure and ordering tests. |
| TG-16, TG-18 | Public Telegram metadata and optional landing page. Separate approval. |

## Files changed

| File | Purpose |
|---|---|
| `backend/app/agents/intake.py` | Normalize explicit INR amounts, preserve stated quote actions, reject ambiguous money, recognize alternate dates and opt-outs, and validate catalogue city/locality evidence. |
| `backend/app/agents/catalogue.py` | Retrieve current availability for an exact date or a bounded date window. Venue discovery can run before there is a package budget. |
| `backend/app/agents/evidence.py` | Require exact excerpts from approved source passages. Reject fabricated or invalid evidence before replying. |
| `backend/app/config.py` | Add a server-configurable Telegram speech language with the existing Telugu default. |
| `backend/app/integrations/messaging/telegram.py` | Separate owner and customer commands, validate inputs, return useful failures, and share safe text rendering and durable customer delivery. |
| `backend/app/integrations/messaging/delivery.py` | Claim customer workflow replies, distinguish known provider rejection from unknown delivery, and retry rate limits at most three times. |
| `backend/app/integrations/messaging/ingress.py` | Return an already-computed reply from durable storage on repeated processing. |
| `backend/app/integrations/messaging/render.py` | Split long messages on natural boundaries, accounting for UTF-16 and common Unicode clusters. |
| `backend/app/integrations/messaging/quote_attachment.py` | Give different messages for missing, expired and changed quotes. Keep PDF rendering outside SQL transactions. |
| `backend/app/integrations/voice.py` | Return a controlled fallback for missing or malformed speech provider results. |
| `backend/app/jobs/celery_app.py` | Recover Telegram replies using the same claim and error path as the poller. |
| `backend/app/observability.py` | Redact additional contact and connection patterns before logging and before the applicable model calls. |
| `backend/app/workflows/owner.py` | Query pending, unexpired owner decisions separately from the complete Owner Desk history. |
| `backend/app/workflows/sales_graph.py` | Preserve package scope in lookups, retain alternate-date context, distinguish visit/wedding status, present the right offer comparison and require a version-bound Telegram booking confirmation. |
| `backend/tests/test_telegram_remediation.py` | Move the audit fixtures into regular CI and add business, formatting, evidence and synthetic transport regressions. |
| `scripts/acceptance.py` | Include the Telegram workflow SQL check in hosted acceptance. |
| `scripts/telegram_remediation_acceptance.py` | Verify alternate dates, package scope, corrected quote, invalid and repeated confirmation in the rollback-only QA workflow. |
| `supabase/migrations/20261205030000_telegram_reply_recovery.sql` | Persist reply attempts and retry times. Reconcile abandoned sends conservatively. Existing processed Telegram receipts are classified without resending. |
| `docs/telegram-audit/CODEX_REMEDIATION_REPORT.md` | Preserve audit findings and point the original tests at the maintained suite. |
| `docs/telegram-audit/REMEDIATION.md` and `PROJECT_STATE.md` | Record changes and verification boundaries. |
| `evals/acceptance.json`, `evals/replay-trace.json`, `evals/live-trace.json` | Generated acceptance and conversation evidence, when the corresponding checks finish. |

## Open verification and design items

- TG-06 covers recovery of customer workflow text replies. Direct command output, voice prompts, owner replies and PDF attachments have controlled error handling and do not have the same durable retry protocol. An ambiguous provider send is retained as uncertain instead of triggering a duplicate send.
- TG-11 has typed fallback and a server-configurable language. Live noisy Telugu, mixed speech and post-fix Telegram voice delivery still require a controlled sample. The prior Telugu sample lost its guest count.
- TG-12 returns exact excerpts in the source language. Relevance and conflicts still require evaluation with a larger review set. Monetary and availability authorization stay in SQL.
- TG-13 improves redaction for key model calls and diagnostic output. The owner still needs to approve a retention policy for existing message and audit data.
- TG-14 needs an isolated load and ordering test and a measured database/worker capacity plan. Inference still runs in the current work transaction. TG-17 adds coarse send outcome and error timing with durable states. Full request-to-delivery latency tracing is still open.
- TG-16 and TG-18 require separate approval. Bot profile metadata, public publishing, and the disconnected WhatsApp, Calendar and deferred Razorpay settings stayed as configured.

## Verified outcomes

| Evidence | Observed result |
|---|---|
| Final `uv run --frozen pytest -q` and Ruff | 43 tests passed. Ruff passed. The original strict expected failures are normal regression cases. |
| `scripts/acceptance.py --live` | 15 of 15 groups passed on the final rerun. Includes tenant access, booking concurrency, adapter fixtures, the new Telegram QA flow, and the frontend checks. |
| `scripts/telegram_remediation_acceptance.py` | Hosted QA verified the 500-guest package at ₹4,50,000, date-window results, required explicit Telegram confirmation and one pending booking on replay. |
| `scripts/replay.py --live` | Ten of ten PDF turns passed on live Groq and Supabase. Final quote at 700 guests was ₹5,00,000. ₹4,85,000 escalated and booking stayed pending. |
| Approved Morampudi brochure, live Groq response | Both guest-room and outside-catering facts returned as verified excerpts citing page 1. The document was retrieved from the demo catalogue with approved knowledge. |
| Rebuilt Compose services | Healthy database-backed readiness endpoint. Customer and owner bot identities authenticated from inside their running containers. |
| Post-fix Telegram Web | The authenticated chat tab could not be restored by the browser connector. Successful quote PDF delivery and protected owner actions need an authenticated Telegram smoke run. |
