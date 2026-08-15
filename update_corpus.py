#!/usr/bin/env python3
"""
update_corpus.py - Developer-Side Automated Corpus & Metadata Sync Pipeline.
Ingests legislation organized by raw_legislation/{Country}/{Language}/,
updates the SQLite database (supporting text and PDFs), compiles metadata.json,
and auto-compiles the fine-tuning training dataset.
"""

import os
import json
import re
from rag_engine import BM25Retriever

# African language code prefixes to check for African Use Case claim
AFRICAN_LANG_CODES = {"sw", "yo", "ha", "ig", "zu", "am", "om", "so", "sn", "xh", "rw"}


def ensure_samples_exist(raw_dir):
    """Ensure raw_legislation has structured samples so the script runs instantly."""
    os.makedirs(raw_dir, exist_ok=True)
    
    # 1. Kenya Swahili sample
    ke_sw_dir = os.path.join(raw_dir, "Kenya", "sw")
    os.makedirs(ke_sw_dir, exist_ok=True)
    ke_sw_file = os.path.join(ke_sw_dir, "sheria_ya_kazi.txt")
    if not os.path.exists(ke_sw_file):
        with open(ke_sw_file, "w", encoding="utf-8") as f:
            f.write(
                "Sehemu ya 4 ya Sheria ya Kazi inasema kuwa kila mwajiri lazima ampe "
                "kila mfanyakazi mkataba wa maandishi wa huduma ndani ya miezi miwili tangu kuanza kazi. "
                "Kukosa kutoa mkataba kutasababisha faini isiyozidi shilingi elfu hamsini."
            )
            
    # 2. Nigeria English sample
    ng_en_dir = os.path.join(raw_dir, "Nigeria", "en")
    os.makedirs(ng_en_dir, exist_ok=True)
    ng_en_file = os.path.join(ng_en_dir, "labor_act.txt")
    if not os.path.exists(ng_en_file):
        with open(ng_en_file, "w", encoding="utf-8") as f:
            f.write(
                "Section 13 of the Labor Act mandates that overtime work must be compensated. "
                "Normal working hours shall be fixed by mutual agreement, and any excess hours "
                "shall be paid at overtime rates agreed upon between the employer and the trade union."
            )


def update_metadata_json(languages):
    """Dynamically write detected languages and African Alpha claim to metadata.json."""
    metadata_path = "metadata.json"
    if not os.path.exists(metadata_path):
        print("Warning: metadata.json not found. Creating placeholder.")
        # Setup basic metadata structure
        metadata = {
            "team_id": "your-team-id",
            "domain": "corporate_enterprise",
            "language_scope": [],
            "african_alpha_claim": False,
            "budget_laptop_claim": True,
            "submitter": {"name": "", "email": "", "github_handle": ""},
            "cross_disciplinary_pairing": {
                "discipline": "law",
                "load_bearing": True,
                "description": "Rights Navigator: offline compliance assistant."
            },
            "test_prompts": [],
            "model": {
                "name": "tiny-aya-global-q4_k_m",
                "runtime": "llama.cpp",
                "quantization": "GGUF Q4_K_M",
                "parameters_estimate": "3.3B",
                "packaging": "binary_bundle"
            },
            "_runtime": {
                "model_path": "model/tiny-aya-global-q4_k_m.gguf"
            }
        }
    else:
        with open(metadata_path, "r", encoding="utf-8") as f:
            metadata = json.load(f)

    # Convert set to sorted list
    lang_list = sorted(list(languages))
    metadata["language_scope"] = lang_list

    # Determine if any language is a registered African language
    has_african_lang = any(lang in AFRICAN_LANG_CODES for lang in lang_list)
    metadata["african_alpha_claim"] = has_african_lang

    with open(metadata_path, "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)
    print(f"Updated metadata.json: Language Scope = {lang_list} | African Alpha Claim = {has_african_lang}")


SEED_EXAMPLES = [
    {
        "country": "Rwanda",
        "question": "What are the requirements to register a private limited company in Rwanda?",
        "answer": (
            "Under Article 7 of Law N° 007/2021 of 05/02/2021 governing companies in Rwanda, "
            "a private limited company (Private Limited Company or 'Ltd') must fulfil the following: "
            "1° Its name must end with the words 'Private Limited Company' or the abbreviation 'Ltd'; "
            "2° It must have one or more shares that confer restricted transfer rights; "
            "3° It must have at least one shareholder; "
            "4° It must have one or more directors, at least one of whom must be ordinarily resident in Rwanda; "
            "5° It must have incorporation documents filed with the Registrar General."
        )
    },
    {
        "country": "Rwanda",
        "question": "What is the deadline for filing or disclosing annual accounts in Rwanda?",
        "answer": (
            "Under Article 88 of Law N° 007/2021 governing companies in Rwanda, the Board of Directors must "
            "disclose annual accounts, auditor's report, and directors' report within specific time limits: "
            "1° Within seven (7) months of the company's accounting reference date for a private company; "
            "2° Within four (4) months of the company's accounting reference date for a public company."
        )
    },
    {
        "country": "Rwanda",
        "question": "Can a Board of Directors authorize dividends to some shareholders but not others?",
        "answer": (
            "No. Under Article 70 of Law N° 007/2021, the Board of Directors cannot authorise dividends: "
            "1° in respect of some shares in a class, and not others of that class; or "
            "2° of a greater value per share in respect of some shares of a class than others of that class. "
            "This rule protects shareholder equality and prevents discriminatory profit distributions."
        )
    },
    {
        "country": "Rwanda",
        "question": "What documents must be delivered when transferring shares in a Rwandan company?",
        "answer": (
            "Under Article 75 of Law N° 007/2021, when shares are to be transferred, the following must be delivered to the company: "
            "1° A share transfer form signed by: (a) the shareholder or a person to whom the right to shares has been transmitted by law; "
            "(b) the transferee; "
            "2° If a share certificate was issued, the share certificate or evidence of its loss or destruction, and if required, an indemnity; "
            "3° For a person who acquired shares by operation of law, sufficient evidence of such transmission. "
            "Note: A share transfer form is NOT required where the transferee acquired shares by operation of law."
        )
    },
    {
        "country": "Rwanda",
        "question": "What are the penalties for disclosing false information about shareholding in Rwanda?",
        "answer": (
            "Under Article 352 of Law N° 007/2021 (as amended by Law N° 019/2023), a member or shareholder "
            "who discloses false or deceitful information on shareholding or beneficial ownership commits an offence. "
            "Upon conviction, the person is liable to: "
            "1° Imprisonment for a term of not less than three (3) years and not exceeding five (5) years; AND "
            "2° A fine of not less than five million Rwandan francs (FRW 5,000,000) but not exceeding ten million "
            "Rwandan francs (FRW 10,000,000)."
        )
    },
    {
        "country": "Rwanda",
        "question": "What is the penalty for a company failing to keep required records in Rwanda?",
        "answer": (
            "Under Article 326 of Law N° 007/2021 (as amended by Article 19 of Law N° 019/2023), "
            "a company which fails to keep the records or update them as required by law commits a fault "
            "and is liable to an administrative fine of not less than five hundred thousand Rwandan francs (FRW 500,000)."
        )
    },
    {
        "country": "Rwanda",
        "question": "When does a change of registered office address take effect in Rwanda?",
        "answer": (
            "Under Article 30 of Law N° 007/2021, every company must at all times maintain a registered office in Rwanda. "
            "A change of registered office takes effect on a date stated in the notice, but it cannot be earlier than "
            "five (5) working days after the notice is registered by the Registrar General."
        )
    },
    {
        "country": "Rwanda",
        "question": "Who qualifies as a beneficial owner of a company in Rwanda?",
        "answer": (
            "Under Article 116 bis of Law N° 007/2021 (inserted by Law N° 019/2023), a natural person is a beneficial owner if, "
            "whether acting alone or with another, they meet at least one of these conditions: "
            "1° They hold shares or exercise voting rights directly or indirectly, meeting the required threshold; "
            "2° They hold a right directly or indirectly to appoint or remove directors. "
            "Where no natural person can be identified using these criteria, the person holding a senior managerial position "
            "in the company must be identified as the beneficial owner. "
            "The required shareholding threshold is determined by instructions of the Registrar General."
        )
    },
    {
        "country": "Kenya",
        "question": "What does Kenyan law require employers to give to employees at the start of employment?",
        "answer": (
            "Under Section 4 of the Kenya Labour Relations Act (Sheria ya Kazi), every employer must provide every "
            "employee with a written contract of service within two months of starting work. "
            "Failure to provide a written contract results in a fine not exceeding fifty thousand shillings (KSh 50,000). "
            "Kwa Kiswahili: Kila mwajiri lazima ampe kila mfanyakazi mkataba wa maandishi wa huduma ndani ya miezi miwili "
            "tangu kuanza kazi. Kukosa kutoa mkataba kutasababisha faini isiyozidi shilingi elfu hamsini."
        )
    },
    {
        "country": "Kenya",
        "question": "What are the rules regarding redundancy termination in Kenya?",
        "answer": (
            "Under Section 40 of the Kenya Employment Act 2007, an employer shall not terminate a contract of service on "
            "account of redundancy unless: 1° The trade union and local labour officer are notified at least one month prior; "
            "2° Due regard is given to seniority, skill, and reliability; 3° Severance pay of not less than 15 days pay per completed year of service is paid."
        )
    },
    {
        "country": "Nigeria",
        "question": "How must overtime work be compensated under Nigerian labor law?",
        "answer": (
            "Under Section 13 of the Nigeria Labor Act, normal working hours are fixed by mutual agreement, "
            "industrial councils, or collective bargaining agreements. "
            "Any work performed in excess of these agreed hours is classified as overtime and must be compensated "
            "at overtime rates agreed upon between the employer and the employee or trade union. "
            "Failure to pay overtime rates constitutes a breach of the Labor Act."
        )
    },
]


def generate_training_data(retriever, output_path="data/train_data.jsonl"):
    """
    Compile a high-quality QLoRA instruction dataset from SQLite DB chunks.
    Uses strict quality filters to eliminate table-of-contents fragments,
    incomplete sentences, and mixed-language noise.
    """
    import sqlite3

    # Patterns that indicate a chunk is a table of contents listing, not a real clause
    TOC_BLOCKLIST = re.compile(
        r"(ingingo\s+ya\s+\d+\s*:|article\s+\d+\s*:|section\s+\d+\s*:.*article\s+\d+|"
        r"chapitre\s+[xiv]+|umutwe\s+wa\s+[xiv]+|table\s+of\s+contents|"
        r"\.{4,}|\[\.\.\.\.\.\])",
        re.IGNORECASE
    )

    # A good clause sentence starts with a capital letter and ends with a period
    GOOD_SENTENCE = re.compile(r"^[A-Z\u00C0-\u017E\u0041-\u005A\d].*[.!]$")

    # Pattern for corrupted PDF OCR text (e.g. repeated '6' characters replacing spaces or font glyphs)
    CORRUPT_OCR_PATTERN = re.compile(r"6{3,}|(\b6\b\s*){3,}|[a-zA-Z]6[a-zA-Z]|6\([0-9]+\)6|6[A-Za-z]+6")

    # Seed the output with hand-crafted high-quality examples first
    qa_pairs = []
    seen_answers = set()
    sys_template = (
        "You are Rights Navigator, a helpful offline legal compliance assistant. "
        "You answer questions accurately based on local laws of {country}, "
        "citing specific articles and legal provisions."
    )
    for seed in SEED_EXAMPLES:
        country = seed["country"]
        sys_inst = sys_template.format(country=country)
        text_format = (
            f"<|im_start|>system\n{sys_inst}<|im_end|>\n"
            f"<|im_start|>user\n{seed['question']}<|im_end|>\n"
            f"<|im_start|>assistant\n{seed['answer']}<|im_end|>"
        )
        qa_pairs.append({
            "country": country,
            "system": sys_inst,
            "instruction": seed['question'],
            "output": seed['answer'],
            "text": text_format
        })
        seen_answers.add(seed["answer"][:80])

    # Now auto-generate additional pairs from clean DB chunks
    with sqlite3.connect(retriever.db_path) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT content, country, language FROM chunks ORDER BY id")
        rows = cursor.fetchall()

    templates = {
        "obligations": [
            "Under {country} law, what must a company do regarding {topic}?",
            "What does {country} law require concerning {topic}?",
        ],
        "prohibitions": [
            "Under {country} law, what is prohibited regarding {topic}?",
            "Is {topic} allowed under the laws of {country}?",
        ],
        "penalties": [
            "What are the penalties under {country} law for {topic}?",
            "What is the fine or punishment in {country} for {topic}?",
        ],
    }

    for content, country, language in rows:
        content = content.strip()

        # Skip short chunks
        if len(content.split()) < 25:
            continue

        # Skip table-of-contents chunks
        if TOC_BLOCKLIST.search(content[:300]):
            continue

        # Skip chunks with heavy PDF OCR corruption
        if CORRUPT_OCR_PATTERN.search(content):
            continue

        # Only keep English content for training (model is multilingual already)
        if language not in ("en",):
            continue

        # Split into sentences
        sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z\d])", content)
        for sentence in sentences:
            sentence = sentence.strip()

            # Must be at least 15 words and look like a complete sentence
            words = sentence.split()
            if len(words) < 15 or not GOOD_SENTENCE.match(sentence):
                continue

            # Skip if it contains too many non-English article-list patterns or OCR corruption
            if TOC_BLOCKLIST.search(sentence) or CORRUPT_OCR_PATTERN.search(sentence):
                continue

            # Deduplicate by first 80 chars
            key = sentence[:80]
            if key in seen_answers:
                continue
            seen_answers.add(key)

            # Classify sentence type
            category = None
            lower = sentence.lower()
            if any(w in lower for w in ["must", "shall", "required to", "is required"]):
                category = "obligations"
            elif any(w in lower for w in ["cannot", "shall not", "must not", "prohibited", "not be required"]):
                category = "prohibitions"
            elif any(w in lower for w in ["fine", "penalty", "imprisonment", "liable to", "offence", "sanction"]):
                category = "penalties"

            if not category:
                continue

            # Extract a clean topic from article reference or first verb phrase
            article_match = re.search(r"Article\s+(\d+[a-z\s]*)?:?\s*([^.]{10,40})", sentence, re.IGNORECASE)
            if article_match:
                topic = article_match.group(2).strip().lower()
            else:
                topic = " ".join(words[1:6]).lower()
            topic = re.sub(r"[^\w\s]$", "", topic).strip()

            if len(topic) < 5:
                continue

            t_idx = len(qa_pairs) % len(templates[category])
            question = templates[category][t_idx].format(country=country, topic=topic)
            answer = f"Under the laws of {country} — {sentence}"
            sys_inst = sys_template.format(country=country)

            text_format = (
                f"<|im_start|>system\n{sys_inst}<|im_end|>\n"
                f"<|im_start|>user\n{question}<|im_end|>\n"
                f"<|im_start|>assistant\n{answer}<|im_end|>"
            )
            qa_pairs.append({
                "country": country,
                "system": sys_inst,
                "instruction": question,
                "output": answer,
                "text": text_format
            })

    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    
    # Save JSONL
    with open(output_path, "w", encoding="utf-8") as f:
        for pair in qa_pairs:
            f.write(json.dumps(pair, ensure_ascii=False) + "\n")

    # Save JSON (both in root and data/ directories)
    json_path = "training.json"
    data_json_path = os.path.join(os.path.dirname(output_path), "training.json")
    
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(qa_pairs, f, indent=2, ensure_ascii=False)
        
    with open(data_json_path, "w", encoding="utf-8") as f:
        json.dump(qa_pairs, f, indent=2, ensure_ascii=False)

    print(f"Compiled {len(qa_pairs)} quality-filtered training pairs to {output_path}, {json_path}, and {data_json_path} "
          f"({len(SEED_EXAMPLES)} hand-crafted seeds + {len(qa_pairs)-len(SEED_EXAMPLES)} auto-generated)")


def main():
    raw_dir = "raw_legislation"
    ensure_samples_exist(raw_dir)

    print("--- Starting Corpus and Metadata Synchronization ---")
    retriever = BM25Retriever()
    retriever.clear_index()

    detected_languages = set()
    total_files = 0

    # Scan raw_legislation/{Country}/{Language}/* (including text and PDF files)
    for country in os.listdir(raw_dir):
        country_path = os.path.join(raw_dir, country)
        if not os.path.isdir(country_path):
            continue
            
        for language in os.listdir(country_path):
            lang_path = os.path.join(country_path, language)
            if not os.path.isdir(lang_path):
                continue
                
            # Document scanner (captures text, markdown, and PDF formats)
            for file in os.listdir(lang_path):
                if file.lower().endswith((".txt", ".md", ".pdf")):
                    filepath = os.path.join(lang_path, file)
                    retriever.index_document(
                        filepath,
                        index_embeddings=False,
                        country=country,
                        language=language
                    )
                    detected_languages.add(language)
                    total_files += 1

    print(f"Total processed files: {total_files}")
    
    # Update files
    update_metadata_json(detected_languages)
    generate_training_data(retriever)
    print("--- Corpus Update Process Completed! ---")


if __name__ == "__main__":
    main()
