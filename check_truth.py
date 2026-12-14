import db
c = db.get_conn()
cur = c.cursor()
for t in ['users','bookings','owners','points']:
    cur.execute(f'SELECT COUNT(*) FROM {t}')
    print(t, cur.fetchone()[0])
