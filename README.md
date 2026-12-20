# CALLIE Telegram Backend

A Flask webhook service for CALLIE, deployed on Render.

## Deploy
1. Connect this repository to a Render Web Service using `render.yaml`.
2. Set `TELEGRAM_BOT_TOKEN` and `GEMINI_API_KEY` as secret environment variables in Render.
3. Set `AI_PROVIDER=gemini` and `AI_MODEL=gemini-2.5-flash`.
4. Deploy. The service registers its Telegram webhook using `RENDER_EXTERNAL_URL`.
5. Open the bot in Telegram and send `/start`.

Never commit API keys or bot tokens.

## Voice
- Telegram voice notes are downloaded securely from Telegram and sent to Gemini for understanding and a text answer.
- The companion web app supports browser speech recognition where available and optional spoken replies using the device's speech synthesis.
- Browser microphone permission is required. Always-on wake-word and native Android phone controls are not implemented.

## AI providers
Gemini is the default provider. Set `GEMINI_API_KEY` in Render. OpenAI remains an optional fallback using `OPENAI_API_KEY` and `OPENAI_MODEL`.

## Health check
`/health` reports service status and whether an AI provider is configured; it never returns secret values.
