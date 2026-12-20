# CALLIE web app and launch checklist

The root route serves `index.html`, a responsive command center with a 3D animated core, assistant chat connected to `POST /api/agent`, capability registry, live health metrics, automation status, and an admin status console.

## Current state
- Chat uses the existing configured AI provider through the backend.
- Dashboard status reads `/health`, `/api/skills`, and `/api/automations/status`.
- Admin console is deliberately status-only until owner authentication and persistent storage are configured.
- Google and Apple sign-in are not activated. Each requires OAuth credentials, registered callback URLs, and a server-side identity/session implementation. Never place client secrets in browser code.
- Conversation history remains in process memory; use managed PostgreSQL for persistent accounts, sessions, audit logs, and customer data.

## Before production
1. Configure owner authentication and role-based authorization on the server.
2. Create Google OAuth credentials in Google Cloud Console and configure the authorized redirect URI.
3. Configure Sign in with Apple in the Apple Developer portal and register the Services ID, key and redirect URL.
4. Add a managed PostgreSQL database and migrations.
5. Add CSRF protection, login throttling, secure session cookies, audit logs, and account recovery.
6. Set Zapier bridge environment variables on Render if automations are needed.
7. Verify mobile, keyboard, screen-reader, reduced-motion and browser compatibility.
