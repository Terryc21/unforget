# HTML ledger reports

Use `/unforget report` (or `/unforget list --html`) when the user wants a standalone,
ranked HTML table of ledger work. Natural-language requests such as “make an HTML
report of release blockers” invoke the same workflow. This is a presentation mode,
not a new ledger or a change to the default chat `list` behavior.

In Codex, invoke `$unforget report` or `$unforget list --html`. In Claude Code,
use `/unforget report` (plugin: `/unforget:unforget report`). Both follow this same
workflow and run the same generator. Resolve helpers from the loaded skill
directory, not the project working directory. See `reference/runtime.md` for tool
and path conventions; no host-specific preview tools are required.

## Defaults and user choices

An unqualified HTML request produces **unfinished work from the current canonical
ledger**, sorted by **release blocker → urgency → user impact**, with source details,
search, filters, sortable columns, light/dark mode and printing. Unfinished includes
open, in-progress, blocked, done-unverified and ambiguous legacy states. Verified
completion and withdrawn rows are excluded. Other ledgers require explicit scope,
a clearly established project-wide request, or the user's chosen all-ledger option.

Resolve choices in this order: explicit current request, accepted conversation
choices, then these HTML defaults. Existing terminal-list preferences do not
silently narrow an HTML report (e.g. a saved spillover-only filter). Do not rewrite
preferences unless asked to save a default.

If the user requests options or customization without specifying the outcome, ask:
**“What should the HTML table show?”** Offer **Unfinished work (recommended)**,
**Release blockers**, and **Custom scope and ranking**. With no preference provided,
use the default; do not delay a clear request with an interview. For custom scope,
ask only for missing choices that materially change the result, in the user's words:
which ledgers/items, which work statuses or release targets, and what should rank
first. Examples: “only my device checks,” “all ledgers, high urgency,” “small fixes
first,” “include completed work,” or “privacy items ranked by user impact.” Honor
natural-language criteria even when they are not dedicated script flags: resolve
and inspect the exact matching rows, then use a supported filter or an explicit
`--id` selection. Explain judgment-based matches; do not silently replace the query.

Optional controls include ledgers, sections, status, target, urgency, search text,
ordered sort criteria, visible columns, title and output path. Exact status filters
supersede the broader view. Choices apply to this report only. `--sort` specifies
precedence, not an opaque weighted score; state the order in the report.

## Build the snapshot

1. Resolve actual ledger files through the README registry (canonical over the
   cache) and the established project scope. Read source files now; do not use a
   prior report's checkboxes or counts as current evidence. Preserve format-version
   handling. A future/missing format is a disclosed best-effort read, never a write.
2. Include canonical rows once, keyed by **ledger + ID**. A view is not another
   source of truth. Attach verification procedures to their canonical defect rows;
   standalone owed checks may remain separate if they own distinct obligations.
   Reconcile transferred rows, rollups and view/source conflicts before selecting
   inputs; record unresolved discrepancies instead of silently closing them.
   The helper accepts explicit files and does not automatically resolve these
   project-specific relationships. Do not feed a view plus its canonical ledger
   just to make the report larger. If a supplementary file mixes duplicates and
   genuine obligations, use reviewed `--id` / `--exclude-id` selections and
   explain exclusions with `--note`; the original path and line remain intact.
3. For release-readiness reports, run the project's current verifier and any
   documented view-drift check. Use **ship_ready / this_open**, not **gate_pass**
   alone. Explain missing coverage and integrity errors. A report filter must not
   turn a subset into a project-wide all-clear. No ASC, live service or device claim
   follows from reading a ledger. Do not invent submission deadlines or promote
   later-target items to blockers because they sound urgent.
4. Preserve original urgency, status, target, confidence and ratings. Normalize
   words, not emoji colors. Missing values are **Unrated**, not zero/None/probable.
   User-impact ratings may be sourced or estimated: if estimated, give a brief
   per-row basis. Severe = loss/privacy/core journey blocked; High = material task
   disruption; Moderate = meaningful friction; Low = limited reach/polish;
   Indirect = internal work. Leave uncertain impact Unrated. `blocked` is a work
   dependency; only an unresolved THIS commitment is a release blocker.
5. Run `scripts/html_report.py`. It reads Markdown tables by header, recognizes
   Standard/Compact/Lean and phase-ledger shapes, and rejects malformed row widths
   or duplicate IDs instead of silently omitting them. Read its warnings. Legacy
   “Fixed” alone is a completion claim; owed/partial narration keeps it unfinished.
   Ambiguous legacy states remain visible for reconciliation. Legacy semantics can
   differ by project: inspect them before relying on the automatic bucket.
6. Save to the requested path; otherwise use the workspace's normal deliverables
   directory (for example, `outputs/`). Avoid replacing an existing report
   unless requested; `--force` is for authorized refreshes. HTML is a derived
   snapshot and never a second authoritative backlog.
7. Check counts and blocker IDs against the selected sources; open the HTML and
   exercise search, blocker/status filters, sorting/reset and expanded details.
   Inspect desktop and narrow layouts when a browser is available. Otherwise
   disclose that visual verification was unavailable. Link the final HTML and
   report the included rows/blockers and any material coverage limit.
8. **Open the report for the user** once it is written and checked, in their default
   browser: `open "<path>"` on macOS, `xdg-open "<path>"` on Linux, `start "" "<path>"`
   on Windows. The page is interactive (search, sort, filters), so a full browser is
   the default. Opening is read-only and needs no confirmation. Then say where the file
   lives, so it can be reopened later.
   - **Skip it** when the user said not to open it, when the run is unattended (CI, a
     scheduled job, no display), or when the command is unavailable. Say the report was
     not opened and give the path.
   - **A host's own preview pane** (for example, a desktop app's file viewer) is an
     optional extra, not a replacement: some panes only open files inside the session's
     folders, and a report saved elsewhere shows an error there. Use the pane only for a
     report saved where the pane can open it.

## Helper usage

Paths below are examples. Resolve the helper relative to this skill directory.

```sh
python3 scripts/html_report.py --file /project/Documentation/Ledgers/UNFORGET.md \
  --output /workspace/outputs/ledger-report.html --title 'Project unfinished work'

python3 scripts/html_report.py --file /project/Documentation/Ledgers/UNFORGET.md \
  --file /project/Documentation/Ledgers/SITE-UNFORGET.md --blockers-only \
  --output /workspace/outputs/release-blockers.html

python3 scripts/html_report.py --file /project/Documentation/Ledgers/UNFORGET.md \
  --target NEXT --urgency high --sort effort,ux,urgency \
  --columns rank,id,blocker,finding,urgency,ux,status,effort \
  --output /workspace/outputs/next-small-fixes.html

python3 scripts/html_report.py --file /project/Documentation/Ledgers/UNFORGET.md \
  --limit 10 --sort blocker,urgency --output /workspace/outputs/top-ten.html
python3 scripts/html_report.py --file /project/Documentation/Ledgers/UNFORGET.md \
  --effort trivial --effort small --sort roi,urgency --output /workspace/outputs/quick-wins.html
```

`--limit N` shows the first N rows after sorting, for requests such as "top ten most
urgent". A cap never hides a release blocker: blockers ranked below the cut are still
shown and counted, and the accounting line (below) says how many rows the limit left out. Ties
at the cut go to the lower fix effort unless `effort` is already in `--sort`. `--effort`
(`trivial|small|medium|large|unrated`) and `--roi` (`excellent|good|fair|marginal|poor|unrated`)
filter on the first recognized word of the cell, so "Small-Med" counts as small; repeat a
flag for several levels. Rows whose value has no recognizable level (for example "Done",
"N/A") are excluded by a named level, and the report counts them: rerun with
`--effort unrated` to see them, so an empty "trivial only" list is never mistaken for a
clean ledger. Blast radius is free text, so it has no filter. `roi` is also a sort key.

### Blast radius and risk columns

`--columns` accepts `blast`, `risk_fix` and `risk_no_fix`, read by header name from the
ledger's `Blast Radius`, `Risk: Fix` and `Risk: No Fix` cells (any preset that has them).
Each cell shows its level and keeps the rest of the cell as a short note (full text on
hover):

- **Risk cells** read the level word that opens the cell: Critical, High, Medium, Low,
  Cosmetic or None. A range such as "Medium-High" reads as its first word. A word later in
  the cell is not a level ("Flat, low-affordance UI" names none). The ledger's colored dot is
  dropped where a word exists, because dots vary for the same word. A cell with a dot and no
  word takes its level from the dot, and its note begins "level read from the ledger's color
  dot".
- **Blast radius** shows the size the cell opens with ("2-5" reads "2-5 files") and sorts by
  the largest number in it; a cell with no number sorts after those with one.

Empty or dash cells read **Not recorded** and sort last. All three are also `--sort` keys.

```sh
python3 scripts/html_report.py --file /project/Documentation/Ledgers/UNFORGET.md \
  --columns id,finding,status,urgency,blast,risk_fix,risk_no_fix,effort \
  --sort risk_no_fix,urgency --output /workspace/outputs/risk-view.html
```

### Status, urgency and likelihood

Status shows a plain mark and the word: ○ Open, ◐ In progress, ⊘ Blocked (red text),
◑ Awaiting verification, ✓ Verified complete (blue text), ✕ Withdrawn, ? Needs review.

Every rating level is one circle the page draws (CSS, not an emoji) beside the level word,
in four colors and never green or orange:

| Circle | Urgency and risk | Likelihood | 1-Star Risk |
|---|---|---|---|
| Red | Critical | Certain, Probable | the ledger's red band |
| Blue | High | Likely | |
| Yellow | Medium | Unlikely | Watch |
| White | Low, Cosmetic, None | Rare, Improbable | Clear (the ledger's green band) |
| No circle | Unrated | Uncertain, n/a, Not rated | n/a |

The word always carries the level; the circle only repeats it. The report's notes give the
same legend.

Likelihood shows the row's `@likelihood:` token. A row without one often rates itself in
prose ("Likelihood: Rare, mine, reasoned"); the report reads that sentence as a fallback and
labels the cell "from the row's text". It reads the sentence after each "Likelihood", skips a
level inside parentheses (it qualifies the rating rather than naming a route), and, when the
sentence names several levels, shows them all in the order written ("Improbable · Likely",
"sorted by the first"); only the first carries its band marker, so two dots never sit side by side. The row sorts by the first level, because rows write today's rating
first: picking the most likely one would rank "Improbable today; Likely once a caller is
wired" by a future state, and would drop an "uncertain" a second rater gave.
Where a token and the row's text disagree, the token wins and the cell adds "row text says
…". The fallback is for display and sorting only: the canonical likelihood, which decides
set-aside rows, stays token-only.

### Recommended order, Next N and progress

`--sort recommended` ranks rows in the order to take them on, as stated keys rather than a
hidden score: release blockers first, then target (THIS first), ready before waiting,
urgency, risk of not fixing, likelihood, then the smaller fix effort. It can be combined
with other keys (`--sort recommended,id`). `readiness` and `likelihood` are also sort keys
on their own. The page states its order above the criteria ("Order: …"), and a
**Recommended order** button (**Report order** for other sorts) puts the rows back in that
order after a column sort without clearing filters. Add the `rank` column to see positions.

The **Next N to start** quick filter shows the first N rows, in the report's order, that can
be started now: unfinished, not blocked, not waiting on verification or a dependency, and not
parked. A parked row (bare `@parked` or `@parked:likelihood`) is never suggested, even when the
report shows it; a parked THIS row still blocks release. `--next N` sets N (default 10).

### What the report left out

Above the table, one line accounts for every row the report read from its input ledgers:

> Read 895 rows from UNFORGET.md; each is counted once, under the first rule that excludes it.
> Outside this report's filters: 499 (search 499). Hidden by the view: 310 finished (show them
> with --view all). Shown: 86.

Each row lands in exactly one group, under the first rule that excludes it, in this order:
the attribute filters (`--id`, `--exclude-id`, `--blockers-only`, `--target`, `--urgency`,
`--ledger`, `--section`, `--query`); the view, or `--status`, which replaces the view; rows set
aside by likelihood; `--effort` and `--roi`; the limit. Whatever is left is shown. So the groups
add up to the rows read, but a count is not a census of every filter: a large set-aside row in
a `--effort trivial` report is counted as set aside, and `--include-set-aside` alone will not
show it, because the effort filter still applies; likewise a finished large row is counted as
hidden by the view, and `--view all` alone will not show it; nor will it show an unfinished
row set aside by likelihood, which then needs `--include-set-aside` too. So the reveal advice
always says that set-aside rules, other filters and the limit still apply. Shown rows
that are parked and waiting for you are named as part of "Shown", not added to the sum. "Rows
read" means the rows this report's reader parsed from the named inputs; `list` reads through a
different parser and can count a few more on some ledgers. The search box, dropdowns and quick
filters in the page narrow the shown rows further; the page's own "X of Y rows" counter covers
them. The stdout JSON carries the same numbers as `accounting`.

`--progress` adds a bar over the report's scope with completed rows put back in: the same
filters (search, target, section, ledger, IDs), any view, no status filter and no limit.
Done counts in full, done-unverified counts half ("proof owed"), withdrawn rows are left out,
and each row is weighted by its fix effort (trivial 0.5, small 1, medium 3, large 8, unrated
1). The bar and its key use color, an icon and a word for each part, and the page says the
weights are effort words, not hours. A filtered table can show only unfinished rows while
the bar still counts what is done. When the bar counts different rows from the table, its key
says so and states the bar's basis: every row the report's filters allow, in any status and
including set-aside rows, before `--status` and `--limit`, with withdrawn rows left out.

```sh
python3 scripts/html_report.py --file /project/Documentation/Ledgers/UNFORGET.md \
  --query 'Sync redesign' --sort recommended --progress \
  --columns rank,id,finding,status,urgency,likelihood,risk_no_fix,effort \
  --output /workspace/outputs/plan-order.html
```

### Plan steps (tags)

A plan written into the ledger as tags ("Sync redesign: closes at P3") can be read back as
plan steps. `--tag REGEX` takes each row's tag from the first capture group of REGEX,
searched in the row's cells and its detail block; `--tag-order P0,P1,P2` fixes the order
(tags not listed follow in natural order, so P2 comes before P10); `--tag-label` names the
column (default "Plan step"). This adds the `tag` column and sort key. Rows with no tag read
**Untagged** and sort last.

With `--sort recommended`, the plan's order ranks first: a plan says what comes first
better than a computed rule does, so P2 work is never listed after P5 work. With
`--progress`, each step gets its own bar under the overall one, in plan order, plus one for
untagged rows.

```sh
python3 scripts/html_report.py --file /project/Documentation/Ledgers/UNFORGET.md \
  --query 'Sync redesign' --tag 'Sync redesign(?::\s*closes at\s+|\s+)(P[0-6])' \
  --tag-order P0,P1,P2,P3,P4,P5,P6 --sort recommended --progress \
  --columns rank,id,tag,finding,status,urgency,likelihood,risk_no_fix,effort \
  --output /workspace/outputs/plan-steps.html
```

### Markers and pictographs

Markers are always the circles above. `--marker-style` and the registry key
`report_marker_style` are retired (12/05/2026): both are still accepted, so older commands
and registries keep working, but they change nothing.

Titles and cells the page shows drop pictographs found in ledger text, except three: the
stop sign, the warning sign and the check-mark button. A flag, a ship, a hand or an arm with
a skin tone, a weather picture or a colored band dot is removed, along with the joiners and
variation selectors it leaves behind and any parentheses left empty. Symbols that are text by
default, such as an arrow, a copyright sign or the star in "1★", are kept unless the text asks
for their emoji form. The raw ledger cells and detail block under each row's details are
source data and keep everything.

### Project vocabulary

A ledger whose rows use other words (T-shirt sizes, story points, "High"/"Low" ROI, usually
from older notes or another tool) maps them once in its registry block (the ledger directory's `README.md`, see
`reference/registry.md`). Example rows in the Global table:

```
| report_effort_column | Size |
| report_effort_words  | XS=trivial, S=small, M=medium, L=large |
| report_roi_words     | High=good, OK=fair, Low=poor |
```

Project words are added to the built-in ones, and a project word wins where both name the
same word. Column names are tried after the defaults. Entries that are not `WORD=level` or
name an unknown level are listed in the report's notes and not applied. The report states
when a project vocabulary was used and how many words it held. The words are kept off the
rows, so `--query` never matches them. When a filter still finds unclassified rows, its note
names the key to add.

This is a read-only translation for reports, not a second rating scale (`reference/format.md`
§ Anti-patterns): new rows still use the standard values.

When a user asks for a filter and the report counts unclassified rows, offer to map them:
show the unrecognized values, propose levels, and write only what the user confirms, with
`registry.py write --merge` (never a bare write).

`--view unfinished|all|completed`; repeatable `--status`, `--target`, `--urgency`,
`--ledger`, `--section`; `--query` searches the row's source/presentation text.
`--id` and `--exclude-id` accept repeated IDs or `filename.md::ID` keys for reviewed
custom subsets; qualify IDs when ledgers reuse them. Filters combine with AND; repeated values within a field use OR. `--section`
uses case-insensitive substring matching. Sort keys: `blocker,urgency,ux,target,
effort,roi,id,ledger,status`. Keep `id` and `finding` columns to retain source access.
Each supplied file must have a distinct filename. `--scope-note` describes scope;
repeatable `--note` records gate results, limitations and reconciliation decisions.
These notes are data, not executable HTML. Run `--help` for exact supported values.

The output distinguishes **blockers included** from **blockers in input files
before filters**. Neither is automatically the whole-project gate.

**Other ledgers in this project.** The report still reads only the files given with
`--file`, but it names the ones it left out, so a one-ledger report never reads as the
whole project. For each input's folder it lists every ledger the registry names and any
`*UNFORGET.md` file there that the registry does not name (marked **Not in the
registry**), each with its unfinished and release-blocker counts and the `--file` that
adds it. A registered file that is missing or cannot be read is listed with the reason.
Their rows are not in the report or its counts. The JSON printed on stdout carries the
same list as `other_ledgers`. It preserves
raw cells under row details, path/line citations, generation time and source hashes.
It has no external assets, scripts or network calls and no completion checkboxes
that could be confused with real ledger status.

### Rows as JSON

`--rows-json FILE` also writes the report's rows as data, for a tool that draws its own table
from a ledger without parsing the ledger itself. The rows are exactly the table's rows, in the
table's order, after every filter, the sort, the limit and any annotations. The HTML report is
still written. `FILE` must end in `.json`; it cannot be an input ledger or the annotations
file, and an existing file is replaced only with `--force`. Both documents are built before
either is written, so a failed build leaves neither behind. The stdout JSON names the file as
`rows_json` (null without the option).

```json
{
 "format": "unforget-rows",
 "version": 1,
 "generated": "2026-12-06T09:14:02-07:00",
 "criteria": {"view": "unfinished", "sort": ["blocker", "urgency", "ux"], "columns": ["id", "finding"]},
 "accounting": {"read": 9, "outside_scope": 0, "hidden_by_view": 2, "set_aside_hidden": 1, "shown": 6},
 "sources": [{"path": "/project/UNFORGET.md", "ledger": "UNFORGET.md", "sha256": "...", "rows": 9}],
 "warnings": ["..."],
 "extra_columns": ["Reviewed"],
 "rows": [{"id": "A1", "ledger": "UNFORGET.md", "rank": 1, "status": "open", "parked": false, "extra": {"Reviewed": true}}]
}
```

`criteria`, `accounting`, `sources` and `warnings` are the same values the page and the stdout
JSON report (the `accounting` above is abridged). `extra_columns` lists the added columns (see
"Added columns" below) in the order the page shows them. Every row carries these keys:

| Keys | Type |
|---|---|
| `id`, `ledger`, `source`, `section`, `finding`, `status`, `target`, `urgency` | string |
| `likelihood`, `basis`, `likelihood_text`, `onestar`, `blast`, `risk_fix`, `risk_no_fix` | string |
| `ux`, `ux_basis`, `owner`, `owner_kind`, `owner_source`, `owner_basis`, `next` | string |
| `effort`, `roi`, `verification`, `last_checked`, `check_basis`, `dependencies` | string |
| `reconciliation`, `readiness`, `readiness_basis`, `detail` | string |
| `line`, `rank` | integer (`rank` is the row's place in the report, from 1) |
| `blocker`, `completed`, `set_aside`, `parked`, `verification_owed` | boolean |
| `parked_reason` | string (`likelihood`) or null (bare `@parked`, waiting for the user) |
| `likelihood_readings`, `integrity_issues`, `notes` | list of strings |
| `original` | object: the raw ledger cells by column heading, pictographs kept |
| `extra` | object: the row's added-column values from the annotations file, `{}` when it has none |

A row may also carry `tag` and `tag_rank` (with `--tag`) and any field its annotation set,
such as `title`, `claimed_status`, `evidence_path` or `as_of`. Text is as the ledger wrote it:
the pictograph filter applies only to what the page shows. Within version 1, keys are only
added; renaming or removing a key, or changing a value's type, raises `version`. The test
`RowsJsonContractTests` in `tests/test_html_report.py` holds the format to this list.

### Optional presentation annotations

Use `--annotations /workspace/work/report-notes.json` for concise titles, actors,
next actions and user-impact estimates. Keys are `filename.md::ID`:

```json
{
  "UNFORGET.md::A230": {
    "title": "Verify restored items survive relaunch",
    "ux": "severe",
    "ux_basis": "Source describes a restored item being purged at launch.",
    "owner_kind": "user",
    "owner_source": "suggested",
    "owner_basis": "The check requires a physical device.",
    "next": "Run the documented restore and relaunch acceptance check.",
    "notes": ["Related verification procedure is recorded in V-07."]
  }
}
```

Allowed impact values: severe, high, moderate, low, indirect, unrated. An estimate
requires `ux_basis`. Annotations cannot alter status, target or blocker membership.

#### Added columns

An annotation can add columns of the user's own, such as a "Reviewed" tick or a review date,
in an `extra` object. Keys are the column names; values are a string, a number or `true` /
`false`. Write a date as a `YYYY-MM-DD` string, which sorts correctly.

```json
{
  "UNFORGET.md::A230": {"extra": {"Reviewed": true, "Review date": "2026-12-20", "Score": 3}}
}
```

The page shows added columns after the chosen `--columns`, in the order the annotations file
first uses them, and names them in its notes as page-only. A row without a value shows an empty
cell. Booleans read Yes or No. The columns sort like the others, numbers by value. `--query`
and the page's search box match their names and values. `--rows-json` carries them as each
row's `extra`.

Added columns are page data, never ledger data. The report refuses an added column whose name
matches anything the ledger records, so one can never stand in for a status, target or rating:
every row field and page column label (`Status`, `Target`, `Fix effort`, `Release gate`,
`1-Star Risk` and the rest), every column heading in the input ledgers' own tables, the
ledger's tokens (`Verified`, `Parked`, `Likelihood`, `Basis`, `Reach check`), and the usual
words for state and priority (`State`, `Done`, `Complete`, `Closed`, `Resolved`, `Priority`,
`Severity`, `Blocked`, `Blocking`). Names are compared by their letters and digits alone, so
`Fix effort`, `fix_effort` and `FIX-EFFORT` are one name, and one column must be spelled the
same way on every row. A name with leading or trailing spaces, an empty name, and a value that
is a list, an object, null or not a finite number are refused too. A refused annotation stops
the build before anything is written. No added value changes a row's status, target, blocker
membership or whether it is shown.

#### Checked claims (computed reconciliation)

An annotation can carry claims that the report checks every time it is built, so a note
that has gone stale flags itself instead of waiting for someone to notice:

```json
{
  "UNFORGET.md::A230": {
    "next": "Land after review.",
    "claimed_status": "in-progress",
    "evidence_path": ["notes/READY-A230.md"],
    "as_of": "2026-12-03"
  }
}
```

- `claimed_status`: the status the annotation was written against (`open`, `in-progress`,
  `blocked`, `done-unverified`, `done-verified`, `withdrawn`, `legacy-complete`, `unknown`).
  It must equal the ledger's current status.
- `evidence_path`: a file or list of files the annotation relies on. Each must exist. A
  relative path is read from the annotations file's folder.
- `as_of`: the ISO date the annotation was last checked. It must be no more than
  `--stale-after DAYS` old (default 3).

Each failed claim adds a reason to the row's reconciliation, after any hand-written
`reconciliation` text, such as "annotation says in-progress; ledger says
@status:done-verified". The row then counts under **Need reconciliation**, shows in the
**Needs reconciliation** filter, and cannot read as ready. Status, target and blocker
membership never change. The report's notes give the totals ("N claim(s) checked; M row(s)
need reconciliation"), and the JSON printed on stdout carries them as `annotation_checks`.
Do not carry IDs, release assumptions, source paths or ratings from one project's
ledger (or from the example above) into another project's report. The bundled asset is the reusable visual model; a user's
provided HTML can guide style without supplying current ledger facts.

### Closure integrity and effort order

Header-aware Status extraction feeds `parse_status.py`'s shared closure evaluator.
Invalid verified claims stay in unfinished scope, retain THIS blocking status, and show
integrity issues in both report warnings and source details. Filters affect included rows,
never input-wide blockers. Annotations cannot remove integrity issues. Negated or mixed
legacy states such as "Not fixed" or "Open; unit tests passed" remain unfinished.

Effort sorting treats Triv/Trivial, Sml/Small, Med/Medium and Lrg/Large identically,
case-insensitively. Unknowns sort last; generation and browser sorting use the same numeric
key, preserving the source spelling and stable ties.

## Action-oriented display and assignment provenance

The default columns are **ID · Item · Release target · Status · User impact · Who acts next · Next action**.
`--columns` can also show rank, ledger, release gate, urgency, effort, verification,
last_checked, reconciliation, readiness, likelihood, onestar, blast, risk_fix and risk_no_fix
(see "Blast radius and risk columns" and "Markers and pictographs" above). Both `likelihood`
and `onestar` show a circle and the word, such as "Rare (reviewed)" or "Watch (mid)", so color
is never the only cue. `likelihood` shows the `@likelihood:` rating with its `@basis:`.
`onestar` shows the band line of the ledger's own `1-Star Risk` cell, leaving out its strip.
An unrated row reads "Not rated" (or "n/a" when the rating is n/a). Both sort by band.
(Until 11/21/2026 both also drew a one-line bar with a star. The bars were dropped: the two
pointed opposite ways, they pushed the default table into sideways scrolling, and unrated
rows drew empty bars. The ledger itself still keeps its 1-Star Risk strip.) Original ratings, dependencies,
verification procedure, check evidence, source link/line, and ledger detail history
remain expandable. Missing information stays **Not recorded** (owner: **Unassigned**).

Summary cards show blockers across **all supplied inputs before filtering**, plus
unfinished items, verification owed, and reconciliation flags in the report.
Browser filtering never changes those counts. Action filters are **Needs me**,
**Ready to work on**, **Awaiting verification**, **Needs reconciliation**, and
**Next N to start**. Each shows how many rows it holds, such as "Ready to work on
(0)". A quick filter with no rows says why instead of a bare "No rows match": Ready to
work on, for example, explains that it lists only rows annotated as ready and points to
Next N to start, which needs no annotation.
Needs me includes suggested user assignments, visibly marked Suggested.
A reconciliation annotation signals conflicting or outdated evidence, written by hand
or computed from the annotation's checked claims; it never changes canonical status,
target, or blocker membership. Zero matches is not a
project-wide all-clear. Mobile reports display rows as readable cards.

### Project-aware identity

Read only the README registry beside each input ledger. Optional global keys:

- `report_user_name`: a name explicitly supplied for this project; no default name.
- `report_user_label`: `you` (default) or `name` for reports intended for sharing.
- `report_assistant_label`: defaults to `Coding assistant`.

Use **You** when no display name is explicitly configured. Never derive a person
from filesystem paths, account names, authorship, another project, or an example.
For multi-project input, resolve each row using its own ledger directory. CLI
`--user-name`, `--user-label you|name`, and `--assistant-label` override this report
only. Save a user-requested project preference with `registry.py write --merge`;
never overwrite unrelated settings or write a global identity default.

Assignments come first from a source Owner/Assignee/Who acts next column or an
explicit user-only marker. The helper recognizes USER ACTION/HUMAN ACTION and an
explicitly configured person's ACTION/ONLY marker. Narrow device/account/decision
phrases and implementation requests can produce **Suggested** assignments. Do not
interpret a mere mention of a person or device as responsibility. Unknown stays
Unassigned. Use annotations for context requiring judgment:

```json
{
  "UNFORGET.md::A1": {
    "owner_kind": "user",
    "owner_source": "suggested",
    "owner_basis": "The check needs the user's physical device.",
    "next": "Run the documented restore and relaunch check.",
    "verification": "Device test: restore, relaunch, and confirm the restored item remains.",
    "verification_owed": true,
    "dependencies": "A build containing the fix."
  }
}
```

`owner_kind`: user / assistant / person / team / unassigned. Person/team requires
`owner`. `owner_source`: recorded / explicit / suggested. Recorded/explicit
annotations require `owner_basis` citing ledger evidence or the user's assignment.
An owner annotation lacking provenance is a suggestion, including older reports'
annotations; changing a recorded owner never inherits its confirmation.
Do not use `owner_source=explicit` simply because the user requested a report.

Optional fields: `last_checked` (YYYY-MM-DD) with required `check_basis` describing
an actual check, `reconciliation` (reason), `readiness` (ready / waiting / unknown)
with required `readiness_basis` for ready. These are presentation annotations,
not ledger edits. Readiness needs evidence of a concrete actionable next step;
open alone is insufficient. Dependencies, blocked status, or verification owed
prevent ready; reconciliation or ambiguous/completed status also exclude it.
A done-unverified source always keeps verification owed, even if an annotation
tries to turn it off. A check date is never filled from file modification time,
a date mentioned in history, or report generation. Checking an obsolete sentence
is not app/device verification; state precisely what was checked.

Use `--timezone` with the user's IANA timezone when supplied by client context;
it affects only the generation timestamp, never evidence dates. This generator
reads metadata and local ledgers only; it does not run device/live-service checks.
