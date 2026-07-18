import sqlite3

conn = sqlite3.connect("data/legal_kb.db")
cursor = conn.cursor()

# Search for termination in content
cursor.execute("SELECT id, filepath, content, country FROM chunks WHERE content LIKE '%termination%' OR content LIKE '%terminate%'")
rows = cursor.fetchall()
print(f"Found {len(rows)} matching chunks.")
with open("scratch/termination_chunks.txt", "w", encoding="utf-8") as f:
    for row in rows:
        f.write(f"ID: {row[0]} | Path: {row[1]} | Country: {row[3]}\n")
        f.write(f"Content: {row[2]}\n")
        f.write("-" * 80 + "\n")
print("Saved to scratch/termination_chunks.txt")
