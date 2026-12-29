#!/usr/bin/env python3
"""D back-translation training pairs by construction (protocol
lab_reports/2026-12-29-backtranslation-protocol.md, frozen first).

48 unary programs (6 families x 8, disjoint vocab pools, seed
20261229) back-translated to wild English by local SmolLM3-3B
(Astuce prompt below, disclosed; generator+prompt bias disclosed).
Mechanical verification only; unverified candidates discarded/retried.
Pairs are TRAINING/guide material only, labels by construction.
Usage: generate_backtranslation_pairs.py [--dry]"""
import hashlib, json, os, random, re, sys, time
from collections import Counter

HERE = "/home/hatch/workspace/goals/grandnexus/hidden_files"
OUT = f"{HERE}/backtranslation-training-pairs.json"
CKPT = f"{HERE}/backtranslation-pairs-checkpoint.json"
MODEL = "/home/hatch/workspace/goals/grandnexus/proposer/models/SmolLM3-Q4_K_M.gguf"

NAMES = ["Mirela","Tobin","Ansel","Odette","Casimir","Liora","Barnaby","Selma",
 "Otto","Vera","Hugo","Ines","Felix","Maude","Ruben","Clara","Emil","Nadia",
 "Silas","Tessa","Ambrose","Lena","Casper","Rosa","Dorian","Alma","Ezra",
 "Freya","Gideon","Hana","Ivor","Juno","Kasper","Lila","Milo","Nora",
 "Osman","Petra","Quentin","Rhea","Stellan","Tilda","Ulric","Violetta",
 "Wendell","Yara","Zelda","Alphonse"]
POOLS = {
 "chain": (["beekeeper","cartographer","luthier","arborist","calligrapher",
            "falconer","milliner","cooper"],
           ["punctual","meticulous","methodical","observant","steadfast",
            "dexterous","diligent","prudent","candid","frugal",
            "resourceful","patient"]),
 "negated": (["glazier","farrier","saddler","thatcher","wainwright",
              "cordwainer","chandler","pewterer"],
             ["tidy","thrifty","gentle","bold","calm","witty","loyal",
              "humble","serene","earnest","playful","sober"]),
 "exception": (["ropemaker","maltster","fuller","dyer","tanner","currier",
                "bookbinder","tinsmith"],
               ["cheerful","graceful","sturdy","nimble","quiet","merry",
                "solemn","jolly","keen","mild","brisk","hearty"]),
 "only": (["blacksmith","silversmith","goldsmith","locksmith","gunsmith",
           "bladesmith","coppersmith","whitesmith"],
          ["precise","exacting","careful","thorough","neat","orderly",
           "systematic","rigorous","attentive","focused","disciplined",
           "consistent"]),
 "not_every": (["shepherd","goatherd","cowherd","swineherd","angler",
                "huntsman","woodsman","ploughman","dairyman","herdsman",
                "drover","grazier"],
               ["rugged","weathered","hardy","stoic","taciturn","wary",
                "resilient","solitary","contented","unhurried","watchful",
                "seasoned"]),
 "disjunction": (["potter","weaver","spinner","mason","joiner","turner",
                  "carver","engraver","etcher","gilder","polisher","grinder",
                  "sawyer","miller","baker","brewer"],
                 ["skilled","deft","adroit","handy","capable","proficient",
                  "adept","masterful"]),
}
FAMILIES = list(POOLS)

def build_programs():
    rng = random.Random(20261229)
    names = NAMES[:]; rng.shuffle(names)
    all_preds = [p for nouns, traits in POOLS.values() for p in nouns + traits]
    assert len(all_preds) == len(set(all_preds)), "pools not disjoint"
    assert len(names) == 48
    programs = []
    for fam in FAMILIES:
        nouns, traits = POOLS[fam]
        ns, ts = nouns[:], traits[:]
        rng.shuffle(ns); rng.shuffle(ts)
        for i in range(8):
            name = names.pop()
            a = name.lower()
            p, q = ns.pop(), ts.pop()
            prog = {"id": f"train-{fam}-{i+1}", "family": fam, "name": name,
                    "predicates": [p, q]}
            if fam == "chain":
                if i % 2 == 0:
                    prog["spec"] = [f"{name} is a {p}.",
                                    f"Every {p} is {q}."]
                    prog["program"] = {
                        "premises": [{"cited": 0, "premise": f"{p}({a})."},
                                     {"cited": 1, "premise": f"{p}(X) => {q}(X)."}],
                        "query": {"individual": a, "predicate": q}}
                    prog["question_spec"] = f"Is {name} {q}?"
                else:
                    r = ts.pop(); prog["predicates"].append(r)
                    prog["spec"] = [f"{name} is a {p}.",
                                    f"Every {p} is {q}.",
                                    f"Everyone who is {q} is {r}."]
                    prog["program"] = {
                        "premises": [{"cited": 0, "premise": f"{p}({a})."},
                                     {"cited": 1, "premise": f"{p}(X) => {q}(X)."},
                                     {"cited": 2, "premise": f"{q}(X) => {r}(X)."}],
                        "query": {"individual": a, "predicate": r}}
                    prog["question_spec"] = f"Is {name} {r}?"
            elif fam == "negated":
                if i % 2 == 0:  # negated fact + rule
                    prog["spec"] = [f"{name} is not a {p}.",
                                    f"Every {p} is {q}."]
                    prog["program"] = {
                        "premises": [{"cited": 0, "premise": f"not {p}({a})."},
                                     {"cited": 1, "premise": f"{p}(X) => {q}(X)."}],
                        "query": {"individual": a, "predicate": p}}
                    prog["question_spec"] = f"Is {name} a {p}?"
                else:  # negated rule consequent
                    prog["spec"] = [f"{name} is a {p}.",
                                    f"No {p} is {q}."]
                    prog["program"] = {
                        "premises": [{"cited": 0, "premise": f"{p}({a})."},
                                     {"cited": 1, "premise": f"{p}(X) => not {q}(X)."}],
                        "query": {"individual": a, "predicate": q}}
                    prog["question_spec"] = f"Is {name} {q}?"
            elif fam == "exception":
                if i % 2 == 0:
                    prog["spec"] = [f"Every {p} is {q}, except {name}.",
                                    f"{name} is a {p}."]
                else:
                    prog["spec"] = [f"Every {p} is {q}, unless the {p} is retired.",
                                    f"{name} is a {p}."]
                prog["program"] = {
                    "premises": [{"cited": 1, "premise": f"{p}({a})."}],
                    "query": {"individual": a, "predicate": q}}
                prog["question_spec"] = f"Is {name} {q}?"
            elif fam == "only":
                # Only p are q  ==  q(X) => p(X)
                if i % 2 == 0:  # decidable
                    prog["spec"] = [f"Only {p}s are {q}.",
                                    f"{name} is {q}."]
                    prog["program"] = {
                        "premises": [{"cited": 0, "premise": f"{q}(X) => {p}(X)."},
                                     {"cited": 1, "premise": f"{q}({a})."}],
                        "query": {"individual": a, "predicate": p}}
                    prog["question_spec"] = f"Is {name} a {p}?"
                else:  # converse unknown
                    prog["spec"] = [f"Only {p}s are {q}.",
                                    f"{name} is a {p}."]
                    prog["program"] = {
                        "premises": [{"cited": 0, "premise": f"{q}(X) => {p}(X)."},
                                     {"cited": 1, "premise": f"{p}({a})."}],
                        "query": {"individual": a, "predicate": q}}
                    prog["question_spec"] = f"Is {name} {q}?"
            elif fam == "not_every":
                prog["spec"] = [f"Not every {p} is {q}.",
                                f"{name} is a {p}."]
                prog["program"] = {
                    "premises": [{"cited": 1, "premise": f"{p}({a})."}],
                    "query": {"individual": a, "predicate": q}}
                prog["question_spec"] = f"Is {name} {q}?"
            elif fam == "disjunction":
                p2 = ns.pop(); prog["predicates"].append(p2)
                prog["spec"] = [f"{name} is either a {p} or a {p2}.",
                                f"Every {p} is {q}."]
                prog["program"] = {
                    "premises": [{"cited": 1, "premise": f"{p}(X) => {q}(X)."}],
                    "query": {"individual": a, "predicate": q}}
                prog["question_spec"] = f"Is {name} {q}?"
            programs.append(prog)
    return programs

def _has(word, text):
    return re.search(rf"\b{re.escape(word)}(e?s)?\b", text, re.I) is not None

def _marker(pattern, text):
    return re.search(pattern, text, re.I) is not None

NEG = r"\b(not|no|never|n't|none)\b"
def verify(prog, source, question):
    """Mechanical verification only. -> bool"""
    if not (isinstance(source, str) and isinstance(question, str)):
        return False
    source, question = source.strip(), question.strip()
    if not (30 <= len(source) <= 450 and question.endswith("?")
            and 10 <= len(question) <= 140):
        return False
    if re.search(r"(=>|[{}()]|\bX\b)", source + question):
        return False
    sentences = [s.strip() for s in
                 re.split(r"(?<=[.?!])\s+", source) if s.strip()]
    if len(sentences) != len(prog["spec"]):
        return False
    if not _has(prog["name"], source) or not _has(prog["name"], question):
        return False
    for pred in prog["predicates"]:
        if not _has(pred, source):
            return False
    qpred = prog["program"]["query"]["predicate"]
    if not _has(qpred, question):
        return False
    fam, s = prog["family"], sentences
    if fam == "chain":
        ok = _has(prog["name"], s[0])
    elif fam == "negated":
        ok = (_has(prog["name"], s[0]) and _marker(NEG, source))
    elif fam == "exception":
        ok = (_marker(r"\b(except|unless|apart from|other than)\b", s[0])
              and _has(prog["name"], s[1]))
    elif fam == "only":
        ok = _marker(r"\bonly\b", s[0]) and _has(prog["name"], s[1])
    elif fam == "not_every":
        ok = (_marker(r"\b(not every|not all|not each)\b", s[0])
              and _has(prog["name"], s[1]))
    elif fam == "disjunction":
        ok = (_has(prog["name"], s[0]) and _marker(r"\bor\b", s[0])
              and _has(prog["predicates"][0], s[1]))
    else:
        ok = False
    return bool(ok)

SYSTEM = """You rewrite plain statements into natural, varied English (back-translation). Output ONLY one JSON object, no commentary, no markdown fences: {"source": "<sentences>", "question": "<question ending in ?>"}
Rules:
- The source must contain EXACTLY the specified number of sentences, in the specified order, with exactly the specified meaning: same person, same properties, same negation/exception/only/not-every/or force. Do not add facts, do not drop qualifiers, do not answer the question, do not merge or omit sentences.
- The person's name and every REQUIRED word must appear in the source exactly as spelled (plural -s allowed). Add natural paraphrase around them and vary syntax and openings, but never replace a required word with a synonym.
- The question asks about the named person and the query word, exactly as spelled.
Example specification: Sentence 1: Nils is a violinist. Sentence 2: Every violinist is musical. Question meaning: Is Nils musical? REQUIRED words: Nils, violinist, musical. Query word: musical.
Example output: {"source": "By trade, Nils works as a violinist. Anyone who plays the violin professionally, Nils included in that circle, tends to be musical.", "question": "Is Nils musical?"}"""

def ask(llm, prog, seed, temp=0.7):
    req = ", ".join([prog["name"]] + prog["predicates"])
    spec = " ".join(f"Sentence {k+1}: {s}"
                    for k, s in enumerate(prog["spec"]))
    user = (f"Specification ({len(prog['spec'])} sentences): {spec} "
            f"Question meaning: {prog['question_spec']} "
            f"REQUIRED words in source: {req}. "
            f"Query word: {prog['program']['query']['predicate']}.")
    prompt = (f"<|im_start|>system\n{SYSTEM} /no_think<|im_end|>\n"
              f"<|im_start|>user\n{user}<|im_end|>\n<|im_start|>assistant\n")
    out = llm(prompt, max_tokens=220, temperature=temp,
              top_p=0.9, seed=seed, stop=["<|im_end|>"])
    raw = out["choices"][0]["text"].strip()
    m = re.search(r"\{.*\}", raw, re.S)
    if not m:
        return None, out["usage"]["completion_tokens"]
    try:
        data = json.loads(m.group(0))
    except Exception:
        return None, out["usage"]["completion_tokens"]
    return (data if isinstance(data, dict) else None), \
        out["usage"]["completion_tokens"]

def main():
    programs = build_programs()
    if "--dry" in sys.argv:
        # mechanics only: canonical spec text must verify for all 48
        bad = [p["id"] for p in programs
               if not verify(p, " ".join(p["spec"]), p["question_spec"])]
        print("programs", len(programs), "canonical-verify failures", bad)
        print(Counter(p["family"] for p in programs))
        return 1 if bad else 0
    if os.path.exists(OUT):
        sys.exit("refusing: pairs file exists")
    from llama_cpp import Llama
    done, candidates, tokens = {}, 0, 0
    if os.path.exists(CKPT):
        ck = json.load(open(CKPT))
        done, candidates, tokens = ck["done"], ck["candidates"], ck["tokens"]
        print("resuming verified", len(done), flush=True)
    llm = Llama(model_path=MODEL, n_ctx=4096, n_threads=4, verbose=False)
    t0 = time.time()
    def save_ck():
        tmp = CKPT + ".tmp"
        with open(tmp, "w") as f:
            json.dump({"done": done, "candidates": candidates,
                       "tokens": tokens}, f)
        os.replace(tmp, CKPT)
    def consider(prog, item):
        nonlocal candidates
        candidates += 1
        if isinstance(item, dict) and verify(
                prog, item.get("source"), item.get("question")):
            done[prog["id"]] = {
                "id": prog["id"], "family": prog["family"],
                "source": item["source"].strip(),
                "question": item["question"].strip(),
                "program": prog["program"]}
            return True
        return False
    # one program per call, max 6 attempts each
    for prog in programs:
        attempt = 0
        while prog["id"] not in done and attempt < 6:
            attempt += 1
            item, tok = ask(llm, prog,
                            seed=61000 + attempt * 977
                            + sum(ord(c) for c in prog["id"]),
                            temp=0.7 if attempt == 1 else 0.8)
            tokens += tok
            if item is not None:
                consider(prog, item)
            save_ck()
        print(f"{prog['id']}: {'ok' if prog['id'] in done else 'FAILED'} "
              f"verified {len(done)}/48 candidates {candidates}",
              flush=True)
    pairs = [done[p["id"]] for p in programs if p["id"] in done]
    by_fam = Counter(p["family"] for p in pairs)
    stats = {"programs": len(programs), "verified_pairs": len(pairs),
             "candidates_returned": candidates,
             "verification_rate": (round(len(pairs) / candidates, 4)
                                   if candidates else None),
             "by_family": dict(by_fam),
             "generator": "SmolLM3-3B Q4_K_M local, temp 0.7/0.8",
             "completion_tokens": tokens,
             "wall_seconds": round(time.time() - t0, 1)}
    blob = json.dumps({"stats": stats, "pairs": pairs},
                      indent=1, ensure_ascii=False).encode()
    with open(OUT, "xb") as f:
        f.write(blob)
    if os.path.exists(CKPT):
        os.remove(CKPT)
    print(json.dumps(stats, indent=1))
    print("SHA256", hashlib.sha256(blob).hexdigest())
    if any(by_fam.get(f, 0) < 6 for f in FAMILIES):
        print("BELOW MINIMUM 6/family: stop, no eval")
        return 2
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
