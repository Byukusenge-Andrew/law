import sqlite3

conn = sqlite3.connect("data/legal_kb.db")
cursor = conn.cursor()

# Search for chunks related to annual accounts or filing deadline
cursor.execute("SELECT id, content FROM chunks WHERE country = 'Rwanda' AND content LIKE '%annual%' AND (content LIKE '%accounts%' OR content LIKE '%file%' OR content LIKE '%filing%')")
rows = cursor.fetchall()
print(f"Found {len(rows)} matching chunks.")
for idx, (cid, content) in enumerate(rows[:10]):
    print(f"\n--- Chunk {cid} ---")
    print(content[:300])
