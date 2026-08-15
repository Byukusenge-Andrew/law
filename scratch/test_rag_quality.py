import sys
sys.path.insert(0, ".")
from rag_engine import BM25Retriever

r = BM25Retriever()

# Test 1: annual accounts deadline
print("=== Test 1: Annual accounts deadline ===")
results = r.retrieve("deadline for filing annual accounts Rwanda", top_k=3, mode="bm25", country_filter="Rwanda")
for x in results:
    print(f"Score: {x['score']:.2f} | {x['content'][:200]}\n")

# Test 2: narrative situation (tests synonym expansion)
print("=== Test 2: Employer terminating employee Kenya ===")
results2 = r.retrieve("my boss terminated me without notice Kenya", top_k=3, mode="bm25", country_filter="Kenya")
for x in results2:
    print(f"Score: {x['score']:.2f} | {x['content'][:200]}\n")

# Test 3: share transfer Rwanda
print("=== Test 3: Share transfer Rwanda ===")
results3 = r.retrieve("How are shares transferred in a Rwandan company", top_k=3, mode="bm25", country_filter="Rwanda")
for x in results3:
    print(f"Score: {x['score']:.2f} | {x['content'][:200]}\n")
