import sqlite3

conn = sqlite3.connect("data/legal_kb.db")
cursor = conn.cursor()

# Search for chunks from Rwanda with 'termination' or 'terminate'
cursor.execute("SELECT id, content FROM chunks WHERE country = 'Rwanda' AND (content LIKE '%terminate%' OR content LIKE '%termination%')")
rows = cursor.fetchall()
print(f"Found {len(rows)} matching chunks for Rwanda.")
for idx, (cid, content) in enumerate(rows[:5]):
    print(f"--- Chunk {cid} ---")
    print(content[:300])
