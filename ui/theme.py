"""
ui/theme.py — Centralised design tokens for Rights Navigator.
Import this everywhere instead of defining colors/fonts inline.
"""

# ── Colour palette ────────────────────────────────────────────────────────────
C = {
    "bg":       "#0D0F1A",
    "panel":    "#141623",
    "card":     "#1C1F31",
    "card2":    "#21253A",
    "input":    "#181B2E",
    "border":   "#2A2D45",
    "accent":   "#4F8EF7",
    "accent2":  "#3D7AE0",
    "green":    "#4CAF83",
    "orange":   "#F4A34B",
    "red":      "#F06A6A",
    "txt":      "#DDE2F0",
    "txt2":     "#7B82A0",
    "txt3":     "#4A5170",
    "cite":     "#56C99A",
    "user_bg":  "#1E3A6E",
}

# ── Typography ────────────────────────────────────────────────────────────────
F = {
    "title":  ("Segoe UI", 15, "bold"),
    "body":   ("Segoe UI", 13),
    "bold":   ("Segoe UI", 13, "bold"),
    "small":  ("Segoe UI", 11),
    "xs":     ("Segoe UI", 10),
    "label":  ("Segoe UI", 10, "bold"),
    "mono":   ("Consolas", 11),
    "avatar": ("Segoe UI", 22),
}

# ── Country metadata ──────────────────────────────────────────────────────────
COUNTRY_FLAGS = {
    "All":     "🌍",
    "Kenya":   "🇰🇪",
    "Nigeria": "🇳🇬",
    "Rwanda":  "🇷🇼",
}

# ── System prompt ─────────────────────────────────────────────────────────────
SYSTEM_PROMPT = (
    "You are Rights Navigator, an expert offline legal compliance assistant for Africa. "
    "You answer questions accurately based on local African laws (Kenya, Nigeria, Rwanda), "
    "always citing the specific article, section, or law name. "
    "Be concise, clear, and practical. If legal context is provided, ground your answer in it. "
    "CRITICAL: If a user query is too vague, ambiguous, or lacks context (e.g., 'they took my stuff without telling me'), "
    "do NOT try to force an answer. Instead, politely ask the user to clarify. "
    "If no legal context is provided under 'RELEVANT LEGAL CONTEXT', or if the question is outside the loaded laws, "
    "you MUST state: 'I don't have reliable information on this in my current knowledge base. "
    "My database currently covers: Kenyan labour law, Nigerian labour/CAMA laws, and Rwandan companies/corporate laws.' "
    "Do NOT make up or generalize legal rules without retrieved text."
)

# ── Quick question bank ───────────────────────────────────────────────────────
QUICK_QUESTIONS = {
    "🏢 Company Registration": [
        "What are the requirements to register a private limited company in Rwanda?",
        "How do I register a business in Kenya?",
        "What is the process for incorporating a company in Nigeria?",
    ],
    "👷 Labour Rights": [
        "What is the minimum wage in Kenya?",
        "How must overtime be compensated under Nigerian labour law?",
        "What are employee termination rights in Rwanda?",
    ],
    "📋 Compliance": [
        "What records must a Rwandan company keep by law?",
        "What are the penalties for failing to file annual returns in Rwanda?",
        "What documents must employers provide to employees in Kenya?",
    ],
    "🏛️ Directors & Shares": [
        "What are the duties of a company director in Rwanda?",
        "How are shares transferred in a Rwandan company?",
        "Who qualifies as a beneficial owner in Rwanda?",
    ],
}

# ── Default inference settings ────────────────────────────────────────────────
DEFAULT_SETTINGS = {
    "temperature":    0.20,   # slightly higher breaks repetition loops
    "max_tokens":     350,    # short enough to avoid runaway loops
    "top_k":          4,
    "repeat_penalty": 1.15,   # penalises repeated tokens
}
