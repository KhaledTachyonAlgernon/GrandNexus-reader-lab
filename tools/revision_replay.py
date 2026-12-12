#!/usr/bin/env python
"""
Diagnostic replay (logbook 192): the hypothesis-revision code of a given commit, fed each role's observations of the
measured worlds in order (as the living memory sees them at every step), checked for two invariants:
  (a) once adopted, a hypothesis keeps its sign until a revision is recorded;
  (b) every revision cites exactly 3 consecutive observations of that role, all contradicting the retired sign.
Offline, 0 API call. Prints counts only (worlds, roles, events), never item text.

  python -W ignore tools/revision_replay.py --code 89f38cf --seed 71 --worlds 40 --noisy-change
  python -W ignore tools/revision_replay.py --code HEAD --seeds 5 11 --worlds 20 [--noisy-change]
"""
from __future__ import annotations

import argparse
import importlib.util
import pathlib
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

import revision_multirole as RM                                                               # noqa: E402


def load_code(commit: str):
    if commit == "WORKTREE":
        import grandnexus.memory.induction as mod
        return mod
    src = subprocess.run(["git", "-C", str(ROOT), "show", f"{commit}:grandnexus/memory/induction.py"],
                         capture_output=True, text=True, check=True).stdout
    path = pathlib.Path(tempfile.mkdtemp()) / f"induction_{commit}.py"
    path.write_text(src, encoding="utf-8")
    spec = importlib.util.spec_from_file_location(path.stem, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def check_sequence(mod, vals: list, threshold: float = 0.3) -> dict:
    """vals: one role's observations in order. Returns counts of invariant breaks and the held sign before each step."""
    kinds = {f"p{i}": {"r"} for i in range(len(vals))}
    prev_pol, prev_rev = None, 0
    flips = bad = 0
    vanished = False
    held_before = [None]
    for n in range(1, len(vals) + 1):
        hs = mod.induce_revising(kinds, [(f"p{i}", "q", vals[i]) for i in range(n)], threshold)
        h = hs[0] if hs else None
        nrev = len(h["revised"]) if h else prev_rev
        if h is None and prev_pol is not None:
            # the held hypothesis vanished: the code revised and the new epoch gives none, so its history is not
            # returned (n°192); the run it cited is the last 3 observations, counted against the sign held so far
            last = vals[n - 3:n] if n >= 3 else []
            bad += not (len(last) == 3 and all(v != prev_pol for v in last))
            vanished = True
        if h and nrev > prev_rev:
            for r in h["revised"][prev_rev:]:
                idx = sorted(int(p[1:]) for p in r["because_of"])
                ok = (len(idx) == 3 and idx == list(range(idx[0], idx[0] + 3))
                      and all(vals[i] != r["polarity"] for i in idx) and r["polarity"] == prev_pol)
                bad += not ok
        elif h and prev_pol is not None and h["polarity"] != prev_pol:
            flips += 1
        if h:
            prev_pol, prev_rev = h["polarity"], nrev
        else:
            prev_pol = None                       # nothing held: the next adoption is a fresh one
        held_before.append(None if not h else h["polarity"])
    return {"flips": flips, "bad_retirements": bad, "held": held_before[:-1], "vanished": vanished}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--code", default="WORKTREE", help="a commit, or WORKTREE for the code on disk")
    ap.add_argument("--seeds", type=int, nargs="+", default=[71])
    ap.add_argument("--worlds", type=int, default=40)
    ap.add_argument("--noisy-change", action="store_true")
    ap.add_argument("--compare", default=None, help="another commit: count predictions that differ")
    ap.add_argument("--p-exc", type=float, default=None, help="stress: exception rate of the stable roles (default 0.1)")
    ap.add_argument("--exhaustive", type=int, default=0, help="also check every Y/n sequence of this length")
    a = ap.parse_args()
    if a.p_exc is not None:
        RM.P_EXC = a.p_exc
    mod = load_code(a.code)
    other = load_code(a.compare) if a.compare else None
    if a.exhaustive:
        import itertools
        n = a.exhaustive
        f = b = 0
        for vals in itertools.product([True, False], repeat=n):
            r = check_sequence(mod, list(vals))
            f += r["flips"] > 0
            b += r["bad_retirements"] > 0
        print(f"every Y/n sequence of length {n} (and so every prefix): {f} with a sign change without revision, "
              f"{b} with an unjustified revision, of {2 ** n}")
    for seed in a.seeds:
        worlds = [RM.world_of(seed, w, a.noisy_change) for w in range(a.worlds)]
        print(f"seed {seed}: content sha {RM.content_sha(worlds)}, code {a.code}, p_exc {RM.P_EXC}")
        tot = {"flips": 0, "bad": 0, "worlds_flip": 0, "worlds_bad": 0, "worlds_any": 0, "roles_any": 0, "diff_preds": 0,
               "worlds_diff": 0, "roles": 0}
        for wd in worlds:
            wf = wb = wdiff = 0
            for i in range(RM.N_ROLES):
                vals = [s["value"] for s in wd["steps"] if s["ri"] == i]
                r = check_sequence(mod, vals)
                tot["flips"] += r["flips"]
                tot["bad"] += r["bad_retirements"]
                tot["roles"] += 1
                tot["roles_any"] += (r["flips"] + r["bad_retirements"]) > 0
                wf += r["flips"]
                wb += r["bad_retirements"]
                if other:
                    r2 = check_sequence(other, vals)
                    d = sum(x != y for x, y in zip(r["held"], r2["held"]))
                    tot["diff_preds"] += d
                    wdiff += d
            tot["worlds_flip"] += wf > 0
            tot["worlds_bad"] += wb > 0
            tot["worlds_any"] += (wf + wb) > 0
            tot["worlds_diff"] += wdiff > 0
        print(f"  (a) sign changes without a recorded revision: {tot['flips']} events, in {tot['worlds_flip']} of {len(worlds)} worlds")
        print(f"  (b) revisions not justified by 3 consecutive contradictions: {tot['bad']} events, in {tot['worlds_bad']} worlds")
        print(f"  worlds with (a) or (b): {tot['worlds_any']} of {len(worlds)}; roles {tot['roles_any']} of {tot['roles']}")
        if other:
            print(f"  predictions (held sign before each observation) that differ from code {a.compare}: "
                  f"{tot['diff_preds']} of {len(worlds) * RM.N_ROLES * RM.PER_ROLE}, in {tot['worlds_diff']} worlds")
    return 0


if __name__ == "__main__":
    sys.exit(main())
