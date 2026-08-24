"""
scrape_rwandalii.py

Scrapes Rwanda laws from rwandalii.org — clean HTML, no PDFs needed.
Outputs:
  - raw_legislation/Rwanda/en/   Individual cleaned text law files for SQLite RAG ingestion
  - corpus/rwanda/en/meta.json   RAG chunks for local JSON/FAISS indexing
  - train_data_rwanda.jsonl      Q&A pairs formatted for fine-tuning

Usage:
    pip install -q requests beautifulsoup4 tqdm
    python scrape_rwandalii.py
"""

import os
import re
import json
import time
import hashlib
import requests
from pathlib import Path
from tqdm import tqdm
from bs4 import BeautifulSoup

# ── Config ────────────────────────────────────────────────────────────────────
BASE_URL     = "https://rwandalii.org"
LIST_URL     = "https://rwandalii.org/legislation/"
CORPUS_DIR   = Path("corpus/rwanda/en")
RAW_DIR      = Path("raw_legislation/Rwanda/en")
OUTPUT_FILE  = "train_data_rwanda.jsonl"
CHUNK_SIZE   = 400       # words per chunk
CHUNK_OVERLAP = 60
DELAY        = 1.0       # seconds between requests
HEADERS      = {
    "User-Agent": "RightsNavigator-ResearchBot/1.0 (academic legal AI research)",
    "Accept": "text/html",
}
MAX_PAGES    = 20        # rwandalii pagination limit

CORPUS_DIR.mkdir(parents=True, exist_ok=True)
RAW_DIR.mkdir(parents=True, exist_ok=True)

# ── System prompt and Q&A templates ──────────────────────────────────────────
SYSTEM_PROMPT = (
    "You are Rights Navigator, an offline AI legal assistant for Rwanda. "
    "You help people understand their legal rights in plain language. "
    "Always cite the specific article or section you are referencing. "
    "If uncertain, say so rather than guessing. "
    "End every response with: 'This is general legal information, not legal advice. "
    "Consult a qualified lawyer for your specific situation.'"
)

QA_TEMPLATES = [
    ("What does {title} say about my rights?",
     "Based on {title}:\n\n{excerpt}\n\nThis is general legal information, not legal advice. Consult a qualified lawyer for your specific situation."),

    ("Explain {title} in simple terms.",
     "Here is a plain-language explanation of {title}:\n\n{excerpt}\n\nThis is general legal information, not legal advice. Consult a qualified lawyer for your specific situation."),

    ("What are my obligations under {title}?",
     "Under {title}, the following obligations apply:\n\n{excerpt}\n\nThis is general legal information, not legal advice. Consult a qualified lawyer for your specific situation."),

    ("What are the penalties or consequences under {title}?",
     "According to {title}, the following consequences apply:\n\n{excerpt}\n\nThis is general legal information, not legal advice. Consult a qualified lawyer for your specific situation."),

    ("Who is covered by {title}?",
     "According to {title}, the following persons or entities are covered:\n\n{excerpt}\n\nThis is general legal information, not legal advice. Consult a qualified lawyer for your specific situation."),

    ("What procedures does {title} establish?",
     "Under {title}, the following procedures are established:\n\n{excerpt}\n\nThis is general legal information, not legal advice. Consult a qualified lawyer for your specific situation."),
]


def make_example(question, answer):
    # Support tiny-aya and ChatML formatting
    return {
        "text": (
            f"<|START_OF_TURN_TOKEN|><|USER_TOKEN|>{question}<|END_OF_TURN_TOKEN|>"
            f"<|START_OF_TURN_TOKEN|><|CHATBOT_TOKEN|>{answer}<|END_OF_TURN_TOKEN|>"
        ),
        "chatml": (
            f"<|im_start|>system\n{SYSTEM_PROMPT}<|im_end|>\n"
            f"<|im_start|>user\n{question}<|im_end|>\n"
            f"<|im_start|>assistant\n{answer}<|im_end|>"
        ),
        "prompt": question,
        "completion": answer
    }


def slugify(text: str) -> str:
    """Create a filesystem-safe filename from a law title."""
    text = re.sub(r'[^a-zA-Z0-9_\-\s]', '', text)
    text = re.sub(r'\s+', '_', text).strip('_')
    return text[:80].lower() if text else "rwanda_law"


# ── Step 1: Collect all legislation URLs from paginated index ─────────────────
def get_all_law_urls():
    urls = []
    seen = set()

    for page in range(1, MAX_PAGES + 1):
        url = LIST_URL if page == 1 else f"{LIST_URL}?page={page}"
        try:
            r = requests.get(url, headers=HEADERS, timeout=30)
            r.raise_for_status()
        except Exception as e:
            print(f"  ✗ Page {page} failed: {e}")
            break

        soup = BeautifulSoup(r.text, "html.parser")

        # Find law links — they follow /akn/rw/act/... pattern
        found_on_page = 0
        for a in soup.find_all("a", href=True):
            href = a["href"]
            if "/akn/rw/act/" in href and "/eng@" in href:
                full = href if href.startswith("http") else BASE_URL + href
                if full not in seen:
                    seen.add(full)
                    title = a.get_text(strip=True)
                    if title:
                        urls.append({"url": full, "title": title})
                        found_on_page += 1

        print(f"  Page {page}: {found_on_page} laws found (total: {len(urls)})")

        if found_on_page == 0:
            print(f"  No laws on page {page} — stopping pagination.")
            break

        time.sleep(DELAY)

    return urls


# ── Step 2: Fetch and extract text from a single law page ─────────────────────
def fetch_law_text(url):
    try:
        r = requests.get(url, headers=HEADERS, timeout=30)
        r.raise_for_status()
    except Exception as e:
        return ""

    soup = BeautifulSoup(r.text, "html.parser")

    # Clean chrome and navigation elements
    for tag in soup.find_all(["nav", "header", "footer", "script",
                               "style", "button", "form", "aside"]):
        tag.decompose()

    # Try selectors in priority order
    content = (
        soup.find("div", class_="document-content") or
        soup.find("div", class_="akn-body") or
        soup.find("div", class_=re.compile(r"document|akn|legislation|law-body", re.I)) or
        soup.find("section", class_=re.compile(r"content|body|law", re.I)) or
        soup.find("main") or
        soup.find("article")
    )

    if content:
        text = content.get_text(separator="\n", strip=True)
    else:
        body = soup.find("body")
        text = body.get_text(separator="\n", strip=True) if body else ""

    # Clean up whitespace artifacts
    text = re.sub(r'\n{3,}', '\n\n', text)
    text = re.sub(r'[ \t]{2,}', ' ', text)
    text = text.strip()

    return text if len(text) > 200 else ""


# ── Step 3: Chunk text ────────────────────────────────────────────────────────
def chunk_text(text, title, url):
    words = text.split()
    chunks = []
    i = 0
    chunk_num = 0
    while i < len(words):
        chunk_words = words[i: i + CHUNK_SIZE]
        chunk_str = " ".join(chunk_words)
        chunks.append({
            "text":     chunk_str,
            "source":   title,
            "url":      url,
            "chunk_id": hashlib.md5(chunk_str.encode()).hexdigest()[:8],
            "chunk_num": chunk_num,
        })
        i += CHUNK_SIZE - CHUNK_OVERLAP
        chunk_num += 1
    return chunks


# ── Step 4: Generate Q&A pairs ────────────────────────────────────────────────
def generate_qa(title, chunks):
    pairs = []
    # Sample chunks to create diverse legal Q&A examples
    for i, chunk in enumerate(chunks[::3]):
        excerpt = chunk["text"][:900].strip()
        if len(excerpt) < 80:
            continue
        tmpl = QA_TEMPLATES[i % len(QA_TEMPLATES)]
        question = tmpl[0].format(title=title)
        answer   = tmpl[1].format(title=title, excerpt=excerpt)
        pairs.append(make_example(question, answer))
    return pairs


# ── Main ──────────────────────────────────────────────────────────────────────
def main():
    print("=" * 55)
    print(" RwandaLII Scraper — Rwanda Laws Ingestion & Dataset Generator")
    print("=" * 55)

    # 1. Collect all law URLs
    print("\nStep 1: Collecting law URLs from rwandalii.org/legislation/...")
    law_entries = get_all_law_urls()
    print(f"\n✓ Found {len(law_entries)} laws to scrape.")

    if not law_entries:
        print("No laws found. Check your internet connection and try again.")
        return

    # 2. Scrape, save raw files, chunk, generate Q&A
    all_chunks = []
    all_pairs  = []
    failed     = []

    print("\nStep 2: Scraping law content...")
    for entry in tqdm(law_entries):
        text = fetch_law_text(entry["url"])
        time.sleep(DELAY)

        if len(text) < 100:
            failed.append(entry["title"])
            continue

        # Save individual raw text file in raw_legislation/Rwanda/en/
        filename = slugify(entry["title"]) + ".txt"
        file_path = RAW_DIR / filename
        file_path.write_text(f"{entry['title']}\nSource: {entry['url']}\n\n{text}", encoding="utf-8")

        chunks = chunk_text(text, entry["title"], entry["url"])
        all_chunks.extend(chunks)
        all_pairs.extend(generate_qa(entry["title"], chunks))

    # 3. Save RAG corpus
    print("\nStep 3: Saving RAG corpus...")
    meta_path = CORPUS_DIR / "meta.json"
    existing  = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else []
    existing_ids = {c["chunk_id"] for c in existing}
    new_chunks   = [c for c in all_chunks if c["chunk_id"] not in existing_ids]
    combined     = existing + new_chunks
    meta_path.write_text(json.dumps(combined, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"✓ Corpus: {len(combined)} chunks ({len(new_chunks)} new) → {meta_path}")

    # 4. Save training data
    print("\nStep 4: Saving training data...")
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        for pair in all_pairs:
            f.write(json.dumps(pair, ensure_ascii=False) + "\n")

    # 5. Summary
    print(f"\n{'='*55}")
    print(f" Done!")
    print(f"  Laws scraped    : {len(law_entries) - len(failed)}")
    print(f"  Laws failed     : {len(failed)}")
    print(f"  Raw files saved : {RAW_DIR}")
    print(f"  Corpus chunks   : {len(all_chunks)}")
    print(f"  Training pairs  : {len(all_pairs)}")
    print(f"  RAG corpus      : {meta_path}")
    print(f"  Training data   : {OUTPUT_FILE}")

    if failed:
        print(f"\n  Failed laws ({len(failed)}):")
        for t in failed[:10]:
            print(f"    - {t}")
        if len(failed) > 10:
            print(f"    ... and {len(failed)-10} more")

    print(f"\nNext steps:")
    print(f"  1. Sync SQLite DB: python update_corpus.py")
    print(f"  2. Fine-tune on Rwanda laws: python fine_tune.py --data {OUTPUT_FILE}")
    print("="*55)


if __name__ == "__main__":
    main()
