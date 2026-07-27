import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from rag_engine import BM25Retriever

retriever = BM25Retriever()
results = retriever.retrieve(
    query="What is the deadline for filing annual accounts under the Law Governing Companies",
    top_k=5,
    mode="bm25",
    country_filter="Rwanda"
)

print(f"Retrieved {len(results)} chunks:")
for i, r in enumerate(results, 1):
    print(f"\n--- Result {i} (Chunk ID: {r['chunk_id']}, Score: {r['score']}) ---")
    print(r['content'][:300])
