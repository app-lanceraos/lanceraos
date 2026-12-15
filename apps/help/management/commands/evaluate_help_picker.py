# apps/help/management/commands/evaluate_help_picker.py
"""
Measures the Help guide picker by the pre-registered rules of AI_EVALUATION.md section 19a (apps/help/picker_eval/). A DRY
RUN unless given --yes: without it nothing is sent, spent or written. A live run spends Groq requests from a shared free-tier
allowance, so it is a development tool, never a deploy step. It refuses to run live when the prompt, the picker or the
question set differ from what was pre-registered, or when the guide index is not the evaluated one; there is no override.
stdout never carries a reply, a picked guide id, a setting, a header or a key.
"""
import json
import re
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.test import override_settings

from apps.help.picker_eval import fingerprint, report, runner
from apps.help.picker_eval.cases import CASES, PILOT

DEFAULT_OUT_DIR = 'eval_runs'
DEFAULT_SESSION_CAP = 75
DEFAULT_PAUSE = 30
LABEL_RE = re.compile(r'[A-Za-z0-9_-]{1,7}')
REFUSED_EXIT_CODE = 2


class Command(BaseCommand):
    help = ('Evaluates the Help guide picker on the questions of AI_EVALUATION.md section 19a (dry run unless --yes). '
            'Stages: pilot (3 requests), main (60 requests).')

    def add_arguments(self, parser):
        parser.add_argument('--stage', choices=('pilot', 'main'), default=None)
        parser.add_argument('--model', choices=runner.MODEL_CHOICES, default='fast')
        parser.add_argument('--cases', default='', help='Comma-separated case ids of the stage. A subset is an incomplete '
                            'run: no rule is decided on it until the rows are joined with --rescore.')
        parser.add_argument('--pause', type=int, default=DEFAULT_PAUSE, help='Seconds between model requests.')
        parser.add_argument('--label', default='run', help='At most 7 letters, digits, - or _.')
        parser.add_argument('--out-dir', default=DEFAULT_OUT_DIR)
        parser.add_argument('--session-cap', type=int, default=DEFAULT_SESSION_CAP,
                            help='Hard ceiling on model requests in this invocation.')
        parser.add_argument('--list', action='store_true', help='Print the case ids and kinds and exit.')
        parser.add_argument('--rescore', nargs='+', default=[], metavar='RESULTS',
                            help='Score existing results.jsonl file(s) again, offline. Several files are joined in the order '
                            'given (a case counts by its last row; the main file first) and written next to the last.')
        parser.add_argument('--picks', nargs='+', default=[], metavar='RESULTS',
                            help='Offline: write picks.md next to the last results.jsonl given (library ids only).')
        parser.add_argument('--yes', action='store_true', help='Actually call the model. Without it: a dry run.')

    # ── dispatch ──
    def handle(self, *args, **options):
        if options['rescore']:
            return self.rescore([Path(name) for name in options['rescore']])
        if options['picks']:
            return self.picks([Path(name) for name in options['picks']])
        if options['list']:
            return self.list_cases(options['stage'])
        stage = options['stage']
        if not stage:
            raise CommandError('--stage is required: pilot or main.')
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
            # The global switch is forced on for this process only, like the other evaluations; the picker's own
            # HELP_PICKER_ENABLED flag is not read here (the harness calls the picker, not the service).
            with override_settings(AI_ENABLED=True):
                run_dir, _rows, _stop = runner.run_picker_evaluation(
                    stage, cases, model_choice=options['model'], pause_seconds=options['pause'],
                    session_cap=options['session_cap'], out_dir=out_dir, label=label, write=self.stdout.write)
        except RuntimeError as exc:
            raise CommandError(str(exc))
        self.stdout.write(f'Results written to {run_dir}.')
        self.stdout.write((run_dir / 'summary.txt').read_text(encoding='utf-8'))

    def chosen_cases(self, stage, wanted_text):
        pool = {case['id']: case for case in (PILOT if stage == 'pilot' else CASES)}
        wanted = [name.strip() for name in wanted_text.split(',') if name.strip()]
        unknown = [name for name in wanted if name not in pool]
        if unknown:
            raise CommandError(f"Unknown case id(s) for stage {stage}: {', '.join(unknown)}")
        return [pool[name] for name in dict.fromkeys(wanted)] if wanted else list(pool.values())

    def print_plan(self, stage, cases, options):
        model = runner.model_for(options['model'])
        cap, pause = options['session_cap'], options['pause']
        planned = len(cases)
        self.stdout.write(
            f"Plan: stage {stage} on {model} ({options['model']}): {planned} request(s), one per question, pause {pause}s "
            f"(about {runner.minutes_of_pausing(planned, pause)} min of pausing). Cap of this run: {cap}.")
        self.stdout.write(f"Cases: {' '.join(case['id'] for case in cases)}")
        self.stdout.write('The picker is asked on every question (the search gate is not consulted). No model fallback. '
                          'No request is repeated by this run; a rate_limited or model_unavailable request is run once '
                          'more by a separate --cases run (19a B.d). Four failed requests in a row stop the stage.')
        problem = fingerprint.preregistration_problem()
        self.stdout.write(f'Fingerprint check: a live run would be refused. {problem}' if problem else
                          f'Fingerprint check: {fingerprint.picker_fingerprint()} matches the pre-registered one. '
                          f'Index version {runner.picker.INDEX_VERSION} matches the evaluated one.')
        spent = runner.tokens_last_24h(model)
        verdict = 'under' if spent < runner.TOKEN_CEILING_24H else 'AT OR OVER: a live run would be refused'
        self.stdout.write(f'Token pre-check: {spent} tokens used on {model} in the last 24 hours, ceiling '
                          f'{runner.TOKEN_CEILING_24H}: {verdict}.')
        if planned > cap:
            self.stdout.write(f'A live run would be refused: {planned} planned request(s), a run cap of {cap}.')

    def list_cases(self, stage):
        groups = (('pilot', PILOT), ('main', CASES))
        for name, cases in groups:
            if stage and name != stage:
                continue
            self.stdout.write(f'stage {name}: {len(cases)} case(s)')
            for case in cases:
                self.stdout.write(f"  {case['id']:<5} {case.get('kind', 'pilot')}")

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

    def joined(self, paths):
        read = [(str(path), self.read_rows(path)) for path in paths]
        try:
            report.check_one_run(*read)
        except report.MixedRows as exc:
            raise CommandError(str(exc))
        return [row for _name, rows in read for row in rows]

    def rescore(self, paths):
        """
        Offline: score one or more results files again. Several files are joined in the order given, the main file first
        (19a B.d), the last row of a case winning. Whether the stage was stopped is read from the FIRST file only.
        """
        rows = self.joined(paths)
        summary = report.summarize(rows, stopped=self.stopped_sentence(paths[0]))
        target = paths[-1].parent / 'rescored'
        target.mkdir(exist_ok=True)
        (target / 'results.jsonl').write_text(''.join(json.dumps(row) + '\n' for row in rows), encoding='utf-8')
        (target / 'summary.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
        text = report.format_text(summary)
        (target / 'summary.txt').write_text(text, encoding='utf-8')
        self.stdout.write(f'Scored {len(rows)} row(s); no model call made. Written to {target}.')
        self.stdout.write(text)

    def picks(self, paths):
        rows = self.joined(paths)
        target = paths[-1].parent / 'picks.md'
        target.write_text(report.build_picks(rows), encoding='utf-8')
        self.stdout.write(f'Wrote {target}. No model call made.')
