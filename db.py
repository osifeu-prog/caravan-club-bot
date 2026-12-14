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

def get_all_bookings_list():
    if not USE_PG: return None
    conn = get_conn(); cur = conn.cursor()
    cur.execute('SELECT data FROM bookings ORDER BY id')
    rows = cur.fetchall()
    cur.close(); conn.close()
    return [r[0] for r in rows]

def save_all_bookings_list(bookings):
    if not USE_PG: return False
    if not isinstance(bookings, list): return False
    conn = get_conn(); cur = conn.cursor()
    keep = set()
    for b in bookings:
        if not isinstance(b, dict): continue
        bid = str(b.get('id', ''))
        if not bid: continue
        keep.add(bid)
        cur.execute('INSERT INTO bookings (id, data) VALUES (%s, %s) ON CONFLICT (id) DO UPDATE SET data=EXCLUDED.data, updated_at=NOW()', (bid, json.dumps(b, ensure_ascii=False)))
    # delete bookings removed from list (cancelled)
    if keep:
        cur.execute('DELETE FROM bookings WHERE id NOT IN (' + ','.join(['%s']*len(keep)) + ')', tuple(keep))
    else:
        cur.execute('DELETE FROM bookings')
    conn.commit()
    cur.close(); conn.close()
    return True

def get_all_blocked_dates(oid=None):
    if not USE_PG: return None
    conn = get_conn(); cur = conn.cursor()
    blocked = set()
    # 1. גלובלי - שמור כשורת owners מיוחדת עם id='__global_blocked__'
    cur.execute("SELECT data FROM owners WHERE id='__global_blocked__'")
    r = cur.fetchone()
    if r and r[0]:
        data = r[0]
        if isinstance(data, dict):
            blocked.update(data.get("blocked", []))
        elif isinstance(data, list):
            blocked.update(data)
    # 2. פר-בעל
    if oid:
        cur.execute("SELECT data FROM owners WHERE id=%s", (str(oid),))
        r = cur.fetchone()
        if r and r[0]:
            blocked.update(r[0].get("blocked", []) or [])
    else:
        cur.execute("SELECT data FROM owners")
        for row in cur.fetchall():
            if row[0]:
                blocked.update(row[0].get("blocked", []) or [])
    # 3. הזמנות APPROVED / PENDING
    cur.execute("SELECT data FROM bookings")
    for row in cur.fetchall():
        b = row[0] or {}
        if str(b.get("status", "")).strip().upper() in ("APPROVED", "PENDING", "CONFIRMED", "PENDING_APPROVAL", "AWAITING_PAYMENT", "LOCKED", "ממתין", "מאושר"):
            if oid and b.get("caravan_id") and str(b.get("caravan_id")) != str(oid):
                continue
            for d in b.get("dates", []) or []:
                blocked.add(str(d))
    cur.close(); conn.close()
    return blocked

def upsert_booking(b):
    if not USE_PG: return False
    if not isinstance(b, dict): return False
    bid = str(b.get('id', ''))
    if not bid: return False
    conn = get_conn(); cur = conn.cursor()
    cur.execute('INSERT INTO bookings (id, data) VALUES (%s, %s) ON CONFLICT (id) DO UPDATE SET data=EXCLUDED.data, updated_at=NOW()', (bid, json.dumps(b, ensure_ascii=False)))
    conn.commit(); cur.close(); conn.close()
    return True

def delete_booking_pg(bid):
    if not USE_PG: return False
    conn = get_conn(); cur = conn.cursor()
    cur.execute('DELETE FROM bookings WHERE id=%s', (str(bid),))
    conn.commit(); cur.close(); conn.close()
    return True

def get_bookings_count():
    if not USE_PG: return None
    conn = get_conn(); cur = conn.cursor()
    cur.execute('SELECT COUNT(*) FROM bookings')
    r = cur.fetchone()
    cur.close(); conn.close()
    return r[0] if r else 0
