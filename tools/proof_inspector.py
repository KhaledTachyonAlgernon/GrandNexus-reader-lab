"""GrandNexus · interactive proof inspector for the strict NX fragment."""
import re
import json
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from audit_proof import audit, make_packet, statements

NAVY, TEXT, MUTED = "#122e3e", "#173644", "#445f6c"
TEAL, AMBER, RED = "#006c5f", "#975008", "#ad3428"
BG, WHITE, LINE = "#f0f5f4", "#ffffff", "#d0dfdc"
NAMES = {"yes": "Oui", "no": "Non", "contradictory": "Contradiction",
         "unknown": "Indéterminé"}
STATES = {
    "verified": ("Justification vérifiée", TEAL),
    "wrong": ("Verdict à corriger", RED),
    "insufficient": ("Citations insuffisantes", AMBER),
    "unsupported": ("Dossier hors périmètre", RED),
}
EXAMPLES = [
    ("01    Deux chemins",
     "bleu | vert.\nbleu => admis.\nvert => admis.\n? admis.", None, ""),
    ("02    Deux preuves indépendantes",
     "badge.\ninvitation.\nbadge => admis.\ninvitation => admis.\n? admis.", "yes", "s1 s3"),
    ("03    Question composée",
     "bus | train.\nbus => trajet.\ntrain => trajet.\nbillet.\n? trajet & billet.", None, ""),
    ("04    Réponse erronée",
     "archive.\narchive => not actif.\n? actif.", "yes", "s1"),
    ("05    Deux possibilités",
     "train | bus.\ntrain => rapide.\n? rapide.", None, ""),
    ("06    Conflit oublié",
     "petit | grand.\nnot petit.\nnot grand.\nvisible.\n? visible.", "yes", "s4"),
    ("07    Condition alternative",
     "ouvert.\nouvert => rouge | jaune.\nrouge => visible.\njaune => visible.\n? visible.",
     "yes", "s1 s2 s3"),
    ("08    Preuve plus courte",
     "a.\na => b.\nb => c.\nannexe.\n? c.", "yes", "s1 s2 s3 s4"),
    ("09    Conflit indirect",
     "not a => b | c.\nnot b.\nnot c.\na => e.\na => not e.\n? d.", None, ""),
    ("10    Ligne non lue",
     "a => b.\n```not b.\na.\n? b.", None, ""),
]


def lab(parent, text, size=11, bold=False, fg=TEXT, **kw):
    return tk.Label(parent, text=text, font=("Segoe UI", size, "bold" if bold else "normal"),
                    fg=fg, bg=parent["bg"], anchor="w", justify="left", **kw)


def btn(parent, text, fn, main=False):
    return tk.Button(parent, text=text, command=fn, relief="flat", borderwidth=0,
                     cursor="hand2", font=("Segoe UI", 10, "bold"), padx=12, pady=8,
                     fg=WHITE if main else NAVY, bg=TEAL if main else "#e2eeea",
                     activebackground="#ccdfdb", activeforeground=NAVY)


def card(parent):
    return tk.Frame(parent, bg=WHITE, padx=21, pady=17, highlightthickness=1,
                    highlightbackground=LINE)


def describe(world):
    return "    ·    ".join(f"{key} = {'vrai' if v else 'faux'}"
                           for key, v in sorted(world.items()))


def ids(seq):
    return ", ".join(seq) if seq else "aucune"


class Inspector:
    def __init__(self, root):
        self.root = root
        root.title("GrandNexus   •   Auditeur de preuves")
        root.geometry("1080x738")
        root.minsize(980, 710)
        root.config(bg=BG)
        bar = tk.Frame(root, bg=NAVY, padx=22, pady=13)
        bar.pack(fill="x")
        lab(bar, "GrandNexus   /   Auditeur de preuves", 16, True, WHITE).pack(side="left")
        lab(bar, "HORS LIGNE    •    NX", 10, True, "#9cdcca").pack(side="right")
        row = tk.Frame(root, bg=BG)
        row.pack(fill="x", padx=22, pady=12)
        self.example = ttk.Combobox(row, state="readonly", values=[x[0] for x in EXAMPLES],
                                    width=31, font=("Segoe UI", 11))
        self.example.pack(side="left", ipady=3)
        self.example.current(0)
        self.example.bind("<<ComboboxSelected>>", self.load)
        btn(row, "Réinitialiser", self.load).pack(side="left", padx=10)
        btn(row, "Ouvrir une preuve", self.load_file).pack(side="right")
        self.save_btn = btn(row, "Exporter la preuve", self.export, True)
        self.save_btn.pack(side="right", padx=8)
        btn(row, "Comparer au texte", self.compare).pack(side="right")
        lab(root, "Logique classique   ·   12 atomes maximum   ·   & = et    | = ou    not = non    => = implique    ? = question", 10, fg=MUTED).pack(
                      side="bottom", padx=22, pady=12, fill="x")
        area = tk.Frame(root, bg=BG)
        area.pack(fill="both", expand=True, padx=22)
        left, right = card(area), card(area)
        left.place(x=0, y=0, relwidth=.45, relheight=1)
        right.place(relx=.465, y=0, relwidth=.535, relheight=1)
        lab(left, "01    DOSSIER LOGIQUE", 10, True, TEAL).pack(fill="x")
        lab(left, "Une prémisse par ligne, puis la question.", 10, fg=MUTED).pack(fill="x", pady=(5, 9))
        box = tk.Frame(left, bg="#f4f8f7", padx=10, pady=10)
        box.pack(fill="both", expand=True)
        self.input = tk.Text(box, width=1, height=4, font=("Consolas", 12),
                             bg=box["bg"], fg=TEXT, wrap="word", bd=0, highlightthickness=0,
                             spacing3=3, undo=True)
        self.input.tag_configure("removed", overstrike=True, foreground=RED, background="#fbe9e5")
        scroll = ttk.Scrollbar(box, command=self.input.yview)
        scroll.pack(side="right", fill="y")
        self.input.config(yscrollcommand=scroll.set)
        self.input.pack(expand=True, fill="both")
        lab(left, "Retirer une source sans la nier", 10, True).pack(fill="x", pady=(9, 3))
        strip = tk.Frame(left, bg=WHITE)
        strip.pack(fill="x")
        self.omitted = tk.Entry(strip, width=12, font=("Consolas", 11), relief="solid", bd=1)
        self.omitted.pack(side="left", fill="x", expand=True, ipady=5, padx=(0, 5))

        self.step = btn(strip, "Retirer s1", self.drop)
        self.step.pack(side="left", padx=3)
        btn(strip, "Restaurer", self.restore).pack(side="left")
        lab(left, "Verdict à vérifier", 10, True).pack(fill="x", pady=(9, 4))
        self.choice = ttk.Combobox(left, state="readonly", font=("Segoe UI", 11),
                                   values=["Automatique · verdict du moteur", *NAMES.values()])
        self.choice.pack(fill="x", ipady=3)
        lab(left, "Citations  ·  s1, s2, s3… dans l’ordre du texte", 10, True).pack(fill="x", pady=(9, 4))
        self.refs = tk.Entry(left, font=("Consolas", 12), relief="solid", bd=1)
        self.refs.pack(fill="x", ipady=5)
        lab(left, "Champ vide en mode automatique pour tester le moteur.", 9, fg=MUTED,
            wraplength=355).pack(fill="x", pady=(5, 7))
        btn(left, "Vérifier la justification", self.run, True).pack(fill="x")
        lab(right, "02    VÉRIFICATION INDÉPENDANTE", 10, True, TEAL).pack(fill="x")
        self.heading = lab(right, "", 18, True)
        self.heading.pack(fill="x", pady=(8, 3))
        self.verdict = lab(right, "", 11, True)
        self.verdict.pack(fill="x", pady=(0, 10))
        actions = tk.Frame(right, bg=WHITE)
        actions.pack(side="bottom", fill="x", pady=(10, 0))
        self.apply_btn = btn(actions, "Vérifier cette preuve", self.apply)
        self.apply_btn.pack(side="left")
        btn(actions, "Copier", self.copy).pack(side="right")
        self.out = tk.Text(right, wrap="word", bd=0, highlightthickness=0, bg=WHITE, fg=TEXT,
                           font=("Segoe UI", 11), width=1, spacing3=4, height=5)
        self.out.tag_configure("section", foreground=TEAL, font=("Segoe UI", 11, "bold"), spacing1=8)
        self.out.tag_configure("code", font=("Consolas", 11), foreground=NAVY)
        sb = ttk.Scrollbar(right, command=self.out.yview)
        sb.pack(side="right", fill="y")
        self.out.configure(yscrollcommand=sb.set)
        self.out.pack(fill="both", expand=True)
        self.last_input = ""
        self.input.bind("<<Modified>>", self.changed)
        self.choice.bind("<<ComboboxSelected>>", self.stale)
        self.edits = [tk.StringVar(), tk.StringVar()]
        for entry, var in zip((self.refs, self.omitted), self.edits):
            entry.configure(textvariable=var)
            var.trace_add("write", self.stale)
        self.imported = None
        root.bind("<Control-Return>", lambda e: self.run())
        self.load()

    def changed(self, _):
        if self.input.edit_modified():
            self.input.edit_modified(False)
            if self.text() != self.last_input:
                self.stale()

    def stale(self, *_):
        self.heading.configure(text="À vérifier", fg=AMBER)
        self.verdict.configure(text="Le dossier a changé.")
        self.out.configure(state="normal")
        self.out.delete("1.0", "end")
        self.out.configure(state="disabled")
        self.apply_btn.configure(state="disabled")
        self.save_btn.configure(state="disabled")
        self.step.configure(state="disabled")
        self.input.tag_remove("removed", "1.0", "end")

    def text(self):
        return self.input.get("1.0", "end-1c")

    def set_claim(self, claim, refs):
        self.choice.current(0 if claim is None else list(NAMES).index(claim)+1)
        self.refs.delete(0, "end")
        self.refs.insert(0, refs)

    def load(self, *_):
        if self.example.current() == -1 and self.imported:
            self.show_file(self.imported)
            return
        _, text, claim, refs = EXAMPLES[max(0, self.example.current())]
        self.input.delete("1.0", "end")
        self.input.insert("1.0", text)
        self.set_claim(claim, refs)
        self.omitted.delete(0, "end")
        self.run()

    def apply(self):
        result = audit(self.certificate())
        if result["status"] != "verified":
            messagebox.showwarning("Vérification", "La vérification de la preuve a échoué.")
            return
        self.apply_btn.configure(text="✓  Preuve confirmée", state="disabled", disabledforeground=TEAL)

    def certificate(self):
        return make_packet(self.last_input, self.result)

    def export(self):
        path = filedialog.asksaveasfilename(title="Exporter le dossier et la preuve",
                                            defaultextension=".json", filetypes=[("Preuve NX", "*.json")])
        if path:
            try:
                payload = self.certificate()
                result = audit(payload)
                if result["status"] != "verified":
                    raise ValueError
                Path(path).write_text(json.dumps(payload, ensure_ascii=False) + "\n", encoding="utf-8")
            except (OSError, ValueError):
                messagebox.showerror("Export", "Impossible d’enregistrer la preuve vérifiée.")

    def read_packet(self):
        path = filedialog.askopenfilename(title="Vérifier une preuve", filetypes=[("Preuve NX", "*.json")])
        if not path:
            return None
        try:
            if Path(path).stat().st_size > 200000:
                raise ValueError
            data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
            if not isinstance(data, dict) or data.get("format") != "nx-proof-1":
                raise ValueError
            result = audit(data)
            if result["status"] != "verified":
                raise ValueError
            if any(not re.fullmatch(r"[^\s,]+", s) for s in data["original"]["used"]):
                raise ValueError
            return data
        except (OSError, ValueError, RecursionError):
            messagebox.showerror("Lecture", "Fichier de preuve modifié, illisible ou hors périmètre.")
            return None

    def compare(self):
        data = self.read_packet()
        if data is None:
            return
        if data["program"] != self.text():
            old, new = data["program"].split("\n"), self.text().split("\n")
            first = next((i for i, (a, b) in enumerate(zip(old, new), 1) if a != b),
                         min(len(old), len(new)) + 1)
            messagebox.showwarning("Texte différent", f"Premier écart à la ligne {first}.\n"
                                   "La preuve enregistrée ne s’applique pas à ce texte.")
        elif set(data["omit"]) != set(re.findall(r"[^,\s]+", self.omitted.get())):
            messagebox.showwarning("Retraits différents", "Les sources actives ont changé. "
                                   "Vérifie à nouveau la justification.")
        else:
            messagebox.showinfo("Preuve recalculée", "Même texte et mêmes sources actives.\n"
                                f"Conclusion vérifiée du fichier — {NAMES[data['claim']]}.\n"
                                "Ce contrôle porte sur le fichier, indépendamment du verdict saisi.")

    def load_file(self):
        data = self.read_packet()
        if data:
            self.imported = data
            self.show_file(data)

    def show_file(self, data):
        # Reconstruct the original issue, even when the exported repair is valid.
        self.example.set("Dossier importé")
        self.input.delete("1.0", "end")
        self.input.insert("1.0", data["program"])
        original = data["original"]
        self.set_claim(original["claim"], " ".join(original["used"]))
        self.omitted.delete(0, "end")
        self.omitted.insert(0, " ".join(data["omit"]))
        self.run()

    def drop(self):
        if self.result["status"] == "unsupported" or self.text() != self.last_input:
            return
        if self.result["sources"]:
            self.omitted.insert("end", " " + self.result["sources"][0])
            self.run()

    def restore(self):
        self.omitted.delete(0, "end")
        self.run()

    def copy(self):
        self.root.clipboard_clear()
        self.root.clipboard_append(self.heading["text"] + "\n" + self.verdict["text"] + "\n" +
                                   self.out.get("1.0", "end-1c"))

    def run(self):
        self.last_input = self.text()
        req = {"program": self.last_input}
        idx = self.choice.current()
        if idx:
            req["claim"] = list(NAMES)[idx-1]
        if idx or self.refs.get().strip():
            req["used"] = re.findall(r"[^,\s]+", self.refs.get().strip())
        removed = re.findall(r"[^,\s]+", self.omitted.get())
        if removed and ("claim" not in req or "used" not in req):
            original = audit(req)
            if original["status"] != "unsupported":
                req.update(claim=original["claim"], used=original["used"])
        req["omit"] = removed
        self.result = r = audit(req)
        self.input.tag_remove("removed", "1.0", "end")
        self.save_btn.configure(state="normal" if r["full"] else "disabled")
        remaining = r.get("sources", [])
        self.step.configure(state="normal" if remaining else "disabled",
                            text="Retirer " + remaining[0] if remaining else "Retirer")
        title, color = STATES[r["status"]]
        self.heading.configure(text=title, fg=color)
        self.out.configure(state="normal")
        self.out.delete("1.0", "end")
        self.apply_btn.configure(state="normal" if r["full"] else "disabled",
                                 text="Vérifier cette preuve" if r["status"] == "verified" else "Vérifier la proposition")
        self.verdict.configure(text="")
        put = lambda text, style="": self.out.insert("end", text + "\n", style)
        if r["status"] == "unsupported":
            if r["reason"].startswith("unread_line "):
                number = int(r["reason"].split()[1])
                put(f"Ligne {number} non interprétée", "section")
                put(self.last_input.splitlines()[number-1], "code")
                put("Le lecteur NX ignore les lignes de commentaire ou de balisage. "
                    "Cette ligne contient-elle une condition à prendre en compte ? "
                    "Vérifie son sens avant de la reformuler en NX.")
                self.input.see(f"{number}.0")
                self.out.configure(state="disabled")
                return
            put("Vérifie la syntaxe ou la portée", "section")
            put("Utilise des symboles minuscules, sans variables. Une instruction par ligne. "
                "Termine chaque instruction par un point. Une seule question est admise.")
            put("a | b.\na => c.\nb => c.\n? c.", "code")
            put("Diagnostic NX : " + r["reason"])
        else:
            self.verdict.configure(text=f"Proposé   {NAMES[r['claim']]}     /     Base active   {NAMES[r['full']]}")
            put("Citations d’origine   " + ids(r["used"]))
            if removed:
                put("Sources retirées   " + ids(removed))
                entries = statements(self.last_input)
                for ref in removed:
                    line = entries[ref][0]
                    if sum(loc == line for loc, _ in entries.values()) == 1:
                        self.input.tag_add("removed", f"{line}.0", f"{line}.end")
            if r["missing"]:
                put("Citations sans source active   " + ids(r["missing"]))
            if r["countermodel"] is not None:
                put("Contre-exemple", "section")
                put(describe(r["countermodel"]), "code")
                if r["broken"]:
                    put("Cette situation respecte les citations actives mais enfreint " + ids(r["broken"]) + ".")
                else:
                    put("Cette situation respecte les prémisses actives et réfute le verdict proposé.")
            if r["models"]:
                put("Deux situations compatibles", "section")
                for tag, world in zip(("Question vraie", "Question fausse"), r["models"]):
                    put(tag + "    " + describe(world), "code")
                put("Les prémisses permettent les deux réponses.")
            if r["support"] == []:
                put("Ce résultat ne dépend d’aucune prémisse.", "section")
            if r["support"]:
                put("Noyau contradictoire" if r["full"] == "contradictory"
                    else "Preuve de remplacement" if r["status"] != "verified"
                    else "Justification suffisante", "section")
                for sid, source in r["evidence"].items():
                    put(sid + "   " + source, "code")
                if r["added"]:
                    put("À ajouter aux citations   " + ids(r["added"]))
                put("Chaque source est nécessaire à cette justification précise.")
        self.out.configure(state="disabled")

if __name__ == "__main__":
    window = tk.Tk()
    Inspector(window)
    window.mainloop()
