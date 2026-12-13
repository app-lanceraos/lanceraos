# apps/invoices/management/commands/evaluate_reminder_draft_ai.py
"""
Measures the overdue-invoice reminder draft by the pre-registered rules of AI_EVALUATION.md section 16a
(apps/invoices/evaluation/). A DRY RUN unless given --yes: without it nothing is sent, spent or written. A live run
spends Groq requests from a shared free-tier allowance, so it is a development tool, never a deploy step. It refuses to
run live when the prompt, guard or service differ from what was pre-registered; there is no override. Never prints
settings, headers, keys or replies.
"""
import copy
import json
import math
import re
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from apps.invoices.evaluation import fingerprint, report, runner
from apps.invoices.evaluation.cases import STAGES
from apps.invoices.guard import check_reminder_text

DEFAULT_OUT_DIR = 'eval_runs'
DEFAULT_SESSION_CAP = 96  # the same as the proposals evaluations
LABEL_RE = re.compile(r'[A-Za-z0-9_-]{1,7}')
REFUSED_EXIT_CODE = 2


class Command(BaseCommand):
    help = (
        'Evaluates the reminder-draft AI on the cases of AI_EVALUATION.md section 16a (dry run unless --yes). Stages: '
        'pilot (6 requests), main (42 requests, quality model), fast (12 requests, fast model).'
    )

    def add_arguments(self, parser):
        parser.add_argument('--stage', choices=tuple(STAGES), default=None)
        parser.add_argument('--cases', default='', help='Comma-separated case ids of the stage. A subset is an '
                            'incomplete run: no rule passes on it.')
        parser.add_argument('--pause', type=int, default=30, help='Seconds between model calls (the pilot prints '
                            'the value to use).')
        parser.add_argument('--label', default='run', help='At most 7 letters, digits, - or _.')
        parser.add_argument('--out-dir', default=DEFAULT_OUT_DIR)
        parser.add_argument('--session-cap', type=int, default=DEFAULT_SESSION_CAP)
        parser.add_argument('--list', action='store_true', help='Print the cases and exit.')
        parser.add_argument('--rescore', nargs='+', default=[], metavar='RESULTS',
                            help='Re-run the guard over existing results.jsonl file(s), offline. Several files are '
                            'joined in the order given (a case counts by its last row) and written next to the last.')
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
            raise CommandError('--stage is required: pilot, main or fast.')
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
            run_dir, _rows, _stop = runner.run_reminder_evaluation(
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
        planned, left = len(cases), max(0, cap - used)
        minutes = math.ceil(max(0, planned - 1) * pause / 60)
        self.stdout.write(
            f'Plan: stage {stage} on {model}: {planned} model call(s), pause {pause}s (about {minutes} min of '
            f'pausing). Ledger: {used} request(s) used of the cap {cap}.')
        self.stdout.write(f"Cases: {' '.join(c.id for c in cases)}")
        self.stdout.write(
            f'A reply that breaks a rule is asked for once more, as in production: up to {min(planned * 2, left)} '
            f'calls. No retry is made unless 2 requests are left under the cap. The stage stops by rule A (6 or more '
            'attempts and more than a third failed, or 3 failed in a row).')
        problem = fingerprint.preregistration_problem()
        self.stdout.write(
            f'Fingerprint check: a live run would be refused. {problem}' if problem else
            f'Fingerprint check: {fingerprint.reminder_fingerprint()} matches the pre-registered one.')
        spent = runner.tokens_last_24h(model)
        verdict = 'under' if spent < runner.TOKEN_CEILING_24H else 'AT OR OVER: a live run would be refused'
        self.stdout.write(
            f'Token pre-check: {spent} tokens used on {model} in the last 24 hours, ceiling '
            f'{runner.TOKEN_CEILING_24H}: {verdict}.')
        if planned > left:
            self.stdout.write(f'A live run would be refused: {planned} planned call(s), {left} request(s) left.')

    def list_cases(self, stage):
        for name, cases in STAGES.items():
            if stage and name != stage:
                continue
            self.stdout.write(f'stage {name}: {len(cases)} case(s)')
            for case in cases:
                self.stdout.write(
                    f'  {case.id:<10} {case.days:>2} days  {case.tone:<12} {case.channel:<8} {case.angle}')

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
        Offline: re-run the guard over the stored texts (after a checker fix); old and new are kept side by side. Only
        the rules the run recorded are re-judged. Never checks the fingerprint: a fix changes it, and 16a G asks for
        exactly this. Whether the run was stopped is read from the FIRST file only (the main run's, 16a-1 note 3): a
        stopped main run stays passed-nothing after a join, and a later file cannot void a finished main run.
        """
        read = [(path, self.read_rows(path)) for path in paths]
        self.check_one_run(*read)
        original_rows = [row for _path, rows in read for row in rows]
        rows = copy.deepcopy(original_rows)
        for row in rows:
            if not row.get('ok'):
                continue
            for text_key, rules_key, list_key in (
                    ('first_text', 'first_rules', 'first_violations'), ('text', 'rules', 'final_violations')):
                old = row.get(rules_key) or {}
                found = {v.rule: v.detail for v in check_reminder_text(
                    row[text_key], days_overdue=row['days'], channel=row['channel'])}
                row[f'old_{rules_key}'] = old
                row[rules_key] = {r: {'ok': r not in found, 'detail': found.get(r, '')} for r in old}
                row[list_key] = [{'rule': r, 'detail': found[r]} for r in old if r in found]
        stopped = self.stopped_sentence(paths[0])
        original = report.summarize(original_rows, stopped=stopped)
        summary = report.summarize(rows, stopped=stopped)
        summary['original'] = original
        summary['rescored_with_fingerprint'] = fingerprint.reminder_fingerprint()
        target = paths[-1].parent / 'rescored'
        target.mkdir(exist_ok=True)
        (target / 'results.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in rows), encoding='utf-8')
        (target / 'summary.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
        text = (report.format_text(summary) + f"RESCORED with the files at fingerprint "
                f"{summary['rescored_with_fingerprint']}\n" + report.format_comparison(original, summary))
        (target / 'summary.txt').write_text(text, encoding='utf-8')
        (target / 'manual_read.md').write_text(report.build_manual_read(rows)[0], encoding='utf-8')
        self.stdout.write(f'Rescored {len(rows)} row(s); no model call made. Written to {target}.')
        self.stdout.write(text)
