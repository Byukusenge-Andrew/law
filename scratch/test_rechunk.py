import os
import sys

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from rag_engine import BM25Retriever

test_db = "scratch/test_kb.db"
if os.path.exists(test_db):
    os.remove(test_db)

retriever = BM25Retriever(db_path=test_db)

print("Indexing Rwanda company law with 350-word chunks...")
retriever.index_document(
    "raw_legislation/Rwanda/en/LAW N 007_2021 OF 05_02_2021   GOVERNING COMPANIES.pdf",
    chunk_size_words=350,
    overlap_words=75,
    country="Rwanda",
    language="en"
)

query = "What is the deadline for filing annual accounts under the Law Governing Companies"
print(f"\nQuerying: '{query}'")
results = retriever.retrieve(query, top_k=5, mode="bm25", country_filter="Rwanda")

print(f"\nRetrieved {len(results)} chunks:")
for i, r in enumerate(results, 1):
    print(f"\n--- Result {i} (Chunk ID: {r['chunk_id']}, Score: {r['score']}) ---")
    print(r['content'][:400])
