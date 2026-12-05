# `/unforget verify` (a.k.a. doctor): the integrity lint

> Authoritative spec for the read-only integrity check (Maintenance & Integrity
> design spec §4). `verify` audits a ledger for the decay failures that let a
> row mislead a reader — and gates `archive`/`promote` so a ship decision can't
> be made over an unresolved contradiction or an unproven "done."

## What it does

Runs a set of checks over every row (and, given `--dir`, the registry), and
reports a **severity-ranked finding list** — most-severe first, each with the
row ID and a one-line defect. It is the checkpoint that turns "a row misled a
session" into "the lint caught it before it misled anyone."

**Read-only by default.** `verify` (no flags) NEVER edits — it reports; fixes are the
user's call. The one scoped exception is **`verify --fix`**, which offers to resolve
**char-budget findings only** by splitting an over-budget row into a bounded index +
a detail block, **per row with approval** (`scripts/row_budget.py`, lossless-verified
— it refuses any split it can't prove preserves every character). It never auto-edits
contradictions, tiers, or any other finding. See `reference/commands/verify.md` §
`/unforget verify --fix` and `reference/format.md` § Row-length discipline.

## The checks (§4a)

| Check | Severity | Catches |
|---|---|---|
| **contradiction** — a `done-verified`/`withdrawn` token over narration that says "re-opened"/"still broken"/"still owed" | error | a row that contradicts itself (the U5 failure) |
| **tier** — `done-verified` with no `@verified` tier, or backed only by `session-claimed` | error | verification-laundering (a claim posing as a proof) |
| **unknown-value** — an `@status`/`@verified` value not in the enum | error | typos / drift in the token vocabulary |
| **this-blocker** — a 🔴 THIS row not proven (`done-verified` clean) | error if it CLAIMS done (`done-verified`/`done-unverified`); warn if merely open | a "done" ship-blocker that isn't actually proven |
| **char-budget** — a Status or Finding cell over the budget (default 400) | warn (error above `--char-budget-hard`, default 4x = 1600) | the multi-KB bloat (Phase 7 owns the full row-length rule) |
| **stale-recipe** — a row whose Finding cites a file path but carries no verify recipe (still-open or still-DONE) | warn | a premise that may have silently decayed as code moved |
| **detail-pointer** — a row's cell claims `→ (see) detail block **<ID>**` but no matching bullet exists in the file's Detail sections | warn | a promised split that never happened, or a Detail bullet that was later deleted out from under a live pointer |
| **registry / registry-drift** — no registry block, or the `.unforget.json` cache disagrees with the README | warn | a stranded/mis-registered ledger; cache drift |
| **unidentified-row**: a ledger-shaped row (4+ cells with an `@status:` token, or a THIS/NEXT/LATER/SOMEDAY Target in column 2) whose ID doesn't match the ID format in `reference/format.md` | error (an unfinished THIS one also counts in `this_open`) | a row every other check skips, including the release gate |
| **set-aside-unaccepted**: a row set aside for likelihood (`@parked:likelihood`) whose Risk: No Fix is High/Critical or whose text names a protected class, with no `Accepted-risk: "<the user's words>"` | error | a serious risk set aside without the user ever accepting it |
| **set-aside-still-this**: a set-aside row still targeted 🔴 THIS | warn | a set-aside that never left the release gate |
| **set-aside-unrated** / **set-aside-likelihood**: a set-aside row with no `@likelihood:` token, or rated something other than rare/improbable | warn | a set-aside with no basis, or one whose rating has since been raised |
| **likelihood-value**: an `@likelihood:` value not on the scale | warn | typos in the rating vocabulary |
| **basis-value** / **basis-without-likelihood**: an `@basis:` value not on the list, or a basis with no rating | warn | typos, or a basis left behind when a rating was removed |
| **reach-check-incomplete**: an unfinished row with `**Reachable when:**` and no `**Reach check:**`, or the reverse (`format.md` § Reach checks) | warn | a reach-rare rating nothing can tell has expired |
| **reach-flipped** (only with `--run-reach-checks`): a row still rated rare, improbable or not rated whose reach check no longer matches its expectation | error | a low rating that expired because the code changed |
| **reach-check-refused** / **reach-check-failed** (only with `--run-reach-checks`): a check that was not allowed to run, or whose program errored or timed out | error | a check that cannot vouch for the rating it guards |
| **likelihood-column**: a ledger with the optional `Likelihood` column (`format.md` § Optional column: Likelihood) where a cell does not read exactly as the row's tokens do (`🔴 Probable (measured)`; empty or `Not rated` when there is no token) | warn | a table that tells the reader one rating while every tool acts on another |

**Errors fail the gate; warnings do not.** Warnings are hygiene the user should
address but that don't block a ship decision.

## Reach checks (`--run-reach-checks`)

A reach-rare row (`format.md` § Reach checks) is rated low only because today's code cannot reach it, and carries a `**Reach check:**` command whose output changes when that stops being true. Plain `verify` runs nothing. With the flag, `verify` runs each unfinished row's command from the project root and compares it with the row's expectation:

```
python3 scripts/verify_ledger.py --file <UNFORGET.md> --run-reach-checks [--project-root DIR] [--reach-timeout 30]
```

| State | Means | Finding |
|---|---|---|
| `unreachable` | output matches the expectation; the rating stands | none |
| `reachable` | output no longer matches | `reach-flipped` (error) while the row is still rated `rare`, `improbable` or not rated; none once it has been re-rated higher |
| `refused` | the command is not allowed; nothing ran | `reach-check-refused` (error) |
| `failed` | the program errored (grep given a missing path), was not found, or timed out; a `grep`, `rg` or `find` error never reads as "still unreachable". `ls` and `test` are the exception: a missing path is the answer they give, so a typo in their path reads as unreachable for good; run the check once by hand before writing it into the row | `reach-check-failed` (error) |
| `skipped` | the row is closed | none |

The result gains `project_root`, `reach_checks` (per row: command, expectation, state, exit status, the first 20 lines of output) and `reach_flipped`. A flip clears by re-rating the row on the path it now has (the finding goes away once the rating is above rare) or by rewriting its check. Promoting a re-rated row to 🔴 THIS is the user's decision.

**When to run it:** at each phase gate a row's `Reachable when:` names; after changing code a check reads, in the same turn; and in `promote` (`reference/promotion.md` step 0), which passes the flag when the ledger has any `Reach check:` line. `archive` does not.

**Safety.** The command comes from a markdown file many hands edit (sessions, imports, pull requests), so it is treated as untrusted. It is split with `shlex` and run with no shell; shell syntax (`| ; & < > ( )`, `$` expansions, unquoted globs or `~`) is refused rather than passed through as literal text. Only `grep`, `rg`, `test`, `ls` and `find` run, named bare and resolved on a fixed system `PATH`; `find -exec/-execdir/-ok/-okdir/-delete/-fprint*/-fls` and `rg --pre/--pre-glob/--hostname-bin/-z/--search-zip` are refused. `test`, and `grep`/`rg` with `-q`, print nothing either way, so they are refused unless the row says `expect: exit N`. An argument naming an existing path outside the project root (including through a symlink, or glued to a short option as in `-rf/etc/x`) is refused. The child gets only `PATH` and `LC_ALL`, no stdin, a 30-second timeout, a 1 MiB output cap and a 60-second CPU limit. None of the five programs uses the network. Options that follow symlinks while recursing (`grep -R`, and BSD `grep -S`/`-O`; `rg -L`/`--follow`; `find -L`/`-follow`, alone or in a cluster such as `-xL`; `ls -L`) are refused too, since a link inside the project can point outside it; without them, recursion does not follow links. Every argument is checked, including those after a `--`, because `rg -e -- --pre=cat` takes `--` as the pattern and still reads `--pre`. What remains: a check can read any file inside the project. Full threat model: `DESIGN-v2.16-reach-checks.md` § Part 3.

## Two different questions: `gate_pass` vs `ship_ready` (§6b)

`verify` answers two questions that are easy to conflate and must not be:

| Field | Question it answers | True when |
|---|---|---|
| **`gate_pass`** | *ARCHIVE / PROMOTE:* is the ledger internally consistent enough to move rows? | no error-severity finding exists |
| **`ship_ready`** | *SHIP:* are all this-release blockers cleared? | `this_open` is empty |

`this_open` lists **every 🔴 THIS row that still blocks release** — a row whose
Target is THIS and that is not cleanly `done-verified`/`withdrawn` — *regardless
of its `@status`*. A row that is honestly `@status:open` and 🔴 THIS is not a
gate ERROR (nothing about it is inconsistent, so `gate_pass` stays true) but it
absolutely blocks a ship, so it appears in `this_open` and drives `ship_ready`
false.

**The normal mid-release state is `gate_pass: true` with a non-empty
`this_open`:** the ledger is tidy and archivable, AND a release is not yet
cleared. Read `ship_ready`/`this_open` for "can I submit?", never `gate_pass`.

*Origin (2026-09-05): a session read `gate_pass: true` on a ledger carrying an
`@status:open`, device-reproduced 🔴 THIS ship-blocker and could have concluded
"ready to submit". The measurement was correct; the field answered a different
question than the one being asked. `ship_ready` exists so the ship question has
its own answer instead of borrowing the archive gate's.*

## Behavior (§4b)

- **On demand:** `/unforget verify` reports the finding list. Exit 1 when any
  error-severity finding exists (gate would fail), else exit 0.
- **As a pre-`archive` / pre-`promote` GATE:** those commands run `verify` first.
  A ship/relocation decision is refused while any error-severity finding stands —
  the same way `promote` already refuses over unresolved 🔴 THIS rows. See the
  gate wiring in `reference/promotion.md` and the archive steps in
  `reference/commands/archive.md`.

## The `cell-count` check (§4d)

A ledger row must have exactly as many cells as its table's header declares. When it
does not, the cause is almost always an unescaped `|` inside cell prose: a
`grep -c 'a|b'` verify recipe, a regex alternation, a nested table in a detail note.

The damage is silent and total: every positional column read past the stray pipe shifts
by one, so a Status token can land in a rating cell, a Target badge can be read as a
Finding, and `archive`/`promote` can misjudge a row. That is why this is **error**
severity rather than a warning.

The declared width is read from the nearest preceding header row, so a ledger holding
several tables of different widths (a 10-column Standard section beside a 5-column sprint
table) is handled correctly — the width is per-table, never a global constant.

**Writing a pipe inside a cell:** escape it as `\|`. GitHub-flavored Markdown treats an
escaped pipe as cell text, inside or outside backticks (GFM spec, Tables, Example 200), and
renders it as `|`. Every unforget helper splits rows the same way (`split_row` in
`scripts/parse_status.py`), so `verify` and the HTML report agree. A verify recipe that needs
a regex alternation can keep `\|` in the file; the recipe runner reads the raw text, while
GitHub shows the command with a plain `|`. Rewording ("grep for BOTH terms") also works.

## Char-budget severity escalation (§4e)

**What counts.** Both budgets measure a cell's prose. Machine tokens (`@status:`, `@verified:`,
`@likelihood:`, `@basis:`, `@parked`) are left out of the count, so adding a token, for
example when `set_aside.py convert` rates a row, never moves a row across either budget.
`row_budget.py` counts the same way (`budget_length` in `scripts/parse_status.py`).

**Why a warning wasn't enough.** The soft budget (400 chars, `reference/format.md` § Row-length
discipline) has existed since format v2, with `--fix` able to split any over-budget row
losslessly. Despite that, a real ledger (Stuffolio, 2026-08-13) carried a row at **3,707
characters** — 9x budget — through multiple `archive`/`promote` cycles, because `warn` severity
never refused the gate and nothing forced the split to happen. The row's own history (repeated
"RESOLVED", "still owed", "prior arc" narration appended at each status change rather than
migrated to the detail block) was the direct cause of a session misreading the row's *current*
status from its accreted prose — the exact failure `@status` tokens and the Detail block exist
to prevent, defeated by volume rather than by a missing token.

**Two severities, one budget.** `char-budget` now escalates past a second, harder threshold:

- **`--char-budget` (default 400):** unchanged soft budget. Over this: `warn`. Hygiene, not a
  gate blocker — most rows cross 400 briefly and get cleaned up at the next natural touch.
- **`--char-budget-hard` (default 4x the soft budget, i.e. 1600):** a NEW threshold. Over this:
  **`error`**. A row this far over budget is no longer "a bit long" — it is functionally a
  detail block wearing a table cell, and it is the shape that produced the Stuffolio misread.
  Gates `archive`/`promote` the same way a contradiction or an unproven THIS-blocker does.

**Why 4x and not the same threshold as the soft budget.** A hard error at 400 chars would fire
constantly on ordinary rows and train users to ignore `verify` output (the same failure mode
`v2.0.3`'s contradiction-false-positive fix and `v2.1.0`'s quoted-token fix both existed to
avoid). 4x gives real headroom for a row that's legitimately a little long, while still catching
the 9x-and-beyond cases where a row has clearly stopped being an index and started being a
history log. `--char-budget-hard` is independently configurable (registry-settable, same as
`--char-budget`) for ledgers that want a tighter or looser multiple.

**The fix path is unchanged and already sufficient.** `verify --fix` already offers the lossless
split (`scripts/row_budget.py`) for char-budget findings at either severity — escalating the
severity doesn't require new remediation tooling, only makes the existing one-command fix
mandatory before a ship decision instead of optional. See § What it does above.

## The `detail-pointer` check (§4f)

**Why this exists.** A row over char-budget is supposed to leave a pointer — `→ see detail
block **<ID>**` (the form `row_budget.py` writes) or the shorter `→ detail block **<ID>**`
seen in hand-edited rows — that sends the reader to a `- **<ID>** - …` bullet under this
ledger's `### Detail - <section>` heading. Nothing has ever checked that the pointer actually
resolves to a bullet. Confirmed missing on a real row (Stuffolio A65, 2026-08-13): the row's
cell read `→ detail block **A65**`, but no `**A65**` bullet existed anywhere in the file's
Detail sections — the entire history was still sitting in the table cell itself, the exact
shape the char-budget check (§4e) exists to catch, except this row's pointer made it LOOK
already-split when it wasn't. A pointer that lies is worse than no pointer: a reader who trusts
it stops looking for the history, and `/unforget show` (which reads the Detail bullet as its
source of truth for a row's Fix field) degrades silently to "no detail history on file" instead
of surfacing the real gap.

**What it checks.** For every row whose Finding or Status cell contains `detail block
**<ID>**` (either pointer phrasing, case-sensitive on the ID), search this ledger's `### Detail
- <section>` blocks for a `- **<ID>** -` bullet with that same ID. Two failure shapes:

- **Pointer with no bullet** — the split was promised (in the cell or by prior narration) but
  never happened, or a bullet that once existed was later deleted (accidentally, or by a
  find-replace that missed the Detail section). `warn`, naming the row ID and the section it
  claims to point into.
- **Bullet with no pointer** *(the inverse, checked for completeness)* — a Detail bullet exists
  for an ID whose current table row carries no pointer text at all. Usually harmless (the row
  was written directly with full detail and never needed a split-generated pointer), so this is
  informational only, not a finding — surfaced in `verify`'s advisory text, not counted toward
  `warn_count`.

**Severity: `warn`, not `error`.** Unlike char-budget's hard-threshold escalation, a broken
pointer doesn't itself prove a row's rating columns or `@status` token are wrong — the table
row can still be internally correct even if its "see more" link dangles. Escalating this to a
gate-blocking error would need real-world data on how often it fires falsely first, the same
caution that kept char-budget's hard threshold at 4x rather than 1x (§4e above).

**No auto-fix offered.** `row_budget.py --fix` remediates char-budget overflow by performing
the split fresh; it isn't the right tool for a pointer that's ALREADY dangling, because the
tool can't know whether the missing bullet's content is recoverable (deleted content, moved
section, ID typo) or simply never existed. `verify` reports the dangling pointer and the
row/section involved; a human decides whether to reconstruct the bullet, remove the stale
pointer text, or (if the ID was mistyped) fix the reference.

## The verify recipe check (§4c)

The format already suggests open rows carry a 10-second grep recipe that
confirms the row's premise still matches source (`reference/format.md` §
Verify-still-open recipe). `verify` makes it enforceable: a row whose Finding
cites a file path but carries no recipe is flagged (stale-recipe, warn), because
its premise can silently decay when a refactor moves the cited code. This is the
structural catch for "the row now describes code that changed."

**Both polarities count.** A `done-unverified` row's recipe asks the INVERSE
question — "is the fix still in place?" — and is legitimately labelled
`**Verify-still-DONE:**`. The check accepts `Verify-still-open` and
`Verify-still-DONE` equally. Matching only the "open" spelling flagged those rows
as recipe-less, which pressured authors to relabel a still-DONE recipe as
still-open — silencing the warning by inverting the recipe's stated meaning. Pick
the label that matches what the command actually checks, not the one the linter
recognizes.

## Preferred implementation

```
python3 scripts/verify_ledger.py --file <UNFORGET.md> [--dir <ledger-dir>] [--char-budget N] [--char-budget-hard N]
```

- `--dir` (the directory holding `README.md`/`.unforget.json`) enables the
  registry-drift check.
- `--char-budget` overrides the soft per-cell budget (default 400; over this: warn).
- `--char-budget-hard` overrides the hard per-cell budget (default 4x `--char-budget`,
  i.e. 1600; over this: **error**, gates `archive`/`promote`). See § Char-budget severity
  escalation.
- No separate flag for `detail-pointer` — it has no threshold to tune, only a match/no-match
  outcome, so it runs unconditionally whenever `--file` is given. See § The `detail-pointer`
  check.
- Returns `{rows_checked, findings[], error_count, warn_count, gate_pass, advisory}`.
- **Exit 0** = gate passes (no errors; warnings may exist). **Exit 1** = gate
  FAILS (≥1 error; `archive`/`promote` should refuse). **Exit 2** = usage error.

**Algorithm fallback** (Python unavailable): for each row, parse its `@status`
token (see `reference/status.md`); flag as ERROR a contradiction (done/closed
token over "re-opened"/"still broken"/"still owed" narration), a `done-verified`
lacking a device/user tier or backed by `session-claimed`, an unknown status
value, a THIS row that claims done but isn't cleanly `done-verified`, and a
Status/Finding cell over ~1600 chars (4x the soft budget). Flag as WARN a
Status/Finding cell over ~400 chars but under the hard threshold, a file-citing
row with no verify recipe (`Verify-still-open` or `Verify-still-DONE` both
satisfy it), a row whose cell contains `detail block **<ID>**` (either pointer
phrasing) with no matching `- **<ID>** -` bullet under any `### Detail -
<section>` heading in the file, and (if a registry exists) a cache that
disagrees with the README. Flag as ERROR any ledger-shaped row whose ID doesn't match the
ID format, and count it as a release blocker if it is an unfinished THIS row. For a row set aside for likelihood (`@parked:likelihood`),
flag as ERROR a High/Critical Risk: No Fix or a protected-class mention with no quoted
`Accepted-risk:`, and as WARN a THIS target, a missing `@likelihood:` token, or a rating
other than rare/improbable. Gate fails if any ERROR is present.

## Companion handoffs at verify (format v2+)

Two companion-skill handoffs (full mechanic: `reference/skill-handoffs.md`) attach to
`verify`:

- **`verify-against-reality`** — when `verify` finds a `done-verified` row lacking
  device/user evidence (the tier check), it may offer the `verify-against-reality`
  function (a device/sim-test skill, unset by default) so the claim gets checked
  against reality rather than left as an over-claim. Resolve via
  `python3 scripts/companions.py resolve --function verify-against-reality --invocable "<names>"`
  and say the resolver's expression. Governance applies: once/session, advisory only.
- **Manifest rot check (§4c).** `verify` runs
  `python3 scripts/companions.py rotcheck --invocable "<the session's invocable skills>"`
  and reports any manifest entry whose skill is neither invocable NOR carries a URL —
  "companion `X` for `<function>` is neither installed nor reachable; update the
  manifest." An **unset** function is NOT rot (it's an honest gap). This is a WARN; it
  never blocks the gate. Rot is detected, never silently served.

## Backward compatibility

On a v1 (tokenless) ledger, `verify` produces only WARNINGS from the **token**
checks (contradiction, tier, unknown-value, this-blocker) and **no errors** from
them — a legacy ledger is never blocked from archive/promote by checks that need
tokens it doesn't have.

**The char-budget hard-error is the one exception, and it applies to v1 ledgers too.**
A 7,000-char cell is exactly as misleading on a tokenless ledger as on a v2 one — the
failure this escalation exists to catch (a row's current state buried in accreted prose)
has nothing to do with whether tokens are present. Gating archive/promote on it is
consistent with treating it as a real defect rather than a v2-only nicety. `verify --fix`'s
lossless split works identically on a v1 ledger (it operates on cell content, not on
`@status` tokens), so the remediation path is available before the gate is ever hit.

The companion handoffs above are advisory and never affect the gate.

## Opt-in count recipes

`recipe.py run --file <ledger> --root <project>` is opt-in. Supported grammar:
`grep -c [-i] [-F|-E] [-e] PATTERN [--] FILE...` or
`rg -c [-i] [-F] [-e] PATTERN [--] FILE...` (`--count` also accepted).
Quote patterns and filenames with spaces. Files must be explicit regular files within
the root; no recursive search, absolute/traversal paths, escaping symlinks, interpreters,
preprocessors, shell syntax or other flags. Unsupported forms return UNRUNNABLE. There is
no bypass. A missing file, failed search, timeout or malformed count is DECAYED, never
FIXED. Only documented exit-1 no-match output counts as zero. Multi-file results sum one
validated count per file. A recipe checks a premise; it does not grant verified closure.
