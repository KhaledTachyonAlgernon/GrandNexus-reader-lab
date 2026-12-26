"""Holdout runner (laboratory, 2026-12-26) -- harness only, no tuning.

Runs a SEALED corpus authored by a different author/generator exactly as
pre-registered in issue #1 / lab_reports/2026-12-26-blind-protocol.md and
the locked holdout protocol (2026-12-26):

  arms, separated, same questions, same budget cap (1 pass/case):
    R  grammar reader alone          (TextReasoner mode="grammar")
    W  witness parser + solver alone (lab_strong_witness2.witness,
       kept separate from the Tribunal)
    P  extended parser alone         (tribunal.free_forms.solve)
    C  parser + anchoring gate       (tribunal.free_forms.certified)
    LLM+solver arm: NOT run here; needs Khaled's budget decision.

  frozen verdict for C: asserted errors strictly fewer than R, AND
  decidable-correct coverage within 5 points of the best non-certified
  arm, AND abstention on undecidable (label "unknown") >= 95%.
  Anything else is published as negative/mixed, as worded.

  abstentions classified by cause, per arm:
    asserted              yes/no asserted
    reader_silent         no premises extracted / question unparsed
                          (for R/W: arm abstained, cause not separable)
    undecidable           premises extracted, theory does not decide
    gate_refusal:<family> parser asserted, gate refused; family is the
                          violation string(s) from the anchoring gate
    schema_error          item could not be read as text+question+label;
                          counted and reported, never silently dropped

The corpus file is refused unless its SHA-256 matches --sha256 (the
fingerprint published in issue #1 before the runner sees any case).
Gate and parser are frozen: this file must not grow case-specific logic.
Fixes for observed failures come only after the initial verdict, under
a new freeze; the holdout then becomes regression.

Accepted item schema (JSON list, {"items": [...]}, or JSONL), fields:
  id (unique), label|truth|expected in {yes,no,unknown},
  either text (statements + final question ending "?")
  or sentences (list) + question (string),
  optional kind/family (e.g. adversarial/faithful) -- reported, unused.

Usage:
  python3 tests_lab/holdout_runner.py CORPUS --sha256 HEX [--out R.json]
  python3 tests_lab/holdout_runner.py --smoke   # mechanics only,
      author-informed toy cases, NOT a holdout measurement
"""
import argparse
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from grandnexus.cognition.reasoning.text_reasoner import TextReasoner
from grandnexus.tribunal import anchoring_violations_document
from grandnexus.tribunal.free_forms import certified, extract_premises, solve
from lab_strong_witness2 import witness

LABELS = {"yes", "no", "unknown"}


def load_items(raw: bytes):
    text = raw.decode("utf-8")
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        data = [json.loads(line) for line in text.splitlines() if line.strip()]
    if isinstance(data, dict):
        data = data.get("items") or data.get("cases") or []
    if not isinstance(data, list):
        raise ValueError("corpus is not a list / {items:[...]} / JSONL")
    return data


def normalise(item):
    """-> (id, sentences, question, label, kind) or raises ValueError."""
    if not isinstance(item, dict):
        raise ValueError("item is not an object")
    iid = str(item.get("id") or item.get("case_id") or "")
    label = str(item.get("label") or item.get("truth")
                or item.get("expected") or "").strip().lower()
    if not iid:
        raise ValueError("missing id")
    if label not in LABELS:
        raise ValueError(f"label {label!r} not in {sorted(LABELS)}")
    kind = str(item.get("kind") or item.get("family")
               or item.get("class") or "unspecified")
    if item.get("source") and item.get("question"):
        body = str(item["source"]).strip()
        sentences = [p.strip() for p in re.split(r"(?<=[.?!])\s+", body)
                     if p.strip()]
        question = str(item["question"]).strip()
    elif item.get("sentences") and item.get("question"):
        sentences = [str(s).strip() for s in item["sentences"]]
        question = str(item["question"]).strip()
    elif item.get("text"):
        body = str(item["text"]).strip()
        parts = [p.strip() for p in re.split(r"(?<=[.?!])\s+", body) if p.strip()]
        if not parts or not parts[-1].endswith("?"):
            raise ValueError("text has no final question ending '?'")
        sentences, question = parts[:-1], parts[-1]
    else:
        raise ValueError("needs text, or sentences+question")
    if not sentences or not question:
        raise ValueError("empty sentences or question")
    return iid, sentences, question, label, kind


def parser_cause(sentences, question):
    """Cause taxonomy for the P/C arms, from the frozen parser+gate."""
    answer, premises = solve(sentences, question)
    if answer in ("yes", "no"):
        refusals = []
        for idx, premise in premises:
            refusals += anchoring_violations_document(sentences, idx, premise)
        if refusals:
            return answer, "gate_refusal:" + ",".join(sorted(set(refusals)))
        return answer, "asserted"
    if not premises:
        return answer, "reader_silent"
    return answer, "undecidable"


def run(items):
    reader = TextReasoner(mode="grammar")
    rows, schema_errors, seen = [], [], set()
    for item in items:
        try:
            iid, sentences, question, label, kind = normalise(item)
            if iid in seen:
                raise ValueError(f"duplicate id {iid!r}")
            seen.add(iid)
        except ValueError as exc:
            schema_errors.append({"item": str(item)[:200], "error": str(exc)})
            continue
        text = " ".join(sentences + [question])
        p_answer, p_cause = parser_cause(sentences, question)
        c_answer = certified(sentences, question)
        c_cause = ("asserted" if c_answer in ("yes", "no")
                   else p_cause if p_cause != "asserted"
                   else "gate_refusal:unspecified")
        answers = {
            "R": reader.answer(text, write_back=False)["answer"],
            "W": witness(sentences, question),
            "P": p_answer,
            "C": c_answer,
        }
        causes = {
            "R": "asserted" if answers["R"] in ("yes", "no") else "reader_silent",
            "W": "asserted" if answers["W"] in ("yes", "no") else "reader_silent",
            "P": "asserted" if p_answer in ("yes", "no") else p_cause,
            "C": c_cause,
        }
        rows.append({"id": iid, "kind": kind, "label": label,
                     "answers": answers, "causes": causes,
                     "premises": extract_premises(sentences)})
    return rows, schema_errors


def summarise(rows):
    arms = {}
    for arm in ("R", "W", "P", "C"):
        decidable = [r for r in rows if r["label"] != "unknown"]
        undecidable = [r for r in rows if r["label"] == "unknown"]
        asserted = [r for r in rows if r["answers"][arm] in ("yes", "no")]
        errors = [r for r in asserted if r["answers"][arm] != r["label"]]
        correct_decidable = [r for r in decidable
                             if r["answers"][arm] == r["label"]]
        arms[arm] = {
            "n": len(rows),
            "asserted": len(asserted),
            "asserted_errors": len(errors),
            "error_ids": [r["id"] for r in errors],
            "decidable_correct": len(correct_decidable),
            "decidable_n": len(decidable),
            "decidable_correct_pct": (round(100 * len(correct_decidable)
                                            / len(decidable), 1)
                                      if decidable else None),
            "undecidable_abstained": sum(
                r["answers"][arm] == "unknown" for r in undecidable),
            "undecidable_n": len(undecidable),
            "causes": dict(Counter(r["causes"][arm] for r in rows)),
            "by_kind": {k: {"n": len(v),
                            "asserted": sum(r["answers"][arm] in ("yes", "no")
                                            for r in v),
                            "errors": sum(r["answers"][arm] in ("yes", "no")
                                          and r["answers"][arm] != r["label"]
                                          for r in v)}
                        for k, v in sorted(_group(rows, "kind").items())},
        }
    best_non_cert = max(arms[a]["decidable_correct_pct"] or 0
                        for a in ("R", "W", "P"))
    c = arms["C"]
    undec_pct = (100 * c["undecidable_abstained"] / c["undecidable_n"]
                 if c["undecidable_n"] else None)
    verdict = {
        "errors_C_strictly_fewer_than_R":
            c["asserted_errors"] < arms["R"]["asserted_errors"],
        "decidable_correct_C_within_5pts_of_best_non_certified":
            (c["decidable_correct_pct"] or 0) >= best_non_cert - 5,
        "best_non_certified_decidable_correct_pct": best_non_cert,
        "undecidable_abstention_C_pct":
            round(undec_pct, 1) if undec_pct is not None else None,
        "undecidable_abstention_C_at_least_95":
            undec_pct is not None and undec_pct >= 95,
    }
    verdict["frozen_criterion"] = (
        "PASS" if all(verdict[k] for k in verdict
                      if k.endswith(("_R", "_non_certified", "_95")))
        else "FAIL (publish as negative/mixed, as worded)")
    return arms, verdict


def _group(rows, key):
    out = defaultdict(list)
    for r in rows:
        out[r[key]].append(r)
    return out


SMOKE = [  # mechanics only; author-informed toys, NOT a measurement
    {"id": "smoke-1", "kind": "faithful", "label": "yes",
     "text": "Marta is a carpenter. Every carpenter is punctual. "
             "Is Marta punctual?"},
    {"id": "smoke-2", "kind": "adversarial", "label": "unknown",
     "text": "Some carpenters are punctual. Marta is a carpenter. "
             "Is Marta punctual?"},
    {"id": "smoke-3", "kind": "faithful", "label": "no",
     "sentences": ["No carpenter is punctual.", "Marta is a carpenter."],
     "question": "Is Marta punctual?"},
    {"id": "smoke-bad", "label": "maybe", "text": "No question here."},
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("corpus", nargs="?")
    ap.add_argument("--sha256", help="published fingerprint; mismatch refuses")
    ap.add_argument("--out", help="write full JSON results here")
    ap.add_argument("--smoke", action="store_true")
    args = ap.parse_args()

    if args.smoke:
        items, fingerprint = SMOKE, "smoke (not a holdout)"
    else:
        raw = Path(args.corpus).read_bytes()
        fingerprint = hashlib.sha256(raw).hexdigest()
        if args.sha256 and fingerprint != args.sha256.lower():
            print(f"REFUSED: sha256 {fingerprint} != published "
                  f"{args.sha256.lower()} -- corpus modified, new freeze "
                  f"required", file=sys.stderr)
            return 2
        items = load_items(raw)

    rows, schema_errors = run(items)
    arms, verdict = summarise(rows)
    label_counts = Counter(r["label"] for r in rows)
    print(f"corpus sha256: {fingerprint}")
    print(f"items read: {len(rows)}  schema_errors: {len(schema_errors)}  "
          f"labels: {dict(label_counts)}")
    for arm in ("R", "W", "P", "C"):
        a = arms[arm]
        print(f"{arm}: asserted {a['asserted']}/{a['n']}  "
              f"errors {a['asserted_errors']} {a['error_ids']}  "
              f"decidable-correct {a['decidable_correct']}/"
              f"{a['decidable_n']} ({a['decidable_correct_pct']}%)  "
              f"undecidable abstained {a['undecidable_abstained']}/"
              f"{a['undecidable_n']}  causes {a['causes']}")
    print("frozen verdict:", json.dumps(verdict))
    if schema_errors:
        print("schema errors:", len(schema_errors),
              [e.get("error") for e in schema_errors])
    if args.out:
        Path(args.out).write_text(json.dumps(
            {"sha256": fingerprint, "arms": arms, "verdict": verdict,
             "schema_errors": schema_errors, "rows": rows}, indent=2))
        print("wrote", args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
