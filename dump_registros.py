import sqlite3, json, os
DB = os.path.join(os.path.dirname(__file__), 'registros.db')
OUT = os.path.join(os.path.dirname(__file__), 'dump.json')
if not os.path.exists(DB):
    print('DB not found:', DB)
    raise SystemExit(1)
conn = sqlite3.connect(DB)
cur = conn.execute('SELECT * FROM registros')
cols = [c[0] for c in cur.description] if cur.description else []
rows = [dict(zip(cols, r)) for r in cur.fetchall()]
with open(OUT, 'w', encoding='utf-8') as f:
    json.dump(rows, f, ensure_ascii=False, indent=2)
print('dump.json written,', len(rows))
conn.close()
