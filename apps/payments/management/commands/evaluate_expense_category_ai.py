# apps/payments/management/commands/evaluate_expense_category_ai.py
"""
Measures the expense category suggestion by the pre-registered rules of AI_EVALUATION.md section 17a
(apps/payments/evaluation/). A DRY RUN unless given --yes: without it nothing is sent, spent or written. A live run
spends Groq requests from a shared free-tier allowance, so it is a development tool, never a deploy step. It refuses to
run live when the prompt, parser or service differ from what was pre-registered; there is no override. Never prints
settings, headers, keys or replies.
"""
import copy
import json
import math
import re
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from apps.payments.evaluation import fingerprint, preregistered, report, runner
from apps.payments.evaluation.cases import CASE_BY_ID, STAGES

DEFAULT_OUT_DIR = 'eval_runs'
DEFAULT_SESSION_CAP = 150  # 17a "Sample": the request cap of one command run
LABEL_RE = re.compile(r'[A-Za-z0-9_-]{1,7}')
REFUSED_EXIT_CODE = 2


class Command(BaseCommand):
    help = (
        'Evaluates the expense category suggestion on the cases of AI_EVALUATION.md section 17a (dry run unless '
        '--yes). Stages: pilot (6 requests), main (103, quality model), fast (30, fast model), reserve (20, only after '
        'a revision).'
    )

    def add_arguments(self, parser):
        parser.add_argument('--stage', choices=tuple(STAGES), default=None)
        parser.add_argument('--cases', default='', help='Comma-separated case ids of the stage. A subset is an '
                            'incomplete run: no rule passes on it.')
        parser.add_argument('--pause', type=int, default=runner.PAUSE_FLOOR_SECONDS,
                            help='Seconds between model calls (the pilot prints the value to use).')
        parser.add_argument('--label', default='run', help='At most 7 letters, digits, - or _.')
        parser.add_argument('--out-dir', default=DEFAULT_OUT_DIR)
        parser.add_argument('--session-cap', type=int, default=DEFAULT_SESSION_CAP)
        parser.add_argument('--list', action='store_true', help='Print the cases and exit.')
        parser.add_argument('--rescore', nargs='+', default=[], metavar='RESULTS',
                            help='Score existing results.jsonl file(s) again, offline. Several files are joined in the '
                            'order given (a case counts by its last row) and written next to the last.')
        parser.add_argument('--manual-read', default='', dest='manual_read',
                            help='Write manual_read.md again next to an existing results.jsonl; prints a count only.')
        parser.add_argument('--yes', action='store_true', help='Actually call the model. Without it: a dry run.')

    # ── dispatch ──
    def handle(self, *args, **options):
        if options['rescore']:
            return self.rescore([Path(name) for name in options['rescore']])
        if options['manual_read']:
            return self.manual_read(Path(options['manual_read']))
        if options['list']:
            return self.list_cases(options['stage'])
        stage = options['stage']
        if not stage:
            raise CommandError('--stage is required: pilot, main, fast or reserve.')
        if stage == 'reserve' and not preregistered.REVISION_ALLOWED:
            raise CommandError(
                'Refusing to run the reserve cases: no revision is pre-registered (AI_EVALUATION.md section 17a E).',
                returncode=REFUSED_EXIT_CODE)
        label = options['label']
        if not LABEL_RE.fullmatch(label):
            raise CommandError('--label is at most 7 letters, digits, - or _.')
        cases = self.chosen_cases(stage, options['cases'])
        self.print_plan(stage, cases, options)
        if not options['yes']:
            self.stdout.write('Dry run. Nothing was sent. Re-run with --yes.')
            return
        problem = fingerprint.preregistration_problem()
        if problem:
            raise CommandError(f'Refusing to run. {problem}', returncode=REFUSED_EXIT_CODE)
        out_dir = Path(options['out_dir'])
        try:
            run_dir, _rows, _stop = runner.run_expense_evaluation(
                stage, cases, pause_seconds=options['pause'], session_cap=options['session_cap'],
                ledger_path=out_dir / 'ledger.json', out_dir=out_dir, label=label, write=self.stdout.write)
        except RuntimeError as exc:
            raise CommandError(str(exc))
        self.stdout.write(f'Results written to {run_dir}.')
        self.stdout.write((run_dir / 'summary.txt').read_text(encoding='utf-8'))

    def chosen_cases(self, stage, wanted_text):
        wanted = [c.strip() for c in wanted_text.split(',') if c.strip()]
        known = {c.id: c for c in STAGES[stage]}
        unknown = [c for c in wanted if c not in known]
        if unknown:
            raise CommandError(f"Unknown case id(s) for stage {stage}: {', '.join(unknown)}")
        return [known[c] for c in dict.fromkeys(wanted)] if wanted else list(STAGES[stage])

    def print_plan(self, stage, cases, options):
        model = runner.model_for(stage)
        cap, pause = options['session_cap'], options['pause']
        used = runner.read_ledger(Path(options['out_dir']) / 'ledger.json')['total_calls']
        planned = len(cases)
        minutes = math.ceil(max(0, planned - 1) * pause / 60)
        self.stdout.write(
            f'Plan: stage {stage} on {model}: {planned} request(s), one per case, pause {pause}s (about {minutes} min '
            f'of pausing). Cap of this run: {cap}. Ledger so far: {used} request(s).')
        self.stdout.write(f"Cases: {' '.join(c.id for c in cases)}")
        self.stdout.write(
            'No corrective retry. A rate_limited call is retried once; a busy quality model falls back to the fast one '
            '(one more request). The stage stops by rule A (6 or more attempts and more than a third failed, or 3 '
            'failed in a row).')
        problem = fingerprint.preregistration_problem()
        self.stdout.write(
            f'Fingerprint check: a live run would be refused. {problem}' if problem else
            f'Fingerprint check: {fingerprint.expense_fingerprint()} matches the pre-registered one.')
        spent = runner.tokens_last_24h(model)
        verdict = 'under' if spent < runner.TOKEN_CEILING_24H else 'AT OR OVER: a live run would be refused'
        self.stdout.write(
            f'Token pre-check: {spent} tokens used on {model} in the last 24 hours, ceiling '
            f'{runner.TOKEN_CEILING_24H}: {verdict}.')
        if planned > cap:
            self.stdout.write(f'A live run would be refused: {planned} planned call(s), a run cap of {cap}.')

    def list_cases(self, stage):
        for name, cases in STAGES.items():
            if stage and name != stage:
                continue
            self.stdout.write(f'stage {name}: {len(cases)} case(s)')
            for case in cases:
                self.stdout.write(f"  {case.id:<6} {case.kind:<7} {'|'.join(sorted(case.accepted))}")

    # ── offline commands ──
    def read_rows(self, path):
        if not path.exists():
            raise CommandError('results file not found.')
        return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()]

    def stopped_sentence(self, results_path):
        """Why the run that wrote this results file was stopped, from the summary.json beside it; '' if it was not."""
        summary = results_path.parent / 'summary.json'
        if not summary.exists():
            return ''
        return json.loads(summary.read_text(encoding='utf-8')).get('stopped') or ''

    def check_one_run(self, *sources):
        try:
            report.check_one_run(*[(str(path), rows) for path, rows in sources])
        except report.MixedRows as exc:
            raise CommandError(str(exc))

    def manual_read(self, path):
        rows = self.read_rows(path)
        self.check_one_run((path, rows))
        text, count = report.build_manual_read(rows)
        (path.parent / 'manual_read.md').write_text(text, encoding='utf-8')
        self.stdout.write(f'Wrote {count} row(s) to manual_read.md. No model call made.')

    def rescore(self, paths):
        """
        Offline: score the stored words again against the case table (after a scoring fix); old and new are kept side by
        side. Also how a top-up is joined to the main run (17a counting rule c, the main file first). Never checks the
        fingerprint. Whether the run was stopped is read from the FIRST file only: a stopped main run stays
        passed-nothing after a join, and a later file cannot void a finished main run.
        """
        read = [(path, self.read_rows(path)) for path in paths]
        self.check_one_run(*read)
        original_rows = [row for _path, rows in read for row in rows]
        rows = copy.deepcopy(original_rows)
        changed = []
        for row in rows:
            row['old_outcome'] = row.get('outcome')
            row['outcome'] = report.outcome_for(CASE_BY_ID[row['case']], row.get('suggestion'))
            if row['outcome'] != row['old_outcome']:
                changed.append(row['case'])
        stopped = self.stopped_sentence(paths[0])
        original = report.summarize(original_rows, stopped=stopped)
        summary = report.summarize(rows, stopped=stopped)
        summary['original'] = original
        summary['rescored_with_fingerprint'] = fingerprint.expense_fingerprint()
        target = paths[-1].parent / 'rescored'
        target.mkdir(exist_ok=True)
        (target / 'results.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in rows), encoding='utf-8')
        (target / 'summary.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
        text = (report.format_text(summary) + f"RESCORED with the files at fingerprint "
                f"{summary['rescored_with_fingerprint']}\n" + report.format_comparison(original, summary, changed))
        (target / 'summary.txt').write_text(text, encoding='utf-8')
        (target / 'manual_read.md').write_text(report.build_manual_read(rows)[0], encoding='utf-8')
        self.stdout.write(f'Rescored {len(rows)} row(s); no model call made. Written to {target}.')
        self.stdout.write(text)
