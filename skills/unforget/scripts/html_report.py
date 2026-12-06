#!/usr/bin/env python3
"""Read-only HTML ledger report. Python 3.9+, standard library only.

See reference/html-report.md. Explicit --file inputs prevent unrelated-ledger scans.
Optional annotations add editorial UX/next-action notes without changing source data.
"""
from __future__ import annotations
import argparse
import copy
import shlex
import datetime as dt
import hashlib
import html
import json
import math
import re
import importlib.util
from urllib.parse import quote
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
import parse_status

CLOSED = {'done-verified', 'withdrawn', 'legacy-complete'}
STATES = {'open', 'in-progress', 'blocked', 'done-unverified', 'done-verified', 'withdrawn'}
URGENCY = {'critical': 0, 'high': 1, 'medium': 2, 'low': 3, 'unrated': 4}
IMPACT = {'severe': 0, 'high': 1, 'moderate': 2, 'low': 3, 'indirect': 4, 'unrated': 5}
TARGET = {'THIS': 0, 'NEXT': 1, 'LATER': 2, 'SOMEDAY': 3, 'Unassigned': 4}
DEFAULT_COLUMNS = ['id', 'finding', 'target', 'status', 'ux', 'owner', 'next']
COLUMNS = ['rank', 'id', 'ledger', 'blocker', 'target', 'finding', 'urgency', 'ux', 'status', 'effort', 'roi', 'owner', 'next', 'verification', 'last_checked', 'reconciliation', 'readiness', 'likelihood', 'onestar', 'blast', 'risk_fix', 'risk_no_fix', 'tag']
OWNER_KINDS = {'user', 'assistant', 'person', 'team', 'unassigned'}
OWNER_SOURCES = {'recorded', 'explicit', 'suggested'}
SORTS = ['blocker', 'urgency', 'ux', 'target', 'effort', 'roi', 'id', 'ledger', 'status', 'blast', 'risk_fix', 'risk_no_fix', 'readiness', 'likelihood', 'tag']
# --sort recommended: the order in which to take work on. Stated keys, not a hidden score:
# release blockers, the nearest target, rows that can start before rows that wait, how
# urgent and how costly to leave, how likely, then the smaller fix first.
RECOMMENDED = ['blocker', 'target', 'readiness', 'urgency', 'risk_no_fix', 'likelihood', 'effort']
# With --tag, a plan's own order (its phases) ranks first: a plan says what comes first
# better than a computed rule does. Untagged rows follow the tagged ones.
SORT_WORDS = dict(blocker='release blockers first', target='target (THIS first)', readiness='ready before waiting',
                  urgency='urgency', ux='user impact', effort='smaller fix effort', roi='value (ROI)', id='ID',
                  ledger='ledger', status='status', blast='smaller blast radius', risk_fix='risk of the fix',
                  risk_no_fix='risk of not fixing', likelihood='likelihood', tag='plan order (tag)')
READINESS = {'ready': 0, 'unknown': 1, 'waiting': 2}
DEFAULT_NEXT = 10
# Effort weights for the progress bar (the same weights the Table View Skill revisions used).
EFFORT_WEIGHT = {'trivial': 0.5, 'small': 1, 'medium': 3, 'large': 8, 'unrated': 1}
MARKER_STYLES = ('emoji', 'shapes', 'circles')  # retired 12/05/2026: always circles; old values are accepted and ignored
DEFAULT_STALE_AFTER = 3  # days before an annotation's as_of reads as stale
EFFORT = {'trivial': 0, 'small': 1, 'medium': 2, 'large': 3, 'unrated': 4}
EFFORT_WORDS = {'triv': 'trivial', 'trivial': 'trivial', 'sml': 'small', 'small': 'small',
                'med': 'medium', 'medium': 'medium', 'lrg': 'large', 'large': 'large'}
ROI = {'excellent': 0, 'good': 1, 'fair': 2, 'marginal': 3, 'poor': 4, 'unrated': 5}
ROI_WORDS = {'excel': 'excellent', 'excellent': 'excellent', 'good': 'good', 'fair': 'fair',
             'marginal': 'marginal', 'poor': 'poor'}
DELIMITER = re.compile(r'^\|?\s*:?-{3,}:?\s*(?:\|\s*:?-{3,}:?\s*)+\|?\s*$')
ID = re.compile(parse_status.ROW_ID_PATTERN)  # the one shared id grammar (fullmatch)
E = html.escape


# Likelihood and 1-Star Risk cells show the band glyph and the word only, such as
# "🟢 Rare (reviewed)" or "🟡 Watch (mid)": the word means color is never the only
# cue. Until 11/21/2026 they also drew a one-line bar with a star, copying the
# ledger's 1-Star Risk strip; Terry dropped the bars because the two pointed
# opposite ways (seldom‹›often vs risk‹›clear), widened the default table until it
# scrolled sideways, and drew empty bars on unrated rows. LIKELIHOOD_POS is the
# rank, most likely first, used for sorting.
LIKELIHOOD_POS = {'certain': 0, 'probable': 2, 'likely': 4, 'unlikely': 6, 'rare': 8, 'improbable': 10, 'uncertain': 12, 'n/a': 14}

# A row with no @likelihood: token often rates itself in prose ("Likelihood: Rare, mine,
# reasoned"). The report reads that sentence as a fallback and labels it "from the row's
# text"; the token always wins, and the canonical likelihood field stays token-only (it
# drives set-aside). Rules, from the revisions that first read these sentences: look in
# the sentence after each "Likelihood"; a level inside parentheses qualifies the rating
# and is not a route. Several levels are all shown, in the order written, and the row
# sorts by the first: rows write today's rating first ("Improbable today; Likely once a
# caller is wired", "uncertain (one rater); Improbable (another)"), so picking the most
# likely one would rank a row by a future state or drop an "uncertain".
LIK_ANCHOR = re.compile(r'likelihood', re.I)
LIK_WORD = re.compile(r'\b(certain|probable|likely|unlikely|rare|improbable|uncertain|n/a|not applicable)\b', re.I)
TOKEN_TEXT = re.compile(r'`?@[a-z]+:[a-z/-]+`?')


def likelihood_from_text(line):
    """The levels named after 'Likelihood', in the order written, each once; [] for none."""
    found, line = [], TOKEN_TEXT.sub('', line)
    for anchor in LIK_ANCHOR.finditer(line):
        window = line[anchor.end():anchor.end() + 320]
        stop = re.search(r'\.\s+[A-Z*`]|\|', window)
        window = re.sub(r'\([^()]*\)', '', window[:stop.start()] if stop else window)
        found += [{'not applicable': 'n/a'}.get(w.lower(), w.lower()) for w in LIK_WORD.findall(window)]
    return list(dict.fromkeys(found))


def likelihood_of(row):
    """(level, 'token' | 'text' | '') for display and sorting."""
    if row.get('likelihood'):
        return row['likelihood'], 'token'
    if row.get('likelihood_text'):
        return row['likelihood_text'], 'text'
    return '', ''
LIKELIHOOD_BAND = parse_status.LIKELIHOOD_BAND
ONESTAR_ORDER = (('🔴', 0), ('🟡', 1), ('🟢', 2), ('⚪', 3))


# Every rating level the page shows is ONE circle drawn by the page (CSS, never an emoji)
# plus the level word, in Terry's palette (12/05/2026; memory feedback-rating-color-shape-palette):
# red, blue, yellow, white, never green or orange, and no triangles or diamonds. The word
# carries the meaning; the circle reinforces it. White is only for the lowest level.
LEVEL_COLOR = {'critical': 'red', 'high': 'blue', 'medium': 'yellow', 'low': 'white',
               'cosmetic': 'white', 'none': 'white'}
LIKELIHOOD_COLOR = {'certain': 'red', 'probable': 'red', 'likely': 'blue', 'unlikely': 'yellow',
                    'rare': 'white', 'improbable': 'white'}
# A ledger's 1-Star Risk band dot, read as a level: red risk, yellow watch, the green
# "Clear" band as white (the lowest level). A white "n/a" dot gets no circle at all.
ONESTAR_DOT_COLOR = {'🔴': 'red', '🟠': 'red', '🟡': 'yellow', '🟢': 'white'}
BAND_DOTS = re.compile('[🔴🟠🟡🟢🔵⚪]\ufe0f?\\s*')


def circle(color):
    """A rating circle drawn by the page; hidden from screen readers because the word beside it carries the level."""
    return f'<span class="dot dot-{color}" aria-hidden="true"></span>'


def likelihood_label(value, basis, style=None):
    """HTML for a likelihood rating: a circle and the word, e.g. "Rare (reviewed)" with a white circle."""
    if value in LIKELIHOOD_COLOR:
        return circle(LIKELIHOOD_COLOR[value]) + E(value.title() + (f' ({basis})' if basis else ''))
    return E(parse_status.likelihood_text(value, basis))


def onestar_label(text, style=None):
    """HTML for a ledger 1-Star Risk cell: its band line only, e.g. "Watch (mid)" with a yellow circle.

    The ledger writes the cell as `strip`<br>band line; the code-span strip is
    dropped. A cell with no band line (only a strip, or empty) reads Not rated."""
    parts = []
    for part in re.split(r'<br\s*/?>', text or '', flags=re.I):
        words = re.sub(r'`[^`]*`', '', part).strip()
        if not words:
            continue
        dot = next((d for d in ONESTAR_DOT_COLOR if d in words), None)
        words = shown_text(BAND_DOTS.sub('', words))
        parts.append((circle(ONESTAR_DOT_COLOR[dot]) if dot else '') + E(words))
    return '<br>'.join(parts) or 'Not rated'


# Pictographs in ledger text (Terry, 12/05/2026, "Pictographs: only 🛑, ⚠ and ✅"): titles and
# cells the page shows drop every pictograph except those three; the raw ledger cells and
# detail block under a row's details keep them as data. Python's re has no
# Extended_Pictographic class (unforget is standard library only), so the set is code-point
# ranges. Unicode's pictographic class leaves out flags (regional-indicator pairs) and skin
# tones; both sit inside U+1F000-U+1FAFF here, and the joiners, variation selectors, keycap
# and tag characters left behind are stripped too, so a removed emoji leaves no stray
# piece (the Tablesmith design session's finding, 12/05/2026). Symbols that are text by
# default (arrows, ©, ®, ™, the black star in "1★") are removed only when a variation
# selector asks for emoji presentation.
_PICTO_ALWAYS = ('\U0001F000-\U0001FAFF\U0001FC00-\U0001FFFD'
                 '\u2600-\u2604\u2607-\u26FF'
                 '\u2700-\u2705\u2708-\u2712\u2714\u2716\u271D\u2721\u2728\u2733\u2734\u2744\u2747'
                 '\u274C\u274E\u2753-\u2755\u2757\u2763-\u2767\u2795-\u2797\u27A1\u27B0\u27BF'
                 '\u231A\u231B\u23E9-\u23EC\u23F0\u23F3\u25FD\u25FE\u2B1B\u2B1C\u2B50\u2B55')
_PICTO_TEXT = ('\u00A9\u00AE\u203C\u2049\u2122\u2139\u2194-\u2199\u21A9\u21AA\u2328\u2388\u23CF'
               '\u23ED-\u23EF\u23F1\u23F2\u23F8-\u23FA\u24C2\u25AA\u25AB\u25B6\u25C0\u25FB\u25FC'
               '\u2934\u2935\u2B05-\u2B07\u3030\u303D\u3297\u3299')
_PICTO_BASE = f'(?:[{_PICTO_ALWAYS}]|[{_PICTO_TEXT}]\ufe0f)'
_PICTO_TAIL = '[\ufe0f\U0001F3FB-\U0001F3FF\U000E0020-\U000E007F]*'
PICTOGRAPH = re.compile(f'{_PICTO_BASE}{_PICTO_TAIL}(?:\u200d{_PICTO_BASE}{_PICTO_TAIL})*'
                        '|[\ufe0f\u200d\u20e3\U000E0020-\U000E007F\u25B2\u25BC\u25B3\u25BD\u25C6\u25C7]')
ALLOWED_PICTOGRAPHS = {'\U0001F6D1', '\u26A0', '\u2705'}


_REMOVED = '\x00'   # marks where a pictograph was removed; never present in ledger text


def shown_text(text):
    """Ledger text as a title or cell shows it: pictographs removed except 🛑, ⚠ and ✅.

    Only what a removal leaves behind is tidied: a pair of parentheses that held nothing but
    removed pictographs, and the spaces on either side of a removal. Text with nothing removed
    comes back exactly as written, so code such as "save()" or doubled spaces stay as they are
    (fix 12/05/2026: the first version deleted every empty "()" and every double space)."""
    text = text or ''
    out = PICTOGRAPH.sub(lambda m: m[0] if m[0].replace('\ufe0f', '') in ALLOWED_PICTOGRAPHS else _REMOVED, text)
    if _REMOVED not in out:
        return text
    out = re.sub(r'[ \t]*\(\s*(?:\x00\s*)+\)', _REMOVED, out)    # "(ship)" -> one removal mark
    out = re.sub(r'[ \t]*\x00+[ \t]*', ' ', out)                   # a removal and its spaces -> one space
    return out.strip()


# Blast Radius, Risk: Fix and Risk: No Fix are free text in the ledger ("🟢 Low — one
# view", "2-5 files (sync engine)"). The report reads the level word near the start and
# keeps the rest as a short note. The ledger's colored dots are dropped where a word
# exists, because they vary for the same word (🟢 Medium beside 🟡 Medium); a cell with
# a dot and no word is read from the dot, and its note says so.
RISK_LEVELS = {'critical': 0, 'high': 1, 'medium': 2, 'low': 3, 'cosmetic': 4, 'none': 4}
# The level word must open the cell: "Flat, low-affordance UI" names no level. A range
# such as "Medium-High" reads as its first word, as Fix Effort's "Small-Med" does.
_LEVEL = r'critical|crit|high|medium|med|low|cosmetic|none'
RISK_WORD = re.compile(rf'^({_LEVEL})(?:-(?:{_LEVEL}))?(?![\w-])', re.I)
DOT_LEVEL = {'🔴': 'high', '🟠': 'high', '🟡': 'medium', '🟢': 'low', '⚪': 'low'}
GLYPH = re.compile('[\U0001F300-\U0001FAFF☀-➿⬀-⯿️]')
NOT_RECORDED_SORT = 9999


def cell_text(cell):
    """A ledger cell as plain words: no emoji, <br> or Markdown emphasis."""
    text = re.sub(r'<br\s*/?>', ' ', cell or '', flags=re.I)
    # Strip emphasis and ~~strikethrough~~ markers, but keep a lone ~: "~13 files" is approximate.
    text = re.sub(r'~~|[*`]', '', GLYPH.sub('', shown_text(text))).strip()
    return '' if not text.strip('—–- ') else ' '.join(text.split())


def tidy_note(text):
    """The rest of a cell after its level: no leading dash or colon, and parentheses
    dropped only when one pair wraps the whole note, so "(zone migration) — re-scope"
    keeps both of its parentheses."""
    text = text.strip(' —–-:;,')
    if text.startswith('(') and text.endswith(')') and text.count('(') == 1:
        text = text[1:-1].strip()
    return text


def risk_reading(cell):
    """(level, note, sort) for a Risk: Fix or Risk: No Fix cell; level '' when none is readable."""
    text = cell_text(cell)
    if not text:
        return '', '', NOT_RECORDED_SORT
    word = RISK_WORD.match(text)
    if word:
        level_ = {'crit': 'critical', 'med': 'medium'}.get(word[1].lower(), word[1].lower())
        return level_, tidy_note(text[word.end():]), RISK_LEVELS[level_]
    dot = re.match(r'[\s*]*(🔴|🟠|🟡|🟢|⚪)', cell or '')
    if dot:
        level_ = DOT_LEVEL[dot[1]]
        return level_, "level read from the ledger's color dot; " + text, RISK_LEVELS[level_] + 0.5
    return '', text, 5


def blast_reading(cell):
    """(size, note, sort) for a Blast Radius cell; sorts by the largest number in its size."""
    text = cell_text(cell)
    if not text:
        return '', '', NOT_RECORDED_SORT
    split = re.match(r'([^(—]*)(.*)$', text)
    head, rest = split[1].strip(), tidy_note(split[2])
    numbers = [int(n) for n in re.findall(r'\d+', head)]
    if re.fullmatch(r'\d+(\s*-\s*\d+)?', head):
        head += ' file' if head == '1' else ' files'
    return head, rest, (max(numbers) if numbers else 999)


# Status carries a plain geometric mark plus the word (Terry kept these, 12/05/2026: they
# are not pictographs). Urgency and the risk columns carry a circle plus the word.
STATUS_ICON = {'open': '○', 'in-progress': '◐', 'blocked': '⊘', 'done-unverified': '◑',
               'done-verified': '✓', 'legacy-complete': '✓', 'withdrawn': '✕', 'unknown': '?'}


def status_html(status, label):
    return f'<span class="st st-{E(status)}"><span aria-hidden="true">{STATUS_ICON.get(status, "?")}</span> {E(label)}</span>'


def urgency_html(urgency):
    if urgency not in LEVEL_COLOR:
        return 'Unrated'
    return f'<span class="level">{circle(LEVEL_COLOR[urgency])}{E(urgency.title())}</span>'


def short_note(note, limit=90):
    """A cell note cut to one or two lines, the full text kept in the hover title."""
    if not note:
        return ''
    short = note if len(note) <= limit else note[:limit - 1].rsplit(' ', 1)[0] + '…'
    return f'<small class="cellnote" title="{E(note, quote=True)}">{E(short)}</small>'


def rating_html(col, cell, style):
    """HTML for a Blast Radius, Risk: Fix or Risk: No Fix cell."""
    if col == 'blast':
        head, note, _ = blast_reading(cell)
        word, kind = E(head), 'size'   # often a phrase ("Every multi-device user"), so it wraps
    else:
        head, note, _ = risk_reading(cell)
        word, kind = E(head.title()), 'level'
        if head:
            word = circle(LEVEL_COLOR[head]) + word
    if not head and not note:
        return 'Not recorded'
    return (f'<span class="{kind}">{word}</span>' if head else '') + short_note(note)


def cells(line):
    return [c.strip() for c in parse_status.split_row(line.strip().strip('|'))]  # shared escape-aware splitter


def plain(text):
    return re.sub(r'[*`~]', '', text).strip()


def level(text, choices, default):
    match = re.search(r'\b(' + '|'.join(choices) + r')\b', text, re.I)
    return match[1].lower() if match else default


def word_level(text, words):
    """First recognized word wins ("Small-Med" is small); no match is 'unrated'."""
    # Escape each word (a project word like "M+" or "(S)" is text, not a pattern) and
    # use lookarounds, since \b cannot sit after a word that ends in punctuation.
    alternation = '|'.join(re.escape(w) for w in sorted(words, key=len, reverse=True))
    match = re.search(r'(?<!\w)(' + alternation + r')(?!\w)', text, re.I)
    return words[match[1].lower()] if match else 'unrated'


# Per-project vocabulary, keyed by ledger path. Kept off the row so --query and
# the rendered row data never see it.
VOCAB = {}
VOCAB_KEYS = dict(effort_words=('effort', EFFORT), roi_words=('roi', ROI))


def parse_word_map(value, levels):
    """'XS=trivial, S=small' -> ({'xs': 'trivial', 's': 'small'}, [problems])."""
    mapping, problems = {}, []
    for part in (value or '').split(','):
        part = part.strip()
        if not part: continue
        word, sep, lvl = part.partition('=')
        word, lvl = word.strip().lower(), lvl.strip().lower()
        if not sep or not word or lvl not in levels or lvl == 'unrated':
            problems.append(part)
        else:
            mapping[word] = lvl
    return mapping, problems


def load_vocab(ledger_dir):
    """Read report_* keys from the project's registry (README.md block).

    report_effort_words / report_roi_words: 'WORD=level, ...' added to the built-in
    words (a project word wins over a built-in one). report_effort_column /
    report_roi_column: extra header names, comma-separated, tried after the defaults.
    Returns (vocab, notes). A missing registry is not an error: built-ins apply.
    """
    try:
        import registry
        reg = registry.read_registry(Path(ledger_dir))
    except Exception as exc:
        return {}, [f'{ledger_dir}: registry unreadable ({exc}); built-in report words only.']
    if reg.get('error') and 'no README.md' not in reg['error']:
        # read_registry reports a malformed block by returning an error, not raising.
        return {}, [f"{ledger_dir}: registry unreadable ({reg['error']}); built-in report words only."]
    cfg = reg.get('global', {}) or {}
    vocab, notes = {}, []
    for key, (field, levels) in VOCAB_KEYS.items():
        mapping, problems = parse_word_map(cfg.get('report_' + key), levels)
        if mapping: vocab[field + '_words'] = mapping
        if problems:
            notes.append(f"report_{key}: ignored {', '.join(problems)} (use WORD=level; levels: {', '.join(l for l in levels if l != 'unrated')}).")
    for field in ('effort', 'roi'):
        cols = [c.strip().lower() for c in (cfg.get(f'report_{field}_column') or '').split(',') if c.strip()]
        if cols: vocab[field + '_columns'] = cols
    if vocab:
        counts = ', '.join(f"{k.replace('_', ' ')}: {len(v)}" for k, v in vocab.items())
        notes.append(f'Project vocabulary from {Path(ledger_dir) / "README.md"} ({counts}).')
    return vocab, notes


# Internal row fields: never searched (--query and the page search both read public(row)) and
# never rendered. The parking fields are here so a search for "parked" cannot start matching
# every row by the field name alone (Astra, ledger-thinning r2, condition C1).
INTERNAL = {'vocab_key', 'parked', 'parked_reason', 'extra'}


def public(row):
    """The row without internal keys: never searched, never rendered."""
    return {k: v for k, v in row.items() if k not in INTERNAL}


# --rows-json: the selected rows as data, so another tool can draw them without a second ledger
# parser (Tablesmith U1, Terry 12/05/2026). The format is a contract: tests/test_html_report.py
# RowsJsonContractTests pins the envelope and the row keys. Add a key freely; renaming or removing
# one, or changing a value's type, needs ROWS_JSON_VERSION raised and the reference updated.
ROWS_JSON_FORMAT = 'unforget-rows'
ROWS_JSON_VERSION = 1
CRITERIA_KEYS = ['view','id','exclude_id','status','target','urgency','ledger','section','query','effort','roi',
                 'limit','blockers_only','include_set_aside','sort','columns','tag','tag_order']


def report_criteria(args):
    """The selection flags in force, as the HTML report records them."""
    return {k: getattr(args, k) for k in CRITERIA_KEYS if getattr(args, k, None)}


def report_time(args):
    now = dt.datetime.now().astimezone()
    if getattr(args, 'timezone', None):
        from zoneinfo import ZoneInfo
        now = now.astimezone(ZoneInfo(args.timezone))
    return now


def rows_document(selected, sources, warnings, args, generated):
    """The --rows-json document: the report's rows in report order, after filters, sorting and
    annotations, with what produced them. Each row is public(row) plus its parking state:
    parked is internal to the page only so a search for "parked" cannot match every row, and a
    consumer needs it to tell a parked row from one that can be started (Next N skips parked rows)."""
    rows = [dict(public(r), parked=bool(r.get('parked')), parked_reason=r.get('parked_reason') or None,
                 extra=dict(r.get('extra') or {})) for r in selected]
    return dict(format=ROWS_JSON_FORMAT, version=ROWS_JSON_VERSION, generated=generated.isoformat(timespec='seconds'),
                criteria=report_criteria(args), accounting=args.select_info['accounting'],
                sources=sources, warnings=warnings, extra_columns=list(getattr(args, 'extra_columns', None) or []),
                rows=rows)


def search_text(row):
    """What --query searches: the public row, plus any added-column names and values from an
    annotation's extra object. The field name "extra" itself is never searched (C1)."""
    return json.dumps([public(row), row.get('extra') or {}], ensure_ascii=False)


def page_search(row):
    """What the page's search box searches: the same row values, as plain words."""
    extra = row.get('extra') or {}
    words = [str(v) for v in public(row).values()] + [f'{k} {v}' for k, v in extra.items()]
    return ' '.join(' '.join(words).casefold().split())


def words_for(row, field, builtin):
    # vocab_key, not source: callers may rewrite source (e.g. to a relative path).
    custom = VOCAB.get(row.get('vocab_key') or row.get('source', ''), {}).get(field + '_words')
    return {**builtin, **custom} if custom else builtin


def effort_of(row):
    return word_level(row['effort'], words_for(row, 'effort', EFFORT_WORDS))


def roi_of(row):
    return word_level(row.get('roi', ''), words_for(row, 'roi', ROI_WORDS))


def read_ledger(path):
    """Read declared Status tables, preserving unresolved legacy states visibly."""
    path = Path(path).resolve()
    text = path.read_text(encoding='utf-8')
    lines, headers, section, rows, warnings, seen = text.splitlines(), [], '', [], [], set()
    marker = re.search(r'<!--\s*unforget-format:\s*v(\d+)\s*-->', text)
    if not marker or int(marker[1]) not in (1, 2):
        warnings.append(f'{path.name}: missing or unsupported format marker; read-only best-effort snapshot.')
    details = parse_status.detail_blocks(text)
    vocab, vocab_notes = load_vocab(path.parent)
    VOCAB[str(path)] = vocab
    warnings.extend(vocab_notes)

    def column(data, defaults, field):
        for name in list(defaults) + vocab.get(field + '_columns', []):
            if name in data: return data[name]
        return ''
    for n, line in enumerate(lines, 1):
        if line.startswith('#'):
            section = line.lstrip('# ').strip()
        if not line.startswith('|'):
            continue
        if DELIMITER.match(line):
            # A table's |---| line: neither a header nor a row, so never an unread-row warning.
            continue
        values = cells(line)
        if n < len(lines) and DELIMITER.match(lines[n]):
            headers = [plain(v).lower() for v in values]
            continue
        if 'status' not in headers or headers[0] not in ('#', 'id'):
            continue
        if not ID.fullmatch(plain(values[0])):
            # A ledger row whose id can't be read would silently drop out of the
            # report (and out of its blocker count). Say so instead.
            if plain(values[0]):
                warnings.append(f'{path.name}:{n}: row {plain(values[0])!r} was not read: its ID does not match the ledger ID format (verify reports it as unidentified-row).')
            continue
        if len(values) != len(headers):
            raise ValueError(f'{path}:{n}: {len(values)} cells, expected {len(headers)}. Resolve the malformed row before exporting.')
        data = dict(zip(headers, values))
        ident = plain(values[0])
        if ident in seen:
            raise ValueError(f'{path}:{n}: duplicate ID {ident}; reconcile before exporting.')
        seen.add(ident)
        status_text = data['status']
        evaluated = parse_status.parse_row(line, headers, details.get(ident, ''), fields=data)
        status = evaluated['effective_status']
        if evaluated['issues']:
            warnings.extend(f'{path.name}:{n}: {ident}: {issue}' for issue in evaluated['issues'])
        elif status == 'unknown':
            warnings.append(f'{path.name}:{n}: {ident} has ambiguous status; retained as unknown.')
        finding = data.get('finding', data.get('check', ''))
        text_levels = likelihood_from_text(line)
        target_text = data.get('target', '')
        if not target_text:
            compact = re.match(r'^\**\s*[🔴🔵🟡⚪🚢🌫️ ]*\b(THIS|NEXT|LATER|SOMEDAY)\b\s*·', finding)
            target_text = compact[1] if compact else ''
        target = level(target_text, ['THIS','NEXT','LATER','SOMEDAY'], 'Unassigned')
        target = target.upper() if target != 'Unassigned' else target
        urgency = level(data.get('urgency', data.get('urg', '')), ['critical','crit','high','medium','med','low'], 'unrated')
        if urgency == 'crit': urgency = 'critical'
        if urgency == 'med': urgency = 'medium'
        rows.append(dict(id=ident, ledger=path.name, source=str(path), line=n, section=section,
                         finding=finding, status=status, target=target, urgency=urgency,
                         blocker=evaluated['blocks_release'], completed=evaluated['completed'],
                         set_aside=evaluated['set_aside'], parked=evaluated.get('parked', False), parked_reason=evaluated.get('parked_reason'),
                         likelihood=evaluated['likelihood'] or '', basis=evaluated.get('basis') or '',
                         likelihood_text=(text_levels or [''])[0], likelihood_readings=text_levels,
                         onestar=data.get('1-star risk', ''),
                         blast=data.get('blast radius', ''), risk_fix=data.get('risk: fix', ''),
                         risk_no_fix=data.get('risk: no fix', ''),
                         integrity_issues=evaluated['issues'],
                         ux='unrated', ux_basis='', owner='', next='', effort=column(data, ('fix effort', 'effort', 'est'), 'effort') or 'Unrated',
                         roi=column(data, ('roi',), 'roi'), vocab_key=str(path), original=data, notes=[], detail=details.get(ident,''),
                         owner_kind='unassigned', owner_source='', owner_basis='',
                         verification=data.get('verification needed',''), verification_owed=status=='done-unverified',
                         last_checked=data.get('last checked',''), check_basis='', dependencies=data.get('dependencies',''),
                         reconciliation='', readiness='unknown', readiness_basis=''))
        row=rows[-1]
        recorded_owner=data.get('who acts next',data.get('owner',data.get('assignee','')))
        if recorded_owner and plain(recorded_owner).lower() not in ('—','-','unassigned','not recorded'):
            row.update(owner=plain(recorded_owner),owner_kind='person',owner_source='recorded',owner_basis='Assignment in the source table.')

    return rows, dict(path=str(path), ledger=path.name, sha256=hashlib.sha256(text.encode()).hexdigest(), rows=len(rows)), warnings


def annotate(rows, annotations):
    """Annotations never override ledger status, target, or release-gate membership."""
    if not isinstance(annotations, dict): raise ValueError('Annotations must be an object keyed by ledger::ID.')
    keyed = {r['ledger']+'::'+r['id']: r for r in rows}
    allowed = {'ux','ux_basis','owner','owner_kind','owner_source','owner_basis','next','title','notes',
               'verification','verification_owed','last_checked','check_basis','dependencies',
               'reconciliation','readiness','readiness_basis','extra'} | set(CLAIMS)
    # A user-added column may not carry the name of anything the ledger records, so it can never
    # act as a second ledger: every row field, every heading in the input ledgers' tables, the
    # page's column labels, the ledger's @tokens and the usual words for state and priority.
    reserved = RESERVED_EXTRA | {extra_name(h) for r in rows for h in r['original']}
    columns = {}
    for key, note in annotations.items():
        if key not in keyed: raise ValueError(f'Annotation does not match an input row: {key}')
        if not isinstance(note, dict) or set(note)-allowed:
            raise ValueError(f'{key}: annotations can only add presentation fields, not change source status or target.')
        for field, value in note.items():
            strings = isinstance(value, list) and all(isinstance(v,str) for v in value)
            if field=='notes': valid = strings
            elif field=='extra': valid = isinstance(value,dict)
            elif field=='evidence_path': valid = isinstance(value,str) or strings
            elif field=='verification_owed': valid = type(value) is bool
            else: valid = isinstance(value,str)
            if not valid: raise ValueError(f'{key}: invalid annotation type for {field}.')
        for name, value in (note.get('extra') or {}).items():
            norm = extra_name(name)
            if name != name.strip() or not norm:
                raise ValueError(f'{key}: added column name {name!r} needs a letter or digit and no leading or trailing spaces.')
            if norm in reserved:
                raise ValueError(f'{key}: added column {name!r} names a ledger field; added columns are page-only and cannot stand in for the ledger. Choose another name.')
            if columns.setdefault(norm, name) != name:
                raise ValueError(f'{key}: added column {name!r} is spelled {columns[norm]!r} elsewhere; use one spelling.')
            number = isinstance(value, (int, float)) and not isinstance(value, bool)
            if not (isinstance(value, (str, bool)) or (number and math.isfinite(value))):
                raise ValueError(f'{key}: added column {name!r} must be a string, number or boolean (write a date as YYYY-MM-DD).')
        if 'claimed_status' in note and note['claimed_status'] not in CLAIMABLE:
            raise ValueError(f"{key}: claimed_status must be one of {', '.join(sorted(CLAIMABLE))}.")
        if note.get('as_of'):
            try: dt.date.fromisoformat(note['as_of'])
            except ValueError: raise ValueError(f'{key}: as_of must be an ISO date (YYYY-MM-DD).')
        if 'ux' in note and (note['ux'] not in IMPACT or (note['ux']!='unrated' and not note.get('ux_basis'))):
            raise ValueError(f'{key}: UX estimate needs a valid level and ux_basis.')
        for field, choices in [('owner_kind',OWNER_KINDS),('owner_source',OWNER_SOURCES),('readiness',{'ready','waiting','unknown'})]:
            if field in note and note[field] not in choices: raise ValueError(f'{key}: invalid {field}.')
        if note.get('last_checked'):
            try: dt.date.fromisoformat(note['last_checked'])
            except ValueError: raise ValueError(f'{key}: last_checked must be an ISO date (YYYY-MM-DD).')
            if not note.get('check_basis'): raise ValueError(f'{key}: last_checked needs check_basis describing the actual check.')
        if note.get('readiness')=='ready' and not note.get('readiness_basis'):
            raise ValueError(f'{key}: ready needs readiness_basis; open alone does not mean ready.')
        row=keyed[key]
        assignment_fields={'owner','owner_kind','owner_source','owner_basis'}
        if assignment_fields & note.keys():
            # Never inherit recorded provenance when an annotation changes an assignment.
            source=note.get('owner_source','suggested')
            if source in {'recorded','explicit'} and not note.get('owner_basis'):
                raise ValueError(f'{key}: confirmed assignment needs owner_basis citing the source or instruction.')
            row.update(owner='',owner_kind='unassigned',owner_source=source,
                       owner_basis=note.get('owner_basis','Report suggestion; assignment has not been confirmed.'))
            if note.get('owner') and 'owner_kind' not in note: row['owner_kind']='person'
        row.update(note)
        if row['owner_kind'] in {'person','team'} and not row['owner'].strip():
            raise ValueError(f'{key}: named person/team needs an owner.')
        # A report cannot dismiss a check owed by the canonical status.
        if row['status']=='done-unverified': row['verification_owed']=True
    return list(columns.values())   # added-column names, in the order the annotations file first uses them


def extra_name(name):
    """Compare added-column names by letters and digits only: "Fix effort", "fix_effort" and
    "FIX-EFFORT" are one name."""
    return re.sub(r'[^0-9a-z]', '', str(name).casefold())


# Checkable claims an annotation may carry. check_annotations() tests each one at build
# time, so an annotation that has gone stale flags itself instead of waiting to be noticed.
CLAIMS = ('claimed_status', 'evidence_path', 'as_of')
CLAIMABLE = STATES | {'legacy-complete', 'unknown'}


def check_annotations(rows, base_dir, stale_after, today):
    """Turn an annotation's stale claims into a reconciliation reason. Returns (claims checked, rows flagged).

    claimed_status must equal the ledger's status; each evidence_path must exist (a relative
    path is read from base_dir, the annotations file's folder); as_of must be no more than
    stale_after days before today. A mismatch is added to the row's reconciliation reason,
    after any hand-written one. Status, target and release-gate membership never change."""
    checked = flagged = 0
    for r in rows:
        reasons = []
        claim = r.get('claimed_status')
        if claim:
            checked += 1
            if claim != r['status']:
                reasons.append(f"annotation says {claim}; ledger says @status:{r['status']}")
        paths = r.get('evidence_path') or []
        for item in ([paths] if isinstance(paths, str) else paths):
            checked += 1
            path = Path(item).expanduser()
            if not path.is_absolute(): path = Path(base_dir) / path
            if not path.exists():
                reasons.append(f'evidence not found: {item}')
        if r.get('as_of'):
            checked += 1
            age = (today - dt.date.fromisoformat(r['as_of'])).days
            if age > stale_after:
                reasons.append(f"annotation as_of {r['as_of']} is {age} days old (limit {stale_after})")
        if reasons:
            flagged += 1
            r['reconciliation'] = '; '.join(([r['reconciliation']] if r.get('reconciliation') else []) + reasons)
    return checked, flagged


def project_settings(directory):
    """Read only the registry beside each input; no global identity guesses or cache writes."""
    spec=importlib.util.spec_from_file_location('unforget_report_registry',Path(__file__).with_name('registry.py'))
    registry=importlib.util.module_from_spec(spec);spec.loader.exec_module(registry)
    config=registry.read_registry(Path(directory)).get('global', {}) or {}
    mode=config.get('report_user_label') or 'you'
    if mode not in {'you','name'}: raise ValueError('report_user_label must be you or name.')
    markers=(config.get('report_marker_style') or 'emoji').strip().lower()
    if markers not in MARKER_STYLES: markers='circles'  # retired key: any value is ignored
    return {'user_name':config.get('report_user_name') or '', 'user_label':mode,
            'assistant_label':config.get('report_assistant_label') or 'Coding assistant',
            'marker_style':markers}


def prepare_presentation(rows, settings=None):
    """Resolve labels and conservative suggestions without changing source obligations."""
    settings=settings or {}
    for r in rows:
        cfg=settings.get(str(Path(r['source']).parent),{})
        name=cfg.get('user_name','')
        user=name if cfg.get('user_label')=='name' and name else 'You'
        assistant=cfg.get('assistant_label') or 'Coding assistant'
        raw=r['owner'].strip()
        if raw.lower() in {'you','user','project user'} or (name and raw.casefold()==name.casefold()): r['owner_kind']='user'
        elif raw.lower() in {'assistant','coding assistant'}: r['owner_kind']='assistant'
        text=plain(r['finding']+' '+r['original']['status'])
        if r['owner_kind']=='unassigned' and not r['owner_source']:
            names=['USER','HUMAN']+([re.escape(name)] if name else [])
            if re.search(r'\b(?:'+'|'.join(names)+r')[- ](?:ONLY|ACTION)\b',text,re.I):
                r.update(owner_kind='user',owner_source='recorded',owner_basis='Source explicitly marks this as a user-only action.')
            elif re.search(r'\b(?:needs?|requires?|awaiting|blocked on)\s+(?:a\s+)?(?:physical device|device test|account access|user decision|your confirmation)\b',text,re.I):
                r.update(owner_kind='user',owner_source='suggested',owner_basis='The source describes a device, account, or decision requirement.')
            elif re.match(r'^(?:fix|rewrite|update|remove|add)\b',text,re.I) and re.search(r'\b(?:copy|code|test|script|documentation|HTML|CSS)\b',text,re.I) and r['status'] in {'open','in-progress'}:
                r.update(owner_kind='assistant',owner_source='suggested',owner_basis='The finding describes an implementation task; assignment has not been confirmed.')
        if r['owner_kind']=='user': r['owner']=user
        elif r['owner_kind']=='assistant': r['owner']=assistant
        elif r['owner_kind']=='unassigned': r['owner']='Unassigned'
        if r['verification'] and not r['completed']: r['verification_owed']=True
        if r['status']=='done-unverified': r['verification_owed']=True
        if r['dependencies'] or r['status']=='blocked' or r['verification_owed']: r['readiness']='waiting'
        if r['reconciliation'] or r['completed'] or r['status']=='unknown' or r['integrity_issues']: r['readiness']='unknown'


def sort_key(row, fields):
    keys = dict(blocker=not row['blocker'], urgency=URGENCY[row['urgency']], ux=IMPACT[row['ux']],
                target=TARGET[row['target']],
                effort=EFFORT[effort_of(row)], roi=ROI[roi_of(row)],
                id=row['id'], ledger=row['ledger'], status=row['status'],
                blast=blast_reading(row.get('blast'))[2], risk_fix=risk_reading(row.get('risk_fix'))[2],
                risk_no_fix=risk_reading(row.get('risk_no_fix'))[2],
                readiness=READINESS.get(row.get('readiness'), 1),
                likelihood=LIKELIHOOD_POS.get(likelihood_of(row)[0], 99),
                tag=row.get('tag_rank', 9999))
    return tuple(keys[k] for k in fields)+(row['ledger'],row['line'])


def select(rows, args):
    """Filter, sort, then cap. Records what it did in args.select_info for the report notes.

    Every row read lands in exactly one place, under the FIRST rule that excludes it
    (ledger-thinning r2, accepted by Astra 12/05/2026 with conditions C1 and C2):
    attribute filters, then the view (or --status, which replaces it), then set aside,
    then effort/ROI, then the limit; anything left is shown. Moving the set-aside test
    after the attribute filters changes no shown row (both only exclude); it makes a
    scoped report count only its own set-aside rows."""
    result, unclassified, hidden = [], dict(effort=0, roi=0), {}
    outside, by_view = {}, 0
    def out(name):
        outside[name] = outside.get(name, 0) + 1
    for r in rows:
        key=r['ledger']+'::'+r['id']
        if args.id and key not in args.id and r['id'] not in args.id: out('id'); continue
        if args.exclude_id and (key in args.exclude_id or r['id'] in args.exclude_id): out('exclude-id'); continue
        if args.blockers_only and not r['blocker']: out('blockers-only'); continue
        if args.target and r['target'] not in args.target: out('target'); continue
        if args.urgency and r['urgency'] not in args.urgency: out('urgency'); continue
        if args.ledger and r['ledger'] not in args.ledger: out('ledger'); continue
        if args.section and not any(s.casefold() in r['section'].casefold() for s in args.section): out('section'); continue
        if args.query and args.query.casefold() not in search_text(r).casefold(): out('search'); continue
        if args.status:
            # An explicit --status replaces the view, as it always has.
            if r['status'] not in args.status: out('status'); continue
        elif args.view == 'unfinished' and r['completed']: by_view += 1; continue
        elif args.view == 'completed' and not r['completed']: by_view += 1; continue
        # Rows set aside by likelihood are not actionable work (reference/pickup.md):
        # left out unless asked for, named by --id, or still a release blocker (a
        # report never hides a blocker). They are counted, never silently dropped.
        if (r.get('set_aside') and not r['completed'] and not r['blocker']
                and not getattr(args, 'include_set_aside', False) and not args.id):
            hidden[r['likelihood'] or 'unrated'] = hidden.get(r['likelihood'] or 'unrated', 0) + 1
            continue
        # Effort and ROI filters run last so the unclassified counts cover only rows
        # every other filter let through: those are the rows the filter may be hiding.
        for field, wanted, of in (('effort', args.effort, effort_of), ('roi', args.roi, roi_of)):
            if wanted:
                level_ = of(r)
                if level_ == 'unrated' and 'unrated' not in wanted: unclassified[field] += 1
                if level_ not in wanted: out(field); break
        else:
            result.append(r.copy())
    fields = list(args.sort)
    if args.limit and 'effort' not in fields: fields.append('effort')  # ties at the cut: faster fix first
    result.sort(key=lambda r:sort_key(r,fields))
    matched, extra, cut = len(result), 0, 0
    if args.limit and matched > args.limit:
        head = result[:args.limit]
        beyond = [r for r in result[args.limit:] if r['blocker']]  # a cap never hides a release blocker
        extra = len(beyond)
        cut = matched - args.limit - extra
        result = head + beyond
    for n,r in enumerate(result,1):r['rank']=n
    accounting = dict(
        read=len(rows), outside_scope=sum(outside.values()), outside_by_filter=outside,
        hidden_by_view=by_view, view_hides=('finished' if args.view == 'unfinished' else 'unfinished') if by_view else '',
        set_aside_hidden=sum(hidden.values()), past_limit=cut, shown=len(result),
        # A shown row parked for a reason other than likelihood, or a bare @parked one, is named
        # as a subset of shown, never added to the sum. A finished row is never "waiting".
        parked_shown=sum(1 for r in result if r.get('parked') and not r['completed']))
    accounting['in_scope'] = accounting['shown'] + by_view + accounting['set_aside_hidden'] + cut
    args.select_info = dict(matched=matched, shown=len(result), extra_blockers=extra, unclassified=unclassified,
                            set_aside_hidden=hidden, accounting=accounting)
    return result


FILTER_WORDS = {'id': '--id', 'exclude-id': '--exclude-id', 'blockers-only': '--blockers-only', 'target': 'target',
                'urgency': 'urgency', 'ledger': 'ledger', 'section': 'section', 'search': 'search', 'status': 'status',
                'effort': 'effort', 'roi': 'ROI'}


def accounting_line(args, ledgers):
    """One sentence that accounts for every row read (R5). Each row is counted once, under
    the first rule that excludes it, so a count is not a census of every filter (C2)."""
    a = args.select_info['accounting']
    names = ', '.join(dict.fromkeys(ledgers)) or 'the input ledgers'
    parts = [f"Read {a['read']} row{'s' if a['read'] != 1 else ''} from {names}; each is counted once, under the first rule that excludes it."]
    if a['outside_scope']:
        by = ', '.join(f"{FILTER_WORDS.get(k, k)} {n}" for k, n in a['outside_by_filter'].items())
        parts.append(f"Outside this report's filters: {a['outside_scope']} ({by}).")
    # Later rules (set aside by likelihood, effort, ROI, the limit) can still exclude a row this
    # group would reveal, so the advice always says so rather than listing only the flags in force
    # (Astra, ledger-thinning-build r1 and r2, C2).
    if a['hidden_by_view']:
        parts.append(f"Hidden by the view: {a['hidden_by_view']} {a['view_hides']} (show them with --view all; "
                     "set-aside rules, other filters and the limit still apply).")
    if a['set_aside_hidden']:
        hidden = args.select_info['set_aside_hidden']
        kinds = ', '.join(f'{k} {n}' for k, n in sorted(hidden.items()))
        later = ' Counted before the effort and ROI filters, so some may stay hidden.' if (args.effort or args.roi) else ''
        parts.append(f"Set aside by likelihood: {a['set_aside_hidden']} ({kinds}); --include-set-aside shows them, and other filters still apply.{later}")
    if a['past_limit']:
        parts.append(f"Past the limit of {args.limit}: {a['past_limit']} (release blockers are never cut; raise --limit to see more).")
    waiting = f", {a['parked_shown']} of them parked and waiting for you" if a['parked_shown'] else ''
    parts.append(f"Shown: {a['shown']}{waiting}.")
    return ' '.join(parts)


def selection_notes(args):
    """Report notes describing what select() cut or could not classify. Call after select()."""
    info, notes = args.select_info, []
    notes.append(accounting_line(args, getattr(args, 'ledger_names', [])))
    for field, flag in (('effort', args.effort), ('roi', args.roi)):
        if flag and info['unclassified'][field]:
            notes.append(f"{info['unclassified'][field]} row(s) that passed every other filter have no recognizable {field} and are excluded by --{field}; rerun with --{field} unrated to see them, or map their words with report_{field}_words in the ledger README's registry block.")
    return notes


def natural(text):
    """Sort key that puts P2 before P10."""
    return [int(t) if t.isdigit() else t.casefold() for t in re.split(r'(\d+)', text)]


def apply_tags(rows, pattern, order):
    """Set each row's tag (the pattern's first group, searched in the row's cells and
    detail block) and its rank: its place in order when given, else natural order.
    Returns the tags in rank order. Untagged rows rank last; a tag missing from order
    ranks after the listed ones."""
    for r in rows:
        text = ' '.join([r['finding'], *r['original'].values(), r.get('detail', '')])
        match = pattern.search(text)
        r['tag'] = match[1] if match and match[1] else ''
    found = sorted({r['tag'] for r in rows if r['tag']}, key=natural)
    ranked = [t for t in order if t in found] + [t for t in found if t not in order]
    for r in rows:
        r['tag_rank'] = ranked.index(r['tag']) if r['tag'] else 9999
    return ranked


def other_ledgers(paths):
    """Ledgers beside the inputs that this report did not read. Read-only.

    For each input's folder: every ledger its registry lists, plus any *UNFORGET.md file
    in the folder that the registry does not list. Each is read with the same reader, for
    its unfinished and release-blocker counts, so a one-ledger report never reads as the
    whole project. Returns a list of dicts (path, name, role, registered, unfinished,
    blockers, problem)."""
    import registry
    included = {Path(p).resolve() for p in paths}
    found, seen = [], set()
    for folder in dict.fromkeys(Path(p).resolve().parent for p in paths):
        reg = registry.read_registry(folder)
        listed = {}
        for entry in reg.get('ledgers') or []:
            if entry.get('path'):
                listed[(folder / entry['path']).resolve()] = entry
        candidates = list(listed) + sorted(f.resolve() for f in folder.glob('*UNFORGET.md') if f.resolve() not in listed)
        for path in candidates:
            if path in included or path in seen:
                continue
            seen.add(path)
            entry = listed.get(path, {})
            item = dict(path=str(path), name=path.name, role=entry.get('role') or '', registered=path in listed,
                        unfinished=None, blockers=None, problem='')
            if not path.exists():
                item['problem'] = 'listed in the registry, but the file is missing'
            else:
                try:
                    rows, _, _ = read_ledger(path)
                    item.update(unfinished=sum(not r['completed'] for r in rows), blockers=sum(r['blocker'] for r in rows))
                except (ValueError, OSError) as exc:
                    item['problem'] = f'could not be read: {exc}'
            found.append(item)
    return found


def others_html(others):
    """The "Other ledgers in this project" note: what this report did not read, and how to add it."""
    if not others:
        return ''
    unlisted = sum(not o['registered'] for o in others)
    head = (f'{len(others)} more ledger' + ('' if len(others) == 1 else 's') + ' beside the ones read'
            + (f', {unlisted} not in the registry' if unlisted else ''))
    items = []
    for o in others:
        if o['problem']:
            counts = E(o['problem'])
        else:
            counts = f"{o['unfinished']} unfinished, {o['blockers']} release blocker" + ('' if o['blockers'] == 1 else 's')
        where = E(o['role']) + ' · ' if o['role'] else ''
        flag = '' if o['registered'] else ' <span class="badge">Not in the registry</span>'
        items.append(f'<li><b>{E(o["name"])}</b>{flag} · {where}{counts}<br><code>--file {E(shlex.quote(o["path"]))}</code></li>')
    return (f'<details class="others"><summary><b>Other ledgers in this project:</b> {E(head)}. '
            f'Their rows are not in this report or its counts.</summary><ul>{"".join(items)}</ul>'
            f'<p>Add one with another <code>--file</code>. Not in the registry means the project\'s ledger README does not list it.</p></details>')


def order_sentence(keys):
    """The report's ranking in words, shown on the page so the order is never a hidden score."""
    return 'Order: ' + ', then '.join(SORT_WORDS.get(k, k) for k in keys) + '; ties keep ledger order.'


def progress_html(rows, label, compact=False, basis=''):
    """A progress bar over rows (the report's scope, completed rows included), weighted by fix effort.

    Done counts in full, done-unverified (proof owed) counts half, withdrawn rows are left
    out of both sides. Returns '' when there is nothing to measure."""
    counted = [r for r in rows if r['status'] != 'withdrawn']
    if not counted:
        return ''
    weight = lambda r: EFFORT_WEIGHT[effort_of(r)]
    total = sum(weight(r) for r in counted)
    done = sum(weight(r) for r in counted if r['completed'])
    owed = sum(weight(r) for r in counted if r['status'] == 'done-unverified')
    pct = lambda w: 100 * w / total
    n_done = sum(r['completed'] for r in counted)
    n_owed = sum(r['status'] == 'done-unverified' for r in counted)
    n_left = len(counted) - n_done - n_owed
    overall = round(pct(done + owed / 2))
    text = (f'{overall}% · {n_done} done, {n_owed} proof owed (counted half), {n_left} to do, '
            f'of {len(counted)} row' + ('' if len(counted) == 1 else 's'))
    if compact:
        # One line per card: the parts that are not zero ("2% · 3 proof owed · 37 to do").
        parts = [f'{n} {word}' for n, word in ((n_done, 'done'), (n_owed, 'proof owed'), (n_left, 'to do')) if n]
        text = ' · '.join([f'{overall}%'] + parts)
        return (f'<div class="pstep"><p><b>{E(label)}</b> <span>{E(text)}</span></p>'
                f'<div class="pbar" role="img" aria-label="{E(label + ": " + text, quote=True)}">'
                f'<span class="p-done" style="width:{pct(done):.1f}%"></span>'
                f'<span class="p-owed" style="width:{pct(owed) / 2:.1f}%"></span></div></div>')
    return (f'<section class="progress" aria-label="Progress"><p><b>Progress: {E(label)}</b> '
            f'<span>{E(text)}</span></p>'
            f'<div class="pbar" role="img" aria-label="{E(text, quote=True)}">'
            f'<span class="p-done" style="width:{pct(done):.1f}%"></span>'
            # Drawn at half width, as it is counted, so the filled length equals the percentage.
            f'<span class="p-owed" style="width:{pct(owed) / 2:.1f}%"></span></div>'
            f'<p class="pkey"><span><i class="p-done"></i> ✓ Done</span><span><i class="p-owed"></i> ◑ Proof owed (half)</span>'
            f'<span><i class="p-left"></i> ○ To do</span> <small>Weighted by fix effort (trivial 0.5, small 1, '
            f'medium 3, large 8, unrated 1), not hours. Withdrawn rows are not counted.'
            + (f' {E(basis)}' if basis else '') + '</small></p></section>')


def parser():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--file',action='append',required=True,type=Path,help='Canonical input ledger; repeat for multiple ledgers.')
    p.add_argument('--output',required=True,type=Path)
    p.add_argument('--title',default='Unfinished ledger')
    p.add_argument('--view',choices=['unfinished','all','completed'],default='unfinished')
    p.add_argument('--blockers-only',action='store_true')
    p.add_argument('--include-set-aside',action='store_true',help='Include rows set aside by likelihood (@parked:likelihood); they are left out and counted by default.')
    p.add_argument('--status',action='append',choices=sorted(STATES|{'unknown','legacy-complete'}))
    p.add_argument('--target',action='append',choices=list(TARGET))
    p.add_argument('--urgency',action='append',choices=list(URGENCY))
    p.add_argument('--ledger',action='append')
    p.add_argument('--section',action='append')
    p.add_argument('--query')
    p.add_argument('--effort',action='append',choices=list(EFFORT),help='Fix effort level (trivial, small, medium, large, unrated); repeat for several.')
    p.add_argument('--roi',action='append',choices=list(ROI),help='ROI level (excellent, good, fair, marginal, poor, unrated); repeat for several.')
    p.add_argument('--limit',type=int,help='Show at most N rows after sorting; release blockers beyond the cut are still shown and counted.')
    p.add_argument('--id',action='append',help='Include an ID or filename.md::ID; repeat for a reviewed custom subset.')
    p.add_argument('--exclude-id',action='append',help='Exclude a reviewed duplicate/pointer ID or filename.md::ID.')
    p.add_argument('--sort',default='blocker,urgency,ux',help='Ordered comma-separated keys: '+','.join(SORTS)+'; or recommended (= '+','.join(RECOMMENDED)+').')
    p.add_argument('--next',type=int,default=DEFAULT_NEXT,metavar='N',help=f'The "Next N to start" filter marks the first N startable rows in report order (default {DEFAULT_NEXT}).')
    p.add_argument('--tag',metavar='REGEX',help='Read a plan tag from each row: the first capture group of REGEX, e.g. "closes at (P[0-9])". Adds the tag column and sort key; --sort recommended then ranks by it first.')
    p.add_argument('--tag-order',metavar='T1,T2',help='The order of tags, e.g. P0,P1,P2; unlisted tags follow in natural order.')
    p.add_argument('--tag-label',default='Plan step',help='Heading for the tag column (default Plan step).')
    p.add_argument('--progress',action='store_true',help='Show a progress bar over the report scope, completed rows included, weighted by fix effort.')
    p.add_argument('--columns',default=','.join(DEFAULT_COLUMNS),help='Visible columns: '+','.join(COLUMNS))
    p.add_argument('--annotations',type=Path)
    p.add_argument('--stale-after',type=int,default=DEFAULT_STALE_AFTER,metavar='DAYS',help=f'An annotation whose as_of is more than DAYS old needs reconciliation (default {DEFAULT_STALE_AFTER}).')
    p.add_argument('--marker-style',choices=MARKER_STYLES,help='Retired 12/05/2026: every level is drawn as a circle plus its word. Accepted and ignored, so older commands still run.')
    p.add_argument('--user-name',help='Explicit project user name; never inferred from paths or login names.')
    p.add_argument('--user-label',choices=['you','name'],help='Override the registry display preference for this report.')
    p.add_argument('--assistant-label',help='Override Coding assistant for this report.')
    p.add_argument('--timezone',help='IANA timezone for generation time, e.g. America/Denver.')
    p.add_argument('--scope-note',default='Only the explicitly listed source ledgers were read.')
    p.add_argument('--note',action='append',default=[])
    p.add_argument('--rows-json',type=Path,metavar='FILE',help='Also write the report\'s rows (after filters, sorting and annotations, in report order) as JSON to FILE; see reference/html-report.md "Rows as JSON".')
    p.add_argument('--force',action='store_true',help='Replace an existing HTML or --rows-json output when explicitly requested.')
    return p


COLUMN_LABELS = {'id':'ID','finding':'Item','ux':'User impact','blocker':'Release gate','effort':'Fix effort',
            'roi':'Value (ROI)', 'target':'Release target','owner':'Who acts next','next':'Next action','last_checked':'Last checked',
            'verification':'Verification needed','reconciliation':'Needs reconciliation','likelihood':'Likelihood','onestar':'1-Star Risk',
            'blast':'Blast radius','risk_fix':'Risk: Fix','risk_no_fix':'Risk: No Fix','tag':'Plan step'}
# Names an added column (an annotation's extra object) may not use; see annotate(). Compared by
# extra_name(), so case, spaces and punctuation do not matter.
RESERVED_EXTRA = {extra_name(n) for n in (
    *COLUMNS, *SORTS, *COLUMN_LABELS.values(), 'rank', 'title', 'source', 'line', 'section', 'ledger', 'completed',
    'set_aside', 'set aside', 'parked', 'parked_reason', 'basis', 'likelihood_text', 'likelihood_readings',
    'integrity_issues', 'notes', 'detail', 'original', 'vocab_key', 'source_link', 'tag_rank', 'extra',
    'ux_basis', 'owner_kind', 'owner_source', 'owner_basis', 'check_basis', 'dependencies', 'readiness_basis',
    'verification_owed', 'claimed_status', 'evidence_path', 'as_of',
    '#', 'check', 'urg', 'est', 'fix effort', 'who acts next', 'assignee', '1-star risk', 'risk: fix', 'risk: no fix',
    'verification needed', 'last checked', 'verified', 'reach check', 'reachable when',
    'state', 'done', 'complete', 'closed', 'resolved', 'priority', 'severity', 'blocked', 'blocking')}


def render(rows, sources, warnings, args, total_blockers):
    template=(Path(__file__).resolve().parent.parent/'assets/html-report.html').read_text(encoding='utf-8')
    labels={**COLUMN_LABELS,'tag':getattr(args,'tag_label',None) or 'Plan step'}
    extras=getattr(args,'extra_columns',None) or []
    style=getattr(args,'marker_style',None) or 'emoji'
    next_n=next_left=getattr(args,'next',None) or DEFAULT_NEXT
    statuses={'done-unverified':'Awaiting verification','done-verified':'Verified complete','in-progress':'In progress',
              'legacy-complete':'Completed (legacy claim)','open':'Open','blocked':'Blocked','withdrawn':'Withdrawn','unknown':'Needs review'}
    heads=''.join(f'<th scope="col"><button data-col="{n}">{E(labels.get(k,k.title()))} ↕</button></th>' for n,k in enumerate(args.columns))
    heads+=''.join(f'<th scope="col" class="added" title="Added column from the annotations file; not in the ledger"><button data-col="{n}">{E(name)} ↕</button></th>'
                   for n,name in enumerate(extras,len(args.columns)))
    body=[]
    source_order = {(r['ledger'], r['line']): n for n, r in enumerate(sorted(rows, key=lambda r: (r['ledger'], r['line'])))}
    for r in rows:
        vals=[]
        for col in args.columns:
            value=str(r.get(col,''))
            if col=='finding':
                title=shown_text(r.get('title') or plain(r['finding']))
                short=title if len(title)<=180 else title[:177].rsplit(' ',1)[0]+'…'
                source_path=Path(r.get('source_link') or r['source'])
                uri=source_path.as_uri() if source_path.is_absolute() else quote(source_path.as_posix(),safe='/')
                details=f'<p><b>Source:</b> <a href="{E(uri,quote=True)}">{E(r["ledger"])}</a> · line {r["line"]}</p>'
                for label,key,default in [('Who acts next','owner','Unassigned'),('Assignment evidence','owner_basis','Not recorded'),
                    ('Next action','next','Not recorded'),('Verification needed','verification','Procedure not recorded' if r['verification_owed'] else 'Not recorded'),
                    ('Last checked','last_checked','Not recorded'),('Check evidence','check_basis','Not recorded'),
                    ('Dependencies','dependencies','Not recorded'),('Readiness evidence','readiness_basis','Not recorded')]:
                    details+=f'<p><b>{label}:</b> {E(shown_text(r.get(key)) or default)}</p>'
                if r['reconciliation']: details+='<p class="notice"><b>Needs reconciliation:</b> '+E(r['reconciliation'])+'</p>'
                if r['ux_basis']:details+='<p><b>User-impact estimate:</b> '+E(r['ux_basis'])+'</p>'
                details+=''.join('<p class="notice">'+E(n)+'</p>' for n in r['integrity_issues'] + r['notes'])
                details+='<dl>'+''.join(f'<dt>{E(k.title())}</dt><dd>{E(v)}</dd>' for k,v in r['original'].items())+'</dl>'
                if r['detail']: details+='<details><summary>Evidence and history from the ledger</summary><pre>'+E(r['detail'])+'</pre></details>'
                badges=('<span class="badge reconciliation">Needs reconciliation</span>' if r['reconciliation'] else '')
                if r['blocker']: badges+='<span class="badge blocker">Release blocker</span>'
                value=f'<strong>{E(short)}</strong>{badges}<details><summary>Evidence, verification &amp; ratings</summary>{details}</details>'
            elif col=='blocker':value='<span class="badge">'+('Blocks release' if r['blocker'] else 'Not gated')+'</span>'
            elif col=='ux':value=E(r['ux'].title())+(' <small>Estimated · basis in details</small>' if r['ux']!='unrated' else '')
            elif col=='owner':
                value=E(shown_text(r['owner']) or 'Unassigned')
                if r['owner_source']:
                    text={'suggested':'Suggested','recorded':'Recorded assignment','explicit':'Explicitly assigned'}[r['owner_source']]
                    value+=f'<small class="assignment {E(r["owner_source"])}">{text}</small>'
            elif col=='status':value=status_html(r['status'],statuses[r['status']])
            elif col=='urgency':value=urgency_html(r['urgency'])
            elif col=='tag':value=E(shown_text(r.get('tag')) or 'Untagged')
            elif col=='likelihood':
                level_,source=likelihood_of(r)
                value=likelihood_label(level_,r.get('basis') if source=='token' else None,style)
                readings=r.get('likelihood_readings') or []
                if source=='text':
                    # Every level the text names, in the order written; the row sorts by the first.
                    # Only the first carries its band marker: two dots side by side could put
                    # red beside green, and the first is the one the row is sorted by.
                    value=' · '.join([likelihood_label(readings[0],None,style)]+[E(lv.title()) for lv in readings[1:]])
                    value+='<small>from the row’s text'+('; sorted by the first' if len(readings)>1 else '')+'</small>'
                elif readings and readings!=[r['likelihood']]:
                    value+='<small>row text says '+E(' · '.join(lv.title() for lv in readings))+'</small>'
            elif col=='onestar':value=onestar_label(r.get('onestar'),style)
            elif col in ('blast','risk_fix','risk_no_fix'):value=rating_html(col,r.get(col),style)
            else:value=E(shown_text(value) or 'Not recorded')
            sortvalue=sort_key(r,[col])[0] if col in SORTS else r.get(col,'')
            if col=='likelihood':sortvalue=f"{sortvalue:02d}"
            if col=='onestar':sortvalue=next((str(n) for g,n in ONESTAR_ORDER if g in r.get('onestar','')),'9')
            if isinstance(sortvalue,bool):sortvalue=int(sortvalue)
            vals.append(f'<td data-label="{E(labels.get(col,col.title()),quote=True)}" data-value="{E(str(sortvalue),quote=True)}">{value}</td>')
        for name in extras:
            # An added column's cell: page-only, never read back as ledger data.
            raw=(r.get('extra') or {}).get(name)
            if raw is None: shown,sortvalue='',''
            elif isinstance(raw,bool): shown,sortvalue=('Yes' if raw else 'No'),int(raw)
            else: shown,sortvalue=shown_text(str(raw)),raw
            vals.append(f'<td data-label="{E(name,quote=True)}" data-value="{E(str(sortvalue),quote=True)}">{E(shown)}</td>')
        search=page_search(r)
        # Each quick filter is independent of presentation wording and never changes the source gate.
        # "Next N": the first N rows, in this report's order, that can be started now.
        # A parked row, bare or with a reason, is never a "start next" suggestion (pickup.md,
        # list.md), even when it is shown; a parked THIS row still blocks release.
        startable=not r['completed'] and r['status']!='blocked' and r['readiness']!='waiting' and not r.get('parked')
        is_next=startable and next_left>0
        if is_next: next_left-=1
        flags={'mine':r['owner_kind']=='user','ready':r['readiness']=='ready',
               'verification':r['verification_owed'],'reconciliation':bool(r['reconciliation']),'next':is_next}
        attrs=' '.join(f'data-{k}="{str(v).lower()}"' for k,v in flags.items())
        body.append(f'<tr data-source-order="{source_order[(r["ledger"], r["line"])]}" data-rank="{r["rank"]}" data-blocker="{str(r["blocker"]).lower()}" data-status="{E(r["status"])}" data-ledger="{E(r["ledger"])}" data-search="{E(search,quote=True)}" {attrs}>'+''.join(vals)+'</tr>')
    criteria=report_criteria(args)
    options=lambda key: '<option value="">All</option>'+''.join(f'<option value="{E(v,quote=True)}">{E(statuses.get(v,v) if key=="status" else v)}</option>' for v in sorted({str(r[key]) for r in rows}))
    now=getattr(args,'generated',None) or report_time(args)
    data={'TITLE':E(args.title),'DATE':E(now.isoformat(timespec='seconds')),
          'HAS_BLOCKERS':str(total_blockers>0).lower(),'COUNT':str(len(rows)),'BLOCKERS':str(sum(r['blocker'] for r in rows)),'TOTAL_BLOCKERS':str(total_blockers),
          'UNFINISHED':str(sum(not r['completed'] for r in rows)),
          'RECONCILE':str(sum(bool(r['reconciliation']) for r in rows)),
          'OWED':str(sum(r['verification_owed'] for r in rows)), 'HEADERS':heads,'ROWS':''.join(body),
          'SCOPE':E(args.scope_note),'CRITERIA':E(json.dumps(criteria,ensure_ascii=False)),
          'NOTES':''.join('<li>'+E(x)+'</li>' for x in args.note+warnings),
          'SELECTION':''.join('<p class="notice"><b>'+E(x)+'</b></p>' for x in (selection_notes(args) if getattr(args,'select_info',None) else [])),
          'SOURCES':''.join(f'<li>{E(s["path"])} · {s["rows"]} source rows · SHA-256 <code>{s["sha256"]}</code></li>' for s in sources),
          'STATUS_OPTIONS':options('status'),'LEDGER_OPTIONS':options('ledger'),
          'NEXT_N':str(next_n),'ORDER':E(order_sentence(args.sort)),
          'RANK_LABEL':'Recommended order' if getattr(args,'recommended',False) else 'Report order',
          'CAPTION_ORDER':E(('Rows are in recommended order (' if getattr(args,'recommended',False) else 'Rows are in report order (')+order_sentence(args.sort)[len('Order: '):].rstrip('.')+'). '),
          'PROGRESS':getattr(args,'progress_html','') or '',
          'OTHERS':others_html(getattr(args,'others',None) or [])}
    return re.sub(r'@@([A-Z_]+)@@',lambda m:data[m[1]],template)


def main():
    p=parser();args=p.parse_args()
    try:
        args.sort=args.sort.split(',');args.columns=args.columns.split(',')
        args.recommended='recommended' in args.sort
        if args.recommended:
            plan=(['tag'] if args.tag else [])+RECOMMENDED
            args.sort=[k for key in args.sort for k in (plan if key=='recommended' else [key])]
            args.sort=list(dict.fromkeys(args.sort))
        if args.next<1:raise ValueError('--next must be at least 1.')
        tag_pattern=None
        if args.tag:
            try: tag_pattern=re.compile(args.tag)
            except re.error as exc: raise ValueError(f'--tag is not a valid regular expression: {exc}')
            if tag_pattern.groups<1: raise ValueError('--tag needs a capture group: the tag is its first group.')
        elif 'tag' in args.sort or 'tag' in args.columns: raise ValueError('The tag column and sort key need --tag.')
        if not args.sort or set(args.sort)-set(SORTS):raise ValueError('Unknown sort key.')
        if not args.columns or set(args.columns)-set(COLUMNS) or len(set(args.columns))!=len(args.columns):raise ValueError('Unknown or duplicate column.')
        if 'finding' not in args.columns or 'id' not in args.columns:raise ValueError('Keep id and finding columns so provenance remains reachable.')
        if args.limit is not None and args.limit < 1:raise ValueError('--limit must be at least 1.')
        if args.stale_after < 0:raise ValueError('--stale-after must be 0 or more days.')
        paths=[p.resolve() for p in args.file]
        if len(set(paths))!=len(paths) or len({p.name for p in paths})!=len(paths):raise ValueError('Input ledger paths and names must be distinct.')
        output=args.output.resolve()
        if output.suffix.lower() not in ('.html','.htm'):raise ValueError('Output must be an HTML file.')
        if output in paths or output==getattr(args.annotations,'resolve',lambda:None)():raise ValueError('Output cannot replace an input.')
        if output.exists() and not args.force:raise ValueError('Output exists; use a new filename or --force for an authorized replacement.')
        rows_json=args.rows_json.resolve() if args.rows_json else None
        if rows_json:
            if rows_json.suffix.lower()!='.json':raise ValueError('--rows-json must be a .json file.')
            if rows_json in paths or rows_json==output or rows_json==getattr(args.annotations,'resolve',lambda:None)():raise ValueError('--rows-json cannot replace an input or the HTML output.')
            if rows_json.exists() and not args.force:raise ValueError('--rows-json file exists; use a new filename or --force for an authorized replacement.')
        rows,sources,warnings=[],[],[]
        for path in paths:
            r,s,w=read_ledger(path);rows+=r;sources.append(s);warnings+=w
        settings={}
        for path in paths:
            cfg=project_settings(path.parent)
            for field in ('user_name','user_label','assistant_label'):
                if getattr(args,field,None) is not None: cfg[field]=getattr(args,field)
            settings[str(path.parent)]=cfg
        # Markers are always circles (Terry, 12/05/2026); --marker-style and report_marker_style are retired and ignored.
        args.marker_style='circles'
        args.note.append('Levels: each rating shows a circle and its word. Red: Critical, or Certain and Probable. Blue: High, or Likely. Yellow: Medium, or Unlikely. White: Low, or Rare and Improbable. The word gives the level; the circle only repeats it.')
        checks=None
        if args.annotations:
            args.extra_columns=annotate(rows,json.loads(args.annotations.read_text(encoding='utf-8')))
            if args.tag and extra_name(args.tag_label) in {extra_name(c) for c in args.extra_columns}:
                raise ValueError(f'An added column is named like the tag column ({args.tag_label!r}); rename one.')
            if args.extra_columns:
                args.note.append('Added columns from the annotations file, shown on this page only and never written to the ledger: '+', '.join(args.extra_columns)+'.')
            today=dt.date.today()
            if args.timezone:
                from zoneinfo import ZoneInfo
                today=dt.datetime.now(ZoneInfo(args.timezone)).date()
            checked,flagged=check_annotations(rows,args.annotations.resolve().parent,args.stale_after,today)
            checks=dict(checked=checked,flagged=flagged)
            args.note.append(f'Annotation checks: {checked} claim(s) checked against the ledger and disk; {flagged} row(s) need reconciliation (as_of limit {args.stale_after} days).'
                             if checked else 'Annotation checks: no annotation carries a checkable claim (claimed_status, evidence_path or as_of).')
        prepare_presentation(rows,settings)
        tags=apply_tags(rows,tag_pattern,[t.strip() for t in (args.tag_order or '').split(',') if t.strip()]) if tag_pattern else []
        if args.progress:
            # The bar measures the report's scope with completed rows put back: the same
            # filters, any view, no status filter, no limit.
            scope=copy.copy(args);scope.view='all';scope.status=None;scope.limit=None;scope.include_set_aside=True
            label=args.query or (', '.join(args.section) if args.section else args.title)
            scoped=select(rows,scope)
            # When the bar's rows are not the table's rows, state the bar's basis directly. It is
            # not inferred from the table's exclusion counts, which are taken before the effort and
            # ROI filters and so cannot say which rows the bar counts (Astra, ledger-thinning-build
            # r1, C2). Selection and the bar's numbers are unchanged.
            key=lambda r:(r['ledger'],r['id'])
            table=copy.copy(args);table_ids={key(r) for r in select(rows,table)}
            bar_ids={key(r) for r in scoped if r['status']!='withdrawn'}
            basis=('Its rows differ from the table\'s: the bar counts every row this report\'s filters allow, '
                   'in any status and including set-aside rows, before --status and --limit, and leaves out '
                   'withdrawn rows.') if bar_ids!=table_ids else ''
            args.progress_html=progress_html(scoped,label,basis=basis)
            if tags:
                # One bar per plan step, in plan order: how far each step has got.
                bars=[progress_html([r for r in scoped if r['tag']==t],f'{args.tag_label} {t}',True) for t in tags]
                untagged=[r for r in scoped if not r['tag']]
                if untagged: bars.append(progress_html(untagged,'Untagged rows',True))
                args.progress_html+='<section class="progress psteps" aria-label="Progress by plan step">'+''.join(bars)+'</section>'
        args.others=other_ledgers(paths)
        args.ledger_names=[p.name for p in paths]
        selected=select(rows,args)
        args.generated=report_time(args)
        report=render(selected,sources,warnings,args,sum(r['blocker'] for r in rows))
        warnings=warnings+selection_notes(args)   # still reported to the caller on stdout
        # Both documents are built before either is written, so a row that cannot be written as
        # JSON stops the build before the HTML lands.
        rows_text=json.dumps(rows_document(selected,sources,warnings,args,args.generated),ensure_ascii=False,indent=1)+'\n' if rows_json else None
        output.parent.mkdir(parents=True,exist_ok=True);output.write_text(report,encoding='utf-8')
        if rows_json:rows_json.parent.mkdir(parents=True,exist_ok=True);rows_json.write_text(rows_text,encoding='utf-8')
        print(json.dumps(dict(output=str(output),rows_json=str(rows_json) if rows_json else None,rows=len(selected),matched=args.select_info['matched'],unclassified=args.select_info['unclassified'],set_aside_hidden=args.select_info['set_aside_hidden'],accounting=args.select_info['accounting'],blockers_in_report=sum(r['blocker'] for r in selected),blockers_in_inputs=sum(r['blocker'] for r in rows),annotation_checks=checks,marker_style=args.marker_style,other_ledgers=[{k:o[k] for k in ('path','registered','unfinished','blockers','problem')} for o in args.others],warnings=warnings)))
    except (ValueError,OSError,TypeError,KeyError) as e:p.error(str(e))

if __name__=='__main__':main()
