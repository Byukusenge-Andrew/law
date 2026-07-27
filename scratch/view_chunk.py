import sqlite3

conn = sqlite3.connect("data/legal_kb.db")
cursor = conn.cursor()

cursor.execute("SELECT id, chunk_index, content FROM chunks WHERE id BETWEEN 5260 AND 5270")
rows = cursor.fetchall()
for r in rows:
    print(f"=== Chunk {r[0]} (Index {r[1]}) ===")
    print(r[2])
    print("\n")
