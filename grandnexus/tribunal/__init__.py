"""GrandNexus Tribunal (laboratory branch): certify verdicts, or abstain.

A verdict is certified only if it is stable under neutral mutations,
sensitive to decisive ones, free of oscillation, and anchored to its
source text. Anything else is an abstention with a stated reason.
"""
from .anchoring import anchoring_violations, anchoring_violations_document
from .editions import certify, check
from .free_forms import certified as free_form_certified, solve as free_form_solve

__all__ = ["anchoring_violations", "anchoring_violations_document", "certify", "check",
           "free_form_certified", "free_form_solve"]
