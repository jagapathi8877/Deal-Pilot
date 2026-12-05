# DealPilot WhatsApp setup

WAHA runs locally through the official `devlikeapro/waha` image, pinned to the downloaded digest in `.env.waha`. No paid image or account is required for this setup. It uses the WEBJS engine and host port 3001, leaving port 3000 available for Next.js.

## Daily use

Run these commands from the WEDDING AGENT project folder:

```powershell
docker desktop start
python scripts/waha.py up
python scripts/waha.py status
```

To pair WhatsApp:

```powershell
python scripts/waha.py pair
python scripts/waha.py qr
```

Open `.waha/pairing-qr.png`, then on your phone select WhatsApp → Linked devices → Link a device and scan it. QR codes expire; run the QR command again if needed. `WORKING` confirms that WAHA is connected. Pair a dedicated development number where possible.

Dashboard: http://localhost:3001/dashboard. Swagger: http://localhost:3001. Their username is `dealpilot`; their distinct generated passwords are stored only in `.env.waha` under `WAHA_DASHBOARD_PASSWORD` and `WHATSAPP_SWAGGER_PASSWORD`. Read that private file locally when needed; do not paste its contents into chat. API clients must send `X-Api-Key` using the private `WAHA_API_KEY` in `.env.local`.

Stop without deleting the linked session:

```powershell
python scripts/waha.py stop
```

Named Docker volumes preserve WhatsApp login and media when containers are recreated. Do not run `docker compose down -v` unless you intend to erase these volumes. Docker Desktop must be running; sleep, shutdown, or logout from WhatsApp can interrupt connectivity. The container restarts when Docker starts. Docker Desktop automatic launch on Windows sign-in has not been changed.

## Backend integration still required

The WAHA server and WhatsApp pairing are separate from the DealPilot business application. There is no running DealPilot webhook receiver yet, so this setup intentionally has no active webhook URL. It will not automatically answer customers.

`WAHA_WEBHOOK_HMAC_SECRET` is generated and stored privately in `.env.local` for that integration. When the backend exists, configure the default session's `config.webhooks` with its actual endpoint, events `message` and `session.status`, and `hmac.key` from that secret. A host-run backend is reached from WAHA through `http://host.docker.internal:8000/...`; a backend in the same Compose network uses its service name. Do not use `localhost:8000` to reach the host from inside WAHA.

Validate `X-Webhook-Hmac-Algorithm: sha512` and compare the SHA-512 HMAC of the exact raw request body using constant-time comparison. Add idempotency, self-message suppression, allowed session/tenant routing and retry handling before enabling automated replies. No message sending or customer-data tests are included in server setup.

## Security and limits

Only `127.0.0.1:3001` is published. API access and dashboard/Swagger access require credentials. QR printing in container logs is disabled. Only WAHA settings are passed into its container; Groq, Supabase and Deepgram credentials remain outside it. Logs rotate at 10 MB with three files. Treat session volumes, media, QR images and private settings as credentials or private data; they are not public artifacts or source files.

WAHA uses an unofficial WhatsApp connection. WhatsApp can change compatibility, disconnect sessions or restrict an account. Follow the vendor's guidance on avoiding blocks and use this for consented development traffic. The future Meta adapter remains a separate migration placeholder.

## Updates

Updates are deliberate because the running image is pinned:

```powershell
docker pull devlikeapro/waha:latest
python scripts/waha.py init
python scripts/waha.py up
python scripts/waha.py status
```

`init` retains existing credentials and pins the newly downloaded image. Retest pairing, reconnect, webhook signatures and message behavior after updates. Back up persistent volumes securely before changing versions.

Official references: [repository](https://github.com/devlikeapro/waha), [security](https://waha.devlike.pro/docs/how-to/security/), [sessions and QR](https://waha.devlike.pro/docs/how-to/sessions/), [webhook signatures](https://waha.devlike.pro/docs/how-to/events/), [avoiding blocks](https://waha.devlike.pro/docs/overview/how-to-avoid-blocking/).
