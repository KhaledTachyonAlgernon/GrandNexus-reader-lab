"""Offline source checker. Both editors and the one-step hypothetical stay local."""
import re
import tkinter as tk
from tkinter import ttk

from audit_translation import inspect
from audit_proof import audit
from proof_inspector import (NAVY, TEXT, MUTED, TEAL, RED, AMBER, BG, WHITE, NAMES,
                             btn, card, lab, describe, ids)

PAIR = "calm.\ncalm => eligible.\ncalm => trained.\n? eligible."
SHORT = "calm.\ncalm => eligible.\n? eligible."
EXAMPLES = [
    ("01    Catégorie décisive",
     "Mira is calm.\nEvery pilot who is calm is eligible.\nEveryone who is calm is trained.", PAIR),
    ("02    Mêmes mots, autre portée",
     "Mira is calm.\nEvery pilot who is calm is trained.\nEveryone who is calm is eligible.", PAIR),
    ("03    Deuxième preuve intacte",
     "Mira is calm.\nEvery calm pilot is eligible.\nMira is licensed.\nAll licensed people are eligible.\n"
     "Mira is a person.",
     "calm.\ncalm => eligible.\nlicensed.\nlicensed & person => eligible.\nperson.\n? eligible."),
    ("04    Condition déjà établie",
     "Mira is calm.\nMira is a pilot.\nEvery calm pilot is eligible.",
     "calm.\npilot.\ncalm => eligible.\n? eligible."),
    ("05    Phrase entière absente",
     "Mira is calm.\nIf Mira is calm, she is eligible.\nMira is not eligible.", SHORT),
    ("06    Condition négative",
     "Mira is calm.\nIf Mira is calm and not ill, then Mira is eligible.", SHORT),
    ("07    Traduction fidèle",
     "Mira is a calm pilot.\nEvery calm pilot is eligible.",
     "calm.\npilot.\npilot & calm => eligible.\n? eligible."),
    ("08    Portée ambiguë",
     "Mira is calm.\nOnly calm pilots are eligible.", SHORT),
    ("09    Un non trop rapide",
     "Mira is calm.\nNo calm pilot is eligible.", "calm.\ncalm => not eligible.\n? eligible."),
]
KIND = {"missing_condition": "Condition absente", "missing_rule": "Règle absente",
        "missing_fact": "Fait absent", "extra_translation": "Ajout dans la traduction"}
TITLES = {"fragile": ("La conclusion change", RED),
          "stable": ("La conclusion tient", TEAL),
          "review": ("Lecture à vérifier", AMBER),
          "invalid_proof": ("Preuve initiale non validée", RED)}


def simulate(result, positive):
    """No mutation of the dossier. Check both polarities separately."""
    literal = result["question"]["assumption"]
    if not positive:
        literal = literal[4:] if literal.startswith("not ") else "not " + literal
    augmented = literal + ".\n" + result["source_program"]
    r = audit(dict(program=augmented, claim="unknown", used=[]))
    return literal, r["full"]


def restate(source, program, sentence, replacement):
    """What-if only. Keep the original conclusion under review."""
    parts = list(re.finditer(r"[^.]*\.", source))
    replacement = replacement.strip()
    if not (1 <= sentence <= len(parts) and re.fullmatch(r"[^.]+\.", replacement)):
        return None
    part = parts[sentence - 1]
    proposal = source[:part.start()] + " " + replacement + source[part.end():]
    return inspect(dict(source=proposal, program=program))["after"]


def editor(parent, font, height):
    box = tk.Frame(parent, bg="#f1f6f5", padx=10, pady=8)
    box.pack(fill="both", expand=True, pady=(7, 12))
    widget = tk.Text(box, font=font, height=height, width=1, bg=box["bg"], fg=TEXT,
                     wrap="word", bd=0, spacing3=3, undo=True, highlightthickness=0)
    scroll = ttk.Scrollbar(box, command=widget.yview)
    scroll.pack(side="right", fill="y")
    widget.configure(yscrollcommand=scroll.set)
    widget.pack(fill="both", expand=True)
    widget.tag_configure("gap", background="#ffe4ac", foreground="#5c3800")
    return widget


class SourceInspector:
    def __init__(self, root):
        self.root = root
        root.title("GrandNexus   •   Du texte à la preuve")
        root.geometry("1120x760")
        root.minsize(1000, 695)
        root.config(bg=BG)
        bar = tk.Frame(root, bg=NAVY, padx=22, pady=13)
        bar.pack(fill="x")
        lab(bar, "GrandNexus   /   Du texte à la preuve", 16, True, WHITE).pack(side="left")
        lab(bar, "ANGLAIS CONTRÔLÉ    •    HORS LIGNE", 10, True, "#9cdcca").pack(side="right")
        row = tk.Frame(root, bg=BG)
        row.pack(fill="x", padx=22, pady=12)
        self.example = ttk.Combobox(row, state="readonly", values=[x[0] for x in EXAMPLES],
                                    width=31, font=("Segoe UI", 11))
        self.example.pack(side="left", ipady=3)
        self.example.current(0)
        self.example.bind("<<ComboboxSelected>>", self.load)
        self.swap = btn(row, "Voir le texte 02", self.switch)
        self.swap.pack(side="left", padx=8)
        btn(row, "Réinitialiser", self.load).pack(side="left")
        self.copy_btn = btn(row, "Copier le résultat", self.copy)
        self.copy_btn.pack(side="right")
        lab(root, "Un individu   ·   Un mot anglais par prédicat NX   ·   12 atomes maximum   ·   "
            "La question NX est supposée exacte. Une hypothèse ne modifie jamais le texte.",
            10, fg=MUTED).pack(side="bottom", padx=22, pady=12, fill="x")
        area = tk.Frame(root, bg=BG)
        area.pack(fill="both", expand=True, padx=22)
        left, right = card(area), card(area)
        left.place(x=0, y=0, relwidth=.45, relheight=1)
        right.place(relx=.465, y=0, relwidth=.535, relheight=1)
        lab(left, "01    TEXTE ORIGINAL", 10, True, TEAL).pack(fill="x")
        self.source = editor(left, ("Segoe UI", 12), 5)
        lab(left, "02    TRADUCTION NX ET QUESTION", 10, True, TEAL).pack(fill="x")
        self.program = editor(left, ("Consolas", 12), 5)
        lab(left, "Le moteur propose sa réponse et ses citations. "
            "L’auditeur vérifie la preuve, puis relit le texte séparément.",
            10, fg=MUTED, wraplength=390).pack(fill="x", pady=(1, 10))
        btn(left, "Comparer le texte et la preuve", self.run, True).pack(fill="x")
        lab(right, "03    CONTRÔLE DE LA CONCLUSION", 10, True, TEAL).pack(fill="x")
        self.title = lab(right, "", 18, True)
        self.title.pack(fill="x", pady=(6, 8))
        summary = tk.Frame(right, bg="#edf4f2", padx=12, pady=8)
        summary.pack(fill="x", pady=(0, 8))
        self.verdict = lab(summary, "", 11, True)
        self.verdict.pack(fill="x")
        self.ask = tk.Frame(right, bg="#edf4f2", padx=12, pady=9)
        self.prompt = lab(self.ask, "", 11, True, wraplength=450)
        self.prompt.pack(fill="x", pady=(0, 7))
        actions = tk.Frame(self.ask, bg=self.ask["bg"])
        actions.pack(fill="x")
        btn(actions, "Supposer vrai", lambda: self.try_it(True), True).pack(side="left")
        btn(actions, "Supposer faux", lambda: self.try_it(False)).pack(side="left", padx=6)
        btn(actions, "Effacer", lambda: self.try_it(None)).pack(side="right")
        self.simulation = lab(self.ask, "", 10, True, TEAL, wraplength=448)
        self.simulation.pack(fill="x", pady=(7, 0))
        self.rewrite = tk.Frame(right, bg="#edf4f2", padx=12, pady=9)
        lab(self.rewrite, "Simuler une reformulation de la phrase surlignée", 11, True,
            wraplength=420).pack(fill="x")
        lab(self.rewrite, "Écris une seule phrase en anglais contrôlé, avec le point final.",
            10, fg=MUTED, wraplength=420).pack(fill="x", pady=(3, 5))
        entry = tk.Frame(self.rewrite, bg=self.rewrite["bg"])
        entry.pack(fill="x")
        self.proposal = tk.StringVar()
        tk.Entry(entry, textvariable=self.proposal, font=("Segoe UI", 11), width=15,
                 relief="solid", bd=1).pack(side="left", fill="x", expand=True, ipady=5, padx=(0, 7))
        btn(entry, "Simuler", self.reconsider, True).pack(side="right")
        self.possible = lab(self.rewrite, "", 10, True, TEAL, wraplength=430)
        self.possible.pack(fill="x", pady=(6, 0))
        self.proposal.trace_add("write", lambda *_: self.possible.configure(
            text="Le texte original reste à vérifier."))
        self.details = tk.Frame(right, bg=WHITE)
        self.details.pack(fill="both", expand=True)
        self.out = tk.Text(self.details, wrap="word", bd=0, highlightthickness=0, bg=WHITE, fg=TEXT,
                           font=("Segoe UI", 11), width=1, spacing3=4, height=4)
        self.out.tag_configure("section", foreground=TEAL, font=("Segoe UI", 11, "bold"), spacing1=6)
        self.out.tag_configure("code", font=("Consolas", 11), foreground=NAVY)
        sb = ttk.Scrollbar(self.details, command=self.out.yview)
        sb.pack(side="right", fill="y")
        self.out.configure(yscrollcommand=sb.set)
        self.out.pack(fill="both", expand=True)
        self.previous = None
        for widget in (self.source, self.program):
            widget.bind("<<Modified>>", self.changed)
        root.bind("<Control-Return>", lambda e: self.run())
        self.load()

    def inputs(self):
        return tuple(w.get("1.0", "end-1c") for w in (self.source, self.program))

    def load(self, *_):
        for widget, value in zip((self.source, self.program), EXAMPLES[self.example.current()][1:]):
            widget.delete("1.0", "end")
            widget.insert("1.0", value)
            widget.edit_reset()
        self.run()

    def switch(self):
        self.example.current(1 - self.example.current())
        self.load()

    def clear(self):
        self.ask.pack_forget()
        self.rewrite.pack_forget()
        self.proposal.set("")
        self.source.tag_remove("gap", "1.0", "end")
        self.out.configure(state="normal")
        self.out.delete("1.0", "end")

    def changed(self, event):
        if not event.widget.edit_modified():
            return
        event.widget.edit_modified(False)
        if self.previous != self.inputs():
            self.previous = None
            self.clear()
            self.title.configure(text="Texte ou traduction modifiés", fg=AMBER)
            self.verdict.configure(text="Relance la comparaison.")
            self.copy_btn.configure(state="disabled")
            self.swap.configure(state="disabled")
            self.out.configure(state="disabled")

    def reconsider(self):
        if self.previous != self.inputs():
            return
        verdict = restate(*self.previous, self.result["unread_sentence"], self.proposal.get())
        self.possible.configure(text="Sous cette hypothèse    →    " + NAMES.get(verdict, "À vérifier") +
                                ". La source originale reste à vérifier.")

    def try_it(self, value):
        if value is None:
            self.simulation.configure(text="Simulation uniquement. Aucune hypothèse ajoutée.")
        else:
            literal, outcome = simulate(self.result, value)
            self.simulation.configure(text=f"En supposant « {literal} »    →    {NAMES.get(outcome, 'À vérifier')}")

    def run(self):
        source, program = self.previous = self.inputs()
        i = self.example.current()
        self.swap.configure(text="Voir le texte 01" if i == 1 else "Voir le texte 02",
                            state="normal" if i in (0, 1) and self.previous == EXAMPLES[i][1:] else "disabled")
        self.copy_btn.configure(state="normal")
        self.clear()
        r = self.result = inspect(dict(source=source, program=program))
        title, color = TITLES[r["status"]]
        self.title.configure(text=title, fg=color)
        self.verdict.configure(text="Preuve NX    " + NAMES.get(r["before"], "—") +
                               "          →          Relecture    " + NAMES.get(r["after"], "—"))
        self.render(r)
        self.out.configure(state="disabled")

    def render(self, r):
        def put(s, tag=""):
            self.out.insert("end", s + "\n", tag)

        if r["after"] is None:
            if r["status"] == "invalid_proof":
                self.verdict.configure(text="La comparaison avec le texte est suspendue.")
                put("Vérifie la syntaxe, les sources et la justification du moteur.")
            elif r.get("unread_sentence"):
                put(f"Phrase {r['unread_sentence']} hors de la grammaire contrôlée.", "section")
                put("Vérifie la portée, la négation et l’identité de la personne avant de reformuler.")
                text = self.previous[0]
                parts = list(re.finditer(r"[^.]*\.", text))
                n = r["unread_sentence"]
                if 1 <= n <= len(parts):
                    m = parts[n - 1]
                    a = m.end() - len(m.group().strip())
                    self.source.tag_add("gap", f"1.0 + {a} chars", f"1.0 + {m.end()} chars")
                    self.source.see(f"1.0 + {a} chars")
                    put(m.group().strip(), "code")
                    self.rewrite.pack(side="bottom", fill="x", before=self.details, pady=(9, 0))
            elif r.get("reason") == "unaligned_vocabulary":
                put("Certains prédicats NX sont absents du texte. Vérifie les noms et les synonymes.")
            else:
                put("Lecture incomplète. Vérifie les limites du fragment.")
            put("Détail    " + r["reason"], "code")
            return
        put("Preuve initiale vérifiée    " + ids(r["support"]) + "      ·      s = NX, t = texte")
        if not r["gaps"]:
            put("Les faits et les règles coïncident dans le fragment lu.", "section")
        for g in r["gaps"]:
            if g["quote"]:
                a = g["start"]
                self.source.tag_add("gap", f"1.0 + {a} chars", f"1.0 + {a + len(g['quote'])} chars")
            suffix = "    ·    " + ids(g["missing"]) if g["missing"] else ""
            put(KIND[g["kind"]] + suffix, "section")
            if g["translation"]:
                put(g["nx_id"] + "    " + g["translation"], "code")
            if g["reading"]:
                put(g["source_id"] + "    " + g["reading"], "code")
        if r["witness"] is not None:
            put("Un cas possible qui contredit la réponse", "section")
            put(describe(r["witness"]), "code")
            put("Ce cas est compatible avec le texte. Il ne décrit pas un fait établi.")
        if r["source_support"]:
            put("Phrases suffisantes après relecture    " + ids(r["source_support"]), "section")
        if r["status"] == "stable" and r["gaps"]:
            put("La réponse résiste à la relecture. La traduction comporte tout de même un écart.")
        if r["question"]:
            who = (r.get("person") or "").capitalize() or "l’individu"
            assumption = r["question"]["assumption"]
            self.prompt.configure(text=f"Le texte confirme-t-il « {assumption} » pour {who} ?")
            self.try_it(None)
            self.ask.pack(side="bottom", fill="x", before=self.details, pady=(9, 0))
        if not r["gaps"] or len(r["gaps"]) > 1:
            put("Lecture du texte en NX", "section")
            put(r["source_program"], "code")

    def copy(self):
        self.root.clipboard_clear()
        self.root.clipboard_append(self.title["text"] + "\n" + self.verdict["text"] + "\n" +
                                   self.out.get("1.0", "end-1c"))


if __name__ == "__main__":
    window = tk.Tk()
    SourceInspector(window)
    window.mainloop()
