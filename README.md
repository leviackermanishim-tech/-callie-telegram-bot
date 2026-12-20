# Callie Telegram Backend

A lightweight Flask webhook service for Callie, intended for Render.

## Deploy
1. Create a Render Web Service from this GitHub repository.
2. Use the settings in render.yaml.
3. Add TELEGRAM_BOT_TOKEN in Render's environment settings. Obtain it from Telegram's official @BotFather. Never commit the token.
4. Deploy. The service registers its Telegram webhook using RENDER_EXTERNAL_URL.
5. Open the bot in Telegram and send /start.

## Health check
The service root returns JSON with status "ok".

## Initial capabilities
Handles Telegram text messages, /start, /help and /status with a Callie-style starter response. The AI provider integration is a subsequent step.
