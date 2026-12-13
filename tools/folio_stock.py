#!/usr/bin/env python
"""
Stock of never-seen FOLIO stories (logbook 235), offline, 0 API call, no item text printed or written.

A FOLIO "story" is one premises text with several conclusions (bench_folio.story_key). An item is never seen only if
its own id was never used AND no item of its story was ever used: tested, read by an experience phase, stored in a
memory, or read for a diagnosis. Sources of used ids (every one archived in the repository):
  - every bench result under tests_lab/resultats (folio/, learning/, the root folio_validation_*.json): their rows;
  - summary.experience_read_ids (the pools of runs 1-3 reconstructed in n°61, and later learning runs);
  - every saved memory (tests_lab/resultats/learning/memory_*.json): its source_id;
  - the ids named as read for a diagnosis in the LOGBOOK (DIAGNOSED below; all already inside a measured set).
Ids are per split: FOLIO v2 train and validation ids are matched against their own split's result files (by the split
named in the file name or in summary.args; learning runs are train).

  python tools/folio_stock.py                       # counts per split, never-seen items and stories, label mix
  python tools/folio_stock.py --out tests_lab/resultats/folio/folio_stock.json   # same, plus the never-seen ids

FOLIO is read from the cache of tools/bench_folio.py (tests_lab/data or $FOLIO_DIR), downloaded on first use.
"""
from __future__ import annotations

import argparse
import glob
import json
import pathlib
import sys
from collections import Counter

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

from bench_folio import load_items, freeze                                              # noqa: E402

RES = ROOT / "tests_lab" / "resultats"
# Items named as read for a diagnosis (LOGBOOK n°49, STATUS "probable label errors"); all are inside measured sets,
# listed so that the stock never depends on that coincidence.
DIAGNOSED = {"train": {"1335", "995", "1383", "400", "1101"}, "validation": {"308", "929"}}


def _split_of(path: str, d: dict) -> str | None:
    name = pathlib.Path(path).name
    for s in ("train", "validation"):
        if f"_{s}_" in name or name.startswith(f"memory_{s}"):
            return s
    args = d.get("summary", {}).get("args") if isinstance(d, dict) else None
    if isinstance(args, list) and "--split" in args:
        return args[args.index("--split") + 1]
    if "learning" in pathlib.Path(path).parts:
        return "train"                      # every learning run and pool is on the train split (logbook 51-62)
    return None


def used_ids(results_root: pathlib.Path = RES) -> tuple[dict, list]:
    used = {"train": set(), "validation": set()}
    unknown = []
    files = sorted(set(glob.glob(str(results_root / "folio" / "*.json")) + glob.glob(str(results_root / "*.json"))
                       + glob.glob(str(results_root / "learning" / "*.json"))))
    for f in files:
        name = pathlib.Path(f).name
        if not (name.startswith(("folio_", "delib_folio_", "learning_", "memory_", "experience_pools"))):
            continue
        d = json.load(open(f, encoding="utf-8"))
        split = _split_of(f, d)
        if split not in used:
            unknown.append(name)
            continue
        if isinstance(d, list):                                         # a saved memory
            used[split] |= {str(e["source_id"]) for e in d if e.get("source_id") is not None}
            continue
        used[split] |= {str(r["id"]) for rows in d.get("rows", {}).values() for r in rows}
        used[split] |= {str(i) for i in d.get("summary", {}).get("experience_read_ids", []) or []}
    for s, ids in DIAGNOSED.items():
        used[s] |= ids
    return used, unknown


def stock(split: str, used: set, items: list | None = None) -> dict:
    items = items if items is not None else load_items(split, None)
    ids = {it["id"] for it in items}
    used_stories = {it["story"] for it in items if it["id"] in used}
    fresh = [it for it in items if it["id"] not in used and it["story"] not in used_stories]
    per_story = Counter(it["story"] for it in fresh)
    all_per_story = Counter(it["story"] for it in items)
    complete = sum(per_story[s] == all_per_story[s] for s in per_story)
    return {"split": split, "items": len(items), "stories": len(all_per_story),
            "used_ids_matched": len(used & ids), "used_ids_unmatched": len(used - ids), "used_stories": len(used_stories),
            "never_seen_items": len(fresh), "never_seen_stories": len(per_story),
            "items_per_story": dict(sorted(Counter(per_story.values()).items())),
            "labels": dict(Counter(it["expected"] for it in fresh)), "stories_complete": complete,
            "sha": freeze(sorted(fresh, key=lambda it: it["id"])), "ids": sorted(it["id"] for it in fresh)}


def main(argv=None) -> dict:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", help="write the counts and the never-seen ids (no text) to this JSON")
    a = ap.parse_args(argv)
    used, unknown = used_ids()
    if unknown:
        raise SystemExit(f"STOP: split unknown for {unknown}; add it to _split_of before counting")
    out = {}
    for split in ("train", "validation"):
        s = stock(split, used[split])
        out[split] = s
        print(f"{split}: {s['items']} items / {s['stories']} stories | used ids {s['used_ids_matched']} "
              f"(unmatched {s['used_ids_unmatched']}), stories touched {s['used_stories']} | NEVER SEEN: "
              f"{s['never_seen_items']} items on {s['never_seen_stories']} stories, items per story {s['items_per_story']}, "
              f"labels {s['labels']}, content sha {s['sha']}")
    if a.out:
        pathlib.Path(a.out).write_text(json.dumps(out, indent=1), encoding="utf-8")
        print(f"-> {a.out}")
    return out


if __name__ == "__main__":
    main()
