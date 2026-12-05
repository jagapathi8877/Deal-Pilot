# DealPilot AI

DealPilot represents Godavari Events, the fictional wedding planner in Morampudi, Rajahmundry. Its customer and private owner interfaces use one FastAPI business backend. The original 90-page implementation plan supplies the architecture, commercial rules, examples, viva, and presentation pitch. The stack follows the supplied section 9.1 inventory.

[Owner Desk](http://127.0.0.1:3000) · [FastAPI Swagger](http://127.0.0.1:8000/docs) · [Customer Telegram bot](https://t.me/dealpilot8877_bot) · [Private owner Telegram bot](https://t.me/DealPilotOwner8877_bot)

## Walkthrough

Open **PDF demo** to inspect the printed monthly performance figures and ten customer turns. Choose **Open Owner Desk** to sign in with Supabase. The authenticated desk reads business records from the API. The retained demo owner is linked to the previously verified private Telegram identity. Opening the owner bot from another account grants no access.

The printed case on 14 February 2027 starts at 500 guests. The original selling price is ₹4,50,000 on ₹3,50,000 direct cost. At 700 guests Morampudi is too small. Bommuru and the unchanged service scope cost ₹4,35,000. A simpler mandapam brings direct cost to ₹4,25,000 and selling price to ₹5,00,000. The ₹4,85,000 counteroffer requires manager approval. The persisted printed case ends at **pending approval**. The separate QA tenant exercises the positive confirmation workflow.

Both bots accept private messages. The customer can request a current PDF with `/quotation`. The owner can use `/approvals`, `/approve ACTION_UUID PARTNER_REFERENCE`, or `/reject ACTION_UUID`. A customer voice transcript requires explicit confirmation. The speech-quality results are in the acceptance ledger.

## Setup and local runtime

1. On Windows use Docker Desktop with its WSL2 backend. Read `README_CONNECTIONS.md` for the retained provider setup. Provision server credentials through the private credential helper. Keep the generated local env files, tokens, backups and model cache private.
2. Use Python 3.12 and uv. Inside `backend` run `uv sync --frozen --python 3.12`. For the existing installation the root `.venv/Scripts/python.exe` also contains the preflight and seed dependencies. From the root run `python scripts/migrate.py`, `python scripts/seed.py`, `python scripts/seed_vendor_quotes.py`, and `python scripts/index_demo.py` with that Python. The migration runner skips applied versions. The verified owner link was authorized for this development project. A new installation must bind its own verified identity.
3. The E5 encoder uses the local CPU snapshot and revision identified by `SETUP/embedding-model.json`. Mount it under `work/model-cache`. The current workplace already contains that snapshot. To download it on a new machine, call `huggingface_hub.snapshot_download("intfloat/multilingual-e5-small",revision=...,cache_dir="work/model-cache")` from the Sentence Transformers environment using the revision in that file.
4. The frontend uses Node 24 in its pinned container. For local development, in `frontend` run `pnpm install --frozen-lockfile` and `pnpm dev`. Copy just the two `NEXT_PUBLIC_SUPABASE_*` values into `frontend/.env.local`. The Next.js rewrite sends private calls to the FastAPI backend. Run `uv run uvicorn app.main:app --host 127.0.0.1 --port 8000` from `backend` when using host development instead of Compose.

Start the configured local services from the project root. The existing Redis service supplies its authenticated private network. The app includes a single Beat scheduler.

```powershell
docker compose --env-file .env.services -f compose.services.yaml up -d redis
docker compose --env-file .env.example --profile telegram up -d --build
docker compose --env-file .env.example --profile telegram ps
```

To stop the app and both polling processes, run `docker compose --env-file .env.example --profile telegram stop`. The separate Redis and WAHA setup have their own Compose files. WhatsApp pairing, Calendar authorization and Razorpay stay deferred. The active webhook routes report those states. The Meta placeholder has no registered route. Private owner endpoints and service ports bind to loopback.

## Business data and authority

- The API verifies staff tokens against Supabase Auth, loads an active membership, then switches the PostgreSQL transaction to the restricted runtime role. Browser clients never receive direct grants on the internal tables. Private Realtime broadcasts carry a refresh signal. The desk refetches canonical records.
- Every reception, quote, approval and reservation carries tenant context. Current SQL inventory and versioned rates determine availability and money. E5 retrieves reviewed knowledge with document/page references. Incoming files are extracted for review before publication.
- `GODAVARI_EVENTS` contains the printed demonstration. `GODAVARI_EVENTS_ACCEPTANCE` isolates booking races. Test jobs release only their own QA holds. Real quotes require authorized suppliers, current supplier references, and explicit commercial terms. Final reservations require customer acceptance, fresh versions, exact buffered intervals, partner confirmation, authorization and verified payment evidence.
- Demo-only interval assumptions are 09:00–17:00 IST with one hour on either side, a 30-minute temporary hold, and a 7 February 11:00–11:30 visit. The offline payment fixture uses the full accepted price because the PDF specifies no numeric advance. Real quote terms supply those values. The default quiet window for follow-ups is 20:00–09:00 IST. Proactive Telegram delivery is separately controlled by `TELEGRAM_FOLLOWUP_DELIVERY`; incoming bot replies are enabled.
- Groq uses environment-configured primary, reasoning and lightweight routes. Check account-visible models and remaining usage before a demo. The application does not purchase quota or switch providers. Deepgram speech coverage and remaining credit are account-dependent.

## Acceptance and recovery

```powershell
.venv/Scripts/python.exe scripts/acceptance.py --live
.venv/Scripts/python.exe scripts/replay.py --live
.venv/Scripts/python.exe scripts/provider_acceptance.py
.venv/Scripts/python.exe scripts/restore_drill.py
```

The first command includes live database tests and an owner inference check. The second exercises all ten customer turns using Groq. Each live turn commits independently in the fictional acceptance tenant, so a subsequent turn must recover state from Supabase. `scripts/replay.py` alone replays reviewed interpretation fixtures against the graph and rolls back its business transaction. `--keep` seeds one persistent printed case idempotently. `scripts/evaluate_language.py` measures extraction and retrieval on additional phrasing.

The backend uses the documented Supabase pooler host with its PostgreSQL transaction port for application traffic. Business and checkpoint connections have independent two-connection pools and release idle connections. Migration and backup tools use the retained administrative connection. The runtime sets tenant and role inside each transaction.

The three external switches in `.env.example` are off for this installation. The test payment adapter checks the approved booking, agreed advance, partner reference and active hold before creating a provider order. It deduplicates signed events and reconciles late payments. Calendar delivery uses a deterministic event ID for insert, reschedule and cancel. The worker requires explicit Calendar enablement and access to an authorized token file. The WAHA adapter accepts signed private messages and media, verifies voice transcripts with the customer, and rechecks a quotation before sending a PDF.

The restore drill exports the three private application schemas, restores into an isolated disposable pgvector PostgreSQL container, and compares catalogue counts. Its local archive stays in ignored private storage. The drill uses Auth subject placeholders in the isolated database. Supabase Auth credentials and Storage object bytes require separate provider backups.

- [Acceptance ledger and section checklist](PROJECT_STATE.md)
- [Implementation and evidence map](docs/TRACEABILITY.md)
- [Academic presentation and viva guide](docs/ACADEMIC_PRESENTATION.md)
- [Customer conversation and owner calculations](evals/replay-trace.json)
- [Live Groq conversation trace](evals/live-trace.json)
- [Customer quotation PDF](evals/GE-2027-001.pdf)
