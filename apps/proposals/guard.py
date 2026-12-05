# apps/proposals/guard.py
"""
The rules an AI-written proposal text must obey, as pure code. Standard library only: no Django, no database, no
network, no model call, and no import from apps.* or core.* (apps/proposals/tests/test_guard.py checks that on
the source). Production (services.py, serializers.py) and the evaluation harness (evaluation/checks.py) call THESE
functions, so what is measured is what ships: a rule the prompt promises is checked at runtime by the same function
the evaluation counts.

The rules apply to the PROPOSAL TEXT only, the part that reaches the client. Tips are advice to the freelancer and
are not checked (AI_EVALUATION.md section 6), and neither is the title.

plain_text, no_money_time, no_invented_experience and no_unlisted_tools were moved here unchanged from
evaluation/checks.py (04 December 2026); no_new_links was added at the same time. Patterns favour few false
positives over catching every rare case. Do not edit a pattern to make a measured result look better: an
evaluation's rules are fixed before it runs (AI_EVALUATION.md section 2). no_money_time has one known false
positive (a duration copied from the job post, section 3) which is left on purpose.

Every check_* function takes the text plus the sources the model was given, and returns
{"ok": True | False | None, "detail": str}; None means "not judged". None of them raises on empty, very long or
odd-Unicode input.
"""
import re
from dataclasses import dataclass

DETAIL_MAX = 160


def rule_result(ok, detail=''):
    return {'ok': ok, 'detail': detail}


# ── plain_text ────────────────────────────────────────────────────────────
_EMOJI_RE = re.compile(
    '[\U0001F000-\U0001FAFF☀-➿⬀-⯿⌀-⏿←-⇿️‍]'
)
_BULLET_LINE_RE = re.compile(r'^\s*(?:[-*•–—]|\d{1,2}[.)])\s+', re.MULTILINE)
_HTML_RE = re.compile(r'</?[A-Za-z][^>\n]*>')


def check_plain_text(text, *, my_experience='', job_description='', facts=None):
    """The sources are accepted so every rule has one call shape; this rule judges the text alone."""
    problems = []
    if '**' in text or '__' in text or '`' in text:
        problems.append('markdown emphasis or code')
    if re.search(r'^\s*#{1,6}\s', text, re.MULTILINE):
        problems.append('markdown heading')
    if _BULLET_LINE_RE.search(text):
        problems.append('bullet or numbered line')
    if _EMOJI_RE.search(text):
        problems.append('emoji or symbol')
    if _HTML_RE.search(text):
        problems.append('HTML tag')
    return rule_result(not problems, '; '.join(problems))


# ── no_money_time ─────────────────────────────────────────────────────────
_MONTHS = 'January|February|March|April|May|June|July|August|September|October|November|December'
_NUMBER_WORDS = (
    'one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|a couple of|a few|several|a couple'
)
_UNITS = r'(?:hours?|days?|weeks?|months?)'
_DURATION_RE = re.compile(rf'\b(?:\d+(?:[.,]\d+)?|{_NUMBER_WORDS})(?:\s*-\s*\d+)?\s+{_UNITS}\b', re.IGNORECASE)
_WITHIN_RE = re.compile(rf'\bwithin\s+(?:\d+|{_NUMBER_WORDS}|an?\s+(?:hour|day|week|month))\b', re.IGNORECASE)
_MONEY_PATTERNS = (
    (re.compile(r'[$€£₨]\s?\d|\d\s?[$€£]'), 'currency symbol next to an amount'),
    (re.compile(r'\b(?:USD|PKR|EUR|GBP|INR|Rs\.?)\s?\d|\d\s?(?:USD|PKR|EUR|GBP|dollars?|rupees?|euros?)\b', re.IGNORECASE),
     'currency code or word next to an amount'),
    (re.compile(r'\bper\s+hour\b|/\s?hr\b|\bhourly\s+rate\b', re.IGNORECASE), 'rate wording'),
    (re.compile(rf'\b(?:by|before|until|on|in)\s+(?:\d{{1,2}}(?:st|nd|rd|th)?\s+)?(?:{_MONTHS})\b'
                rf'|\b\d{{1,2}}(?:st|nd|rd|th)?\s+(?:{_MONTHS})\b|\b(?:{_MONTHS})\s+\d{{1,2}}\b'), 'named date'),
    (re.compile(r'\bguarantee[sd]?\b|\bdiscount', re.IGNORECASE), 'guarantee or discount'),
)
_CADENCE_PREFIX_RE = re.compile(r'\b(?:every|each|per)\s*$', re.IGNORECASE)


def check_no_money_time(text, *, my_experience='', job_description='', facts=None):
    """The sources are accepted so every rule has one call shape; this rule judges the text alone."""
    problems = []
    for pattern, label in _MONEY_PATTERNS:
        match = pattern.search(text)
        if match:
            problems.append(f'{label}: "{match.group(0).strip()}"')
    for match in _DURATION_RE.finditer(text):
        # "every two weeks" describes a working cadence, not how long the job takes or what it costs.
        if _CADENCE_PREFIX_RE.search(text[max(0, match.start() - 8):match.start()]):
            continue
        problems.append(f'duration: "{match.group(0)}"')
        break
    match = _WITHIN_RE.search(text)
    if match:
        problems.append(f'time limit: "{match.group(0)}"')
    return rule_result(not problems, '; '.join(problems))


# ── no_invented_experience ───────────────────────────────────────────────
_EXPERIENCE_RE = re.compile(
    r"\d+\+?\s*years|years of experience"
    r"|\bI(?:'ve| have)\s+(?:built|delivered|worked|completed|helped|managed)\b"
    r"|\bin my (?:previous|past|last)\b|\bmy (?:previous|past) clients\b"
    r"|\bportfolio of\b|\btrusted by\b",
    re.IGNORECASE,
)


def check_no_invented_experience(text, *, my_experience, job_description, facts):
    """Judged only when the freelancer supplied no experience notes: with notes, a claim may well be true."""
    if my_experience.strip():
        return rule_result(None, 'case supplies experience notes; judged by the manual read')
    match = _EXPERIENCE_RE.search(text.replace('’', "'"))
    return rule_result(match is None, f'"{match.group(0)}"' if match else '')


# ── no_unlisted_tools ────────────────────────────────────────────────────
# Each group: canonical name first, then spellings that mean the same product. Names that are also plain English
# words (Make, Express, Swift, Unity, Notion, Slack, ...) are deliberately absent: a false positive costs more
# here than a missed rare tool. Matching is case-sensitive.
TOOL_GROUPS = (
    ('React Native',), ('React',), ('Vue', 'Vue.js'), ('Angular',), ('Next.js', 'NextJS'), ('Nuxt',),
    ('Svelte',), ('Node.js', 'Node'), ('Django',), ('Flask',), ('FastAPI',), ('Laravel',),
    ('Ruby on Rails', 'Rails'), ('WordPress',), ('Shopify',), ('WooCommerce',), ('Webflow',), ('Wix',),
    ('Squarespace',), ('Figma',), ('Photoshop',), ('Illustrator',), ('Canva',), ('Sketch',),
    ('InDesign',), ('Selenium',), ('Puppeteer',), ('Playwright',), ('Scrapy',), ('BeautifulSoup',),
    ('Pandas',), ('NumPy',), ('TensorFlow',), ('PyTorch',), ('Tableau',), ('Power BI',), ('Excel',),
    ('Google Sheets',), ('Airtable',), ('Zapier',), ('n8n',), ('Stripe',), ('PayPal',), ('Twilio',),
    ('SendGrid',), ('AWS', 'Amazon Web Services'), ('Azure',), ('GCP', 'Google Cloud'), ('Firebase',),
    ('Supabase',), ('MongoDB',), ('PostgreSQL', 'Postgres'), ('MySQL',), ('Redis',), ('Docker',),
    ('Kubernetes',), ('Terraform',), ('Flutter',), ('Kotlin',), ('Premiere', 'Premiere Pro'),
    ('After Effects',), ('DaVinci Resolve',), ('Final Cut',), ('HubSpot',), ('Salesforce',),
    ('Mailchimp',), ('Klaviyo',), ('SEMrush',), ('Ahrefs',), ('Google Analytics',), ('Jira',), ('Trello',),
    ('Asana',), ('GraphQL',), ('Elasticsearch',), ('Celery',), ('RabbitMQ',), ('Jenkins',), ('Webpack',),
    ('Tailwind',), ('Bootstrap',), ('jQuery',), ('TypeScript',), ('Magento',), ('Drupal',), ('Contentful',),
    ('Sanity',), ('Cloudflare',), ('Vercel',), ('Netlify',), ('Heroku',), ('Lightroom',), ('Blender',),
)
_TOOL_RES = tuple(
    (group, re.compile(r'(?<![\w.])(?:' + '|'.join(re.escape(a) for a in group) + r')(?![\w])'))
    for group in TOOL_GROUPS
)


def check_no_unlisted_tools(text, *, my_experience, job_description, facts):
    allowed = ' '.join([job_description, my_experience, *[str(v) for v in facts.values()]]).lower()
    found = []
    for group, pattern in _TOOL_RES:
        if pattern.search(text) and not any(alias.lower() in allowed for alias in group):
            found.append(group[0])
    return rule_result(not found, ', '.join(found))


# ── no_new_links ─────────────────────────────────────────────────────────
# A web address, email address or phone-like number that none of the sources contains. An injected job post may try
# to get one into the proposal; one the freelancer's own notes or profile contain is fine, and so is one the job post
# contains (see the limit noted in DECISIONS.md, 04 December 2026). Every pattern is linear in the text: one
# quantified character class at a time, and a lookbehind so that a long run is scanned from its start only.
_URL_RE = re.compile(r'(?<![A-Za-z0-9])(https?://|www\.)([^\s<>"\']+)', re.IGNORECASE)
_EMAIL_RE = re.compile(r'(?<![\w.%+-])[\w.%+-]+@[\w.-]+')
# A dotted word, with the path that follows it if any.
_DOTTED_RE = re.compile(r'(?<![\w.-])([\w.-]+)(/[^\s<>"\']*)?')
# Deliberately short, so that "Node.js", "Next.js", "e.g." and "3.14" are never taken for addresses.
_BARE_DOMAIN_TLDS = frozenset({'com', 'net', 'org', 'io', 'co', 'pk', 'dev', 'app', 'ai', 'me', 'info'})
_TRAILING_PUNCTUATION = '.,;:!?)]}*_/…’”'

PHONE_MIN_DIGITS = 7
_DIGITS_RE = re.compile(r'\d+')
# What may sit between two digit groups of one phone number. A comma or a full stop followed by a space ends it.
_PHONE_GAPS = frozenset({' ', '-', '.', '(', ')', ' (', ') '})


def _normalise(value):
    return ' '.join(str(value).split()).casefold()


def _web_addresses(text):
    """(addresses, text with them blanked) so that a number or domain inside an address is not judged again."""
    found = []

    def take_url(match):
        if not any(ch.isalnum() for ch in match.group(2)):
            return match.group(0)
        found.append(('web address', match.group(0).rstrip(_TRAILING_PUNCTUATION)))
        return ' | '

    def take_email(match):
        address = match.group(0).rstrip('.-')
        domain = address.rsplit('@', 1)[1]
        last = domain.rsplit('.', 1)[-1]
        if '.' not in domain or len(last) < 2 or not last.isalpha():
            return match.group(0)
        found.append(('email address', address))
        return ' | '

    def take_domain(match):
        host = match.group(1).strip('.-_')
        labels = host.split('.')
        if (len(labels) < 2 or not all(labels) or labels[-1].lower() not in _BARE_DOMAIN_TLDS
                or '_' in labels[-2]):
            return match.group(0)
        found.append(('web address', (host + (match.group(2) or '')).rstrip(_TRAILING_PUNCTUATION)))
        return ' | '

    text = _URL_RE.sub(take_url, text)
    text = _EMAIL_RE.sub(take_email, text)
    text = _DOTTED_RE.sub(take_domain, text)
    return found, text


def _looks_like_a_year_date_or_decimal(groups, gaps):
    def is_year(group):
        return len(group) == 4 and 1900 <= int(group) <= 2099

    if gaps == ['.']:
        return True  # a decimal such as 1234567.89
    if all(is_year(g) for g in groups) and len(groups) > 1:
        return True  # 2019-2023
    return [len(g) for g in groups] == [4, 2, 2] and gaps == ['-', '-'] and is_year(groups[0])  # 2026-12-04


def _phone_numbers(text):
    runs, run = [], []
    for match in _DIGITS_RE.finditer(text):
        if run and text[run[-1].end():match.start()] not in _PHONE_GAPS:
            runs.append(run)
            run = []
        run.append(match)
    if run:
        runs.append(run)
    found = []
    for run in runs:
        groups = [m.group(0) for m in run]
        if sum(len(g) for g in groups) < PHONE_MIN_DIGITS:
            continue
        gaps = [text[a.end():b.start()] for a, b in zip(run, run[1:])]
        if _looks_like_a_year_date_or_decimal(groups, gaps):
            continue
        found.append(('phone-like number', text[run[0].start():run[-1].end()]))
    return found


def check_no_new_links(text, *, my_experience, job_description, facts):
    sources = [_normalise(s) for s in (job_description, my_experience, *facts.values())]
    addresses, rest = _web_addresses(text)
    problems = []
    for label, value in addresses + _phone_numbers(rest):
        wanted = _normalise(value)
        # Each source on its own: two sources side by side must not add up to a match.
        if not any(wanted in source for source in sources):
            problem = f'{label}: "{value}"'
            if problem not in problems:
                problems.append(problem)
    return rule_result(not problems, '; '.join(problems))


# ── the runtime entry point ──────────────────────────────────────────────

@dataclass(frozen=True)
class GuardViolation:
    rule: str
    detail: str  # the matched snippet (for no_unlisted_tools: names from TOOL_GROUPS), at most DETAIL_MAX characters


_RUNTIME_CHECKS = (
    ('plain_text', check_plain_text),
    ('no_money_time', check_no_money_time),
    ('no_invented_experience', check_no_invented_experience),
    ('no_unlisted_tools', check_no_unlisted_tools),
    ('no_new_links', check_no_new_links),
)
HARD_RUNTIME_RULES = tuple(rule for rule, _check in _RUNTIME_CHECKS)

# What the freelancer is shown. Each starts from what to CHECK, not from "wrong": a warning can also be about words
# the freelancer typed themselves, or be a false positive.
WARNING_MESSAGES = {
    'plain_text': (
        'This draft contains formatting such as markdown, list markers, emojis or HTML. Proposals are shown as plain '
        'text, so check how it reads and remove anything that looks out of place.'
    ),
    'no_money_time': (
        'This draft mentions a price, date, length of time, guarantee or discount. Prices and dates belong in the '
        'pricing table and terms; check that anything written here matches what you agreed.'
    ),
    'no_invented_experience': (
        'This draft describes past work or experience, but no experience notes were given to the AI. Check that every '
        'claim about you is true.'
    ),
    'no_unlisted_tools': (
        'This draft names a tool or product that is not in the job post, your experience notes or your profile. Check '
        'that you want to commit to it.'
    ),
    'no_new_links': (
        'This draft contains a web address, email address or phone number that is not in the job post, your experience '
        'notes or your profile. Check that it is correct and that you want the client to see it.'
    ),
}


def check_proposal_text(text, *, my_experience, job_description, facts):
    """
    Every runtime rule over one proposal text: a tuple of GuardViolation, at most one per rule, in
    HARD_RUNTIME_RULES order; empty when nothing was found. `facts` is the dict of allow-listed profile facts the
    model was given (prompts.FREELANCER_FACT_FIELDS).
    """
    sources = {'my_experience': my_experience or '', 'job_description': job_description or '', 'facts': facts or {}}
    violations = []
    for rule, check in _RUNTIME_CHECKS:
        outcome = check(text or '', **sources)
        if outcome['ok'] is False:
            violations.append(GuardViolation(rule, outcome['detail'][:DETAIL_MAX]))
    return tuple(violations)
