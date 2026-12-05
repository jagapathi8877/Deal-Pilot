# Deal Pilot

Deal Pilot is a wedding-planning assistant for the fictional Godavari Events business in Rajahmundry. It helps customers find partner venues, build a package, request a quotation, and follow a booking through approval. A separate Owner Desk lets staff review enquiries, quotes, supplier evidence, and pending decisions.

## What it does

- Collects enquiries in English or Telugu through a customer Telegram bot. The owner uses a separate, allowlisted bot.
- Matches venues by date, capacity, location, and partner availability. Package prices and margins come from versioned rates and deterministic calculations.
- Generates customer-facing quotation PDFs, keeps internal costs private, and checks the current quote, approval, and resource availability before booking.
- Tracks suppliers, follow-ups, event operations, and reporting. The web demo includes the ten-turn walkthrough from the implementation plan.

## Demo case

On **14 February 2027**, Morampudi can host the original **500-person** wedding at **₹4,50,000**. When the guest count rises to **700**, Deal Pilot switches to the larger Bommuru hall, keeps the catering scope, and offers simpler decoration at **₹5,00,000**. A **₹4,85,000** counteroffer goes to the owner for approval. [Sample quotation](evals/GE-2027-001.pdf) · [Live walkthrough](evals/live-trace.json)

## Stack

| Layer | Tools |
| --- | --- |
| Workflow and AI | Python 3.12, FastAPI, LangGraph, Groq, and multilingual E5 |
| Data and background jobs | Supabase PostgreSQL with pgvector, Auth and Realtime, Redis, and Celery |
| Dashboard and channels | Next.js, React, TypeScript, Telegram, and Deepgram |

## Run locally

1. Install Python 3.12, uv, Node.js 24, pnpm, and Docker Compose. On Windows, use Docker Desktop with WSL2.
2. Copy `.env.example` to `.env.local` and set the values for your Supabase project and optional bot credentials. Configure Redis in `.env.services`. Use your project's own `NEXT_PUBLIC_SUPABASE_*` values for the frontend build. [Connection guide](README_CONNECTIONS.md)
3. Apply migrations to a Supabase project with its migration ledger initialized. Set `DEALPILOT_LIVE_DATABASE_URL` to a dedicated database login that can assume `dealpilot_intake`. Download the pinned `intfloat/multilingual-e5-small` snapshot to `work/model-cache` before indexing the brochure. [Embedding configuration](SETUP/embedding-model.json)

   ```powershell
   uv sync --project backend --frozen --python 3.12
   backend/.venv/Scripts/python.exe scripts/migrate.py
   backend/.venv/Scripts/python.exe scripts/seed.py
   backend/.venv/Scripts/python.exe scripts/seed_vendor_quotes.py
   backend/.venv/Scripts/python.exe scripts/index_demo.py
   ```

4. Start Redis and the application. Add `--profile telegram` before `up` once both Telegram bot tokens are configured.

   ```powershell
   docker compose --env-file .env.services -f compose.services.yaml up -d redis
   docker compose --env-file .env.local up -d --build
   ```

   Open **PDF demo** in Owner Desk for the walkthrough. **Open Owner Desk** uses the Supabase account and membership configured for your tenant. [Owner Desk](http://127.0.0.1:3000) · [API documentation](http://127.0.0.1:8000/docs)

## Verification

From `backend`, run `uv run --frozen pytest -q`. From `frontend`, run `pnpm install --frozen-lockfile`, `pnpm test`, and `pnpm build`. The latest implementation acceptance passed **43 backend tests** and **15 check groups**, including hosted database isolation and the booking race. WhatsApp and Calendar are disconnected in the demo, and Razorpay is deferred. Telugu voice accuracy remains an open verification item. [Acceptance ledger](PROJECT_STATE.md) · [Telegram remediation](docs/telegram-audit/REMEDIATION.md)

[Implementation plan](DealPilot_AI_Final_Implementation_Plan.pdf) · [Section and agent map](docs/TRACEABILITY.md)
