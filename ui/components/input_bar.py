"""
ui/components/input_bar.py — Bottom message input bar component.
Handles text entry, Send button, char counter, and keyboard shortcuts.
"""
import customtkinter as ctk
from ui.theme import C, F


class InputBar(ctk.CTkFrame):
    """
    The bottom input area. Calls on_send(text) when the user submits.
    The caller owns clearing/disabling logic via public methods.
    """

    def __init__(self, parent, on_send, on_stop=None, **kwargs):
        super().__init__(parent, fg_color=C["panel"], corner_radius=0, **kwargs)
        self._on_send_cb = on_send
        self._on_stop_cb = on_stop
        self._is_generating = False
        self.grid_columnconfigure(0, weight=1)
        self._build()

    def _build(self):
        # ── Input card ──
        card = ctk.CTkFrame(
            self, fg_color=C["input"], corner_radius=12,
            border_width=1, border_color=C["border"],
        )
        card.grid(row=0, column=0, padx=16, pady=(14, 4), sticky="ew")
        card.grid_columnconfigure(0, weight=1)

        self._textbox = ctk.CTkTextbox(
            card, height=48, font=F["body"],
            fg_color="transparent", text_color=C["txt"],
            border_width=0, wrap="word", activate_scrollbars=False,
        )
        self._textbox.grid(row=0, column=0, padx=(14, 0), pady=8, sticky="ew")
        self._textbox.bind("<Return>",     self._on_return)
        self._textbox.bind("<KeyRelease>", self._on_key)

        self._send_btn = ctk.CTkButton(
            card, text="▶", width=44, height=44,
            fg_color=C["accent"], hover_color=C["accent2"],
            font=("Segoe UI", 15, "bold"), corner_radius=8,
            command=self._submit,
        )
        self._send_btn.grid(row=0, column=1, padx=(4, 8), pady=8)

        # ── Hint + char counter row ──
        hint_row = ctk.CTkFrame(self, fg_color="transparent")
        hint_row.grid(row=1, column=0, sticky="ew", padx=20, pady=(0, 12))
        hint_row.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            hint_row,
            text="Enter ↵ to send  •  Shift+Enter for new line",
            font=F["xs"], text_color=C["txt3"],
        ).grid(row=0, column=0, sticky="w")

        self._char_label = ctk.CTkLabel(
            hint_row, text="", font=F["xs"], text_color=C["txt3"],
        )
        self._char_label.grid(row=0, column=1, sticky="e")

    # ── Event handlers ────────────────────────────────────────────────────────
    def _on_return(self, event):
        if not (event.state & 1):   # Shift not held
            self._submit()
            return "break"

    def _on_key(self, event=None):
        n = len(self.get_text())
        self._char_label.configure(text=f"{n} chars" if n else "")

    def _submit(self):
        if self._is_generating:
            if self._on_stop_cb:
                self._on_stop_cb()
            return
        text = self.get_text()
        if text:
            self._on_send_cb(text)

    # ── Public API ────────────────────────────────────────────────────────────
    def get_text(self) -> str:
        return self._textbox.get("1.0", "end").strip()

    def clear(self):
        self._textbox.delete("1.0", "end")
        self._char_label.configure(text="")

    def set_enabled(self, enabled: bool):
        self._is_generating = not enabled
        if self._is_generating:
            self._send_btn.configure(state="normal", text="■", fg_color=C["red"], hover_color=C["red"])
        else:
            self._send_btn.configure(state="normal", text="▶", fg_color=C["accent"], hover_color=C["accent2"])

    def focus(self):
        self._textbox.focus_set()
