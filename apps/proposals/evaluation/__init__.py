# apps/proposals/evaluation/__init__.py
"""
Evaluation harnesses for the Proposals AI. Development tooling, never imported by request code.
Generation: `python manage.py evaluate_proposal_ai`. Rewrite suggestion and follow-up message:
`python manage.py evaluate_proposal_polish_ai --surface refine|follow_up`. Both are a dry run unless given --yes; the decision
rules are in AI_EVALUATION.md (section 13b for the second).
"""
