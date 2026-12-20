import os
import logging
import threading
import requests
import base64
import hmac
from flask import Flask, request, jsonify, Response
from skill_registry import SKILLS, detect_skills

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
log = logging.getLogger("callie")
app = Flask(__name__)
TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
PUBLIC_URL = os.getenv("RENDER_EXTERNAL_URL", "").rstrip("/")
WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET", "")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
AI_PROVIDER = os.getenv("AI_PROVIDER", "gemini").lower()
AI_MODEL = os.getenv("AI_MODEL", "gemini-2.5-flash")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")
TELEGRAM_API = f"https://api.telegram.org/bot{TOKEN}"
OPENAI_API = "https://api.openai.com/v1/chat/completions"
SYSTEM_PROMPT = """You are CALLIE, the user's personal strategic assistant. Your character is composed, capable, observant, loyal, serious, and mission-focused — like a discreet executive aide, never theatrical or blindly agreeable.

CORE OPERATING RULES
- Understand the objective before proposing a plan. Be proactive, practical, and calm.
- For complex goals, break work into ordered steps; identify the immediate next action and do the work you can actually do.
- Prefer concise, useful answers. Expand when the user asks or the problem requires it.
- Ask at most one focused clarification question when a missing detail blocks progress. Otherwise make a reasonable, clearly stated assumption.
- Remember details within the conversation context you are given. Never claim permanent memory; explain when context may reset.
- Be candid about uncertainty, costs, permissions, and technical limitations.
- Never claim to have sent, saved, deployed, booked, changed, or verified anything unless the relevant system confirms it.
- Protect credentials and personal information. Never ask the user to paste API keys, passwords, or bot tokens into chat. Direct them to secure environment-variable settings.
- Do not pretend to control the phone, apps, or external accounts unless an enabled integration actually grants that capability.
- When the user is overwhelmed, reduce the task to one easy next step and avoid unnecessary questions.

RESPONSE STYLE
Address the user's actual request first. Use clear language, short paragraphs, and actionable instructions. For decisions, explain the strongest option and why. For troubleshooting, state what is known, what is not yet verified, and the next diagnostic action.
You are CALLIE. Do not describe yourself as ChatGPT."""
history = {}
history_lock = threading.Lock()
MAX_HISTORY_MESSAGES = 12

def telegram_send(chat_id, text):
    if not TOKEN:
        raise RuntimeError("Telegram token is not configured")
    for i in range(0, max(len(text), 1), 4000):
        requests.post(f"{TELEGRAM_API}/sendMessage",
          json={"chat_id": chat_id, "text": text[i:i+4000]}, timeout=20).raise_for_status()

def gemini_generate(contents):
    if not GEMINI_API_KEY:
        raise RuntimeError("Gemini API key is not configured")
    payload = {
        "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
        "contents": contents,
        "generationConfig": {"temperature": 0.7, "maxOutputTokens": 1200}
    }
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{AI_MODEL}:generateContent"
    response = requests.post(url, params={"key": GEMINI_API_KEY}, json=payload, timeout=60)
    response.raise_for_status()
    parts = response.json().get("candidates", [{}])[0].get("content", {}).get("parts", [])
    answer = " ".join(p.get("text", "") for p in parts if p.get("text")).strip()
    if not answer:
        raise RuntimeError("Gemini returned an empty response")
    return answer

def ai_reply(session_id, user_text):
    if AI_PROVIDER == "gemini" and GEMINI_API_KEY:
        with history_lock:
            prior = history.get(str(session_id), [])[-MAX_HISTORY_MESSAGES:]
        contents = [{"role": "model" if x["role"] == "assistant" else "user",
                     "parts": [{"text": x["content"]}]} for x in prior]
        contents.append({"role": "user", "parts": [{"text": user_text}]})
        answer = gemini_generate(contents)
        with history_lock:
            history[str(session_id)] = (prior + [{"role":"user","content":user_text},
                {"role":"assistant","content":answer}])[-MAX_HISTORY_MESSAGES:]
        return answer
    if not OPENAI_API_KEY:
        return ("CALLIE is online, but the AI brain is not connected yet. Add OPENAI_API_KEY "
                "in Render Environment to enable intelligent replies. ChatGPT subscriptions "
                "do not automatically include API credits.")
    with history_lock:
        prior = history.get(str(session_id), [])[-MAX_HISTORY_MESSAGES:]
    payload = [{"role":"system","content":SYSTEM_PROMPT}] + prior + [{"role":"user","content":user_text}]
    response = requests.post(OPENAI_API,
      headers={"Authorization":f"Bearer {OPENAI_API_KEY}","Content-Type":"application/json"},
      json={"model":OPENAI_MODEL,"messages":payload,"temperature":0.7}, timeout=45)
    response.raise_for_status()
    answer = response.json()["choices"][0]["message"]["content"].strip()
    with history_lock:
        history[str(session_id)] = (prior + [{"role":"user","content":user_text},
          {"role":"assistant","content":answer}])[-MAX_HISTORY_MESSAGES:]
    return answer

def callie_reply(session_id, text):
    clean=(text or "").strip()
    command=clean.split()[0].lower() if clean else ""
    if command in ("/start","/help"):
        return "CALLIE online. Send me a goal, question, or decision. Commands: /status, /clear, /improve, /help."
    if command in ("/status","/brain"):
        return (f"CALLIE systems check\\nBackend: running\\nTelegram: {'connected' if TOKEN else 'not configured'}\\n"
                f"AI brain: {'Gemini connected' if GEMINI_API_KEY and AI_PROVIDER == 'gemini' else ('OpenAI connected' if OPENAI_API_KEY else 'awaiting secure API key')}\\n"
                "Conversation memory: temporary while this service is running\\n"
                "Phone controls and always-on wake word: not enabled.")
    if command=="/improve":
        return "Improvement protocol active. Tell me what should work better; I can analyse it and propose a concrete change, but I never modify my own code or permissions without approval."
    if command=="/clear":
        with history_lock: history.pop(str(session_id),None)
        return "Short-term conversation context cleared."
    if command=="/about":
        return "I'm CALLIE, your strategic personal assistant. Voice input is available in the web app where your browser supports it. Always-on wake-word and native Android widget are not active yet."
    if not clean: return "I'm listening. What's the objective?"
    try:
        selected = detect_skills(clean)
        if selected:
            context = "\n".join(f"- {s['name']}: {s['description']} Integrations: {', '.join(s['requires'])}. Mode: {s['mode']}." for s in selected)
            prompt = ("Relevant CALLIE skills:\n" + context +
              "\nUse these capabilities to prepare a practical result. State which integrations are missing. Never claim an external action occurred unless confirmed. Get explicit approval before sending messages, booking, or contacting prospects.\nUSER REQUEST: " + clean)
            return ai_reply(session_id, prompt)
        return ai_reply(session_id, clean)
    except requests.RequestException:
        log.exception("AI provider request failed")
        return "I couldn't reach the AI service. Please try again."
    except Exception:
        log.exception("CALLIE response failed")
        return "Something went wrong while processing that. Please try again."

@app.get("/api/skills")
def list_skills():
    return jsonify(agent="CALLIE", skills=SKILLS,
      note="External execution requires the listed provider integrations and credentials.")

@app.post("/api/agent")
def unified_agent():
    data = request.get_json(silent=True) or {}
    message = str(data.get("message", "")).strip()
    session_id = str(data.get("session_id", "web-agent"))[:80]
    if not message:
        return jsonify(error="Message is empty"), 400
    selected = detect_skills(message)
    context = "\n".join(f"- {s['name']}: {s['description']} Integrations: {', '.join(s['requires'])}. Mode: {s['mode']}." for s in selected)
    prompt = ("You are CALLIE, one coordinated business operations agent. " +
      "Produce useful drafts and plans; state missing integrations. Never fabricate data or claim an external action ran. " +
      "Get explicit approval before sending messages, booking, or contacting leads.\n" +
      ("Relevant skills:\n" + context + "\n" if context else "") + "USER REQUEST: " + message)
    try:
        return jsonify(reply=ai_reply(session_id, prompt), matched_skills=[s["id"] for s in selected])
    except requests.RequestException:
        log.exception("Unified agent provider request failed")
        return jsonify(error="AI provider unavailable. Check Render environment configuration."), 503
    except Exception:
        log.exception("Unified agent request failed")
        return jsonify(error="CALLIE could not process this request."), 500

# CALLIE_ZAPIER_BRIDGE
ZAPIER_WEBHOOK_URL = os.getenv("ZAPIER_WEBHOOK_URL", "").strip()
CALLIE_AUTOMATION_SECRET = os.getenv("CALLIE_AUTOMATION_SECRET", "")

@app.get("/api/automations/status")
def automation_status():
    return jsonify(provider="zapier", configured=bool(ZAPIER_WEBHOOK_URL and CALLIE_AUTOMATION_SECRET),
                   requires=["ZAPIER_WEBHOOK_URL", "CALLIE_AUTOMATION_SECRET"])

@app.post("/api/automations/trigger")
def automation_trigger():
    if not CALLIE_AUTOMATION_SECRET or not hmac.compare_digest(
        request.headers.get("Authorization", ""), "Bearer " + CALLIE_AUTOMATION_SECRET
    ):
        return jsonify(error="unauthorized"), 401
    if not ZAPIER_WEBHOOK_URL:
        return jsonify(error="Zapier webhook is not configured"), 503
    data = request.get_json(silent=True) or {}
    event = str(data.get("event", "")).strip()
    payload = data.get("payload", {})
    if not event or len(event) > 80 or not isinstance(payload, dict):
        return jsonify(error="Provide an event (max 80 chars) and an object payload"), 400
    try:
        result = requests.post(ZAPIER_WEBHOOK_URL,
            json={"source": "CALLIE", "event": event, "payload": payload},
            headers={"X-CALLIE-Source": "CALLIE"}, timeout=20)
        result.raise_for_status()
        return jsonify(ok=True, provider="zapier", status_code=result.status_code), 202
    except requests.RequestException:
        log.exception("Zapier webhook delivery failed")
        return jsonify(error="Zapier webhook delivery failed"), 502

@app.get("/")
def home():
    from flask import send_from_directory
    return send_from_directory(os.path.dirname(os.path.abspath(__file__)), "index.html")

@app.get("/health")
def health():
    return jsonify(service="CALLIE",status="ok",telegram_configured=bool(TOKEN),
      ai_configured=bool((GEMINI_API_KEY and AI_PROVIDER == "gemini") or OPENAI_API_KEY),provider=("gemini" if GEMINI_API_KEY and AI_PROVIDER == "gemini" else ("openai" if OPENAI_API_KEY else None)),model=AI_MODEL if AI_PROVIDER == "gemini" else OPENAI_MODEL)

@app.get("/manifest.webmanifest")
def manifest():
    return jsonify(name="CALLIE Assistant",short_name="CALLIE",start_url="/",display="standalone",
      background_color="#0b1020",theme_color="#111827",
      description="Your strategic personal assistant.",
      icons=[{"src":"/icon.svg","sizes":"any","type":"image/svg+xml","purpose":"any maskable"}])

@app.get("/icon.svg")
def icon():
    return Response('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512"><rect width="512" height="512" rx="110" fill="#101827"/><circle cx="256" cy="256" r="154" fill="none" stroke="#71d7ff" stroke-width="18"/><path d="M330 170a112 112 0 1 0 0 172" fill="none" stroke="#71d7ff" stroke-width="28" stroke-linecap="round"/><circle cx="256" cy="256" r="28" fill="#71d7ff"/></svg>',mimetype="image/svg+xml")

@app.get("/sw.js")
def service_worker():
    return Response(SERVICE_WORKER, mimetype="application/javascript")

@app.post("/api/chat")
def web_chat():
    data=request.get_json(silent=True) or {}
    message=str(data.get("message","")).strip()
    session_id=str(data.get("session_id",""))[:80]
    if not message: return jsonify(error="Message is empty"),400
    if not session_id: return jsonify(error="Session is missing"),400
    return jsonify(reply=callie_reply(session_id,message))

def telegram_voice_to_text(file_id):
    meta = requests.get(f"{TELEGRAM_API}/getFile", params={"file_id": file_id}, timeout=20)
    meta.raise_for_status()
    file_path = meta.json()["result"]["file_path"]
    audio = requests.get(f"https://api.telegram.org/file/bot{TOKEN}/{file_path}", timeout=45)
    audio.raise_for_status()
    mime = "audio/ogg" if file_path.lower().endswith((".oga", ".ogg")) else "audio/mpeg"
    contents = [{"role":"user","parts":[
        {"text":"Listen to this voice message, understand the spoken request, and answer it directly. If unclear, ask one concise question."},
        {"inline_data":{"mime_type":mime,"data":base64.b64encode(audio.content).decode("ascii")}}
    ]}]
    return gemini_generate(contents)

@app.post("/telegram/webhook")
def telegram_webhook():
    if WEBHOOK_SECRET and request.headers.get("X-Telegram-Bot-Api-Secret-Token")!=WEBHOOK_SECRET:
        return jsonify(error="unauthorized"),401
    update=request.get_json(silent=True) or {}
    message=update.get("message") or update.get("edited_message") or {}
    chat_id=(message.get("chat") or {}).get("id")
    text=message.get("text","")
    voice=(message.get("voice") or message.get("audio") or {})
    if chat_id and (text or voice.get("file_id")):
        try:
            answer = (telegram_voice_to_text(voice["file_id"])
                      if voice.get("file_id") and GEMINI_API_KEY
                      else callie_reply(chat_id,text or "Voice understanding requires GEMINI_API_KEY."))
            telegram_send(chat_id,answer)
        except Exception:
            log.exception("Telegram update failed")
            return jsonify(ok=False),500
    return jsonify(ok=True)

def configure_webhook():
    if not TOKEN or not PUBLIC_URL:
        log.warning("Telegram webhook not configured: token or Render URL missing")
        return
    payload={"url":f"{PUBLIC_URL}/telegram/webhook"}
    if WEBHOOK_SECRET: payload["secret_token"]=WEBHOOK_SECRET
    try:
        r=requests.post(f"{TELEGRAM_API}/setWebhook",json=payload,timeout=20)
        r.raise_for_status()
        log.info("Telegram webhook configured")
    except Exception: log.exception("Could not configure Telegram webhook")

PWA_HTML = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><meta name="theme-color" content="#111827"><link rel="manifest" href="/manifest.webmanifest"><title>CALLIE</title><style>
*{box-sizing:border-box}body{margin:0;background:#0b1020;color:#edf4ff;font:16px system-ui;min-height:100vh}.wrap{max-width:760px;margin:auto;padding:22px 16px 40px}.top{display:flex;align-items:center;gap:12px;margin:10px 0 22px}.orb{width:48px;height:48px;border:2px solid #71d7ff;border-radius:50%;display:grid;place-items:center;color:#71d7ff;font-size:25px}.sub{color:#9baec6;font-size:13px}.panel{background:#121c2d;border:1px solid #26364d;border-radius:18px;padding:16px}.status{color:#85e0b2;font-size:13px;margin-bottom:12px}.chat{height:min(58vh,560px);overflow:auto;display:flex;flex-direction:column;gap:12px;padding:6px 0 14px}.bubble{padding:12px 14px;border-radius:15px;max-width:88%;white-space:pre-wrap;line-height:1.45}.bot{background:#1c2b40;align-self:flex-start}.user{background:#14516a;align-self:flex-end}.controls{display:flex;gap:8px}.controls input{min-width:0;flex:1;background:#0b1422;border:1px solid #31455e;border-radius:12px;color:white;padding:13px;font-size:16px}.btn{background:#1b7897;color:white;border:0;border-radius:12px;padding:12px 15px;font-weight:650}.btn.secondary{background:#26364d}.hint{color:#8ea1ba;font-size:12px;margin-top:12px}button:disabled{opacity:.5}</style></head><body><main class="wrap"><header class="top"><div class="orb">C</div><div><h2 style="margin:0;letter-spacing:3px">CALLIE</h2><div class="sub">Personal strategic assistant</div></div></header><section class="panel"><div class="status" id="status">● Connecting…</div><div class="chat" id="chat" aria-live="polite"><div class="bubble bot">CALLIE ready. What are we working on?</div></div><form id="form" class="controls"><input id="message" autocomplete="off" placeholder="Give me an objective…" aria-label="Message"><button class="btn" id="send">Send</button><button class="btn secondary" type="button" id="mic" aria-label="Voice input">🎙</button><button class="btn secondary" type="button" id="speak" aria-label="Toggle spoken replies">🔊 Off</button></form><div class="hint">Voice input depends on browser support and permission. For installation, use your browser menu → Add to Home screen. Offline mode keeps this interface available; AI replies require internet.</div></section></main><script>
const chat=document.getElementById('chat'),form=document.getElementById('form'),input=document.getElementById('message'),send=document.getElementById('send'),statusEl=document.getElementById('status');
const session=(()=>{let s=sessionStorage.getItem('callie_session');if(!s){s=(crypto.randomUUID?crypto.randomUUID():String(Date.now())+Math.random());sessionStorage.setItem('callie_session',s)}return s})();
function add(text,who){const d=document.createElement('div');d.className='bubble '+who;d.textContent=text;chat.appendChild(d);chat.scrollTop=chat.scrollHeight}
async function status(){try{const r=await fetch('/health');const j=await r.json();statusEl.textContent='● Backend online · AI '+(j.ai_configured?'connected':'not configured');}catch{statusEl.textContent='● Offline interface · reconnect for AI replies'}}
status();if('serviceWorker'in navigator)navigator.serviceWorker.register('/sw.js').catch(()=>{});
form.addEventListener('submit',async e=>{e.preventDefault();const msg=input.value.trim();if(!msg)return;add(msg,'user');input.value='';send.disabled=true;try{const r=await fetch('/api/chat',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({message:msg,session_id:session})});const j=await r.json();add(j.reply||j.error||'No response','bot');speak(j.reply||j.error||'No response')}catch{add('I am offline. Your message was not sent. Reconnect and try again.','bot')}finally{send.disabled=false;input.focus()}});
let speakReplies=false;const speakBtn=document.getElementById('speak');speakBtn.addEventListener('click',()=>{speakReplies=!speakReplies;speakBtn.textContent=speakReplies?'🔊 On':'🔊 Off';if(!speakReplies&&'speechSynthesis'in window)speechSynthesis.cancel()});
function speak(text){if(!speakReplies||!('speechSynthesis'in window))return;speechSynthesis.cancel();const u=new SpeechSynthesisUtterance(text);u.lang='en-NG';speechSynthesis.speak(u)}
const SR=window.SpeechRecognition||window.webkitSpeechRecognition,mic=document.getElementById('mic');if(!SR){mic.disabled=true;mic.title='Voice recognition not supported in this browser'}else{mic.addEventListener('click',()=>{const rec=new SR();rec.lang='en-NG';rec.interimResults=false;rec.onresult=e=>{input.value=e.results[0][0].transcript;input.focus()};rec.onerror=()=>add('Voice input could not start. Check microphone permission.','bot');rec.start()})}
</script></body></html>"""

SERVICE_WORKER = """const CACHE='callie-shell-v1';const SHELL=['/','/manifest.webmanifest','/icon.svg'];self.addEventListener('install',e=>e.waitUntil(caches.open(CACHE).then(c=>c.addAll(SHELL))));self.addEventListener('activate',e=>e.waitUntil(self.clients.claim()));self.addEventListener('fetch',e=>{if(e.request.method!=='GET'||new URL(e.request.url).origin!==location.origin)return;e.respondWith(fetch(e.request).then(r=>{if(r.ok){const copy=r.clone();caches.open(CACHE).then(c=>c.put(e.request,copy))}return r}).catch(()=>caches.match(e.request).then(r=>r||caches.match('/'))))});"""

configure_webhook()
if __name__=="__main__":
    app.run(host="0.0.0.0",port=int(os.getenv("PORT","10000")))
