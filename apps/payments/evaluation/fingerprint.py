# apps/payments/evaluation/fingerprint.py
"""
The fingerprint of the files that decide what the category evaluation measures: the prompt, the parser and the service.
The live command refuses to run when it differs from preregistered.PREREGISTERED_FINGERPRINT, so once those files are
committed with AI_EVALUATION.md section 17a, any later edit, a comment included, stops the run. There is no override. A
legitimate change is a new prompt version with a new pre-registration and a new constant.

history.py is not one of them: it asks no model and is not measured.
"""
import hashlib
from pathlib import Path

from apps.payments.expense_ai.prompts import EXPENSE_PROMPT_VERSION

from . import preregistered

EXPENSE_AI_DIR = Path(__file__).resolve().parent.parent / 'expense_ai'
FINGERPRINTED_FILES = ('prompts.py', 'guard.py', 'service.py')  # in this order
FINGERPRINT_LENGTH = 16


def expense_fingerprint(directory=EXPENSE_AI_DIR):
    """The first 16 hex characters of the SHA-256 of each file's name, a newline and its raw bytes, in order."""
    digest = hashlib.sha256()
    for name in FINGERPRINTED_FILES:
        digest.update(f'{name}\n'.encode())
        digest.update((Path(directory) / name).read_bytes())
    return digest.hexdigest()[:FINGERPRINT_LENGTH]


def preregistration_problem(directory=EXPENSE_AI_DIR):
    """'' when what would be measured is what was pre-registered, else the sentence that says what differs."""
    current = expense_fingerprint(directory)
    if current != preregistered.PREREGISTERED_FINGERPRINT:
        return (
            f'The fingerprint of {", ".join(FINGERPRINTED_FILES)} is {current}, but '
            f'{preregistered.PREREGISTERED_FINGERPRINT} was pre-registered (AI_EVALUATION.md section 17a). A change to '
            'any of them, a comment included, needs a new prompt version and a new pre-registration.')
    if EXPENSE_PROMPT_VERSION != preregistered.PREREGISTERED_PROMPT_VERSION:
        return (
            f'EXPENSE_PROMPT_VERSION is {EXPENSE_PROMPT_VERSION}, but version '
            f'{preregistered.PREREGISTERED_PROMPT_VERSION} was pre-registered (AI_EVALUATION.md section 17a).')
    return ''
