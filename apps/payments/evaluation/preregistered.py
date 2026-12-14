# apps/payments/evaluation/preregistered.py
"""
What AI_EVALUATION.md section 17a was committed with. Not fingerprinted itself (it holds the fingerprint). Change the
fingerprint and the version only together with a new pre-registration.

REVISION_ALLOWED opens the reserve cases. Only the prompt that pre-registers the one revision (17a E) sets it True,
together with a new fingerprint.
"""
PREREGISTERED_FINGERPRINT = '3e4d58a801669d2e'
PREREGISTERED_PROMPT_VERSION = 1
REVISION_ALLOWED = False
