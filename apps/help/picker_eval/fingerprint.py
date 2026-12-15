# apps/help/picker_eval/fingerprint.py
"""
The fingerprint of the three files that decide what the picker evaluation measures: the prompt, the picker and the question
set. The live command refuses to run when it differs from preregistered.PREREGISTERED_FINGERPRINT, or when the index of the
guides is not the one that was evaluated. There is no override: a legitimate change is a new evaluation (section 19a D.3).
"""
import hashlib
from pathlib import Path

from apps.help import picker
from apps.help.picker_prompts import PICKER_PROMPT_VERSION

from . import preregistered

HELP_DIR = Path(__file__).resolve().parent.parent
EVAL_DIR = Path(__file__).resolve().parent
FINGERPRINTED_FILES = (('picker_prompts.py', HELP_DIR), ('picker.py', HELP_DIR), ('cases.py', EVAL_DIR))  # in this order
FINGERPRINT_LENGTH = 16
FILE_NAMES = ', '.join(name for name, _directory in FINGERPRINTED_FILES)


def picker_fingerprint(help_dir=HELP_DIR, eval_dir=EVAL_DIR):
    """The first 16 hex characters of the SHA-256 of each file's bare name, a newline and its raw bytes, in order."""
    digest = hashlib.sha256()
    for name, directory in FINGERPRINTED_FILES:
        base = help_dir if directory == HELP_DIR else eval_dir
        digest.update(f'{name}\n'.encode())
        digest.update((Path(base) / name).read_bytes())
    return digest.hexdigest()[:FINGERPRINT_LENGTH]


def preregistration_problem(help_dir=HELP_DIR, eval_dir=EVAL_DIR):
    """'' when what would be measured is what was pre-registered, else the sentence that says what differs."""
    current = picker_fingerprint(help_dir, eval_dir)
    if current != preregistered.PREREGISTERED_FINGERPRINT:
        return (f'The fingerprint of {FILE_NAMES} is {current}, but {preregistered.PREREGISTERED_FINGERPRINT} was '
                'pre-registered (AI_EVALUATION.md section 19a). A change to any of them, a comment included, needs a '
                'new evaluation.')
    if PICKER_PROMPT_VERSION != preregistered.PREREGISTERED_PROMPT_VERSION:
        return (f'PICKER_PROMPT_VERSION is {PICKER_PROMPT_VERSION}, but version {preregistered.PREREGISTERED_PROMPT_VERSION} '
                'was pre-registered (AI_EVALUATION.md section 19a).')
    if picker.INDEX_VERSION != preregistered.EVALUATED_INDEX_VERSION:
        return (f'The guide index version is {picker.INDEX_VERSION}, but {preregistered.EVALUATED_INDEX_VERSION} was '
                'evaluated (AI_EVALUATION.md section 19a D.5). A guide slug, title or summary changed: the evaluation '
                'must be repeated.')
    return ''
