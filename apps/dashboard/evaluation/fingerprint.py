# apps/dashboard/evaluation/fingerprint.py
"""
The fingerprint of the files that decide what the insights evaluation measures: the prompt, the wording guard and the
engine (parser, number guard and model call). The live command refuses to run when it differs from
preregistered.PREREGISTERED_FINGERPRINT, so once those files are final and AI_EVALUATION.md section 18a is written, any later
edit, a comment included, stops the run. There is no override. A legitimate change is a new prompt version with a new
pre-registration and a new constant.

The two model settings (DASHBOARD_INSIGHTS_PRIMARY_MODEL and DASHBOARD_INSIGHTS_MODEL_FALLBACK) live in config/settings.py,
outside the fingerprint on purpose: switching the feature on changes no fingerprinted file (18a D).
"""
import hashlib
from pathlib import Path

from apps.dashboard.prompts import PROMPT_VERSION

from . import preregistered

DASHBOARD_DIR = Path(__file__).resolve().parent.parent
FINGERPRINTED_FILES = ('prompts.py', 'insight_wording.py', 'insights.py')  # in this order
FINGERPRINT_LENGTH = 16


def insights_fingerprint(directory=DASHBOARD_DIR):
    """The first 16 hex characters of the SHA-256 of each file's name, a newline and its raw bytes, in order."""
    digest = hashlib.sha256()
    for name in FINGERPRINTED_FILES:
        digest.update(f'{name}\n'.encode())
        digest.update((Path(directory) / name).read_bytes())
    return digest.hexdigest()[:FINGERPRINT_LENGTH]


def preregistration_problem(directory=DASHBOARD_DIR):
    """'' when what would be measured is what was pre-registered, else the sentence that says what differs."""
    current = insights_fingerprint(directory)
    if current != preregistered.PREREGISTERED_FINGERPRINT:
        return (
            f'The fingerprint of {", ".join(FINGERPRINTED_FILES)} is {current}, but '
            f'{preregistered.PREREGISTERED_FINGERPRINT} was pre-registered (AI_EVALUATION.md section 18a). A change to '
            'any of them, a comment included, needs a new prompt version and a new pre-registration.')
    if PROMPT_VERSION != preregistered.PREREGISTERED_PROMPT_VERSION:
        return (
            f'PROMPT_VERSION is {PROMPT_VERSION}, but version {preregistered.PREREGISTERED_PROMPT_VERSION} was '
            'pre-registered (AI_EVALUATION.md section 18a).')
    return ''
