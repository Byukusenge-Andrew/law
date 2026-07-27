#!/usr/bin/env python3
"""
rag_engine.py - Zero-Embedding & Optional Semantic Hybrid RAG Retrieval Engine.
Supports dynamic regional filtering, language scopes, and native PDF text extraction.
"""

import os
import re
import math
import struct
import sqlite3
from collections import Counter

# Lazy import of SentenceTransformer to ensure zero-overhead if not selected
try:
    from sentence_transformers import SentenceTransformer
    SENTENCE_TRANSFORMERS_AVAILABLE = True
except ImportError:
    SENTENCE_TRANSFORMERS_AVAILABLE = False


class BM25Retriever:
    """
    An SQLite-backed BM25 & Semantic Hybrid retriever.
    Supports granular filters on Country, Language, and parses PDF files.
    """

    def __init__(self, db_path="data/legal_kb.db", embedding_model_name="all-MiniLM-L6-v2"):
        self.db_path = db_path
        self.embedding_model_name = embedding_model_name
        self.model = None
        
        # Ensure directories exist
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        self._init_db()

    def _init_db(self):
        """Initialize SQLite tables and apply schema migrations if required."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            # Document chunks table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS chunks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    filepath TEXT,
                    chunk_index INTEGER,
                    content TEXT,
                    length INTEGER,
                    embedding BLOB,
                    country TEXT,
                    language TEXT
                )
            """)
            
            # Migration check: add country/language if database already existed with older schema
            cursor.execute("PRAGMA table_info(chunks)")
            columns = [col[1] for col in cursor.fetchall()]
            if "country" not in columns:
                cursor.execute("ALTER TABLE chunks ADD COLUMN country TEXT")
            if "language" not in columns:
                cursor.execute("ALTER TABLE chunks ADD COLUMN language TEXT")

            # Inverted index term frequency table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS term_freqs (
                    term TEXT,
                    chunk_id INTEGER,
                    freq INTEGER,
                    FOREIGN KEY (chunk_id) REFERENCES chunks(id)
                )
            """)
            # Global corpus parameters table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS metadata (
                    key TEXT PRIMARY KEY,
                    value TEXT
                )
            """)
            conn.commit()

    def _lazy_load_model(self):
        """Load the SentenceTransformer model if available and not already loaded."""
        if not SENTENCE_TRANSFORMERS_AVAILABLE:
            raise RuntimeError(
                "sentence-transformers is not installed. Please run "
                "'pip install sentence-transformers' or toggle off Semantic search."
            )
        if self.model is None:
            print(f"Loading dense embedding model '{self.embedding_model_name}'...")
            self.model = SentenceTransformer(self.embedding_model_name)

    def _tokenize(self, text):
        """Clean and tokenize text into lowercase word tokens."""
        return re.findall(r"\b\w+\b", text.lower())

    def _vector_to_blob(self, vector):
        """Serialize a list of floats into a binary BLOB."""
        return struct.pack(f"{len(vector)}f", *vector)

    def _blob_to_vector(self, blob):
        """De-serialize a binary BLOB into a list of floats."""
        if not blob:
            return []
        num_floats = len(blob) // 4
        return list(struct.unpack(f"{num_floats}f", blob))

    def _dot_product(self, v1, v2):
        """Calculate dot product between two vectors."""
        return sum(x * y for x, y in zip(v1, v2))

    def _normalize(self, vector):
        """L2 normalize a vector."""
        magnitude = math.sqrt(sum(x * x for x in vector))
        if magnitude == 0:
            return vector
        return [x / magnitude for x in vector]

    def clear_index(self):
        """Wipe the database index to start fresh."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM term_freqs")
            cursor.execute("DELETE FROM chunks")
            cursor.execute("DELETE FROM metadata")
            conn.commit()

    LEGAL_SYNONYMS = {
        "deadline": ["time limit", "time limits", "within", "igihe ntarengwa", "délai"],
        "deadlines": ["time limit", "time limits", "within", "igihe ntarengwa"],
        "filing": ["disclosure", "delivered", "disclosed", "submit", "furnish", "file"],
        "file": ["disclosure", "delivered", "disclosed", "submit", "furnish", "filing"],
        "termination": ["dismissal", "dismissed", "redundancy", "severance", "notice"],
        "terminate": ["dismiss", "dismissed", "redundancy", "severance"],
        "employee": ["worker", "staff", "labor", "labour", "mfanyakazi"],
        "employer": ["company", "master", "mwajiri"],
        "annual accounts": ["financial statements", "accounts", "annual return", "balance sheet"],
        "director": ["board of directors", "administrateur"],
        "directors": ["board of directors", "administrateurs"],
        "register": ["registration", "incorporation", "incorporate"],
    }

    def _expand_query(self, query: str) -> str:
        """Expand user query with legal synonyms for improved precision."""
        tokens = self._tokenize(query)
        expanded = list(tokens)
        query_lower = query.lower()
        for term, syns in self.LEGAL_SYNONYMS.items():
            if term in query_lower or any(t in tokens for t in term.split()):
                expanded.extend(syns)
        return " ".join(expanded)

    def index_document(self, filepath, chunk_size_words=350, overlap_words=75, 
                       index_embeddings=False, country="Global", language="en"):
        """Read a text or PDF file, chunk it, embed it (optional), and index it with metadata tags."""
        if not os.path.exists(filepath):
            print(f"Error: File '{filepath}' not found.")
            return

        # Native PDF parsing vs plain text parsing
        if filepath.lower().endswith(".pdf"):
            try:
                import pypdf
                print(f"Reading PDF: {os.path.basename(filepath)}...")
                reader = pypdf.PdfReader(filepath)
                text_parts = []
                for page in reader.pages:
                    page_text = page.extract_text()
                    if page_text:
                        text_parts.append(page_text)
                text = "\n".join(text_parts)
            except ImportError:
                print(f"Error: 'pypdf' package is missing. Cannot index PDF file '{filepath}'. Run 'pip install pypdf'.")
                return
            except Exception as e:
                print(f"Error reading PDF file '{filepath}': {e}")
                return
        else:
            with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
                text = f.read()

        words = text.split()
        chunks = []
        i = 0
        while i < len(words):
            chunk_words = words[i : i + chunk_size_words]
            chunks.append(" ".join(chunk_words))
            if i + chunk_size_words >= len(words):
                break
            i += chunk_size_words - overlap_words

        # Compute embeddings in bulk if requested and library is available
        embeddings = [None] * len(chunks)
        if index_embeddings and SENTENCE_TRANSFORMERS_AVAILABLE:
            try:
                self._lazy_load_model()
                print(f"Computing embeddings for {len(chunks)} chunks...")
                vectors = self.model.encode(chunks)
                embeddings = [self._normalize(v) for v in vectors]
            except Exception as e:
                print(f"Warning: Failed to compute embeddings ({e}). Indexing text only.")

        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            for idx, content in enumerate(chunks):
                content_clean = content.strip()
                if not content_clean:
                    continue
                
                tokens = self._tokenize(content_clean)
                length = len(tokens)
                
                # Serialize embedding vector
                emb_blob = self._vector_to_blob(embeddings[idx]) if embeddings[idx] is not None else None
                
                # Insert chunk details
                cursor.execute(
                    "INSERT INTO chunks (filepath, chunk_index, content, length, embedding, country, language) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (filepath, idx, content_clean, length, emb_blob, country, language),
                )
                chunk_id = cursor.lastrowid
                
                # Calculate term frequencies for this chunk
                counts = Counter(tokens)
                term_data = [(term, chunk_id, freq) for term, freq in counts.items()]
                
                # Bulk insert terms
                cursor.executemany(
                    "INSERT INTO term_freqs (term, chunk_id, freq) VALUES (?, ?, ?)",
                    term_data,
                )
            conn.commit()
        print(f"Indexed document: {os.path.basename(filepath)} ({len(chunks)} chunks) [{country} | {language}]")

    def ingest_directory(self, dir_path, index_embeddings=False, country="Global", language="en"):
        """Scan and index all text and PDF files in a directory."""
        if not os.path.exists(dir_path):
            print(f"Warning: Directory '{dir_path}' does not exist. Creating it.")
            os.makedirs(dir_path, exist_ok=True)
            return

        self.clear_index()
        for root, _, files in os.walk(dir_path):
            for file in files:
                if file.lower().endswith((".txt", ".md", ".csv", ".pdf")):
                    filepath = os.path.join(root, file)
                    self.index_document(filepath, index_embeddings=index_embeddings, country=country, language=language)

    def retrieve(self, query, top_k=3, mode="bm25", k1=1.5, b=0.75, semantic_weight=0.5,
                 country_filter=None, language_filter=None):
        """
        Query the SQLite index applying Country and Language SQL filters.
        Modes: 'bm25', 'semantic', 'hybrid'
        """
        query_expanded = self._expand_query(query)
        query_tokens = self._tokenize(query_expanded)
        if not query_tokens and mode != "semantic":
            return []

        use_dense = mode in ("semantic", "hybrid")
        if use_dense:
            if not SENTENCE_TRANSFORMERS_AVAILABLE:
                print("Warning: sentence-transformers is not available. Falling back to BM25 mode.")
                use_dense = False
                mode = "bm25"
            else:
                self._lazy_load_model()

        bm25_scores = {}
        semantic_scores = {}
        chunk_details = {}

        # Build dynamic WHERE filters for SQLite queries
        filter_clauses = []
        filter_params = []

        if country_filter and country_filter != "All":
            filter_clauses.append("chunks.country = ?")
            filter_params.append(country_filter)
        if language_filter and language_filter != "All":
            filter_clauses.append("chunks.language = ?")
            filter_params.append(language_filter)

        where_clause_str = " AND ".join(filter_clauses)
        if where_clause_str:
            where_clause_str = " AND " + where_clause_str

        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()

            # Global corpus parameters under filtered subscope
            if filter_clauses:
                where_base = " WHERE " + " AND ".join(filter_clauses)
                cursor.execute(f"SELECT COUNT(*) FROM chunks {where_base}", filter_params)
                N = cursor.fetchone()[0]
                cursor.execute(f"SELECT AVG(length) FROM chunks {where_base}", filter_params)
                avg_dl = cursor.fetchone()[0]
            else:
                cursor.execute("SELECT COUNT(*) FROM chunks")
                N = cursor.fetchone()[0]
                cursor.execute("SELECT AVG(length) FROM chunks")
                avg_dl = cursor.fetchone()[0]

            if N == 0 or avg_dl is None or avg_dl == 0:
                return []

            # ----------------------------------------------------
            # Keyword Retrieval (BM25)
            # ----------------------------------------------------
            if mode in ("bm25", "hybrid") and query_tokens:
                placeholders = ",".join("?" for _ in query_tokens)
                sql_bm25 = f"""
                    SELECT term, chunk_id, freq, length, content, filepath, country, language
                    FROM term_freqs
                    JOIN chunks ON term_freqs.chunk_id = chunks.id
                    WHERE term IN ({placeholders}) {where_clause_str}
                """
                # Combine token list and custom parameters
                params_bm25 = query_tokens + filter_params
                cursor.execute(sql_bm25, params_bm25)
                matches = cursor.fetchall()

                # Document frequencies
                term_docs = {}
                for row in matches:
                    term, chunk_id, freq, length, content, filepath, country, language = row
                    term_docs.setdefault(term, set()).add(chunk_id)
                
                idfs = {}
                for term, doc_ids in term_docs.items():
                    df = len(doc_ids)
                    idfs[term] = math.log((N - df + 0.5) / (df + 0.5) + 1.0)

                for row in matches:
                    term, chunk_id, freq, length, content, filepath, country, language = row
                    idf = idfs[term]
                    
                    tf_numerator = freq * (k1 + 1)
                    tf_denominator = freq + k1 * (1.0 - b + b * (length / avg_dl))
                    tf_adjusted = tf_numerator / tf_denominator
                    
                    score = idf * tf_adjusted
                    bm25_scores[chunk_id] = bm25_scores.get(chunk_id, 0.0) + score
                    chunk_details[chunk_id] = (content, filepath, country, language)

            # ----------------------------------------------------
            # Dense Semantic Retrieval
            # ----------------------------------------------------
            if use_dense:
                where_dense = ""
                if filter_clauses:
                    where_dense = " AND " + " AND ".join(filter_clauses)
                
                sql_dense = f"SELECT id, content, filepath, embedding, country, language FROM chunks WHERE embedding IS NOT NULL {where_dense}"
                cursor.execute(sql_dense, filter_params)
                rows = cursor.fetchall()
                
                if rows:
                    q_vector = self._normalize(self.model.encode(query))
                    for chunk_id, content, filepath, emb_blob, country, language in rows:
                        chunk_vector = self._blob_to_vector(emb_blob)
                        if chunk_vector:
                            cos_sim = self._dot_product(q_vector, chunk_vector)
                            semantic_scores[chunk_id] = cos_sim
                            chunk_details[chunk_id] = (content, filepath, country, language)

            # ----------------------------------------------------
            # Score Merging & Ranking
            # ----------------------------------------------------
            final_scores = {}
            
            if mode == "bm25":
                final_scores = bm25_scores
            elif mode == "semantic":
                final_scores = semantic_scores
            elif mode == "hybrid":
                max_bm25 = max(bm25_scores.values()) if bm25_scores else 1.0
                normalized_bm25 = {cid: score / max_bm25 for cid, score in bm25_scores.items()}
                
                all_ids = set(normalized_bm25.keys()) | set(semantic_scores.keys())
                for cid in all_ids:
                    b_score = normalized_bm25.get(cid, 0.0)
                    s_score = semantic_scores.get(cid, 0.0)
                    final_scores[cid] = (1 - semantic_weight) * b_score + semantic_weight * s_score

            sorted_chunks = sorted(final_scores.items(), key=lambda x: x[1], reverse=True)[:top_k]
            
            results = []
            for chunk_id, score in sorted_chunks:
                content, filepath, country, language = chunk_details[chunk_id]
                results.append({
                    "chunk_id": chunk_id,
                    "score": round(score, 4),
                    "content": content,
                    "source": os.path.basename(filepath),
                    "country": country,
                    "language": language
                })
            return results


if __name__ == "__main__":
    retriever = BM25Retriever()
    print("Database connection and migrations verified.")
