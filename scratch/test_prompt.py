import sys
import os
import json
import urllib.request

# Add workspace root to sys.path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from rag_engine import BM25Retriever
from ui.theme import SYSTEM_PROMPT

# 1. Retrieve context using BM25
retriever = BM25Retriever()
results = retriever.retrieve(
    query="How are shares transferred in a Rwandan company?",
    top_k=4,
    mode="bm25",
    country_filter="Rwanda"
)

context = "\n\n".join([f"[Source: {r['source']}] {r['content']}" for r in results])
print("--- Context ---")
print(context[:500] + "...")
print("---------------\n")

# 2. Build prompt
sys_msg = SYSTEM_PROMPT + f"\n\nRELEVANT LEGAL CONTEXT:\n{context}"
query = "How are shares transferred in a Rwandan company?"

prompt = (
    f"<|START_OF_TURN_TOKEN|><|SYSTEM_TOKEN|>{sys_msg}<|END_OF_TURN_TOKEN|>"
    f"<|START_OF_TURN_TOKEN|><|USER_TOKEN|>{query}<|END_OF_TURN_TOKEN|>"
    f"<|START_OF_TURN_TOKEN|><|CHATBOT_TOKEN|>"
)

# 3. Request
payload = json.dumps({
    "prompt": prompt,
    "n_predict": 768,
    "temperature": 0.20,
    "repeat_penalty": 1.15,
    "stop": ["<|END_OF_TURN_TOKEN|>", "<|START_OF_TURN_TOKEN|>"],
    "stream": False,
}).encode()

req = urllib.request.Request(
    "http://localhost:8080/completion",
    data=payload,
    headers={"Content-Type": "application/json"}
)

try:
    with urllib.request.urlopen(req, timeout=120) as resp:
        data = json.loads(resp.read().decode())
    full_resp = data["content"].strip()
    print("--- RESPONSE ---")
    print(full_resp)
    print("----------------")
except Exception as e:
    print("Error:", e)
