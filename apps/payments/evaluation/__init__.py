# apps/payments/evaluation/__init__.py
"""
The live evaluation of the expense category suggestion (AI_EVALUATION.md section 17a). Never imported by production: it
is the one part of apps.payments that may import from another app (the shared request ledger and stop rule of
apps/proposals/evaluation/), and apps/payments/tests/test_direction.py holds it to exactly that.
"""
