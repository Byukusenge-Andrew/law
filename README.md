# ⚖️ Rights Navigator

> **Offline-Capable African Legal AI & Corporate Compliance Assistant**  
> *Translating, interpreting, and grounding legal compliance for MSMEs and workers across Africa.*

---

## 📋 Table of Contents

- [Overview](#-overview)
- [Key Features](#-key-features)
- [System Requirements](#-system-requirements)
- [Project Architecture](#-project-architecture)
- [Directory Structure](#-directory-structure)
- [Quick Start Guide](#-quick-start-guide)
  - [1. Environment Setup](#1-environment-setup)
  - [2. Model Weights Setup](#2-model-weights-setup)
  - [3. Running the Inference Server](#3-running-the-inference-server)
  - [4. Launching User Interfaces](#4-launching-user-interfaces)
- [Developer & Power User Workflows](#-developer--power-user-workflows)
  - [Ingesting Legislation & Corpus Sync](#ingesting-legislation--corpus-sync)
  - [Model Context Protocol (MCP) Server](#model-context-protocol-mcp-server)
  - [Fine-Tuning Pipeline](#fine-tuning-pipeline)
  - [Telemetry & Benchmarking](#telemetry--benchmarking)
  - [Standalone Production Build Pipeline](#standalone-production-build-pipeline)
- [Technical Telemetry & Resource Footprint](#-technical-telemetry--resource-footprint)
- [License](#-license)

---

## 🌐 Overview

In many regions across Africa, Micro, Small, and Medium Enterprises (MSMEs) and individual operators face substantial barriers to understanding local labor laws, corporate governance structures, and business registration requirements:
* **Access Constraints:** High internet costs and spotty connectivity make cloud-based AI solutions impractical for offline operations.
* **Language Barriers:** Official statutory documents are often written in formal legal English or French, creating friction for local business owners operating in native African languages.
* **Complexity:** Deciphering statutory clauses into actionable compliance checklists requires costly legal counsel.

**Rights Navigator** is a privacy-first, offline-capable legal assistant engineered to run locally on low-cost budget laptops (within a **7 GB RAM ceiling**). Powered by Cohere's quantized `tiny-aya-global` (3.35B) model and a zero-embedding BM25 RAG engine, it translates complex statutory clauses into clear, grounded, cited legal guidance supporting English, French, Swahili, Yoruba, Hausa, Igbo, Zulu, Amharic, and Kinyarwanda.

---

## ✨ Key Features

- **🔒 100% Offline & Private:** Operates entirely locally with zero external API calls, protecting sensitive business inquiries.
- **⚡ Ultra-Low RAM Footprint:** Peak memory usage of ~**2.64 GB RAM**, far below the 7.0 GB threshold, ensuring smooth execution alongside other applications.
- **🎯 Grounded Legal Retrieval (RAG):** Uses SQLite-backed BM25 keyword search with optional semantic embeddings, filtering results dynamically by jurisdiction (e.g., Kenya, Nigeria, Rwanda) and language.
- **🗣️ Multilingual Native Support:** Translates and interprets legal issues across major African languages and English/French.
- **💻 Dual User Interfaces:**
  - **Streamlit Web App (`app.py`):** Feature-rich glassmorphism web console with country/language filters and citation cards.
  - **CustomTkinter Desktop App (`desktop_app.py`):** Sleek, native desktop interface featuring collapsible sidebars, quick-question templates, and offline chat export.
- **🔌 Model Context Protocol (MCP) Server (`mcp_server.py`):** Exposes standard stdio JSON-RPC tools for LLM agents to query legislation and dynamically index PDF/text files.
- **⚙️ Complete Developer Pipeline:** Automated corpus update scripts (`update_corpus.py`), fine-tuning scripts (`build_dataset.py`, `fine_tune.py`), benchmarking telemetry (`benchmark.py`), and code obfuscation / PyInstaller standalone bundler (`build.bat`).

---

## 🖥️ System Requirements

| Component | Minimum Specification | Recommended Specification |
| :--- | :--- | :--- |
| **OS** | Windows 10/11, macOS 12+, or Ubuntu 20.04+ | Windows 11 / Linux (64-bit) |
| **CPU** | 4 Cores (x86_64 or ARM64) | 4+ Cores (AVX2 / AVX-512 supported) |
| **RAM** | 4 GB | 8 GB (Application peak ~2.64 GB) |
| **Storage** | 3.5 GB free space | 5 GB SSD free space |
| **Python** | 3.10 or 3.11 | 3.10 or 3.11 |

---

## 🏗️ Project Architecture

```
                    ┌──────────────────────────────────────────────┐
                    │               User Interfaces                │
                    │  Streamlit (app.py) / Desktop (desktop_app.py)│
                    └──────────────────────┬───────────────────────┘
                                           │
                                           ▼
                    ┌──────────────────────────────────────────────┐
                    │          Orchestration Pipeline              │
                    │          (orchestration.py)                  │
                    │  - Situation Extraction                      │
                    │  - BM25 Retrieval & Score Gating             │
                    │  - Grounded LLM Context Construction         │
                    └───────┬──────────────────────────────┬───────┘
                            │                              │
                            ▼                              ▼
            ┌──────────────────────────────┐     ┌─────────────────────────────┐
            │   BM25 / Hybrid RAG Engine   │     │  Local Inference Server     │
            │      (rag_engine.py)         │     │ (llama-server / llama_cpp)  │
            │  SQLite KB (legal_kb.db)     │     │ tiny-aya-global (Q4_K_M)    │
            └──────────────────────────────┘     └─────────────────────────────┘
```

---

## 📁 Directory Structure

```
law/
├── app.py                      # Streamlit Web Application entry point
├── desktop_app.py              # CustomTkinter GUI Desktop Application entry point
├── orchestration.py            # Multi-turn legal reasoning & RAG pipeline
├── rag_engine.py               # SQLite BM25 retriever & PDF text extraction engine
├── mcp_server.py               # Model Context Protocol (MCP) stdio server
├── update_corpus.py            # Ingests raw legislation into SQLite DB & updates metadata
├── build_dataset.py            # Converts raw corpus into JSONL fine-tuning dataset
├── fine_tune.py                # PyTorch / PEFT / QLoRA GPU training pipeline
├── fine_tune.ipynb             # Jupyter Notebook version of fine-tuning workflow
├── benchmark.py                # Telemetry & benchmark evaluation script (TPS, latency)
├── REPORT.md                   # Technical submission report & architectural decisions
├── model_improvement_guide.md  # Detailed guide for fine-tuning & model deployment
├── requirements.txt            # Python package dependencies
│
├── start_server.bat            # Windows batch script to launch llama-server (port 8080)
├── run_app.bat                 # Windows batch script to start desktop app with venv
├── build.bat                   # Standalone obfuscation & PyInstaller build pipeline
├── download_model.sh           # Shell script to download GGUF weights from Hugging Face
│
├── ui/                         # Desktop UI components & styling
│   ├── theme.C                 # Color tokens, fonts, system prompts, flags
│   └── components/             # CustomTkinter components (sidebar, chat, input bar)
├── data/                       # Legal database & JSONL training datasets
│   ├── legal_kb.db             # Pre-built SQLite database with indexed statutory chunks
│   └── train_data.jsonl        # Fine-tuning training pairs
├── raw_legislation/            # Raw text legislation organized by Country/Language
│   ├── Kenya/ (sw, en)
│   ├── Nigeria/ (en)
│   └── Rwanda/ (fr, en)
└── model/                      # Target directory for GGUF model weights
    └── rights-navigator-q4_k_m.gguf
```

---

## 🚀 Quick Start Guide

### 1. Environment Setup

Clone the repository and set up a Python virtual environment:

```bash
# Create and activate virtual environment
python -m venv venv

# On Windows (PowerShell / Command Prompt):
venv\Scripts\activate

# On Linux / macOS:
source venv/bin/activate

# Install required dependencies
pip install -r requirements.txt
```

---

### 2. Model Weights Setup

The application uses **Cohere `tiny-aya-global` (3.35B)** fine-tuned on African statutory data and quantized to **GGUF `Q4_K_M`** (~2.14 GB).

Download the model file and place it in the `model/` directory:

- **Trained Model Weights (Google Drive):** [Download `rights-navigator-q4_k_m.gguf`](https://drive.google.com/file/d/1EOzR-8KOoKiV6hDJWNQ0oMUsJDuMUiA1/view?usp=drive_link)
- **Base Model Weights (Hugging Face):** [tiny-aya-global-q4_k_m.gguf](https://huggingface.co/CohereLabs/tiny-aya-global-GGUF/resolve/main/tiny-aya-global-q4_k_m.gguf)
- **Target Local Path:** `model/rights-navigator-q4_k_m.gguf`

*Alternatively, run `download_model.sh` (Linux/macOS) or let `build.bat` automatically download it on Windows.*

---

### 3. Running the Inference Server

Start the local `llama-server` background process on port 8080:

#### Windows:
Double-click `start_server.bat` or run:
```cmd
start_server.bat
```

#### Linux / macOS:
```bash
llama-server \
  --model model/rights-navigator-q4_k_m.gguf \
  --port 8080 \
  --ctx-size 4096 \
  --threads 4 \
  --host 0.0.0.0
```

---

### 4. Launching User Interfaces

#### Option A: Streamlit Web Application
```bash
streamlit run app.py
```
Open your browser at `http://localhost:8501`.

#### Option B: Desktop CustomTkinter Application
Double-click `run_app.bat` or execute:
```bash
python desktop_app.py
```

---

## 🛠️ Developer & Power User Workflows

### Ingesting Legislation & Corpus Sync

To index new laws, acts, or business registration guidelines:

1. Place raw text (`.txt`) or PDF (`.pdf`) documents in `raw_legislation/{Country}/{Language}/` (e.g., `raw_legislation/Rwanda/fr/company_law.txt`).
2. Run the corpus update pipeline:

```bash
python update_corpus.py
```

This will automatically:
- Parse and chunk documents into standard legal sections.
- Populate `data/legal_kb.db` with text and metadata tags.
- Update `metadata.json` language claims.
- Generate an updated training dataset (`data/train_data.jsonl`).

---

### Model Context Protocol (MCP) Server

Rights Navigator includes an integrated stdio-based MCP server (`mcp_server.py`), allowing LLM agent frameworks (such as Antigravity, Claude Desktop, or custom MCP clients) to query and update the knowledge base.

#### Test MCP Server Tools:
```bash
python mcp_server.py
```

#### Available MCP Tools:
- `query_legislation(query, country, language, limit)`: Search statutory database for relevant clauses.
- `list_available_jurisdictions()`: List all indexed countries and language codes.
- `index_new_document(filepath, country, language)`: Dynamically parse and index a PDF/text file into SQLite.

---

### Fine-Tuning Pipeline

To fine-tune `tiny-aya-global` on custom local legal datasets:

1. Build the training dataset:
   ```bash
   python build_dataset.py
   ```
2. Execute GPU training (requires PyTorch with CUDA):
   ```bash
   python fine_tune.py
   ```
   *Or open `fine_tune.ipynb` in Google Colab / Jupyter for interactive GPU fine-tuning.*

Refer to [model_improvement_guide.md](file:///d:/Copy%20of%20studies/law/model_improvement_guide.md) for detailed hyperparameter configurations.

---

### Telemetry & Benchmarking

Run automated benchmark tests against the local server to evaluate inference speed (Tokens/sec), first-token latency, and citation accuracy:

```bash
python benchmark.py
```

Sample Benchmark Output:
```
==================================================
  Rights Navigator — Telemetry Benchmark Suite
==================================================
  Server URL: http://localhost:8080/v1/chat/completions
  Total Test Prompts: 4
--------------------------------------------------
  [Pass 1/4] Query: Minimum wage policy in Kenya?
  Elapsed: 1.25s | Estimated Tokens: 24 | TPS: 19.20
  Source Citation Detected: YES
--------------------------------------------------
  Average Throughput: 18.75 TPS
  Peak Memory RSS: 2.64 GB
```

---

### Standalone Production Build Pipeline

To compile an obfuscated, standalone Windows executable distribution (which packs all UI components, RAG database, binaries, and launchers):

```cmd
build.bat
```

The output will be placed in `dist/RightsNavigator/`. Users can launch the app directly by running `Run_RightsNavigator.bat`.

---

## 📊 Technical Telemetry & Resource Footprint

| Metric | Measured Value | Competition Limit | Compliance Status |
| :--- | :--- | :--- | :--- |
| **Model Weights Size** | `2.14 GB` | N/A | ✅ Optimal `Q4_K_M` |
| **Context Window Size** | `4096 tokens` | N/A | ✅ ~500 MB RAM |
| **Peak Memory (RSS)** | `2.64 GB` | `7.00 GB` | ✅ 4.36 GB RAM headroom |
| **Inference Speed** | `18.5 tok/sec` | `15.0 tok/sec` | ✅ 123% of target performance |
| **First Token Latency** | `110 ms` | N/A | ✅ Instant response |
| **Peak CPU Temperature** | `74°C` | `85°C` | ✅ Thermal safe (`-t 4` cores) |

---

## 📄 License

Distributed under the Apache 2.0 License. See `LICENSE` for more information.
