"""
ui/components/chat_view.py — Scrollable chat message area.
Renders user and bot message bubbles, streaming output, and source citations.
"""
import customtkinter as ctk
from ui.theme import C, F, COUNTRY_FLAGS


class ChatView(ctk.CTkScrollableFrame):
    """
    The main chat area. Renders message bubbles and handles streaming text.
    Does NOT own any model or RAG logic — it only knows how to display things.
    """

    def __init__(self, parent, **kwargs):
        super().__init__(
            parent, fg_color=C["bg"], corner_radius=0,
            scrollbar_button_color=C["card2"],
            scrollbar_button_hover_color=C["accent"],
            **kwargs,
        )

    # ── Public render methods ─────────────────────────────────────────────────
    def add_user_bubble(self, text: str):
        outer = ctk.CTkFrame(self, fg_color="transparent")
        outer.pack(fill="x", padx=20, pady=(10, 2))

        bubble = ctk.CTkFrame(outer, fg_color=C["user_bg"], corner_radius=14)
        bubble.pack(side="right")
        ctk.CTkLabel(
            bubble, text=text, font=F["body"], text_color="#FFFFFF",
            wraplength=540, justify="left", anchor="w",
        ).pack(padx=16, pady=10)

    def add_bot_bubble(self, text: str, citations: list = None) -> ctk.CTkLabel:
        """Render a complete bot message and return its label."""
        col, lbl = self._make_bot_shell(text)
        if citations:
            self._add_citations(col, citations)
        return lbl

    def add_streaming_bubble(self):
        """
        Create a bot bubble with live thinking/reasoning header and return
        (label, col_frame, thinking_label) so the caller can update thinking
        status and stream the answer text.
        """
        col, lbl, think_box, think_lbl = self._make_bot_shell_with_thinking()
        return lbl, col, think_box, think_lbl

    def add_info_bubble(self, text: str):
        """Render a system/info message (grey, centred)."""
        f = ctk.CTkFrame(self, fg_color="transparent")
        f.pack(fill="x", padx=40, pady=6)
        ctk.CTkLabel(f, text=text, font=F["small"], text_color=C["txt2"],
                     wraplength=600, justify="center").pack()

    def clear(self):
        for w in self.winfo_children():
            w.destroy()

    # ── Private helpers ───────────────────────────────────────────────────────
    def _make_bot_shell(self, initial_text: str):
        """Build the bot bubble scaffolding and return (col, label)."""
        outer = ctk.CTkFrame(self, fg_color="transparent")
        outer.pack(fill="x", padx=20, pady=(4, 2))

        row = ctk.CTkFrame(outer, fg_color="transparent")
        row.pack(side="left", fill="x", expand=True)

        ctk.CTkLabel(row, text="⚖️", font=F["avatar"]).pack(
            side="left", anchor="n", padx=(0, 10), pady=(2, 0))

        col = ctk.CTkFrame(row, fg_color="transparent")
        col.pack(side="left", fill="x", expand=True)

        bubble = ctk.CTkFrame(col, fg_color=C["card"], corner_radius=14)
        bubble.pack(fill="x")

        clean = initial_text.replace("**", "").replace("*", "")
        lbl = ctk.CTkLabel(
            bubble, text=clean, font=F["body"], text_color=C["txt"],
            wraplength=640, justify="left", anchor="nw",
        )
        lbl.pack(padx=16, pady=12, anchor="w", fill="x")

        self._attach_copy_btn(bubble, lbl)
        return col, lbl

    def _make_bot_shell_with_thinking(self):
        """Build the bot bubble with a dedicated live thinking status box."""
        outer = ctk.CTkFrame(self, fg_color="transparent")
        outer.pack(fill="x", padx=20, pady=(4, 2))

        row = ctk.CTkFrame(outer, fg_color="transparent")
        row.pack(side="left", fill="x", expand=True)

        ctk.CTkLabel(row, text="⚖️", font=F["avatar"]).pack(
            side="left", anchor="n", padx=(0, 10), pady=(2, 0))

        col = ctk.CTkFrame(row, fg_color="transparent")
        col.pack(side="left", fill="x", expand=True)

        # ── Thinking Status Box ──────────────────────────────
        think_box = ctk.CTkFrame(col, fg_color=C["card2"], corner_radius=10)
        think_box.pack(fill="x", pady=(0, 6))

        think_header = ctk.CTkFrame(think_box, fg_color="transparent")
        think_header.pack(fill="x", padx=12, pady=(6, 4))

        think_icon_lbl = ctk.CTkLabel(
            think_header, text="🧠 Thinking Process...",
            font=F["mono"], text_color=C["accent"]
        )
        think_icon_lbl.pack(side="left")

        think_lbl = ctk.CTkLabel(
            think_box, text="🔍 Searching Rwandan statutory database...",
            font=F["xs"], text_color=C["txt2"], justify="left", anchor="w", wraplength=620
        )
        think_lbl.pack(fill="x", padx=12, pady=(0, 8))

        # ── Main Response Bubble ─────────────────────────────
        bubble = ctk.CTkFrame(col, fg_color=C["card"], corner_radius=14)
        bubble.pack(fill="x")

        lbl = ctk.CTkLabel(
            bubble, text="▌", font=F["body"], text_color=C["txt"],
            wraplength=640, justify="left", anchor="nw",
        )
        lbl.pack(padx=16, pady=12, anchor="w", fill="x")

        self._attach_copy_btn(bubble, lbl)
        return col, lbl, think_box, think_lbl

    def _attach_copy_btn(self, bubble: ctk.CTkFrame, label: ctk.CTkLabel):
        def copy():
            self.clipboard_clear()
            self.clipboard_append(label.cget("text").replace("▌", ""))
            btn.configure(text="✓ Copied!", text_color=C["green"])
            self.after(2000, lambda: btn.configure(text="📋 Copy",
                                                   text_color=C["txt3"]))
        btn = ctk.CTkButton(
            bubble, text="📋 Copy", width=72, height=22,
            fg_color="transparent", hover_color=C["card2"],
            text_color=C["txt3"], font=F["xs"], anchor="w",
            command=copy,
        )
        btn.pack(anchor="e", padx=10, pady=(0, 8))

    def _add_citations(self, col: ctk.CTkFrame, citations: list):
        box = ctk.CTkFrame(col, fg_color=C["card2"], corner_radius=10)
        box.pack(fill="x", pady=(4, 0))
        ctk.CTkLabel(box, text="📚 Sources", font=F["label"],
                     text_color=C["txt2"]).pack(anchor="w", padx=12, pady=(8, 4))
        for i, c in enumerate(citations, 1):
            flag  = COUNTRY_FLAGS.get(c.get("country", ""), "📄")
            ctry  = c.get("country", "")
            prev  = c.get("content", "")[:100].strip().replace("\n", " ")
            ctk.CTkLabel(
                box,
                text=f"  {i}. {flag} {ctry} — {prev}…",
                font=F["mono"], text_color=C["cite"],
                wraplength=620, anchor="w", justify="left",
            ).pack(anchor="w", padx=12, pady=2)
        ctk.CTkFrame(box, height=6, fg_color="transparent").pack()

    def append_citations(self, col: ctk.CTkFrame, citations: list):
        """Public wrapper used by app after streaming ends."""
        if citations:
            self._add_citations(col, citations)
