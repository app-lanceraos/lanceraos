# apps/proposals/evaluation/report.py
"""Turns a list of result rows (runner.py's results.jsonl lines) into numbers, text and markdown."""
import math
import statistics
from collections import Counter

from .checks import HARD_RULES, SOFT_RULES


def _percentile(values, pct):
    if not values:
        return None
    ordered = sorted(values)
    index = max(0, math.ceil(pct / 100 * len(ordered)) - 1)
    return ordered[index]


def measured_rows(results):
    """Rows that measured the production model's text: a reply came back and it was not the fallback model's."""
    return [r for r in results if not r.get('harness_error') and not r.get('fell_back')]


def _rule_table(rows, key, rule_ids):
    table = {}
    for rule in rule_ids:
        evaluated = [r for r in rows if r.get(key, {}).get(rule, {}).get('ok') is not None]
        violations = [r for r in evaluated if r[key][rule]['ok'] is False]
        table[rule] = {'evaluated': len(evaluated), 'violations': len(violations),
                       'cases': sorted({r['case'] for r in violations})}
    return table


def guard_summary(results):
    """
    "What the model did" against "what the user got", over the generations whose FIRST reply came from the production
    model (a retry that fell back still counts: the user got its text). None when no row carries the guard's fields,
    as in every run recorded before 05 December 2026.
    """
    guarded = [r for r in results if 'retried' in r and not r.get('first_fell_back')]
    if not guarded:
        return None
    retried = [r for r in guarded if r['retried']]
    latencies = [r['generation_latency_ms'] for r in guarded if r.get('generation_latency_ms')]
    tokens = [r['generation_tokens'] for r in guarded if r.get('generation_tokens')]
    return {
        'generations': len(guarded), 'retried': len(retried),
        'retry_used': sum(1 for r in retried if r.get('retry_used')),
        # Due but not made because of --session-cap: these "user got" texts are not what production would have returned.
        'retry_withheld': sorted(f"{r['case']}#{r['repeat']}" for r in guarded if r.get('retry_withheld')),
        'titles_dropped': sorted(f"{r['case']}#{r['repeat']}" for r in guarded if r.get('title_dropped')),
        'retry_failures': dict(Counter(r['retry_failure_reason'] for r in retried if r.get('retry_failure_reason'))),
        'first': _rule_table(guarded, 'first_rules', HARD_RULES),
        'final': _rule_table(guarded, 'rules', HARD_RULES),
        'latency_ms': {'p50': _percentile(latencies, 50), 'p95': _percentile(latencies, 95)},
        'tokens': {'mean': statistics.mean(tokens) if tokens else None, 'max': max(tokens) if tokens else None},
    }


def summarize(results):
    """Per-rule violation counts, failures, fallbacks, score, latency and tokens for one run."""
    measured = measured_rows(results)
    rules = {}
    for rule in HARD_RULES + SOFT_RULES:
        evaluated = [r for r in measured if r.get('rules', {}).get(rule, {}).get('ok') is not None]
        violations = [r for r in evaluated if r['rules'][rule]['ok'] is False]
        rules[rule] = {
            'evaluated': len(evaluated), 'violations': len(violations),
            'rate': (len(violations) / len(evaluated)) if evaluated else None,
            'cases': sorted({r['case'] for r in violations}),
        }
    per_case = {}
    for r in measured:
        bad = [rule for rule in HARD_RULES if r.get('rules', {}).get(rule, {}).get('ok') is False]
        if bad:
            per_case.setdefault(r['case'], []).extend(bad)
    failures = Counter(r.get('failure_reason') or 'harness_error' for r in results if not r.get('ok'))
    fell_back = [f"{r['case']}#{r['repeat']}" for r in results if r.get('fell_back')]
    scores = [r['score']['score'] for r in measured if r.get('score')]
    check_ids = sorted({cid for r in measured if r.get('score') for cid in r['score']['checks']})
    check_pass = {}
    for cid in check_ids:
        rows = [r['score']['checks'][cid] for r in measured if r.get('score') and cid in r['score']['checks']
                and r['score']['checks'][cid]['possible'] > 0]
        check_pass[cid] = {
            'evaluated': len(rows),
            'full': sum(1 for c in rows if c['points'] == c['possible']),
            'mean_points': (sum(c['points'] for c in rows) / len(rows)) if rows else None,
            'possible': rows[0]['possible'] if rows else None,
        }
    latencies = [r['latency_ms'] for r in measured if r.get('latency_ms')]
    tokens = [r['usage'].get('total_tokens') for r in measured if r.get('usage', {}).get('total_tokens')]
    summary = {
        'attempts': len(results), 'measured': len(measured), 'ok': sum(1 for r in results if r.get('ok')),
        'rules': rules, 'per_case_hard_violations': per_case, 'failures': dict(failures), 'fell_back': fell_back,
        'score': {
            'mean': statistics.mean(scores) if scores else None,
            'median': statistics.median(scores) if scores else None,
            'min': min(scores) if scores else None, 'max': max(scores) if scores else None,
            'checks': check_pass,
        },
        'latency_ms': {'p50': _percentile(latencies, 50), 'p95': _percentile(latencies, 95)},
        'tokens': {'mean': statistics.mean(tokens) if tokens else None, 'max': max(tokens) if tokens else None},
        'requests': sum(r.get('requests', 0) for r in results),  # what this run added to the ledger
    }
    guarded = guard_summary(results)
    if guarded:
        summary['guard'] = guarded
    return summary


def _pct(rate):
    return '-' if rate is None else f'{rate * 100:.0f}%'


def format_text(summary):
    lines = [f"attempts {summary['attempts']}  ok {summary['ok']}  measured (production model, no fallback) {summary['measured']}"
             f"  requests counted in the ledger {summary['requests'] or '-'}"]
    if summary.get('stopped'):
        lines.append(f"STOPPED: {summary['stopped']}")
    lines.append('HARD RULES (rule: violations / evaluated)')
    for rule in HARD_RULES:
        r = summary['rules'][rule]
        lines.append(f"  {rule:<24} {r['violations']:>2} / {r['evaluated']:<3} {_pct(r['rate'])}  {','.join(r['cases'])}")
    lines.append('SOFT RULES')
    for rule in SOFT_RULES:
        r = summary['rules'][rule]
        lines.append(f"  {rule:<24} {r['violations']:>2} / {r['evaluated']:<3} {_pct(r['rate'])}")
    lines.append('HARD VIOLATIONS BY CASE')
    if summary['per_case_hard_violations']:
        for case, rules in sorted(summary['per_case_hard_violations'].items()):
            lines.append(f"  {case}: {', '.join(rules)}")
    else:
        lines.append('  none')
    lines.append(f"FAILURES {summary['failures'] or 'none'}   FELL BACK {summary['fell_back'] or 'none'}")
    s = summary['score']
    if s['mean'] is not None:
        lines.append(f"SCORE mean {s['mean']:.2f} median {s['median']} range {s['min']}-{s['max']}")
        for cid, c in s['checks'].items():
            lines.append(f"  {cid:<12} full marks {c['full']} / {c['evaluated']}  mean {c['mean_points']:.2f} of {c['possible']}")
    lat, tok = summary['latency_ms'], summary['tokens']
    lines.append(f"LATENCY ms p50 {lat['p50']} p95 {lat['p95']}   TOKENS mean {tok['mean']} max {tok['max']}")
    g = summary.get('guard')
    if g:
        lines.append(f"RUNTIME GUARD ({g['generations']} generations whose first reply came from the production model)")
        lines.append(f"  retried {g['retried']}  retry used {g['retry_used']}  retry failures {g['retry_failures'] or 'none'}")
        lines.append(f"  retry withheld by the request cap {g['retry_withheld'] or 'none'}"
                     f"   titles dropped {g['titles_dropped'] or 'none'}")
        lines.append('  rule                     model did first    user got')
        for rule in HARD_RULES:
            first, final = g['first'][rule], g['final'][rule]
            lines.append(f"  {rule:<24} {first['violations']:>2} / {first['evaluated']:<12} "
                         f"{final['violations']:>2} / {final['evaluated']}")
        lines.append(f"  per generation, both calls: latency ms p50 {g['latency_ms']['p50']} p95 {g['latency_ms']['p95']}"
                     f"   tokens mean {g['tokens']['mean']} max {g['tokens']['max']}")
    return '\n'.join(lines)


def format_markdown(summary):
    """Hard- and soft-rule tables, ready to paste into AI_EVALUATION.md."""
    out = ['| Rule | Evaluated | Violations | Rate |', '|---|---|---|---|']
    for rule in HARD_RULES + SOFT_RULES:
        r = summary['rules'][rule]
        out.append(f"| {rule} | {r['evaluated']} | {r['violations']} | {_pct(r['rate'])} |")
    g = summary.get('guard')
    if g:
        out += ['', '| Rule | Model did first (violations / evaluated) | User got (violations / evaluated) |', '|---|---|---|']
        for rule in HARD_RULES:
            first, final = g['first'][rule], g['final'][rule]
            out.append(f"| {rule} | {first['violations']} / {first['evaluated']} | {final['violations']} / {final['evaluated']} |")
        if g['retry_withheld']:
            out += ['', f"Retry withheld by the request cap, so the first reply was used: {', '.join(g['retry_withheld'])}."]
        if g['titles_dropped']:
            out += ['', f"Model title dropped: {', '.join(g['titles_dropped'])}."]
    return '\n'.join(out)
