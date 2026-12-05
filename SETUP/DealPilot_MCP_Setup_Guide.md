# DealPilot AI connections and authentication guide

Prepared on 3 December 2026 for the finalized DealPilot implementation plan. This covers both Codex on this computer and ChatGPT web. Connection status is recorded separately from application readiness.

## Latest setup pass

See [initial setup verification](INITIAL_SETUP_STATUS.md) for tested results, commands and remaining Calendar sign-in. Groq model generation, Telugu Deepgram speech roundtrip, local E5 embeddings, Redis, Flower, Python/frontend dependencies and document/audio tools have now been checked. Telegram and Razorpay are explicitly deferred; database schema and business workflows belong to implementation.

## What is already working

| Connection | Verified result |
|---|---|
| GitHub connector | Authenticated as jagapathi8877; read-only identity check passed |
| Google Calendar connector | Calendar listing passed; no events created or changed |
| Supabase connector | Authenticated; a separate DealPilot development project was created with permission |
| DealPilot Supabase database | ACTIVE_HEALTHY; SELECT 1 succeeded; public schema initially empty |
| Groq API | Key authentication and all three configured model IDs verified; inference not yet tested |
| WAHA | Local authenticated server healthy; default session paired and WORKING after restart; see SETUP/WAHA_SETUP.md |
| WSL2 | Ubuntu is the default distribution; default WSL version is 2 |
| Deepgram in Codex | Official deepctl 0.5.0 installed; locally entered API key passed project-read access and an actual search_deepgram_knowledge_sources MCP call; project configuration is enabled |

The Supabase project is **DealPilot AI Development**, reference **udanwqgoodxwwrzhpfzg**, Mumbai **ap-south-1**, in **jagapathi8877's Org**. Creation was quoted at **$0/month**. This quote does not promise unlimited usage. Your existing WL_WORKSHOP project was left unchanged.

[Open the DealPilot Supabase project](https://supabase.com/dashboard/project/udanwqgoodxwwrzhpfzg)

## Understand the three separate layers

1. **A connector or MCP gives GPT tools.** It can let this chat inspect GitHub, query a development database or search documentation.
2. **A skill gives GPT a reusable workflow.** It supplies project instructions; it does not authenticate an account.
3. **Runtime credentials let DealPilot run.** The FastAPI/LangGraph application needs its own keys, bot tokens and Calendar OAuth connection after this chat ends.

The ten business agents do not each need ten separate service accounts or MCP servers. They use one backend integration layer, with different authorized business tools. A GPT account connection is not a transferable application credential.

## Connection map for the entire stack

| Component | GPT development access | What DealPilot itself needs |
|---|---|---|
| GitHub | Existing verified connector; repository access must include the future DealPilot repository | Git authentication for development/CI; no GitHub key in the customer application |
| Supabase | Existing verified connector; optional project-scoped raw MCP for another client | URL, publishable key, private backend secret where required, PostgreSQL connection string; Auth, Storage, RLS and Realtime configuration |
| Groq | Use official docs and API tests; no extra Groq MCP is required | Project API key, configurable model IDs and quota checks |
| LangGraph and LangChain Core | Local project instructions, source files and documentation | Python packages and PostgreSQL checkpointer; no orchestration account required |
| Local multilingual E5 | Local tooling | First model download and CPU resources; no embedding API key required for the selected public model |
| Deepgram | Official documentation MCP through the authenticated CLI | Separate appropriately scoped runtime API key, remaining credit and tested Telugu access |
| Google Calendar | Existing verified connector for GPT | A Google Cloud project, enabled Calendar API, OAuth client and its own tokens/calendar ID |
| Telegram | BotFather and direct Bot API; a general Telegram account MCP is unnecessary | Two bot tokens, verified owner chat/user mapping and python-telegram-bot |
| WAHA | Keep the initial integration behind backend tools | Docker service, strong API/dashboard credentials, webhook HMAC and dedicated-number QR pairing |
| Razorpay | Official MCP exists; optional and test-only here | Test key ID/secret and a separate webhook secret |
| Redis Celery Beat Flower | Local terminal and project tools | Linux containers; private Redis and Flower; broker URL; one Beat scheduler |
| FastAPI Pydantic Psycopg OR-Tools | Local coding tools | Python 3.12 dependencies; no provider accounts |
| Next.js React and UI libraries | Existing browser/terminal tools | Node/pnpm packages; Supabase public browser configuration |
| pypdf Tesseract FFmpeg WeasyPrint Jinja2 | Local tooling | Packages, native binaries, Telugu OCR data and fonts; no MCP authentication |
| Pytest Vitest Playwright Bruno Ruff | Local tooling and existing browser access | Development dependencies; no service accounts |
| Docker Desktop WSL2 | Local environment | Docker installation and WSL2 integration; a paid cloud host is not required |
| Cloudflare Tunnel | Optional later for required webhook testing | A supported development tunnel; account/domain needs depend on tunnel type |
| Langfuse | Optional later | Self-hosted configuration only if enabled |

## Connect and use tools in ChatGPT now

Open [Plugins](https://chatgpt.com/plugins), find the named service, and use Connect or Reconnect if requested. Review the account and access grant. Select the service with @ when a message needs its tools. Installed status alone is not authentication evidence; the read-only calls above are the evidence in this session.

For GitHub, include the specific DealPilot repository in the GitHub App grant when the repository exists. Do not grant unrelated repositories merely to make setup easier. For Supabase, select only the development project wherever scoped consent is offered. For Calendar, use a dedicated DealPilot test calendar for application testing.

If another chat cannot see a newly installed plugin, start a new chat and select it there. Local Codex configuration is not automatically imported into ChatGPT web. [Official MCP client guidance](https://learn.chatgpt.com/docs/extend/mcp?surface=cli)

### Safe prompts to verify the connections

- GitHub: “Use GitHub to confirm my authenticated username. Do not modify anything.”
- Supabase: “Use Supabase to list public tables in project udanwqgoodxwwrzhpfzg. Do not create or change tables.”
- Calendar: “Use Google Calendar to list my calendars. Do not create events.”
- Deepgram, in the configured local Codex project: “Search the official Deepgram documentation for Telugu Nova-3 and Flux TTS access. Do not synthesize or transcribe audio.”

GitHub, Supabase and Calendar are verified connectors in this chat. Deepgram is a **local Codex MCP**, not a newly installed ChatGPT web connector. A hosted web chat cannot read its local API-key file. Connecting Deepgram separately on the web requires a supported authenticated remote MCP/plugin path and the account's workspace permissions; that separate web connection has not been configured or tested here.

## Custom MCP connections in ChatGPT web

The current interface uses Plugins → plus → Add custom MCP server. Enter the server name, HTTPS MCP URL and supported authentication, review the warning, then inspect the discovered tools. Availability depends on plan/workspace policy; the current Help Center describes Business and Enterprise/Edu permissions. Use an available catalog plugin first. Older tutorials referring to Developer Mode may not match the current interface. [Official ChatGPT custom MCP guide](https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt)

For another client that needs raw Supabase MCP, the project-specific read-only endpoint is:

```text
https://mcp.supabase.com/mcp?project_ref=udanwqgoodxwwrzhpfzg&read_only=true&features=database,docs,development,debugging
```

Complete Supabase OAuth in the client. An ordinary hosted interactive connection does not need a manually generated PAT. The URL limits exposed tools; credential-level restrictions depend on the OAuth/PAT grant. Keep project-scoped consent where available. Read-only mode deliberately prevents schema mutations; use the existing development connector for an explicitly requested migration rather than treating this diagnostic endpoint as a writer. [Supabase MCP configuration](https://supabase.com/docs/guides/ai-tools/mcp) · [Scoped OAuth behavior](https://supabase.com/docs/guides/integrations/build-a-supabase-oauth-integration/mcp-scoped-access)

## Codex project configuration

The setup kit includes `.codex/config.toml`. It enables the tested Deepgram documentation bridge and keeps the alternative Supabase raw connection disabled because the Supabase connector already works here. The bridge wrapper loads the private key locally; the configuration contains no private keys. Do not enable two copies of the same tools unnecessarily. Model and general permission settings are unchanged.

Open the WEDDING AGENT project in Codex. Check Settings → MCP servers, or use `/mcp` in the supported Codex interface. Restart the server/client after installing configuration if the tool list has not refreshed. Project settings apply only in a trusted project. [Codex MCP setup](https://learn.chatgpt.com/docs/extend/mcp?surface=cli)

If using a different computer, install the official Deepgram CLI, change the configured executable path and authenticate that computer. A local Windows path and credential store cannot be copied into a hosted GPT by attaching config.toml.

## Deepgram login and documentation MCP

The official CLI is installed at:

```text
C:\Users\jagap\Documents\Codex\2026-12-03\referenced-chatgpt-conversation-this-is-an\work\tools\bin\dg.exe
```

Run the following from PowerShell if login must be renewed. The profile isolates this setup from other Deepgram work:

```powershell
& 'C:\Users\jagap\Documents\Codex\2026-12-03\referenced-chatgpt-conversation-this-is-an\work\tools\bin\dg.exe' --profile dealpilot login
```

Browser sign-in is an optional alternative. This setup instead uses the API key you entered in the masked local form: project-read access and an authenticated documentation MCP search both passed. The wrapper supplies the key through the child process environment. No key is written into MCP configuration or printed. Documentation search does not prove STT/TTS language quality or entitlement. The direct documentation HTTP endpoint returned 401 without authentication. [Deepgram login](https://developers.deepgram.com/developer-tools/cli/authentication) · [Documentation MCP](https://developers.deepgram.com/developer-tools/cli/mcp-server)

DEEPGRAM_API_KEY is already present in the private local configuration. Check credit/language access before speech testing. Keep Telugu TTS disabled until tested; use text fallback when unavailable. The developer bridge and application can share this development key for now; separate appropriately scoped keys can be used when deploying.

## Enter application credentials locally

The kit provides `.env.example`, `scripts/set_credential.py` and `scripts/check_connections.py`. `.env.local` is private and ignored by Git. It is a plaintext file: Git exclusion does not exclude it from OneDrive sync or folder access. Keep that file private, or move credentials to an appropriate secret store before a pilot. The credential helper asks for the value without echoing it and reports only the variable name; do not send keys in chat.

From the project directory, with Python available:

```powershell
python scripts/set_credential.py GROQ_API_KEY
python scripts/set_credential.py DEEPGRAM_API_KEY
python scripts/set_credential.py TELEGRAM_CUSTOMER_BOT_TOKEN
python scripts/set_credential.py TELEGRAM_OWNER_BOT_TOKEN
python scripts/check_connections.py
```

The default check only reports configured/missing status. It does not transmit credentials. Use `--network` when ready for the documented read-only model-list, bot-identity and project health checks. No chat completion, speech generation, outgoing message or payment creation is performed by these checks. Runtime Compose/backend services must explicitly load `.env.local`; creating the file does not automatically configure every application.

## Groq

Create/sign into [Groq Console](https://console.groq.com/keys), select a DealPilot project and create its API key. Save it through the local helper. Configure qwen/qwen3.8-27b, openai/gpt-oss-120b and openai/gpt-oss-20b as candidates; the network preflight checks whether those IDs are visible to the account. Model listing is not a Telugu-quality test. Check organization quotas before generation tests. A Groq API key is unrelated to ChatGPT subscription access. [Groq project setup](https://console.groq.com/docs/projects) · [Groq key setup](https://console.groq.com/docs/quickstart)

## Supabase application settings

Use the project's Connect panel to copy the exact PostgreSQL connection string. Prefer a direct connection when supported or the session pooler for IPv4; URL-encode the database password and require TLS. The MCP OAuth credential is not the database password.

The kit fills the project URL/reference and browser publishable key. Enter private server credentials locally only when needed. The publishable key is browser-safe with correct RLS; it is not a private backend secret. Configure Auth Site URL as http://localhost:3000 for development and add only the application's actual redirect paths. Private Storage buckets, RLS, Realtime publications and pgvector are later application setup tasks; this connection step does not claim those business features are implemented. [Supabase database connections](https://supabase.com/docs/guides/database/connecting-to-postgres) · [API keys](https://supabase.com/docs/guides/api/api-keys)

## Google Calendar application OAuth

The verified GPT Calendar connector does not supply tokens to FastAPI. In [Google Cloud Console](https://console.cloud.google.com/), create/select a DealPilot project, enable Calendar API, configure consent and test users, then create the OAuth client for the actual application flow. A personal Gmail account generally uses an External test audience; do not choose Internal unless your Workspace organization supports it.

For the first local Python authorization test, use a Desktop OAuth client and save its JSON privately under `.secrets/google-oauth-client.json`. The eventual web authorization flow needs its own correctly registered web client/redirect URI. Use a dedicated DealPilot Demo calendar, and save its ID locally. The application must handle token refresh and reauthorization. No application OAuth connection or calendar event has been created by verifying the GPT connector. [Google Calendar Python authorization](https://developers.google.com/workspace/calendar/api/quickstart/python)

## Telegram bots

Open [BotFather](https://t.me/BotFather). Use /newbot twice: one customer bot and one private owner bot. Store each returned token through the local helper. Open each bot and send /start yourself; a bot token identifies the bot, not the owner. The owner interface must allow only the verified owner user/chat ID. Test getMe before starting polling. Use one polling process per token, then add persistent business authorization in FastAPI. No personal Telegram account session or general messaging MCP is needed. [Telegram bot setup](https://core.telegram.org/bots/tutorial)

## WAHA WhatsApp

Docker Desktop is installed and running. WAHA is configured in compose.waha.yaml with a pinned official image, private credentials, loopback port 3001 and persistent session/media volumes. API/dashboard/Swagger authentication checks passed. See [WAHA operating guide](WAHA_SETUP.md) for commands, private credential locations and remaining backend integration.

Use WAHA REST/webhooks behind the backend adapter. Keep admin endpoints private. Its connectivity is unofficial, with restriction, ban, logout and compatibility risks; use consenting testers and a dedicated number. Pairing was completed by the user and WORKING status survived a container restart. The business webhook receiver and message flow are not implemented yet. Meta remains an inactive future adapter placeholder. No Meta account is needed for this selected WAHA development path.

## Razorpay Test Mode and optional MCP

In [Razorpay Dashboard](https://dashboard.razorpay.com/), obtain eligible Test Mode access, then create test keys and a separate webhook secret. The kit refuses a non-test Razorpay key ID. Do not use live keys for the academic environment.

Razorpay publishes an [official MCP server](https://github.com/razorpay/razorpay-mcp-server). Its remote endpoint uses an Authorization header containing Basic plus Base64(key:secret); Base64 is not encryption. The kit leaves this optional MCP disabled and limits its proposed tools to test-data reads. It is unnecessary for the runtime SDK integration and does not substitute for raw-body webhook signature validation. Authentication and test queries remain pending until you supply test credentials locally. Never paste a merchant token into ChatGPT messages or a shareable configuration.

## Local tools and skills

Docker Desktop and WAHA are installed and running; Redis, Celery, Beat and Flower still need their application configuration. Use Python 3.12 for the application and a supported Node LTS/pnpm version for Next.js. The project's Python packages, E5, OCR/PDF tools and frontend libraries need installation, not separate MCP logins. The official Deepgram CLI installation is a developer tool and does not mean the whole backend environment is installed.

The kit contains a project-scoped `dealpilot-development` skill under `.agents/skills`. It keeps future coding work aligned with the finalized plan and distinguishes developer connectors from runtime credentials. Invoke it as `$dealpilot-development` in Codex. Local skill files do not automatically become ChatGPT web plugins; web distribution requires a supported skill/plugin workflow. [Official skill locations and availability](https://learn.chatgpt.com/docs/build-skills)

## Final verification and next actions

1. Use the verified GitHub, Supabase and Calendar connectors in this chat.
2. Open the project in Codex and restart/refresh its Deepgram MCP server to load the newly installed configuration. Its authenticated documentation call has already passed independently.
3. Groq and Deepgram keys are entered and read-verified. Enter Telegram bot credentials locally; run the non-generating checks.
4. Complete Google Cloud application OAuth and Razorpay Test Mode account setup.
5. Docker and WAHA pairing are verified. Implement the signed WAHA webhook receiver and configure the remaining local services.
6. Implement the five core business agents using the finalized plan. Runtime services remain pending until their own checks pass.

The setup does not claim that the DealPilot application is built, all runtime APIs are authorized or the entire system is offline/free forever. Use SETUP/connection-status.json as the dated status record. Do not change unrelated n8n, Fish Audio or other existing MCP connections for this project.
