#!/usr/bin/env python3
r"""verify / doctor: the unforget integrity lint.

Read-only. Audits a ledger for the decay failures the Maintenance & Integrity
design spec (§4) targets — the checks that turn "a row misled a session" into
"the lint caught it before it misled anyone." Reuses parse_status (Phase 1) for
status/tier/contradiction and registry (Phase 2) for drift.

Checks (§4a):
  1. status-token ↔ narration disagreement      (a done/closed token over "re-opened"/"still owed")
  2. done-verified without a device/user tier    (verification-laundering)
  3. @verified:session-claimed backing done-verified  (a claim is not a proof)
  4. unknown @status / @verified value
  5. done-unverified would be archived            (only relevant with --archiving; see note)
  6. THIS-target + not-proven still blocks release
  7. table cell over the char budget              (bloat; error above --char-budget-hard,
                                                   default 4x = 1600; Phase 7 owns the rule)
  8. stale verify recipe                          (a file-citing row lacking a recipe;
                                                   still-open OR still-done both count)
  9. registry drift                               (cache != README, or block absent)
 10. cell-count != the table's declared width     (an unescaped '|' shifting every column)
 11. detail-pointer                                (a "→ detail block **<ID>**" pointer with
                                                   no matching bullet under a Detail heading)
 12. likelihood set-aside                          (set-aside-unaccepted: error, a high-risk or
                                                   protected-class row set aside without the user's
                                                   quoted Accepted-risk; set-aside-still-this,
                                                   set-aside-unrated, set-aside-likelihood,
                                                   likelihood-value, basis-value and
                                                   basis-without-likelihood: warn)
 13. unidentified-row                              (error: a ledger-shaped row whose id the
                                                   shared grammar can't read; an unfinished
                                                   THIS one still counts in this_open)
 14. reach-check-incomplete                        (warn: "Reachable when:" without "Reach check:",
                                                   or the reverse; runs nothing)
 15. reach-flipped / reach-check-refused /         (error, ONLY with --run-reach-checks: a
     reach-check-failed                             reach-rare row's check no longer matches its
                                                   expectation, or could not be run; see
                                                   reach_check.py and DESIGN-v2.16-reach-checks.md)

Findings are returned most-severe first. This command NEVER edits — fixes are the
user's call (a future `verify --fix` proposes edits with approval).

Usage:
  python3 verify_ledger.py --file <UNFORGET.md> [--dir <ledger-dir>] [--char-budget N] [--char-budget-hard N]
                           [--run-reach-checks [--project-root DIR] [--reach-timeout SECONDS]]
  python3 verify_ledger.py --help

  --dir enables the registry-drift check (the dir holding README.md/.unforget.json).
  --char-budget overrides the soft per-cell character budget (default 400; over this: warn).
  --char-budget-hard overrides the hard per-cell budget (default 4x --char-budget, i.e.
    1600; over this: error, gates archive/promote). See reference/verify.md § 4e.
  --run-reach-checks runs each unfinished row's `**Reach check:**` command (allow-listed,
    read-only programs only, no shell) from the project root (git top level unless
    --project-root) and adds reach_checks and reach_flipped to the output. Without it,
    nothing is executed. See reference/verify.md § Reach checks.

Output (stdout, JSON):
  {
    "file": "<path>",
    "rows_checked": N,
    "findings": [
      {"severity": "error"|"warn", "check": "<slug>", "id": "<row id>",
       "message": "<one-line defect>"},
      ...
    ],
    "error_count": N,
    "warn_count": N,
    "gate_pass": true|false,   # ARCHIVE/PROMOTE question: false when any error-severity finding exists
    "ship_ready": true|false,  # SHIP question: false when any 🔴 THIS row still blocks release
    "this_open": ["<row id>", ...],  # the THIS rows behind a false ship_ready (empty when ship_ready)
    "parked_waiting": ["<row id>", ...],  # open rows a session logged (bare @parked): the user has not triaged them
    "set_aside": ["<row id>", ...],       # open rows set aside by likelihood (@parked:likelihood): already decided
    # only with --run-reach-checks:
    "project_root": "<dir the checks ran in>",
    "reach_checks": [{"id", "command", "expect", "state", "exit", "output_head", ...}, ...],
    "reach_flipped": ["<row id>", ...],   # still rated rare/improbable, but now reachable
    "advisory": "<one-line summary>"
  }

`gate_pass` and `ship_ready` answer DIFFERENT questions (§6b). `gate_pass`
gates archive/promote: is the ledger internally consistent? `ship_ready`
gates a release: are all THIS-targeted blockers cleared? A row that is
honestly `@status:open` and 🔴 THIS keeps `gate_pass` true (nothing is
inconsistent) while making `ship_ready` false (a blocker is open). Read
`ship_ready`/`this_open` for "can I submit?", never `gate_pass`.

Exit codes (unchanged — they track gate_pass, the archive/promote gate):
  0  no error-severity findings (gate passes; warnings may still be present)
  1  at least one error-severity finding (gate FAILS; archive/promote should refuse)
  2  usage error / file not found
"""

from __future__ import annotations
import argparse
import json
import re
import sys
from pathlib import Path

# Reuse the Phase 1 / Phase 2 helpers (same scripts/ dir).
sys.path.insert(0, str(Path(__file__).resolve().parent))
import parse_status  # noqa: E402
import reach_check  # noqa: E402
import registry  # noqa: E402
import set_aside  # noqa: E402

DEFAULT_CHAR_BUDGET = 400  # per-cell soft budget; Phase 7 formalizes/《configures》 this
DEFAULT_CHAR_BUDGET_HARD_MULTIPLE = 4  # hard threshold = this × the soft budget (§4e)

# A row over char-budget is supposed to leave a pointer to a Detail bullet. Matches
# both phrasings row_budget.py/hand-edited rows use: "→ see detail block **A65**"
# and the shorter "→ detail block **A65**". Case-sensitive on the ID (§4f).
DETAIL_POINTER_RE = re.compile(r"detail block \*\*([A-Za-z0-9-]+)\*\*")
# A Detail-section bullet: "- **A65** - ..." under a "### Detail - <section>" heading.
# The separator may be an ASCII hyphen, en dash, or em dash: ledgers are hand-written
# markdown and both dash styles occur in practice (UNFORGET.md uses "-",
# TERRY-UNFORGET.md uses "—"). Matching only "-" made this check silently blind to
# every em-dash ledger — the bullet set came back empty, so ALL pointers in those
# files read as dangling while the check still passed cleanly on the hyphen ledger.
DETAIL_HEADING_RE = re.compile(r"^###\s+Detail\s*[-–—]")
DETAIL_BULLET_RE = re.compile(r"^-\s*\*\*([A-Za-z0-9-]+)\*\*\s*[-–—]")
# A row that cites a file path in its Finding/detail but carries no
# verify recipe is a stale-recipe risk. Detect a file-ish token.
#
# The naive form `[\w./-]+\.\w{1,5}\b` also matched ordinary prose: abbreviations
# ("e.g", "i.e") and decimals ("0.50", "3.99") all look like <stem>.<ext>. That
# inflated the warning count and trained users to ignore the check. Require
# EITHER a path separator plus any short extension (so `Sources/Foo.bar` still
# counts), OR a known source/doc extension on a bare filename.
_SOURCE_EXT = (
    "swift|js|jsx|ts|tsx|py|rb|go|rs|java|kt|mm|cpp|hpp|sh|bash|zsh|"
    "json|yml|yaml|toml|plist|xcstrings|xcconfig|entitlements|pbxproj|"
    "md|txt|csv|sql|html|css|cfg|ini|lock|env"
)
FILE_CITE_RE = re.compile(
    r"(?:[\w.-]*/[\w.-]+\.\w{1,5}"       # path separator: Sources/Foo.swift
    rf"|[\w.-]+\.(?:{_SOURCE_EXT}))\b",  # or a known extension: Foo.swift
    re.IGNORECASE,
)
# A `done-unverified` row's recipe asks the INVERSE question — "is the fix still
# in place?" — so it is legitimately labelled `Verify-still-DONE:`. Matching only
# the "open" spelling flagged those rows as recipe-less, which pushed authors to
# relabel a still-DONE recipe as still-open: silencing the warning by inverting
# the recipe's stated meaning. Accept both spellings instead.
RECIPE_MARKERS = (
    "verify-still-open",
    "verify still open",
    "verify-still-done",
    "verify still done",
)
# A literal status token quoted inside a Finding cell. Matches the same shape
# parse_status.STATUS_RE does, so the write-time warning and the parser agree on
# what counts as a token.
STATUS_TOKEN_RE = re.compile(r"@status:\s*([a-z-]+)")
# The command after a **Reach check:** label (reach_check.py), dropped before the
# stale-recipe file-cite test.
REACH_CHECK_SPAN_RE = re.compile(r"\*\*Reach check:\*\*\s*(`+).+?\1")

# Severity ranking for "most-severe first" ordering.
SEVERITY_ORDER = {"error": 0, "warn": 1}


def status_cell(row: str) -> str:
    # Delegate to the one authoritative implementation, which finds the cell
    # carrying the @status token by CONTENT (so an appended 1-Star Risk column
    # after Status doesn't get read as the status). One source, not three.
    return parse_status.status_cell(row)


def finding_cell(row: str) -> str:
    # Delegate to the preset-aware locator (Compact drops the Target column, so a
    # fixed index 2 would return Urgency there). One source, not three.
    return parse_status.finding_cell(row)


HEADER_CELL_RE = re.compile(r"^\|\s*#?\s*\|.*\bStatus\b.*\|\s*$")

# A markdown delimiter row (|---|---|). It marks the line ABOVE it as a header,
# which is how a table whose header has no Status column gets its width. Without
# it, `declared` stays pinned to the PREVIOUS table's width and every row of the
# second table is mis-flagged as a cell-count error.
DELIM_ROW_RE = re.compile(r"^\|\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)*\|\s*$")


def _declared_width(line: str) -> int:
    """Column count declared by a table header row, or 0 if not a header."""
    if not HEADER_CELL_RE.match(line):
        return 0
    return len(parse_status.data_cells(line))


def check_rows(text: str, char_budget: int, char_budget_hard: int | None = None,
               protected_classes: list[str] | None = None):
    """Return (findings, blockers).

    `blockers` is the list of every 🔴 THIS row that still blocks release —
    `blocks_release` true — regardless of its status, each as
    {"id", "status"}. It is the raw material for the caller's `ship_ready` /
    `this_open` (§6b): the SHIP question ("is a release cleared?"), which is
    distinct from `gate_pass` (the ARCHIVE/PROMOTE question, "is the ledger
    consistent?"). An honestly-`open` blocker is fine for the ledger's
    integrity (so it does not fail `gate_pass`) yet absolutely blocks a ship
    (so it MUST appear in `this_open`). Conflating the two is why an open,
    device-reproduced ship-blocker read as "gate PASSES".
    """
    if char_budget_hard is None:
        char_budget_hard = char_budget * DEFAULT_CHAR_BUDGET_HARD_MULTIPLE
    findings = []
    blockers = []  # every blocks_release row, for the caller's ship_ready/this_open
    evaluations = iter(parse_status.parse_file(text))
    details = parse_status.detail_blocks(text)
    if protected_classes is None:
        protected_classes = set_aside.parse_classes(None)
    declared = 0  # width of the most recent header row; 0 = unknown
    prev_line = ""  # previous line, so a delimiter row can read its header
    for line in text.splitlines():
        # Track the enclosing table's declared width. A ledger legitimately holds
        # several tables of DIFFERENT widths (Standard 10-col sections alongside a
        # 5-col sprint table), so the width is per-table, never a global constant.
        width = _declared_width(line)
        if width:
            declared = width
            prev_line = line
            continue

        # A delimiter row takes its width from the header above it. This is the
        # only signal for a table whose header has no Status column (a 2-col
        # boot-volume split beneath a Standard table, say); without it those rows
        # are measured against the wrong table and every one reports an error.
        if DELIM_ROW_RE.match(line):
            if prev_line.lstrip().startswith("|"):
                declared = len(parse_status.data_cells(prev_line))
            prev_line = line
            continue

        if not parse_status.ROW_ID_RE.match(line):
            # Check 13: a ledger-shaped row whose id the shared grammar can't read.
            # Every other check skips such a row, so without this it is invisible,
            # including to ship_ready. Report it, and if it is an unfinished THIS
            # row, count it as a blocker: the gate must never say "ready" over a
            # row it could not read.
            label = unidentified_row(line)
            if label is not None:
                parsed_unread = parse_status.parse_row(line)
                findings.append({
                    "severity": "error",
                    "check": "unidentified-row",
                    "id": label,
                    "message": (
                        f"row id {label!r} does not match the ledger id format "
                        "(optional letters and hyphen, digits, optional letter: A12, MI-08, A48b), "
                        "so every check skips it, including the release gate. Rename the id."
                    ),
                })
                if parsed_unread["blocks_release"]:
                    blockers.append({"id": label, "status": parsed_unread["status"]})
            prev_line = line
            continue
        prev_line = line
        parsed = next(evaluations)
        rid = parsed["id"] or "?"

        # Check 10 (U5): cell count != the enclosing table's declared width.
        # Root cause is almost always an unescaped `|` inside cell prose: a
        # `grep -c 'a|b'` recipe, a regex alternation, a table drawn in a
        # detail note. An escaped `\|` is cell text (GFM spec, Example 200) and
        # does not count; parse_status.split_row honors it. The damage is silent: every positional column read
        # (Target, Urgency, Status) shifts by one, so a status token can land
        # in a rating cell and a ship-blocker can be misread as a rating.
        # Error severity: it corrupts data the other checks depend on.
        if declared:
            actual = len(parse_status.data_cells(line))
            if actual != declared:
                findings.append({
                    "severity": "error",
                    "check": "cell-count",
                    "id": rid,
                    "message": (
                        f"row has {actual} cells; the table declares {declared}. "
                        "Almost always an unescaped '|' in cell prose, so every column "
                        "read past that point is shifted. Escape it as \\| (it still "
                        "renders as | on GitHub) or reword it."
                    ),
                })

        # Check 4b: a status token quoted ILLUSTRATIVELY in the Finding cell.
        # `status_cell` scans last-cell-backward so the row's REAL status still
        # parses correctly, but a quoted token is still a live hazard: every
        # human-run `grep -c '@status:done-verified'` over the file counts it,
        # which is the exact reading CLAUDE.md documents for the ship gate. Warn
        # at WRITE time, naming the token, so the author fixes it here rather
        # than discovering a miscount later. Suggest breaking the literal.
        quoted = STATUS_TOKEN_RE.findall(finding_cell(line))
        if quoted:
            findings.append({
                "severity": "warn",
                "check": "quoted-status-token",
                "id": rid,
                "message": (
                    f"Finding cell quotes {len(quoted)} literal status token(s) "
                    f"({', '.join('@status:' + q for q in sorted(set(quoted)))}); "
                    "a human `grep -c` over this file will count them as real rows. "
                    "Break the literal (e.g. insert a separator after the '@')."
                ),
            })

        # Checks 1-4: everything parse_status already flags is an integrity issue.
        for issue in parsed["issues"]:
            # Classify severity: contradiction + bad tier + unknown = error.
            # A contradiction on a row that ALSO quotes a token in its Finding is
            # very likely caused by the quote, not by the narration the message
            # names — say so, or the author edits the innocent half. (Earned
            # 2026-08-11: the bare message sent an editor after their prose while
            # a quoted token was the actual cause.)
            check = ("contradiction" if "narration says" in issue
                     else "unknown-value" if "unknown @" in issue
                     else "tier")
            message = issue
            if check == "contradiction" and quoted:
                message += (
                    " — NOTE: this row also quotes a literal status token in its "
                    "Finding cell; that quote is the likely cause. Fix the quote "
                    "before rewriting the narration."
                )
            findings.append({
                "severity": "error",
                "check": check,
                "id": rid,
                "message": message,
            })

        # Check 6: THIS-target + not proven → still blocks release (a warn, since
        # it is expected while work is open; error only if the row CLAIMS done).
        # Regardless of severity, EVERY blocks_release row is collected for the
        # caller's ship_ready/this_open — an honestly-open blocker is not a
        # gate ERROR but is still a SHIP blocker (§6b).
        if parsed["blocks_release"]:
            blockers.append({"id": rid, "status": parsed["status"]})
            sev = "error" if parsed["status"] in ("done-verified", "done-unverified") else "warn"
            findings.append({
                "severity": sev,
                "check": "this-blocker",
                "id": rid,
                "message": f"🔴 THIS row not proven (status={parsed['status']}); still a release blocker",
            })

        # Check 7: per-cell char budget (bloat). Flag the Status and Finding cells.
        # Two severities (§4e): warn past the soft budget (400), error past the
        # hard budget (4x soft, 1600) — a row that far over is functionally a
        # detail block wearing a table cell, not "a bit long", and gates the
        # same way a contradiction or unproven THIS-blocker does.
        for cell_name, cell_val in (("status", status_cell(line)), ("finding", finding_cell(line))):
            n = parse_status.budget_length(cell_val)  # machine tokens don't count
            if n > char_budget_hard:
                findings.append({
                    "severity": "error",
                    "check": "char-budget",
                    "id": rid,
                    "message": f"{cell_name} cell is {n} chars (hard budget {char_budget_hard}); functionally a detail block in a table cell — split before archive/promote",
                })
            elif n > char_budget:
                findings.append({
                    "severity": "warn",
                    "check": "char-budget",
                    "id": rid,
                    "message": f"{cell_name} cell is {n} chars (budget {char_budget}); move history to a detail block",
                })

        # Check 8: stale-recipe risk — a Finding that cites a file but the row
        # carries no verify recipe anywhere in its cells.
        # Skip POINTER rows: a branch pointer's Finding cites the CHILD ledger's
        # filename ("→ see RELEASE-1.0.md"), which trips the file-cite regex, but a
        # pointer is a signpost, not a work item — asking it for a verify recipe is
        # a false positive (every branched ledger would carry one).
        # Skip CLEANLY-CLOSED rows for the same reason: a withdrawn or clean
        # done-verified row cites files as the EVIDENCE FOR CLOSURE, not as a live
        # premise needing recheck. Reuse `archivable` rather than a status list, so
        # done-unverified (device round-trip still owed) and blocked keep tripping —
        # those are exactly the premises that CAN decay.
        fcell = finding_cell(line)
        is_pointer = "this row is a pointer" in line.lower() or "→ see " in status_cell(line).lower()
        is_closed = parsed.get("completed", False)
        # A reach check's command names paths, but it is a check, not a cited premise:
        # leave it out so adding one never creates a stale-recipe warning.
        cite_text = REACH_CHECK_SPAN_RE.sub("", fcell)
        if not is_pointer and not is_closed and FILE_CITE_RE.search(cite_text):
            whole = line.lower()
            if not any(m in whole for m in RECIPE_MARKERS):
                findings.append({
                    "severity": "warn",
                    "check": "stale-recipe",
                    "id": rid,
                    "message": "row cites a file path but has no verify recipe (still-open or still-done); premise may have decayed",
                })

        # Check 12: rows set aside by likelihood (reference/pickup.md § Setting rows
        # aside by likelihood). A set-aside is a decision to stop treating a row as
        # work, so the checks guard the two ways it goes wrong: a risk the user never
        # accepted, and a set-aside that didn't actually leave the release gate.
        findings.extend(check_likelihood(parsed, rid, line, details.get(rid, ""), protected_classes))

    findings.extend(check_likelihood_column(text))
    return findings, blockers


def _plain(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[*`]", "", text)).strip().casefold()


def check_likelihood_column(text: str) -> list[dict]:
    """Check 13: an optional Likelihood column shows the row's tokens, nothing else
    (reference/format.md § Optional column: Likelihood). The tokens are what every
    tool reads, so a column that says something different misleads only the person
    reading the table: warn, naming what the tokens say."""
    out = []
    for line, headers in parse_status.row_contexts(text):
        if not headers or "likelihood" not in headers:
            continue
        cell = parse_status.named_cell(line, headers, "likelihood", lambda r: "")
        parsed = parse_status.parse_row(line, headers)
        expected = parse_status.likelihood_text(parsed.get("likelihood"), parsed.get("basis"))
        shown = _plain(cell)
        ok = shown == _plain(expected) or (not parsed.get("likelihood") and shown == "")
        if not ok:
            out.append({"severity": "warn", "check": "likelihood-column", "id": parsed["id"],
                        "message": f"Likelihood column says {cell.strip()!r} but the tokens say "
                                   f"{expected!r}; the tokens are what tools read, so fix the column"})
    return out


UNREAD_TARGET_RE = re.compile(r"\b(THIS|NEXT|LATER|SOMEDAY)\b")


def unidentified_row(line: str) -> str | None:
    """The first-cell label of a ledger row the id grammar can't read, else None.

    Ledger-shaped means: a table data row of at least 4 cells (the narrowest
    preset, Lean, has 6) that carries an `@status:` token after its first two
    cells, or whose second cell is a short Target badge (THIS/NEXT/LATER/SOMEDAY).
    Prose tables and legends (a 2-column table that lists the status tokens
    themselves) are ignored, so this does not fire on the ordinary tables a
    ledger also holds.
    """
    if not line.lstrip().startswith("|"):
        return None
    cells = parse_status.data_cells(line)
    if len(cells) < 4 or not cells[0].strip(" *`"):
        return None
    target_cell = cells[1].strip(" *`")
    ledger_shaped = (any(parse_status.STATUS_RE.search(c) for c in cells[2:])
                     or (len(target_cell) <= 40 and UNREAD_TARGET_RE.search(target_cell)))
    return cells[0].strip(" *`")[:40] if ledger_shaped else None


def check_likelihood(parsed: dict, rid: str, line: str, detail: str, classes) -> list[dict]:
    out = []
    lk = parsed.get("likelihood")
    if not parsed.get("likelihood_valid", True):
        out.append({"severity": "warn", "check": "likelihood-value", "id": rid,
                    "message": f"unknown @likelihood value {lk!r} (expected one of "
                               f"{', '.join(parse_status.LIKELIHOOD_VALUES)})"})
    if not parsed.get("basis_valid", True):
        out.append({"severity": "warn", "check": "basis-value", "id": rid,
                    "message": f"unknown @basis value {parsed.get('basis')!r} (expected one of "
                               f"{', '.join(parse_status.BASIS_VALUES)})"})
    if parsed.get("basis") and lk is None:
        out.append({"severity": "warn", "check": "basis-without-likelihood", "id": rid,
                    "message": "carries @basis: but no @likelihood: token to qualify"})
    if not parsed.get("set_aside") or parsed.get("completed"):
        return out
    if lk is None:
        out.append({"severity": "warn", "check": "set-aside-unrated", "id": rid,
                    "message": "set aside for likelihood (@parked:likelihood) but carries no @likelihood: token"})
    elif lk not in parse_status.SET_ASIDE_LIKELIHOODS:
        out.append({"severity": "warn", "check": "set-aside-likelihood", "id": rid,
                    "message": f"set aside for likelihood but rated {lk!r}; only rare or improbable rows may be set aside"})
    if parsed.get("blocks_release"):
        out.append({"severity": "warn", "check": "set-aside-still-this", "id": rid,
                    "message": "set aside for likelihood but still targeted THIS, so it still blocks release; "
                               "move it to SOMEDAY or remove @parked:likelihood"})
    # A missing Risk: No Fix column alone does not make this an error: the user
    # was asked (the classifier routes such rows to them), and Lean ledgers have
    # no such column. High risk or a protected class does.
    reasons = [r for r in set_aside.protection_reasons(parsed, line + "\n" + detail, classes)
               if not r.startswith("no Risk")]
    if reasons and not parsed.get("accepted_risk"):
        out.append({"severity": "error", "check": "set-aside-unaccepted", "id": rid,
                    "message": "set aside for likelihood without the user's quoted acceptance "
                               f"({'; '.join(reasons)}); add Accepted-risk: \"<the user's words>\" (MM/DD/YYYY) "
                               "or restore the row"})
    return out


def check_detail_pointers(text: str) -> list[dict]:
    """Check 11 (§4f): a "detail block **<ID>**" pointer with no matching bullet.

    Runs unconditionally (no threshold to tune) whenever --file is given. Only
    the pointer-with-no-bullet direction is a finding; a bullet with no pointer
    is informational (see reference/verify.md § The detail-pointer check) and is
    surfaced by the caller in the advisory text, not counted toward warn_count.
    """
    findings = []
    bullet_ids: set[str] = set()
    in_detail_section = False
    for line in text.splitlines():
        if DETAIL_HEADING_RE.match(line):
            in_detail_section = True
            continue
        if line.startswith("## "):
            in_detail_section = False
            continue
        if in_detail_section:
            m = DETAIL_BULLET_RE.match(line.strip())
            if m:
                bullet_ids.add(m.group(1))

    pointer_ids_by_row: list[tuple[str, str]] = []
    for line in text.splitlines():
        if not parse_status.ROW_ID_RE.match(line):
            continue
        rid = parse_status.ROW_ID_RE.match(line)[1]
        for cell in (status_cell(line), finding_cell(line)):
            for pid in DETAIL_POINTER_RE.findall(cell):
                pointer_ids_by_row.append((rid, pid))

    for rid, pid in pointer_ids_by_row:
        if pid not in bullet_ids:
            findings.append({
                "severity": "warn",
                "check": "detail-pointer",
                "id": rid,
                "message": (
                    f"row points to 'detail block **{pid}**' but no matching "
                    f"'- **{pid}** -' bullet exists under any '### Detail - <section>' "
                    "heading — the split was promised but never happened, or the "
                    "bullet was deleted out from under a live pointer"
                ),
            })

    return findings, bullet_ids, {pid for _, pid in pointer_ids_by_row}


def check_registry(dir_path: Path) -> list[dict]:
    findings = []
    result = registry.check_drift(dir_path)
    if "error" in result:
        return findings  # no README — not a ledger-dir concern for verify
    if not result.get("block_present"):
        findings.append({
            "severity": "warn", "check": "registry",
            "id": "-", "message": "no registry block in README; run init/import to create one",
        })
        return findings
    if result.get("cache_in_sync") is False:
        findings.append({
            "severity": "warn", "check": "registry-drift",
            "id": "-", "message": "registry cache drifted from README; README wins — regenerate the cache",
        })
    return findings


def main() -> int:
    parser = argparse.ArgumentParser(description="verify/doctor: unforget integrity lint (read-only).")
    parser.add_argument("--file", required=True, help="Path to UNFORGET.md")
    parser.add_argument("--dir", help="Ledger dir (enables registry-drift check)")
    parser.add_argument("--char-budget", type=int, default=DEFAULT_CHAR_BUDGET)
    parser.add_argument("--char-budget-hard", type=int, default=None,
                         help="default: 4x --char-budget")
    parser.add_argument("--run-reach-checks", action="store_true",
                        help="run each row's **Reach check:** command (read-only allow-list, no shell)")
    parser.add_argument("--project-root",
                        help="where reach checks run (default: the ledger's git top level)")
    parser.add_argument("--reach-timeout", type=float, default=reach_check.DEFAULT_TIMEOUT,
                        help="seconds per reach check (default 30)")
    args = parser.parse_args()

    char_budget_hard = args.char_budget_hard
    if char_budget_hard is None:
        char_budget_hard = args.char_budget * DEFAULT_CHAR_BUDGET_HARD_MULTIPLE

    target = Path(args.file)
    if not target.exists():
        print(json.dumps({"error": f"file not found: {target}"}), file=sys.stderr)
        return 2

    text = target.read_text(encoding="utf-8", errors="replace")
    classes = set_aside.parse_classes(
        set_aside.registry_settings(Path(args.dir) if args.dir else None).get("park_protected_classes"))
    findings, blockers = check_rows(text, args.char_budget, char_budget_hard, classes)
    rows_checked = sum(1 for ln in text.splitlines() if parse_status.ROW_ID_RE.match(ln))

    pointer_findings, bullet_ids, pointer_ids = check_detail_pointers(text)
    findings += pointer_findings
    orphan_bullets = bullet_ids - pointer_ids

    if args.dir:
        findings += check_registry(Path(args.dir))

    # Reach checks (DESIGN-v2.16). The incomplete-label warning needs nothing run,
    # so it is always on; executing the commands is opt-in.
    reach_rows = reach_check.collect(text)
    findings += reach_check.incomplete_findings(text, reach_rows)
    reach_results = None
    project_root = None
    if args.run_reach_checks:
        project_root = (Path(args.project_root) if args.project_root
                        else reach_check.project_root_for(target))
        reach_results, reach_findings = reach_check.run_all(
            text, project_root, args.reach_timeout, reach_rows)
        findings += reach_findings

    findings.sort(key=lambda f: (SEVERITY_ORDER.get(f["severity"], 9), f["check"], f["id"]))
    error_count = sum(1 for f in findings if f["severity"] == "error")
    warn_count = sum(1 for f in findings if f["severity"] == "warn")
    gate_pass = error_count == 0

    # §6b: the SHIP question, distinct from gate_pass (the ARCHIVE/PROMOTE
    # question). this_open lists EVERY 🔴 THIS row still blocking release —
    # including honestly-`open` ones that do not fail gate_pass. ship_ready is
    # true only when that list is empty. A green gate_pass with a non-empty
    # this_open is the normal, correct state mid-release: the ledger is
    # consistent (archivable) AND a release is not yet cleared.
    this_open = [b["id"] for b in blockers]
    ship_ready = not this_open

    # The two kinds of parked (reference/pickup.md § Parked rows), kept apart so a
    # count of rows waiting for the user never includes rows already set aside.
    # Closed rows are left out: a done or withdrawn row waits for no one.
    parked_waiting, set_aside_ids = [], []
    for row in parse_status.parse_file(text):
        if row.get("completed") or not row.get("parked"):
            continue
        (set_aside_ids if row.get("parked_reason") else parked_waiting).append(row["id"])

    advisory = (
        f"{error_count} error(s), {warn_count} warning(s); "
        + ("gate PASSES" if gate_pass else "gate FAILS — archive/promote should refuse")
        + "; ship "
        + ("READY" if ship_ready
           else f"BLOCKED — {len(this_open)} THIS row(s): {', '.join(this_open)}")
    )
    reach_flipped = []
    if reach_results is not None:
        reach_flipped = sorted({f["id"] for f in findings if f["check"] == "reach-flipped"})
        ran = [r for r in reach_results if r.get("state") not in ("skipped",)]
        trouble = [r["id"] for r in ran if r.get("state") in ("refused", "failed")]
        advisory += f"; reach checks: {len(ran)} run"
        advisory += (f", {len(reach_flipped)} rating(s) expired: {', '.join(reach_flipped)}"
                     if reach_flipped else ", no rating expired")
        if trouble:
            advisory += f", {len(trouble)} could not run: {', '.join(trouble)}"
    if parked_waiting:
        advisory += (f"; {len(parked_waiting)} row(s) logged by a session are waiting for "
                     f"you: {', '.join(parked_waiting)}")
    if orphan_bullets:
        # Informational only (§4f): a Detail bullet with no pointer usually means
        # the row was written with full detail from the start. Not a finding, not
        # counted in warn_count — surfaced here so it's visible without being
        # gate-relevant.
        advisory += (
            f" ({len(orphan_bullets)} detail bullet(s) with no pointing row: "
            f"{', '.join(sorted(orphan_bullets))} — informational only)"
        )

    result = {
        "file": str(target),
        "rows_checked": rows_checked,
        "findings": findings,
        "error_count": error_count,
        "warn_count": warn_count,
        "gate_pass": gate_pass,
        "ship_ready": ship_ready,
        "this_open": this_open,
        "parked_waiting": parked_waiting,
        "set_aside": set_aside_ids,
        "advisory": advisory,
    }
    if reach_results is not None:
        result["project_root"] = str(project_root) if project_root else None
        result["reach_checks"] = reach_results
        result["reach_flipped"] = reach_flipped
    json.dump(result, sys.stdout)
    sys.stdout.write("\n")
    return 0 if gate_pass else 1


if __name__ == "__main__":
    sys.exit(main())
