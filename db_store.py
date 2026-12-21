import os, threading
import psycopg2
from psycopg2.extras import RealDictCursor

_lock = threading.Lock()
_ready = False
_fallback = {}
_fallback_lock = threading.Lock()

def _connect():
    url = os.getenv("DATABASE_URL", "").strip()
    if not url:
        raise RuntimeError("DATABASE_URL is not configured")
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    return psycopg2.connect(url, connect_timeout=8, sslmode=os.getenv("DB_SSLMODE", "require"))

def init_db():
    global _ready
    if _ready: return
    with _lock:
        if _ready: return
        conn = _connect()
        try:
            with conn.cursor() as cur:
                cur.execute("""
                CREATE TABLE IF NOT EXISTS callie_users (
                    id BIGSERIAL PRIMARY KEY, external_id TEXT UNIQUE,
                    display_name TEXT, created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                );
                CREATE TABLE IF NOT EXISTS callie_conversations (
                    id BIGSERIAL PRIMARY KEY, session_id TEXT UNIQUE NOT NULL,
                    user_id BIGINT REFERENCES callie_users(id) ON DELETE SET NULL,
                    title TEXT NOT NULL DEFAULT 'New conversation',
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(), updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                );
                CREATE TABLE IF NOT EXISTS callie_messages (
                    id BIGSERIAL PRIMARY KEY,
                    conversation_id BIGINT NOT NULL REFERENCES callie_conversations(id) ON DELETE CASCADE,
                    role TEXT NOT NULL CHECK (role IN ('user','assistant','system')),
                    content TEXT NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                );
                CREATE INDEX IF NOT EXISTS callie_messages_conversation_idx ON callie_messages(conversation_id, created_at);
                CREATE TABLE IF NOT EXISTS callie_settings (
                    key TEXT PRIMARY KEY, value JSONB NOT NULL DEFAULT '{}'::jsonb,
                    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                );
                CREATE TABLE IF NOT EXISTS callie_usage (
                    id BIGSERIAL PRIMARY KEY, session_id TEXT NOT NULL, provider TEXT, model TEXT,
                    input_chars INTEGER NOT NULL DEFAULT 0, output_chars INTEGER NOT NULL DEFAULT 0,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                );
                """)
            conn.commit()
            _ready = True
        finally: conn.close()

def _conversation(cur, session_id):
    cur.execute("""INSERT INTO callie_conversations(session_id) VALUES (%s)
      ON CONFLICT(session_id) DO UPDATE SET updated_at=NOW() RETURNING id""", (str(session_id)[:120],))
    return cur.fetchone()[0]

def load_history(session_id, limit=12):
    try:
        init_db()
        conn = _connect()
    except Exception:
        with _fallback_lock:
            return list(_fallback.get(str(session_id), []))[-int(limit):]
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("""SELECT m.role,m.content FROM callie_messages m
              JOIN callie_conversations c ON c.id=m.conversation_id
              WHERE c.session_id=%s ORDER BY m.created_at DESC,m.id DESC LIMIT %s""",
              (str(session_id)[:120], int(limit)))
            return [{"role":r["role"],"content":r["content"]} for r in reversed(cur.fetchall())]
    finally: conn.close()

def save_exchange(session_id, user_text, assistant_text, provider=None, model=None):
    try:
        init_db()
        conn = _connect()
    except Exception:
        with _fallback_lock:
            items = _fallback.setdefault(str(session_id), [])
            items.extend([{"role":"user","content":user_text},{"role":"assistant","content":assistant_text}])
            _fallback[str(session_id)] = items[-12:]
        return
    try:
        with conn.cursor() as cur:
            cid = _conversation(cur, session_id)
            cur.execute("""INSERT INTO callie_messages(conversation_id,role,content)
              VALUES (%s,'user',%s),(%s,'assistant',%s)""", (cid,user_text,cid,assistant_text))
            cur.execute("""INSERT INTO callie_usage(session_id,provider,model,input_chars,output_chars)
              VALUES (%s,%s,%s,%s,%s)""", (str(session_id)[:120],provider,model,len(user_text),len(assistant_text)))
            cur.execute("""UPDATE callie_conversations SET
              title=CASE WHEN title='New conversation' THEN LEFT(%s,80) ELSE title END,
              updated_at=NOW() WHERE id=%s""", (user_text.replace("\n"," "),cid))
        conn.commit()
    finally: conn.close()

def list_conversations(limit=30):
    init_db()
    conn = _connect()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("""SELECT c.session_id,c.title,c.created_at,c.updated_at,
              (SELECT COUNT(*) FROM callie_messages m WHERE m.conversation_id=c.id) AS message_count
              FROM callie_conversations c ORDER BY c.updated_at DESC LIMIT %s""", (int(limit),))
            return [dict(r) for r in cur.fetchall()]
    finally: conn.close()
