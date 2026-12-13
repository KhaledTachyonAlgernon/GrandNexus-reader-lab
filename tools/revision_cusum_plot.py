#!/usr/bin/env python
"""Plot the delay / false-alarm curves of tools/revision_cusum.py's JSON (logbook 230). Needs matplotlib (not a
GrandNexus dependency). python tools/revision_cusum_plot.py [json] [png]"""
from __future__ import annotations

import json
import pathlib
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt                                                                # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[1]
src = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "tests_lab" / "resultats" / "living" / "revision_cusum_dev.json"
dst = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "docs" / "sandbox" / "revision_cusum_curves.png"
r = json.loads(src.read_text(encoding="utf-8"))
FAM = {"G": ("GrandNexus revision (k)", "#1f6feb", "o"), "C": ("CUSUM per role (h)", "#d1242f", "s"),
       "W": ("window (w)", "#6e7781", "^")}
keys = list(r["runs"])
fig, axes = plt.subplots(2, 2, figsize=(11, 8.5), sharey="row")
for ax, key in zip(axes.flat, keys):
    agg = r["runs"][key]["aggregate"]
    for fam, (name, col, mk) in FAM.items():
        labs = [lab for lab in agg if lab.startswith(fam + " ")]
        xs = [agg[lab]["fa_per_world"] for lab in labs]
        ys = [agg[lab]["delay_mean"] for lab in labs]
        ax.plot(xs, ys, marker=mk, color=col, label=name, lw=1.2, ms=5)
        for lab, x, y in zip(labs, xs, ys):
            miss = agg[lab]["missed"]
            ax.annotate(lab.split("=")[1] + (f" ({miss})" if miss else ""), (x, y), fontsize=7, color=col,
                        xytext=(3, 3), textcoords="offset points")
    o = r.get("posthoc_oracle_e", {}).get(key)
    if o:
        ax.plot([v["fa_per_world"] for v in o.values()], [v["delay_mean"] for v in o.values()], ls=":", color="#d1242f",
                lw=1, label="CUSUM with true noise (post-hoc oracle)")
    cur = agg["current"]
    ax.scatter([cur["fa_per_world"]], [cur["delay_mean"]], color="black", marker="x", label="current (no revision)")
    ax.set_xscale("symlog", linthresh=0.5)
    ax.set_title(key.replace("p 0.1", "noise 10%").replace("p 0.25", "noise 25%"), fontsize=10)
    ax.set_xlabel("false alarms per world (useless revisions)")
    ax.set_ylabel("mean delay, missed counted as censored (obs.)")
    ax.grid(alpha=0.3)
axes.flat[0].legend(fontsize=7, loc="upper right")
fig.suptitle("Logbook 230 (development, seeds 5 and 11, 40 worlds each): delay vs false alarms; label = parameter "
             "(missed ruptures)", fontsize=10)
fig.tight_layout()
fig.savefig(dst, dpi=130)
print(f"written {dst}")
