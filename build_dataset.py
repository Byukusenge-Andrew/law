#!/usr/bin/env python3
"""
build_dataset.py - Offline Synthetic Legal Dataset Generator.
Parses raw statutory texts and drafts structured QA pairs for QLoRA training
using keyword heuristic parsing (requires zero network or external API calls).
"""

import os
import re
import json

# Sample template questions based on regex match categories
TEMPLATES = {
    "obligations": [
        "What are the obligations regarding {topic}?",
        "What is required under the law concerning {topic}?",
        "According to the regulations, what must be done for {topic}?"
    ],
    "prohibitions": [
        "What is prohibited regarding {topic}?",
        "What are the restrictions on {topic}?",
        "Is {topic} allowed under the rules?"
    ],
    "penalties": [
        "What are the penalties or fines for {topic}?",
        "What happens if an operator violates rules regarding {topic}?",
        "What is the punishment for non-compliance on {topic}?"
    ]
}


def extract_topic_from_sentence(sentence, section_num=None):
    """Clean sentence and extract a concise topic for template rendering."""
    # Remove leading section numbers or citations
    clean = re.sub(r"^(section\s+\d+|sub-section\s+\d+|\d+\.)", "", sentence, flags=re.IGNORECASE).strip()
    
    # Take the first 5-8 words to form a general topic phrase
    words = clean.split()
    topic = " ".join(words[:6]).lower()
    # Strip trailing punctuation
    topic = re.sub(r"[^\w\s]$", "", topic)
    return topic


def generate_qa_pairs(filepath):
    """Scan file content and generate high-quality QA pairs using text heuristics."""
    qa_pairs = []
    
    if not os.path.exists(filepath):
        print(f"Error: File '{filepath}' does not exist.")
        return []

    with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
        text = f.read()

    # Split text into paragraphs
    paragraphs = text.split("\n\n")
    
    for paragraph in paragraphs:
        paragraph = paragraph.strip()
        if len(paragraph) < 40:
            continue
        
        # Check if paragraph contains section numbers
        sec_match = re.search(r"\b(section|sehemu)\s+(\d+)", paragraph, re.IGNORECASE)
        section_label = f"Section {sec_match.group(2)}" if sec_match else "the statutory guidelines"

        # Split paragraph into sentences
        sentences = re.split(r"(?<=[.!?])\s+", paragraph)
        for sentence in sentences:
            sentence = sentence.strip()
            if len(sentence) < 30:
                continue
            
            # Determine category based on keywords
            category = None
            if any(w in sentence.lower() for w in ["must", "shall", "required", "obliged", "ni lazima"]):
                category = "obligations"
            elif any(w in sentence.lower() for w in ["prohibited", "forbidden", "illegal", "cannot", "haaruhusiwi"]):
                category = "prohibitions"
            elif any(w in sentence.lower() for w in ["penalty", "fine", "imprisonment", "offence", "adhabu", "faini"]):
                category = "penalties"

            if category:
                topic = extract_topic_from_sentence(sentence)
                if not topic:
                    continue

                # Choose template
                t_idx = len(qa_pairs) % len(TEMPLATES[category])
                question = TEMPLATES[category][t_idx].format(topic=topic)
                
                # Format answer
                answer = f"According to {section_label}, {sentence}"
                
                # Standard System Instruction
                sys_inst = (
                    "You are Rights Navigator, a helpful offline legal compliance assistant. "
                    "You answer questions accurately based on local African laws, citing the specific sections."
                )

                # Assemble into Qwen Chat format
                text_format = (
                    f"<|im_start|>system\n{sys_inst}<|im_end|>\n"
                    f"<|im_start|>user\n{question}<|im_end|>\n"
                    f"<|im_start|>assistant\n{answer}<|im_end|>"
                )
                
                qa_pairs.append({
                    "system": sys_inst,
                    "instruction": question,
                    "output": answer,
                    "text": text_format
                })

    return qa_pairs


def main():
    import argparse
    parser = argparse.ArgumentParser(description="Generate synthetic legal datasets.")
    parser.add_argument("--input_dir", type=str, default="data/legal_texts", help="Directory with raw legal .txt files")
    parser.add_argument("--output_file", type=str, default="data/train_data.jsonl", help="Output dataset JSONL file")
    args = parser.parse_args()

    # Ensure directories exist
    os.makedirs(args.input_dir, exist_ok=True)
    os.makedirs(os.path.dirname(args.output_file), exist_ok=True)

    # Put a sample file in input_dir if it's empty
    if not os.listdir(args.input_dir):
        sample_path = os.path.join(args.input_dir, "sample_act.txt")
        print(f"Input directory is empty. Writing sample act to {sample_path}...")
        with open(sample_path, "w", encoding="utf-8") as f:
            f.write(
                "Section 4 of the Employment Act states that every employer must provide "
                "each employee with a written contract of service within two months of engagement. "
                "Failure to provide a contract shall attract a fine not exceeding fifty thousand shillings.\n\n"
                "Section 12 of the Act outlines that employment of children under the age of thirteen "
                "is strictly prohibited. Any violation is an offence punishable by imprisonment."
            )

    all_pairs = []
    for file in os.listdir(args.input_dir):
        if file.endswith(".txt"):
            filepath = os.path.join(args.input_dir, file)
            pairs = generate_qa_pairs(filepath)
            all_pairs.extend(pairs)

    # Save to JSONL
    with open(args.output_file, "w", encoding="utf-8") as f:
        for pair in all_pairs:
            f.write(json.dumps(pair) + "\n")

    print(f"\nSuccess: Auto-generated {len(all_pairs)} QA dataset pairs from data files.")
    print(f"Dataset stored at: {args.output_file}")


if __name__ == "__main__":
    main()
