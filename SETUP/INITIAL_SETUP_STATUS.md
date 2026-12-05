# DealPilot initial setup — 3 December 2026

This page records the original setup. The [connection guide](../README_CONNECTIONS.md) records the current rebuild baseline.

## Verified

| Component | Evidence |
|---|---|
| Supabase | Private PostgreSQL connection passed SELECT 1; Auth public endpoint responds. Business tables have not been created. |
| Groq | All three configured model IDs are live. Each passed strict JSON extraction on a synthetic Telugu event request. Qwen and GPT-OSS 120B passed the tool-call fixture on the first check. GPT-OSS 20B failed once and passed the recheck; validate tool arguments and use retries/escalation in the application. No tool was executed. |
| Deepgram | `flux-sravani-te` generated Telugu audio through `/v2/speak`; Nova-3 with `language=te` transcribed it back. An English Aura-2 sample also passed generation and transcription. TTS is enabled in local settings with the v2 route recorded. |
| Local embeddings | CPU-only Sentence Transformers loaded `intfloat/multilingual-e5-small`, pinned to the revision in `SETUP/embedding-model.json`. The output has 384 finite dimensions, and a Telugu query ranked the matching English venue above an unrelated venue. |
| WAHA | Paired and WORKING after restart, authenticated, local-only port 3001, persistent login/media volumes. |
| Redis | Running with authentication, local-only port 6379, persistent data. Authenticated PING passes and unauthenticated access is rejected. |
| Flower | Running at http://localhost:5555 with authentication; unauthenticated access returns 401. No business workers exist yet. |
| Python | Project `.venv` uses Python 3.12.14. Backend/integration/library imports and package compatibility checks pass. See `SETUP/python-requirements.lock.txt` for installed versions. |
| Frontend tooling | Next.js, React, TypeScript, Tailwind, shadcn CLI and planned dashboard/testing packages installed with `pnpm-lock.yaml`. Peer compatibility check passes. No application pages exist yet. |
| Documents/audio | Linux tools image includes FFmpeg, Poppler, English/Telugu Tesseract data, Noto fonts, WeasyPrint, Jinja2 and pypdf. Searchable English/Telugu PDF, English OCR and 16 kHz mono audio conversion checks passed; the rendered PDF was visually inspected. |
| Testing | Bruno 4.4.0 installed. Pytest/Ruff installed, Vitest CLI verified, Playwright headless Chromium launched successfully. These are tool-readiness checks, not completed application tests. |

The generated synthetic voice clips and document smoke files are in the ignored `work/setup-checks` folder. The E5 cache is in ignored `work/model-cache`. Do not commit generated media, private environment files or session data.

## Remaining account step: Google Calendar

The existing GPT Calendar connector is authenticated, but the application needs separate OAuth authorization. Google Cloud is signed in, and a separate DealPilot AI Development project (`hazel-cedar-516615-e4`) has been created. The Calendar API activation page is ready, awaiting the user's approval of the displayed Google API terms. The OAuth client and refresh token have not been created, and no application calendar has been created yet.

After approving Calendar API activation in the prepared DealPilot project, configure the consent screen/test user, and create a Desktop OAuth client. Save its JSON privately at `.secrets/google-oauth-client.json`. The prepared helper requests only `calendar.app.created`, so DealPilot can create its own secondary development calendar and work with events there. It does not request general access to personal calendars. Google must display and receive your approval of that permission.

```powershell
.venv/Scripts/python.exe scripts/calendar_setup.py authorize
.venv/Scripts/python.exe scripts/calendar_setup.py verify
```

The helper saves `.secrets/google-token.json` and the new calendar ID privately. Its authorization URL is generated when run; complete it within five minutes. A Google app in testing mode can have short-lived authorization or test-user restrictions; review the consent configuration before deployment. The helper has been syntax-checked; live authorization remains pending.

## Daily local use

From the WEDDING AGENT folder:

```powershell
docker desktop start
python scripts/waha.py up
python scripts/local_services.py up
python scripts/waha.py status
python scripts/local_services.py status
.venv/Scripts/python.exe scripts/check_connections.py --network
```

Stop prerequisite services without deleting data:

```powershell
python scripts/local_services.py stop
python scripts/waha.py stop
```

Flower's private username/password and Redis settings are in `.env.services`. WAHA settings are in `.env.waha`; application settings are in `.env.local`. These files are ignored and are not included in the connection-kit archive. Do not publish Compose's fully expanded configuration because it contains credentials. Docker must be running for these services to be available.

Run document/audio tool verification:

```powershell
python scripts/local_services.py documents
```

FFmpeg, OCR and WeasyPrint native dependencies are installed inside the Linux tools container, not as Windows-wide programs. The backend container can reuse that setup during implementation. Use the project `.venv` explicitly for local Python development.

## Deferred by the user or dependent on implementation

- Telegram customer bot setup was resumed on 4 December 2026. The token for @dealpilot8877_bot is saved privately and identity is verified. See TELEGRAM_SETUP.md and the current connection-status.json for live setup-test progress. The separate owner bot @DealPilotOwner8877_bot is also configured, matched to the previously verified setup account, and passed receive/send tests. Backend owner membership and approval workflows remain for implementation.
- Razorpay module, keys and payment tests: deferred by the user.
- Database schema, pgvector extension/migrations, RLS and private Storage buckets/policies: create together with the project implementation.
- Backend routes, LangGraph business agents, quotation logic and frontend pages: not implemented by this setup task.
- WAHA webhook receiver, HMAC validation, message routing and automatic replies: implement with the backend.
- Celery task definitions, worker processes and one Beat schedule: start when application jobs exist. Packages, broker and monitor are ready.
- Google Calendar booking synchronization: implement after application authorization and booking logic exist.

## Practical limits

These are small synthetic readiness fixtures. They do not establish real-world Telugu accuracy, mixed/noisy voice quality, venue recommendation accuracy or end-to-end booking correctness. Human speech samples and broader fixtures remain for implementation. Groq limits and Deepgram credit depend on the account and can change; the attempted credit query did not establish an available balance. The setup does not guarantee unlimited or free generation.

FullCalendar packages are aligned to 6.1.22. TypeScript 6.0.3 and ESLint 9.39.5 satisfy the installed Next.js plugin dependencies. ESLint 9 is marked deprecated upstream; revisit that compatibility constraint when the frontend is implemented rather than mixing incompatible plugin versions now.

Do not run `docker compose down -v` unless you intend to erase persistent volumes. Updates should be explicit, followed by the relevant verification checks. Runtime private credentials are separate from GPT connectors and skills.

Official references: [Groq structured outputs](https://console.groq.com/docs/structured-outputs), [Deepgram Flux TTS v2](https://developers.deepgram.com/reference/speak/v-2/audio/generate), [Deepgram STT languages](https://developers.deepgram.com/docs/models-languages-overview), [Google Calendar scopes](https://developers.google.com/workspace/calendar/api/auth).
