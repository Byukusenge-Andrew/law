import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from rag_engine import BM25Retriever

retriever = BM25Retriever()
results = retriever.retrieve(
    query="How are shares transferred in a Rwandan company?",
    top_k=4,
    mode="bm25",
    country_filter="Rwanda"
)

print(f"Retrieved {len(results)} chunks:")
for i, r in enumerate(results, 1):
    print(f"\n--- Result {i} (Score: {r['score']}, Source: {r['source']}) ---")
    print(r['content'])
