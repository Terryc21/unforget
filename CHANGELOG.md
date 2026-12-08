# Changelog

### v2.16.0: reach checks, a report that accounts for every row, rows as JSON, and no retired radar router (2026-12-08) · minor

#### Retired radar-suite router no longer recommended

- The `audit-reverify` companion function ships unset. Its default was `/radar-suite`, a router
  retired when radar-suite was archived (12/2026); no single skill re-checks every kind of audit
  finding, so map it in the companion manifest to the auditor that produced yours (time-bomb,
  ui-enhancer, workflow-audit or another). A manifest already seeded with radar-suite keeps it
  until edited; `rotcheck` flags it once radar-suite is no longer invocable.
- The post-fix sweep, promotion and closure docs say "re-run the auditor that produced the
  finding" instead of `/radar-suite focus on <symbol>`. The `.radar-suite/` state folder,
  still written by time-bomb and ui-enhancer, is read as before.

#### Added columns in annotations

- An annotation may carry an `extra` object of the user's own columns (for example
  `{"Reviewed": true, "Review date": "2026-12-20"}`): string, number or boolean values. The
  HTML report shows them after the chosen columns and names them as page-only; search matches
  them; `--rows-json` carries them as each row's `extra`, with the column order in a new
  `extra_columns` list. Both are added keys, so the `unforget-rows` format stays version 1.
- A name that matches anything the ledger records (row fields, page column labels, the input
  ledgers' own headings, ledger tokens, and the usual words for state and priority) is refused,
  compared by letters and digits only, so an added column can never act as a second ledger.
  Added values never change status, target, blocker membership or selection.

#### Rows as JSON

- `html_report.py --rows-json FILE` also writes the report's rows as JSON: the table's rows in
  the table's order, after filters, sorting, the limit and annotations, with the report's
  criteria, accounting, sources and warnings. The format is versioned (`unforget-rows`,
  version 1) and held by a contract test, so another tool can draw a ledger's rows without a
  second ledger parser. Each row also says whether it is parked and why. The stdout JSON adds
  `rows_json`.

#### Views account for every row

- The HTML report prints one line above the table that accounts for every row it read: how
  many fell outside its filters (by filter), how many the view hid, how many are set aside by
  likelihood, how many the limit cut, and how many are shown. Each row is counted once, under
  the first rule that excludes it, and the line says what each reveal flag will and will not
  show. A report scoped to one plan now counts only that plan's set-aside rows (it used to
  count the whole ledger's). The stdout JSON adds `accounting`; `matched` and
  `set_aside_hidden` keep their keys. This replaces the separate limit and set-aside notes.
- The "Next N to start" filter never suggests a parked row, bare or set aside, even when the
  report shows it.
- The progress bar's key says how its rows differ from the table's when they do.
- `list` prints the same accounting line, and `--view=next` states the pool it picked from.
- Reviewed as collabo item ledger-thinning (design accepted by the reviewer with two
  conditions, both covered by tests here).

#### HTML report circles and pictographs

- Every rating level in the HTML report is one circle the page draws, beside the level word:
  red, blue, yellow or white, never green or orange, and no triangles or diamonds. Likelihood
  maps red to Certain and Probable, blue to Likely, yellow to Unlikely and white to Rare and
  Improbable; Uncertain shows the word only. The "proof owed" part of the progress bar is
  yellow instead of amber. `--marker-style` and `report_marker_style` are retired: still
  accepted, but ignored.
- Titles and cells the report shows drop pictographs from ledger text except the stop sign,
  the warning sign and the check-mark button. Flags and skin tones, which Unicode's
  pictographic class leaves out, are removed too, with the joiners they leave behind. The raw
  ledger cells under each row's details keep everything.
- Text with no pictographs comes back exactly as written: only the parentheses and spaces an
  emoji removal leaves behind are tidied (the first version also rewrote `save()` as `save`).

#### HTML report, phases 1 to 3

- Phase 1 (d96f032): `|---|` separator lines no longer warn as unread rows; annotations may
  carry `claimed_status`, `evidence_path` and `as_of`, checked at each build (`--stale-after`,
  default 3 days), and a failed claim counts under Needs reconciliation; new `blast`,
  `risk_fix` and `risk_no_fix` columns and sort keys; `--marker-style shapes`
  (registry `report_marker_style`).
- Likelihood falls back to the row's own "Likelihood:" sentence when there is no token,
  labelled "from the row's text". Every level the sentence names is shown, in the order
  written, and the row sorts by the first (today's rating). Display and sorting only: the
  canonical likelihood, which decides set-aside, stays token-only.
- Status and urgency carry an icon, a colour and the word; the risk columns always carry
  their markers.
- `--sort recommended` (release blockers, target, readiness, urgency, risk of not fixing,
  likelihood, effort; the plan tag first with `--tag`), with the order stated above the table,
  a "Recommended order" button, and a "Next N to start" quick filter (`--next N`).
- `--progress` draws an effort-weighted progress bar (proof owed counts half, withdrawn rows
  are left out); with `--tag`, one bar per plan step.
- `--tag REGEX`, `--tag-order` and `--tag-label` add a plan-step column and sort key.
- Quick filters show their counts, and an empty one says why.
- "Other ledgers in this project" lists registry ledgers and unregistered `*UNFORGET.md`
  files beside the inputs that the report did not read, with their unfinished and blocker
  counts and the `--file` to add each (stdout JSON `other_ledgers`).
- A lone `~` is kept in rating cells ("~13 files").

#### Reach checks

- A row rated rare or improbable only because today's code cannot reach it can carry
  `**Reachable when:**` (the event) and `**Reach check:**` (a read-only command, then
  `expect: no output`, `expect: output` or `expect: exit N`), in the row or its detail bullet.
  `verify_ledger.py --run-reach-checks` runs each unfinished row's check from the project's git
  root and reports it as `unreachable`, `reachable`, `refused`, `failed` or `skipped`. A row
  still rated low whose check no longer matches is a `reach-flipped` error; a refused or
  failed check is an error too, since it cannot vouch for the rating. Re-rating the row clears
  the finding. `promote` passes the flag when the ledger has any reach check.
- The commands come from a markdown file, so they run without a shell, only from `grep`, `rg`,
  `test`, `ls` and `find` on a fixed PATH, with no option that runs or writes, no path outside
  the project, a minimal environment, a timeout and an output cap. `test`, and `grep`/`rg` with
  `-q`, print nothing either way, so they need `expect: exit N`. Anything else is refused and
  reported. Plain `verify` runs nothing; it only warns (`reach-check-incomplete`) when a row has
  one label without the other. Design and threat model: `DESIGN-v2.16-reach-checks.md`.
- A reach check's command no longer counts as a file citation for the `stale-recipe` warning.
- Hardening after review: every argument is checked for forbidden options, a `--` included
  (`rg -e -- --pre=cat` takes `--` as the pattern and still reads `--pre`), and options that
  follow symlinks while recursing (`grep -R`, BSD `grep -S`/`-O`, `rg -L`, `find -L` alone or
  clustered, `ls -L`) are refused, with grep and ls long options also refused by abbreviation.

### v2.15.1: a Likelihood column, dot-and-word 1-Star Risk, and the GitHub survey in worktrees (2026-11-21) · patch

- The ledger's 1-Star Risk cell is now the colored dot and word only, "🟡 Watch (mid)",
  matching the HTML report. The one-line bar with a star is retired from the format; cells
  that still have it read correctly and need no rewrite.
- New optional `Likelihood` column, placed after Status, shows a row's likelihood tokens to
  whoever reads the table ("🔴 Probable (measured)", or "Not rated"). The tokens in the Status
  cell stay the source every tool reads, and `verify` warns (`likelihood-column`) when a cell
  says something else. The report and the column word a rating identically
  (`parse_status.likelihood_text`).
- The sample ledger (`examples/UNFORGET.md`) is brought up to date: it shows the Likelihood
  column, dot-and-word 1-Star Risk cells, a row a session logged and you haven't triaged
  (S5, `@parked`), a row set aside as unlikely (A6, `@parked:likelihood`), and a table of
  every token it uses. The gallery is regenerated: Top 10 now shows 10 of 17 rows, Quick wins
  5 of 8, and each view notes the set-aside row it leaves out.
- README lists the related skills as bullets.
- `set_aside.py convert --apply` fills the Likelihood column too. It added the tokens but left
  the column alone, so on a ledger with the column `verify` warned on every row it converted.
  An empty or `Not rated` cell now gets the label the tokens call for. A cell someone wrote
  by hand is never overwritten: the preview marks it `differs` with what it should say, and
  the apply result lists it under `column_left`.
- The GitHub issue survey works in a linked worktree and in a submodule. There `.git` is a
  file pointing at the real repository, not a folder, and `scan_surfaces.py` only looked for
  `.git/config`, so it reported the project as not on GitHub and skipped its issues. It now
  follows the `gitdir:` pointer (and a worktree's `commondir`) to the right config. It also
  reads the `origin` remote only: before, any `github.com` anywhere in the config counted, so
  a fork whose `upstream` was on GitHub was surveyed as if its own issues lived there.

### v2.15.0: verified moves, one backup contract, measured row ages, a split command spec (2026-11-21) · minor

- HTML reports show the Likelihood and 1-Star Risk columns as a colored dot and a word
  only ("🟢 Rare (reviewed)", "🟡 Watch (mid)"); unrated rows read "Not rated" or "n/a".
  The one-line bars are gone: the two pointed opposite ways (seldom‹›often and risk‹›clear),
  they widened the default table until it scrolled sideways and pushed **Who acts next** and
  **Next action** off screen, the star was too small to read, and unrated rows drew empty
  bars. Sorting by band is unchanged, and the ledger keeps its own 1-Star Risk strip. The
  six gallery pages and their previews are regenerated.
- The command spec is one file per command. `reference/commands.md` was 100 KB, and every
  command loaded all of it: a one-row `add` read the whole `list` interview. Each command now
  has its own file in `reference/commands/` (`add.md` is 7 KB), the `list --fresh` interview
  is split from `list` itself, and `commands.md` is a 4.5 KB index that also says where each
  old section went, so outside references to "commands.md § …" still lead somewhere. Every
  reference in the skill now names the right file, and `tests/test_command_refs.py` fails if
  one points at a missing file or heading. The move is verbatim: no line was lost or added.
- Staleness has dates behind it. `scan`, `list --stale` and `--age=` promised "stale after
  30 days" for rows that carry no date. New `scripts/row_age.py` reads the ledger's git
  history in one pass and gives each row the date it was first seen and last changed; an
  uncommitted edit counts as today. When the ledger isn't in git (a gitignored, local-only
  ledger), it uses the dates written in the row and its detail block instead, and labels
  them `date_source: "text"`. Rows it can't date go to "Needs date stamp" with no guessed
  age. The threshold table is restated for status tokens: unfinished rows age by Target
  (30/90/180/365 days, the `stale_days_*` keys), and `done-verified` and `withdrawn` rows
  never go stale. On one real 695-row gitignored ledger it dated 634 rows from written dates.
- Starts are counted. A session may start a row the user did not name when it blocks the
  release or sits in the path of the task, but it only said so in one line. Now it records
  each start (`defer_tally.py record --outcome started --id <ID> --condition
  named|this|in-path`), the session readout ends with `started 3 (1 you named, 2 you
  didn't: A12 in the path, A3 release blocker)`, and two or more unnamed starts outnumbering
  the named ones raise an advisory flag.
- Rows waiting for you are listed by script. `verify_ledger.py` returns `parked_waiting`
  (open rows a session logged with bare `@parked`) apart from `set_aside`
  (`@parked:likelihood`), and `list` prints the waiting rows as one line above the table.
- Ledger moves are checked by a script, not by the model's say-so. `init`'s migration step
  removed an original ledger after a comparison only the model claimed to have made. New
  `scripts/move_ledger.py` copies the ledger, reads the copy back, compares bytes and
  SHA-256, and only then backs up the source and removes it (or, with `--redirect`, leaves a
  MOVED pointer the survey won't re-import). On a mismatch it deletes its own copy and leaves
  the source alone. It never overwrites a different file at the destination, and a re-run
  after an interrupted move finishes the job. Dry run by default.
- One backup contract. Backups used to work differently in each command: `promote` wrote
  `UNFORGET.md.bak-<stamp>` and kept 5, `archive` copied "to a temp path", `verify --fix`
  wrote with no backup at all, and `set_aside.py convert` backed up child ledgers that were
  then never pruned. New `scripts/ledger_backup.py` is the one path: it writes
  `<ledger>.bak-<stamp>` beside any ledger, never overwrites an existing backup, keeps each
  ledger's newest 5, and rewrites through a temp file so a crash can't leave half a ledger.
  `row_budget.py split --apply` and `set_aside.py convert --apply` now use it, and
  `promote`/`archive` call it. The recommended `.gitignore` line is now `*.md.bak-*`.
- The GitHub issue survey finds labeled issues again. `scan_surfaces.py` told the model to
  run `gh issue list --label deferred,wontfix-for-now,post-release,backlog`, but `--label`
  with several values matches only issues carrying **all** of them, so the survey reported
  "0 issues" for nearly every project. It now hands over
  `--search 'label:deferred,wontfix-for-now,post-release,backlog'`, which matches any of
  them, in a new `github_issues.command` field. Checked live: two labels with 2 issues each
  gave 0 under `--label` and 4 under `--search`.
- `prune_backups.py --keep 0` is refused, and nothing is deleted. Keeping zero backups
  deleted every backup, so a typo or an empty variable could erase the only restore point.
  `--keep` must now be at least 1. New `tests/test_prune_backups.py` covers rotation order
  (same-day backups by time), `--dry-run`, look-alike files left alone, and the refusal.
- One description. `plugin.json`, the marketplace entry and the marketplace tagline each
  described the skill differently from one another and from `SKILL.md`. The two plugin
  descriptions are now one text, both they and the tagline open with `SKILL.md`'s first
  sentence, and `verify-manifest.sh` fails if they drift apart again.
- The suite now runs `test_companions.py` and `verify-manifest.sh`, which existed but never ran.
- `SKILL.md` said `--status=Fixed` in two places where the command spec uses `--status=done`.
- `docs/RECOVERY.md` is rewritten for format v2. It quoted a header notice `init` no longer
  writes, told readers to mark rows "Fixed", listed only the Standard column order, and said
  splitting the file was never allowed (child ledgers made with `/unforget branch` are
  supported). It now explains `@status:` tokens and what `verify` catches after a hand edit.
- Stale text fixed in `SKILL.md` ("This skill (v2.0)"), `format.md` (four presets, not
  three), `branching.md` (policy name `nearest-death`, matching `registry.md`), `surfaces.md`
  (a "pin in v0.3" TODO), `commands.md` (said both "no count in the label" and "put the count
  in parens"), `html-report.md` (named a private project), and `scripts/README.md` (an
  outdated import list, and a Tests section saying the test corpus didn't exist yet).

### v2.14.1: likelihood bar direction, the ship rule in the docs, and the gallery (2026-11-21) · patch

- The example gallery shows the strips. All six report pages in `examples/` now include the
  Likelihood and 1-Star Risk columns, six sample rows carry `@likelihood:`/`@basis:` ratings
  (none set aside, so every "Showing N of M" count is unchanged), and the six PNG previews are
  refreshed. `examples/generate_html.py` works again (its script path predated the plugin
  layout), and the new `examples/snapshot.swift` renders a preview with the system WebKit at
  the gallery's 1265 × 889 size. The gallery table links each view live on GitHub Pages as
  well as for download.
- The HTML report's likelihood bar now reads `seldom‹──★────────›often`: often on the right,
  so a rarer rating sits further left. Sorting is unchanged (most likely first).
- `SKILL.md` and `format.md` stated the ship rule as "every THIS row must be Status = Fixed".
  They now match what `promote` and `verify` enforce: a THIS row clears only when it is
  cleanly `done-verified` or `withdrawn`, or demoted with a reason; a `done-unverified` row
  still blocks.

### v2.14.0: Target markers, and strips in HTML reports (2026-11-21) · minor

- The Target word is what counts; the marker before it is decoration. The Compact layout's
  parser only recognized the shipped dots, so a Compact row written `🚢 THIS · …` was not a
  release blocker: `verify` left it out of `this_open`. Any marker now works (🔴, 🚢, 🚢+1,
  🌫️, or none), matching what the HTML report already accepted. `format.md` documents
  🚢 THIS / 🚢+1 NEXT / 🚢+2 LATER / 🌫️ SOMEDAY as an alternative that avoids reusing the
  Urgency column's red and yellow. The four words are unchanged.
- The README's Target table gets a header row, "must be done by" wording that matches the
  spec (LATER is two or more releases out), and markers that no longer wrap.
- HTML reports draw likelihood and 1-Star Risk as strips, the ledger's 1-Star Risk format:
  a bar with a star, then the band glyph and the word ("🟢 Rare (reviewed)"). The new
  `onestar` column shows the ledger's own 1-Star Risk cell; `likelihood` places each rating
  at a fixed point, left being more likely. Both sort by band.
- Tests: Compact markers parsed with headers (fail on the old parser), a Compact 🚢 THIS
  row in `this_open`, prose not read as a badge, both strips, and escaping in strip cells.

### v2.13.1: tokens don't count toward the row-length budget (2026-11-19) · patch

- The row-length budget (400 characters soft, 1,600 hard) now measures a cell's prose only.
  Machine tokens (`@status:`, `@verified:`, `@likelihood:`, `@basis:`, `@parked`) are left
  out, in `verify` and in `row_budget.py` alike (`parse_status.budget_length`).
  Converting a real ledger's written ratings had added about 40 characters of tokens per
  row: 4 rows crossed the soft budget, every converted row's reported length grew, and one
  row reached 1,507 of the 1,600 hard limit, so a conversion could have tipped a row into an
  error. Measured on that ledger with the new count: the conversion changes no finding, and
  15 existing warnings disappear for rows that were over only because of their tokens.
- Tests: tokens never push a row over the budget, prose over the budget still warns, and
  `row_budget.py` agrees with `verify`.

### v2.13.0: rating basis, and converting written ratings (2026-11-18) · minor

- Likelihood ratings now carry a basis, `@basis:measured|reproduced|reviewed|reasoned`, the
  way `@verified` records how a fix was checked. Most ratings are one session's judgment
  from reading code (`reasoned`). A standing `park_policy` now sets a row aside only on a
  measured, reproduced or reviewed rating; a reasoned or unbased rating always goes to the
  user. `verify` warns on an unknown basis or a basis with no rating.
- New `set_aside.py convert` turns ratings already written as prose ("Likelihood: Rare (…)")
  into `@likelihood:` and `@basis:` tokens. It previews by default and converts only rows
  that name exactly one value; rows with several parts are listed for a person, with the
  most likely part suggested when every part is on the frequency scale. `--apply` writes a
  timestamped backup, inserts only the tokens, and refuses any change to a row's status,
  completion or release gating. It never sets a row aside or changes a Target. Two
  registry keys, `likelihood_reviewed_words` and `likelihood_measured_words`, teach it a
  project's reviewer names and evidence words.
- The HTML report can show a Likelihood column (`--columns …,likelihood`), for example
  "Rare (reviewed)". No ledger column is added: the tokens stay in the Status cell, so
  existing ledgers and every preset are unaffected.
- Tests: the basis rule, conversion of single, multi-part, legacy, already-tokened and
  closed rows, backup and token-only writes, an unchanged file on preview, idempotence,
  and the report column. On a copy of a real 633-row ledger, conversion added 38 tokens
  and `verify` reported identical results before and after.

### v2.12.2: one archive file per ledger, and escaped pipes (2026-11-18) · patch

- An escaped pipe (`\|`) inside a table cell no longer splits the row. `verify`'s cell-count
  error told authors to escape a stray `|`, but `parse_status.data_cells` split on `\|`
  anyway, so an escaped row kept failing (found on a real ledger). The HTML report already
  honored the escape, so the two disagreed. All row splitters now share
  `parse_status.split_row`, which follows GitHub-flavored Markdown (GFM spec, Tables,
  Example 200). `reference/verify.md` used to advise against escaping, saying renderers split
  on `\|`; it now says to escape, and the error message says the same.
- `row_budget.py split` keeps an escaped pipe inside its cell and stays lossless.
- Tests: an escaped pipe inside and outside backticks adds no cell, `verify` and the HTML
  report split the same row identically, an unescaped pipe is still caught, and a split
  keeps the escape.

- `init`, `archive` and `promote` named three different places for archived rows: an
  `archive/` subfolder, a dated `UNFORGET-archive-<date>.md`, and `UNFORGET-archive.md`.
  Now every command writes to one file beside the ledger, named after it
  (`UNFORGET-archive.md`; `SITE-UNFORGET-archive.md` for a child ledger), one dated
  `## Archived YYYY-MM-DD (<command>)` block per run. The definition lives only in
  `reference/commands.md` § The archive file; `init.md` and `promotion.md` point to it.
- Older dated archive files and `archive/` folders from earlier versions are left untouched.
- New test `tests/test_archive_file.py` keeps the definition in one place, rejects a second
  destination in the docs, and checks that archive files never count as active ledgers.

### v2.12.1: the release check can no longer miss a row (2026-11-18) · patch

- Fixes a release check that could report "ready to ship" over a blocker. `verify`,
  `recipe.py` and the HTML report each kept their own pattern for reading row IDs. A row
  named `QARE-12` targeted THIS was skipped by `verify` (`ship_ready: true`) while the
  report counted it as a blocker. There is now one ID pattern (`ROW_ID_PATTERN` in
  `parse_status.py`) that every helper imports. It also accepts uppercase letter suffixes,
  longer prefixes and sub-IDs such as `A135b-P2c`, a shape found in real use whose rows
  were invisible to every check.
- `verify` adds an `unidentified-row` error for any ledger-shaped row whose ID still can't
  be read, and counts it as a release blocker when it is an unfinished THIS row. The HTML
  report warns instead of silently dropping such a row.
- Tests check that all three readers agree on 16 sample IDs, that a `QARE-12` THIS row
  blocks release, and that an unreadable THIS row still does.

### v2.12.0: surface, don't start (2026-11-18) · minor

- New governing rule (`reference/pickup.md`, summarized in SKILL.md): a session may read a
  ledger and report from it at any time, but starts work on a row only when the user named
  it, it blocks the current release, or it sits directly in the path of the task in
  progress. Every other row is mentioned in one line and left alone. "What's deferred?" asks
  for a report, not for work, and a session names the row and the reason before starting one.
- Rows a session logs on its own initiative land parked: `@parked` after the status token,
  plus `Parked:` and `Revisit:` lines in the detail block. A parked row is never started as
  a release blocker on the session's say-so, and only the user unparks it. A parked THIS row
  still blocks release, so it cannot be shipped past unseen.
- `Revisit:` is a new optional detail-block line naming a concrete event at which a row is
  worth raising again. Its arrival is mentioned, never acted on.
- No format change. Helpers read `@parked` and `Revisit:` as narration; existing ledgers,
  `verify_ledger.py`, `parse_status.py` and the HTML report behave exactly as before. A new
  test (`tests/test_parked_marker.py`) holds that promise.
- The maintained Deferred Work Index block (`scripts/recall_block.py`) now carries the rule in
  one sentence, so sessions that never load the skill still see it. Projects with a
  maintained block will see `recall_block.py check` report it as stale until the next
  `init`, `import` or `branch` rewrites it (or run `recall_block.py write` yourself). Manual
  blocks are unchanged; paste the new sentence from `recall_block.py render` if you want it.
- Rows rated rare or improbable can be set aside. A new optional `@likelihood:` token rates
  how likely a problem is (certain, probable, likely, unlikely, rare, improbable, uncertain,
  n/a). A rare or improbable row can be set aside with `@parked:likelihood` and a move to
  SOMEDAY: it stays in the ledger and searchable, but `list`, `--view=next` and HTML reports
  leave it out and print a count instead (`list --parked`, `--include-set-aside` show it).
  A set-aside is a named accepted risk, never a fix, and the status stays open.
- A session's own rating can't take a row off the release gate. The new
  `scripts/set_aside.py classify` sends every THIS row, every High or Critical Risk: No Fix
  row, every row in a table without that column, and every row mentioning a protected class
  (data loss, privacy, security, money and similar, configurable) to the user in one batched
  question. Only the rest may be set aside by a standing policy. The registry's
  `park_policy` (`off` by default, `ask`, `auto`) and `park_protected_classes` control it.
- `verify` adds an error for a protected row set aside without the user's quoted
  `Accepted-risk:` line, and warnings for a set-aside row still on THIS, with no rating, with
  a rating other than rare or improbable, or with an unknown likelihood value.
- The session readout counts rows set aside, by policy and by the user
  (`defer_tally.py record --outcome set-aside`).
- `add` now writes a `@status:open` token on v2 ledgers instead of the legacy word, and
  `--view=next` presents its pick as a proposal and never picks a parked row.
- Retiring long-set-aside rows and a scripted check for new evidence are planned for a later
  release. Tests: `tests/test_set_aside.py` (17 tests).

### v2.11.0 — actionable HTML reports (2026-10-12) · minor

- Default reports show ID, item, release target, status, user impact, who acts next, and next
  action. Expandable evidence includes dependencies, verification instructions, check dates
  with their basis, source links, original ratings and ledger history.
- Project-scoped report labels default to You and Coding assistant. Inferred assignments are
  visibly Suggested; confirmed assignments require evidence. Unknown responsibility stays
  Unassigned, and another project's name is never used as a default.
- Adds action filters for work needing the user, ready work, verification and reconciliation;
  summary counts stay fixed during browser filtering. Readiness requires evidence and cannot
  bypass dependencies, verification owed, reconciliation or closure-integrity problems.
- Preserves canonical statuses and release gates, row limits with blocker retention, project
  rating vocabularies and effort/ROI filtering. Adds responsive cards for narrow screens.
- Refreshes the README and all six gallery pages and previews using clearly fictional
  presentation annotations. The sample ledger remains unchanged.

### v2.10.0 — report views: row limits, effort/ROI filters, your own rating words (2026-10-06) · minor

Includes everything listed under v2.9.1 below, which was never released on its own.


- `html_report.py` gains `--limit N`, `--effort`, `--roi` and a `roi` sort key. A limit never hides
  a release blocker (blockers below the cut are shown and counted), ties at the cut go to the
  faster fix, and the report states "Showing N of M matching rows".
- Effort and ROI filters match the first recognized word of the cell and count the rows they
  could not classify, so a filter cannot silently drop rows with unfamiliar values.
- Projects can map their own rating words and column names for these filters through four optional
  registry keys (`report_effort_words`, `report_roi_words`, `report_effort_column`,
  `report_roi_column`). Bad entries are reported, not applied; nothing changes without them.
- Adds tests with negative controls for each rule. No format change; existing ledgers are untouched.
- Fixes from a pre-release review: `companions.py init --force` now refuses an unpaired marker
  instead of overwriting everything after it; project words are matched as text (a word like
  `M+` or `(S)` no longer breaks the report); a malformed registry block is reported instead of
  silently dropping the vocabulary; ROI can be shown as a column, and the quick-wins example
  shows it. The vocabulary is documented as a read-only translation for reports, not a second
  rating scale.
- After a report is written, the session opens it in the user's default browser (skipped when
  the user says not to, or the run is unattended), and says where the file lives.
- A cut or filter's "Showing N of M" and unclassified-row lines now appear in plain view under
  the scope line; they were inside the collapsed "Criteria" section.
- `verify` no longer flags a `withdrawn` row whose narration says "not fixed" or "not yet fixed": withdrawn
  means closed without a fix, so the words agree with the token. "still broken" and "still open" are still
  contradictions on a withdrawn row.
- Close on report: when a session reports a fix for an item with a ledger row, it updates the
  row in the same turn with the honest status and its proof, and ends the report with the row's
  new state; "verified" is said only when the row says so (`reference/status.md`).
- Example gallery: `examples/README.md` shows a preview and a downloadable page for each
  ready-made view (unfinished work, top 10, quick wins, trivial fixes only, best value first,
  ship blockers), all generated from the sample ledger.
- README rewritten in plainer language, with a "See your ledger your way" section, and a second
  interactive example, `examples/quick-wins.html`, generated from the sample ledger.
- Store descriptions (`plugin.json`, `marketplace.json`) now name the new views.
- Design note `DESIGN-v2.10-ledger-view-offers.md`: when a session should offer these views, and
  report support for the existing 1-Star Risk column plus an optional Confidence column. A spec
  only; nothing in it is implemented yet.

### v2.9.1 — integrity and workflow hardening (never released on its own; ships in v2.10.0)

- Refuse malformed registry/recall markers before writes; keep branch rollback intact.
- Restrict opt-in recipes to read-only grep/rg count searches; failed commands never imply closure.
- Contain memory pins and symlinks; isolate scanner tests from account memory.
- Share header-aware closure decisions across verification, row splits and HTML. Code-only
  closure needs an item-local `Code-is-sufficient: <justification>` declaration.
- Preserve Compact targets and semantic fields during splits; keep invalid verified claims
  visible and blocking. Normalize effort abbreviations in generated and browser sorting.
- Save explicit all-ledger preferences, preserving false/skipped answers and scope overrides.
- Diagnose missing/malformed/unreadable maintained recall; repair existing projects via import.
- Fix behavioral harness paths containing spaces and future-format fixtures; verify every runtime helper.
- Move historical release notes here and reconcile package declarations for v2.9.1.
- Preserve Status during Target-only/rating-only edits; remove conflicting implicit-migration guidance.

Existing ledgers are not rewritten. Unsupported closure claims now remain unfinished until
real evidence is supplied or the status is returned to done-unverified. Unsupported recipes
report UNRUNNABLE; there is no unsafe execution bypass. This entry prepares a release;
it does not publish or move the existing v2.9.0 tag.

### v2.9.0 — scoped HTML ledger reports (2026-09-29) · minor

Adds `/unforget report` and `list --html`: unfinished-work defaults, optional
ledger/status/target/urgency/section filters, custom columns and ordered ranking.
Self-contained HTML includes search, browser filters, sorting/reset, source details,
light/dark mode and printing. User-impact estimates require a stated basis; source
status and release targets remain authoritative. Reports distinguish included
blockers from all blockers in their input scope. Includes a Python standard-library
generator, reusable template and 15 regression tests. Manifest versions and install
integrity coverage now include the report resources.

The same release also supports Codex and Claude Code from one source tree. Shared
runtime guidance maps invocation, tool operations and settings paths; installation
instructions cover either host or a single checkout linked into both. Version
metadata uses the portable Agent Skills frontmatter format.

### v2.8.0 — every user-facing question now asks about outcomes, not mechanism (2026-08-13) · minor

Documentation and prompt-wording only — **no script, format, or behavior change.** A v1 or v2
ledger is untouched; every command does exactly what it did in v2.7.0. What changed is what the
skill *says* when it asks the user something, which is why this is minor rather than patch: it
alters the interview a user actually sees.

- **A new skill-wide governing rule** (`SKILL.md § Asking the user anything`): **ask about the
  OUTCOME in the user's words, never about the mechanism in the skill's words.** It governs every
  question this skill asks — `--fresh`, `init`, `branch` confirmations, `edit` prompts, and
  anything added later. Placed in SKILL.md deliberately: the rule was first written inside
  `reference/commands.md`, which is only loaded when working on `list`/`add`/`edit`, so a session
  running `init` never read it. Three sub-rules: name what the user GETS (not what gets
  configured); ask about the result, not the effort; no interview bookkeeping (question counts) in
  the prompt.
- **`reference/commands.md` — all seven `--fresh` questions** now carry an `**Ask as:**` line with
  the wording that reaches the user, alongside the key names that remain as implementer spec. The
  gate question changed from *"How much do you want to set?"* to **"What do you want the Unforget
  table to display?"**, tier labels dropped their question counts, and `view preset` / `grouping` /
  `verbosity` / `multi-ledger union default` were translated to plain outcomes.
- **`reference/init.md` — three of five onboarding questions** given the same treatment: git
  posture → *"Who should be able to see these notes?"*, cadence preset → options that lead with the
  shipping pattern rather than the preset name and column count, recall block → *"Should future AI
  sessions know these notes exist?"* The file-path question was already outcome-framed and was
  deliberately left alone; the cadence question's *stem* was already right and is marked ✅ so a
  future editor doesn't "fix" what works. Recommends dropping **Custom** from cadence's spoken
  options — a 12-column pool is not a question a first-time user can answer before seeing one row.
- **Why `init` gets the strongest wording:** it is the only interview in this skill where every
  respondent is new by definition. A confused user in `--fresh` already has a ledger and can
  decline; a confused user in `init` never gets one.

**Origin (2026-08-13, one live session).** A `--fresh` run rendered `commands.md`'s key names
straight into the prompt; the user reported it gave "not much context as to how to answer." The
repair took three passes — key names → outcomes, then effort-framing → outcome-framing, then
removing the question counts the *second* pass had added — because each pass fixed only what was
pointed at, with no stated principle to apply. The rule exists so the next question is written
right the first time.

⚠️ **Deliberately NOT done: a sweep of other skills.** Two skills sampled from the same
installation (`tutorial-creator`, `ui-enhancer-radar`) already follow this principle without ever
having been told it — one even stores to an internal `USER_EXPERIENCE` key while never showing that
name to the user. The failure appears specific to a skill whose *subject matter is its own
configuration*, where leaking key names is the path of least resistance. A blanket rollout would
have been solving a problem with two counterexamples and no supporting evidence. The real
structural gap — **no mechanism propagates a convention across skills** — is noted here rather than
papered over; `skill-reviewer` is the plausible home for such a check.

### v2.7.0 — `list --fresh` display preferences; a registry-wiping write bug; spec-vs-code reconciliation (2026-08-13) · minor

Additive and backward compatible, but it closes a **data-loss bug** in `registry.py` and lands
two `verify` checks the v2.3.0/v2.6.0 changelog entries already claimed were shipped. The
through-line is the one this release exists to attack: **a value stated in one place and cited
from another, with nothing reconciling them.** Four instances were found in a single session —
the changelog describing checks the code lacked, a test golden pinned five versions back, a
plugin manifest five releases stale, and a spec asserting a merge that did not exist.

- **🛑 `registry.py write --merge` — fixes a registry-wiping partial write.** `write` had only
  replace semantics, so a caller saving ONE key rendered a block in which every other global key
  was `(unset)` **and the Ledgers table was empty**. Measured, not theorized: a
  `{"global": {"display_view": "open"}}` write against a live 9-key/3-ledger registry left 9
  nulls and **0 registered ledgers** — precisely the stranded-ledger failure the registry exists
  to prevent, reachable by following the then-current spec prose literally. `--merge` applies
  PATCH semantics (keys absent from the payload keep their value; a payload omitting `ledgers`
  leaves the table untouched) and is now MANDATORY for any partial write. Full-state writers
  (`init`, `branch`) may still use either.
- **`verify` char-budget hard threshold (the v2.3.0 entry, now actually implemented).**
  `--char-budget-hard` (default 4x soft = 1600) escalates an over-budget cell from `warn` to
  **`error`**, gating `archive`/`promote`. The installed script had every over-budget row at
  `warn` regardless of size, so the documented escalation never fired: a real ledger's 3,058-char
  row (7.6x budget) passed the gate clean. `check_rows`'s new parameter defaults to 4x soft, so
  existing 2-arg call sites keep working.
- **`verify` `detail-pointer` check (the v2.6.0 entry, now actually implemented).** Flags a row
  whose cell claims `→ detail block **<ID>**` with no matching bullet under any `### Detail -`
  heading (`warn`). A Detail bullet with no pointing row is reported as informational advisory
  text, NOT counted toward `warn_count`, per that entry's own spec.
- **`/unforget list --fresh` — the display-preference interview.** Sets the saved default for
  `--view`/`--group-by`/`--section`/verbosity so plain `list`/`scan` calls apply it silently. A
  **depth gate** fires first (Quick = 1 question · Standard = 4 · Thorough = +thresholds), so the
  interview's length is the user's choice rather than a fixed toll. `--fresh` ALWAYS
  re-interviews — a deliberate exception to this skill's don't-nag discipline, since being asked
  again is the entire point of typing it. Every question past the gate carries an explicit
  "Keep current" option; a skipped answer is **omitted** from the write, never written as null
  (a null would CLEAR the prior value — the opposite of skipping). New `scripts/display_prefs.py`
  (`resolve`/`framing`/`build-patch`) owns the mechanics; question wording and judgment stay with
  the LLM, the same split `defer_tally.py` draws. Precedence is fixed: **explicit flag > saved
  preference > hardcoded default**, with a `sources` map naming which layer produced each value.
  A flag passed alongside `--fresh` renders but is never saved, so a one-off filter cannot
  silently become a permanent default.
- **5 tunables migrated into the registry** (`archive_nudge_threshold`, `stale_days_this/next/
  later/someday`). They were specified as living in "a config block at the top of UNFORGET.md" —
  but **no reader for them was ever implemented** (the only `unforget-config:` marker any script
  parses is `memory-dir`), and no ledger was found carrying them, so the migration moved no data
  and broke no code path. A legacy in-file block is still honored, registry winning on conflict.
- **`--version` reconciles its own version declarations — all FIVE of them.** SKILL.md
  frontmatter, `.claude-plugin/plugin.json`, the newest changelog heading, the README's
  shields.io badge cache-buster, and the README's `**Maturity:**` bullet are now compared;
  `--version` reports `versions_in_sync` + `declared_versions`. The manifest had been stale at
  2.1.0 while everything else read 2.6.0. Only sources that actually declare a version vote (a
  manual install with no manifest is not drift; an unparseable manifest or a README lacking both
  markers degrades rather than crashing), and drift is **advisory, exit 0** — it misreports what
  is installed but, unlike a missing companion file, does not break the router. The README
  patterns are anchored to the badge URL and the literal `**Maturity:**` bullet, so prose
  mentioning `v1.0.3` or "upgrading from 2.4.0" is not mistaken for a declaration.
  ⚠️ The first cut of this check covered only three sites; bumping to 2.7.0 still needed a
  hand-grep of the README to catch the other two — a check that covers *most* declaration sites
  leaves the release manual, which is the failure it was built to prevent.

⚠️ **Known remaining gap:** the version check compares strings across declaration sites; it
cannot catch a changelog entry that *describes behavior the code does not implement*. That was
the shape of the two `verify` gaps above, and it needs semantic comparison rather than string
equality. Unautomated on purpose — noted here rather than left implicit.

### v2.6.0 — `verify`: catch a detail-block pointer that leads nowhere (2026-08-13) · minor

New check, `warn` severity, no new flag. Additive: existing `verify` behavior for every other
check is unchanged.

- **`detail-pointer`** flags a row whose Finding or Status cell contains `detail block
  **<ID>**` (either the canonical `→ see detail block` phrasing `row_budget.py` writes, or the
  shorter `→ detail block` form) when no matching `- **<ID>** -` bullet exists under any
  `### Detail - <section>` heading in the file. The inverse (a bullet with no pointer) is
  reported informationally, not counted as a finding — usually just a row written with full
  detail from the start.
- **Origin:** found on the same real row this whole v2.2-2.5 arc traces back to. Stuffolio's
  A65 row read `→ detail block **A65**`, but no `**A65**` bullet existed anywhere in the file's
  Detail sections — the row's entire 3,707-character history was still sitting in the table
  cell, the exact shape the char-budget check exists to catch, except the pointer made the row
  LOOK already-split when it wasn't. Nothing before this checked that a stated pointer actually
  resolves.
- **Now load-bearing for `/unforget show`, not just cosmetic.** `show`'s Fix field reads the
  LAST dated entry in a row's Detail bullet as its source of truth (v2.5.0, above). A dangling
  pointer means `show` silently degrades to "no detail history on file," quietly losing the
  richest part of its own output with no signal that anything was missing. This check is what
  makes that failure visible instead of silent.
- **`warn`, not `error` — deliberately, unlike char-budget's hard-threshold escalation.** A
  dangling pointer doesn't itself prove the row's rating columns or `@status` token are wrong;
  gating `archive`/`promote` on it would need real field data first, the same caution that kept
  the char-budget hard threshold at 4x rather than 1x.
- **No auto-fix.** Unlike char-budget overflow (which `verify --fix` splits fresh), a dangling
  pointer's right remedy depends on WHY it's dangling — deleted content, a moved section, a
  typo'd ID — which a mechanical fixer can't distinguish. `verify` reports it; a human decides.
- Full spec: `reference/verify.md` § The `detail-pointer` check (§4f).

### v2.5.0 — `/unforget show`: one-row synthesis instead of the full history dump (2026-08-13) · minor

New subcommand. Read-only, additive, no change to on-disk format or any existing command.

- **`/unforget show <ID>`** renders three fields for ONE row: Finding (current-state, not
  history), Impact (why it matters left as-is), Fix (what closes it, or the specific
  verification step still owed for a `done-unverified` row). Deterministic extraction, not a
  per-call model summary: Finding/Impact come from the row's own table cells; Fix comes from
  the LAST dated entry in the Detail block, which the row-length discipline's §2b append rule
  already guarantees is the current state (history is appended, the cell's status is REPLACED
  to latest) — `show` leans on that existing invariant rather than adding new logic to find
  "what's current." No caching; recomputed fresh every call, same anti-staleness principle as
  the char-budget and view-mode work above.
- **`--full`** prints the synthesis, then the complete raw Detail-block history verbatim below
  it — the escape hatch for when the full accreted narrative (a reversal, a postmortem) is
  actually wanted. Nothing is ever hidden from the file, only from the DEFAULT view; same
  non-negotiable as the row-length split's "moves history, never deletes it" rule, applied one
  level up.
- **Markdown is the baseline everywhere**, per this skill's own stated portability goal ("works
  fine in any editor, on GitHub, in Linear... other AI assistants" — § Compatibility notes).
  Nothing about the default `show` output depends on any rendering capability beyond stdout.
  **Carries its own Algorithm fallback** (`reference/commands.md` § `/unforget show` §
  Algorithm fallback), same as every other non-trivial command in this file — table/string
  extraction only, no ranking or cross-row logic, so the fallback is a close mirror of the
  preferred path rather than a simplified approximation.
- **Interactive card presentation is optional and environment-gated, never a silent swap.**
  Where a richer surface exists (e.g. Claude's Artifact/widget rendering), `show` may OFFER a
  click-through card view of the same three fields — explicitly opt-in, generated from the same
  deterministic extraction (no separate logic, no separate drift risk), and it degrades to
  nothing (not to an error) anywhere that capability is absent.
- **Deliberately does not touch `list`'s rating table.** Comparing rows (Urgency/ROI/Risk
  across many) and reading one row deeply are different tasks — the interactive view carries no
  rating columns and is not meant to answer "what's next" (that stays `list`/`--view=next`'s
  job). Extending this pattern to a multi-row interactive `list` is a real design question
  flagged as explicitly out of scope for this version, not assumed as a natural follow-on.
- **Origin:** a live demo built from Stuffolio's own open rows, prompted by "these summaries
  take up a lot of vertical space — what if selecting a row is when a brief description
  displays, instead of the list itself." The follow-up question ("would we lose the 11-column
  table?") is what drew the comparison-vs-reading distinction this design rests on: no, because
  they were never the same job.
- Full spec: `reference/commands.md` § `/unforget show` (including § Interactive presentation).

### v2.4.0 — `list --ledgers=` / `--all-ledgers`: opt-in cross-ledger reads (2026-08-13) · minor

Additive, backward compatible: `/unforget list` with no scope flag is single-ledger, unchanged.

- **`--ledgers=<names>` / `--all-ledgers`** union rows from sibling ledgers already declared in
  the registry (`role`/`axis`/`parent`/`death` per `reference/registry.md`) — no new registry
  field, and no globbing for stray `*UNFORGET*.md` files. A name not present in the registry is
  an error, not a silent skip.
- **Default stays opt-in, by design decision, not just default caution.** The alternative
  (auto-union every discovered ledger file, narrow with a flag) was considered and rejected: it
  would make `branch`'s side effect silently change tomorrow's `list` output with no flag
  touched, and it would surface files the registry exists specifically to avoid losing track of
  or confusing with real ledgers.
- **Three safety levels, not one blanket "combine":** reading (`--view=all/open/done/split`) is
  a safe, unconditional union — output gains a Ledger column whenever more than one ledger is in
  scope. Ranking (`--view=next --all-ledgers`) is axis-aware: an `axis:actor` sibling
  (a different human's work, e.g. a project's TERRY-only ledger) or an `axis:lifespan` sibling
  (has a `death` condition — meant to disappear) is never presented as an undifferentiated top
  pick; the source ledger is always named, and an actor-scoped top result gets an explicit
  best-non-actor-scoped alternative alongside it. Writes (`archive`/`edit`/`promote`) are
  entirely out of scope for these flags — they keep operating on the one ledger they're pointed
  at, same as today.
- **Origin:** a follow-up to the `--view=`/`--group-by=` work above, prompted by "would a user
  choose or combine which ledgers to work from?" The axis-aware ranking rule specifically
  guards against the failure a blind cross-ledger `--view=next` would invite: surfacing a row
  scoped to a different actor or a dying sprint ledger as if it were a permanent, generally
  actionable "next," which would misrepresent exactly the separation `branch`'s three axes
  (`reference/branching.md` §2) were designed to preserve.
- **Algorithm fallback** for `--ledgers=`/`--all-ledgers` is covered in the SAME fallback
  paragraph as `--view=`/`--group-by=` (see v2.2.0 entry below) — one combined recipe for all
  three `list` extensions, not a separate one per flag.
- Full spec: `reference/commands.md` § Multi-ledger scope (under `/unforget list`).

### v2.3.0 — char-budget hard error + write-time budget offer at `edit` (2026-08-13) · minor

- **`char-budget` escalates to `error` past a hard threshold** (default 4x the soft budget,
  1600 chars; new `--char-budget-hard` flag). Previously `char-budget` was `warn` at every
  size, so a row could sit at any length indefinitely without ever blocking `archive`/`promote`.
  **Origin:** a real ledger (Stuffolio, 2026-08-13) carried a row at 3,707 chars — 9x the 400
  soft budget — through repeated ship cycles; its accreted "RESOLVED" / "still owed" / "prior
  arc" history (never migrated to the detail block that already existed for it) directly caused
  a session to misread the row's current status. The lossless split (`verify --fix`,
  `scripts/row_budget.py`) already existed and already worked; what was missing was a severity
  that made using it mandatory before shipping, not optional. Applies to v1 (tokenless) ledgers
  too — the failure this catches doesn't depend on `@status` tokens being present. Full spec:
  `reference/verify.md` § Char-budget severity escalation.
- **`/unforget edit` now offers the split at write time**, not just reactively at the next
  `scan`/`verify` — checked once per status-changing edit, right after the change is applied,
  only when the edit CROSSES the soft-budget threshold (not re-offered on every subsequent edit
  to a row already over budget). Advisory, same shape as the existing companion-skill handoff:
  easy to decline, never blocks the edit itself. Catches the bloat where it's actually created
  (one status change at a time) instead of only where it's later discovered. Full spec:
  `reference/commands.md` § Budget check at write time (under `/unforget edit`).

### v2.2.0 — `list --view=` / `--group-by=`: named row-selection modes, orthogonal grouping (2026-08-13) · minor

Additive, backward compatible: new opt-in flags, no change to the default `list` output or the
on-disk file format.

- **`--view=<all|open|done|split|next>`** picks which rows show. `all` is today's unchanged
  default (one table, everything). `open`/`done` are named equivalents of filtering to just the
  Open or Completed bucket — the common-case spelling for "what's left" / "what shipped."
  `split` renders both as two headed tables in one output (with counts, so the reader doesn't
  count rows by hand). `next` skips the table entirely and returns one recommended row plus a
  one-line reason, ranked by a composite of ship-risk (Target × Urgency × Risk:No-Fix),
  closest-to-done (a `done-unverified` row needing only a verification step outranks one needing
  new code, all else equal), and ROI — the dominant factor is named in the reason so the pick is
  inspectable, not a black box, and ties break toward lower Fix Effort.
- **`--group-by=<target|section|none>`** is the orthogonal axis: controls how the rows `--view`
  selected are grouped/sorted, never which rows are included. `target` (default, unchanged) is
  today's 🔴 THIS → 🔵 NEXT → 🟡 LATER → ⚪ SOMEDAY grouping. `section` groups by Paused
  Plans / Session Spillover / Audit Findings / User-Reported instead — combined with
  `--view=split` this produces one Open/Completed pair per section. `none` is a flat
  Urgency-sorted list for piping elsewhere.
- **Status classification** (all `--view` modes) is via `parse_status.py`'s existing
  `archivable` field — `open`/`in-progress`/`blocked`/**`done-unverified`** count as Open,
  `done-verified`/`withdrawn` count as Completed. **`done-unverified` staying in Open, not
  Completed, is the load-bearing rule across every mode** — code-written-but-not-proven is
  still open work by this skill's own status tiering, and `--view=next` explicitly flags when
  the top pick is a verification step rather than new code so it doesn't read as "start from
  scratch." Legacy tokenless rows use the same loose word-status mapping `--status` already
  applies; unclassifiable rows land in an **Unparsed** heading (`split` mode) rather than being
  silently dropped into either bucket.
- **Origin:** a live 61-row ledger, read start-to-finish by an agent asked for "what's open,"
  under-reported by 18 rows on the first pass, then separately misread a row's *current* status
  from its own history narration (a row that had gone open → fixed → regressed → fixed again
  read as still-open from the prose alone, even though its token was `done-verified`).
  Re-deriving "open vs. done" by eye from one merged, sorted-by-Target table is exactly the
  failure mode `@status` tokens exist to prevent (see `reference/status.md`). The two-axis
  design (rather than a single `--split` flag, the first cut of this feature) came from a
  follow-up ask: separate "which rows" from "how grouped" so open-only, done-only, combined, and
  a future grouping request don't each need their own bespoke flag.
- **Composes with existing filters** (`--target=`, `--section=`, `--stale`, `--age=`); a
  `--view=<mode>` combined with a bucket-picking `--status=<value>` is redundant, so `--status=`
  wins if both are passed.
- **Carries an Algorithm fallback** (`reference/commands.md` § `/unforget list` § Algorithm
  fallback) — every existing command spec in this file has one and these flags initially didn't;
  added so a Python-unavailable environment (or a human without this skill loaded) has a written
  recipe for `--view`/`--group-by`'s logic, not just the base filters `list` already covered.
- **Storage untouched by design.** UNFORGET.md stays one file, one table per section — see
  `reference/commands.md` § View modes for why splitting the file itself would work against this
  skill's "single source of truth" premise.
- Full spec: `reference/commands.md` § View modes and § Grouping (under `/unforget list`).

### v2.1.0 — quoted status tokens no longer hijack a row's status (2026-08-11) · minor

Bug fix, backward compatible, but a **behavior** change in the parser — hence minor, not patch.

- **`parse_status.status_cell` now scans last-cell-BACKWARD.** It scanned first-forward for
  the first cell carrying an `@status:` token, and Finding precedes Status. A row that quoted
  a token illustratively — rows documenting the format do this, and so does any row citing a
  sibling row's state — had the QUOTED token silently become its status for `list`, `archive`,
  and the release gate. Found on a live ledger 2026-08-11: an `open` row citing a closed
  sibling parsed as `done-verified` and failed the gate. Backward scanning returns the real
  Status cell in every layout the format allows, including with the optional `1-Star Risk`
  column appended (it carries no token). Regression-tested both directions.
- **New `quoted-status-token` warning (warn, not error).** The parser fix keeps the tool
  correct, but a quoted token still corrupts the `grep -c` reading that ledger docs commonly
  prescribe for humans. Fires at write time and names the offending token.
- **Contradiction messages now point at the quote.** When a row both contradicts and quotes a
  token, the bare "token says X but narration says Y" sent authors to edit their prose — the
  innocent half. It now names the quote as the likely cause.
- **`FILE_CITE_RE` no longer matches ordinary prose.** `[\w./-]+\.\w{1,5}` counted `e.g`,
  `i.e`, and decimals like `0.50` as file citations, inflating `stale-recipe` warnings and
  training users to ignore the check. Now requires a path separator or a known source/doc
  extension. Measured on a 3-ledger installation: 33 → 27 warnings on the worst file.

### v2.0.3 — contradiction false positives (2026-07-31) · patch

Bug fix only, backward compatible. The §1b contradiction check matched its phrase list
as bare substrings, which fired on ordinary prose. Three classes found in the field:

- **`"still open"` matched a VERB phrase.** "viewers can still open + view detail" — a
  sentence about a UI affordance — was read as "this row is still open," contradicting its
  own `done` token. Now distinguishes the adjective (clause-final: "the issue is still
  open") from the verb (takes an object or conjunction: "still open the sheet", "still
  open + view"). Only the adjective contradicts.
- **`"blocker"` matched its own negation.** "not a blocker" was read as "is a blocker."
  Negation-aware now (`not` / `never` / `no longer` / `isn't` / `wasn't` within two words).
- **`"unverified"` matched the row's own `@status:done-unverified` token.** The narration
  is stripped of `@status:`/`@verified:` tokens before scanning, so a token can no longer
  be read as prose about itself.

Matching is also word-bounded now, so a phrase inside a longer word no longer fires.

**Why this mattered.** A false contradiction sets `archivable` to False, so the row is held
out of `archive` indefinitely while a human is sent to reconcile a real sentence against a
conflict that never existed. On the source installation it produced a phantom 5th error over
a ledger whose true error count was 4.

8 regression cases added to `tests/test_row_visibility.py` (4 false-positive shapes, 4 real
contradictions that must still fire), verified to fail against the old matcher.

### v2.0.2 — release-gate false negative (2026-07-31) · patch

Bug fixes only, backward compatible. A first-ever `verify` run against a mature
three-ledger installation found that the row-id pattern was matching too little, and that
rows it missed were invisible to **every** check in the lint:

- **`ROW_ID_RE` accepted at most one leading letter and no suffix.** Real ids skipped in the
  field: `A48a`/`A48b` (a finding split into sub-rows), `MI-08` (a hyphen-prefixed sibling
  ledger), `**S12**` (bold-wrapped). Consequence: two 🔴 THIS ship-blockers were excluded
  from the release gate, which reported **2 blockers over a ledger holding 4** — and
  reported it as a clean number. An entire sibling ledger reported `rows_checked: 0` while
  appearing healthy. Widened to an optional 1-3 letter prefix (optional hyphen), digits,
  optional letter suffix, optional bold. Strictly wider: every previously-matching row still
  matches, bare-numeric ids still work, headers and separators still correctly do not.

- **New check 10, `cell-count`.** Flags a row whose cell count differs from its table's
  declared header width. The cause is nearly always an unescaped `|` in cell prose (a
  `grep 'a\|b'` recipe, a regex alternation), which silently shifts every positional column
  read past it — a status token can land in a rating cell. Error severity. Width is tracked
  per-table, so a 10-column section and a 5-column sprint table coexist without false
  positives.

- **Regression bench.** `tests/test_row_visibility.py` (23 assertions) covers the id grammar
  positively and negatively plus the cell-count check, builds its own fixture, and is wired
  into `tests/run.sh`. The shared fixture project exercised none of these id shapes, which is
  precisely why the bug survived to production.

### v2.0.1 — column-layout robustness (2026-07-26) · patch
Bug fixes only, no new features, backward compatible. A refreshed example that finally
exercised the format's own optional/variable columns surfaced a family of positional
table-cell reads that broke when the column layout wasn't the Standard 10:

- **Status was read by position, not content.** `parse_status.status_cell` (and its copies
  in `verify_ledger`/`row_budget`) took the *last* table cell as Status — so an appended
  `1-Star Risk` column made the risk strip get read as the status, silently breaking
  `list`/`archive`/`verify` (zero tokens found). Now the Status cell is located by the cell
  carrying the `@status` token; the three copies are consolidated into one.
- **Finding was read as a fixed index.** `finding_cell` used `cells[2]`, which is *Urgency*
  under the **Compact** preset (that preset drops the Target column). Now a single
  preset-aware locator (detects the Compact `**🔴 THIS · …**` badge) that both call sites
  delegate to. `target_is_this` hardened the same way.
- **The `verify --fix` / `row_budget split` path** (`build_index_row`) read Finding/Status
  by fixed index; now by content, so a split of a 1-Star-column row preserves the risk
  strip and bounds the real Status.
- **`branch` wrote a fixed 10-column pointer row.** Now `build_pointer_row` derives the
  column set from the parent's actual header and places content by column name, so a
  Lean/Compact/Continuous/1-Star parent gets a correctly-shaped pointer row.

All found via `/bug-echo` on the first fix; each fix reproduced before and after, with
regression guards added to the test suite (proven to fail if the fix regresses). The
refreshed `examples/UNFORGET.md` now shows format v2 (real `@status` tokens, a
`done-unverified` owed row, a lossless split) plus the optional `1-Star Risk` column.

### v2.0.0 — the format-v2 milestone (2026-07-26) · **the eight-phase design build, complete**
**A milestone, NOT a breaking change.** The major bump marks scope, not incompatibility: every v1
ledger keeps working untouched, no migration is forced, and the skill reads and writes both v1 and
v2. What earns the `2.0.0` is that this is a categorically more capable tool than v1.0 — eight
phases (shipped incrementally as v1.1.0 through v1.6.0, now tagged together as v2.0.0) added the
whole format-v2 layer: **structured `@status`/`@verified`
tokens** (a row can't contradict itself; a "done" isn't done until it's verified), a **registry**
(where every ledger lives + git posture + policies), the **`verify` integrity lint** (gates
archive/promote), the **deferral gate** (trivial tripwire + why-not-now + session accounting), the
**`branch` command** (atomic child ledgers), **onboarding wiring** (a maintained CLAUDE.md recall
block + drift reconciliation), **row-length discipline** (bounded index rows + lossless splits), and
**companion skill handoffs** (below). Backward compatible throughout; a v1 (tokenless) ledger is
never blocked by any v2 check.

The final phase, companion skill handoffs: unforget recommends OTHER skills at earned ledger
transitions — function-based, not skill+URL hardcoded through trigger points, so a companion link
rots in ONE place (the manifest), never twelve.

- **Five fixed functions** (`reference/skill-handoffs.md`): `post-fix-sibling-scan`,
  `ship-risk-scoring`, `audit-reverify`, `forward-bug-hunt`, `verify-against-reality`. Each fires
  at a specific ledger transition and names the earned reason — never a generic "you might like
  these skills" footer.
- **One global manifest** (`~/.claude/unforget-companions.md`, `scripts/companions.py`): function →
  skill → invoke → url, the ONLY place a companion URL is written. Projects inherit it. Ships a
  default mapping the author's skills, **disclosed at init** (overridable in one place; unforget
  works with no manifest at all).
- **Install-state detection by INVOCABLE NAME, never a dir find** (the one-star-risk lesson —
  `one-star-risk` is invocable but has no dir of that name). Three states: installed → run the
  command, no URL; not-installed → one soft pointer with the manifest URL; unset → say so, invent
  no URL. `verify` gains a rot check for entries neither installed nor reachable.
- **Governance:** at most once/function/session; a **trivial close fires nothing**; advisory,
  never blocking, and never a way to *defer* the scan (a handoff means do-it-now-while-context-is-hot).
- **Reconciled** the pre-existing inline `/radar-suite`+`/bug-echo` closure block (which hardcoded
  two URLs and detected installs by directory name) into this function/manifest system across
  `edit`, `promote`, `deferral-gate`, and `verify`.

With Phase 8 the **v1.1 design build is complete** — all eight phases (status tokens, registry,
verify lint, deferral gate, branching, onboarding, row-length, companion handoffs) shipped.
Backward compatible throughout: every feature degrades cleanly on a v1 ledger.

### v1.5.0 — row-length discipline (2026-07-26) · format v2
Phase 7 of the v1.1 design build: the **row-length rule** that keeps a ledger Readable. A row is a
one-line INDEX; history/context/verification narration belongs in a detail block, not fused into an
ever-growing Finding or Status cell. The 2026-07-25 failure was a ~155KB ledger with multi-KB rows
whose Reads truncated and *misled* the reader — a bounded index prevents exactly that.

- **The two-part row** (`reference/format.md` § Row-length discipline). The table row carries a
  compact index (a one-line finding summary + the `@status`/`@verified` tokens + a one-line
  status); the unbounded content lives in a `### Detail - <section>` bullet. History is **appended**
  to the block, never grown in the cell.
- **`scripts/row_budget.py`.** `check` flags Finding/Status cells over the budget (default 400,
  registry-configurable via `row_char_budget`). `split` turns an over-budget row into a bounded
  index + a detail-block bullet holding the **full original content verbatim** — and returns
  `lossless:true` only when every character is provably preserved, **refusing** otherwise. The hard
  rule: the budget MOVES history to the block, it NEVER deletes it.
- **Wired:** `scan` gains the char-budget lint; **`verify --fix`** offers the split for char-budget
  findings *only*, per row, with approval (the one integrity finding safe to auto-resolve because
  it's mechanical and lossless-verifiable). `verify` with no flags stays read-only exactly as before.

Backward compatible: the rule flags legacy over-long rows but never blocks on them; a split is
always offered, never forced, and only ever moves content — a legacy ledger keeps working untouched.

### v1.4.0 — onboarding, registry wiring, and the maintained recall block (2026-07-26) · format v2
Phase 6 of the v1.1 design build: `init`/`import` now write and reconcile the two persisted
surfaces the whole system depends on — the **registry** and the **maintained recall block** — so
nothing the skill relies on lives only in memory (the through-line of the onboarding design). This
is the fix for the 2026-07-25 split-brain (ledgers stranded in a parallel tree) and stale-pointer
(a CLAUDE.md index that described an old layout) failures.

- **Onboarding questions** (`reference/init.md`). `init` adds the **git-posture** question (split /
  committed / ignored — split recommended, and the skill writes the `.gitignore` rules itself,
  incl. ignoring the ephemeral `.unforget-session.json` and `.unforget.json` cache), and upgrades
  the recall question to **maintained / manual / none**. It writes the registry + the two policy
  defaults (Policy 1 deferral, Policy 2 multi-axis) at the end.
- **The maintained recall block** (`reference/init.md`, `scripts/recall_block.py`). A
  marker-delimited Deferred Work Index in CLAUDE.md/AGENTS.md, rebuilt from the registry by
  init/import/branch so it can't rot — rewriting only between its markers, never the user's
  content. `branch` now updates it as a **fourth atomic artifact** (rolls back with the other three
  on any write failure).
- **`import` drift detection** (`scripts/import_drift.py`). Reconciles the registry against reality
  — **registered-but-missing** (error), **found-but-unregistered** (the stranded-parallel-tree
  check), **posture-mismatch**, and **stale-recall**. Read-only; reports, you fix.
- **Migration for already-messy projects** (`reference/init.md` § Phase 6b, `reference/surfaces.md`
  § non-standard locations). `init` ASKS for out-of-repo ledger locations (rather than a disk-wide
  scan), proposes consolidation, and **verifies byte-identical before removing any original** — the
  one-way-door discipline for not losing a ledger during a move.

Backward compatible: all of it is v2; a v1 ledger keeps working, and a project with no registry
just gets the pre-v2 behavior (branch stays reachable via the parent pointer, no recall
maintenance).

### v1.3.0 — branching + the `branch` command (2026-07-26) · format v2
Phase 5 of the v1.1 design build: the **branching model** and an atomic `/unforget branch`
command. The default is still NOT to branch — most deferred work is a row or a section. A new
ledger is justified only when work differs from the parent on one of three axes.

- **The three axes** (`reference/branching.md` §2): **actor** (a different *human* acts on it —
  earns a file even at identical discipline, that's what a `TERRY-UNFORGET` is; a machine/
  automation actor does NOT — that's a Target value or tag), **lifespan** (a sprint — earns a
  ledger only when paired with a *different discipline* like a cap/eviction, not a plain
  time-box), and **domain** (a different repo/subject). Plus the decision cascade (§3) and the two
  placement policies (§2.5).
- **The atomic `branch` command** (§8, `scripts/branch_create.py`). Creating a child does three
  things **together, or none** — scaffold the child header (axis, discipline, parent back-pointer,
  death condition if lifespan), write the parent's single pointer row (never a copy of child
  rows), and register the child. A failure on any one rolls the others back — no half-branched
  state. That structural atomicity makes the 2026-07-25 split-brain (a child the parent/registry
  lost track of) impossible. Guards refuse rather than half-create: a duplicate name, a lifespan
  child with no death condition, or an unconfirmed non-human actor.
- **Auto-suggest on a repeated pattern** (§6). `add`/`import` *offer* a branch — never branch
  unilaterally — only when the cascade lands on "new ledger" for ≥2 related items, naming the
  pattern seen. One item never triggers it. This is how an emerging track gets noticed instead of
  silently accumulating.

Backward compatible: `branch` writes v2 children and reads the registry; on a project with no
registry, register the parent first. The recall block still points at the canonical index; a
child is reachable via the parent's pointer row (the marker-delimited recall-block writer that
would add a per-child pointer line is Phase 6).

### v1.2.0 — deferral gate (2026-07-26) · format v2
Phase 4 of the v1.1 design build: the **deferral gate**, which fires at `/unforget add` — the
moment work is about to become a deferred row. It targets *deferral-laundering*: a row looks
identical whether it was deferred for a good reason or because deferring was frictionless and
self-flattering. The gate makes deferral cost something and leave an auditable record.

- **Trivial tripwire** (`reference/deferral-gate.md` §2). A would-be row that is Fix Effort =
  Trivial AND Blast Radius = ⚪ 1 file is redirected to **do it now** — scope doesn't gate it
  (out-of-scope trivial → do it and log a one-line report). A trivial-but-**destructive** change
  (deletion, force-push, prod deploy) is the exception: it routes to needs-approval, never
  auto-done. Trivial ≠ safe.
- **"Why not now?" allow-list** (§3). Everything that clears the tripwire must name one of four
  deferral reasons — `user-decision`, `scaffolding`, `scope`, `external-block` — recorded in the
  row as `Deferred because: <tag>` so a later reader (or `scan`/`verify`) can check whether it
  held up. No valid reason → do-now is the default, not a row.
- **Session defer/fix accounting** (§4, the load-bearing backstop). A per-session tally surfaces on
  `list` and at session end — `2 fixed inline · 7 deferred (reasons: …)`. A defer-heavy ratio
  (default ≥ 3× fixed) raises a gentle, **advisory-never-blocking** flag. The linguistic gate can
  be gamed per row; a ratio can't — this half is why the gate is honest, not decorative.
- **`scan` trivial-staleness cross-check** (§4d). A Trivial row that has survived ≥N sessions
  un-done is flagged as a near-certain "should've just done it" — how the pattern is learned over
  time, not just caught in the moment.
- New `scripts/defer_tally.py` (tripwire routing + tally math; writes the ephemeral, git-ignored
  `.unforget-session.json`) and `reference/deferral-gate.md`. Thresholds (`ratio_flag_threshold`,
  `stale_trivial_sessions`) and strictness (`policy_deferral`, default `aggressive`) are read from
  the registry. Backward compatible: the gate helps on a v1 ledger and never blocks the write path.

### v1.1.0 — status tokens, registry, verify lint (2026-07-26) · format v2
The first implemented slice of the v1.1 design (Phases 1–3 of the build plan). Introduces
**format `v2`** (the skill reads/writes both v1 and v2; v1 ledgers keep working untouched).
Every feature traces to a real failure seen while running the skill on a large, long-lived
ledger — not a hypothetical.

- **Structured status tokens** (`reference/status.md`, `scripts/parse_status.py`). A row's status
  is now a machine-readable `@status:` token (`open` / `in-progress` / `done-verified` /
  `done-unverified` / `blocked` / `withdrawn`) that tools read instead of parsing prose — so a row
  can no longer contradict itself. `done-unverified` is a first-class "done-but-owed" state.
- **Verification tier** (`@verified:` = `code` / `device` / `user` / `session-claimed`).
  `done-verified` requires `device` or `user` (or `code` with a note); **`session-claimed` can
  never back `done-verified`** — a claim is not a verification.
- **Registry** (`reference/registry.md`, `scripts/registry.py`). A re-read source of truth for
  where ledgers live and the persisted git-posture / policy settings, in a marker-delimited block
  in the ledger `README.md` (canonical) with an optional `.unforget.json` cache. If the two
  disagree, the README wins.
- **`verify` / doctor lint** (`reference/verify.md`, `scripts/verify_ledger.py`). A new read-only
  subcommand that catches contradictions, unproven/`session-claimed` "done", unknown status
  values, cell bloat, stale verify-still-open recipes, and registry drift. It **gates
  `archive`/`promote`**: an error-severity finding blocks a ship or relocation decision.

**Archive & release invariants:** `archive` now moves only a *clean* `done-verified` (valid tier,
no contradiction) or `withdrawn`, and holds `done-unverified`. A 🔴 THIS row counts as a release
blocker unless it is cleanly `done-verified` or `withdrawn`.

**Backward compatibility:** a v1 (tokenless) ledger produces no errors — the v2-only features
simply don't apply until the file is upgraded to v2. No big-bang reformat; rows gain tokens as
they're touched.

### The v1.1 design build is complete
All eight phases have shipped: status tokens (P1), registry (P2), verify lint (P3), deferral gate
(P4), branching (P5), onboarding/recall wiring (P6), row-length discipline (P7), and companion
skill handoffs (P8). The five `DESIGN-*.md` documents that specified this build are now fully
implemented. Future work is v1.2+ (see the deferred list in earlier design notes).

### v1.0.4 — docs (2026-07-26)
Documentation only, no behavior change: recorded the v1.1 design pass as a changelog entry and a
forward-looking README section. Patch bump so existing installs picked up the updated docs.

### v1.0.3 and earlier
Shipping skill: init / add / edit / import / list / scan / archive / promote / `--version`, the
10-column rating format, the format-version contract, and the `scripts/*.py` deterministic
helpers. This is the implemented baseline the v1.1 design builds on.
