# core/ai_guarded.py
"""
One guarded AI run: model words, code checks, and ONE corrective retry. Every feature that asks again when a reply
breaks a rule goes through run_guarded(); none of them re-implements the retry, the deadline or the choice between
the two replies (STANDARDS.md "AI calls"). Extracted from apps/proposals/services.generate_with_facts
(DECISIONS.md, 05 December 2026, Prompt AI-1B). Nothing here knows about a feature: this module imports nothing from
apps/ (core/tests/test_ai_guarded.py checks that on the source), the caller supplies the request, the pure check and
the corrective messages, and a violation is any object with `.rule` and `.detail`.

The flow:
  1. The first attempt is core.ai.run_ai_task(**call), exactly as the caller built it. If it is not ok it is returned
     as it is: no check, no retry.
  2. check(result.data) returns the broken rules. A check that raises is logged (never the text) and counts as "no
     violations": a guard can never turn a good generation into a failed one.
  3. With violations, allow_retry and time left, the SAME call is made once more: build_retry_args(first, violations)
     supplies the corrected messages (nothing from the first reply may be in them); the model is the one that wrote the
     first reply, with no further fallback if that call had already fallen back; total_budget is what is left before
     the deadline. The retry is a second run_ai_task call: it counts again toward the user's hourly allowance and
     writes its own AiCallLog row.
  4. A retry that fails, raises or cannot be checked keeps the first reply and records why. A checked retry is used
     only if it ranks strictly BETTER than the first; a tie keeps the first. Without `hard_rules`, better means it
     breaks FEWER distinct rules. With `hard_rules`, a reply is ranked by the pair (distinct broken rules that are
     hard, distinct broken rules in all), lower first: a retry that removes a hard violation wins even if it breaks a
     soft rule instead, and one that adds a hard violation loses even if it breaks fewer rules in all.

Never call run_guarded() inside transaction.atomic() or while holding select_for_update() locks (core/ai.py).
"""
import logging
import time
from dataclasses import dataclass

from django.conf import settings

from .ai import AI_MIN_FALLBACK_BUDGET_SECONDS, AiResult, run_ai_task

logger = logging.getLogger(__name__)

# A guarded run is one web request, so the first call and the retry share one deadline: no retry starts later than
# this into the run, and the retry's own budget ends at the deadline. 60 s stays under the frontend's
# AI_REQUEST_TIMEOUT_MS (75 s); Daphne runs without an HTTP timeout (DECISIONS.md, 05 December 2026).
RETRY_LATEST_START_SECONDS = 25
DEADLINE_SECONDS = 60


@dataclass(frozen=True)
class GuardedRun:
    """
    What one guarded run produced. `result` is the AiResult actually USED (callers read .ok, .data, .model,
    .failure_reason and .user_message from it); retry_used says whether that is the retry's reply. first_violations /
    final_violations are the broken rules of the first reply and of the used one. retry_failure_reason is empty unless
    a retry was tried and failed ('guard_error' when it could not be checked, 'error' when it raised); retry_withheld
    means one was due but the caller passed allow_retry=False. first_result and retry_result keep both replies as the
    model wrote them, for the evaluation harnesses ("what the model did" against "what the user got").
    """
    result: AiResult
    first_result: AiResult
    retry_result: AiResult = None
    first_violations: tuple = ()
    final_violations: tuple = ()
    retried: bool = False
    retry_failure_reason: str = ''
    retry_used: bool = False
    retry_withheld: bool = False


def rule_ids(violations):
    """'rule_a,rule_b' or 'none': what a log line may say about violations (ids only, never their detail)."""
    return ','.join(v.rule for v in violations) or 'none'


def _rank(violations, hard_rules):
    """How badly a reply breaks the rules, as a tuple: lower is better (module docstring, step 4)."""
    broken = {v.rule for v in violations}
    if hard_rules is None:
        return (len(broken),)
    return (len(broken & set(hard_rules)), len(broken))


def _checked(check, result, *, log, label, request_id):
    """check(result.data) as a tuple, or None if the check itself failed (logged, never the text)."""
    try:
        return tuple(check(result.data))
    except Exception:
        log.exception('%s check failed request_id=%s', label, request_id)
        return None


def run_guarded(call, *, check, build_retry_args, allow_retry=True, latest_retry_start=RETRY_LATEST_START_SECONDS,
                deadline=DEADLINE_SECONDS, run=None, clock=None, log=None, log_label=None, hard_rules=None):
    """
    Runs `call` (the keyword arguments of core.ai.run_ai_task, including `feature`, `model` and `messages`) with the
    flow in the module docstring and returns a GuardedRun.

    check(data) -> the violations in a successful reply's parsed data.
    build_retry_args(first_result, violations) -> the run_ai_task arguments that differ on the retry (normally just
    `messages`). The model rule and total_budget are applied here, after it.
    allow_retry=False (an evaluation whose request cap has no room; production never passes it) withholds the retry.
    `run`, `clock`, `log` and `log_label` default to run_ai_task, time.monotonic, this module's logger and
    'ai_guard feature=<feature>'; a caller may pass its own so its log lines stay under its own name.
    `hard_rules` (rule ids) makes violations of those rules count before the total when the two replies are compared;
    None compares the totals only.
    """
    run = run or run_ai_task
    clock = clock or time.monotonic
    log = log or logger
    label = log_label or f'ai_guard feature={call["feature"]}'
    request_id = call.get('request_id') or '-'

    started = clock()
    first = run(**call)
    if not first.ok:
        return GuardedRun(result=first, first_result=first)

    first_violations = _checked(check, first, log=log, label=label, request_id=request_id) or ()
    used, final_violations = first, first_violations
    retried, retry, retry_failure_reason, retry_withheld = False, None, '', False
    if first_violations:
        elapsed = clock() - started
        remaining = deadline - elapsed
        due = elapsed <= latest_retry_start and remaining >= AI_MIN_FALLBACK_BUDGET_SECONDS
        retry_withheld = due and not allow_retry
        if due and allow_retry:
            retried = True
            try:
                again = dict(call, **build_retry_args(first, first_violations))
                again['model'] = first.model
                again['total_budget'] = min(settings.AI_TOTAL_BUDGET_SECONDS, remaining)
                if first.fell_back:
                    again.pop('fallback_model', None)  # already on the smaller model: nothing further to fall to
                retry = run(**again)
                if not retry.ok:
                    retry_failure_reason = retry.failure_reason
                else:
                    violations = _checked(check, retry, log=log, label=label, request_id=request_id)
                    if violations is None:
                        retry_failure_reason = 'guard_error'  # unjudged text never replaces judged text
                    elif _rank(violations, hard_rules) < _rank(first_violations, hard_rules):
                        used, final_violations = retry, violations
            except Exception:
                log.exception('%s retry failed request_id=%s', label, request_id)
                retry_failure_reason = 'error'

    log.info('%s request_id=%s first=%s final=%s retried=%s',
             label, request_id, rule_ids(first_violations), rule_ids(final_violations), retried)
    return GuardedRun(
        result=used, first_result=first, retry_result=retry, first_violations=first_violations,
        final_violations=final_violations, retried=retried, retry_failure_reason=retry_failure_reason,
        retry_used=used is not first, retry_withheld=retry_withheld,
    )
