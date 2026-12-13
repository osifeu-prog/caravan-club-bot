import os, json
try:
    import psycopg2
    import psycopg2.extras
    HAS_PG = True
except ImportError:
    HAS_PG = False

DATABASE_URL = os.getenv("DATABASE_URL", "")
USE_PG = bool(DATABASE_URL and HAS_PG)

def get_conn():
    if not USE_PG:
        return None
    conn = psycopg2.connect(DATABASE_URL)
    conn.autocommit = True
    return conn

def init_db():
    """יוצר טבלאות אם אין - רץ פעם אחת בהפעלה"""
    if not USE_PG:
        print("DB: JSON mode (no DATABASE_URL)")
        return False
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
    CREATE TABLE IF NOT EXISTS bookings (
        id TEXT PRIMARY KEY,
        data JSONB NOT NULL,
        updated_at TIMESTAMPTZ DEFAULT NOW()
    );
    CREATE TABLE IF NOT EXISTS users (
        id TEXT PRIMARY KEY,
        data JSONB NOT NULL,
        updated_at TIMESTAMPTZ DEFAULT NOW()
    );
    CREATE TABLE IF NOT EXISTS owners (
        id TEXT PRIMARY KEY,
        data JSONB NOT NULL,
        updated_at TIMESTAMPTZ DEFAULT NOW()
    );
    CREATE TABLE IF NOT EXISTS points (
        id TEXT PRIMARY KEY,
        data JSONB NOT NULL,
        updated_at TIMESTAMPTZ DEFAULT NOW()
    );
    """)
    cur.close(); conn.close()
    print("DB: Postgres ready")
    return True

if __name__ == "__main__":
    print(f"USE_PG={USE_PG} HAS_PG={HAS_PG} DATABASE_URL={'set' if DATABASE_URL else 'empty'}")
    init_db()

def get_all_users_dict():
    """מחזיר dict {id_str: data} מ-Postgres"""
    if not USE_PG: return None
    conn = get_conn(); cur = conn.cursor()
    cur.execute('SELECT id, data FROM users')
    out = {str(r[0]): r[1] for r in cur.fetchall()}
    cur.close(); conn.close()
    return out

def save_all_users_dict(users):
    """כותב dict מלא ל-Postgres - upsert"""
    if not USE_PG: return False
    conn = get_conn(); cur = conn.cursor()
    for k, v in users.items():
        cur.execute('INSERT INTO users (id, data) VALUES (%s, %s) ON CONFLICT (id) DO UPDATE SET data=EXCLUDED.data, updated_at=NOW()', (str(k), json.dumps(v, ensure_ascii=False)))
    cur.close(); conn.close()
    return True

def get_user(uid):
    if not USE_PG: return None
    conn = get_conn(); cur = conn.cursor()
    cur.execute('SELECT data FROM users WHERE id=%s', (str(uid),))
    r = cur.fetchone()
    cur.close(); conn.close()
    return r[0] if r else None

def save_user(uid, data):
    if not USE_PG: return False
    conn = get_conn(); cur = conn.cursor()
    cur.execute('INSERT INTO users (id, data) VALUES (%s, %s) ON CONFLICT (id) DO UPDATE SET data=EXCLUDED.data, updated_at=NOW()', (str(uid), json.dumps(data, ensure_ascii=False)))
    cur.close(); conn.close()
    return True

def get_all_owners_dict():
    if not USE_PG: return None
    conn = get_conn(); cur = conn.cursor()
    cur.execute('SELECT id, data FROM owners')
    out = {str(r[0]): r[1] for r in cur.fetchall()}
    cur.close(); conn.close()
    return out

def save_all_owners_dict(owners):
    if not USE_PG: return False
    conn = get_conn(); cur = conn.cursor()
    for k, v in owners.items():
        cur.execute('INSERT INTO owners (id, data) VALUES (%s, %s) ON CONFLICT (id) DO UPDATE SET data=EXCLUDED.data, updated_at=NOW()', (str(k), json.dumps(v, ensure_ascii=False)))
    cur.close(); conn.close()
    return True

def get_owner(uid):
    if not USE_PG: return None
    conn = get_conn(); cur = conn.cursor()
    cur.execute('SELECT data FROM owners WHERE id=%s', (str(uid),))
    r = cur.fetchone()
    cur.close(); conn.close()
    return r[0] if r else None

def save_owner(uid, data):
    if not USE_PG: return False
    conn = get_conn(); cur = conn.cursor()
    cur.execute('INSERT INTO owners (id, data) VALUES (%s, %s) ON CONFLICT (id) DO UPDATE SET data=EXCLUDED.data, updated_at=NOW()', (str(uid), json.dumps(data, ensure_ascii=False)))
    cur.close(); conn.close()
    return True
