# Edition certificates, adversarial round (2026-12-26)

No collaborator reply in issue #1 and no review on PR #2 at this check,
so the queue advanced locally: I attacked my own edition-aware
certificates (`grandnexus/tribunal/editions.py`, shipped hours earlier
with 4/4 neutral and 6/6 decisive code-informed cases).

Frozen set first (`tests_lab/test_tribunal_editions_adversarial.py`,
code-informed, so regression not blind measurement): 10 neutral edits,
16 decisive edits.

Before the fix: **3/16 decisive edits caught, 2/10 neutral edits
passed.** The certificate bound neither the ground facts ("Rex is a
doctor" could become "Rex is a teacher", or vanish, and the verdict
stayed certified) nor restrictions phrased without a known marker
(exempt, suspended, outside the scope, repealed, takes effect next
year, should, a redefinition of "patient", a weekday-scoped
restatement, a "some" restatement). Meanwhile unrelated sentences
carrying a weak marker ("No parking on Mondays", "Visitors may park")
invalidated it, as did duplicating an identical exception, changing
cited punctuation, respacing the premise, or inserting an unrelated
sentence before the cited one without updating the caller's index.

Fix: relevance is now scoped to the verdict. A sentence is bound when
it is the cited sentence, mentions a constant from premise/verdict
(ground facts), mentions two premise predicates (a restatement),
mentions one predicate or "the rule"/"applies" together with a
restriction/modal/temporal/definition marker, or carries a strong
exception marker (except/exempt/suspended/repealed/...) whatever its
scope. The cited sentence is bound by text, not position; exact
duplicates and trailing punctuation are neutral; premise spacing is
normalised. Certificate format v2; v1 certificates invalidate safely
(re-certify), never carry over.

After: **16/16 decisive stale, 10/10 neutral valid**, original
editions set and anchoring suite still ALL OK. One regression surfaced
and was fixed on the way: the anaphoric "It applies only on weekdays"
needs "applies" treated as a rule reference.

Honest limits, unchanged in kind: relevance is still lexical. A
restriction naming neither predicate, constant, rule nor a strong
marker (e.g. "Night staff work under the other scheme") can slip; a
strong marker in an unrelated sentence ("Parking is free except
Sundays") still invalidates conservatively. The blind adversarial set
from another author remains the missing measurement, and PR #2 still
needs two reviewers other than its author before any merge.

Local commit only; push + issue #1 relay batched for Khaled's approval.
