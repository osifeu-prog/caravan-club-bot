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
