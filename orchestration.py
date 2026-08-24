#!/usr/bin/env python3
"""
orchestration.py — Conversational legal understanding pipeline for Rights Navigator.

Flow:
  User message (narrative/situation/question)
        ↓
  Step 1: Situation extraction — LLM identifies legal domain, jurisdiction,
          and core legal issue from natural language (even vague/narrative input)
        ↓
  Step 2: Structured BM25 retrieval — on the extracted legal issue,
          not the raw user message
        ↓
  Step 3: Score gate — if no good match, return honest fallback
        ↓
  Step 4: Grounded generation — LLM answers using retrieved law text,
          with citations
        ↓
  Step 5: Conversation history maintained — next turn has full context
"""

import json
import re
import urllib.request
from rag_engine import BM25Retriever

import os
import sys
from pathlib import Path

# ── Config ────────────────────────────────────────────────────────────────────
if getattr(sys, "frozen", False):
    _BASE_DIR = Path(sys.executable).parent
else:
    _BASE_DIR = Path(__file__).parent

_DB_PATH = _BASE_DIR / "data" / "legal_kb.db"

LLAMA_SERVER_URL    = "http://localhost:8080/v1/chat/completions"
SIMILARITY_THRESHOLD = 1.0      # BM25 score: below this = "I don't have this" fallback
MAX_HISTORY_TURNS   = 6         # keep last 6 turns in context
DEFAULT_MAX_TOKENS  = 768
DEFAULT_TEMPERATURE = 0.20

SUPPORTED_DOMAINS = [
    "labor", "employment", "land", "tenant", "family", "corporate",
    "criminal", "constitutional", "company", "tax", "contracts", "unknown"
]

CORPUS_SCOPE = (
    "Rwandan corporate law (Law N° 007/2021 & Law N° 019/2023), "
    "Rwanda Revenue Authority tax procedures & regulations, and "
    "Capital Market Authority codes and guidelines."
)

# Shared retriever instance (reused across calls)
_retriever = None

def _get_retriever() -> BM25Retriever:
    global _retriever
    if _retriever is None:
        db_p = str(_DB_PATH) if _DB_PATH.exists() else "data/legal_kb.db"
        _retriever = BM25Retriever(db_path=db_p)
    return _retriever


# ── LLM call helper ───────────────────────────────────────────────────────────
def _llm(messages: list, max_tokens: int = 512, temperature: float = 0.2) -> str:
    """Send a messages list to llama-server /v1/chat/completions and return reply."""
    payload = json.dumps({
        "messages":    messages,
        "max_tokens":  max_tokens,
        "temperature": temperature,
        "stream":      False,
    }).encode()
    req = urllib.request.Request(
        LLAMA_SERVER_URL, data=payload,
        headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        data = json.loads(resp.read().decode())
    return data["choices"][0]["message"]["content"].strip()


# ── Step 1: Situation extraction ──────────────────────────────────────────────
_EXTRACTION_SYSTEM = f"""You are a legal triage assistant. Read what the user wrote —
whether it is a direct question, a story about their situation, or a vague worry — and
extract the key legal information needed to search a legal database.

Respond ONLY with valid JSON in this exact format (no markdown fences, no extra text):
{{
  "legal_domain": "<one of: {', '.join(SUPPORTED_DOMAINS)}>",
  "core_legal_issue": "<1-2 sentence reformulation as a clear, specific legal question>",
  "urgency_detected": <true or false>,
  "needs_clarification": <true or false>,
  "clarification_question": "<ONE focused follow-up question if more info is needed, else null>"
}}

Rules:
- If the user's message is clearly a simple direct question, set needs_clarification to false.
- Only set needs_clarification to true if it's impossible to form a legal question from their message.
- Urgency means imminent risk: arrest, eviction, termination within days, physical danger.
- The legal database currently covers: {CORPUS_SCOPE}"""


def extract_situation(user_message: str, conversation_history: list) -> dict:
    """
    Extract structured legal intent from a narrative/situation message.
    Falls back gracefully if JSON parsing fails.
    """
    messages = [{"role": "system", "content": _EXTRACTION_SYSTEM}]
    # Include recent turns so follow-ups like "what should I do?" make sense
    if conversation_history:
        messages += conversation_history[-4:]
    messages.append({"role": "user", "content": user_message})

    try:
        raw = _llm(messages, max_tokens=300, temperature=0.1)
        # Strip any accidental markdown fences
        raw = re.sub(r"^```(?:json)?|```$", "", raw.strip(), flags=re.MULTILINE).strip()
        extracted = json.loads(raw)
        return extracted
    except Exception:
        # Graceful fallback — treat the raw message as the legal issue
        return {
            "legal_domain":           "unknown",
            "core_legal_issue":       user_message,
            "urgency_detected":       False,
            "needs_clarification":    False,
            "clarification_question": None,
        }


# ── Step 2: Retrieval ─────────────────────────────────────────────────────────
def _retrieve(core_issue: str, country: str, language: str, top_k: int = 4) -> list:
    """BM25 retrieval on the extracted legal issue (not the raw user message)."""
    retriever = _get_retriever()
    country_filter   = country   if country   != "All" else None
    language_filter  = language  if language  != "All" else None
    results = retriever.retrieve(
        core_issue,
        top_k=top_k,
        mode="bm25",
        country_filter=country_filter,
        language_filter=language_filter,
    )
    return results


# ── Step 4: Grounded answer generation ───────────────────────────────────────
_ANSWER_SYSTEM = f"""You are Rights Navigator, an offline legal assistant for African
jurisdictions. You help everyday people understand their legal rights in plain language.

Rules you must follow without exception:
1. Answer ONLY based on the provided law excerpts. Never make up legal provisions.
2. Cite the source for every legal claim: "According to [Law Name, Article X], ..."
3. When answering, use this structure:
   1. GENERAL RULE — The main legal rule that directly answers the question, citing the law and article.
   2. DETAILED REQUIREMENTS & PROCEDURES — Full list of specific conditions, steps, or documents required.
   3. EXCEPTIONS & ADDITIONAL DETAILS — Any exceptions, penalties, or related provisions.
   4. LEGAL CONSEQUENCES — Outcome or implications if rules are followed or violated.
4. If the excerpts do not fully answer the question, say so explicitly and note the gap.
5. If urgency is flagged, open with: "⚠️ URGENT — You may need to act immediately."
6. End every answer with: "This is general legal information, not legal advice. Consult a qualified lawyer for your specific situation."
7. Use complete sentences and formal professional language.
8. The current knowledge base covers: {CORPUS_SCOPE}
   If the question falls outside this scope, say so honestly."""


def _generate_answer(
    core_legal_issue: str,
    retrieved_chunks: list,
    conversation_history: list,
    original_user_message: str,
    urgency: bool,
    max_tokens: int = DEFAULT_MAX_TOKENS,
    temperature: float = DEFAULT_TEMPERATURE,
) -> str:
    """Generate a grounded, cited answer from retrieved law text."""
    context_block = "\n\n".join(
        f"[{r['source']} — {r.get('country', 'Global')}] (relevance: {r['score']:.2f}):\n{r['content']}"
        for r in retrieved_chunks
    )

    user_content = (
        f"The user described their situation as:\n\"{original_user_message}\"\n\n"
        f"The core legal issue identified is:\n\"{core_legal_issue}\"\n\n"
        + ("⚠️ URGENCY DETECTED — the user may need to act immediately.\n\n" if urgency else "")
        + f"Relevant law excerpts retrieved from the database:\n---\n{context_block}\n---\n\n"
        "Please provide a detailed, structured answer based strictly on the above excerpts."
    )

    messages = [{"role": "system", "content": _ANSWER_SYSTEM}]
    messages += conversation_history[-(MAX_HISTORY_TURNS * 2):]
    messages.append({"role": "user", "content": user_content})

    return _llm(messages, max_tokens=max_tokens, temperature=temperature)


# ── Main orchestration function ───────────────────────────────────────────────
def answer(
    user_message: str,
    country: str = "Rwanda",
    language: str = "All",
    conversation_history: list = None,
    max_tokens: int = DEFAULT_MAX_TOKENS,
    temperature: float = DEFAULT_TEMPERATURE,
) -> dict:
    """
    Full two-stage pipeline: situation understanding → BM25 retrieval → grounded generation.

    Args:
        user_message:         Raw user input (narrative, question, or situation).
        country:              Country filter ('Rwanda', 'Kenya', 'Nigeria', or 'All').
        language:             Language filter ('en', 'sw', 'fr', or 'All').
        conversation_history: List of {"role": "user"/"assistant", "content": "..."} dicts.
        max_tokens:           Max tokens for the answer generation step.
        temperature:          Sampling temperature for answer generation.

    Returns:
        {
            "response": str,              # Answer text to display to the user
            "sources":  list,             # Retrieved source chunks (for UI citations)
            "legal_domain": str,          # Detected legal domain
            "core_issue": str,            # Reformulated legal question (for debugging)
            "urgency": bool,              # Whether urgency was detected
            "needs_clarification": bool,
            "clarification_question": str | None,
            "extraction_succeeded": bool, # Whether JSON extraction worked
        }
    """
    if conversation_history is None:
        conversation_history = []

    # ── Step 1: Situation extraction ──────────────────────────────────────────
    try:
        extracted = extract_situation(user_message, conversation_history)
        extraction_ok = True
    except Exception:
        extracted = {
            "legal_domain":           "unknown",
            "core_legal_issue":       user_message,
            "urgency_detected":       False,
            "needs_clarification":    False,
            "clarification_question": None,
        }
        extraction_ok = False

    # If more information is needed before retrieval can help
    if extracted.get("needs_clarification") and extracted.get("clarification_question"):
        return {
            "response":               extracted["clarification_question"],
            "sources":                [],
            "legal_domain":           extracted.get("legal_domain", "unknown"),
            "core_issue":             extracted.get("core_legal_issue", user_message),
            "urgency":                False,
            "needs_clarification":    True,
            "clarification_question": extracted["clarification_question"],
            "extraction_succeeded":   extraction_ok,
        }

    core_issue = extracted.get("core_legal_issue") or user_message
    urgency    = bool(extracted.get("urgency_detected", False))

    # ── Step 2: Retrieval on extracted issue ──────────────────────────────────
    try:
        chunks = _retrieve(core_issue, country, language, top_k=4)
    except Exception:
        chunks = []

    # ── Step 3: Score gate ────────────────────────────────────────────────────
    best_score = max((c.get("score", 0) for c in chunks), default=0)
    if not chunks or best_score < SIMILARITY_THRESHOLD:
        domain = extracted.get("legal_domain", "this area")
        return {
            "response": (
                f"I don't have reliable information about **{domain} law** "
                f"{'in ' + country if country != 'All' else ''} in my current knowledge base.\n\n"
                f"My database currently covers: **{CORPUS_SCOPE}**\n\n"
                f"For reliable information I'd recommend:\n"
                f"- [RwandaLII](https://rwandalii.org) for Rwandan legislation\n"
                f"- [Rwanda Official Gazette](https://www.gazettes.gov.rw) for Rwandan gazettes\n"
                f"- [Rwanda Revenue Authority](https://www.rra.gov.rw) for tax procedures\n"
                f"- A qualified lawyer in Rwanda for your specific situation\n\n"
                f"*This is general information, not legal advice.*"
            ),
            "sources":                [],
            "legal_domain":           extracted.get("legal_domain", "unknown"),
            "core_issue":             core_issue,
            "urgency":                urgency,
            "needs_clarification":    False,
            "clarification_question": None,
            "extraction_succeeded":   extraction_ok,
        }

    # ── Step 4: Grounded generation ───────────────────────────────────────────
    try:
        answer_text = _generate_answer(
            core_issue, chunks, conversation_history,
            user_message, urgency, max_tokens, temperature
        )
    except Exception as e:
        answer_text = f"❌ Server error during answer generation: {e}"

    return {
        "response":               answer_text,
        "sources":                chunks,
        "legal_domain":           extracted.get("legal_domain", "unknown"),
        "core_issue":             core_issue,
        "urgency":                urgency,
        "needs_clarification":    False,
        "clarification_question": None,
        "extraction_succeeded":   extraction_ok,
    }
