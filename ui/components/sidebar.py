"""
ui/components/sidebar.py — Left navigation sidebar component.
Handles: logo, jurisdiction filter, action buttons, model status.
"""
# pyrefly: ignore [missing-import]
import customtkinter as ctk
from ui.theme import C, F, COUNTRY_FLAGS


class Sidebar(ctk.CTkFrame):
    """
    Left sidebar panel. Emits callbacks via injected callables so it
    has no direct dependency on the main app window.
    """

    def __init__(
        self, parent,
        on_country_change,
        on_new_chat,
        on_quick_questions,
        on_export,
        on_settings,
        **kwargs,
    ):
        super().__init__(parent, width=240, fg_color=C["panel"],
                         corner_radius=0, **kwargs)
        self.grid_propagate(False)

        self._on_country   = on_country_change
        self._country_btns = {}

        self._build_logo()
        self._divider()
        self._build_jurisdiction()
        self._divider()
        self._build_actions(on_new_chat, on_quick_questions, on_export, on_settings)
        self._divider()
        self._build_status()

    # ── Sections ──────────────────────────────────────────────────────────────
    def _build_logo(self):
        f = ctk.CTkFrame(self, fg_color="transparent")
        f.pack(pady=(28, 8), padx=20, fill="x")
        ctk.CTkLabel(f, text="⚖️", font=("Segoe UI", 36)).pack()
        ctk.CTkLabel(f, text="Rights Navigator",
                     font=("Segoe UI", 16, "bold"), text_color=C["txt"]).pack()
        ctk.CTkLabel(f, text="African Legal AI • Offline",
                     font=F["xs"], text_color=C["txt3"]).pack()

    def _build_jurisdiction(self):
        ctk.CTkLabel(self, text="JURISDICTION", font=F["label"],
                     text_color=C["txt3"]).pack(anchor="w", padx=20, pady=(4, 6))

        for name, flag in COUNTRY_FLAGS.items():
            is_active = (name == "All")
            btn = ctk.CTkButton(
                self, text=f"{flag}  {name}", height=36, anchor="w",
                fg_color=C["accent"] if is_active else C["card"],
                hover_color=C["accent2"],
                text_color=C["txt"], font=F["body"],
                corner_radius=8,
                command=lambda n=name: self._on_country(n),
            )
            btn.pack(fill="x", padx=16, pady=2)
            self._country_btns[name] = btn

    def _build_actions(self, on_new, on_quick, on_export, on_settings):
        ctk.CTkLabel(self, text="ACTIONS", font=F["label"],
                     text_color=C["txt3"]).pack(anchor="w", padx=20, pady=(4, 6))

        actions = [
            ("＋  New Chat",        on_new),
            ("⚡  Quick Questions",  on_quick),
            ("📤  Export Chat",      on_export),
            ("⚙️  Settings",         on_settings),
        ]
        for label, cmd in actions:
            ctk.CTkButton(
                self, text=label, height=36, anchor="w",
                fg_color=C["card"], hover_color=C["card2"],
                text_color=C["txt"], font=F["body"], corner_radius=8,
                command=cmd,
            ).pack(fill="x", padx=16, pady=2)

    def _build_status(self):
        self._status_label = ctk.CTkLabel(
            self, text="⏳ Loading model…",
            font=F["small"], text_color=C["txt2"],
            wraplength=200, justify="left",
        )
        self._status_label.pack(side="bottom", pady=(0, 20), padx=20, anchor="w")

        self._progress = ctk.CTkProgressBar(
            self, mode="indeterminate",
            progress_color=C["accent"], fg_color=C["card"],
        )
        self._progress.pack(side="bottom", fill="x", padx=16, pady=(0, 8))
        self._progress.start()

    def _divider(self):
        ctk.CTkFrame(self, height=1, fg_color=C["border"]).pack(
            fill="x", padx=16, pady=10)

    # ── Public API ────────────────────────────────────────────────────────────
    def set_country_active(self, name: str):
        """Update button highlight when jurisdiction changes."""
        for n, btn in self._country_btns.items():
            btn.configure(fg_color=C["accent"] if n == name else C["card"])

    def set_status(self, text: str, color: str = None):
        """Update model status text and stop the spinner when ready."""
        self._status_label.configure(
            text=text,
            text_color=color or C["txt2"],
        )
        if color == C["green"]:          # model is ready — stop spinner
            self._progress.stop()
            self._progress.configure(mode="determinate")
            self._progress.set(1.0)
