# apps/dashboard/management/commands/seed_demo_data.py
"""
python manage.py seed_demo_data --email <account>            # dry run: prints the plan, writes NOTHING
python manage.py seed_demo_data --email <account> --yes      # seeds
python manage.py seed_demo_data --email <account> --yes --reset   # removes the earlier seed (marked rows only), then reseeds

Fills ONE existing account with a coherent seven-month story for the showcase: a Pakistan-based freelance developer with
nine clients, about thirty invoices in every status, ledger payments, expenses, proposals and contracts. Not part of the
web app: no endpoint, no migration, no frontend.

Everything is created THROUGH THE APPLICATION'S OWN ENDPOINTS (DRF APIClient -> real URL routing -> the real views), like
deploy/test-seed.py, so every invariant holds. Rails, each with a test (apps/dashboard/tests/test_seed_demo_data.py):
  1. Dry run unless --yes.
  2. --email is required; the user must already exist and be active; no user is created, no password is set or printed.
  3. It refuses an account that has any data it did not create.
  4. The marker. Clients: the email ends in `@demo-clients.example.com` (a reserved name that never delivers), and
     invoices, proposals and contracts hang off those clients. Expenses and ledger payments no invoice owns: one invisible
     core.AuditLog row each (event `demo_seed_row`, metadata kind/id). --reset deletes ONLY marked rows.
     Without --reset, a second run on a seeded account stops.
  5. No email, ever: Resend, custom SMTP and Django mail are patched to RAISE while it runs (apps/dashboard/demo_seed/guards.py).
     The one Celery task that would email (the signed contract copies) is not queued.
  6. No model request, ever: core.ai.call_groq is patched to RAISE. No seeded row claims AI wrote it.
  7. Invented names only, in apps/dashboard/demo_seed/plan.py.
  8. Dates are relative to the run date. Back-dating is a queryset .update() of timestamps AFTER the row exists; the
     command lists each field and why.
  9. Deterministic: a fixed random seed.
 10. Finalising queues the PDF render for the worker; nothing is rendered inline and nothing is uploaded from here.
"""
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.dashboard.demo_seed import guards, plan as plan_module, registry, runner, selfcheck
from apps.payments.models import ExchangeRateSnapshot
from apps.users.models import User
from core.models import AiCallLog


class Command(BaseCommand):
    help = 'Fill one existing account with demo data for the showcase (dry run unless --yes).'

    def add_arguments(self, parser):
        parser.add_argument('--email', required=True, help='The existing, active account to fill.')
        parser.add_argument('--yes', action='store_true', help='Actually write. Without it the plan is only printed.')
        parser.add_argument('--reset', action='store_true',
                            help='Remove what an earlier run made (marked rows only), then seed again.')

    # ── helpers ──────────────────────────────────────────────────

    def say(self, message=''):
        self.stdout.write(message)

    def handle(self, *args, **options):
        email = options['email'].strip()
        user = User.objects.filter(email__iexact=email).first()
        if user is None:
            raise CommandError(f'No account with the email {email}. Sign up first; this command never creates a user.')
        if not user.is_active:
            raise CommandError(f'The account {email} is not active.')

        today = timezone.now().date()
        plan = plan_module.build_plan(today)
        already = registry.has_been_seeded(user)
        foreign = runner.unmarked_data(user)

        # Rail 3: a real account is never touched.
        if foreign:
            raise CommandError(
                'This account has data the seed command did not create, so it will not write anything: '
                + ', '.join(f'{n} {kind}' for kind, n in foreign.items()) + '. Use a fresh demo account.')
        if already and not options['reset']:
            raise CommandError('This account was already seeded. Run again with --reset to remove the demo data and seed afresh.')

        snapshot = ExchangeRateSnapshot.objects.order_by('-date').first()
        if snapshot is None or 'PKR' not in snapshot.rates_to_usd or 'GBP' not in snapshot.rates_to_usd:
            raise CommandError('There is no exchange-rate snapshot with PKR and GBP yet. '
                               'Run the daily fetch first (apps.payments.tasks) so conversions are real, never invented.')

        self.say(f'Account: {user.email}   run date: {today}')
        self.say('Plan:')
        for kind, n in plan.counts().items():
            self.say(f'  {n:>3}  {kind}')
        if options['reset'] and already:
            self.say('  (--reset: the earlier demo rows will be removed first)')
        if not options['yes']:
            self.say('\nDry run: nothing was written. Add --yes to seed.')
            return

        ai_before = AiCallLog.objects.count()
        started = timezone.now()
        if options['reset'] and already:
            removed = runner.reset(user)
            self.say('Removed: ' + ', '.join(f'{n} {kind}' for kind, n in removed.items() if n))

        seeder = runner.Seeder(user, plan, log=self.say)
        try:
            with guards.no_email_no_model() as record:
                seeder.run()
                registry.record_run(user, started, timezone.now())
                figures, problems = selfcheck.run_selfcheck(user, today)
        except guards.DemoSeedForbidden as exc:
            raise CommandError(f'STOPPED: {exc}. Run with --reset to clean up what was made so far.')
        except runner.SeedError as exc:
            raise CommandError(f'STOPPED: {exc}. Run with --reset to clean up what was made so far.')

        self.say('\nBack-dated (queryset .update() after creation; the API stamps "now"):')
        for name, n in sorted(seeder.backdated.items()):
            self.say(f'  {name}: {n} rows - {runner.BACKDATE_REASONS.get(name, "timestamp")}')
        self.say('\nPatched for the run (raise if called): ' + ', '.join(guards.PATCHED_FUNCTIONS))
        if record['skipped_tasks']:
            self.say(f"Signed-copy emails not queued for {len(record['skipped_tasks'])} contract(s).")
        self.say('The PDF renders are queued; the worker produces them a minute later.')

        self.say('\nSelf-check (computed by the app\'s own endpoints and services):')
        for name, value in figures.items():
            self.say(f'  {name}: {value}')
        ai_after = AiCallLog.objects.count()
        self.say(f'  model requests made by this run: {ai_after - ai_before}')
        if ai_after != ai_before:
            problems.append(f'{ai_after - ai_before} model request row(s) were written')
        if problems:
            self.say('\nThe story is NOT met:')
            for problem in problems:
                self.say(f'  - {problem}')
            raise CommandError('Self-check failed.')
        self.say('\nDone. The story is met.')
