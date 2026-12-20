import os
import logging
import requests
from flask import Flask, request, jsonify

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
log = logging.getLogger("callie")
app = Flask(__name__)
TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
PUBLIC_URL = os.environ.get("RENDER_EXTERNAL_URL", "").rstrip("/")
WEBHOOK_SECRET = os.environ.get("WEBHOOK_SECRET", "")
TELEGRAM_API = f"https://api.telegram.org/bot{TOKEN}"

def send_message(chat_id, text):
    if not TOKEN:
        log.error("TELEGRAM_BOT_TOKEN is not configured")
        return
    r = requests.post(f"{TELEGRAM_API}/sendMessage", json={"chat_id": chat_id, "text": text}, timeout=15)
    r.raise_for_status()

def callie_reply(text):
    clean = (text or "").strip()
    lower = clean.lower()
    if lower in ("/start", "/help"):
        return ("Callie online.\n\nI’m your focused, strategic assistant. Send me a task, decision, or problem and I’ll help turn it into clear next actions.\n\nCommands: /start — introduction | /status — service status")
    if lower == "/status":
        return "Systems operational. Telegram is receiving messages."
    if not clean:
        return "I’m listening. Send the objective and I’ll help plan the next move."
    return ("Understood. Let’s make this actionable.\n\nObjective received: " + clean + "\n\nI’m ready to help break this into concrete next steps. The AI response engine will be connected in the next build stage.")

@app.get("/")
def health():
    return jsonify(service="Callie Telegram Backend", status="ok", telegram_configured=bool(TOKEN))

@app.post("/telegram/webhook")
def telegram_webhook():
    if WEBHOOK_SECRET and request.headers.get("X-Telegram-Bot-Api-Secret-Token") != WEBHOOK_SECRET:
        return jsonify(error="unauthorized"), 401
    update = request.get_json(silent=True) or {}
    message = update.get("message") or update.get("edited_message") or {}
    chat_id = (message.get("chat") or {}).get("id")
    text = message.get("text", "")
    if chat_id and text:
        try:
            send_message(chat_id, callie_reply(text))
        except Exception:
            log.exception("Unable to reply to Telegram update")
            return jsonify(ok=False), 500
    return jsonify(ok=True)

def configure_webhook():
    if not TOKEN or not PUBLIC_URL:
        log.warning("Webhook not configured: TELEGRAM_BOT_TOKEN or Render URL missing")
        return
    payload = {"url": f"{PUBLIC_URL}/telegram/webhook"}
    if WEBHOOK_SECRET:
        payload["secret_token"] = WEBHOOK_SECRET
    try:
        r = requests.post(f"{TELEGRAM_API}/setWebhook", json=payload, timeout=20)
        r.raise_for_status()
        log.info("Telegram webhook configured")
    except Exception:
        log.exception("Could not configure Telegram webhook")

configure_webhook()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "10000")))
