# CALLIE — Unified Business Agent

CALLIE is one assistant with a modular business-skill system. It keeps the existing Telegram assistant and phone-friendly web chat, and routes requests to the relevant skill modules.

## Included skill modules
- Lead and prospect research / ideal-client profiling
- Local business lead discovery
- Lead capture and CRM record preparation
- Appointment booking workflows
- Follow-up drafting and attempt tracking
- Content repurposing (LinkedIn, X and captions)
- Call-answering workflow design and call summaries
- WhatsApp sales conversations
- Business email drafting and enquiry handling

The modules are registered in `skill_registry.py`. Add a new module there, define its description, required integrations and execution mode, then add its trigger terms in `detect_skills()`.

## API
- `GET /health` — service and AI configuration status
- `GET /api/skills` — available skills and required integrations
- `POST /api/chat` — phone-friendly chat endpoint (skill-aware)
- `POST /api/agent` — unified agent endpoint; returns a reply and matched skill IDs
- `POST /telegram/webhook` — Telegram updates

Example request:
```json
{"message":"Find real estate agencies in Lagos and prepare a qualified lead list","session_id":"demo"}
```

## Deployment
1. Connect this repository to a Render Web Service using `render.yaml`.
2. Set `TELEGRAM_BOT_TOKEN`, `WEBHOOK_SECRET` and an AI provider key as secret environment variables in Render.
3. Set `AI_PROVIDER=gemini` and `AI_MODEL=gemini-2.5-flash`, or configure the OpenAI fallback.
4. Deploy. The service registers its Telegram webhook using `RENDER_EXTERNAL_URL`.

## Integration status and safety
The skill registry and routing are implemented; provider integrations are separate work. Lead discovery needs an approved search/maps provider, CRM needs a database or Sheets connector, bookings need Calendar access, email needs a mailbox provider, WhatsApp needs the WhatsApp Business Cloud API or approved provider, and call answering needs a voice provider such as Retell or Twilio.

Until those integrations are configured, CALLIE prepares research plans, structured records, message drafts, scripts and content; it does not pretend to have sent messages, booked appointments, scraped data or updated external systems. Sending messages, booking appointments and contacting prospects require explicit approval.

## Voice
- Telegram voice notes are understood through Gemini when configured.
- The web app supports browser speech recognition where available and optional spoken replies.
- Always-on wake-word and native Android phone controls are not implemented.

Never commit API keys, bot tokens or other secrets.


## Zapier automation bridge
The secured Zapier webhook bridge is available at `/api/automations/trigger`. See [ZAPIER_SETUP.md](ZAPIER_SETUP.md) for the one-time Catch Hook and Render environment-variable setup. No external action is considered complete until Zapier confirms receipt.
