# apps/proposals/evaluation/stop_rule.py
"""
Stop rule A of AI_EVALUATION.md section 13b, as it is READ in section 13c (the dated note of 06 December 2026, written
before any live request): a stage stops when it has at least STOP_MIN_ATTEMPTS attempts behind it and more than a third of
them have failed, or when STOP_CONSECUTIVE_FAILURES attempts in a row have failed, whatever the count. The literal wording
of 13b A stops a stage on its first failed attempt (1 of 1 is more than a third), which was never its purpose.

ONE implementation for the polish runner and the generation runner, so the numbers exist in one place. An attempt (a
slot) has FAILED when its last row is not ok: a rate_limited result that the one recorded wait recovered leaves an ok last
row, an unrecovered one and a harness_error do not. A usable reply resets the run of consecutive failures.

Pure: no Django, no I/O, and the sentence it returns carries counts only, never a case's text.
"""

STOP_MIN_ATTEMPTS = 6
STOP_CONSECUTIVE_FAILURES = 3


class StopRuleA:
    """Feed it one finished attempt at a time with record(); it answers '' or the sentence that says why to stop."""

    def __init__(self):
        self.completed = 0
        self.failed = 0
        self.consecutive = 0

    def record(self, ok):
        self.completed += 1
        if ok:
            self.consecutive = 0
        else:
            self.failed += 1
            self.consecutive += 1
        return self.reason()

    def reason(self):
        clauses = []
        if self.consecutive >= STOP_CONSECUTIVE_FAILURES:
            clauses.append(f'{self.consecutive} attempts in a row failed (clause 2: {STOP_CONSECUTIVE_FAILURES} in a row)')
        if self.completed >= STOP_MIN_ATTEMPTS and self.failed * 3 > self.completed:
            clauses.append(f'{self.failed} of {self.completed} attempts so far failed '
                           f'(clause 1: more than a third, with at least {STOP_MIN_ATTEMPTS} attempts behind it)')
        if not clauses:
            return ''
        return 'Stopped by rule A of AI_EVALUATION.md section 13b, as read in section 13c: ' + '; '.join(clauses) + '.'
