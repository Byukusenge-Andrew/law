import streamlit as st
import requests
import json
import os
import re
import sqlite3
from rag_engine import BM25Retriever, SENTENCE_TRANSFORMERS_AVAILABLE

# 1. Cybersecurity Input Sanitizer
def sanitize_input(user_query: str) -> str:
    """Sanitizes user queries to prevent prompt injection and formatting breaks."""
    if not user_query:
        return ""
    # Strip HTML tags
    clean_text = re.sub(r"<[^>]*>", "", user_query)
    # Remove system control sequences or token markers that might manipulate the LLM
    clean_text = re.sub(r"(\||<\||\|>|system_prompt|assistant_prompt|bot_prompt)", "", clean_text)
    # Truncate text to avoid buffer overflow or DOS of local parser
    return clean_text[:800].strip()

# 2. Dynamic Country & Language Loader
def get_available_filters(db_path="data/legal_kb.db"):
    """Query SQLite database to fetch all indexed countries and languages."""
    countries = ["All"]
    languages = ["All"]
    if os.path.exists(db_path):
        try:
            with sqlite3.connect(db_path) as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT DISTINCT country FROM chunks WHERE country IS NOT NULL")
                countries.extend([row[0] for row in cursor.fetchall()])
                
                cursor.execute("SELECT DISTINCT language FROM chunks WHERE language IS NOT NULL")
                languages.extend([row[0] for row in cursor.fetchall()])
        except Exception:
            pass
    # De-duplicate while keeping 'All' first
    c_list = ["All"] + sorted(list(set(countries) - {"All"}))
    l_list = ["All"] + sorted(list(set(languages) - {"All"}))
    return c_list, l_list

# Initialize Retriever
retriever = BM25Retriever()

# Page Configurations & Design Aesthetics
st.set_page_config(
    page_title="Rights Navigator",
    page_icon="⚖️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom Premium CSS Injection (Glassmorphism, Google Fonts, and Modern Gradients)
st.markdown("""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;600;800&family=Inter:wght@300;400;500;700&display=swap');
    
    html, body, [class*="css"] {
        font-family: 'Inter', sans-serif;
        background-color: #0d1117;
        color: #c9d1d9;
    }
    
    .stApp {
        background: linear-gradient(135deg, #0d1117 0%, #161b22 100%);
    }
    
    /* Header styling with gradients */
    .app-header {
        font-family: 'Outfit', sans-serif;
        background: linear-gradient(90deg, #58a6ff 0%, #bc8cff 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        font-weight: 800;
        font-size: 3rem;
        margin-bottom: 0.5rem;
    }
    
    .app-subheader {
        font-family: 'Inter', sans-serif;
        color: #8b949e;
        font-size: 1.1rem;
        font-weight: 300;
        margin-bottom: 2rem;
    }
    
    /* Glassmorphism containers */
    .glass-card {
        background: rgba(22, 27, 34, 0.6);
        backdrop-filter: blur(12px);
        border: 1px solid rgba(48, 54, 61, 0.8);
        border-radius: 12px;
        padding: 1.5rem;
        margin-bottom: 1rem;
        transition: all 0.3s cubic-bezier(0.25, 0.8, 0.25, 1);
    }
    .glass-card:hover {
        border-color: rgba(88, 166, 255, 0.4);
        box-shadow: 0 8px 24px rgba(0, 0, 0, 0.2);
        transform: translateY(-2px);
    }
    
    /* Custom Chat bubbles */
    .chat-bubble {
        padding: 1rem 1.25rem;
        border-radius: 12px;
        margin-bottom: 1rem;
        font-size: 0.95rem;
        line-height: 1.5;
        border: 1px solid transparent;
        animation: fadeIn 0.4s ease-out;
    }
    
    .user-bubble {
        background-color: #1f2937;
        border-color: #374151;
        color: #f3f4f6;
        align-self: flex-end;
    }
    
    .bot-bubble {
        background: linear-gradient(135deg, #1e1b4b 0%, #111827 100%);
        border-color: #312e81;
        color: #e0e7ff;
    }
    
    .citation {
        font-size: 0.8rem;
        color: #8b949e;
        margin-top: 0.5rem;
        font-style: italic;
    }
    
    /* Keyframe Animations */
    @keyframes fadeIn {
        from { opacity: 0; transform: translateY(8px); }
        to { opacity: 1; transform: translateY(0); }
    }
    
    /* Form input fields */
    .stTextInput>div>div>input {
        background-color: #0d1117 !important;
        border: 1px solid #30363d !important;
        color: #c9d1d9 !important;
        border-radius: 8px !important;
        padding: 0.75rem 1rem !important;
        transition: border-color 0.2s ease-in-out;
    }
    
    .stTextInput>div>div>input:focus {
        border-color: #58a6ff !important;
        box-shadow: 0 0 0 1px #58a6ff !important;
    }
    
    /* Status Badge styling */
    .badge {
        display: inline-block;
        padding: 0.25em 0.6em;
        font-size: 75%;
        font-weight: 700;
        line-height: 1;
        text-align: center;
        white-space: nowrap;
        vertical-align: baseline;
        border-radius: 0.25rem;
        margin-top: 0.5rem;
    }
    .badge-green { background-color: #238636; color: white; }
    .badge-yellow { background-color: #d29922; color: black; }
    </style>
""", unsafe_allow_html=True)

# Main Application Title
st.markdown("<h1 class='app-header'>Rights Navigator</h1>", unsafe_allow_html=True)
st.markdown("<p class='app-subheader'>Offline Legal Compliance & Translation Assistant for African SMEs</p>", unsafe_allow_html=True)

# Sidebar - Settings & DB Ingestion
st.sidebar.markdown("### 🛠️ Navigation Controls")
llama_server_url = st.sidebar.text_input("Local llama-server URL", value="http://localhost:8080/v1/chat/completions")

st.sidebar.markdown("### 🔍 Retrieval Configuration")
retrieval_mode = st.sidebar.selectbox(
    "Search Mode",
    options=["bm25", "semantic", "hybrid"],
    format_func=lambda x: {
        "bm25": "BM25 Keyword (Zero Memory)",
        "semantic": "Semantic Cosine (Embedding)",
        "hybrid": "Hybrid (Keyword + Semantic)"
    }[x]
)

# Display memory footprint details for the active retrieval mode
if retrieval_mode == "bm25":
    st.sidebar.markdown(
        "<span class='badge badge-green'>✓ Memory Footprint: Ultra-low (<5MB RAM)</span><br>"
        "<small style='color:#8b949e;'>Recommended for the strict 7 GB RAM ADTC audit pipeline.</small>",
        unsafe_allow_html=True
    )
else:
    st.sidebar.markdown(
        "<span class='badge badge-yellow'>⚠ Memory Footprint: ~150MB RAM</span><br>"
        "<small style='color:#8b949e;'>Loads all-MiniLM-L6-v2. Recommended for interactive user demos.</small>",
        unsafe_allow_html=True
    )

# Dynamic Country & Language Filters
available_countries, available_languages = get_available_filters()
st.sidebar.markdown("### 🌍 Regional & Language Filters")
selected_country = st.sidebar.selectbox("Filter by Country", options=available_countries)
selected_language = st.sidebar.selectbox("Filter by Language", options=available_languages)

st.sidebar.markdown("### 📚 Legal Knowledge Base")
doc_folder = st.sidebar.text_input("Data folder path", value="data")
index_embeddings = False
if retrieval_mode in ("semantic", "hybrid"):
    if SENTENCE_TRANSFORMERS_AVAILABLE:
        index_embeddings = st.sidebar.checkbox("Compute Vector Embeddings on index", value=True)
    else:
        st.sidebar.warning("sentence-transformers package is missing. Run pip install sentence-transformers.")

if st.sidebar.button("Scan and Index Documents"):
    with st.spinner("Indexing documents..."):
        if not os.path.exists(doc_folder):
            os.makedirs(doc_folder)
        retriever.ingest_directory(doc_folder, index_embeddings=index_embeddings)
        st.sidebar.success("Database updated successfully!")

st.sidebar.markdown("### ⚙️ Inference Settings")
temperature = st.sidebar.slider("Temperature", min_value=0.0, max_value=1.0, value=0.1, step=0.05)
max_tokens = st.sidebar.slider("Max Output Tokens", min_value=64, max_value=1024, value=768, step=32)

# Main UI layout split
col_chat, col_retrieval = st.columns([3, 2])

with col_chat:
    st.markdown("<h3 style='font-family: Outfit, sans-serif; font-weight:600; color:#c9d1d9;'>⚖️ Legal Chat</h3>", unsafe_allow_html=True)
    
    # Initialize message history
    if "messages" not in st.session_state:
        st.session_state.messages = []

    # Display chat log
    for msg in st.session_state.messages:
        role_class = "user-bubble" if msg["role"] == "user" else "bot-bubble"
        st.markdown(f"""
            <div class="chat-bubble {role_class}">
                <strong>{"You" if msg["role"] == "user" else "Navigator"}:</strong><br>
                {msg["content"]}
            </div>
        """, unsafe_allow_html=True)

    # Chat Input Form
    with st.form(key="chat_form", clear_on_submit=True):
        user_input = st.text_input("Ask a legal, compliance, or labor guidelines question...", key="input_text")
        submit_button = st.form_submit_button(label="Send")

    if submit_button and user_input:
        sanitized_query = sanitize_input(user_input)
        if sanitized_query:
            # 1. Store User message
            st.session_state.messages.append({"role": "user", "content": sanitized_query})
            st.rerun()

# 3. Logic Execution (Post rerun to ensure user bubble renders instantly)
if st.session_state.messages and st.session_state.messages[-1]["role"] == "user":
    last_query = st.session_state.messages[-1]["content"]
    
    # 4. RAG Retrieval with Filters applied
    with st.spinner("Searching local law guidelines..."):
        hits = retriever.retrieve(
            last_query, 
            top_k=3, 
            mode=retrieval_mode,
            country_filter=selected_country,
            language_filter=selected_language
        )
    
    # Display matched articles in the retrieval column
    with col_retrieval:
        st.markdown("<h3 style='font-family: Outfit, sans-serif; font-weight:600; color:#c9d1d9;'>🔍 Matched Laws & Clauses</h3>", unsafe_allow_html=True)
        if not hits:
            st.markdown("<div class='glass-card'>No documents indexed yet or no matches found. Add legal text files to 'data/' and re-index.</div>", unsafe_allow_html=True)
        else:
            for i, hit in enumerate(hits):
                st.markdown(f"""
                    <div class="glass-card">
                        <strong>Source:</strong> {hit['source']}<br>
                        <strong>Relevance Score:</strong> {hit['score']}<br>
                        <p style="margin-top: 0.5rem; font-size: 0.9rem; color:#8b949e;">{hit['content']}</p>
                    </div>
                """, unsafe_allow_html=True)

    # Assemble contextual LLM Prompt
    context_str = ""
    if hits:
        context_str = "\n".join([f"[Source: {h['source']} — Country: {h.get('country', 'Global')}] {h['content']}" for h in hits])
    
    # Dynamic target language instruction based on active UI selections
    lang_inst = f"Summarize and respond in the language code '{selected_language}' if it is not 'All'." if selected_language != "All" else "Provide your final summary in English, and optionally a secondary summary in a local language (e.g. Swahili or Yoruba) if it helps context."

    # Standard System instructions for containment (Cybersecurity)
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
        f"{lang_inst}\n\n"
        f"CONTEXT:\n{context_str}"
    )

    # Call local llama-server API
    headers = {"Content-Type": "application/json"}
    payload = {
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": last_query}
        ],
        "temperature": temperature,
        "max_tokens": max_tokens,
        "stream": False
    }

    try:
        with st.spinner("Navigator is typing..."):
            response = requests.post(llama_server_url, headers=headers, json=payload, timeout=30)
            if response.status_code == 200:
                answer = response.json()["choices"][0]["message"]["content"]
            else:
                answer = f"Error: llama-server returned code {response.status_code}. Make sure your llama-server process is running."
    except Exception as e:
        answer = f"Error connecting to llama-server: {str(e)}. Please check if your server is running at {llama_server_url}."

    # Store bot message
    st.session_state.messages.append({"role": "assistant", "content": answer})
    st.rerun()
