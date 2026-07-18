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

context_str = "\n".join([f"[Source: {r['source']} — Country: {r.get('country', 'Global')}] {r['content']}" for r in results])
print("--- Context ---")
print(context_str[:500] + "...")
print("---------------\n")

# Prepare system prompt matching app.py
system_prompt = (
    "You are Rights Navigator, a comprehensive and expert offline legal compliance assistant for Africa. "
    "Your task is to provide detailed, concrete, and comprehensive answers to the user query "
    "based ONLY on the provided legal contexts below. "
    "Do NOT use short forms, brief summaries, or sentence fragments. Instead, write full, professional legal "
    "explanations. When answering, follow this exact structure to ensure completeness:\n"
    "1. GENERAL RULE: State the general legal rule directly answering the query, citing the specific Law name and Article/Section if available in the context.\n"
    "2. DETAILED REQUIREMENTS & PROCEDURES: Enumerate all specific conditions, steps, or documents required as specified in the context.\n"
    "3. EXCEPTIONS & ADDITIONAL DETAILS: List any exceptions, penalties, or additional related provisions mentioned in the context.\n"
    "4. LEGAL CONSEQUENCES: Explain the implications or final outcome of the procedure.\n\n"
    "Use complete, formal sentences and make the response highly detailed. "
    "If the context does not contain information directly relevant to the question (for example, if the query is about "
    "labour/termination rights but the context only contains company registration/shares/directors rules), "
    "you MUST state: 'I don't have reliable information on this in my current knowledge base. My database currently covers: "
    "Kenyan labour law, Nigerian labour/CAMA laws, and Rwandan companies/corporate laws.' "
    "Do not invent facts or make up laws. "
    "\n\nCONTEXT:\n" + context_str
)

query = "How are shares transferred in a Rwandan company?"

payload = json.dumps({
    "messages": [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": query}
    ],
    "temperature": 0.20,
    "max_tokens": 768,
    "stream": False
}).encode()

req = urllib.request.Request(
    "http://localhost:8080/v1/chat/completions",
    data=payload,
    headers={"Content-Type": "application/json"}
)

print("Sending chat request to llama-server...")
try:
    with urllib.request.urlopen(req, timeout=180) as resp:
        data = json.loads(resp.read().decode())
    full_resp = data["choices"][0]["message"]["content"].strip()
    print("--- RESPONSE ---")
    print(full_resp)
    print("----------------")
except Exception as e:
    print("Error:", e)
