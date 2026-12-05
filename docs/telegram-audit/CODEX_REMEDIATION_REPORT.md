# DealPilot Telegram audit and Codex remediation specification

**Audit date** 5 December 2026, IST

**Baseline** Git `972eb77`, the running local Compose deployment, and the Godavari Events fictional catalogue from the implementation PDF.

**Scope** Customer bot, allowlisted owner bot, Telegram public preview, adjacent local Owner Desk, backend routing and business rules, provider adapters, SQL policies, deployment and tests.

## A. Executive summary

The Telegram transport is working. Both bots replied from the logged-in Telegram Web account. The owner retrieved two pending demonstration decisions. The customer received a factually correct, cited answer about Morampudi's six guest rooms and outside catering.

The customer quoting path failed twice for the 500-guest PDF example. For the first request, Groq put “Andhra” in the geographic filter after reading “Andhra vegetarian catering.” For the second, it saved ₹50,000 for “₹5 lakh” and classified an explicit request for a quotation as a requirements update. Hosted Supabase records corroborate both interpretations. A request for available dates kept the old date, then “Yes check” was routed into follow-up scheduling. Fix these before promoting the bot. Historical workflow replay evidence establishes that the intended prices can be computed, while the live chat shows they can be unreachable with natural phrasing.

Availability claims need further calibration. A current catalogue query or a lack of matching rows cannot establish real supplier availability. The production-readiness judgment is **hold public promotion pending P1 corrections and regression**. No confirmed P0 compromise was observed in the authorized review. The audit did not measure real booking conversion or assess the host under load.

### Scope and evidence limits

- Live writes were ordinary messages sent to the user's two demo bots. Approval execution, payment, reservations, load tests, live provider outages, credentials changes and deployments were outside this audit. No application source or bot settings were changed.
- The authenticated owner session was available. A separate Telegram identity and second isolated customer chat were not available for controlled cross-user testing. Synthetic offline fixtures cover selected negative cases.
- Previous chat history predates the current handler. Only the stated 5 December observations are used as evidence for the current build. Personal messages and identifiers were omitted from this report.
- Both `getMe` calls identified the intended bots. Local API and poller processes were running. The audit does not infer service uptime from a point-in-time snapshot.
- Evidence lines refer to the audited commit. Test fixtures live beside this report.

## B. Feature inventory

| Feature | Where it runs | Audit result |
|---|---|---|
| Customer identity and profile | Telegram and Bot API | Verified public handle, display name, blank description/About, zero profile photos, empty default commands and default commands menu. |
| Private owner identity | Telegram and Bot API | Verified name, blank description/About, zero photos, empty default commands and default commands menu. Verified allowlisted welcome and pending decisions. |
| Customer welcome / help | `telegram.py` and intake | Exact `/start` passed. `/help` fell through to the AI. `/start demo` missed onboarding. |
| Locale and intake | `agents/intake.py`, `workflows/sales_graph.py` | English missing-city/budget prompts observed. Live extraction defects confirmed. Historical Telugu and mixed-text cases in `evals/heldout.json`. Locale continuity across chat remains unverified. |
| Venue search and changes | Sales graph, `agents/catalogue.py` | Unavailable-date query returned a conservative rejection. Alternate-date path and example venue matching failed in live Telegram. |
| Pricing and package | Catalogue, pricing engine and quotation workflow | Historical deterministic calculation evidence and refreshed local suite. Live quote response failed twice before package computation. |
| Quote document | `quote_attachment.py`, Jinja2/WeasyPrint | Live no-current-quote branch passed. Successful Telegram attachment blocked by failed quote. Bilingual rendering covered locally. |
| Negotiation | Sales graph and owner approval graph | Existing price-floor and historical ₹4.85 lakh escalation evidence. Live counteroffer and owner mutation were not run. |
| Visit offer and confirmation | `workflows/visits.py` | Historical graph and SQL evidence. Live booking-side effects were outside the audit. |
| Booking acceptance, payment, scheduling | `booking.py`, `payments.py`, Calendar dispatcher | Prior concurrency and offline signed-payment evidence. Live confirmations and external sync outside scope. |
| Brochure retrieval | `rag/retriever.py`, `agents/evidence.py` | Live English answer matched approved Morampudi brochure and cited page 1. |
| Follow-up and opt-out | Sales graph, Celery, follow-up outbox | Live accidental follow-up routing confirmed. Existing consent and job evidence. Proactive delivery disabled by configuration. |
| Event status, assignment, incident and reporting | Sales graph, owner report, operations graph, Owner Desk | Source reviewed. Prior fixture covered coordination and BI. Current audit did not run a confirmed event through Telegram. |
| Customer voice | FFmpeg, Deepgram, voice receipts | Unknown / expired confirmation replied safely. Recorded synthetic Telugu sample previously lost guest count. Actual Telegram voice capture and successful confirmation unverified. |
| Owner voice and TTS | Telegram receiver and voice provider | Source-reviewed guard against spoken slash commands. Provider and fidelity acceptance remains open. |
| Thin owner console | `/start`, `/approvals`, `/approve`, `/reject`, natural-language reports | First two passed. Missing arguments produced generic failure. Approval execution deliberately not performed. |
| Keyboards, callback buttons and back navigation | Telegram receiver | No inline or reply keyboard or callback router in current handler. Telegram attachment and voice buttons belong to the client. Use of slash commands and free text is the current interaction model. |
| Telegram file/image intake | Registered message filter | Receiver accepts text and voice. It does not support Telegram photo, document, sticker or location handling. WAHA media code is a separate adapter. |
| Associated web presence | t.me preview, localhost Owner Desk | Telegram preview verified by HTTP, and Owner Desk returned 200 on loopback. No associated public website or social profile verified through the focused exact-name search or repo configuration. |

## C. Issue register and implementation mapping

**Status labels** Live = observed Telegram behavior and, where noted, hosted DB evidence. Code = established by reading the implementation. Risk = failure mode supported by a source gap, without a harmful live test. Enhancement = optional product work. Offline input examples here are ordinary business fixtures. Security cases describe the expected boundary and defensive assertions.

| ID | Severity / status | Reproduction, actual and expected | Cause, impact and Codex implementation | Regression |
|---|---|---|---|---|
| TG-01 | P1 · Live · AI/venue | Request a 14 February 2027 Rajahmundry AC wedding quote for 500, budget ₹5 lakh, including “Andhra vegetarian catering.” Actual says no approved hall. PDF uses Morampudi/Bommuru for that demo date. | Supabase `agent_runs` saved `areas=["Andhra"]`. `intake.interpret` does not require locality evidence, and `catalogue.venues` treats persisted areas as hard filters. Accept areas only from explicit geographic phrases normalized against the tenant catalogue. Preserve older preferences unless corrected. Give a clarification for unknown explicitly requested locality. Support clearing a preference with an explicit field operation. | T04, R01 |
| TG-02 | P1 · Live · Money/intent | Repeat with “Correction: 14 February 2027 in Rajahmundry, only Morampudi or Bommuru, 500 guests, maximum ₹5 lakh. We need an AC hall, catering, decoration and photography. Give me the complete package price.” Actual no hall. A valid interpretation is 50,000,000 paise and quote intent. | Hosted records showed 5,000,000 paise and `requirements`. `validate_commercial_language` bypasses initial/corrected budgets unless other quote conditions hold. Parse clear INR/lakh/lac/lakhs and Telugu quantities using Decimal, compare against model output, ask about conflicts or multiple amounts. Separate requested action from the field patch. Keep a versioned clarification record for disputed money and prevent downstream use until corrected. | T05, R02 |
| TG-03 | P1 · Live · Context | After January 20 returns no venue, ask “show all the avaialble dates of wedding halls in rajahmundry,” then “Yes check.” Actual repeats same no-hall result then asks when to contact. Expected a scoped date search or a focused date-window question. | Hosted turns show `venues` and `followup`. `Interpretation` lacks a date-window action. `followup` asks for a time even when reply affirms alternate dates. Add a pending action enum plus explicit window or one clarifying question. Query bounded dates with latest tenant availability and capacity. Require explicit follow-up intent and time before consent mutation. | T06–T07, R03 |
| TG-04 | P2 · Live/offline · Commands | Send `/help` or `/start demo`. Actual goes to inference and yields generic openers. Expected help or welcome plus validated payload. | `telegram.dispatch` and `owner_reply` use exact string matching. Adopt explicit CommandHandlers or an equivalent parser with entity-based normalization, arguments, optional bot suffix and separate account command map. Reject unknown commands before inference. Publish menus after regression. | T02, T08, R04 |
| TG-05 | P2 · Live · Owner UX | Send bare `/approve`. Actual “We could not verify that request. Please retry or contact the planner.” Owner's `/approvals` rendered two opaque rows. Expected usage and actionable current decisions. | Bare command falls into `intelligence.review`. Validate UUID/reference before SQL or inference. Filter pending and unexpired rows in dedicated query, page results, show kind, price, version and expiry, and keep partner reference required for bookings. Send localized decision outcome with next step. | T12–T13, R05 |
| TG-06 | P1 · Code · Reliability | Offline fixture marks a message processed, then simulates a known pre-send failure or interrupted reply. Expected a recoverable pending reply or a visible uncertain state. | `ingress.process` atomically stores result and marks inbox processed. `overdue_messages` only scans pending inbox records. Poller crashes between commit and claim can strand replies. Direct sender leaves transport at sending on exceptions. Consolidate reply claims using durable provider/account/update keys, classify RetryAfter vs forbidden vs unknown network acceptance, schedule bounded retries for known failures, expose uncertain deliveries for reconciliation and preserve deterministic business results. Include starts/PDF/voice controls in the chosen dedup model. | R06 |
| TG-07 | P2 · Code/offline · Formatting | Render an approval/report fixture beyond one message with a final action line. Actual `[:4000]` discards the tail. Expected all content in valid chunks. | `telegram.start.receive` slices output and repeats the PDF demo heading on most text but omits it on direct PDF/fallback paths. Introduce shared localized rendering, section splitting on safe boundaries and page indicators. Keep Telegram limits, message ordering and link previews explicit. Format with plain text or escaped entities, and preserve Telugu graphemes. | R07 |
| TG-08 | P2 · Code · Status accuracy | Synthetic customer has a confirmed visit and a wedding in another state. Ask for wedding arrangements. Expected purpose-specific latest state. | `sales_graph.operations` selects latest booking without a purpose predicate. Route explicit visit vs wedding queries. Filter by purpose and relevant quote, and only show established status and next requirement. | R08 |
| TG-09 | P2 · Code · Quote PDF | Try to download a saved still-valid quote after the same customer's resources become held. Expected an accurate protected document or precise unavailable reason. | `quote_attachment.attachment` uses `fresh` including the day-wide availability predicate. Hold states and supersession need individual semantics. Permit scoped historical viewing or a current held copy with status/date, while continuing to block accepting stale terms. Distinguish “no quote,” “expired,” “replaced,” and “delivery temporarily unavailable.” Catch renderer/DB/provider errors consistently and preserve the existing separation of PDF render from its SQL transaction. | T03, R09 |
| TG-10 | P1 · Risk · Commercial confirmation | Exercise ordinary affirmative, ambiguous and negative phrasing against fake booking tools. Expected only explicit current-quote acceptance grants authorization. | `booking` dispatch relies on inference and same numeric amount, with no independently bound confirmation of commercial intent. Add a short-lived scoped confirmation carrying quote ID/version, amount and purpose. Bind execution to the customer and revalidate under lock. Use the same pattern for human decisions where appropriate. No unintended live acceptance was tested. | R10 |
| TG-11 | P1 · Provider evidence + code · Voice | Existing synthetic Telugu round trip returned “మూరం” for a sentence containing 500 guests. Unknown ID replied correctly in Telegram. Expected accurate transcription or typed correction. | Telegram calls `transcript` with default Telugu and no explicit language selection. Add per-chat language or deliberate provider-tested route, keep number/date confirmation, show typed fallback for short/empty/low-confidence responses and retire staged transcription when superseded. Use provider settings only after a measured Telugu, Indian English and mixed-language test. Ensure voice command staging and transport are under the same error wrapper. | T14–T15, R11 |
| TG-12 | P2 · Risk · Grounding | Offline answer evaluator gives valid source index paired with a semantically unsupported claim. Expected claim-level corroboration or abstention. | `agents/evidence.grounded` validates index bounds only. Keep catalogue/booking/pricing answers deterministic. For brochure answers return localized fact fields or claim-level spans and exact supporting quotations checked against retrieved approved text, with abstention on contradiction or missing evidence. No unsupported brochure fact was observed in the live sample. | T09, R12 |
| TG-13 | P1 · Risk · Privacy and operations | Inspect storage and redaction with fictitious contact fields. Expected documented retention, predictable PII flow and safe logs. | `message_inbox.body` and `agent_runs.utterance` persist message text. Prior chat contained volunteered contact information. Voice expiry cleanup exists but the review found no equivalent configured text-retention job. No actual unauthorized leak was found. Define retention with owner, separate required CRM fields from message bodies, omit unnecessary PII from model context and logs, and record retention jobs and deletion results. Redact structured errors as well as URLs and numbers. Review audit trace access by role. | R13 |
| TG-14 | P1 · Risk · Capacity/abuse | Inject slow provider calls into local handler tests and run two isolated chats. Expected bounded per-chat work and usable response for other users. | Default PTB polling processes updates sequentially within each account, and sales holds a customer SQL transaction during inference. No user-level work/rate quota was located. Add per-customer ordered work with bounded concurrency, tenant budgets, provider backoff, timely acknowledgments and queue-age instrumentation. Prefer short read, inference and locked revalidation phases. Confirm separate account pollers and duplicate delivery before scaling. | R14 |
| TG-15 | P2 · Code · Input boundaries | Local fixtures include whitespace, unsupported media, long/special characters and invalid command args. Expected explicit, localized help with no model or storage for rejected input. | Empty text is skipped, whitespace can reach inbox, other media are silently excluded, and `store` gates size before classifying. Set clear policies by media class, trim for validation, preserve meaningful Unicode, distinguish fields and commands before inference. Do not promise Telegram photo/PDF input until supported. | R15 |
| TG-16 | P2 · Live · Discoverability | Inspect default profiles and open public preview. Actual displays DealPilot and generic contact copy, no details, menu or avatar. Expected the public profile describes intended synthetic service, locality and supported actions. | Telegram metadata is unset. Apply the copy in F after verified command release. Configure the owner surface as private-purpose only and keep it out of public promotion. Verify localized metadata and no unsupported claims. | T01, T11, R16 |
| TG-17 | P3 · Code · Telemetry | Compare bot-level trace data to timestamps. Existing tool traces omit clear inbound-to-delivery milestones and transport error classes for every path. | Propagate a correlation ID across enqueue, inference, business commit and Telegram acknowledgment. Emit coarse durations and failure class, excluding message content, recipient identity, credentials and commercial details. Track queue, network, fallback and skipped/unknown delivery separately. | R17 |
| TG-18 | P4 · Enhancement · Website | Local Owner Desk has title and description. Robots and sitemap 404 on localhost. No public landing page verified. | Treat as optional public content work. Keep private Owner Desk outside indexing. If approved, publish separate public content and add only public URLs to the sitemap. This is not a defect in a localhost demo. | T17, R18 |
| TG-19 | P2 · Live · Language and locality UX | “Go with any city” yielded “Please specify a city (e.g., Rajahmundry, Morampudi, or Bommuru)…” Expected service city scope and locality options. | Model-supplied clarification in `sales_graph.clarify` bypasses catalogue vocabulary. Replace commercial/location clarifications with server templates. Keep language preference or offer a switch, since several deterministic replies are English-only. | T16, R19 |
| TG-20 | P2 · Code · Negotiation semantics | Offline test equal offer vs current price; expected “matches” and explicit next action. Check intentional discounted offer without negating terms. | `negotiation` uses `>=` and always says current price is lower. Split equality from higher, and bind offers to actual quote ID/version. Avoid substring-only affirmative interpretation. | R20 |
| TG-21 | P2 · Code · Venue qualification | Ask for eligible halls with a city, date and headcount on a fresh chat, leaving package services unspecified. Expected venue exploration or a single venue-specific question. | `after_requirements` exits on any `intake.missing` field, requiring a package budget and services for a venue-only intent. Introduce intent-specific predicates and caps. An unpriced venue inquiry can list matching authorized options, subject to confirmed availability. Package quotes still require commercial inputs. | R21 |

## D. Exact message corrections

These proposals are conditional on the stated functional changes. The ₹4,50,000 example is suitable only when the current fictional inventory and margin checks support that result.

| ID | Before | After | Reason |
|---|---|---|---|
| TG-01/02 | “No approved hall meets the current date, capacity and preferences. May we check another date or area?” | “I found two demo options for 14 February 2027 and 500 guests: Morampudi and Bommuru. The Morampudi package is ₹4,50,000. Final availability requires partner confirmation. Use /quotation for the PDF.” | Show the answer after normalizing fields and verifying the package. If a field is ambiguous, ask only about that field. |
| TG-03 | “When would you like us to contact you?” | “Which dates should I check near Rajahmundry? For example, 1–28 February 2027.” | An affirmative answer to alternate-date search does not imply messaging consent. |
| TG-04 | “How can I help you with your wedding planning?” | “Send your wedding date, preferred area and guest count to check venues. Add your budget and services for a package. Use /quotation for your latest PDF or /help to see these options again.” | Provide deterministic help with actual actions. |
| TG-05 | “We could not verify that request. Please retry or contact the planner.” | “Use /approve ACTION_ID PARTNER_REFERENCE for a booking. Use /approvals to find the current request.” | Give syntax and a direct path back. Tailor discount syntax to its policy. |
| TG-07 | “Godavari Events · PDF demo” on repeated turns | “Godavari Events demo” in the welcome and “2 of 3” on paginated results | Preserve context and reduce repeated chrome. |
| TG-08 | “Your latest reservation is pending approval. We will share verified arrangement updates.” | “Wedding booking pending owner approval. The hall is awaiting final confirmation.” | State the correct purpose and real blockers only. |
| TG-09 | “Please request a current quotation first.” | “I couldn’t find an active quote for this chat. Ask for a package price and I’ll check your wedding details.” | Give a next step. Use a separate message when a quote expired or was replaced. |
| TG-11 | “That voice confirmation has expired or was already processed.” | “This transcription is no longer active. Resend the voice note or type the corrected details.” | No ambiguity about what the user can do next. |
| TG-19 | “Please specify a city (e.g., Rajahmundry, Morampudi, or Bommuru) so we can check venue availability.” | “This demo checks venues in and around Rajahmundry. Should I search all partner areas there?” | Do not present localities as independent cities. |
| TG-20 | “Your current quotation is already lower than that amount.” | “That matches your current quotation. Would you like to review the package before accepting?” | Equality is not a lower price. |

## E. AI reliability specification

Use a two-part interpretation result consisting of the user action and source-backed field edits. Preserve the original evidence span and normalized amount/date, then validate it with deterministic money and catalogue rules. Use role-bound typed action tools only after commercial validation. Persist pending question and state transitions explicitly. Prefer focused clarifications over free-form model-generated commercial explanations.

Proposed instruction for the extraction model:

> Extract only requirements supported by the current message and its explicitly referenced answer. Return action separately from field edits. Treat service styles as service descriptions. Geography requires a location phrase or an explicit previously selected area. Give the exact text span for changed dates, guest counts, place names and amounts. A reply to a pending date search is about dates. Only explicit intent to receive a later message can start follow-up scheduling. Quoting, correcting and accepting are distinct actions.

**Server-side checks** Parse unambiguous currency before applying it. Normalize no-preference and corrections explicitly. Bind versioned confirmation to an allowlisted action. Keep SQL the sole commercial source for eligibility, price, approvals, payment and availability. Use reviewed brochure evidence for descriptive facts. Require a verifiable source per claim. Ensure undecidable or ambiguous model output yields a clarification with no transactional action.

## F. Discoverability and website plan

### Telegram

| Field | Current customer | Current owner | Proposed customer |
|---|---|---|---|
| Name | DealPilot | DealPilot Owner | DealPilot Wedding Assistant |
| Username | @dealpilot8877_bot | @DealPilotOwner8877_bot | Keep existing URL continuity. A more descriptive alias is optional and subject to availability and Telegram rules. |
| Description | Empty | Empty | “Explore wedding venues and package estimates in the Rajahmundry area. Check demo options for AC function halls, catering, decoration and photography. Telugu and English text. This fictional demo does not confirm real bookings.” |
| About | Empty | Empty | “Rajahmundry wedding venue and package demo. Telugu and English.” |
| Avatar | No uploaded photos reported | No uploaded photos reported | Use an approved monogram or brand mark with a legible small crop. |
| Default commands | Empty | Empty | `/start`, `/help`, `/quotation` once their behavior is verified. Owner commands use private-user scope where supported. |
| Public preview and deep link | Generic Telegram title and “You can contact…” | Owner discoverability intentionally limited | Link the existing customer handle from approved copy. Add payload-based entry only after deterministic handling, normal onboarding fallback and anonymous source attribution are tested. |

Keyword themes are Rajahmundry wedding venues, wedding package estimates, AC function halls, Telugu wedding planning and Godavari Events demo. Use natural phrasing in metadata and public copy. These changes improve clarity and recall. They provide no ranking guarantee. [Customer public preview](https://t.me/dealpilot8877_bot) · [Telegram bot features](https://core.telegram.org/bots/features)

### Associated website

Local home returns HTTP 200 with “Owner Desk · DealPilot AI” and a description for the command centre. Robots and sitemap each return 404. No Open Graph preview fields in the checked response, no verified public domain, and no measured public Lighthouse, backlink, indexing, conversion or accessibility population results. Existing mobile Playwright acceptance covers login reachability only.

If a public site is commissioned, use a purpose-built public page with a canonical HTTPS URL, distinct title and description, one main heading, demo disclaimer, Telegram CTA and practical FAQ. Example title “Rajahmundry Wedding Venue & Package Demo | DealPilot.” Suggested description “Explore fictional Rajahmundry wedding venues and package estimates in Telugu or English with the DealPilot Telegram assistant.” Add public-only sitemap and correct robots directives, Open Graph copy, keyboard and screen reader checks, accessible media and broken-link checks. Use truthful structured data where applicable. Keep owner routes authenticated and exclude them from public page discovery. Verify the metadata against the actual deployment only after a public URL exists.

## G. Architecture and defensive controls

Key source entry points include [Telegram polling and callback](../../backend/app/integrations/messaging/telegram.py#L66), [intake model and normalization](../../backend/app/agents/intake.py#L50), [commercial graph](../../backend/app/workflows/sales_graph.py#L32), [catalogue filters](../../backend/app/agents/catalogue.py#L7), [durable ingress](../../backend/app/integrations/messaging/ingress.py), [outbox recovery](../../backend/app/jobs/celery_app.py#L128), [quote freshness](../../backend/app/workflows/quotations.py#L16) and [grounded answers](../../backend/app/agents/evidence.py). Telegram limits, entities and link previews are defined by the [Bot API sendMessage reference](https://core.telegram.org/bots/api#sendmessage).

| Layer reviewed | Existing shape and remediation target |
|---|---|
| Entrypoint / transport | Compose runs separate PTB polling processes. Keep that isolation. Pull nested callback orchestration into testable transport functions with explicit command routing and one text/document response renderer. |
| Model gateway | Pydantic shape validation, Groq routes, in-code prompts and bounded generation. Add semantic evidence checks, localized templates, clear transactional boundaries, model error classes and bounded retry. |
| State and SQL | Psycopg transactions, tenant scope, advisory locks, checkpoint PostgreSQL and durable inbox. Keep tenancy and database exclusions intact. Move external inference away from held transactions, then revalidate snapshot/version before writes. Keep per-conversation state keyed to the intended enquiry. |
| Jobs and providers | Celery Beat, due jobs and prior test-adapter evidence. Consolidate direct Telegram replies and recovery under a single delivery contract with idempotence, explicit terminal failures and uncertain-send reconciliation. Track stale consent before scheduling outbound contact. |
| Files and data | Voice envelope, bounded FFmpeg conversion, temporary cleanup, scoped private Storage and quotation rendering. Use sensitive-free fixtures for log tests. Review bytes, processing time, decoder failure and current secret rotation procedures defensively. |
| Private authorization | Owner has sender gate plus verified chat membership. Prior DB policy tests cover tenant separation. Keep decisions tied to current role, tenant and version. Add local negative tests and an authorized second-account regression. Publish no IDs, payloads or production access details. |
| Config/dependencies | Locked Python and frontend dependency trees, separate provider switches and Compose. No version-wide dependency vulnerability scan or proof of unused dependency packages was completed. Inventory imports and executable paths, then check any removal against both adapters and CI. Verify backup/restore gates separately. |

The current logger redacts selected Telegram URLs, token phrases, PostgreSQL URLs and some telephone formats. That coverage is not a guarantee of complete redaction. No secrets were copied into the report. Exact infrastructure abuse methods and live availability stress tests are outside the audit. Fix queue and privacy issues using offline failure simulation and controlled review of defensive behavior.

## H. Roadmap and quality gates

| Stage | Work | Release gate |
|---|---|---|
| 1 · Critical business and safety fixes | TG-01–03, TG-06, TG-10 and TG-13. | Exact live demo on separate synthetic chat, explicit confirmation and recoverable replies. No additional privacy exposure. |
| 2 · Functional fixes | TG-04, TG-05, TG-08, TG-09, TG-15 and TG-20. | Commands route deterministically. Correct status, quote and fallback behavior. |
| 3 · AI quality | TG-11, TG-12 and TG-19. | Held-out English, Telugu and mixed text with grounded answers and separate speech quality measurements. |
| 4 · Formatting and UX | TG-07 and message table. | Desktop/mobile review of all reply classes and long Unicode output. |
| 5 · Discoverability | TG-16, optional TG-18. | Verified metadata, menu and deep link. Public page and indexing checks only when approved. |
| 6 · Performance and architecture | TG-14, TG-17. | Queue and latency traces with controlled concurrency, timeout and delivery cases. |
| 7 · Regression | Run all tests, repeat read-only provider discovery and synthetic Telegram suite, verify private access. | No open P0/P1 release defects. Evidence for fixes and explicit records for every blocked verification. |

### Metrics

| Metric | Definition and result | Limit / target |
|---|---|---|
| Selected live functional cases | **5/11 pass**. Passed T03, T09, T12, T14 and T18. Failed T02, T04–T08. | Purposive sample enriched for failure. Target 11/11 for the same cases after remediation. T13 and T16 are additional failure observations outside this sample. |
| Existing backend suite | 27 passed out of 27 collected in the audit rerun. | Business and adapter tests do not measure Telegram UX. Keep green and add handler, state and semantic checks. |
| Example quote success | Zero correct quote outcomes across two live attempts. | Same authenticated chat. Add independent sessions and paraphrases. Target both pass and verify an attached PDF. |
| Brochure answer correctness | Two checked atomic facts, six rooms and outside catering permitted. Both correct with cited page, one answer. | No global hallucination rate. Build a held-out matrix with unanswerable cases and require zero fabricated pricing/status facts there. |
| Recorded live latency | Eleven Telegram timestamp pairs, with second precision. **Median 6 s, nearest-rank p95 43 s**. Sample shown below. | Small purposive sample without concurrent load. Instrument separate command, inference and document stages. Initial demonstration targets are under 3 s p95 on immediate commands and under 15 s p95 on ordinary business text. |
| Held-out extraction / retrieval | Prior workspace report `evals/heldout.json` checked 15/15 fields across four phrasings and 3/3 top-three matching source pages. | Historical fixture evidence. The audit uncovered new failures. Add at least one golden test per discovered ambiguity. |
| Metadata completeness | Customer description, About, published default command list and photo all unset, **0/4**. Owner also 0/4. | Set and verify customer 4/4. Owner scope has its own private-purpose target. |
| Formatting and UX | Manual defects in sampled response classes, availability flow and owner reporting. | No meaningful population rate or completion analytics. Measure scripted task success on complete supported paths. |
| Reliability, security, code quality | No measured long-term error rate, production resource usage, duplicated-code percentage or coverage percentage. No P0 compromise observed. | Instrument error rates, use explicit per-surface test coverage, privacy regression and responsible review under approved access. |

### Test matrix and regression checklist

| ID | Feature and input | Expected | Actual / status and evidence | Issue |
|---|---|---|---|---|
| T01 | Read customer default Bot API metadata and preview | Discoverable branded profile | Blank description/About, empty list, zero photos, valid preview. Fail metadata. | TG-16 |
| T02 | `/help` at 13:02:53 | Help and commands | 13:03:02 generic wedding question. Fail. | TG-04 |
| T03 | `/quotation` at 13:02:52 without a fresh quote | Helpful recovery | 13:02:56 “Please request a current quotation first.” Pass for safe refusal. | TG-09 |
| T04 | English PDF quote with Andhra catering at 13:03:02 | Eligible venue and price | 13:03:10 no hall, SQL saw Andhra area. Fail. | TG-01 |
| T05 | Corrected geography and “maximum ₹5 lakh” at 13:03:21 | Quote on ₹5 lakh maximum | 13:03:28 no hall. Saved 5,000,000 paise with requirements intent. Fail. | TG-02 |
| T06 | Alternate dates with a misspelling at 12:55 | Date window search or prompt | 12:55:59 same-date rejection. Fail. | TG-03 |
| T07 | “Yes check” at 12:56:05 | Continue alternate date task | 12:56:11 asks when to contact. Fail. | TG-03 |
| T08 | `/start demo` at 13:03:34 | Welcome with validated start payload | 13:03:41 generic wedding details prompt. Fail. | TG-04 |
| T09 | Brochure rooms and catering at 13:03:56 | Six rooms, outside catering permitted and citation | 13:04:39 delivered both facts and page 1 citation. Pass. | TG-12 |
| T10 | Exact customer `/start` | Welcome | 13:02:51 to 13:02:53. Pass. | TG-04 |
| T11 | Read owner defaults | Identity and private-purpose profile | Verified identity, blank metadata and empty commands. Enhancement opportunity. | TG-16 |
| T12 | Authorized `/approvals` at 13:03:34 | Read-only pending list | 13:03:37 two rows. Pass with presentation issue. | TG-05 |
| T13 | Owner `/approve` at 13:03:41 | Usage hint, no decision | 13:03:46 generic failure, no approval command reached. Fail. | TG-05 |
| T14 | `/confirmvoice 0` at 13:05:08 | Safe expired/unknown reply | 13:05:13 expired-or-processed response. Pass. | TG-11 |
| T15 | Valid live voice, photo, document, real attachment, outage and authorized second account | Safe, context-specific result | Blocked or deliberately unexecuted in live audit. Previous synthetic Telugu audio lost count. | TG-09, TG-11, TG-14, TG-15 |
| T16 | “Go with any city” | Supported service area prompt | Named Rajahmundry and its localities as city examples. Fail. | TG-19 |
| T17 | Public Telegram preview and local web metadata | Preview, reachable dashboard, verified public-site status | HTTP 200 for preview/dashboard, local robots and sitemap 404. No public website verified. | TG-16, TG-18 |
| T18 | Owner `/start` at 13:03:27 | Private welcome | 13:03:31 verified owner response. Pass. | TG-05 |

Timestamp pairs used for latency are T02–T05, T07–T10, T12–T13 and T18. In that order the durations were 9, 4, 8, 7, 6, 7, 43, 2, 3, 5 and 4 seconds. Nearest-rank p95 is observation 11 of 11 in ascending order.

| Regression | Fixture or action | Required result |
|---|---|---|
| R01–R03 | Vary catering wording, locality spelling, 500/700, lakh/lakhs/లక్షలు, money updates and date windows | Correct persisted version, matching venue, no unintended consent, exact PDF price or appropriate clarification. |
| R04–R05 | Empty or extra args, configured bot suffix, deep link, repeat start, unknown commands, owner syntax and expired actions | Deterministic response with no unrelated inference and no restricted state changes on invalid input. |
| R06–R07 | Offline deterministic provider failures, duplicate IDs, interruption at claim/ack, 4K+ response with Telugu and punctuation | One business action, correct delivery recovery, ordered complete chunks and no silent drop. |
| R08–R10 | Venue visit mixed with wedding records, missing/stale/held PDF, negotiation and affirmative/negative text variants | Correct scoped action, protected document status and explicit version-bound confirmation. |
| R11–R12 | Authorized synthetic Telugu/English/mixed audio, wrong numbers, 120s/2MiB boundary, supported and unsupported brochure questions | Safe typed fallback and provenance, no inferred payment or current availability from brochure prose. |
| R13–R15 | Synthetic PII policy checks, two fake tenants, slow mock, cancellation, whitespace, unsupported media, emoji and very long inputs | Consent and retention respected, logs redact, ordered per-chat processing, unsupported inputs get useful guidance. |
| R16–R18 | Read public/default and localized Telegram metadata, test a genuine deep link, inspect transport traces and optional public website | Profile reflects verified capabilities, no sensitive attribution fields, public SEO checks only with approved public deployment. |
| R19–R20 | Flexible city, localized manual responses and equal/higher/lower offer | Correct city vs area semantics, no fabricated partners and correct comparison copy. |
| R21 | Venue-only search followed by a quote request | Venue discovery needs only its own inputs. Package flow asks for any missing commercial fields before pricing. |

The six original offline audit checks included three expected failures. The remediation promotes them to ordinary tests in `backend/tests/test_telegram_remediation.py`. Run the backend Pytest suite and Ruff, then run the fixture replay, versioned quote and concurrent booking checks. For an isolated live Telegram transcript use approved demo accounts. Capture observed text, interpretation, canonical record changes, status and elapsed time. Keep the customer transcript and private trace in authorized storage and use redacted public artifacts.

## MASTER IMPLEMENTATION INSTRUCTIONS FOR OPENAI CODEX

1. Inspect the repository and current runtime configuration before editing. Read the PDF's worked examples, approval rules, test matrix and existing acceptance ledger.
2. Understand the separate polling processes, Telegram→inbox→LangGraph→SQL path, provider adapters, credentials boundary and versioned state.
3. Map each issue ID to functions and migrations before implementation. Confirm source-only risks with local synthetic tests.
4. Fix confirmed defects with targeted changes and preserve working customer, owner and business workflows. Choose architectural change only when the defect crosses transport and persistence, such as TG-06.
5. Follow project conventions and the PDF stack. Preserve existing behavior unless this audit identifies the required correction. Avoid unnecessary dependencies.
6. Use server-managed settings. Keep credentials, contact information and production identifiers out of code, fixtures, logs and reports.
7. Implement typed parsing, explicit confirmation, deterministic authorization, bounded errors/retries and source verification. Avoid broad restrictions unsupported by the business process.
8. Keep Telegram message composition consistent and accessible. Validate menus, media, argument handling, Unicode and complete long output.
9. Add or update automated tests in each stage. Convert strict expected failures to ordinary regression tests once their acceptance conditions are satisfied.
10. Execute relevant tests after every stage and complete a final full regression audit. Distinguish mocks, historical evidence, actual service tests and blockers.
11. Report every modified file with its purpose, the resolved issue IDs and measured outcomes. Identify remaining defects and specific verification blockers.
12. Treat optional SEO, new surfaces and nonessential refactoring as separately approved enhancements. Keep currently disconnected provider integration boundaries in place.
