# DealPilot implementation and acceptance map

The section numbers and page ranges refer to the original implementation PDF. Python paths in the table start at `backend/app`. Acceptance commands run from the project root with the project Python interpreter. The source PDFs, including the printed widgets and diagrams, are retained alongside the implementation.

| Section | Implementation or presentation deliverable | Stored evidence and verification |
|---|---|---|
| 1 · pp. 3–5 | Original problem statement, abstract, objectives and comparison | Original PDFs and academic presentation guide. These pages describe project objectives. |
| 2 · pp. 5–6 | Planner-owned catalogue in `agents/catalogue.py` and policies in `workflows/owner.py` | businesses, memberships, pricing_policies, venues and vendors. Run `scripts/check_security.py` and `scripts/replay.py`. |
| 3 · p. 7 | Customer and owner Telegram handlers, authenticated Next.js desk, venue-manager and vendor portal in `partner.py` | Auth subjects map to active memberships or verified channel identities. `scripts/api_acceptance.py` exercises the desk and planner/partner boundary. |
| 4 · pp. 7–9 | LangGraph customer routing, operational routing and approval interrupts | agent_runs, tool_executions and PostgreSQL checkpoints. See the agent table below. |
| 5 · pp. 10–27 | Role contracts for enquiries through financial review | Qualification, vendor comparison and consent in `scripts/check_advanced.py`. Booking race, incident and BI in `scripts/acceptance_db.py`. Pricing and vendor selection use integer paise. |
| 6 · pp. 28–34 | Kadiyam family ten-turn transcript and private owner calculations | `evals/walkthrough.json`, `evals/replay-trace.json`, `evals/live-trace.json`. Reproduce with `scripts/replay.py` or `scripts/replay.py --live`. The persistent demo case ends before approval. |
| 7 · p. 35 | Observe, delegate and replan on the 700-guest correction | Compare requirement and quote versions before and after turns 5–6, including the infeasible floor. |
| 8 · pp. 36–38 | Thirteen dashboard modules, monthly business KPIs, financial views and permission controls | `frontend/src/app/page.tsx`, `workflows/owner.py`. API tests query the real database. Vitest and Playwright exercise the UI. The public sample chart uses the PDF's illustrative totals. |
| 9 · pp. 39–51 | Section 9.1 inventory, configured model routes, private auth/storage/updates, voice, bots, document generation, queue and deferred integrations | `backend/pyproject.toml`, `frontend/package.json`, both lockfiles and Compose. Provider outcomes in `evals/provider-checks.json`. Local webhook, Calendar and payment contracts in `backend/tests`. |
| 10 · pp. 52–55 | Conversation state, versioned structured requirements, commercial records, approved document retrieval, execution history and scoped business context | `rag/retriever.py`, `documents/review.py`, `scripts/index_demo.py` and `scripts/check_advanced.py`. The Telugu question retrieves a reviewed English source and page. Prices and availability come from SQL. |
| 11 · pp. 56–60 | Retained schema, append-only migrations, RLS, private schemas, interval exclusions and transactional reservations | `supabase/migrations`, `database.py`, `scripts/check_security.py`, `scripts/acceptance_db.py` and `scripts/restore_drill.py`. The hosted schema is independently inspectable through Supabase MCP. |
| 12 · pp. 61–66 | Durable checkpoints, customer serialization, bounded conditional routing, fresh evidence and resume after owner decision | `workflows/sales_graph.py`, `workflows/quotations.py`, `workflows/owner.py`. Replay duplicate updates, change policy, expire a hold and race two callers. |
| 13 · pp. 67–69 | Python backend, Next.js frontend, migrations, seeds, Bruno collection, reproducible locks, CI and startup guide | `README.md`, `compose.yaml`, `bruno/Health.bru`, `.github/workflows/ci.yml`. Run the frozen installs, build and acceptance runner. |
| 14 · pp. 69–70 | Eleven independently stored permission switches, seven enabled in the PDF default. Versioned quotes, margin and discount limits, owner approval, verified payments | `workflows/owner.py`, `workflows/booking.py`, `integrations/payments.py`. `scripts/policy_acceptance.py` checks the exact discount floor, changed policy, temporary hold, final approval and late payment. |
| 15 · pp. 70–72 | Foundation, workflows, interfaces and advanced capability sequence | `PROJECT_STATE.md` records the build and verification checkpoints. The PDF's six- and sixteen-week schedules are delivery estimates. |
| 16 · pp. 72–74 | Reviewed fictional planner, five halls and three example decorator bids | `data`, `scripts/seed.py`, `scripts/seed_vendor_quotes.py`. Repeat seeds, check two eligible halls and exclude the unavailable decorator. Larger data collection and actual onboarding require suppliers. |
| 17 · pp. 75–78 | Business rules, correction, race, tenant separation, browser, model and provider checks | `scripts/acceptance.py --live` and the verification ledger. Separate functional passes from speech accuracy, pilot targets and outstanding external gates. |
| 18 · pp. 78–80 | Three subscription tiers, example monthly revenue/cost/surplus and local pilot | `docs/ACADEMIC_PRESENTATION.md` reproduces the arithmetic. Actual pricing adoption and benefits require a pilot. |
| 19 · pp. 80–81 | Seven business propositions and differentiation | Original presentation pages and guide. No customer outcome claims are inferred from QA fixtures. |
| 20 · p. 81 | Future features and regional expansion | Original roadmap retained in the PDF and identified as future work in the guide. |
| 21 · pp. 82–85 | Seventeen viva answers and eight technology follow-ups | Original question-and-answer text and order in the PDF, referenced by the presentation guide. |
| 22 · pp. 85–86 | Fifteen academic MVP requirements and integration gates | Configuration and channels in sections 2–3, CRM/RAG in 5 and 10, optimization/replanning in 5–7, booking/approval in 11–14, desk/logs in 4 and 8. External gates appear in the acceptance ledger. |
| 23 · pp. 87–90 | Original presentation pitch, master specification and edition notes | Present the preserved originals alongside the live desk and the synthetic customer quote. |

## Ten agent roles

| Agent | Where the role executes | Observable outcome |
|---|---|---|
| Supervisor | `workflows/sales_graph.py`, `workflows/operations_graph.py` | Customer turn selects a bounded path. Tool history and checkpoints record execution. |
| Requirement & Lead Qualification | `agents/intake.py` and the requirements node | Telugu enquiry creates a lead, identifies missing services, asks for them and saves the correction as a new version. |
| Venue Matching | `agents/catalogue.py`, `rag/retriever.py` | Two eligible halls at 500. Morampudi is excluded at 700. Approved brochure facts are page-attributed. |
| Package & Profit Optimization | `business_logic/pricing_engine.py`, `workflows/quotations.py` | Calculates ₹3,50,000 / ₹4,50,000, identifies the infeasible ₹4,35,000-cost option and quotes ₹5,00,000 after simplification. |
| Booking & Scheduling | `workflows/booking.py`, `workflows/visits.py`, `workflows/changes.py` | Versioned customer acceptance, visit, expiry, buffered reservation, conflict and payment reconciliation. |
| Vendor Coordination | `agents/vendor.py`, `agents/supplier.py`, `procurement.py`, `partner.py` | Rejects the unavailable ₹32,000 decorator; compares ₹35,000 and ₹40,000 bids. Assignment and supplier acceptance have separate states. |
| Negotiation | Negotiation node and `workflows/owner.py` | ₹4,85,000 on ₹4,25,000 cost produces a manager request. The current quote remains ₹5,00,000. |
| Intelligent Follow-up | Follow-up node, `jobs/celery_app.py`, `jobs/followup_delivery.py`, `jobs/outbox.py` | Stores consent and due time, rechecks availability, cancels on opt-out and reconciles uncertain sends. Proactive Telegram sending is off in this deployment. |
| Event Operations & Replanning | `workflows/operations_graph.py`, `workflows/owner.py`, `workflows/finance.py` | Confirmed fixture booking creates four service tasks. Incident handling proposes replacement or escalation. Rain and delay reports originate with the planner. |
| Sales & Business Intelligence | `agents/intelligence.py`, `workflows/owner.py`, daily-review task | Private owner query selects scoped reports; SQL computes monthly KPIs and contribution. |

The February calendar on page 20 illustrates available, held and booked dates. Exact reservations use half-open PostgreSQL time ranges with setup and teardown buffers. Demo interval and payment assumptions are documented in the README. Real bookings require current supplier-confirmed rates, availability and agreed terms.
