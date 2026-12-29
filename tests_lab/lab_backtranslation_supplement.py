#!/usr/bin/env python3
"""Supplementary D training programs for families below the frozen
>=6 verified minimum (protocol amendment pre-eval). Same family
design/generator/verification, fresh names, within-family predicate
reuse, max 8 extra programs per deficient family."""
import hashlib, importlib.util, json, time
from collections import Counter
spec = importlib.util.spec_from_file_location(
    "g", "/home/hatch/workspace/goals/grandnexus/hidden_files/"
         "generate_backtranslation_pairs.py")
g = importlib.util.module_from_spec(spec); spec.loader.exec_module(g)

EXTRA_NAMES = ["Ambrose2", "Cressida", "Dashiell", "Elowen", "Florian",
               "Gisela", "Hartmut", "Isolde", "Jerome", "Katinka",
               "Leopold", "Magda", "Norbert", "Ottilie", "Percival",
               "Rosalind"]
EXTRA_NAMES = [n.rstrip("2") for n in EXTRA_NAMES if n != "Ambrose2"]

def extra_program(fam, k, name):
    nouns, traits = g.POOLS[fam]
    p = nouns[(k * 3 + 1) % len(nouns)]
    q = traits[(k * 5 + 2) % len(traits)]
    a = name.lower()
    prog = {"id": f"train-{fam}-x{k+1}", "family": fam, "name": name,
            "predicates": [p, q]}
    if fam == "not_every":
        prog["spec"] = [f"Not every {p} is {q}.", f"{name} is a {p}."]
        prog["program"] = {"premises": [{"cited": 1,
                                         "premise": f"{p}({a})."}],
                           "query": {"individual": a, "predicate": q}}
        prog["question_spec"] = f"Is {name} {q}?"
    elif fam == "only":
        prog["spec"] = [f"Only {p}s are {q}.", f"{name} is {q}."]
        prog["program"] = {
            "premises": [{"cited": 0, "premise": f"{q}(X) => {p}(X)."},
                         {"cited": 1, "premise": f"{q}({a})."}],
            "query": {"individual": a, "predicate": p}}
        prog["question_spec"] = f"Is {name} a {p}?"
    else:
        raise ValueError(fam)
    return prog

def main():
    data = json.load(open(g.OUT))
    pairs, stats = data["pairs"], data["stats"]
    by_fam = Counter(p["family"] for p in pairs)
    deficient = [f for f in g.FAMILIES if by_fam.get(f, 0) < 6]
    print("deficient", deficient, dict(by_fam), flush=True)
    if not deficient:
        print("minimum already met"); return 0
    from llama_cpp import Llama
    llm = Llama(model_path=g.MODEL, n_ctx=4096, n_threads=4, verbose=False)
    t0 = time.time()
    extra_programs = extra_candidates = extra_tokens = 0
    name_i = 0
    for fam in deficient:
        k = 0
        while by_fam.get(fam, 0) < 6 and k < 8:
            prog = extra_program(fam, k, EXTRA_NAMES[name_i])
            name_i += 1; k += 1; extra_programs += 1
            assert g.verify(prog, " ".join(prog["spec"]),
                            prog["question_spec"]), prog["id"]
            attempt = 0
            while attempt < 6:
                attempt += 1
                item, tok = g.ask(
                    llm, prog,
                    seed=71000 + attempt * 977
                    + sum(ord(c) for c in prog["id"]),
                    temp=0.7 if attempt == 1 else 0.8)
                extra_tokens += tok
                if item is not None:
                    extra_candidates += 1
                    if g.verify(prog, item.get("source"),
                                item.get("question")):
                        pairs.append({
                            "id": prog["id"], "family": fam,
                            "source": item["source"].strip(),
                            "question": item["question"].strip(),
                            "program": prog["program"]})
                        by_fam[fam] += 1
                        break
            print(prog["id"], "family now", by_fam[fam], flush=True)
    stats.update({
        "programs": stats["programs"] + extra_programs,
        "verified_pairs": len(pairs),
        "candidates_returned": stats["candidates_returned"]
        + extra_candidates,
        "by_family": dict(by_fam),
        "completion_tokens": stats["completion_tokens"] + extra_tokens,
        "wall_seconds": round(stats["wall_seconds"]
                              + time.time() - t0, 1),
        "supplement": f"{extra_programs} extra programs for "
                      f"{deficient} (protocol amendment pre-eval)"})
    stats["verification_rate"] = round(
        len(pairs) / stats["candidates_returned"], 4)
    blob = json.dumps({"stats": stats, "pairs": pairs},
                      indent=1, ensure_ascii=False).encode()
    with open(g.OUT, "wb") as f:
        f.write(blob)
    print(json.dumps(stats, indent=1))
    print("SHA256", hashlib.sha256(blob).hexdigest())
    return 0 if all(by_fam.get(f, 0) >= 6 for f in g.FAMILIES) else 2

if __name__ == "__main__":
    raise SystemExit(main())
