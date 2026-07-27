import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from rag_engine import BM25Retriever

retriever = BM25Retriever()

query = "What is the deadline for filing annual accounts under the Law Governing Companies"

print("=== BM25 Mode ===")
results_bm25 = retriever.retrieve(query, top_k=5, mode="bm25", country_filter="Rwanda")
for r in results_bm25:
    print(f"ID {r['chunk_id']} (Score: {r['score']}): {r['content'][:150]}...\n")

if os.path.exists("data/legal_kb.db"):
    print("=== Hybrid / Semantic Mode ===")
    try:
        results_hybrid = retriever.retrieve(query, top_k=5, mode="hybrid", country_filter="Rwanda")
        for r in results_hybrid:
            print(f"ID {r['chunk_id']} (Score: {r['score']}): {r['content'][:150]}...\n")
    except Exception as e:
        print("Hybrid error:", e)
