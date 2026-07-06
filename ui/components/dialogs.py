"""
ui/components/dialogs.py — Modal dialog windows.
Includes: SettingsDialog, QuickQuestionsPanel.
"""
import customtkinter as ctk
from ui.theme import C, F, QUICK_QUESTIONS


class SettingsDialog(ctk.CTkToplevel):
    """
    Modal settings window. Calls on_save(dict) with updated settings
    when the user clicks Save.
    """

    def __init__(self, parent, current: dict, on_save):
        super().__init__(parent)
        self.title("Settings")
        self.geometry("420x460")
        self.resizable(False, False)
        self.configure(fg_color=C["panel"])
        self.grab_set()
        self._on_save = on_save

        ctk.CTkLabel(self, text="⚙️  Settings", font=F["title"],
                     text_color=C["txt"]).pack(pady=(24, 2))
        ctk.CTkLabel(self, text="Model inference parameters",
                     font=F["small"], text_color=C["txt2"]).pack(pady=(0, 18))

        card = ctk.CTkFrame(self, fg_color=C["card"], corner_radius=12)
        card.pack(fill="x", padx=24)

        # Temperature
        self._temp_slider, self._temp_lbl = self._slider_row(
            card, "Temperature", 0.0, 1.0, 20,
            current.get("temperature", 0.15), fmt=".2f",
        )
        # Max tokens
        self._tok_slider, self._tok_lbl = self._slider_row(
            card, "Max Tokens", 128, 1024, 28,
            current.get("max_tokens", 350), fmt="d",
        )
        # Repeat Penalty
        self._rep_slider, self._rep_lbl = self._slider_row(
            card, "Repeat Penalty", 1.0, 1.5, 20,
            current.get("repeat_penalty", 1.15), fmt=".2f",
        )
        # RAG top-k
        row = ctk.CTkFrame(card, fg_color="transparent")
        row.pack(fill="x", padx=16, pady=(8, 16))
        ctk.CTkLabel(row, text="RAG Sources (top-k)", font=F["bold"],
                     text_color=C["txt"]).pack(side="left")
        self._topk_var = ctk.StringVar(value=str(current.get("top_k", 4)))
        ctk.CTkOptionMenu(
            row, values=["2", "3", "4", "5", "6"],
            variable=self._topk_var,
            fg_color=C["card2"], button_color=C["accent"],
            font=F["small"], width=64,
        ).pack(side="right")

        # Buttons
        btn_row = ctk.CTkFrame(self, fg_color="transparent")
        btn_row.pack(fill="x", padx=24, pady=(20, 24))
        ctk.CTkButton(btn_row, text="Cancel", width=120, height=38,
                      fg_color=C["card"], hover_color=C["card2"],
                      font=F["body"], command=self.destroy).pack(side="left")
        ctk.CTkButton(btn_row, text="Save", width=120, height=38,
                      fg_color=C["accent"], hover_color=C["accent2"],
                      font=F["bold"], command=self._save).pack(side="right")

    def _slider_row(self, parent, title, lo, hi, steps, default, fmt):
        row = ctk.CTkFrame(parent, fg_color="transparent")
        row.pack(fill="x", padx=16, pady=(14, 4))
        ctk.CTkLabel(row, text=title, font=F["bold"],
                     text_color=C["txt"]).pack(side="left")

        val_str = f"{default:{fmt}}" if fmt != "d" else str(int(default))
        val_lbl = ctk.CTkLabel(row, text=val_str, font=F["small"],
                               text_color=C["accent"])
        val_lbl.pack(side="right")

        def on_slide(v, lbl=val_lbl, f=fmt):
            lbl.configure(text=f"{v:{f}}" if f != "d" else str(int(v)))

        slider = ctk.CTkSlider(
            parent, from_=lo, to=hi, number_of_steps=steps,
            progress_color=C["accent"], button_color=C["accent"],
            command=on_slide,
        )
        slider.set(default)
        slider.pack(fill="x", padx=16, pady=(0, 10))
        return slider, val_lbl

    def _save(self):
        self._on_save({
            "temperature":    self._temp_slider.get(),
            "max_tokens":     int(self._tok_slider.get()),
            "repeat_penalty": self._rep_slider.get(),
            "top_k":          int(self._topk_var.get()),
        })
        self.destroy()


class QuickQuestionsPanel(ctk.CTkToplevel):
    """
    Floating window listing categorised quick questions.
    Calls on_select(question_text) when the user clicks one.
    """

    def __init__(self, parent, on_select):
        super().__init__(parent)
        self.title("Quick Questions")
        self.geometry("500x540")
        self.configure(fg_color=C["panel"])
        self._on_select = on_select

        ctk.CTkLabel(self, text="⚡ Quick Questions", font=F["title"],
                     text_color=C["txt"]).pack(pady=(24, 2))
        ctk.CTkLabel(self, text="Click any question to send it instantly",
                     font=F["small"], text_color=C["txt2"]).pack(pady=(0, 14))

        scroll = ctk.CTkScrollableFrame(self, fg_color="transparent")
        scroll.pack(fill="both", expand=True, padx=16, pady=(0, 16))

        for category, questions in QUICK_QUESTIONS.items():
            cat = ctk.CTkFrame(scroll, fg_color=C["card"], corner_radius=10)
            cat.pack(fill="x", pady=(0, 10))
            ctk.CTkLabel(cat, text=category, font=F["bold"],
                         text_color=C["accent"]).pack(anchor="w", padx=14, pady=(10, 4))
            for q in questions:
                ctk.CTkButton(
                    cat, text=q, anchor="w", height=32,
                    fg_color="transparent", hover_color=C["card2"],
                    text_color=C["txt"], font=F["small"],
                    command=lambda x=q: self._pick(x),
                ).pack(fill="x", padx=8, pady=2)
            ctk.CTkFrame(cat, height=6, fg_color="transparent").pack()

    def _pick(self, question: str):
        self._on_select(question)
        self.destroy()
