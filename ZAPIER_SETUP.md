# CALLIE + Zapier

CALLIE remains the decision-making assistant. Zapier runs approved external workflows.

## Bridge endpoints
- `GET /api/automations/status` reports whether the Zapier bridge is configured.
- `POST /api/automations/trigger` sends an event to the configured Zapier Catch Hook.

Request:
```json
{"event":"lead.created","payload":{"name":"Example Contact","email":"client@example.com","source":"CALLIE"}}
```

The trigger endpoint requires:
`Authorization: Bearer <CALLIE_AUTOMATION_SECRET>`

## One-time setup
1. In Zapier, create a Zap with **Webhooks by Zapier → Catch Hook** as the trigger.
2. Copy the generated Catch Hook URL.
3. In Render, add environment variables:
   - `ZAPIER_WEBHOOK_URL` = the Catch Hook URL
   - `CALLIE_AUTOMATION_SECRET` = a long random secret generated privately (never paste it into chat).
4. Deploy the latest `main` branch.
5. Add the desired Zap actions after the Catch Hook (for example: create a CRM lead, draft an email, or create a calendar event). Keep outbound messages and bookings behind an approval step.

Do not expose the Catch Hook URL or secret in browser JavaScript or public source code. Store both only as Render environment variables.
