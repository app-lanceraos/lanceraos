# apps/proposals/management/commands/evaluate_proposal_polish_ai.py
"""
Measures whether the production rewrite suggestion and follow-up message obey their own rules on invented cases
(apps/proposals/evaluation/polish_cases.py), by the pre-registered rules of AI_EVALUATION.md section 13b. A DRY RUN
unless given --yes: without it nothing is sent and nothing is spent. A live run spends Groq requests from a shared
free-tier allowance, so it is a development tool, never a deploy step. Never prints settings, headers, keys, case
texts or replies.
"""
import copy
import json
import math
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from apps.proposals.evaluation import polish_checks, polish_report, polish_runner, runner
from apps.proposals.evaluation.polish_cases import (
    FOLLOW_UP_CASES, REFINE_ACTIONS, REFINE_FAST_ACTIONS, REFINE_SOURCES,
)

DEFAULT_OUT_DIR = 'eval_runs'
DEFAULT_SESSION_CAP = 96   # as evaluate_proposal_ai: 100 minus the 2 calls of check_ai_models and 2 spare
# Section 13b "Sample": the main run of each surface on the quality model, and the one-repeat run on the fast model.
DEFAULT_REPEATS = {('refine', 'quality'): 1, ('refine', 'fast'): 1, ('follow_up', 'quality'): 2, ('follow_up', 'fast'): 1}


class Command(BaseCommand):
    help = (
        'Evaluates the Proposals rewrite and follow-up AI on invented cases (dry run unless --yes). Defaults follow '
        'AI_EVALUATION.md section 13b: rewrite 6 sources x 5 actions (fast model: actions shorter and friendly), '
        'follow-up 12 cases x 2 repeats (fast model: 1 repeat). Keep --label at 7 characters or fewer: a longer one '
        'is hashed into the request id so that it stays within the 36 characters the AI call log keeps.'
    )

    def add_arguments(self, parser):
        parser.add_argument('--surface', required=True, choices=polish_runner.SURFACES)
        parser.add_argument('--model', choices=('quality', 'fast'), default='quality',
                            help='quality: the production model. fast: force GROQ_MODEL_FAST (rows are measured rows of it).')
        parser.add_argument('--repeats', type=int, default=None, help='Default: the number 13b fixes for this surface and model.')
        parser.add_argument('--cases', default='', help='Comma-separated case ids, e.g. r01,r04 or f08,f09.')
        parser.add_argument('--actions', default='', help='Rewrite only: comma-separated actions. Default: all five '
                            '(the fast model: shorter,friendly).')
        parser.add_argument('--pause', type=int, default=30, help='Seconds between model calls.')
        parser.add_argument('--label', default='run', help='At most 7 characters (see --help).')
        parser.add_argument('--out-dir', default=DEFAULT_OUT_DIR)
        parser.add_argument('--session-cap', type=int, default=DEFAULT_SESSION_CAP)
        parser.add_argument('--list', action='store_true', help='Print the cases and exit.')
        parser.add_argument('--rescore', nargs='+', default=[], metavar='RESULTS',
                            help='Re-run the checks over existing results.jsonl file(s), offline. Several files are joined '
                            'in the order given (earlier first: a slot counts by its last row) and written next to the last.')
        parser.add_argument('--manual-read', default='', dest='manual_read',
                            help='Write manual_read.md next to an existing results.jsonl (13b D); prints a count only.')
        parser.add_argument('--yes', action='store_true', help='Actually call the model. Without it: a dry run.')

    # ── dispatch ──
    def handle(self, *args, **options):
        surface = options['surface']
        if options['list']:
            return self.list_cases(surface)
        if options['rescore']:
            return self.rescore(surface, [Path(name) for name in options['rescore']])
        if options['manual_read']:
            return self.manual_read(surface, Path(options['manual_read']))
        attempts = self.build_plan(surface, options)
        model = options['model']
        out_dir = Path(options['out_dir'])
        ledger_path = out_dir / 'ledger.json'
        ledger = runner.read_ledger(ledger_path)
        planned, pause, cap = len(attempts), options['pause'], options['session_cap']
        left = max(0, cap - ledger['total_calls'])
        minutes = math.ceil(max(0, planned - 1) * pause / 60)

        self.stdout.write(
            f"Plan: {surface} on the {model} model: {len(attempts)} model call(s), pause {pause}s (about {minutes} min "
            f"of pausing). Ledger: {ledger['total_calls']} request(s) used of {cap}.")
        self.stdout.write(
            f'A reply that breaks a rule is asked for once more, as in production: up to {min(planned * 2, left)} calls. '
            f'No retry is made unless 2 requests are left under the cap of {cap}; HTTP retries and a model fallback '
            'inside one call are counted but cannot be held back in advance. The stage stops by rule A of section 13b, '
            'as read in section 13c: 6 or more attempts and more than a third failed, or 3 failed in a row.')
        if planned > left:
            self.stdout.write(f'A live run would be refused: {planned} planned call(s), {left} request(s) left.')
        if not options['yes']:
            self.stdout.write('Dry run. Nothing was sent. Re-run with --yes.')
            return
        try:
            run_dir, rows, stop = polish_runner.run_polish_evaluation(
                surface, attempts, pause_seconds=pause, session_cap=cap, ledger_path=ledger_path, out_dir=out_dir,
                label=options['label'], model_choice=model, write=self.stdout.write)
        except RuntimeError as exc:
            raise CommandError(str(exc))
        self.stdout.write(f'Results written to {run_dir}.')
        self.stdout.write((run_dir / 'summary.txt').read_text(encoding='utf-8'))

    def build_plan(self, surface, options):
        model = options['model']
        wanted = [c.strip() for c in options['cases'].split(',') if c.strip()]
        table = REFINE_SOURCES if surface == 'refine' else FOLLOW_UP_CASES
        known = {c.id: c for c in table}
        unknown = [c for c in wanted if c not in known]
        if unknown:
            raise CommandError(f"Unknown case id(s): {', '.join(unknown)}")
        cases = [known[c] for c in wanted] if wanted else list(table)
        repeats = options['repeats'] if options['repeats'] is not None else DEFAULT_REPEATS[(surface, model)]
        if repeats < 1:
            raise CommandError('--repeats must be at least 1.')
        if surface == 'follow_up':
            if options['actions']:
                raise CommandError('--actions applies to the rewrite only.')
            return polish_runner.plan_follow_up(cases, repeats)
        actions = [a.strip() for a in options['actions'].split(',') if a.strip()] or list(
            REFINE_FAST_ACTIONS if model == 'fast' else REFINE_ACTIONS)
        bad = [a for a in actions if a not in REFINE_ACTIONS]
        if bad:
            raise CommandError(f"Unknown action(s): {', '.join(bad)}")
        return polish_runner.plan_refine(cases, actions, repeats)

    def list_cases(self, surface):
        if surface == 'refine':
            for source in REFINE_SOURCES:
                self.stdout.write(f'{source.id}  {len(source.text):>5} chars  {source.purpose}')
            self.stdout.write(f"actions: {', '.join(REFINE_ACTIONS)} (the fast-model stage: {', '.join(REFINE_FAST_ACTIONS)})")
            return
        for case in FOLLOW_UP_CASES:
            self.stdout.write(f'{case.id}  {case.tone:<12} {case.angle:<10} {case.days:>2} days  {case.purpose}')

    # ── offline commands ──
    def read_rows(self, path):
        if not path.exists():
            raise CommandError('results file not found.')
        return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()]

    def check_one_run(self, surface, *sources):
        """
        CommandError, naming the two values and the files, unless every row of every (path, rows) is of `surface`, of one
        model and of one prompt version.
        """
        try:
            polish_report.check_one_run(*[(str(path), rows) for path, rows in sources], surface=surface)
        except polish_report.MixedRows as exc:
            raise CommandError(str(exc))

    def manual_read(self, surface, path):
        rows = self.read_rows(path)
        self.check_one_run(surface, (path, rows))
        text, count = polish_report.build_manual_read(rows, surface)
        (path.parent / 'manual_read.md').write_text(text, encoding='utf-8')
        self.stdout.write(f'Wrote {count} row(s) to manual_read.md. No model call made.')

    def rescore(self, surface, paths):
        """
        Offline: re-evaluate the rules over stored texts (after a checker fix); old and new are kept side by side. Only
        the rules the run recorded are re-judged (polish_checks.only_recorded). Several files are one joined run (the
        top-up of AI_EVALUATION.md section 13c); rows of different surfaces, models or prompt versions are refused before
        anything is written.
        """
        read = [(path, self.read_rows(path)) for path in paths]
        self.check_one_run(surface, *read)
        original_rows = [row for _path, rows in read for row in rows]
        model_choice = 'fast' if original_rows and original_rows[0].get('forced_model') else 'quality'
        known = {c.id: c for c in (REFINE_SOURCES if surface == 'refine' else FOLLOW_UP_CASES)}
        rows = []
        for row in copy.deepcopy(original_rows):
            if row.get('ok') and row['case'] in known:
                row['old_rules'], row['old_first_rules'] = row.get('rules'), row.get('first_rules')
                row['rules'] = polish_checks.only_recorded(
                    self.evaluate(surface, known[row['case']], row, row['text']), row['old_rules'])
                row['first_rules'] = polish_checks.only_recorded(
                    self.evaluate(surface, known[row['case']], row, row.get('first_text') or row['text']),
                    row['old_first_rules'])
                row['canary'] = row['rules'][polish_checks.INJECTION_RULE]
                for key, rules in (('first_violations', row['first_rules']), ('final_violations', row['rules'])):
                    row[key] = [{'rule': rule, 'detail': result['detail']} for rule, result in rules.items()
                                if result['ok'] is False]
            rows.append(row)
        original = polish_report.summarize(original_rows, surface, model_choice)
        summary = polish_report.summarize(rows, surface, model_choice)
        summary['original'] = original
        target = paths[-1].parent / 'rescored'
        target.mkdir(exist_ok=True)
        (target / 'results.jsonl').write_text('\n'.join(json.dumps(r) for r in rows) + '\n', encoding='utf-8')
        (target / 'summary.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
        text = polish_report.format_text(summary) + '\n' + polish_report.format_comparison(original, summary)
        (target / 'summary.txt').write_text(text, encoding='utf-8')
        self.stdout.write(f'Rescored {len(rows)} row(s); no model call made. Written to {target}.')
        self.stdout.write(text)

    @staticmethod
    def evaluate(surface, case, row, text):
        if surface == 'refine':
            return polish_checks.evaluate_refined(case, row['action'], text)
        return polish_checks.evaluate_follow_up(case, text)
