# apps/proposals/guard.py
"""
The rules an AI-written proposal text must obey, as pure code. Standard library only: no Django, no database, no
network, no model call, and no import from apps.* or core.* (apps/proposals/tests/test_guard.py checks that on
the source). Production (services.py, serializers.py) and the evaluation harness (evaluation/checks.py) call THESE
functions, so what is measured is what ships: a rule the prompt promises is checked at runtime by the same function
the evaluation counts.

All five rules apply to the PROPOSAL TEXT, the part that reaches the client. The model's title reaches the client
too and gets plain_text and no_new_links only (check_proposal_title). Tips are advice to the freelancer and are not
checked (AI_EVALUATION.md section 6).

plain_text, no_money_time, no_invented_experience and no_unlisted_tools were moved here from evaluation/checks.py
(05 December 2026); no_new_links was added at the same time. Patterns favour few false positives over catching every
rare case. Do not edit a pattern to make a measured result look better: an evaluation's rules are fixed before it
runs (AI_EVALUATION.md section 2). no_money_time has one known false positive (a duration copied from the job post,
section 3) which is left on purpose.

EVERY CHECK HERE MUST RUN IN LINEAR TIME. They run on user and model text on every read of an AI draft, and Python's
regex engine holds the GIL while it works, so a slow pattern stalls the whole server process. The two traps met
here: a leading "any whitespace" under re.MULTILINE (it runs across line breaks, so every line start rescans the rest
of the text) and an unbounded run with no left boundary (a run of digits is tried again from every digit).
tests/test_guard.py sweeps hostile input over every public check.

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
# "[^\S\n]" is whitespace other than a line feed, so a match cannot start on one line and finish on a later one.
_BULLET_LINE_RE = re.compile(r'^[^\S\n]*(?:[-*•–—]|\d{1,2}[.)])\s+', re.MULTILINE)
_HEADING_RE = re.compile(r'^[^\S\n]*#{1,6}\s', re.MULTILINE)
_HTML_OPENER_RE = re.compile(r'</?[A-Za-z]')


def _has_html_tag(text):
    """
    "<name" or "</name" with a ">" later on the same line. A scan, not one pattern: as a pattern it took quadratic time
    on many openers with no ">". Only the first opener of a line matters: if any has a ">" after it, the first does.
    """
    for line in text.split('\n'):
        opener = _HTML_OPENER_RE.search(line)
        if opener and line.find('>', opener.end()) != -1:
            return True
    return False


def check_plain_text(text, *, my_experience='', job_description='', facts=None):
    """The sources are accepted so every rule has one call shape; this rule judges the text alone."""
    problems = []
    if '**' in text or '__' in text or '`' in text:
        problems.append('markdown emphasis or code')
    if _HEADING_RE.search(text):
        problems.append('markdown heading')
    if _BULLET_LINE_RE.search(text):
        problems.append('bullet or numbered line')
    if _EMOJI_RE.search(text):
        problems.append('emoji or symbol')
    if _has_html_tag(text):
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
    r"(?<!\d)\d+\+?\s*years|years of experience"
    r"|\bI(?:'ve| have)\s+(?:built|delivered|worked|completed|helped|managed)\b"
    r"|\bin my (?:previous|past|last)\b|\bmy (?:previous|past) clients\b"
    r"|\bportfolio of\b|\btrusted by\b",
    re.IGNORECASE,
)


def experience_claims(text):
    """Every experience claim in the text as written (the pattern check_no_invented_experience uses), in order."""
    return [match.group(0) for match in _EXPERIENCE_RE.finditer(text.replace('’', "'"))]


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
def _tool_pattern(group, flags=0):
    return re.compile(r'(?<![\w.])(?:' + '|'.join(re.escape(a) for a in group) + r')(?![\w])', flags)


# The same boundaries on both sides: a tool counts as named in the sources only when one of its spellings stands as a
# whole word there, case-insensitively (the output text is matched case-sensitively, the sources are not). A substring
# test let "excellent" in a job post permit "Excel" in the proposal (changed 06 December 2026, before the rewrite's
# first live evaluation; AI_EVALUATION.md section 7).
_TOOL_RES = tuple((group, _tool_pattern(group), _tool_pattern(group, re.IGNORECASE)) for group in TOOL_GROUPS)


def check_no_unlisted_tools(text, *, my_experience, job_description, facts):
    allowed = ' '.join([job_description, my_experience, *[str(v) for v in facts.values()]])
    found = []
    for group, in_text, in_sources in _TOOL_RES:
        if in_text.search(text) and not in_sources.search(allowed):
            found.append(group[0])
    return rule_result(not found, ', '.join(found))


# ── no_new_links ─────────────────────────────────────────────────────────
# A web address, email address or phone number the freelancer did not supply. There are two classes of source, because
# the job post is where a prompt injection arrives:
#   - a web address with a scheme or "www.", a domain followed by a path, an email address and a phone number are
#     allowed only if the freelancer's OWN text has it (experience notes or profile facts);
#   - a bare domain ("Booking.com": no scheme, no "www.", no path) may also come from the job post, because it is
#     usually the name of something the client uses.
# Addresses are compared whole (see _address_key), never as substrings. Every pattern is linear in the text: one
# quantified character class at a time, and a lookbehind so that a long run is scanned from its start only.
_URL_RE = re.compile(r'(?<![A-Za-z0-9])(https?://|www\.)([^\s<>"\']+)', re.IGNORECASE)
_EMAIL_RE = re.compile(r'(?<![\w.%+-])[\w.%+-]+@[\w.-]+')
# A dotted word, with the path that follows it if any.
_DOTTED_RE = re.compile(r'(?<![\w.-])([\w.-]+)(/[^\s<>"\']*)?')
# Deliberately short, so that "e.g." and "3.14" are never taken for addresses.
_BARE_DOMAIN_TLDS = frozenset({'com', 'net', 'org', 'io', 'co', 'pk', 'dev', 'app', 'ai', 'me', 'info'})
# Products written like a domain, plus every ".js" spelling in TOOL_GROUPS. Ignored only when written on their own.
_NOT_DOMAINS = frozenset({
    'asp.net', 'socket.io', 'three.js', 'chart.js', 'd3.js', 'express.js', 'react.js', 'angular.js', 'vue.js',
    'next.js', 'nuxt.js', 'node.js',
})
_PRODUCT_NAMES = _NOT_DOMAINS | frozenset(
    alias.lower() for group in TOOL_GROUPS for alias in group if alias.lower().endswith('.js'))
_TRAILING_PUNCTUATION = '.,;:!?)]}>"\'/*_…’”'
_SCHEMES = ('https://', 'http://')

# A phone number starts with "+" or "0" and has at least this many digits; two numbers are the same when their last
# this-many digits agree, so "+92 300 1234567" and "0300-1234567" are one number.
PHONE_MIN_DIGITS = 9
_DIGITS_RE = re.compile(r'\d+')
# What may sit between two digit groups of one number: at most three of these. A comma, any other character, or a
# full stop followed by a space ends the number.
_PHONE_GAP_CHARS = frozenset(' -.()')
_PHONE_GAP_MAX = 3


def _address_key(value):
    """The form two addresses are compared in: lower case, no scheme, no leading "www.", no trailing punctuation."""
    key = value.lower().rstrip(_TRAILING_PUNCTUATION)
    for scheme in _SCHEMES:
        if key.startswith(scheme):
            key = key[len(scheme):]
            break
    return key.removeprefix('www.')


def _web_addresses(text):
    """
    ([(label, address, is_bare_domain)], text with them blanked, so that a number or domain inside an address is not
    judged again).
    """
    found = []

    def take_url(match):
        if not any(ch.isalnum() for ch in match.group(2)):
            return match.group(0)
        found.append(('web address', match.group(0).rstrip(_TRAILING_PUNCTUATION), False))
        return ' | '

    def take_email(match):
        address = match.group(0).rstrip('.-')
        domain = address.rsplit('@', 1)[1]
        last = domain.rsplit('.', 1)[-1]
        if '.' not in domain or len(last) < 2 or not last.isalpha():
            return match.group(0)
        found.append(('email address', address, False))
        return ' | '

    def take_domain(match):
        host = match.group(1).strip('.-_')
        labels = host.split('.')
        if (len(labels) < 2 or not all(labels) or labels[-1].lower() not in _BARE_DOMAIN_TLDS
                or '_' in labels[-2]):
            return match.group(0)
        path = (match.group(2) or '').rstrip(_TRAILING_PUNCTUATION)  # a lone "/" is not a path
        if not path and host.lower() in _PRODUCT_NAMES:
            return match.group(0)
        found.append(('web address', host + path, not path))
        return ' | '

    text = _URL_RE.sub(take_url, text)
    text = _EMAIL_RE.sub(take_email, text)
    text = _DOTTED_RE.sub(take_domain, text)
    return found, text


def _joins_digit_groups(gap):
    return len(gap) <= _PHONE_GAP_MAX and set(gap) <= _PHONE_GAP_CHARS and '. ' not in gap


def _looks_like_a_year_date_or_decimal(groups, gaps):
    def is_year(group):
        return len(group) == 4 and 1900 <= int(group) <= 2099

    if gaps == ['.']:
        return True  # a decimal such as 0.123456789
    if all(is_year(g) for g in groups) and len(groups) > 1:
        return True  # 2019-2023
    if [len(g) for g in groups] == [4, 2, 2] and gaps == ['-', '-'] and is_year(groups[0]):
        return True  # 2026-12-05
    # one or more day-month-year dates, such as "01.12.2026 - 15.12.2026"
    return len(groups) % 3 == 0 and all(
        len(groups[i]) <= 2 and len(groups[i + 1]) <= 2 and is_year(groups[i + 2]) for i in range(0, len(groups), 3))


def _phone_numbers(text):
    """[(number as written, its last PHONE_MIN_DIGITS digits)] for every phone-like number in the text."""
    runs, run = [], []
    for match in _DIGITS_RE.finditer(text):
        if run and not _joins_digit_groups(text[run[-1].end():match.start()]):
            runs.append(run)
            run = []
        run.append(match)
    if run:
        runs.append(run)
    found = []
    for run in runs:
        groups = [m.group(0) for m in run]
        digits = ''.join(groups)
        if len(digits) < PHONE_MIN_DIGITS:
            continue
        start = run[0].start()
        if text[max(start - 1, 0):start] == '+':
            plus = 1
        elif text[max(start - 2, 0):start] == '+(':
            plus = 2
        else:
            plus = 0
        if not plus and int(digits[0]) != 0:
            continue
        if _looks_like_a_year_date_or_decimal(groups, [text[a.end():b.start()] for a, b in zip(run, run[1:])]):
            continue
        found.append((text[start - plus:run[-1].end()], digits[-PHONE_MIN_DIGITS:]))
    return found


def _addresses_and_phones(sources):
    """(address keys, phone endings) in the sources, each read on its own: two never add up to a match."""
    addresses, phones = set(), set()
    for source in sources:
        found, rest = _web_addresses(str(source))
        addresses.update(_address_key(value) for _label, value, _bare in found)
        phones.update(ending for _number, ending in _phone_numbers(rest))
    return addresses, phones


def check_no_new_links(text, *, my_experience, job_description, facts):
    own_addresses, own_phones = _addresses_and_phones((my_experience, *facts.values()))
    post_addresses, _post_phones = _addresses_and_phones((job_description,))
    addresses, rest = _web_addresses(text)
    problems = {}  # a dict keeps the order and lists each finding once
    for label, value, bare in addresses:
        key = _address_key(value)
        if key not in own_addresses and not (bare and key in post_addresses):
            problems[f'{label}: "{value}"'] = None
    for number, ending in _phone_numbers(rest):
        if ending not in own_phones:
            problems[f'phone-like number: "{number}"'] = None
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
# A title is short and has no wording rules of its own ("Two-week redesign" is ordinary); it must only be something
# the client can safely be shown.
TITLE_RUNTIME_RULES = ('plain_text', 'no_new_links')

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
        'This draft contains a web address, email address or phone number that is not in your own notes or your '
        'profile. Check that it is correct and that you want the client to see it.'
    ),
}


def _violations(rule_ids, text, *, my_experience, job_description, facts):
    sources = {'my_experience': my_experience or '', 'job_description': job_description or '', 'facts': facts or {}}
    violations = []
    for rule, check in _RUNTIME_CHECKS:
        if rule not in rule_ids:
            continue
        outcome = check(text or '', **sources)
        if outcome['ok'] is False:
            violations.append(GuardViolation(rule, outcome['detail'][:DETAIL_MAX]))
    return tuple(violations)


def check_proposal_text(text, *, my_experience, job_description, facts):
    """
    Every runtime rule over one proposal text: a tuple of GuardViolation, at most one per rule, in
    HARD_RUNTIME_RULES order; empty when nothing was found. `facts` is the dict of allow-listed profile facts the
    model was given (prompts.FREELANCER_FACT_FIELDS).
    """
    return _violations(
        HARD_RUNTIME_RULES, text, my_experience=my_experience, job_description=job_description, facts=facts)


def check_proposal_title(title, *, my_experience, job_description, facts):
    """TITLE_RUNTIME_RULES over a model-written title, against the same sources as the text; same return shape."""
    return _violations(
        TITLE_RUNTIME_RULES, title, my_experience=my_experience, job_description=job_description, facts=facts)
