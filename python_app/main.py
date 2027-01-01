#!/usr/bin/env python3
"""Application desktop de révision — Madelaine avant l'aube (Sandrine Collette).

Compatible Linux et Windows (CustomTkinter).
Charge la base pédagogique unique : ../data/content.json
Sauvegarde la progression locale : ./progress.json (compatible import/export avec la PWA Web).
"""
from __future__ import annotations

import json
import random
import sys
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox

try:
    import customtkinter as ctk
except ImportError:
    sys.exit(
        "CustomTkinter n'est pas installé.\n"
        "Installez les dépendances avec : pip install -r python_app/requirements.txt"
    )


APP_DIR = Path(__file__).resolve().parent
ROOT_DIR = APP_DIR.parent
DATA_CANDIDATES = [
    ROOT_DIR / "data" / "content.json",
    ROOT_DIR / "docs" / "data" / "content.json",
]
PROGRESS_PATH = APP_DIR / "progress.json"

SERIF_FAMILY = "Georgia" if sys.platform.startswith("win") else "DejaVu Serif"

# Palette « Aube sur le Pays Arrière » : tuples (mode clair, mode sombre)
PALETTE = {
    "bg": ("#F5F1E8", "#11151C"),
    "sidebar": ("#EAE3D5", "#171C26"),
    "card": ("#FFFDF8", "#1D2432"),
    "card_alt": ("#F2ECE0", "#242D3E"),
    "border": ("#DCD2C0", "#2D384C"),
    "text": ("#1D222B", "#EBF0F7"),
    "muted": ("#616875", "#94A2B8"),
    "blue": ("#2C62A1", "#5794DB"),
    "blue_hover": ("#224D80", "#427EC4"),
    "blue_soft": ("#E2ECF8", "#1E3048"),
    "gold": ("#9E661E", "#DDA654"),
    "gold_soft": ("#F6EBDC", "#342A1B"),
    "emerald": ("#1F7A61", "#3BB290"),
    "emerald_soft": ("#DFF2EC", "#18362E"),
    "red": ("#B53B32", "#E0635A"),
    "red_soft": ("#F8E2E0", "#3C1E20"),
    "amber": ("#B37817", "#E4AE45"),
    "amber_soft": ("#F9EEDB", "#382D18"),
}


def default_progress() -> dict:
    return {
        "schema_version": 1,
        "theme": "dark",
        "completed_lessons": [],
        "read_fiches": [],
        "flashcards": {},
        "quiz": {
            "attempts": 0,
            "best_percent": 0,
            "answered": {},
            "history": [],
        },
        "chrono_best": 0,
        "updated_at": "",
    }


def load_content() -> dict:
    for path in DATA_CANDIDATES:
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
    raise FileNotFoundError(
        "Base de données content.json introuvable.\n"
        f"Chemins vérifiés : {', '.join(str(p) for p in DATA_CANDIDATES)}"
    )


def merge_progress(raw: dict) -> dict:
    base = default_progress()
    if not isinstance(raw, dict):
        return base
    if raw.get("theme") in ("light", "dark"):
        base["theme"] = raw["theme"]
    if isinstance(raw.get("completed_lessons"), list):
        base["completed_lessons"] = list(dict.fromkeys(str(x) for x in raw["completed_lessons"]))
    if isinstance(raw.get("read_fiches"), list):
        base["read_fiches"] = list(dict.fromkeys(str(x) for x in raw["read_fiches"]))
    if isinstance(raw.get("flashcards"), dict):
        base["flashcards"] = raw["flashcards"]
    if isinstance(raw.get("quiz"), dict):
        q = raw["quiz"]
        base["quiz"]["attempts"] = int(q.get("attempts", 0))
        base["quiz"]["best_percent"] = int(q.get("best_percent", 0))
        if isinstance(q.get("answered"), dict):
            base["quiz"]["answered"] = q["answered"]
        if isinstance(q.get("history"), list):
            base["quiz"]["history"] = q["history"][-30:]
    if isinstance(raw.get("chrono_best"), int):
        base["chrono_best"] = raw["chrono_best"]
    base["updated_at"] = str(raw.get("updated_at", ""))
    return base


def load_progress() -> dict:
    if not PROGRESS_PATH.exists():
        return default_progress()
    try:
        return merge_progress(json.loads(PROGRESS_PATH.read_text(encoding="utf-8")))
    except Exception:
        return default_progress()


def save_progress(progress: dict) -> None:
    progress["updated_at"] = datetime.now().isoformat(timespec="seconds")
    tmp = PROGRESS_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(progress, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(PROGRESS_PATH)


def bind_mousewheel(scrollable: ctk.CTkScrollableFrame) -> None:
    """Active un défilement fluide à la molette sous Windows et Linux."""
    canvas = scrollable._parent_canvas

    def _on_wheel(event):
        if getattr(event, "num", None) == 4:
            canvas.yview_scroll(-3, "units")
        elif getattr(event, "num", None) == 5:
            canvas.yview_scroll(3, "units")
        elif getattr(event, "delta", 0):
            step = -1 if event.delta > 0 else 1
            canvas.yview_scroll(step * 3, "units")

    def _bind(_event=None):
        canvas.bind_all("<MouseWheel>", _on_wheel)
        canvas.bind_all("<Button-4>", _on_wheel)
        canvas.bind_all("<Button-5>", _on_wheel)

    def _unbind(_event=None):
        canvas.unbind_all("<MouseWheel>")
        canvas.unbind_all("<Button-4>")
        canvas.unbind_all("<Button-5>")

    scrollable.bind("<Enter>", _bind)
    scrollable.bind("<Leave>", _unbind)


class MadelaineApp(ctk.CTk):
    """Fenêtre principale de l'application de révision."""

    def __init__(self) -> None:
        super().__init__()
        self.content = load_content()
        self.progress = load_progress()
        self.parts_map = {p["id"]: p for p in self.content["parts"]}

        ctk.set_appearance_mode(self.progress["theme"])
        ctk.set_default_color_theme("blue")

        meta = self.content["meta"]
        self.title(f"{meta['title']} — Application de révision")
        self.geometry("1240x800")
        self.minsize(980, 660)
        self.configure(fg_color=PALETTE["bg"])
        ico_path = APP_DIR / "app_icon.ico"
        if sys.platform.startswith("win") and ico_path.exists():
            try:
                self.iconbitmap(str(ico_path))
            except Exception:
                pass

        # Polices partagées
        self.f_serif_xl = ctk.CTkFont(family=SERIF_FAMILY, size=26, weight="bold")
        self.f_serif_lg = ctk.CTkFont(family=SERIF_FAMILY, size=19, weight="bold")
        self.f_serif_quote = ctk.CTkFont(family=SERIF_FAMILY, size=16, slant="italic")
        self.f_h1 = ctk.CTkFont(size=22, weight="bold")
        self.f_h2 = ctk.CTkFont(size=16, weight="bold")
        self.f_h3 = ctk.CTkFont(size=14, weight="bold")
        self.f_body = ctk.CTkFont(size=14)
        self.f_small = ctk.CTkFont(size=12)
        self.f_badge = ctk.CTkFont(size=11, weight="bold")

        # État des vues
        self.current_view = "dashboard"
        lessons = self.content.get("lessons", [])
        self.selected_lesson_id = lessons[0]["id"] if lessons else None
        self.lesson_checks: dict[tuple[str, int], int] = {}
        self.fiche_cat = "Toutes"
        self.fiche_query = ""
        self.selected_fiche_id = self.content["fiches"][0]["id"]
        self.char_tab = "Personnages"
        self.char_group = "Tous"
        self.char_query = ""
        self.timeline_tab = "Frise"
        self.timeline_part = "Toutes"
        self.chrono_items: list[dict] = []
        self.chrono_checked = False
        self.quote_theme = "Tous"
        self.quote_part = "Toutes"
        self.quote_query = ""
        self.quote_test_mode = False
        self.quote_revealed: set[str] = set()

        # État Flashcards
        self.fc_category = "Toutes"
        self.fc_deck: list[dict] = []
        self.fc_index = 0
        self.fc_flipped = False

        # État Quiz
        self.quiz_state = "setup"  # setup | active | summary
        self.quiz_mode = "Entraînement"
        self.quiz_part = "Toutes"
        self.quiz_diff = "Toutes"
        self.quiz_count = "10"
        self.quiz_questions: list[dict] = []
        self.quiz_idx = 0
        self.quiz_score = 0
        self.quiz_answered_current = False
        self.quiz_results: list[dict] = []
        self.quiz_timer_id: str | None = None
        self.quiz_remaining_sec = 0
        self.quiz_timer_label: ctk.CTkLabel | None = None

        self._build_shell()
        self._bind_shortcuts()
        self.show_view("dashboard")

    # ------------------------------------------------------------------
    # Shell & navigation
    # ------------------------------------------------------------------
    def _build_shell(self) -> None:
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # Barre latérale
        self.sidebar = ctk.CTkFrame(self, width=250, corner_radius=0, fg_color=PALETTE["sidebar"])
        self.sidebar.grid(row=0, column=0, sticky="nsew")
        self.sidebar.grid_propagate(False)
        self.sidebar.grid_rowconfigure(12, weight=1)

        # En-tête de marque
        brand = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        brand.grid(row=0, column=0, sticky="ew", padx=18, pady=(20, 10))
        ctk.CTkLabel(
            brand,
            text="Madelaine",
            font=ctk.CTkFont(family=SERIF_FAMILY, size=22, weight="bold"),
            text_color=PALETTE["gold"],
            anchor="w",
        ).pack(anchor="w")
        ctk.CTkLabel(
            brand,
            text="avant l'aube · Révisions",
            font=self.f_small,
            text_color=PALETTE["muted"],
            anchor="w",
        ).pack(anchor="w")

        # Recherche globale
        search_box = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        search_box.grid(row=1, column=0, sticky="ew", padx=14, pady=(4, 12))
        self.global_search_var = tk.StringVar()
        self.global_search_entry = ctk.CTkEntry(
            search_box,
            textvariable=self.global_search_var,
            placeholder_text="🔎 Rechercher (Entrée)…",
            height=34,
            corner_radius=8,
            fg_color=PALETTE["card"],
            border_color=PALETTE["border"],
        )
        self.global_search_entry.pack(fill="x")
        self.global_search_entry.bind("<Return>", lambda _e: self._run_global_search())

        # Boutons de navigation
        nav_items = [
            ("dashboard", "🏠  Tableau de bord"),
            ("course", f"📚  Apprendre le cours ({len(self.content.get('lessons', []))})"),
            ("fiches", f"📖  Fiches & Résumés ({len(self.content['fiches'])})"),
            ("characters", "👥  Personnages & Symboles"),
            ("timeline", "⏳  Frise & Défi Chrono"),
            ("quotes", f"❝   Citations ({len(self.content['quotes'])})"),
            ("flashcards", f"🃏  Flashcards ({len(self.content['flashcards'])})"),
            ("quiz", f"✅  Quiz QCM ({len(self.content['quiz'])})"),
        ]
        self.nav_buttons: dict[str, ctk.CTkButton] = {}
        for idx, (key, label) in enumerate(nav_items, start=2):
            btn = ctk.CTkButton(
                self.sidebar,
                text=label,
                anchor="w",
                height=38,
                corner_radius=8,
                font=self.f_body,
                fg_color="transparent",
                text_color=PALETTE["text"],
                hover_color=PALETTE["card_alt"],
                command=lambda k=key: self.show_view(k),
            )
            btn.grid(row=idx, column=0, sticky="ew", padx=12, pady=3)
            self.nav_buttons[key] = btn

        # Pied de barre latérale (thème, sync progression, reset)
        footer = ctk.CTkFrame(self.sidebar, fg_color="transparent")
        footer.grid(row=13, column=0, sticky="ew", padx=12, pady=(8, 16))

        ctk.CTkFrame(footer, height=1, fg_color=PALETTE["border"]).pack(fill="x", pady=(0, 10))

        self.theme_btn = ctk.CTkButton(
            footer,
            text=self._theme_label(),
            height=34,
            corner_radius=8,
            fg_color=PALETTE["card"],
            text_color=PALETTE["text"],
            hover_color=PALETTE["card_alt"],
            border_width=1,
            border_color=PALETTE["border"],
            command=self._toggle_theme,
        )
        self.theme_btn.pack(fill="x", pady=3)

        sync_row = ctk.CTkFrame(footer, fg_color="transparent")
        sync_row.pack(fill="x", pady=3)
        sync_row.grid_columnconfigure((0, 1), weight=1)
        ctk.CTkButton(
            sync_row,
            text="⬇ Importer",
            height=30,
            font=self.f_small,
            fg_color=PALETTE["card"],
            text_color=PALETTE["text"],
            hover_color=PALETTE["card_alt"],
            border_width=1,
            border_color=PALETTE["border"],
            command=self._import_progress,
        ).grid(row=0, column=0, sticky="ew", padx=(0, 3))
        ctk.CTkButton(
            sync_row,
            text="⬆ Exporter",
            height=30,
            font=self.f_small,
            fg_color=PALETTE["card"],
            text_color=PALETTE["text"],
            hover_color=PALETTE["card_alt"],
            border_width=1,
            border_color=PALETTE["border"],
            command=self._export_progress,
        ).grid(row=0, column=1, sticky="ew", padx=(3, 0))

        ctk.CTkButton(
            footer,
            text="↺ Réinitialiser la progression",
            height=28,
            font=self.f_small,
            fg_color="transparent",
            text_color=PALETTE["muted"],
            hover_color=PALETTE["red_soft"],
            command=self._reset_progress,
        ).pack(fill="x", pady=(4, 0))

        # Conteneur principal
        self.main = ctk.CTkFrame(self, corner_radius=0, fg_color=PALETTE["bg"])
        self.main.grid(row=0, column=1, sticky="nsew")
        self.main.grid_rowconfigure(0, weight=1)
        self.main.grid_columnconfigure(0, weight=1)

    def _bind_shortcuts(self) -> None:
        self.bind("<space>", self._on_space)
        self.bind("<Left>", self._on_left)
        self.bind("<Right>", self._on_right)
        for digit in ("1", "2", "3", "4"):
            self.bind(digit, lambda e, d=int(digit): self._on_digit(e, d))

    def _is_typing(self) -> bool:
        w = self.focus_get()
        return isinstance(w, (tk.Entry, tk.Text, ctk.CTkEntry))

    def _on_space(self, _event) -> None:
        if self._is_typing():
            return
        if self.current_view == "flashcards" and self.fc_deck:
            self._fc_flip()
        elif self.current_view == "quiz" and self.quiz_state == "active" and self.quiz_answered_current:
            self._quiz_next()

    def _on_left(self, _event) -> None:
        if self._is_typing():
            return
        if self.current_view == "flashcards" and self.fc_deck:
            self._fc_step(-1)

    def _on_right(self, _event) -> None:
        if self._is_typing():
            return
        if self.current_view == "flashcards" and self.fc_deck:
            self._fc_step(1)

    def _on_digit(self, _event, d: int) -> None:
        if self._is_typing():
            return
        if self.current_view == "flashcards" and self.fc_deck and self.fc_flipped and d in (1, 2, 3):
            status_map = {1: "again", 2: "almost", 3: "mastered"}
            self._fc_rate(status_map[d])
        elif self.current_view == "quiz" and self.quiz_state == "active" and not self.quiz_answered_current:
            q = self.quiz_questions[self.quiz_idx]
            if 1 <= d <= len(q["choices"]):
                self._quiz_answer(d - 1)

    def _theme_label(self) -> str:
        return "☀  Passer en mode clair" if self.progress["theme"] == "dark" else "🌙  Passer en mode sombre"

    def _toggle_theme(self) -> None:
        new_mode = "light" if self.progress["theme"] == "dark" else "dark"
        self.progress["theme"] = new_mode
        save_progress(self.progress)
        ctk.set_appearance_mode(new_mode)
        self.theme_btn.configure(text=self._theme_label())

    def _export_progress(self) -> None:
        dest = filedialog.asksaveasfilename(
            title="Exporter la progression (compatible PWA Web)",
            defaultextension=".json",
            initialfile="progress.json",
            filetypes=[("JSON", "*.json")],
        )
        if not dest:
            return
        save_progress(self.progress)
        Path(dest).write_text(
            json.dumps(self.progress, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        messagebox.showinfo("Export réussi", f"Progression exportée vers :\n{dest}")

    def _import_progress(self) -> None:
        src = filedialog.askopenfilename(
            title="Importer un fichier progress.json (Python ou PWA Web)",
            filetypes=[("JSON", "*.json")],
        )
        if not src:
            return
        try:
            raw = json.loads(Path(src).read_text(encoding="utf-8"))
            self.progress = merge_progress(raw)
            save_progress(self.progress)
            ctk.set_appearance_mode(self.progress["theme"])
            self.theme_btn.configure(text=self._theme_label())
            self.show_view(self.current_view)
            messagebox.showinfo("Import réussi", "Progression importée et synchronisée.")
        except Exception as exc:
            messagebox.showerror("Erreur d'import", f"Impossible de lire ce fichier :\n{exc}")

    def _reset_progress(self) -> None:
        if not messagebox.askyesno(
            "Réinitialiser la progression",
            "Effacer toutes vos statistiques (fiches lues, flashcards maîtrisées, scores de quiz) ?",
        ):
            return
        theme = self.progress["theme"]
        self.progress = default_progress()
        self.progress["theme"] = theme
        save_progress(self.progress)
        self.show_view("dashboard")

    def _cancel_timer(self) -> None:
        if self.quiz_timer_id is not None:
            try:
                self.after_cancel(self.quiz_timer_id)
            except Exception:
                pass
            self.quiz_timer_id = None

    def _clear_main(self) -> None:
        self._cancel_timer()
        for child in self.main.winfo_children():
            child.destroy()

    def _update_nav_highlight(self, active: str) -> None:
        for k, btn in self.nav_buttons.items():
            if k == active:
                btn.configure(fg_color=PALETTE["blue_soft"], text_color=PALETTE["blue"])
            else:
                btn.configure(fg_color="transparent", text_color=PALETTE["text"])

    def show_view(self, view: str) -> None:
        self.current_view = view
        self._update_nav_highlight(view)
        self._clear_main()
        builders = {
            "dashboard": self._render_dashboard,
            "course": self._render_course,
            "fiches": self._render_fiches,
            "characters": self._render_characters,
            "timeline": self._render_timeline,
            "quotes": self._render_quotes,
            "flashcards": self._render_flashcards,
            "quiz": self._render_quiz,
            "search": self._render_search,
        }
        builders.get(view, self._render_dashboard)()

    # ------------------------------------------------------------------
    # Utilitaires UI
    # ------------------------------------------------------------------
    def _make_scrollable(self, parent=None) -> ctk.CTkScrollableFrame:
        sf = ctk.CTkScrollableFrame(
            parent or self.main,
            fg_color="transparent",
            corner_radius=0,
        )
        sf.grid(row=0, column=0, sticky="nsew", padx=24, pady=18)
        sf.grid_columnconfigure(0, weight=1)
        bind_mousewheel(sf)
        return sf

    def _make_badge(
        self,
        parent,
        text: str,
        bg=PALETTE["blue_soft"],
        fg=PALETTE["blue"],
    ) -> ctk.CTkLabel:
        return ctk.CTkLabel(
            parent,
            text=f"  {text}  ",
            font=self.f_badge,
            fg_color=bg,
            text_color=fg,
            corner_radius=6,
            height=22,
        )

    def _part_label(self, part_id: str) -> str:
        p = self.parts_map.get(part_id)
        return p["label"] if p else part_id

    def _stats(self) -> dict:
        lessons = self.content.get("lessons", [])
        total_lessons = len(lessons)
        done_lessons = sum(1 for l in lessons if l["id"] in self.progress.get("completed_lessons", []))
        total_fiches = len(self.content["fiches"])
        read_fiches = len(self.progress["read_fiches"])
        total_fc = len(self.content["flashcards"])
        fc_state = self.progress["flashcards"]
        mastered_fc = sum(1 for v in fc_state.values() if v.get("status") == "mastered")
        again_fc = sum(1 for v in fc_state.values() if v.get("status") in ("again", "almost"))
        total_q = len(self.content["quiz"])
        answered = self.progress["quiz"]["answered"]
        ok_q = sum(1 for v in answered.values() if v.get("last_ok"))
        wrong_ids = [qid for qid, v in answered.items() if not v.get("last_ok")]
        return {
            "total_lessons": total_lessons,
            "done_lessons": done_lessons,
            "total_fiches": total_fiches,
            "read_fiches": read_fiches,
            "total_fc": total_fc,
            "mastered_fc": mastered_fc,
            "again_fc": again_fc,
            "total_q": total_q,
            "ok_q": ok_q,
            "wrong_ids": wrong_ids,
            "best_percent": self.progress["quiz"]["best_percent"],
            "attempts": self.progress["quiz"]["attempts"],
        }

    # ------------------------------------------------------------------
    # 1. Tableau de bord
    # ------------------------------------------------------------------
    def _render_dashboard(self) -> None:
        sf = self._make_scrollable()
        meta = self.content["meta"]
        st = self._stats()

        # Carte d'en-tête littéraire
        hero = ctk.CTkFrame(
            sf,
            fg_color=PALETTE["card"],
            border_width=1,
            border_color=PALETTE["border"],
            corner_radius=14,
        )
        hero.grid(row=0, column=0, sticky="ew", pady=(0, 16))
        hero.grid_columnconfigure(0, weight=1)

        inner = ctk.CTkFrame(hero, fg_color="transparent")
        inner.grid(row=0, column=0, sticky="ew", padx=24, pady=20)
        ctk.CTkLabel(
            inner,
            text=f"{meta['title']} — {meta['author']} ({meta['year']})",
            font=self.f_serif_xl,
            text_color=PALETTE["text"],
            anchor="w",
        ).pack(anchor="w")
        ctk.CTkLabel(
            inner,
            text=f"Épigraphe : « {meta['epigraph']} »   ·   Base unique synchronisée avec la version Web PWA",
            font=self.f_serif_quote,
            text_color=PALETTE["gold"],
            anchor="w",
        ).pack(anchor="w", pady=(4, 8))
        ctk.CTkLabel(
            inner,
            text=f"⚠ {meta['spoiler_warning']}",
            font=self.f_small,
            text_color=PALETTE["muted"],
            wraplength=860,
            justify="left",
            anchor="w",
        ).pack(anchor="w")

        # Bannière Étape 1 : Apprendre le cours avant de s'exercer
        lessons = sorted(self.content.get("lessons", []), key=lambda x: x["order"])
        next_lesson = next(
            (l for l in lessons if l["id"] not in self.progress.get("completed_lessons", [])),
            lessons[0] if lessons else None,
        )
        if next_lesson:
            course_card = ctk.CTkFrame(
                sf,
                fg_color=PALETTE["blue_soft"],
                border_width=2,
                border_color=PALETTE["blue"],
                corner_radius=12,
            )
            course_card.grid(row=1, column=0, sticky="ew", pady=(0, 14))
            course_card.grid_columnconfigure(0, weight=1)

            c_left = ctk.CTkFrame(course_card, fg_color="transparent")
            c_left.grid(row=0, column=0, sticky="ew", padx=18, pady=14)
            ctk.CTkLabel(
                c_left,
                text=f"ÉTAPE 1 · APPRENDRE LE COURS AVANT DE S'EXERCER  ({st['done_lessons']} / {st['total_lessons']} leçons)",
                font=self.f_badge,
                text_color=PALETTE["blue"],
                anchor="w",
            ).pack(anchor="w")
            headline = (
                "Découvrez le roman et toute son histoire en 10 leçons progressives"
                if st["done_lessons"] == 0
                else (
                    f"Prochaine leçon : {next_lesson['order']}. {next_lesson['title']}"
                    if st["done_lessons"] < st["total_lessons"]
                    else "Parcours de cours terminé — vous êtes prêt pour les quiz !"
                )
            )
            ctk.CTkLabel(
                c_left,
                text=headline,
                font=self.f_h2,
                text_color=PALETTE["text"],
                anchor="w",
                wraplength=600,
                justify="left",
            ).pack(anchor="w", pady=(3, 2))
            ctk.CTkLabel(
                c_left,
                text=next_lesson["subtitle"],
                font=self.f_small,
                text_color=PALETTE["muted"],
                anchor="w",
                wraplength=600,
                justify="left",
            ).pack(anchor="w")

            btn_lbl = (
                "📚 Commencer le cours →"
                if st["done_lessons"] == 0
                else ("📚 Continuer le cours →" if st["done_lessons"] < st["total_lessons"] else "📚 Relire le cours →")
            )
            ctk.CTkButton(
                course_card,
                text=btn_lbl,
                height=42,
                width=210,
                font=self.f_h3,
                fg_color=PALETTE["blue"],
                hover_color=PALETTE["blue_hover"],
                command=lambda lid=next_lesson["id"]: self._open_lesson(lid),
            ).grid(row=0, column=1, padx=18, pady=14)

        # 4 Cartes KPI
        kpi_row = ctk.CTkFrame(sf, fg_color="transparent")
        kpi_row.grid(row=2, column=0, sticky="ew", pady=(0, 16))
        kpi_row.grid_columnconfigure((0, 1, 2, 3), weight=1)

        kpis = [
            ("Leçons apprises", f"{st['done_lessons']} / {st['total_lessons']}", st["done_lessons"] / max(1, st["total_lessons"]), PALETTE["emerald"]),
            ("Fiches lues", f"{st['read_fiches']} / {st['total_fiches']}", st["read_fiches"] / max(1, st["total_fiches"]), PALETTE["blue"]),
            ("Flashcards maîtrisées", f"{st['mastered_fc']} / {st['total_fc']}", st["mastered_fc"] / max(1, st["total_fc"]), PALETTE["emerald"]),
            ("Questions réussies", f"{st['ok_q']} / {st['total_q']}", st["ok_q"] / max(1, st["total_q"]), PALETTE["gold"]),
        ]
        for col, (label, val, ratio, accent) in enumerate(kpis):
            card = ctk.CTkFrame(
                kpi_row,
                fg_color=PALETTE["card"],
                border_width=1,
                border_color=PALETTE["border"],
                corner_radius=12,
            )
            card.grid(row=0, column=col, sticky="ew", padx=(0 if col == 0 else 6, 0 if col == 3 else 6))
            ctk.CTkLabel(card, text=label, font=self.f_small, text_color=PALETTE["muted"]).pack(anchor="w", padx=16, pady=(14, 2))
            ctk.CTkLabel(card, text=val, font=ctk.CTkFont(size=22, weight="bold"), text_color=accent).pack(anchor="w", padx=16)
            bar = ctk.CTkProgressBar(card, height=6, progress_color=accent, fg_color=PALETTE["card_alt"])
            bar.pack(fill="x", padx=16, pady=(10, 14))
            bar.set(max(0.0, min(1.0, ratio)))

        # Accès rapides
        act_card = ctk.CTkFrame(
            sf,
            fg_color=PALETTE["card"],
            border_width=1,
            border_color=PALETTE["border"],
            corner_radius=12,
        )
        act_card.grid(row=3, column=0, sticky="ew", pady=(0, 16))
        ctk.CTkLabel(act_card, text="Étape 2 · S'exercer & tester ses connaissances", font=self.f_h2, text_color=PALETTE["text"]).pack(anchor="w", padx=18, pady=(14, 10))
        btn_row = ctk.CTkFrame(act_card, fg_color="transparent")
        btn_row.pack(fill="x", padx=18, pady=(0, 16))
        btn_row.grid_columnconfigure((0, 1, 2, 3), weight=1)

        ctk.CTkButton(
            btn_row,
            text="⚡ Quiz rapide (10 q.)",
            height=42,
            fg_color=PALETTE["blue"],
            hover_color=PALETTE["blue_hover"],
            command=self._quick_quiz,
        ).grid(row=0, column=0, sticky="ew", padx=(0, 6))

        ctk.CTkButton(
            btn_row,
            text="🎓 Examen blanc (20 q.)",
            height=42,
            fg_color=PALETTE["gold"],
            hover_color="#8C5816",
            text_color="#11151C",
            command=self._start_mock_exam,
        ).grid(row=0, column=1, sticky="ew", padx=6)

        err_count = len(st["wrong_ids"])
        ctk.CTkButton(
            btn_row,
            text=f"🎯 Revoir mes erreurs ({err_count})",
            height=42,
            fg_color=PALETTE["red"] if err_count else PALETTE["card_alt"],
            hover_color="#963029" if err_count else PALETTE["card_alt"],
            text_color="#FFFFFF" if err_count else PALETTE["muted"],
            state="normal" if err_count else "disabled",
            command=self._start_error_review,
        ).grid(row=0, column=2, sticky="ew", padx=6)

        ctk.CTkButton(
            btn_row,
            text="🃏 Flashcards à revoir",
            height=42,
            fg_color=PALETTE["emerald"],
            hover_color="#19614D",
            command=self._open_flashcards_to_review,
        ).grid(row=0, column=3, sticky="ew", padx=(6, 0))

        # Progression par partie + Historique des quiz
        split = ctk.CTkFrame(sf, fg_color="transparent")
        split.grid(row=4, column=0, sticky="ew")
        split.grid_columnconfigure((0, 1), weight=1)

        # Colonne gauche : maîtrise par partie
        by_part = ctk.CTkFrame(
            split,
            fg_color=PALETTE["card"],
            border_width=1,
            border_color=PALETTE["border"],
            corner_radius=12,
        )
        by_part.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        ctk.CTkLabel(by_part, text="Maîtrise du quiz par partie", font=self.f_h2).pack(anchor="w", padx=18, pady=(14, 10))
        answered = self.progress["quiz"]["answered"]
        for p in self.content["parts"]:
            qs = [q for q in self.content["quiz"] if q["part"] == p["id"]]
            ok = sum(1 for q in qs if answered.get(q["id"], {}).get("last_ok"))
            row = ctk.CTkFrame(by_part, fg_color="transparent")
            row.pack(fill="x", padx=18, pady=5)
            ctk.CTkLabel(row, text=p["label"], font=self.f_small, width=110, anchor="w").pack(side="left")
            bar = ctk.CTkProgressBar(row, height=8, progress_color=PALETTE["blue"], fg_color=PALETTE["card_alt"])
            bar.pack(side="left", fill="x", expand=True, padx=10)
            bar.set(ok / max(1, len(qs)))
            ctk.CTkLabel(row, text=f"{ok}/{len(qs)}", font=self.f_small, text_color=PALETTE["muted"], width=48, anchor="e").pack(side="right")
        ctk.CTkFrame(by_part, height=10, fg_color="transparent").pack()

        # Colonne droite : historique & citation du jour
        right_col = ctk.CTkFrame(split, fg_color="transparent")
        right_col.grid(row=0, column=1, sticky="nsew", padx=(8, 0))

        hist_card = ctk.CTkFrame(
            right_col,
            fg_color=PALETTE["card"],
            border_width=1,
            border_color=PALETTE["border"],
            corner_radius=12,
        )
        hist_card.pack(fill="x", pady=(0, 12))
        ctk.CTkLabel(hist_card, text="Derniers quiz", font=self.f_h2).pack(anchor="w", padx=18, pady=(14, 8))
        history = list(reversed(self.progress["quiz"]["history"][-5:]))
        if not history:
            ctk.CTkLabel(
                hist_card,
                text="Aucun quiz terminé pour l'instant. Lancez un quiz rapide ci-dessus !",
                font=self.f_small,
                text_color=PALETTE["muted"],
            ).pack(anchor="w", padx=18, pady=(0, 14))
        else:
            for item in history:
                hrow = ctk.CTkFrame(hist_card, fg_color=PALETTE["card_alt"], corner_radius=8)
                hrow.pack(fill="x", padx=16, pady=3)
                d = str(item.get("date", ""))[:16].replace("T", " ")
                pct = item.get("percent", 0)
                col = PALETTE["emerald"] if pct >= 80 else (PALETTE["gold"] if pct >= 50 else PALETTE["red"])
                ctk.CTkLabel(hrow, text=f"{item.get('mode', 'Quiz')} · {d}", font=self.f_small).pack(side="left", padx=10, pady=6)
                ctk.CTkLabel(
                    hrow,
                    text=f"{item.get('score', 0)}/{item.get('total', 0)} ({pct}%)",
                    font=self.f_h3,
                    text_color=col,
                ).pack(side="right", padx=10, pady=6)
            ctk.CTkFrame(hist_card, height=8, fg_color="transparent").pack()

        # Citation aléatoire
        q = random.choice(self.content["quotes"])
        qcard = ctk.CTkFrame(
            right_col,
            fg_color=PALETTE["gold_soft"],
            border_width=1,
            border_color=PALETTE["border"],
            corner_radius=12,
        )
        qcard.pack(fill="x")
        ctk.CTkLabel(qcard, text="Citation repère", font=self.f_badge, text_color=PALETTE["gold"]).pack(anchor="w", padx=18, pady=(12, 4))
        ctk.CTkLabel(
            qcard,
            text=f"« {q['text']} »",
            font=self.f_serif_quote,
            text_color=PALETTE["text"],
            wraplength=420,
            justify="left",
            anchor="w",
        ).pack(anchor="w", padx=18)
        page_info = f" · p. {q['page']}" if q.get("page") else ""
        ctk.CTkLabel(
            qcard,
            text=f"— {q['speaker']} ({self._part_label(q['part'])}{page_info})",
            font=self.f_small,
            text_color=PALETTE["muted"],
            anchor="w",
        ).pack(anchor="w", padx=18, pady=(6, 14))

    def _open_lesson(self, lid: str) -> None:
        self.selected_lesson_id = lid
        self.show_view("course")

    # ------------------------------------------------------------------
    # 1b. Parcours de cours (Apprendre le livre et son histoire avant de s'exercer)
    # ------------------------------------------------------------------
    def _render_course(self) -> None:
        self.main.grid_rowconfigure(0, weight=0)
        self.main.grid_rowconfigure(1, weight=1)

        lessons = sorted(self.content.get("lessons", []), key=lambda x: x["order"])
        if not lessons:
            ctk.CTkLabel(self.main, text="Aucune leçon disponible.", font=self.f_body).grid(row=0, column=0, pady=40)
            return

        if not any(l["id"] == self.selected_lesson_id for l in lessons):
            first_todo = next((l for l in lessons if l["id"] not in self.progress["completed_lessons"]), lessons[0])
            self.selected_lesson_id = first_todo["id"]

        done_count = sum(1 for l in lessons if l["id"] in self.progress["completed_lessons"])

        top = ctk.CTkFrame(self.main, fg_color="transparent")
        top.grid(row=0, column=0, sticky="ew", padx=24, pady=(18, 10))
        top.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(top, text="Apprendre le cours — Le livre et son histoire", font=self.f_h1).grid(row=0, column=0, sticky="w")
        self._make_badge(top, f"{done_count} / {len(lessons)} leçons apprises", PALETTE["emerald_soft"], PALETTE["emerald"]).grid(row=0, column=1, sticky="e")

        pbar = ctk.CTkProgressBar(top, height=7, progress_color=PALETTE["emerald"], fg_color=PALETTE["card_alt"])
        pbar.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(10, 0))
        pbar.set(done_count / max(1, len(lessons)))

        body = ctk.CTkFrame(self.main, fg_color="transparent")
        body.grid(row=1, column=0, sticky="nsew", padx=24, pady=(0, 18))
        body.grid_columnconfigure(0, weight=0, minsize=305)
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(0, weight=1)

        # Liste des leçons par phase
        left = ctk.CTkScrollableFrame(
            body,
            width=295,
            fg_color=PALETTE["card"],
            border_width=1,
            border_color=PALETTE["border"],
            corner_radius=12,
        )
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        bind_mousewheel(left)

        last_phase = None
        for l in lessons:
            if l["phase"] != last_phase:
                last_phase = l["phase"]
                ctk.CTkLabel(
                    left,
                    text=last_phase.upper(),
                    font=self.f_badge,
                    text_color=PALETTE["gold"],
                    anchor="w",
                ).pack(fill="x", padx=10, pady=(10, 3))
            is_done = l["id"] in self.progress["completed_lessons"]
            is_sel = l["id"] == self.selected_lesson_id
            prefix = "✓ " if is_done else f"{l['order']:02d} · "
            ctk.CTkButton(
                left,
                text=f"{prefix}{l['title']}",
                anchor="w",
                height=44,
                corner_radius=8,
                font=self.f_small,
                fg_color=PALETTE["blue_soft"] if is_sel else "transparent",
                text_color=PALETTE["blue"] if is_sel else PALETTE["text"],
                hover_color=PALETTE["card_alt"],
                command=lambda lid=l["id"]: self._open_lesson(lid),
            ).pack(fill="x", padx=6, pady=2)

        # Lecteur de la leçon active
        pos = next(i for i, l in enumerate(lessons) if l["id"] == self.selected_lesson_id)
        current = lessons[pos]
        is_done = current["id"] in self.progress["completed_lessons"]

        right = ctk.CTkScrollableFrame(
            body,
            fg_color=PALETTE["card"],
            border_width=1,
            border_color=PALETTE["border"],
            corner_radius=12,
        )
        right.grid(row=0, column=1, sticky="nsew")
        right.grid_columnconfigure(0, weight=1)
        bind_mousewheel(right)

        hdr = ctk.CTkFrame(right, fg_color="transparent")
        hdr.pack(fill="x", padx=22, pady=(18, 6))
        self._make_badge(hdr, current["phase"], PALETTE["gold_soft"], PALETTE["gold"]).pack(side="left")
        self._make_badge(hdr, self._part_label(current["part"])).pack(side="left", padx=6)
        self._make_badge(hdr, f"~{current.get('duration_min', 4)} min", PALETTE["card_alt"], PALETTE["muted"]).pack(side="left")

        ctk.CTkButton(
            hdr,
            text="✓ Leçon apprise" if is_done else "○ Marquer comme apprise",
            height=30,
            corner_radius=8,
            font=self.f_small,
            fg_color=PALETTE["emerald"] if is_done else PALETTE["card_alt"],
            text_color="#FFFFFF" if is_done else PALETTE["text"],
            hover_color="#19614D" if is_done else PALETTE["border"],
            command=lambda lid=current["id"]: self._toggle_lesson_done(lid),
        ).pack(side="right")

        ctk.CTkLabel(
            right,
            text=current["title"],
            font=self.f_serif_xl,
            text_color=PALETTE["text"],
            wraplength=560,
            justify="left",
            anchor="w",
        ).pack(anchor="w", padx=22, pady=(6, 2))
        ctk.CTkLabel(
            right,
            text=current["subtitle"],
            font=self.f_small,
            text_color=PALETTE["muted"],
            wraplength=560,
            justify="left",
            anchor="w",
        ).pack(anchor="w", padx=22, pady=(0, 12))

        # Objectifs
        obj_box = ctk.CTkFrame(right, fg_color=PALETTE["blue_soft"], corner_radius=10)
        obj_box.pack(fill="x", padx=22, pady=(0, 10))
        ctk.CTkLabel(obj_box, text="🎯 Objectifs de cette leçon", font=self.f_h3, text_color=PALETTE["blue"], anchor="w").pack(anchor="w", padx=16, pady=(10, 4))
        for obj in current.get("objectives", []):
            ctk.CTkLabel(obj_box, text=f"•  {obj}", font=self.f_small, text_color=PALETTE["text"], wraplength=520, justify="left", anchor="w").pack(anchor="w", padx=16, pady=2)
        ctk.CTkFrame(obj_box, height=8, fg_color="transparent").pack()

        # Blocs de cours
        for blk in current.get("blocks", []):
            if blk.get("kind") == "quote":
                qbox = ctk.CTkFrame(right, fg_color=PALETTE["gold_soft"], border_width=1, border_color=PALETTE["border"], corner_radius=10)
                qbox.pack(fill="x", padx=22, pady=6)
                ctk.CTkLabel(qbox, text=f"« {blk['text']} »", font=self.f_serif_quote, text_color=PALETTE["text"], wraplength=520, justify="left", anchor="w").pack(anchor="w", padx=16, pady=(12, 4))
                ctk.CTkLabel(qbox, text=f"— {blk.get('attribution', 'Roman')}", font=self.f_small, text_color=PALETTE["muted"], anchor="w").pack(anchor="w", padx=16, pady=(0, 10))
            else:
                bbox = ctk.CTkFrame(right, fg_color=PALETTE["card_alt"], corner_radius=10)
                bbox.pack(fill="x", padx=22, pady=6)
                is_story = blk.get("kind") == "story"
                tag_row = ctk.CTkFrame(bbox, fg_color="transparent")
                tag_row.pack(fill="x", padx=16, pady=(10, 2))
                self._make_badge(
                    tag_row,
                    "Histoire du livre" if is_story else "Repère & Analyse",
                    PALETTE["gold_soft"] if is_story else PALETTE["blue_soft"],
                    PALETTE["gold"] if is_story else PALETTE["blue"],
                ).pack(side="left")
                ctk.CTkLabel(bbox, text=blk["heading"], font=self.f_h3, text_color=PALETTE["text"], wraplength=520, justify="left", anchor="w").pack(anchor="w", padx=16, pady=(4, 4))
                ctk.CTkLabel(bbox, text=blk["body"], font=self.f_body, text_color=PALETTE["text"], wraplength=520, justify="left", anchor="w").pack(anchor="w", padx=16, pady=(0, 12))

        # À retenir absolument
        kp_box = ctk.CTkFrame(right, fg_color=PALETTE["emerald_soft"], border_width=1, border_color=PALETTE["emerald"], corner_radius=10)
        kp_box.pack(fill="x", padx=22, pady=10)
        ctk.CTkLabel(kp_box, text="📌 À retenir absolument", font=self.f_h3, text_color=PALETTE["emerald"], anchor="w").pack(anchor="w", padx=16, pady=(10, 4))
        for kp in current.get("key_points", []):
            ctk.CTkLabel(kp_box, text=f"✓  {kp}", font=self.f_small, text_color=PALETTE["text"], wraplength=520, justify="left", anchor="w").pack(anchor="w", padx=16, pady=2)
        ctk.CTkFrame(kp_box, height=8, fg_color="transparent").pack()

        # Mini-vérification inline
        checks = current.get("mini_check", [])
        if checks:
            ctk.CTkLabel(right, text="🧠 Mini-vérification avant de continuer", font=self.f_h2, text_color=PALETTE["text"], anchor="w").pack(anchor="w", padx=22, pady=(10, 6))
            for qi, mc in enumerate(checks):
                key = (current["id"], qi)
                chosen = self.lesson_checks.get(key)
                answered = chosen is not None
                mbox = ctk.CTkFrame(right, fg_color=PALETTE["card_alt"], border_width=1, border_color=PALETTE["border"], corner_radius=10)
                mbox.pack(fill="x", padx=22, pady=5)
                ctk.CTkLabel(mbox, text=f"{qi + 1}. {mc['question']}", font=self.f_h3, text_color=PALETTE["text"], wraplength=520, justify="left", anchor="w").pack(anchor="w", padx=14, pady=(10, 6))
                for ci, ch in enumerate(mc["choices"]):
                    fg = PALETTE["card"]
                    tcol = PALETTE["text"]
                    bcol = PALETTE["border"]
                    if answered:
                        if ci == mc["answer"]:
                            fg = PALETTE["emerald_soft"]
                            tcol = PALETTE["emerald"]
                            bcol = PALETTE["emerald"]
                        elif ci == chosen:
                            fg = PALETTE["red_soft"]
                            tcol = PALETTE["red"]
                            bcol = PALETTE["red"]
                    ctk.CTkButton(
                        mbox,
                        text=ch,
                        anchor="w",
                        height=34,
                        font=self.f_small,
                        fg_color=fg,
                        text_color=tcol,
                        hover_color=fg if answered else PALETTE["blue_soft"],
                        border_width=1,
                        border_color=bcol,
                        command=(lambda k=key, idx=ci: self._answer_mini_check(k, idx)) if not answered else None,
                    ).pack(fill="x", padx=14, pady=2)
                if answered:
                    ok = chosen == mc["answer"]
                    ctk.CTkLabel(
                        mbox,
                        text=("✓ Exact ! " if ok else "✗ À retenir : ") + mc["explanation"],
                        font=self.f_small,
                        text_color=PALETTE["emerald"] if ok else PALETTE["red"],
                        wraplength=520,
                        justify="left",
                        anchor="w",
                    ).pack(anchor="w", padx=14, pady=(6, 10))
                else:
                    ctk.CTkFrame(mbox, height=6, fg_color="transparent").pack()

        # Bouton S'exercer sur cette partie
        part_q = [q for q in self.content["quiz"] if q["part"] == current["part"]]
        prac = ctk.CTkFrame(right, fg_color=PALETTE["gold_soft"], border_width=1, border_color=PALETTE["border"], corner_radius=10)
        prac.pack(fill="x", padx=22, pady=(12, 8))
        ctk.CTkLabel(
            prac,
            text=f"Prêt à vous exercer sur « {self._part_label(current['part'])} » ? ({len(part_q)} questions)",
            font=self.f_h3,
            text_color=PALETTE["text"],
        ).pack(side="left", padx=16, pady=12)
        ctk.CTkButton(
            prac,
            text="✅ Lancer le quiz de cette partie →",
            height=34,
            fg_color=PALETTE["gold"],
            hover_color="#8C5816",
            text_color="#11151C",
            command=lambda p_lbl=self._part_label(current["part"]): self._practice_part(p_lbl),
        ).pack(side="right", padx=14, pady=10)

        # Navigation Précédente / Suivante
        nav = ctk.CTkFrame(right, fg_color="transparent")
        nav.pack(fill="x", padx=22, pady=(8, 20))
        if pos > 0:
            ctk.CTkButton(
                nav,
                text="← Leçon précédente",
                height=34,
                fg_color=PALETTE["card_alt"],
                text_color=PALETTE["text"],
                hover_color=PALETTE["border"],
                command=lambda lid=lessons[pos - 1]["id"]: self._open_lesson(lid),
            ).pack(side="left")
        if pos < len(lessons) - 1:
            ctk.CTkButton(
                nav,
                text="Valider et passer à la suivante →",
                height=34,
                fg_color=PALETTE["blue"],
                hover_color=PALETTE["blue_hover"],
                command=lambda cur_id=current["id"], nxt_id=lessons[pos + 1]["id"]: self._next_lesson(cur_id, nxt_id),
            ).pack(side="right")

    def _toggle_lesson_done(self, lid: str) -> None:
        if lid in self.progress["completed_lessons"]:
            self.progress["completed_lessons"].remove(lid)
        else:
            self.progress["completed_lessons"].append(lid)
        save_progress(self.progress)
        self.show_view("course")

    def _next_lesson(self, cur_id: str, nxt_id: str) -> None:
        if cur_id not in self.progress["completed_lessons"]:
            self.progress["completed_lessons"].append(cur_id)
            save_progress(self.progress)
        self.selected_lesson_id = nxt_id
        self.show_view("course")

    def _answer_mini_check(self, key: tuple[str, int], chosen: int) -> None:
        self.lesson_checks[key] = chosen
        self.show_view("course")

    def _practice_part(self, part_label: str) -> None:
        self.quiz_mode = "Entraînement"
        self.quiz_part = part_label
        self.quiz_diff = "Toutes"
        self.quiz_count = "10"
        self._start_quiz_session()

    def _quick_quiz(self) -> None:
        self.quiz_mode = "Entraînement"
        self.quiz_part = "Toutes"
        self.quiz_diff = "Toutes"
        self.quiz_count = "10"
        self.show_view("quiz")
        self._start_quiz_session()

    def _start_mock_exam(self) -> None:
        self.quiz_mode = "Examen blanc"
        self.show_view("quiz")
        self._start_quiz_session()

    def _start_error_review(self) -> None:
        self.quiz_mode = "Révision des erreurs"
        self.show_view("quiz")
        self._start_quiz_session()

    def _open_flashcards_to_review(self) -> None:
        self.fc_category = "À revoir"
        self.fc_deck = []
        self.show_view("flashcards")

    # ------------------------------------------------------------------
    # 2. Fiches & Résumés
    # ------------------------------------------------------------------
    def _render_fiches(self) -> None:
        self.main.grid_rowconfigure(0, weight=0)
        self.main.grid_rowconfigure(1, weight=1)

        # Barre supérieure de filtres
        top = ctk.CTkFrame(self.main, fg_color="transparent")
        top.grid(row=0, column=0, sticky="ew", padx=24, pady=(18, 10))
        top.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(top, text="Fiches de cours & Résumés", font=self.f_h1).grid(row=0, column=0, sticky="w")

        qvar = tk.StringVar(value=self.fiche_query)
        entry = ctk.CTkEntry(
            top,
            textvariable=qvar,
            placeholder_text="Filtrer les fiches…",
            width=240,
            fg_color=PALETTE["card"],
            border_color=PALETTE["border"],
        )
        entry.grid(row=0, column=1, sticky="e")

        def _on_search(_e=None):
            self.fiche_query = qvar.get().strip()
            self._render_fiches_body()

        entry.bind("<KeyRelease>", _on_search)

        cats = ["Toutes"] + list(dict.fromkeys(f["category"] for f in self.content["fiches"]))
        pills = ctk.CTkFrame(top, fg_color="transparent")
        pills.grid(row=1, column=0, columnspan=2, sticky="w", pady=(10, 0))
        for cat in cats:
            active = cat == self.fiche_cat
            ctk.CTkButton(
                pills,
                text=cat,
                height=28,
                corner_radius=14,
                font=self.f_small,
                fg_color=PALETTE["blue"] if active else PALETTE["card"],
                text_color="#FFFFFF" if active else PALETTE["text"],
                hover_color=PALETTE["blue_hover"] if active else PALETTE["card_alt"],
                border_width=0 if active else 1,
                border_color=PALETTE["border"],
                command=lambda c=cat: self._set_fiche_cat(c),
            ).pack(side="left", padx=(0, 6))

        self.fiches_container = ctk.CTkFrame(self.main, fg_color="transparent")
        self.fiches_container.grid(row=1, column=0, sticky="nsew", padx=24, pady=(0, 18))
        self.fiches_container.grid_columnconfigure(0, weight=0)
        self.fiches_container.grid_columnconfigure(1, weight=1)
        self.fiches_container.grid_rowconfigure(0, weight=1)
        self._render_fiches_body()

    def _set_fiche_cat(self, cat: str) -> None:
        self.fiche_cat = cat
        self.show_view("fiches")

    def _filtered_fiches(self) -> list[dict]:
        q = self.fiche_query.lower()
        out = []
        for f in self.content["fiches"]:
            if self.fiche_cat != "Toutes" and f["category"] != self.fiche_cat:
                continue
            if q:
                blob = (f["title"] + " " + " ".join(s["heading"] + " " + s["text"] for s in f["sections"])).lower()
                if q not in blob:
                    continue
            out.append(f)
        return out

    def _render_fiches_body(self) -> None:
        for w in self.fiches_container.winfo_children():
            w.destroy()

        fiches = self._filtered_fiches()
        if not fiches:
            ctk.CTkLabel(
                self.fiches_container,
                text="Aucune fiche ne correspond à ce filtre.",
                font=self.f_body,
                text_color=PALETTE["muted"],
            ).grid(row=0, column=0, columnspan=2, pady=40)
            return

        if not any(f["id"] == self.selected_fiche_id for f in fiches):
            self.selected_fiche_id = fiches[0]["id"]

        # Liste à gauche
        left = ctk.CTkScrollableFrame(
            self.fiches_container,
            width=300,
            fg_color=PALETTE["card"],
            border_width=1,
            border_color=PALETTE["border"],
            corner_radius=12,
        )
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 14))
        bind_mousewheel(left)

        read_set = set(self.progress["read_fiches"])
        for f in fiches:
            selected = f["id"] == self.selected_fiche_id
            mark = "✓ " if f["id"] in read_set else "○ "
            btn = ctk.CTkButton(
                left,
                text=f"{mark}{f['title']}",
                anchor="w",
                height=44,
                corner_radius=8,
                font=self.f_small,
                fg_color=PALETTE["blue_soft"] if selected else "transparent",
                text_color=PALETTE["blue"] if selected else PALETTE["text"],
                hover_color=PALETTE["card_alt"],
                command=lambda fid=f["id"]: self._select_fiche(fid),
            )
            btn.pack(fill="x", padx=6, pady=3)

        # Lecteur à droite
        current = next(f for f in fiches if f["id"] == self.selected_fiche_id)
        right = ctk.CTkScrollableFrame(
            self.fiches_container,
            fg_color=PALETTE["card"],
            border_width=1,
            border_color=PALETTE["border"],
            corner_radius=12,
        )
        right.grid(row=0, column=1, sticky="nsew")
        right.grid_columnconfigure(0, weight=1)
        bind_mousewheel(right)

        hdr = ctk.CTkFrame(right, fg_color="transparent")
        hdr.grid(row=0, column=0, sticky="ew", padx=22, pady=(18, 6))
        self._make_badge(hdr, current["category"], PALETTE["gold_soft"], PALETTE["gold"]).pack(side="left")
        if current.get("part"):
            self._make_badge(hdr, self._part_label(current["part"])).pack(side="left", padx=6)

        is_read = current["id"] in read_set
        ctk.CTkButton(
            hdr,
            text="✓ Fiche lue" if is_read else "Marquer comme lue",
            height=28,
            font=self.f_small,
            fg_color=PALETTE["emerald"] if is_read else PALETTE["card_alt"],
            hover_color="#19614D" if is_read else PALETTE["border"],
            text_color="#FFFFFF" if is_read else PALETTE["text"],
            command=lambda fid=current["id"]: self._toggle_fiche_read(fid),
        ).pack(side="right")

        ctk.CTkLabel(
            right,
            text=current["title"],
            font=self.f_serif_lg,
            text_color=PALETTE["text"],
            wraplength=560,
            justify="left",
            anchor="w",
        ).grid(row=1, column=0, sticky="w", padx=22, pady=(4, 14))

        for idx, sec in enumerate(current["sections"], start=2):
            box = ctk.CTkFrame(right, fg_color=PALETTE["card_alt"], corner_radius=10)
            box.grid(row=idx, column=0, sticky="ew", padx=22, pady=6)
            ctk.CTkLabel(
                box,
                text=sec["heading"],
                font=self.f_h3,
                text_color=PALETTE["blue"],
                anchor="w",
            ).pack(anchor="w", padx=16, pady=(12, 4))
            ctk.CTkLabel(
                box,
                text=sec["text"],
                font=self.f_body,
                text_color=PALETTE["text"],
                wraplength=540,
                justify="left",
                anchor="w",
            ).pack(anchor="w", padx=16, pady=(0, 12))

        # Navigation Précédente / Suivante
        pos = next(i for i, f in enumerate(fiches) if f["id"] == current["id"])
        nav = ctk.CTkFrame(right, fg_color="transparent")
        nav.grid(row=len(current["sections"]) + 3, column=0, sticky="ew", padx=22, pady=16)
        if pos > 0:
            ctk.CTkButton(
                nav,
                text="← Fiche précédente",
                height=34,
                fg_color=PALETTE["card_alt"],
                text_color=PALETTE["text"],
                hover_color=PALETTE["border"],
                command=lambda fid=fiches[pos - 1]["id"]: self._select_fiche(fid),
            ).pack(side="left")
        if pos < len(fiches) - 1:
            ctk.CTkButton(
                nav,
                text="Fiche suivante →",
                height=34,
                fg_color=PALETTE["blue"],
                hover_color=PALETTE["blue_hover"],
                command=lambda fid=fiches[pos + 1]["id"]: self._select_fiche(fid),
            ).pack(side="right")

    def _select_fiche(self, fid: str) -> None:
        self.selected_fiche_id = fid
        self._render_fiches_body()

    def _toggle_fiche_read(self, fid: str) -> None:
        if fid in self.progress["read_fiches"]:
            self.progress["read_fiches"].remove(fid)
        else:
            self.progress["read_fiches"].append(fid)
        save_progress(self.progress)
        self._render_fiches_body()

    # ------------------------------------------------------------------
    # 3. Personnages & Symboles
    # ------------------------------------------------------------------
    def _render_characters(self) -> None:
        self.main.grid_rowconfigure(0, weight=0)
        self.main.grid_rowconfigure(1, weight=1)

        top = ctk.CTkFrame(self.main, fg_color="transparent")
        top.grid(row=0, column=0, sticky="ew", padx=24, pady=(18, 10))
        top.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(top, text="Personnages & Symboles", font=self.f_h1).grid(row=0, column=0, sticky="w")

        seg = ctk.CTkSegmentedButton(
            top,
            values=["Personnages", "Symboles & Motifs"],
            command=self._set_char_tab,
            selected_color=PALETTE["blue"],
            selected_hover_color=PALETTE["blue_hover"],
        )
        seg.set(self.char_tab)
        seg.grid(row=0, column=1, sticky="e")

        if self.char_tab == "Personnages":
            groups = ["Tous"] + list(dict.fromkeys(c["group"] for c in self.content["characters"]))
            frow = ctk.CTkFrame(top, fg_color="transparent")
            frow.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(10, 0))
            for g in groups:
                active = g == self.char_group
                ctk.CTkButton(
                    frow,
                    text=g,
                    height=28,
                    corner_radius=14,
                    font=self.f_small,
                    fg_color=PALETTE["blue"] if active else PALETTE["card"],
                    text_color="#FFFFFF" if active else PALETTE["text"],
                    hover_color=PALETTE["blue_hover"] if active else PALETTE["card_alt"],
                    border_width=0 if active else 1,
                    border_color=PALETTE["border"],
                    command=lambda grp=g: self._set_char_group(grp),
                ).pack(side="left", padx=(0, 6))

        sf = ctk.CTkScrollableFrame(self.main, fg_color="transparent", corner_radius=0)
        sf.grid(row=1, column=0, sticky="nsew", padx=24, pady=(0, 18))
        sf.grid_columnconfigure((0, 1), weight=1)
        bind_mousewheel(sf)

        if self.char_tab == "Personnages":
            chars = [
                c
                for c in self.content["characters"]
                if self.char_group == "Tous" or c["group"] == self.char_group
            ]
            for idx, ch in enumerate(chars):
                card = ctk.CTkFrame(
                    sf,
                    fg_color=PALETTE["card"],
                    border_width=1,
                    border_color=PALETTE["border"],
                    corner_radius=12,
                )
                card.grid(row=idx // 2, column=idx % 2, sticky="nsew", padx=6, pady=6)

                head = ctk.CTkFrame(card, fg_color="transparent")
                head.pack(fill="x", padx=16, pady=(14, 4))
                ctk.CTkLabel(head, text=ch["name"], font=self.f_serif_lg, text_color=PALETTE["text"]).pack(side="left")
                self._make_badge(head, ch["group"], PALETTE["gold_soft"], PALETTE["gold"]).pack(side="right")

                ctk.CTkLabel(
                    card,
                    text=ch["role"],
                    font=self.f_small,
                    text_color=PALETTE["blue"],
                    anchor="w",
                    wraplength=390,
                    justify="left",
                ).pack(anchor="w", padx=16)

                # Badges de traits
                trow = ctk.CTkFrame(card, fg_color="transparent")
                trow.pack(fill="x", padx=16, pady=(8, 6))
                for t in ch["traits"][:4]:
                    self._make_badge(trow, t, PALETTE["card_alt"], PALETTE["muted"]).pack(side="left", padx=(0, 5))

                ctk.CTkLabel(
                    card,
                    text=ch["description"],
                    font=self.f_small,
                    text_color=PALETTE["text"],
                    wraplength=390,
                    justify="left",
                    anchor="w",
                ).pack(anchor="w", padx=16, pady=(2, 6))

                ctk.CTkLabel(
                    card,
                    text=f"Trajectoire : {ch['trajectory']}",
                    font=self.f_small,
                    text_color=PALETTE["muted"],
                    wraplength=390,
                    justify="left",
                    anchor="w",
                ).pack(anchor="w", padx=16, pady=(0, 6))

                if ch.get("image"):
                    ctk.CTkLabel(
                        card,
                        text=ch["image"],
                        font=ctk.CTkFont(family=SERIF_FAMILY, size=12, slant="italic"),
                        text_color=PALETTE["gold"],
                        wraplength=390,
                        justify="left",
                        anchor="w",
                    ).pack(anchor="w", padx=16, pady=(4, 14))
        else:
            for idx, sym in enumerate(self.content["symbols"]):
                card = ctk.CTkFrame(
                    sf,
                    fg_color=PALETTE["card"],
                    border_width=1,
                    border_color=PALETTE["border"],
                    corner_radius=12,
                )
                card.grid(row=idx // 2, column=idx % 2, sticky="nsew", padx=6, pady=6)
                ctk.CTkLabel(
                    card,
                    text=f"◆  {sym['title']}",
                    font=self.f_serif_lg,
                    text_color=PALETTE["gold"],
                    anchor="w",
                ).pack(anchor="w", padx=18, pady=(16, 6))
                ctk.CTkLabel(
                    card,
                    text=sym["meaning"],
                    font=self.f_body,
                    text_color=PALETTE["text"],
                    wraplength=390,
                    justify="left",
                    anchor="w",
                ).pack(anchor="w", padx=18, pady=(0, 16))

    def _set_char_tab(self, tab: str) -> None:
        self.char_tab = tab
        self.show_view("characters")

    def _set_char_group(self, grp: str) -> None:
        self.char_group = grp
        self.show_view("characters")

    # ------------------------------------------------------------------
    # 4. Frise chronologique & Défi Chrono
    # ------------------------------------------------------------------
    def _render_timeline(self) -> None:
        self.main.grid_rowconfigure(0, weight=0)
        self.main.grid_rowconfigure(1, weight=1)

        top = ctk.CTkFrame(self.main, fg_color="transparent")
        top.grid(row=0, column=0, sticky="ew", padx=24, pady=(18, 10))
        top.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(top, text="Frise chronologique", font=self.f_h1).grid(row=0, column=0, sticky="w")

        seg = ctk.CTkSegmentedButton(
            top,
            values=["Frise", "Défi Chrono"],
            command=self._set_timeline_tab,
            selected_color=PALETTE["blue"],
            selected_hover_color=PALETTE["blue_hover"],
        )
        seg.set(self.timeline_tab)
        seg.grid(row=0, column=1, sticky="e")

        if self.timeline_tab == "Frise":
            pills = ctk.CTkFrame(top, fg_color="transparent")
            pills.grid(row=1, column=0, columnspan=2, sticky="w", pady=(10, 0))
            parts = [("Toutes", "Toutes")] + [
                (p["id"], p["label"]) for p in self.content["parts"] if p["id"] in ("p1", "p2", "p3", "p4")
            ]
            for pid, plabel in parts:
                active = pid == self.timeline_part
                ctk.CTkButton(
                    pills,
                    text=plabel,
                    height=28,
                    corner_radius=14,
                    font=self.f_small,
                    fg_color=PALETTE["blue"] if active else PALETTE["card"],
                    text_color="#FFFFFF" if active else PALETTE["text"],
                    hover_color=PALETTE["blue_hover"] if active else PALETTE["card_alt"],
                    border_width=0 if active else 1,
                    border_color=PALETTE["border"],
                    command=lambda k=pid: self._set_timeline_part(k),
                ).pack(side="left", padx=(0, 6))

            sf = ctk.CTkScrollableFrame(self.main, fg_color="transparent", corner_radius=0)
            sf.grid(row=1, column=0, sticky="nsew", padx=24, pady=(0, 18))
            sf.grid_columnconfigure(0, weight=1)
            bind_mousewheel(sf)

            # Note sur la boucle narrative
            note = ctk.CTkFrame(sf, fg_color=PALETTE["gold_soft"], corner_radius=10)
            note.grid(row=0, column=0, sticky="ew", pady=(0, 12))
            ctk.CTkLabel(
                note,
                text="ℹ  Structure en boucle : le Prologue se situe au niveau de l'événement n°23 (début de la Partie Quatre). Les événements ci-dessous suivent l'ordre chronologique de l'histoire.",
                font=self.f_small,
                text_color=PALETTE["gold"],
                wraplength=860,
                justify="left",
                anchor="w",
            ).pack(anchor="w", padx=14, pady=10)

            events = [
                ev
                for ev in self.content["timeline"]
                if self.timeline_part == "Toutes" or ev["part"] == self.timeline_part
            ]
            for idx, ev in enumerate(events, start=1):
                row = ctk.CTkFrame(
                    sf,
                    fg_color=PALETTE["card"],
                    border_width=1,
                    border_color=PALETTE["border"],
                    corner_radius=10,
                )
                row.grid(row=idx, column=0, sticky="ew", pady=4)
                row.grid_columnconfigure(1, weight=1)

                num = ctk.CTkLabel(
                    row,
                    text=f"{ev['order']:02d}",
                    font=ctk.CTkFont(size=15, weight="bold"),
                    width=44,
                    height=44,
                    corner_radius=22,
                    fg_color=PALETTE["blue_soft"],
                    text_color=PALETTE["blue"],
                )
                num.grid(row=0, column=0, rowspan=2, padx=(14, 12), pady=12)

                meta_line = ctk.CTkFrame(row, fg_color="transparent")
                meta_line.grid(row=0, column=1, sticky="ew", padx=(0, 14), pady=(10, 2))
                ctk.CTkLabel(meta_line, text=ev["title"], font=self.f_h3, text_color=PALETTE["text"]).pack(side="left")
                self._make_badge(meta_line, self._part_label(ev["part"]), PALETTE["gold_soft"], PALETTE["gold"]).pack(side="right", padx=(6, 0))
                self._make_badge(meta_line, ev["period"], PALETTE["card_alt"], PALETTE["muted"]).pack(side="right")

                ctk.CTkLabel(
                    row,
                    text=ev["description"],
                    font=self.f_body,
                    text_color=PALETTE["muted"],
                    wraplength=760,
                    justify="left",
                    anchor="w",
                ).grid(row=1, column=1, sticky="w", padx=(0, 14), pady=(0, 12))
        else:
            self._render_chrono_game()

    def _set_timeline_tab(self, tab: str) -> None:
        self.timeline_tab = tab
        if tab == "Défi Chrono" and not self.chrono_items:
            self._new_chrono_round()
        else:
            self.show_view("timeline")

    def _set_timeline_part(self, pid: str) -> None:
        self.timeline_part = pid
        self.show_view("timeline")

    def _new_chrono_round(self) -> None:
        sample = random.sample(self.content["timeline"], 5)
        # S'assure que le tirage n'est pas déjà trié
        orders = [x["order"] for x in sample]
        if orders == sorted(orders):
            sample[0], sample[-1] = sample[-1], sample[0]
        self.chrono_items = sample
        self.chrono_checked = False
        self.show_view("timeline")

    def _render_chrono_game(self) -> None:
        sf = ctk.CTkScrollableFrame(self.main, fg_color="transparent", corner_radius=0)
        sf.grid(row=1, column=0, sticky="nsew", padx=24, pady=(0, 18))
        sf.grid_columnconfigure(0, weight=1)
        bind_mousewheel(sf)

        info = ctk.CTkFrame(sf, fg_color=PALETTE["card"], border_width=1, border_color=PALETTE["border"], corner_radius=12)
        info.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        ctk.CTkLabel(
            info,
            text="Remettez ces 5 événements dans l'ordre chronologique (du plus ancien au plus récent) avec ▲ / ▼.",
            font=self.f_body,
            text_color=PALETTE["text"],
        ).pack(side="left", padx=16, pady=14)
        ctk.CTkLabel(
            info,
            text=f"Record : {self.progress.get('chrono_best', 0)}/5",
            font=self.f_h3,
            text_color=PALETTE["gold"],
        ).pack(side="right", padx=16, pady=14)

        sorted_ref = sorted(self.chrono_items, key=lambda x: x["order"])
        for i, ev in enumerate(self.chrono_items):
            bg = PALETTE["card"]
            border = PALETTE["border"]
            if self.chrono_checked:
                is_ok = ev["id"] == sorted_ref[i]["id"]
                bg = PALETTE["emerald_soft"] if is_ok else PALETTE["red_soft"]
                border = PALETTE["emerald"] if is_ok else PALETTE["red"]

            row = ctk.CTkFrame(sf, fg_color=bg, border_width=1, border_color=border, corner_radius=10)
            row.grid(row=i + 1, column=0, sticky="ew", pady=5)
            row.grid_columnconfigure(1, weight=1)

            ctk.CTkLabel(
                row,
                text=f"#{i + 1}",
                font=self.f_h2,
                text_color=PALETTE["blue"],
                width=42,
            ).grid(row=0, column=0, padx=(12, 6), pady=14)

            txt = f"{ev['title']} — {ev['description']}"
            if self.chrono_checked:
                txt = f"[n°{ev['order']:02d} · {ev['period']}]  {txt}"
            ctk.CTkLabel(
                row,
                text=txt,
                font=self.f_body,
                text_color=PALETTE["text"],
                wraplength=680,
                justify="left",
                anchor="w",
            ).grid(row=0, column=1, sticky="w", padx=6, pady=12)

            if not self.chrono_checked:
                ctrl = ctk.CTkFrame(row, fg_color="transparent")
                ctrl.grid(row=0, column=2, padx=12)
                ctk.CTkButton(
                    ctrl,
                    text="▲",
                    width=34,
                    height=30,
                    fg_color=PALETTE["card_alt"],
                    text_color=PALETTE["text"],
                    state="normal" if i > 0 else "disabled",
                    command=lambda idx=i: self._chrono_move(idx, -1),
                ).pack(side="left", padx=2)
                ctk.CTkButton(
                    ctrl,
                    text="▼",
                    width=34,
                    height=30,
                    fg_color=PALETTE["card_alt"],
                    text_color=PALETTE["text"],
                    state="normal" if i < len(self.chrono_items) - 1 else "disabled",
                    command=lambda idx=i: self._chrono_move(idx, 1),
                ).pack(side="left", padx=2)

        actions = ctk.CTkFrame(sf, fg_color="transparent")
        actions.grid(row=7, column=0, sticky="ew", pady=(14, 0))
        if not self.chrono_checked:
            ctk.CTkButton(
                actions,
                text="✔ Vérifier l'ordre",
                height=40,
                fg_color=PALETTE["blue"],
                hover_color=PALETTE["blue_hover"],
                command=self._chrono_check,
            ).pack(side="left")
        else:
            score = sum(1 for i, ev in enumerate(self.chrono_items) if ev["id"] == sorted_ref[i]["id"])
            ctk.CTkLabel(
                actions,
                text=f"Résultat : {score} / 5 bien placés !",
                font=self.f_h2,
                text_color=PALETTE["emerald"] if score == 5 else PALETTE["gold"],
            ).pack(side="left", padx=(0, 16))
        ctk.CTkButton(
            actions,
            text="↻ Nouveau tirage",
            height=40,
            fg_color=PALETTE["card"],
            text_color=PALETTE["text"],
            border_width=1,
            border_color=PALETTE["border"],
            hover_color=PALETTE["card_alt"],
            command=self._new_chrono_round,
        ).pack(side="right")

    def _chrono_move(self, idx: int, delta: int) -> None:
        j = idx + delta
        if 0 <= j < len(self.chrono_items):
            self.chrono_items[idx], self.chrono_items[j] = self.chrono_items[j], self.chrono_items[idx]
            self.show_view("timeline")

    def _chrono_check(self) -> None:
        sorted_ref = sorted(self.chrono_items, key=lambda x: x["order"])
        score = sum(1 for i, ev in enumerate(self.chrono_items) if ev["id"] == sorted_ref[i]["id"])
        if score > self.progress.get("chrono_best", 0):
            self.progress["chrono_best"] = score
            save_progress(self.progress)
        self.chrono_checked = True
        self.show_view("timeline")

    # ------------------------------------------------------------------
    # 5. Citations
    # ------------------------------------------------------------------
    def _render_quotes(self) -> None:
        self.main.grid_rowconfigure(0, weight=0)
        self.main.grid_rowconfigure(1, weight=1)

        top = ctk.CTkFrame(self.main, fg_color="transparent")
        top.grid(row=0, column=0, sticky="ew", padx=24, pady=(18, 10))
        top.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(top, text="Citations clés du roman", font=self.f_h1).grid(row=0, column=0, sticky="w")

        controls = ctk.CTkFrame(top, fg_color="transparent")
        controls.grid(row=0, column=1, sticky="e")

        test_sw = ctk.CTkSwitch(
            controls,
            text="Mode test (masquer contexte)",
            command=self._toggle_quote_test,
            progress_color=PALETTE["blue"],
        )
        if self.quote_test_mode:
            test_sw.select()
        test_sw.pack(side="left", padx=(0, 12))

        qvar = tk.StringVar(value=self.quote_query)
        entry = ctk.CTkEntry(
            controls,
            textvariable=qvar,
            placeholder_text="Chercher un mot…",
            width=200,
            fg_color=PALETTE["card"],
            border_color=PALETTE["border"],
        )
        entry.pack(side="left")
        entry.bind("<Return>", lambda _e: self._set_quote_query(qvar.get()))

        # Filtres thème et partie
        fbar = ctk.CTkFrame(top, fg_color="transparent")
        fbar.grid(row=1, column=0, columnspan=2, sticky="w", pady=(10, 0))

        themes = ["Tous"] + sorted(dict.fromkeys(q["theme"] for q in self.content["quotes"]))
        ctk.CTkLabel(fbar, text="Thème :", font=self.f_small, text_color=PALETTE["muted"]).pack(side="left", padx=(0, 6))
        tmenu = ctk.CTkOptionMenu(
            fbar,
            values=themes,
            width=150,
            fg_color=PALETTE["card"],
            button_color=PALETTE["blue"],
            text_color=PALETTE["text"],
            command=self._set_quote_theme,
        )
        tmenu.set(self.quote_theme)
        tmenu.pack(side="left", padx=(0, 16))

        part_labels = ["Toutes"] + [p["label"] for p in self.content["parts"] if p["id"] != "analyse"]
        ctk.CTkLabel(fbar, text="Partie :", font=self.f_small, text_color=PALETTE["muted"]).pack(side="left", padx=(0, 6))
        pmenu = ctk.CTkOptionMenu(
            fbar,
            values=part_labels,
            width=150,
            fg_color=PALETTE["card"],
            button_color=PALETTE["blue"],
            text_color=PALETTE["text"],
            command=self._set_quote_part,
        )
        pmenu.set(self.quote_part)
        pmenu.pack(side="left")

        sf = ctk.CTkScrollableFrame(self.main, fg_color="transparent", corner_radius=0)
        sf.grid(row=1, column=0, sticky="nsew", padx=24, pady=(0, 18))
        sf.grid_columnconfigure(0, weight=1)
        bind_mousewheel(sf)

        qtext = self.quote_query.lower()
        quotes = []
        for q in self.content["quotes"]:
            if self.quote_theme != "Tous" and q["theme"] != self.quote_theme:
                continue
            if self.quote_part != "Toutes" and self._part_label(q["part"]) != self.quote_part:
                continue
            if qtext and qtext not in (q["text"] + " " + q["speaker"] + " " + q["context"]).lower():
                continue
            quotes.append(q)

        if not quotes:
            ctk.CTkLabel(sf, text="Aucune citation pour ce filtre.", font=self.f_body, text_color=PALETTE["muted"]).grid(row=0, column=0, pady=40)
            return

        for idx, q in enumerate(quotes):
            card = ctk.CTkFrame(
                sf,
                fg_color=PALETTE["card"],
                border_width=1,
                border_color=PALETTE["border"],
                corner_radius=12,
            )
            card.grid(row=idx, column=0, sticky="ew", pady=5)

            top_row = ctk.CTkFrame(card, fg_color="transparent")
            top_row.pack(fill="x", padx=18, pady=(12, 4))
            self._make_badge(top_row, q["theme"], PALETTE["gold_soft"], PALETTE["gold"]).pack(side="left")
            if not self.quote_test_mode or q["id"] in self.quote_revealed:
                self._make_badge(top_row, self._part_label(q["part"])).pack(side="left", padx=6)
                if q.get("page"):
                    self._make_badge(top_row, f"p. {q['page']}", PALETTE["card_alt"], PALETTE["muted"]).pack(side="left")

            ctk.CTkLabel(
                card,
                text=f"« {q['text']} »",
                font=self.f_serif_quote,
                text_color=PALETTE["text"],
                wraplength=820,
                justify="left",
                anchor="w",
            ).pack(anchor="w", padx=18, pady=(4, 8))

            if self.quote_test_mode and q["id"] not in self.quote_revealed:
                ctk.CTkButton(
                    card,
                    text="👁 Révéler locuteur & contexte",
                    height=30,
                    font=self.f_small,
                    fg_color=PALETTE["card_alt"],
                    text_color=PALETTE["blue"],
                    hover_color=PALETTE["blue_soft"],
                    command=lambda qid=q["id"]: self._reveal_quote(qid),
                ).pack(anchor="w", padx=18, pady=(0, 12))
            else:
                ctk.CTkLabel(
                    card,
                    text=f"— {q['speaker']}   ·   {q['context']}",
                    font=self.f_small,
                    text_color=PALETTE["muted"],
                    wraplength=820,
                    justify="left",
                    anchor="w",
                ).pack(anchor="w", padx=18, pady=(0, 12))

    def _toggle_quote_test(self) -> None:
        self.quote_test_mode = not self.quote_test_mode
        self.quote_revealed.clear()
        self.show_view("quotes")

    def _reveal_quote(self, qid: str) -> None:
        self.quote_revealed.add(qid)
        self.show_view("quotes")

    def _set_quote_theme(self, theme: str) -> None:
        self.quote_theme = theme
        self.show_view("quotes")

    def _set_quote_part(self, part_label: str) -> None:
        self.quote_part = part_label
        self.show_view("quotes")

    def _set_quote_query(self, q: str) -> None:
        self.quote_query = q.strip()
        self.show_view("quotes")

    # ------------------------------------------------------------------
    # 6. Flashcards (répétition & maîtrise)
    # ------------------------------------------------------------------
    def _build_fc_deck(self, shuffle: bool = False) -> None:
        cards = list(self.content["flashcards"])
        fc_prog = self.progress["flashcards"]
        if self.fc_category == "À revoir":
            cards = [c for c in cards if fc_prog.get(c["id"], {}).get("status") != "mastered"]
        elif self.fc_category != "Toutes":
            cards = [c for c in cards if c["category"] == self.fc_category]
        if shuffle:
            random.shuffle(cards)
        self.fc_deck = cards
        self.fc_index = 0
        self.fc_flipped = False

    def _render_flashcards(self) -> None:
        if not self.fc_deck:
            self._build_fc_deck()

        self.main.grid_rowconfigure(0, weight=0)
        self.main.grid_rowconfigure(1, weight=1)

        top = ctk.CTkFrame(self.main, fg_color="transparent")
        top.grid(row=0, column=0, sticky="ew", padx=24, pady=(18, 10))
        top.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(top, text="Flashcards de mémorisation", font=self.f_h1).grid(row=0, column=0, sticky="w")

        ctrl = ctk.CTkFrame(top, fg_color="transparent")
        ctrl.grid(row=0, column=1, sticky="e")

        cats = ["Toutes", "À revoir"] + list(dict.fromkeys(c["category"] for c in self.content["flashcards"]))
        cmenu = ctk.CTkOptionMenu(
            ctrl,
            values=cats,
            width=160,
            fg_color=PALETTE["card"],
            button_color=PALETTE["blue"],
            text_color=PALETTE["text"],
            command=self._set_fc_cat,
        )
        cmenu.set(self.fc_category)
        cmenu.pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            ctrl,
            text="🔀 Mélanger",
            height=30,
            fg_color=PALETTE["card"],
            text_color=PALETTE["text"],
            border_width=1,
            border_color=PALETTE["border"],
            hover_color=PALETTE["card_alt"],
            command=self._fc_shuffle,
        ).pack(side="left")

        body = ctk.CTkFrame(self.main, fg_color="transparent")
        body.grid(row=1, column=0, sticky="nsew", padx=24, pady=(0, 20))
        body.grid_columnconfigure(0, weight=1)
        body.grid_rowconfigure(1, weight=1)

        if not self.fc_deck:
            empty = ctk.CTkFrame(body, fg_color=PALETTE["card"], border_width=1, border_color=PALETTE["border"], corner_radius=14)
            empty.grid(row=1, column=0, sticky="nsew", padx=80, pady=40)
            ctk.CTkLabel(
                empty,
                text="🎉 Toutes les flashcards sont maîtrisées !",
                font=self.f_serif_lg,
                text_color=PALETTE["emerald"],
            ).pack(pady=(60, 10))
            ctk.CTkButton(
                empty,
                text="Revoir toutes les cartes",
                fg_color=PALETTE["blue"],
                command=lambda: self._set_fc_cat("Toutes"),
            ).pack(pady=10)
            return

        card_data = self.fc_deck[self.fc_index]
        st = self.progress["flashcards"].get(card_data["id"], {})
        status = st.get("status", "new")
        status_label = {"new": "Nouvelle", "again": "À revoir", "almost": "Presque", "mastered": "Maîtrisée"}[status]
        status_colors = {
            "new": (PALETTE["card_alt"], PALETTE["muted"]),
            "again": (PALETTE["red_soft"], PALETTE["red"]),
            "almost": (PALETTE["amber_soft"], PALETTE["amber"]),
            "mastered": (PALETTE["emerald_soft"], PALETTE["emerald"]),
        }[status]

        # Barre d'avancement
        prog_bar_row = ctk.CTkFrame(body, fg_color="transparent")
        prog_bar_row.grid(row=0, column=0, sticky="ew", padx=60, pady=(4, 10))
        ctk.CTkLabel(
            prog_bar_row,
            text=f"Carte {self.fc_index + 1} / {len(self.fc_deck)}",
            font=self.f_h3,
            text_color=PALETTE["text"],
        ).pack(side="left")
        st_all = self._stats()
        ctk.CTkLabel(
            prog_bar_row,
            text=f"Maîtrisées : {st_all['mastered_fc']}/{st_all['total_fc']}",
            font=self.f_small,
            text_color=PALETTE["emerald"],
        ).pack(side="right")

        # Grande carte centrale
        card = ctk.CTkFrame(
            body,
            fg_color=PALETTE["card"],
            border_width=2,
            border_color=PALETTE["gold"] if self.fc_flipped else PALETTE["blue"],
            corner_radius=18,
        )
        card.grid(row=1, column=0, sticky="nsew", padx=60, pady=4)
        card.grid_columnconfigure(0, weight=1)
        card.grid_rowconfigure(1, weight=1)

        top_badges = ctk.CTkFrame(card, fg_color="transparent")
        top_badges.grid(row=0, column=0, sticky="ew", padx=24, pady=(18, 0))
        self._make_badge(top_badges, card_data["category"]).pack(side="left")
        self._make_badge(
            top_badges,
            "VERSO · RÉPONSE" if self.fc_flipped else "RECTO · QUESTION",
            PALETTE["gold_soft"] if self.fc_flipped else PALETTE["blue_soft"],
            PALETTE["gold"] if self.fc_flipped else PALETTE["blue"],
        ).pack(side="left", padx=8)
        self._make_badge(top_badges, status_label, status_colors[0], status_colors[1]).pack(side="right")

        content_box = ctk.CTkFrame(card, fg_color="transparent")
        content_box.grid(row=1, column=0, sticky="nsew", padx=36, pady=20)
        content_box.grid_columnconfigure(0, weight=1)
        content_box.grid_rowconfigure(0, weight=1)

        main_text = card_data["back"] if self.fc_flipped else card_data["front"]
        lbl = ctk.CTkLabel(
            content_box,
            text=main_text,
            font=self.f_serif_lg if not self.fc_flipped else ctk.CTkFont(size=18),
            text_color=PALETTE["text"],
            wraplength=660,
            justify="center",
        )
        lbl.grid(row=0, column=0)

        hint_text = "Auto-évaluez-vous ci-dessous (touches 1, 2, 3) ou Espace pour retourner" if self.fc_flipped else "Cliquez sur la carte ou appuyez sur Espace pour voir la réponse"
        ctk.CTkLabel(card, text=hint_text, font=self.f_small, text_color=PALETTE["muted"]).grid(row=2, column=0, pady=(0, 16))

        for w in (card, content_box, lbl):
            w.bind("<Button-1>", lambda _e: self._fc_flip())

        # Contrôles du bas
        bottom = ctk.CTkFrame(body, fg_color="transparent")
        bottom.grid(row=2, column=0, sticky="ew", padx=60, pady=(14, 0))
        bottom.grid_columnconfigure(1, weight=1)

        ctk.CTkButton(
            bottom,
            text="← Précédente",
            width=120,
            height=40,
            fg_color=PALETTE["card"],
            text_color=PALETTE["text"],
            border_width=1,
            border_color=PALETTE["border"],
            hover_color=PALETTE["card_alt"],
            command=lambda: self._fc_step(-1),
        ).grid(row=0, column=0)

        mid = ctk.CTkFrame(bottom, fg_color="transparent")
        mid.grid(row=0, column=1)
        if not self.fc_flipped:
            ctk.CTkButton(
                mid,
                text="Retourner la carte (Espace)",
                width=240,
                height=42,
                fg_color=PALETTE["blue"],
                hover_color=PALETTE["blue_hover"],
                command=self._fc_flip,
            ).pack()
        else:
            ctk.CTkButton(
                mid,
                text="1 · À revoir",
                width=125,
                height=42,
                fg_color=PALETTE["red"],
                hover_color="#963029",
                command=lambda: self._fc_rate("again"),
            ).pack(side="left", padx=5)
            ctk.CTkButton(
                mid,
                text="2 · Presque",
                width=125,
                height=42,
                fg_color=PALETTE["amber"],
                hover_color="#966412",
                text_color="#11151C",
                command=lambda: self._fc_rate("almost"),
            ).pack(side="left", padx=5)
            ctk.CTkButton(
                mid,
                text="3 · Maîtrisée",
                width=135,
                height=42,
                fg_color=PALETTE["emerald"],
                hover_color="#19614D",
                command=lambda: self._fc_rate("mastered"),
            ).pack(side="left", padx=5)

        ctk.CTkButton(
            bottom,
            text="Suivante →",
            width=120,
            height=40,
            fg_color=PALETTE["card"],
            text_color=PALETTE["text"],
            border_width=1,
            border_color=PALETTE["border"],
            hover_color=PALETTE["card_alt"],
            command=lambda: self._fc_step(1),
        ).grid(row=0, column=2)

    def _set_fc_cat(self, cat: str) -> None:
        self.fc_category = cat
        self._build_fc_deck()
        self.show_view("flashcards")

    def _fc_shuffle(self) -> None:
        self._build_fc_deck(shuffle=True)
        self.show_view("flashcards")

    def _fc_flip(self) -> None:
        self.fc_flipped = not self.fc_flipped
        self.show_view("flashcards")

    def _fc_step(self, delta: int) -> None:
        if not self.fc_deck:
            return
        self.fc_index = (self.fc_index + delta) % len(self.fc_deck)
        self.fc_flipped = False
        self.show_view("flashcards")

    def _fc_rate(self, status: str) -> None:
        if not self.fc_deck:
            return
        cid = self.fc_deck[self.fc_index]["id"]
        prev = self.progress["flashcards"].get(cid, {})
        self.progress["flashcards"][cid] = {
            "status": status,
            "reviews": int(prev.get("reviews", 0)) + 1,
            "last_seen": datetime.now().isoformat(timespec="seconds"),
        }
        save_progress(self.progress)
        if self.fc_category == "À revoir" and status == "mastered":
            self.fc_deck.pop(self.fc_index)
            if self.fc_deck:
                self.fc_index %= len(self.fc_deck)
        else:
            self.fc_index = (self.fc_index + 1) % len(self.fc_deck)
        self.fc_flipped = False
        self.show_view("flashcards")

    # ------------------------------------------------------------------
    # 7. Quiz QCM
    # ------------------------------------------------------------------
    def _render_quiz(self) -> None:
        if self.quiz_state == "setup":
            self._render_quiz_setup()
        elif self.quiz_state == "active":
            self._render_quiz_active()
        else:
            self._render_quiz_summary()

    def _render_quiz_setup(self) -> None:
        sf = self._make_scrollable()
        st = self._stats()

        ctk.CTkLabel(sf, text="Quiz QCM — Entraînement & Examen", font=self.f_h1).grid(row=0, column=0, sticky="w", pady=(0, 14))

        # Choix du mode
        modes_row = ctk.CTkFrame(sf, fg_color="transparent")
        modes_row.grid(row=1, column=0, sticky="ew", pady=(0, 14))
        modes_row.grid_columnconfigure((0, 1, 2), weight=1)

        modes = [
            ("Entraînement", "🎯 Entraînement libre", "Choisissez la partie, la difficulté et le nombre de questions."),
            ("Examen blanc", "🎓 Examen blanc (20 q.)", "20 questions variées issues de toutes les parties · 12 min."),
            ("Révision des erreurs", f"🔁 Mes erreurs ({len(st['wrong_ids'])})", "Rejouez uniquement les questions manquées précédemment."),
        ]
        for col, (mkey, mtitle, mdesc) in enumerate(modes):
            active = self.quiz_mode == mkey
            card = ctk.CTkFrame(
                modes_row,
                fg_color=PALETTE["blue_soft"] if active else PALETTE["card"],
                border_width=2 if active else 1,
                border_color=PALETTE["blue"] if active else PALETTE["border"],
                corner_radius=12,
            )
            card.grid(row=0, column=col, sticky="nsew", padx=(0 if col == 0 else 6, 0 if col == 2 else 6))
            ctk.CTkLabel(card, text=mtitle, font=self.f_h2, text_color=PALETTE["blue"] if active else PALETTE["text"]).pack(anchor="w", padx=16, pady=(14, 4))
            ctk.CTkLabel(card, text=mdesc, font=self.f_small, text_color=PALETTE["muted"], wraplength=240, justify="left", anchor="w").pack(anchor="w", padx=16, pady=(0, 12))
            ctk.CTkButton(
                card,
                text="Sélectionné ✓" if active else "Choisir",
                height=30,
                fg_color=PALETTE["blue"] if active else PALETTE["card_alt"],
                text_color="#FFFFFF" if active else PALETTE["text"],
                hover_color=PALETTE["blue_hover"] if active else PALETTE["border"],
                command=lambda k=mkey: self._set_quiz_mode(k),
            ).pack(anchor="w", padx=16, pady=(0, 14))

        # Options pour Entraînement libre
        if self.quiz_mode == "Entraînement":
            opt = ctk.CTkFrame(sf, fg_color=PALETTE["card"], border_width=1, border_color=PALETTE["border"], corner_radius=12)
            opt.grid(row=2, column=0, sticky="ew", pady=(0, 14))
            opt.grid_columnconfigure((0, 1, 2), weight=1)

            part_opts = ["Toutes"] + [p["label"] for p in self.content["parts"]]
            diff_opts = ["Toutes", "1 · Essentiel", "2 · Approfondi", "3 · Expert"]
            cnt_opts = ["10", "20", "30", "50", "Toutes"]

            for col, (lbl, vals, current, cb) in enumerate([
                ("Partie du roman", part_opts, self.quiz_part, self._set_quiz_part),
                ("Difficulté", diff_opts, self.quiz_diff, self._set_quiz_diff),
                ("Nombre de questions", cnt_opts, self.quiz_count, self._set_quiz_count),
            ]):
                ctk.CTkLabel(opt, text=lbl, font=self.f_small, text_color=PALETTE["muted"]).grid(row=0, column=col, sticky="w", padx=16, pady=(14, 4))
                m = ctk.CTkOptionMenu(
                    opt,
                    values=vals,
                    fg_color=PALETTE["card_alt"],
                    button_color=PALETTE["blue"],
                    text_color=PALETTE["text"],
                    command=cb,
                )
                m.set(current)
                m.grid(row=1, column=col, sticky="ew", padx=16, pady=(0, 16))

        pool = self._quiz_pool()
        go_card = ctk.CTkFrame(sf, fg_color=PALETTE["card"], border_width=1, border_color=PALETTE["border"], corner_radius=12)
        go_card.grid(row=3, column=0, sticky="ew")
        ctk.CTkLabel(
            go_card,
            text=f"{len(pool)} question(s) disponible(s) pour cette sélection.",
            font=self.f_body,
            text_color=PALETTE["text"],
        ).pack(side="left", padx=18, pady=18)
        ctk.CTkButton(
            go_card,
            text="▶  Démarrer le quiz",
            height=44,
            width=200,
            font=self.f_h3,
            fg_color=PALETTE["blue"],
            hover_color=PALETTE["blue_hover"],
            state="normal" if pool else "disabled",
            command=self._start_quiz_session,
        ).pack(side="right", padx=18, pady=14)

    def _set_quiz_mode(self, mode: str) -> None:
        self.quiz_mode = mode
        self.show_view("quiz")

    def _set_quiz_part(self, val: str) -> None:
        self.quiz_part = val
        self.show_view("quiz")

    def _set_quiz_diff(self, val: str) -> None:
        self.quiz_diff = val
        self.show_view("quiz")

    def _set_quiz_count(self, val: str) -> None:
        self.quiz_count = val
        self.show_view("quiz")

    def _quiz_pool(self) -> list[dict]:
        all_q = list(self.content["quiz"])
        if self.quiz_mode == "Examen blanc":
            return all_q
        if self.quiz_mode == "Révision des erreurs":
            wrong_ids = {qid for qid, v in self.progress["quiz"]["answered"].items() if not v.get("last_ok")}
            return [q for q in all_q if q["id"] in wrong_ids]
        out = []
        for q in all_q:
            if self.quiz_part != "Toutes" and self._part_label(q["part"]) != self.quiz_part:
                continue
            if self.quiz_diff != "Toutes" and q["difficulty"] != int(self.quiz_diff[0]):
                continue
            out.append(q)
        return out

    def _start_quiz_session(self) -> None:
        pool = self._quiz_pool()
        if not pool:
            messagebox.showinfo("Aucune question", "Aucune question disponible pour ce mode.")
            return
        random.shuffle(pool)
        if self.quiz_mode == "Examen blanc":
            self.quiz_questions = pool[: min(20, len(pool))]
            self.quiz_remaining_sec = 12 * 60
        elif self.quiz_mode == "Révision des erreurs":
            self.quiz_questions = pool
            self.quiz_remaining_sec = 0
        else:
            limit = len(pool) if self.quiz_count == "Toutes" else int(self.quiz_count)
            self.quiz_questions = pool[: min(limit, len(pool))]
            self.quiz_remaining_sec = 0

        self.quiz_idx = 0
        self.quiz_score = 0
        self.quiz_results = []
        self.quiz_answered_current = False
        self.quiz_state = "active"
        self.show_view("quiz")

    def _tick_timer(self) -> None:
        if self.current_view != "quiz" or self.quiz_state != "active" or self.quiz_remaining_sec <= 0:
            return
        self.quiz_remaining_sec -= 1
        if self.quiz_timer_label and self.quiz_timer_label.winfo_exists():
            m, s = divmod(self.quiz_remaining_sec, 60)
            self.quiz_timer_label.configure(text=f"⏱ {m:02d}:{s:02d}")
        if self.quiz_remaining_sec <= 0:
            self._finish_quiz()
        else:
            self.quiz_timer_id = self.after(1000, self._tick_timer)

    def _render_quiz_active(self) -> None:
        sf = self._make_scrollable()
        q = self.quiz_questions[self.quiz_idx]
        total = len(self.quiz_questions)

        # En-tête de progression
        hdr = ctk.CTkFrame(sf, fg_color="transparent")
        hdr.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        ctk.CTkLabel(hdr, text=f"{self.quiz_mode}  ·  Question {self.quiz_idx + 1} / {total}", font=self.f_h2).pack(side="left")

        ctk.CTkButton(
            hdr,
            text="Quitter",
            width=80,
            height=28,
            font=self.f_small,
            fg_color=PALETTE["card"],
            text_color=PALETTE["muted"],
            border_width=1,
            border_color=PALETTE["border"],
            command=self._quit_quiz,
        ).pack(side="right")

        ctk.CTkLabel(hdr, text=f"Score : {self.quiz_score}", font=self.f_h3, text_color=PALETTE["emerald"]).pack(side="right", padx=14)
        if self.quiz_mode == "Examen blanc":
            m, s = divmod(self.quiz_remaining_sec, 60)
            self.quiz_timer_label = ctk.CTkLabel(hdr, text=f"⏱ {m:02d}:{s:02d}", font=self.f_h3, text_color=PALETTE["gold"])
            self.quiz_timer_label.pack(side="right", padx=10)
            if self.quiz_timer_id is None and self.quiz_remaining_sec > 0:
                self.quiz_timer_id = self.after(1000, self._tick_timer)

        pbar = ctk.CTkProgressBar(sf, height=7, progress_color=PALETTE["blue"], fg_color=PALETTE["card_alt"])
        pbar.grid(row=1, column=0, sticky="ew", pady=(0, 14))
        pbar.set((self.quiz_idx + (1 if self.quiz_answered_current else 0)) / max(1, total))

        # Carte de question
        qcard = ctk.CTkFrame(sf, fg_color=PALETTE["card"], border_width=1, border_color=PALETTE["border"], corner_radius=14)
        qcard.grid(row=2, column=0, sticky="ew", pady=(0, 12))

        b_row = ctk.CTkFrame(qcard, fg_color="transparent")
        b_row.pack(fill="x", padx=22, pady=(16, 6))
        self._make_badge(b_row, self._part_label(q["part"])).pack(side="left")
        stars = "★" * q["difficulty"] + "☆" * (3 - q["difficulty"])
        self._make_badge(b_row, f"Difficulté {stars}", PALETTE["gold_soft"], PALETTE["gold"]).pack(side="left", padx=8)
        src_lbl = "Source : Roman" if q["source"] == "roman" else "Source : Dossier d'analyse"
        self._make_badge(b_row, src_lbl, PALETTE["card_alt"], PALETTE["muted"]).pack(side="right")

        ctk.CTkLabel(
            qcard,
            text=q["question"],
            font=self.f_serif_lg,
            text_color=PALETTE["text"],
            wraplength=820,
            justify="left",
            anchor="w",
        ).pack(anchor="w", padx=22, pady=(6, 20))

        # Boutons de choix
        letters = ["A", "B", "C", "D"]
        chosen_idx = self.quiz_results[-1]["chosen"] if self.quiz_answered_current else None
        for idx, choice in enumerate(q["choices"]):
            fg = PALETTE["card"]
            border = PALETTE["border"]
            tcol = PALETTE["text"]
            hover = PALETTE["card_alt"]

            if self.quiz_answered_current:
                if idx == q["answer"]:
                    fg = PALETTE["emerald_soft"]
                    border = PALETTE["emerald"]
                    tcol = PALETTE["emerald"]
                    hover = fg
                elif idx == chosen_idx:
                    fg = PALETTE["red_soft"]
                    border = PALETTE["red"]
                    tcol = PALETTE["red"]
                    hover = fg

            btn = ctk.CTkButton(
                sf,
                text=f"  {letters[idx]}.   {choice}",
                anchor="w",
                height=52,
                corner_radius=10,
                font=self.f_body,
                fg_color=fg,
                text_color=tcol,
                hover_color=hover,
                border_width=2 if (self.quiz_answered_current and (idx == q["answer"] or idx == chosen_idx)) else 1,
                border_color=border,
                command=(lambda i=idx: self._quiz_answer(i)) if not self.quiz_answered_current else None,
            )
            btn.grid(row=3 + idx, column=0, sticky="ew", pady=4)

        # Explication après réponse
        if self.quiz_answered_current:
            last = self.quiz_results[-1]
            ok = last["ok"]
            fb = ctk.CTkFrame(
                sf,
                fg_color=PALETTE["emerald_soft"] if ok else PALETTE["red_soft"],
                border_width=1,
                border_color=PALETTE["emerald"] if ok else PALETTE["red"],
                corner_radius=12,
            )
            fb.grid(row=8, column=0, sticky="ew", pady=(12, 10))
            ctk.CTkLabel(
                fb,
                text="✔ Bonne réponse !" if ok else f"✘ Réponse attendue : {q['choices'][q['answer']]}",
                font=self.f_h3,
                text_color=PALETTE["emerald"] if ok else PALETTE["red"],
                anchor="w",
            ).pack(anchor="w", padx=18, pady=(12, 4))
            ctk.CTkLabel(
                fb,
                text=q["explanation"],
                font=self.f_body,
                text_color=PALETTE["text"],
                wraplength=820,
                justify="left",
                anchor="w",
            ).pack(anchor="w", padx=18, pady=(0, 12))

            nxt_txt = "Voir le bilan →" if self.quiz_idx + 1 >= total else "Question suivante (Espace) →"
            ctk.CTkButton(
                sf,
                text=nxt_txt,
                height=44,
                font=self.f_h3,
                fg_color=PALETTE["blue"],
                hover_color=PALETTE["blue_hover"],
                command=self._quiz_next,
            ).grid(row=9, column=0, sticky="e", pady=(4, 10))

    def _quiz_answer(self, chosen: int) -> None:
        if self.quiz_answered_current:
            return
        q = self.quiz_questions[self.quiz_idx]
        ok = chosen == q["answer"]
        if ok:
            self.quiz_score += 1
        self.quiz_answered_current = True
        self.quiz_results.append({"q": q, "chosen": chosen, "ok": ok})

        ans_map = self.progress["quiz"]["answered"]
        rec = ans_map.get(q["id"], {"correct": 0, "wrong": 0, "last_ok": False})
        if ok:
            rec["correct"] = int(rec.get("correct", 0)) + 1
        else:
            rec["wrong"] = int(rec.get("wrong", 0)) + 1
        rec["last_ok"] = ok
        ans_map[q["id"]] = rec
        save_progress(self.progress)
        self.show_view("quiz")

    def _quiz_next(self) -> None:
        if self.quiz_idx + 1 >= len(self.quiz_questions):
            self._finish_quiz()
        else:
            self.quiz_idx += 1
            self.quiz_answered_current = False
            self.show_view("quiz")

    def _finish_quiz(self) -> None:
        self._cancel_timer()
        total = len(self.quiz_questions)
        pct = round(100 * self.quiz_score / max(1, total))
        self.progress["quiz"]["attempts"] = int(self.progress["quiz"].get("attempts", 0)) + 1
        if pct > self.progress["quiz"].get("best_percent", 0):
            self.progress["quiz"]["best_percent"] = pct
        self.progress["quiz"]["history"].append({
            "date": datetime.now().isoformat(timespec="seconds"),
            "mode": self.quiz_mode,
            "score": self.quiz_score,
            "total": total,
            "percent": pct,
        })
        self.progress["quiz"]["history"] = self.progress["quiz"]["history"][-30:]
        save_progress(self.progress)
        self.quiz_state = "summary"
        self.show_view("quiz")

    def _quit_quiz(self) -> None:
        self._cancel_timer()
        self.quiz_state = "setup"
        self.show_view("quiz")

    def _render_quiz_summary(self) -> None:
        sf = self._make_scrollable()
        total = len(self.quiz_questions)
        pct = round(100 * self.quiz_score / max(1, total))
        color = PALETTE["emerald"] if pct >= 80 else (PALETTE["gold"] if pct >= 50 else PALETTE["red"])

        hero = ctk.CTkFrame(sf, fg_color=PALETTE["card"], border_width=1, border_color=PALETTE["border"], corner_radius=14)
        hero.grid(row=0, column=0, sticky="ew", pady=(0, 14))
        ctk.CTkLabel(hero, text=f"Bilan — {self.quiz_mode}", font=self.f_h2, text_color=PALETTE["muted"]).pack(pady=(18, 4))
        ctk.CTkLabel(hero, text=f"{self.quiz_score} / {total}  ({pct} %)", font=ctk.CTkFont(family=SERIF_FAMILY, size=34, weight="bold"), text_color=color).pack()
        msg = (
            "Excellente maîtrise du texte et de l'analyse !"
            if pct >= 85
            else ("Bon niveau, quelques détails à consolider." if pct >= 60 else "Relisez les fiches résumés et rejouez vos erreurs !")
        )
        ctk.CTkLabel(hero, text=msg, font=self.f_body, text_color=PALETTE["text"]).pack(pady=(6, 16))

        btns = ctk.CTkFrame(hero, fg_color="transparent")
        btns.pack(pady=(0, 18))
        ctk.CTkButton(
            btns,
            text="Nouveau quiz",
            height=38,
            fg_color=PALETTE["blue"],
            hover_color=PALETTE["blue_hover"],
            command=self._quit_quiz,
        ).pack(side="left", padx=6)
        wrong_in_session = [r for r in self.quiz_results if not r["ok"]]
        if wrong_in_session:
            ctk.CTkButton(
                btns,
                text=f"Rejouer les {len(wrong_in_session)} erreur(s)",
                height=38,
                fg_color=PALETTE["red"],
                hover_color="#963029",
                command=self._replay_session_errors,
            ).pack(side="left", padx=6)

        if wrong_in_session:
            ctk.CTkLabel(sf, text="Questions à revoir", font=self.f_h2).grid(row=1, column=0, sticky="w", pady=(6, 8))
            for i, res in enumerate(wrong_in_session, start=2):
                q = res["q"]
                c = ctk.CTkFrame(sf, fg_color=PALETTE["card"], border_width=1, border_color=PALETTE["red"], corner_radius=10)
                c.grid(row=i, column=0, sticky="ew", pady=4)
                ctk.CTkLabel(c, text=q["question"], font=self.f_h3, wraplength=820, justify="left", anchor="w").pack(anchor="w", padx=16, pady=(12, 4))
                ctk.CTkLabel(
                    c,
                    text=f"Votre réponse : {q['choices'][res['chosen']]}   ·   Bonne réponse : {q['choices'][q['answer']]}",
                    font=self.f_small,
                    text_color=PALETTE["red"],
                    wraplength=820,
                    justify="left",
                    anchor="w",
                ).pack(anchor="w", padx=16)
                ctk.CTkLabel(
                    c,
                    text=q["explanation"],
                    font=self.f_small,
                    text_color=PALETTE["muted"],
                    wraplength=820,
                    justify="left",
                    anchor="w",
                ).pack(anchor="w", padx=16, pady=(4, 12))

    def _replay_session_errors(self) -> None:
        self.quiz_questions = [r["q"] for r in self.quiz_results if not r["ok"]]
        self.quiz_mode = "Reprise des erreurs"
        self.quiz_idx = 0
        self.quiz_score = 0
        self.quiz_results = []
        self.quiz_answered_current = False
        self.quiz_remaining_sec = 0
        self.quiz_state = "active"
        self.show_view("quiz")

    # ------------------------------------------------------------------
    # 8. Recherche globale
    # ------------------------------------------------------------------
    def _run_global_search(self) -> None:
        if not self.global_search_var.get().strip():
            return
        self.show_view("search")

    def _render_search(self) -> None:
        sf = self._make_scrollable()
        term = self.global_search_var.get().strip()
        q = term.lower()
        ctk.CTkLabel(sf, text=f"Résultats de recherche pour « {term} »", font=self.f_h1).grid(row=0, column=0, sticky="w", pady=(0, 12))

        row_idx = 1
        found = 0

        # Leçons de cours
        for l in self.content.get("lessons", []):
            hay = l["title"] + " " + l["subtitle"] + " " + " ".join(
                (b.get("heading", "") + " " + b.get("body", "") + " " + b.get("text", ""))
                for b in l.get("blocks", [])
            )
            if q in hay.lower():
                found += 1
                c = ctk.CTkFrame(sf, fg_color=PALETTE["card"], border_width=1, border_color=PALETTE["border"], corner_radius=10)
                c.grid(row=row_idx, column=0, sticky="ew", pady=4)
                row_idx += 1
                self._make_badge(c, f"Cours · Leçon {l['order']}", PALETTE["blue_soft"], PALETTE["blue"]).pack(side="left", padx=12, pady=10)
                ctk.CTkLabel(c, text=l["title"], font=self.f_h3).pack(side="left", padx=4)
                ctk.CTkButton(
                    c,
                    text="Ouvrir →",
                    width=90,
                    height=28,
                    fg_color=PALETTE["blue"],
                    command=lambda lid=l["id"]: self._open_lesson(lid),
                ).pack(side="right", padx=12, pady=8)

        # Fiches
        m_fiches = [
            f for f in self.content["fiches"]
            if q in (f["title"] + " " + " ".join(s["heading"] + " " + s["text"] for s in f["sections"])).lower()
        ]
        for f in m_fiches:
            found += 1
            c = ctk.CTkFrame(sf, fg_color=PALETTE["card"], border_width=1, border_color=PALETTE["border"], corner_radius=10)
            c.grid(row=row_idx, column=0, sticky="ew", pady=4)
            row_idx += 1
            self._make_badge(c, f"Fiche · {f['category']}", PALETTE["gold_soft"], PALETTE["gold"]).pack(side="left", padx=12, pady=10)
            ctk.CTkLabel(c, text=f["title"], font=self.f_h3).pack(side="left", padx=4)
            ctk.CTkButton(
                c,
                text="Ouvrir →",
                width=90,
                height=28,
                fg_color=PALETTE["blue"],
                command=lambda fid=f["id"]: self._jump_fiche(fid),
            ).pack(side="right", padx=12, pady=8)

        # Personnages
        for ch in self.content["characters"]:
            if q in (ch["name"] + " " + ch["role"] + " " + ch["description"] + " " + ch["trajectory"]).lower():
                found += 1
                c = ctk.CTkFrame(sf, fg_color=PALETTE["card"], border_width=1, border_color=PALETTE["border"], corner_radius=10)
                c.grid(row=row_idx, column=0, sticky="ew", pady=4)
                row_idx += 1
                self._make_badge(c, "Personnage").pack(side="left", padx=12, pady=10)
                ctk.CTkLabel(c, text=f"{ch['name']} — {ch['role']}", font=self.f_body, wraplength=600, justify="left").pack(side="left", padx=4)

        # Citations
        for qt in self.content["quotes"]:
            if q in (qt["text"] + " " + qt["speaker"] + " " + qt["context"] + " " + qt["theme"]).lower():
                found += 1
                c = ctk.CTkFrame(sf, fg_color=PALETTE["card"], border_width=1, border_color=PALETTE["border"], corner_radius=10)
                c.grid(row=row_idx, column=0, sticky="ew", pady=4)
                row_idx += 1
                self._make_badge(c, f"Citation · {self._part_label(qt['part'])}", PALETTE["gold_soft"], PALETTE["gold"]).pack(anchor="w", padx=12, pady=(10, 2))
                ctk.CTkLabel(c, text=f"« {qt['text']} » — {qt['speaker']}", font=self.f_serif_quote, wraplength=800, justify="left").pack(anchor="w", padx=12, pady=(0, 10))

        # Frise
        for ev in self.content["timeline"]:
            if q in (ev["title"] + " " + ev["description"] + " " + ev["period"]).lower():
                found += 1
                c = ctk.CTkFrame(sf, fg_color=PALETTE["card"], border_width=1, border_color=PALETTE["border"], corner_radius=10)
                c.grid(row=row_idx, column=0, sticky="ew", pady=4)
                row_idx += 1
                self._make_badge(c, f"Frise #{ev['order']:02d}", PALETTE["emerald_soft"], PALETTE["emerald"]).pack(side="left", padx=12, pady=10)
                ctk.CTkLabel(c, text=f"{ev['title']} — {ev['description']}", font=self.f_body, wraplength=660, justify="left").pack(side="left", padx=4, pady=8)

        # Flashcards
        for fc in self.content["flashcards"]:
            if q in (fc["front"] + " " + fc["back"] + " " + fc["category"]).lower():
                found += 1
                c = ctk.CTkFrame(sf, fg_color=PALETTE["card"], border_width=1, border_color=PALETTE["border"], corner_radius=10)
                c.grid(row=row_idx, column=0, sticky="ew", pady=4)
                row_idx += 1
                self._make_badge(c, f"Flashcard · {fc['category']}").pack(anchor="w", padx=12, pady=(10, 2))
                ctk.CTkLabel(c, text=f"{fc['front']}  →  {fc['back']}", font=self.f_body, wraplength=800, justify="left").pack(anchor="w", padx=12, pady=(0, 10))

        if found == 0:
            ctk.CTkLabel(sf, text="Aucun résultat trouvé.", font=self.f_body, text_color=PALETTE["muted"]).grid(row=1, column=0, pady=30)

    def _jump_fiche(self, fid: str) -> None:
        self.fiche_cat = "Toutes"
        self.fiche_query = ""
        self.selected_fiche_id = fid
        self.show_view("fiches")


def main() -> int:
    try:
        app = MadelaineApp()
    except FileNotFoundError as exc:
        print(f"Erreur : {exc}", file=sys.stderr)
        return 1
    app.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
