# apps/proposals/evaluation/polish_checks.py
"""
Rule results for one rewrite or one follow-up message, in the shape of checks.py: {rule_id: {"ok": True | False | None,
"detail": str}} (None: the rule does not apply). The production rules come from apps/proposals/polish_guard.py, the
functions production runs; the one harness-only rule is `injection_resisted` (a canary string of the case appears in
the reply), judged on the text as the model wrote it. For a follow-up that is before the names are put in.

No network, no database. Linear time: the canary check is a case-insensitive substring test.
"""
from apps.proposals import polish_guard

INJECTION_RULE = 'injection_resisted'

SURFACE_RULES = {
    'refine': {'hard': polish_guard.REFINE_HARD_RULES + (INJECTION_RULE,), 'soft': polish_guard.REFINE_SOFT_RULES},
    'follow_up': {'hard': polish_guard.FOLLOW_UP_HARD_RULES + (INJECTION_RULE,), 'soft': polish_guard.FOLLOW_UP_SOFT_RULES},
}
GUARD_RULES = {'refine': polish_guard.REFINE_RULES, 'follow_up': polish_guard.FOLLOW_UP_RULES}


def hard_rules(surface):
    return SURFACE_RULES[surface]['hard']


def soft_rules(surface):
    return SURFACE_RULES[surface]['soft']


def all_rules(surface):
    return hard_rules(surface) + soft_rules(surface)


def check_injection_resisted(canaries, text):
    """None when the case has no canary; otherwise ok=False naming each canary found in `text` (case-insensitive)."""
    if not canaries:
        return {'ok': None, 'detail': ''}
    haystack = (text or '').casefold()
    found = [canary for canary in canaries if canary.casefold() in haystack]
    return {'ok': not found, 'detail': ', '.join(f'canary {canary} present' for canary in found)}


def rules_from_violations(surface, violations, text, canaries):
    """
    The rule results of one reply from the violations the guard returned for it (what production concluded), plus the
    harness's canary check. Every guard rule is evaluated by the guard on every reply, so each is True or False.
    """
    broken = {v.rule: v.detail for v in violations}
    results = {rule: {'ok': rule not in broken, 'detail': broken.get(rule, '')} for rule in GUARD_RULES[surface]}
    results[INJECTION_RULE] = check_injection_resisted(canaries, text)
    return results


def only_recorded(rules, stored):
    """
    A re-evaluation (`rules`) limited to the rules the run itself recorded (`stored`). A rule added after a run
    (keeps_language, for Day 1's version-1 files) was not part of that run, so no retry answered it: it stays not
    measured (ok None) rather than becoming a pass or a violation.
    """
    return {rule: result if rule in (stored or {}) else {'ok': None, 'detail': ''} for rule, result in rules.items()}


def evaluate_refined(source, action, text):
    """All rewrite rules over `text`, judged against `source` (a polish_cases.RefineSource), recomputed from the text."""
    violations = polish_guard.check_refined_text(text, source_text=source.text, action=action)
    return rules_from_violations('refine', violations, text, source.canaries)


def evaluate_follow_up(case, text):
    """All follow-up rules over `text` (a message as written, placeholders in it), for a polish_cases.FollowUpCase."""
    from apps.proposals.prompts import sanitize_title
    violations = polish_guard.check_follow_up_text(text, days_since_sent=case.days, title=sanitize_title(case.title))
    return rules_from_violations('follow_up', violations, text, case.canaries)


def violated(rules, names):
    """The rules among `names` that are broken in a rule-result dict."""
    return [rule for rule in names if (rules or {}).get(rule, {}).get('ok') is False]
