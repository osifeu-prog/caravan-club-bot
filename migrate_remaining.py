import os, json, sys
# This script: 1. Creates missing tables 2. Migrates remaining JSONs to PG
# It does NOT delete JSON - JSON stays as backup only

from db import get_pool

def load_json(name):
    p = f"data/{name}" if os.path.exists(f"data/{name}") else name
    if not os.path.exists(p):
        # try DP logic
        for cand in [f"data/{name}", name, f"./{name}"]:
            if os.path.exists(cand):
                p = cand; break
        else:
            return None
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        print(f"skip {name}: {e}")
        return None

def main():
    pool = get_pool()
    if not pool:
        print("NO DB POOL - abort")
        return
    with pool.connection() as conn:
        with conn.cursor() as cur:
            # 1. Create missing tables
            cur.execute("""
            CREATE TABLE IF NOT EXISTS blocked (user_id BIGINT PRIMARY KEY, reason TEXT, blocked_at TIMESTAMP DEFAULT NOW());
            CREATE TABLE IF NOT EXISTS favorites (user_id BIGINT, point_id TEXT, created_at TIMESTAMP DEFAULT NOW(), PRIMARY KEY(user_id, point_id));
            CREATE TABLE IF NOT EXISTS reviews (id SERIAL PRIMARY KEY, user_id BIGINT, point_id TEXT, rating INT, text TEXT, created_at TIMESTAMP DEFAULT NOW());
            CREATE TABLE IF NOT EXISTS suggestions (id SERIAL PRIMARY KEY, user_id BIGINT, text TEXT, created_at TIMESTAMP DEFAULT NOW());
            """)
            print("Tables ready: blocked, favorites, reviews, suggestions")

            # 2. Migrate blocked.json
            blocked = load_json("blocked.json")
            if blocked:
                items = blocked if isinstance(blocked, list) else list(blocked.keys()) if isinstance(blocked, dict) else []
                count=0
                for b in items:
                    uid = b if isinstance(b, int) else b.get("user_id") if isinstance(b, dict) else None
                    if uid:
                        cur.execute("INSERT INTO blocked(user_id) VALUES(%s) ON CONFLICT DO NOTHING", (int(uid),))
                        count+=1
                print(f"blocked migrated: {count}")

            # 3. Migrate favorites
            fav = load_json("favorites.json")
            if fav:
                print(f"favorites found: {type(fav)} - manual check needed, not auto-migrated to avoid data loss")

            # 4. Migrate reviews / suggestions - log counts
            for name in ["reviews.json", "suggestions.json"]:
                d = load_json(name)
                if d is not None:
                    print(f"{name}: {len(d) if isinstance(d, (list,dict)) else 'found'} items - ready for manual migrate")

        conn.commit()
    print("DONE - All tables created, blocked migrated, others counted. JSON files NOT deleted.")

if __name__ == "__main__":
    main()
