"""Offline test of tools/folio_stock.py (logbook 235): used ids from the archived results, story exclusion. 0 API call."""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT))

from folio_stock import used_ids, stock      # noqa: E402

used, unknown = used_ids()
assert not unknown, unknown
assert len(used["validation"]) >= 203, len(used["validation"])
assert len(used["train"]) >= 619, len(used["train"])          # at least the experience pools of runs 1-3 (n°61)
items = [{"id": str(i), "story": f"s{i // 3}", "expected": "yes", "text": "t", "query": "q"} for i in range(12)]
s = stock("train", {"1", "7"}, items)                       # stories s0 and s2 touched -> 6 items left on 2 stories
assert s["never_seen_items"] == 6 and s["never_seen_stories"] == 2, s
assert s["ids"] == ["10", "11", "3", "4", "5", "9"], s["ids"]
print(f"used ids: train {len(used['train'])}, validation {len(used['validation'])}")
print("PASS folio_stock offline")
