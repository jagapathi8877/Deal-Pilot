# DealPilot connection setup

For the rebuilt application, running services and verification results, see [README.md](README.md) and [PROJECT_STATE.md](PROJECT_STATE.md). The dated setup notes below describe the retained connections at reset.

Read SETUP/DealPilot_MCP_Setup_Guide.md for the complete connection guide and SETUP/connection-status.json for the dated verification record.

The supplied .codex/config.toml adds project-scoped MCP settings. Deepgram is enabled after a real authenticated documentation search passed. Its wrapper supplies the locally saved key to the official bridge without placing it in the command line. The alternative Supabase raw MCP and Razorpay test MCP stay disabled; the working Supabase/GitHub/Calendar connectors are used directly in GPT.

Enter runtime credentials in your own terminal:

```powershell
python scripts/set_credential.py GROQ_API_KEY
python scripts/set_credential.py DEEPGRAM_API_KEY
python scripts/set_credential.py TELEGRAM_CUSTOMER_BOT_TOKEN
python scripts/set_credential.py TELEGRAM_OWNER_BOT_TOKEN
python scripts/check_connections.py
```

Add --network to the connection checker only when you want its bounded read-only API tests. It never sends messages, creates payments or generates model/speech output.

The project skill is `.agents/skills/dealpilot-development/SKILL.md`. Open this project in Codex to use the project settings and skill.

WAHA is installed and its authenticated API is reachable. WhatsApp pairing is deferred. [WAHA setup](SETUP/WAHA_SETUP.md)

The initial setup verified Groq, a synthetic Deepgram speech roundtrip, E5, Redis, Flower and local tools. Both Telegram bots are configured. Google Calendar and Razorpay remain disconnected at the user's direction. [Initial setup status](SETUP/INITIAL_SETUP_STATUS.md)

## Rebuild baseline

On 4 December 2026, the previous application was removed from the workspace. This folder retains the three original PDFs and provider setup. The existing Supabase project is **DealPilot AI Development**. Its schema, migration history, Auth account and Storage bucket definitions were retained. All 36 application and workflow data tables and all seven DealPilot Storage buckets were verified empty. The new application will need to populate its own business membership, channel mappings and catalogue.
