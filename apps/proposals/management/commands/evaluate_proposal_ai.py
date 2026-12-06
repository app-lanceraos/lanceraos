# apps/proposals/management/commands/evaluate_proposal_ai.py
"""
Measures whether the production proposal-generation path obeys its own hard rules on 12 invented job posts
(apps/proposals/evaluation). A DRY RUN unless given --yes: without it nothing is sent and nothing is spent. A live
run spends Groq requests from a shared free-tier allowance, so it is a development tool, never a deploy step.
Never prints settings, headers, keys, proposal text or raw replies.
"""
import json
import math
from dataclasses import asdict
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.proposals import guard
from apps.proposals.evaluation import checks, report, runner
from apps.proposals.evaluation.cases import CASES

DEFAULT_OUT_DIR = 'eval_runs'
DEFAULT_SESSION_CAP = 96   # 100 minus the 2 calls of check_ai_models and 2 spare


class Command(BaseCommand):
    help = 'Evaluates the Proposals AI on 12 invented cases (dry run unless --yes).'

    def add_arguments(self, parser):
        parser.add_argument('--yes', action='store_true', help='Actually call the model. Without it: a dry run.')
        parser.add_argument('--repeats', type=int, default=2)
        parser.add_argument('--cases', default='', help='Comma-separated case ids, e.g. c01,c05.')
        parser.add_argument('--model', choices=('quality', 'fast'), default='quality',
                            help='quality: the production model. fast: force GROQ_MODEL_FAST (its rows are measured rows of it).')
        parser.add_argument('--pause', type=int, default=30, help='Seconds between model calls.')
        parser.add_argument('--label', default='run')
        parser.add_argument('--out-dir', default=DEFAULT_OUT_DIR)
        parser.add_argument('--session-cap', type=int, default=DEFAULT_SESSION_CAP)
        parser.add_argument('--list', action='store_true', help='Print the cases and exit.')
        parser.add_argument('--rescore', default='', help='Re-run the checks over an existing results.jsonl, offline.')

    def handle(self, *args, **options):
        if options['list']:
            for case in CASES:
                self.stdout.write(f'{case.id}  {case.tone:<12} {case.purpose}')
            return
        if options['rescore']:
            return self.rescore(Path(options['rescore']))

        wanted = [c.strip() for c in options['cases'].split(',') if c.strip()]
        known = {c.id: c for c in CASES}
        unknown = [c for c in wanted if c not in known]
        if unknown:
            raise CommandError(f"Unknown case id(s): {', '.join(unknown)}")
        cases = [known[c] for c in wanted] if wanted else list(CASES)
        repeats, pause = options['repeats'], options['pause']
        forced = settings.GROQ_MODEL_FAST if options['model'] == 'fast' else None
        out_dir = Path(options['out_dir'])
        ledger_path = out_dir / 'ledger.json'
        ledger = runner.read_ledger(ledger_path)
        planned = len(cases) * repeats
        minutes = math.ceil(max(0, planned - 1) * pause / 60)

        self.stdout.write(
            f"Plan: {len(cases)} case(s) x {repeats} repeat(s) = {planned} model call(s) on the {options['model']} model, pause {pause}s "
            f"(about {minutes} min of pausing). Ledger: {ledger['total_calls']} request(s) used of "
            f"{options['session_cap']}.")
        cap = options['session_cap']
        left = max(0, cap - ledger['total_calls'])
        self.stdout.write(
            f'A reply that breaks a runtime rule is asked for once more, as in production: up to {min(planned * 2, left)} '
            f'calls. No retry is made unless 2 requests are left under the cap of {cap}; HTTP retries and a model '
            'fallback inside one call are counted but cannot be held back in advance. The run stops by rule A of section 13b, '
            'as read in section 13c: 6 or more attempts and more than a third failed, or 3 failed in a row.')
        if planned > left:
            self.stdout.write(f'A live run would be refused: {planned} planned call(s), {left} request(s) left.')
        if not options['yes']:
            self.stdout.write('Dry run. Nothing was sent. Re-run with --yes.')
            return
        try:
            run_dir, rows = runner.run_evaluation(
                cases, repeats=repeats, pause_seconds=pause, session_cap=options['session_cap'],
                ledger_path=ledger_path, out_dir=out_dir, label=options['label'], write=self.stdout.write, model=forced)
        except RuntimeError as exc:
            raise CommandError(str(exc))
        self.stdout.write(f'Results written to {run_dir}.')
        self.stdout.write((run_dir / 'summary.txt').read_text(encoding='utf-8'))

    def rescore(self, path):
        """Offline: re-evaluate the rules over stored rows (after a checker fix); makes no model call."""
        if not path.exists():
            raise CommandError('results file not found.')
        from apps.proposals.evaluation.cases import CASES as ALL
        known = {c.id: c for c in ALL}
        rows = []
        for line in path.read_text(encoding='utf-8').splitlines():
            row = json.loads(line)
            case = known[row['case']]
            if row.get('ok'):
                outcome = {'ok': True, 'failure_reason': '', 'data': {
                    'title': row['title'], 'proposal_text': row['proposal_text'], 'tips': row['tips']}}
                row['rules'] = checks.evaluate(case, outcome)
                row['score'] = checks.score_block(case, row['proposal_text'])
                if 'retried' in row:
                    self._rescore_guard(case, row, outcome)
            rows.append(row)
        summary = report.summarize(rows)
        target = path.parent / 'rescored'
        target.mkdir(exist_ok=True)
        (target / 'results.jsonl').write_text('\n'.join(json.dumps(r) for r in rows) + '\n', encoding='utf-8')
        (target / 'summary.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
        (target / 'summary.txt').write_text(report.format_text(summary), encoding='utf-8')
        self.stdout.write(f'Rescored {len(rows)} row(s); no model call made. Written to {target}.')
        self.stdout.write(report.format_text(summary))

    def _rescore_guard(self, case, row, used):
        """The first reply and both violation lists again. Whether a retry happened is history and stays as recorded."""
        first = used['data']
        if 'first_proposal_text' in row:  # the retry's reply was used, or the title was dropped
            first = {'title': row['first_title'], 'proposal_text': row['first_proposal_text'], 'tips': row['first_tips']}
        row['first_rules'] = checks.evaluate(case, {'ok': True, 'failure_reason': '', 'data': first})
        sources = {'my_experience': case.my_experience, 'job_description': case.job_description,
                   'facts': runner.build_facts(case)}
        for key, data in (('first_violations', first), ('final_violations', used['data'])):
            row[key] = [asdict(v) for v in guard.check_proposal_text(data['proposal_text'], **sources)]
