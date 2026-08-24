#!/usr/bin/env python3
"""
desktop_app.py — Rights Navigator application entry point.

Wires together:
  ui/components/sidebar.py   — left nav panel
  ui/components/chat_view.py — scrollable message area
  ui/components/input_bar.py — text entry + send button
  ui/components/dialogs.py   — settings, quick-questions
  rag_engine.py              — BM25 retrieval (existing)
  llama_cpp                  — in-process GGUF inference

Run:  python desktop_app.py
      (or double-click run_app.bat)
"""

import os
import json
import datetime
import threading
import urllib.request
import urllib.error
import sys
from pathlib import Path
from tkinter import messagebox

import customtkinter as ctk

from ui.theme import C, F, COUNTRY_FLAGS, SYSTEM_PROMPT, DEFAULT_SETTINGS
from ui.components.sidebar   import Sidebar
from ui.components.chat_view import ChatView
from ui.components.input_bar import InputBar
from ui.components.dialogs   import SettingsDialog, QuickQuestionsPanel

# ── Paths ─────────────────────────────────────────────────────────────────────
if getattr(sys, "frozen", False):
    BASE_DIR = Path(sys.executable).parent
else:
    BASE_DIR = Path(__file__).parent

MODEL_PATH = BASE_DIR / "model" / "rights-navigator-q4_k_m.gguf"
DB_PATH    = BASE_DIR / "data"  / "legal_kb.db"
EXPORT_DIR = BASE_DIR / "exports"
EXPORT_DIR.mkdir(exist_ok=True)

SERVER_URL = "http://localhost:8080/completion"

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


# ─────────────────────────────────────────────────────────────────────────────
# RAG Retriever Integration (using real rag_engine.py)
# ─────────────────────────────────────────────────────────────────────────────
from rag_engine import BM25Retriever
import orchestration

# Instantiate the real RAG engine retriever using our DB path
RETRIEVER = BM25Retriever(db_path=str(DB_PATH))

def retrieve(query: str, top_k: int, country: str) -> list[dict]:
    """Retrieves legal chunks using BM25Retriever from rag_engine.py with threshold filtering."""
    if not DB_PATH.exists():
        return []

    # Query the RAG engine
    results = RETRIEVER.retrieve(
        query=query,
        top_k=top_k,
        mode="bm25",
        country_filter=country
    )

    # Filter out low-confidence matches to prevent halluncinating wrong laws
    filtered = []
    for r in results:
        if r.get("score", 0.0) < 1.0:
            continue
        filtered.append({
            "content": r["content"],
            "country": r.get("country", country),
            "score":   r["score"]
        })
    return filtered


def build_context(chunks: list[dict]) -> str:
    if not chunks:
        return ""
    return "\n\n".join(
        f"[Source {i} — {c['country']}]\n{c['content'].strip()}"
        for i, c in enumerate(chunks, 1)
    )


# ─────────────────────────────────────────────────────────────────────────────
# Main Window
# ─────────────────────────────────────────────────────────────────────────────
class RightsNavigatorApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Rights Navigator — African Legal AI")
        self.geometry("1160x760")
        self.minsize(860, 600)
        self.configure(fg_color=C["bg"])

        # State
        self.llm            = None
        self.is_generating  = False
        self.cancel_generation = False
        self.country        = "All"
        self.chat_history   = []             # [{role, content}, …]
        self.export_log     = []             # (role, text, citations)
        self.settings       = DEFAULT_SETTINGS.copy()
        self.server_proc    = None

        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self._build_layout()
        threading.Thread(target=self._load_model, daemon=True).start()

    def _on_close(self):
        if getattr(self, "server_proc", None):
            try:
                self.server_proc.terminate()
            except Exception:
                pass
        self.destroy()

    # ─── Layout ───────────────────────────────────────────────────────────────
    def _build_layout(self):
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # Sidebar
        self.sidebar = Sidebar(
            self,
            on_country_change  = self._on_country_change,
            on_new_chat        = self._new_chat,
            on_quick_questions = self._open_quick,
            on_export          = self._export_chat,
            on_settings        = self._open_settings,
        )
        self.sidebar.grid(row=0, column=0, sticky="nsew")

        # Right column
        right = ctk.CTkFrame(self, fg_color=C["bg"], corner_radius=0)
        right.grid(row=0, column=1, sticky="nsew")
        right.grid_columnconfigure(0, weight=1)
        right.grid_rowconfigure(1, weight=1)

        # Top bar
        self._build_topbar(right)

        # Chat area
        self.chat = ChatView(right)
        self.chat.grid(row=1, column=0, sticky="nsew")

        # Input bar
        self.input_bar = InputBar(right, on_send=self._on_send, on_stop=self._on_stop)
        self.input_bar.grid(row=2, column=0, sticky="ew")

        # Welcome message
        self.chat.add_bot_bubble(
            "👋 Welcome to Rights Navigator!\n\n"
            "I'm your offline AI legal assistant covering:\n"
            "  🇰🇪 Kenya  •  🇳🇬 Nigeria  •  🇷🇼 Rwanda\n\n"
            "Use ⚡ Quick Questions in the sidebar for common topics, "
            "or just type your question below."
        )

    def _build_topbar(self, parent):
        bar = ctk.CTkFrame(parent, height=52, fg_color=C["panel"], corner_radius=0)
        bar.grid(row=0, column=0, sticky="ew")
        bar.grid_propagate(False)
        bar.grid_columnconfigure(0, weight=1)

        self._header_lbl = ctk.CTkLabel(
            bar,
            text="🌍 All jurisdictions — Ask anything about African law",
            font=F["small"], text_color=C["txt2"],
        )
        self._header_lbl.grid(row=0, column=0, sticky="w", padx=20)

        self._status_lbl = ctk.CTkLabel(
            bar, text="", font=F["xs"], text_color=C["txt3"]
        )
        self._status_lbl.grid(row=0, column=1, sticky="e", padx=20)

    # ─── Server Health Check ──────────────────────────────────────────────────
    def _load_model(self):
        """Poll llama-server /health until it responds, then mark as ready."""
        import time
        import subprocess

        def upd(msg, color=C["txt2"]):
            self.after(0, lambda: self.sidebar.set_status(msg, color))

        upd("⏳ Connecting to model…", C["orange"])

        health_url = SERVER_URL.replace("/completion", "/health")

        # Try to connect first
        server_detected = False
        try:
            with urllib.request.urlopen(health_url, timeout=2) as resp:
                data = json.loads(resp.read().decode())
                if data.get("status") in ("ok", "loading model"):
                    server_detected = True
        except Exception:
            pass

        # If not already running, auto-launch llama-server.exe if available
        if not server_detected:
            llama_exe = BASE_DIR / "llama-server.exe"
            if llama_exe.exists() and MODEL_PATH.exists():
                try:
                    upd("⏳ Starting local llama-server…", C["orange"])
                    creation_flag = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
                    self.server_proc = subprocess.Popen(
                        [
                            str(llama_exe),
                            "--model", str(MODEL_PATH),
                            "--port", "8080",
                            "--ctx-size", "4096",
                            "--threads", "4",
                            "--host", "127.0.0.1"
                        ],
                        cwd=str(BASE_DIR),
                        creationflags=creation_flag
                    )
                except Exception:
                    pass

        for _ in range(90):          # wait up to 90 s
            try:
                with urllib.request.urlopen(health_url, timeout=3) as resp:
                    data = json.loads(resp.read().decode())
                    if data.get("status") in ("ok", "loading model"):
                        self.server_ready = True
                        upd("✅ Server ready", C["green"])
                        self.after(0, lambda: self._status_lbl.configure(
                            text="llama-server  •  port 8080", text_color=C["txt3"]))
                        return
            except Exception:
                pass
            time.sleep(1)

        upd("❌ Server not found.\nRun start_server.bat\nin a separate terminal.", C["red"])


    # ─── Callbacks ────────────────────────────────────────────────────────────
    def _on_country_change(self, name: str):
        self.country = name
        flag  = COUNTRY_FLAGS.get(name, "")
        label = "All jurisdictions" if name == "All" else name
        self._header_lbl.configure(
            text=f"{flag} {label} — Ask anything about African law")
        self.sidebar.set_country_active(name)

    def _new_chat(self):
        self.chat.clear()
        self.chat_history.clear()
        self.export_log.clear()
        self.chat.add_info_bubble("🔄 New session started.")

    def _open_quick(self):
        QuickQuestionsPanel(self, on_select=self._inject_question)

    def _inject_question(self, q: str):
        self.input_bar.clear()
        self.input_bar._textbox.insert("1.0", q)
        self._on_send(q)

    def _open_settings(self):
        SettingsDialog(self, current=self.settings,
                       on_save=self.settings.update)

    def _export_chat(self):
        if not self.export_log:
            messagebox.showinfo("Export", "No messages to export yet.")
            return
        ts   = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        path = EXPORT_DIR / f"rights_navigator_{ts}.md"
        lines = [
            "# Rights Navigator — Chat Export\n",
            f"**Date:** {datetime.datetime.now():%Y-%m-%d %H:%M}  \n",
            f"**Jurisdiction:** {self.country}\n\n---\n\n",
        ]
        for role, text, citations in self.export_log:
            who = "**You**" if role == "user" else "**Rights Navigator**"
            lines.append(f"{who}: {text}\n\n")
            if citations:
                lines += ["**Sources:**\n"]
                lines += [f"- {c['country']}: {c['content'][:80].strip()}…\n"
                          for c in citations]
                lines.append("\n")
            lines.append("\n")
        path.write_text("".join(lines), encoding="utf-8")
        messagebox.showinfo("Exported", f"Saved to:\n{path}")

    # ─── Send & Generate ──────────────────────────────────────────────────
    def _on_send(self, text: str = None):
        query = text or self.input_bar.get_text()
        if not query or self.is_generating:
            return
        if not getattr(self, "server_ready", False):
            self.chat.add_info_bubble(
                "⏳ Server not ready. Run start_server.bat in a separate terminal."
            )
            return

        self.input_bar.clear()
        self.input_bar.set_enabled(False)
        self.chat.add_user_bubble(query)
        self.export_log.append(("user", query, []))
        self.chat_history.append({"role": "user", "content": query})
        self.is_generating = True
        self.cancel_generation = False

        threading.Thread(target=self._generate, args=(query,), daemon=True).start()

    def _on_stop(self):
        self.cancel_generation = True
        self.chat.add_info_bubble("⏹ Generation stopped by user.")

    def _generate(self, query: str):
        # 1. Situation extraction — convert narrative/question to a precise legal issue
        history_for_extraction = self.chat_history[:-1]  # exclude the user turn just added
        try:
            extracted = orchestration.extract_situation(query, history_for_extraction)
        except Exception:
            extracted = {
                "legal_domain":           "unknown",
                "core_legal_issue":       query,
                "urgency_detected":       False,
                "needs_clarification":    False,
                "clarification_question": None,
            }

        # If the model needs clarification before it can help, short-circuit
        if extracted.get("needs_clarification") and extracted.get("clarification_question"):
            clarification = extracted["clarification_question"]
            self.chat_history.append({"role": "assistant", "content": clarification})
            self.export_log.append(("assistant", clarification, []))
            def show_clarification():
                lbl, col = self.chat.add_streaming_bubble()
                lbl.configure(text=clarification)
                self.chat.append_citations(col, [])
                self.input_bar.set_enabled(True)
                self.input_bar.focus()
                self.is_generating = False
            self.after(0, show_clarification)
            return

        core_issue = extracted.get("core_legal_issue") or query
        urgency    = bool(extracted.get("urgency_detected", False))

        # 2. RAG — retrieve on extracted issue, not the raw query
        chunks  = retrieve(core_issue, self.settings["top_k"], self.country)
        context = build_context(chunks)

        # 3. Build prompt using tiny-aya special turn tokens
        sys_msg = SYSTEM_PROMPT
        if urgency:
            sys_msg = "⚠️ URGENCY DETECTED — the user may need to act immediately.\n\n" + sys_msg
        if context:
            sys_msg += f"\n\nRELEVANT LEGAL CONTEXT (retrieved for issue: '{core_issue}'):\n{context}"
        
        prompt_parts = [f"<|START_OF_TURN_TOKEN|><|SYSTEM_TOKEN|>{sys_msg}<|END_OF_TURN_TOKEN|>"]
        for turn in self.chat_history[:-1][-6:]:
            role = turn["role"]
            content = turn["content"]
            if role == "user":
                prompt_parts.append(f"<|START_OF_TURN_TOKEN|><|USER_TOKEN|>{content}<|END_OF_TURN_TOKEN|>")
            elif role == "assistant":
                prompt_parts.append(f"<|START_OF_TURN_TOKEN|><|CHATBOT_TOKEN|>{content}<|END_OF_TURN_TOKEN|>")
        prompt_parts.append(f"<|START_OF_TURN_TOKEN|><|USER_TOKEN|>{query}<|END_OF_TURN_TOKEN|>")
        prompt_parts.append("<|START_OF_TURN_TOKEN|><|CHATBOT_TOKEN|>")
        prompt = "".join(prompt_parts)

        # 4. Streaming bubble
        result = [None, None]
        ready  = threading.Event()
        def make():
            lbl, col = self.chat.add_streaming_bubble()
            result[0], result[1] = lbl, col
            ready.set()
        self.after(0, make)
        ready.wait()
        lbl, col = result

        # 5. POST to llama-server /completion with stream: True
        payload = json.dumps({
            "prompt":         prompt,
            "n_predict":      self.settings["max_tokens"],
            "temperature":    self.settings["temperature"],
            "repeat_penalty": self.settings.get("repeat_penalty", 1.15),
            "stop":           ["<|END_OF_TURN_TOKEN|>", "<|START_OF_TURN_TOKEN|>"],
            "stream":         True,
        }).encode()
        req = urllib.request.Request(
            SERVER_URL, data=payload,
            headers={"Content-Type": "application/json"},
        )
        
        full = ""
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                while not self.cancel_generation:
                    line = resp.readline()
                    if not line:
                        break
                    line = line.strip()
                    if line.startswith(b"data:"):
                        try:
                            data_json = json.loads(line[5:].decode("utf-8").strip())
                            token = data_json.get("content", "")
                            full += token
                            # Strip Aya model special tokens that occasionally leak into output
                            for tok in ["<|END_OF_TURN_TOKEN|>", "<|START_OF_TURN_TOKEN|>",
                                        "<|CHATBOT_TOKEN|>", "<|USER_TOKEN|>", "<|SYSTEM_TOKEN|>"]:
                                full = full.replace(tok, "")
                            # Update the label text on the main thread in real-time
                            self.after(0, lambda text_val=full.strip(): lbl.configure(text=text_val))
                            if data_json.get("stop", False):
                                break
                        except Exception:
                            pass
        except Exception as e:
            if not self.cancel_generation:
                full = f"❌ Server error: {e}"
                self.after(0, lambda: lbl.configure(text=full))

        if self.cancel_generation:
            full = full.strip() + "\n\n⏹ [Generation stopped by user]"
            self.after(0, lambda text_val=full: lbl.configure(text=text_val))

        # 6. Finalise
        self.chat_history.append({"role": "assistant", "content": full})
        self.export_log.append(("assistant", full, chunks))

        def finish():
            self.chat.append_citations(col, chunks)
            self.input_bar.set_enabled(True)
            self.input_bar.focus()
            self.is_generating = False
        self.after(0, finish)


# ─────────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    app = RightsNavigatorApp()
    app.mainloop()
