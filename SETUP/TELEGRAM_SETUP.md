# DealPilot Telegram setup

Customer bot: https://t.me/dealpilot8877_bot

The BotFather token is saved in the ignored `.env.local` under `TELEGRAM_CUSTOMER_BOT_TOKEN`. Identity was verified through Telegram and through python-telegram-bot 22.8. The incoming one-time setup message and the explicitly requested outgoing confirmation both passed on 4 December 2026. No webhook is configured or changed. The business backend and persistent polling process do not exist yet, so the bot does not provide automated booking replies.

Use the project Python environment for checks:

```powershell
.venv/Scripts/python.exe scripts/telegram_setup.py check
.venv/Scripts/python.exe scripts/telegram_setup.py receive-test
```

The setup test looks only for the private one-time phrase saved in `.secrets/telegram-setup-challenge.json`. It never treats other incoming text as instructions and never assigns an owner role. `send-test` sends one fixed confirmation reply to the private chat that sent the exact phrase; run it only when that user explicitly requests the reply. It records the confirmation to avoid repeated deliberate sends; an ambiguous network error must be investigated before retrying.

The test chat ID is saved privately as `TELEGRAM_CUSTOMER_TEST_CHAT_ID`. This is a test destination, not an owner allowlist or authorization record. The separate owner bot https://t.me/DealPilotOwner8877_bot is now configured and tested. Its token, owner user ID and private chat ID are saved in ignored local settings. The owner setup challenge matched the same Telegram account used in the customer-bot setup test. An incoming setup message and one explicitly requested confirmation reply both passed on 4 December 2026. The backend must still map this identity to a trusted database owner membership before enabling approval actions. Never use the customer bot token as a substitute for the owner bot token.

During backend implementation, use one long-polling process per bot token, validate incoming update types, derive tenant/role from trusted mappings, and implement duplicate-update handling. Review any existing webhook before switching between polling and webhook delivery. Do not drop pending updates as a setup shortcut. This setup has not created database tables or application handlers.

Only synthetic setup testing is authorized here. Sending messages to customers or other people requires explicit instructions identifying the destination and purpose.

The latest verified results are in `SETUP/connection-status.json`.
