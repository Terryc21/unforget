# unforget — Format reference

This file holds the column definitions, enum values, detail-block contract, presets, and anti-patterns. Read it when writing or validating a row.

---

## The format

UNFORGET.md is a single markdown file with **4 sections**, each containing a **10-column rating table**.

### Sections

| Section | What goes here | ID prefix |
|---|---|---|
| **1. Paused plans** | Work started, made progress, paused mid-execution. Each row points at a detail file. | P |
| **2. Session spillover** | Items that surfaced mid-task in some other work. Captured in 1-2 lines. | S |
| **3. Audit findings** | Items surfaced by audit tools (linters, code review, custom audit skills) that weren't fixed immediately. | A |
| **4. User-reported / observed** | Bugs noticed but not reproduced, friction observed, "this feels off" notes. Lower bar than audit findings. | U |

### Columns (Standard preset, 10-col)

`# | Target | Finding | Urgency | Risk: Fix | Risk: No Fix | ROI | Blast Radius | Fix Effort | Status`

| Column | Meaning |
|---|---|
| **#** | Stable ID (P1, S2, A3, U4). Never reuse. Format: optional letters (up to 8) and an optional hyphen, then digits, then an optional letter, then an optional sub-ID such as `-P2`. So `A12`, `A48b`, `MI-08`, `QARE-12` and `A135b-P2c` all work; `X.12` does not. Every helper reads IDs with one shared pattern (`ROW_ID_PATTERN` in `scripts/parse_status.py`), and `verify` reports any ledger row whose ID it can't read. |
| **Target** | Release-cycle commitment (see "Target values" below) |
| **Finding** | One-clause description. Multi-line OK. |
| **Urgency** | 🔴 CRITICAL / 🟡 HIGH / 🟢 MEDIUM / ⚪ LOW |
| **Risk: Fix** | What could break making the change. ⚪ Low / 🟢 Medium / 🟡 High / 🔴 Critical |
| **Risk: No Fix** | Cost of leaving it (crash, data loss, user-visible bug). Same scale. |
| **ROI** | 🟠 Excellent / 🟢 Good / 🟡 Marginal / 🔴 Poor |
| **Blast Radius** | ⚪ 1 file / 🟢 2-5 files / 🟡 6-15 files / 🔴 >15 files |
| **Fix Effort** | Trivial / Small / Medium / Large |
| **Status** | A machine-readable `@status:` token (format v2+) followed by human narration. See "Status tokens" below. Legacy word-statuses (Open / In Progress / Fixed / Deferred / Skipped) still parse. |

### Status tokens (format v2+)

The Status cell begins with one authoritative, machine-readable token that tools
read instead of parsing prose. Full spec: `reference/status.md`. In brief:

```
`@status:<value>` `@verified:<tier>` <human narration follows>
```

- **`@status`** enum: `open` · `in-progress` · `done-verified` · `done-unverified` · `blocked` · `withdrawn`.
- **`@verified`** tier (required on `done-verified`): `code` · `device` · `user` · `session-claimed`.
- `done-verified` **requires** `device` or `user` (or `code` with a note); **`session-claimed` can never back `done-verified`** — a claim is not a verification.
- **`done-unverified`** is the "done-but-owed" state: fixed, not yet ground-truth-checked. `archive` moves only `done-verified`/`withdrawn`; `done-unverified` is held back.
- A token that **contradicts its own narration** (says `done-verified` over prose that says "re-opened"/"still owed") is a lint error the verify pass flags.

**Parked marker (`@parked`, `@parked:<reason>`).** Bare `@parked` means the row awaits the user's triage; `@parked:likelihood` means the row was set aside as unlikely (next paragraph). A row a session logged on its own initiative carries `@parked` directly after its status token(s): `` `@status:open` `@parked` <narration> ``. It is not a status value and not a column; every helper reads it as narration, so status, release gating and archiving are unchanged. Its detail block carries a `Parked:` line and a `Revisit:` line (a concrete event, never "later"), both inside the body (part 2 below). Only the user unparks a row. Full rule: `reference/pickup.md`.

**Likelihood token (`@likelihood:`).** An optional token in the Status cell, after the status token(s), rating how likely the problem is to happen. Scripts read it for filtering and for setting rows aside (`reference/pickup.md` § Setting rows aside by likelihood); it never changes status, archiving or release gating. Rate rows as they come up: no backfill. The narration says who rated it and on what basis.

| Value | Means |
|---|---|
| `certain` | Happens every time, or is already happening. |
| `probable` | Expected in ordinary use for many users. |
| `likely` | Expected in ordinary use for some users or some setups. |
| `unlikely` | Needs an uncommon but plausible combination of conditions. |
| `rare` | Happens in real use, but only to a few users or under narrow conditions. |
| `improbable` | Needs a condition nobody has shown occurs in real use. |
| `uncertain` | No basis for a rating yet. Never set aside. |
| `n/a` | Likelihood does not apply (a feature request, a documentation change). |

**Basis token (`@basis:`).** Says what the rating rests on, strongest first, the way `@verified` says how a fix was checked:

| Basis | Means |
|---|---|
| `measured` | Counted in real data: crash reports, telemetry, a census of affected users. |
| `reproduced` | Someone made it happen. Shows it can occur, not how often. |
| `reviewed` | A second, independent reviewer agreed with the rating. |
| `reasoned` | One judgment from reading the code. The weakest basis, and the common one. |

A standing policy sets a row aside only on `measured`, `reproduced` or `reviewed`; a `reasoned` rating, or a rating with no basis, always goes to the user. The HTML report can show both as a column (`--columns …,likelihood`), and a ledger can show them to its readers in the optional `Likelihood` column (§ Optional column: Likelihood).

A row with several parts takes the rating of its **most likely** part, so a row with one probable part is never set aside as rare. Only `rare` and `improbable` rows may be set aside, which writes `@parked:likelihood` after the tokens, an `Accepted-risk: "<the user's words>" (MM/DD/YYYY)` line when the row is protected, and a `Parked:` line in the detail block. `verify` checks these (`reference/verify.md`).

**Optional on legacy, expected on new.** Rows written before v2 have no token and
still work (a tokenless row is never auto-archived). New v2 rows and explicit
Status edits get a token. Target-only or rating-only edits preserve Status
byte-for-byte; migrate it only on an explicit migration request. Old word-statuses map: `Open`→`open`, `In Progress`→`in-progress`,
`Fixed`→`done-verified` (with a tier) or `done-unverified` (if unproven),
`Deferred`→`open`/`blocked`, `Skipped`→`withdrawn`.

Detection and validation delegate to `scripts/parse_status.py` (see `reference/status.md` for the algorithm fallback).

### Target values

| Target | Meaning |
|---|---|
| 🔴 **THIS** | Must ship in current release cycle. Blocks submission. |
| 🔵 **NEXT** | First post-release point update. Triaged as fixable but not blocking. |
| 🟡 **LATER** | Two cycles out or more. Real work, not yet scheduled. |
| ⚪ **SOMEDAY** | No commitment. Captured so it doesn't get lost. May stay here forever. |

**The word is the Target; the marker in front of it is decoration.** Every helper reads `THIS`, `NEXT`, `LATER` or `SOMEDAY` and ignores the emoji. The shipped dots reuse the Urgency column's colors (🟡 is LATER here but HIGH in Urgency), so a ledger may use other markers instead, for example 🚢 THIS, 🚢+1 NEXT, 🚢+2 LATER and 🌫️ SOMEDAY, which read as "which release". Use one style per ledger. The four words themselves never change: tools and every existing ledger depend on them.

**Invariant:** `🔴 THIS` is the only Target that blocks shipping. At submission time, every `🔴 THIS` row must be cleanly `@status:done-verified` or `@status:withdrawn`, or have been demoted with a one-line reason. A `done-unverified` THIS row still blocks: it is fixed but not proven. A tokenless legacy row counts only when its Status is a clear completion word (Fixed, Done, Closed, Withdrawn) with nothing owed. Full rule: `reference/status.md` § Archive & release invariants; `verify_ledger.py` reports what still blocks as `this_open`.

### Detail blocks

Each section table is followed by a `### Detail - <section name>` subsection. Detail blocks hold the prose context that doesn't fit in the 10-column table (the why, the file paths, the linked plan refs, the resolution history). One detail bullet per ID; the bullet starts with the ID in bold (`- **P1** - ...`).

**Detail block format (four parts in order):**

1. **Closure pointer (only if the row is closed).** Lead the body with `**CLOSED YYYY-MM-DD: [one-sentence summary of how it closed].**` This pointer is what makes a closed row's outcome scannable; future readers see "what happened" without reading the full body. For Open rows, skip this part entirely.
2. **Body.** History, files, plan refs, context, gotchas. Free-form prose. Length is whatever the row needs; some rows are one sentence, some are five paragraphs. The Finding cell in the table is the headline; the body is the article.
3. **Verify-still-open recipe** (Open rows whose body cites specific file paths or line numbers; opportunistic on older rows). One line: `**Verify-still-open:** \`<shell command>\` — expect: <what the output should look like for the row to still apply>.` See the **Verify-still-open recipe** subsection below for the rationale and the three-layer cascade.
4. **Spawn links (only if the row is part of a chain).** `Spawned-from: <ID>` if this row was created by closing another row (e.g., a workaround that spawned a real-fix follow-up). `Spawns: <ID>` if closing this row created a follow-up row. Both directions are recorded so the chain can be walked from either end.

**Example (closed row with a spawned follow-up):**

```
- **P3** - **CLOSED 2026-04-20: hidden the menu entry until server signing lands. Spawns: P6.** Every item that showed the Wallet feature failed when the user completed the flow. Blocked on server `/api/wallet/sign-pass` + Apple Pass Type ID. Pre-submission decision: complete the worker endpoint OR hide the menu item (~30 min if hiding). Chose hiding for build 13; future endpoint work tracked at row P6.
```

**Example (open row with no spawn link):**

```
- **P4** - Search relevance overhaul. Phases 1-4 (term weighting, stop words, fuzzy match, synonym expansion) shipped in build 11. Phases 5-7 (personalization, click-through learning, query rewriting) require a Cloudflare D1 schema we don't have yet. Plan: `~/.claude/plans/search-overhaul.md`.
```

The format is intentionally simple: closure pointer, body, verify-still-open recipe, spawn links. The skill's `add` / `edit` / `promote` flows preserve this structure when they touch a detail block. Hand-editing a detail block is fine as long as the four parts stay in order and the closure pointer (if present) stays at the top.

### Row-length discipline (format v2+): the table row is a bounded INDEX

A ledger row is a **one-line index**; the history, code-traces, and verification narration live in the detail block, NOT fused into the Finding or Status cell. This is the rule that keeps a `list` or a Read from truncating mid-row and misleading the reader — the 2026-07-25 failure was a ~155KB ledger with multi-KB rows whose Reads blew past the token cap and cut off the one fact that mattered.

**The two-part row (§2a):**
- **The table row** carries a **compact index**: ID · Target · a ONE-LINE finding summary · the rating columns · the `@status:`/`@verified:` token(s) + one-line current status. Soft budget: the Finding and Status cells each **≤ ~400 chars** (machine tokens such as `@status:`, `@verified:`, `@likelihood:`, `@basis:` and `@parked` are not counted: the budget limits prose, and adding a required token must never push a row over it) (registry-configurable via `row_char_budget`; the `verify`/`scan` lint reads it). This is what `list` renders and what stays greppable.
- **The detail block** (a `### Detail - <section>` bullet, `- **<ID>** - …`) holds the unbounded content: history, files, plan refs, the verify-still-open recipe. It doesn't bloat the scannable table.

**History is APPENDED to the block, not grown in the cell (§2b):** a status CHANGE appends a dated line to the detail block; the table cell's one-line status is **REPLACED** (not grown) to the latest. The table always shows current state in one line; the block holds the audit trail. The failure mode this bans is history accreting *inside* the table cell (U5's Status cell was ~8KB of dated narration).

**The hard rule (never violated): the budget MOVES history to the detail block; it NEVER deletes it.** A split is a bounded index + an unbounded block, not a bounded row that drops facts. The tooling refuses any split it cannot prove is lossless.

**Preferred implementation:** `scan`/`verify` flag over-budget cells (the char-budget check), and the split is delegated to a helper:

```
python3 scripts/row_budget.py check --file <UNFORGET.md> [--dir <ledger-dir>]     # flag over-budget cells
python3 scripts/row_budget.py split --file <UNFORGET.md> --id <ID> [--headline "<summary>"] [--apply]
```

`split` produces a bounded index row (Finding replaced by a one-line headline + `→ see detail block **<ID>**`; the `@status`/`@verified` tokens KEPT in the table so `list`/`archive` still read them) and a detail-block bullet holding the **full original cell content verbatim**. It returns `lossless:true` only when every character of the original cells is provably present in the block, and **refuses** otherwise. `--apply` writes it; the default is a dry-run plan. The one-line headline is the LLM's judgment call (pass `--headline`); absent one, the tool derives a mechanical, lossless-safe headline (first clause + pointer). See `reference/commands/scan.md` and `reference/commands/verify.md`.

**Algorithm fallback** (Python unavailable): for each table row, if the Finding or Status cell exceeds ~400 chars, move everything past a one-line headline into a `- **<ID>** -` bullet under the section's `### Detail - <section>` block (verbatim — lose nothing), leave a `→ see detail block **<ID>**` pointer in the Finding cell, and keep the `@status:`/`@verified:` token in the table with only a one-line current status. Never delete content; if you can't preserve it, don't split.

### Verify-still-open recipe (before working a row)

Rows decay independently of fixes. A row logged a week ago can be silently stale: someone reorganized the file, an unrelated PR moved the line, a parallel session shipped the fix without closing the ledger. Before writing any code for a row, **run a 10-second grep** to confirm the row's premise still matches the current source.

The convention: every Open row whose detail block references specific file paths and line numbers SHOULD include a one-line `**Verify-still-open:** <command>` recipe. Old rows pick this up opportunistically when next touched; new rows get one at write time.

**Format:**

```
**Verify-still-open:** `grep -nE "try\?|context\.save" Sources/Views/Navigation/MyProductsWrapper.swift` — expect: a `try?` on `context.save()`. If the grep shows `do { try ... } catch { ... }` instead, the row is stale-Fixed.
```

**Three layers, cheapest to most expensive:**

1. **File-existence.** Does the file referenced in the row's detail still exist at the cited path? `ls <path>` — if it returns "No such file or directory," the row is stale; the file got moved or deleted in a refactor.
2. **Line-content.** Does the line referenced still contain the anti-pattern the row describes? Grep the exact path for the exact pattern. If the pattern is gone, the row is stale-Fixed; flip Status to `Fixed` and write a closure pointer of the form `**CLOSED YYYY-MM-DD (verify-only — no code change needed).**`.
3. **Symbol/parameter shape.** If the row says "would require a `foo` parameter on `BarView`" and grep finds that parameter already exists, the fix shipped silently. Same outcome — Fixed (verify-only).

**Where to put it:** at the end of the detail block's body, before any Spawn links. One line. The intent is "this is a checklist item, not a discussion."

**When to add a recipe to old rows:** opportunistically — when you next read or work the row, write one. Don't do a batch backfill; the older rows are the ones most likely to be stale anyway, and writing recipes for them at backfill time costs more than just verifying them at pickup time.

**Why this matters:** the convention originated after a 2026-05-12 cleanup pass in an adopting project where two of four "fixes" in a single sitting turned out to be pre-shipped (only the ledger was stale). Ten-second greps at the start of each row would have saved ~50 minutes of redundant code work. The recipe makes that grep a structural part of the row, not a habit the next reader has to remember.

### Reach checks (rows rated low because the code cannot reach them yet)

Some rows are rated `rare` or `improbable` only because today's code cannot reach them: no caller yet, a feature flag off, a phase not wired. Call these **reach-rare**. Their rating expires when the code changes, so they carry two labels, in the row or in its detail bullet (the row wins if both have one):

```
**Reachable when:** P3 wires the store into the app.
**Reach check:** `grep -rln "ExampleStore" Sources --exclude-dir=ExampleCore` expect: no output
```

- **`Reachable when:`** is prose naming the event: a phase gate, a row id, "code gains a caller".
- **`Reach check:`** is one inline code span holding a read-only command, run from the project's git root, then an optional expectation saying what the output looks like **while the row is still unreachable**:

| Expectation | Still unreachable while | Typical use |
|---|---|---|
| `expect: no output` (default when none is written) | the command prints nothing | `grep`, `rg`, `find`: "nothing calls this yet" |
| `expect: output` | the command prints something | "the flag is still set to false" |
| `expect: exit N` | the command exits with status N | `test -e <path>`, which prints nothing either way |

**A check must print differently in the two states.** `grep -n -A6 "case .exportFlag"` prints the flag's code whether it returns `false` or `true`, so with `expect: no output` it reads "reachable" from day one. Match the line that changes instead: `grep -rn "exportEnabled = false" Sources` with `expect: output`, or, when the value sits a few lines below the name, `rg -U` with a multi-line pattern and `expect: output`. Run the check once by hand before writing it into the row.

The expectation may run on into prose (`expect: no output while P3 is unwired`); anything after the code span that is not an `expect:` clause, such as `(no output = still unreachable)`, is ignored and the default applies.

**What the command may be.** `verify --run-reach-checks` runs it without a shell, so: one of `grep`, `rg`, `test`, `ls`, `find`; no pipes, redirections, `;`, `&&`, `$` expansions, unquoted globs or `~`; no `find -exec`/`-delete`, no `rg --pre`/`-z`; no option that follows symlinks (`grep -R`/`-S`/`-O`, `rg -L`, `find -L`, `ls -L`); no path outside the project; and `test`, or `grep`/`rg` with `-q`, only with `expect: exit N`, since they print nothing either way. Anything else is refused and reported (`reference/verify.md` § Reach checks). In a table row, write no `|` (it splits the cell); escape it as `\|` or move the check to the detail bullet.

These are labels, not `@` tokens, because a command needs spaces and quotes. A row with `Reachable when:` and no command (or the reverse) gets a `reach-check-incomplete` warning: a row whose check cannot be written is not reach-rare, so rate it on the path it has.

### Presets

`unforget init` offers four presets at setup. Each is opinionated and complete; users pick the closest fit, and the skill adapts the table format accordingly.

| Preset | Audience | Columns |
|---|---|---|
| **Standard** | Mobile/desktop apps shipping discrete releases | All 10 columns above with Target |
| **Compact** | Projects that prefer a narrower table; same release-cycle semantics as Standard | 9 columns. Drops the dedicated Target column and inlines Target as a leading badge inside the Finding cell (e.g., `**🔴 THIS · Apple Wallet pass broken promise**`). All other columns identical to Standard. |
| **Lean** | Solo devs, side projects, junior devs | 6 columns: # / Target / Finding / Urgency / Effort / Status |
| **Continuous** | Web apps, services, libraries with continuous deployment | 9 columns; replaces Target with Window (🟢 NOW / 🟡 THIS WEEK / 🔵 THIS MONTH / ⚪ SOMEDAY) |

Users on Standard, Compact, or Lean can also append **extra columns** (Client, Sprint, Component, etc.) without modifying core columns. Removing or renaming core columns is intentionally not supported, because it breaks comparability across projects and tooling.

### Optional column: `1-Star Risk`

Projects shipping a user-facing app (App Store / Play Store) can append a **`1-Star Risk`** column that rates each row's exposure to a one-star review. It is an **appended extra column, not a core column**. It works in either format version (v1 or v2) and doesn't change which one the file declares; tooling that doesn't know about it ignores it, and projects that don't ship a public app simply omit it. Append it as the last column, **after `Status`** (and after `Likelihood`, when a ledger has both). The status tooling finds the `@status` token by content, not by position, so columns appended after Status are read correctly (`scripts/parse_status.py` § `status_cell`). There is a live example in [`examples/UNFORGET.md`](../../../examples/UNFORGET.md).

**What it holds.** One of three bands, `At risk · Watch · Clear`, or `n/a`, with a lean word. The rating semantics are borrowed wholesale from the `one-star-risk` skill; when that skill is installed, `/unforget` can delegate the scoring to it. `one-star-risk` is the shipped default filler for the `ship-risk-scoring` companion function. Its skill mapping and URL live in the companion manifest (`reference/skill-handoffs.md`), the single place a companion link is written; resolve it there rather than hardcoding a URL at this column.

**In-cell rendering.** The band glyph, the zone word, and the lean in parentheses:

```
| … | Status | 1-Star Risk |
| … | Open   | 🔴 At risk (deep) |
| … | Open   | 🟡 Watch (mid) |
| … | Fixed  | 🟢 Clear (border) |
| … | Open   | ⚪ n/a |
```

Until 11/21/2026 the cell also carried a one-line bar with a star, as an inline-code span before a `<br>` (`` `risk‹─────★─────›clear`<br>🟡 Watch (mid) ``). The bar was retired: the glyph and word already carry the rating, and the bar made tables too wide to read. Cells written that way are still valid. Every tool reads the band from the glyph and ignores the bar, so there is no need to rewrite them.

**Hard rules (inherited from `one-star-risk`):**

- **The zone is the band and is firm; the lean is only a lean.** It is one of three named words (`deep` / `mid` / `border`) saying how near the skeptic pass came to the adjacent band. **Never a percentage or computed coordinate** (`pos: 62%` is forbidden), and never compare two same-zone rows by their lean.
- **Accessibility:** the band glyph (🔴/🟡/🟢/⚪) is always paired with the zone word in text ("At risk / Watch / Clear"), so color is never the only cue.
- **Most unforget rows are `⚪ n/a`.** Paused plans, spillover TODOs, and internal audit findings usually aren't user-visible App Store risks. That is expected — the value is the non-⚪ few. Do not inflate bands to fill the column.
- **`1-Star Risk` never drives the Target/ship-gate.** It is advisory context alongside the existing `Risk: No Fix` column, not a replacement for it. A 🔴 At-risk row still ships or defers on its `Target`, same as any other row.

### Optional column: `Likelihood`

A ledger can show each row's likelihood rating to its readers in a **`Likelihood`** column, placed directly **after `Status`** (before `1-Star Risk`, if both are present). Like `1-Star Risk`, it is an appended extra column, not a core one, and ledgers without it are unaffected.

**What it holds.** The row's `@likelihood:` and `@basis:` tokens, written for a person: band glyph, value, basis in parentheses. These are the same words the HTML report uses (`scripts/parse_status.py` § `likelihood_text`):

```
| … | Status                                                  | Likelihood            | 1-Star Risk   |
| … | `@status:open` `@likelihood:probable` `@basis:measured` | 🔴 Probable (measured) | ⚪ n/a         |
| … | `@status:open` `@likelihood:rare` `@basis:reviewed`     | 🟢 Rare (reviewed)     | 🟡 Watch (mid) |
| … | `@status:open` `@likelihood:n/a` `@basis:reasoned`      | n/a                   | ⚪ n/a         |
| … | `@status:open`                                          | Not rated             | ⚪ n/a         |
```

**The tokens stay the source.** Every tool reads the tokens in the Status cell, never this column, so status, filtering, setting aside and release gating behave exactly as they do without it. The column is a view of the tokens for whoever reads the table. When a rating changes, change the tokens and rewrite the cell to match. `set_aside.py convert --apply` fills empty and `Not rated` cells for the rows it converts. `verify` warns (`likelihood-column`) on any cell that doesn't read exactly as its row's tokens do; an unrated row's cell may be empty or `Not rated`.

### Compact preset detail

Compact preserves Standard's release-cycle semantics; only the rendering changes. Conversion is mechanical:

- Standard cell: `🔴 THIS` in column 2, `Apple Wallet pass broken promise` in column 3.
- Compact cell: column 2 is dropped; column 3 (Finding) becomes `**🔴 THIS · Apple Wallet pass broken promise**`.

The leading `**🔴 THIS · ...**` form is the contract: a Target badge (one of the four words, optionally after a marker such as `🔴` or `🚢+1`; see § Target values), the literal middle dot ` · ` separator, and the original Finding text. Bold the whole prefix-plus-Finding so the badge stays visually anchored.

**Why Compact exists.** A 10-column rating table can wrap or render as vertical blocks in narrow terminals. Compact saves one column without losing the Target signal: `grep '🔴 THIS'` still finds ship-blockers, the Finding cell gets more room before hitting its character limit, and tooling that reads the file can still parse Target via a simple regex on the leading badge.

**When to pick Compact at init.** Compact is offered alongside Standard / Lean / Continuous in Phase 1's preset prompt for projects that report narrow terminals or that already use the inlined-badge convention informally. Conversion between Standard and Compact is lossless and can be done at any time by `/unforget edit` or a future `/unforget migrate` flow.

**Tooling expectations.** Read operations (`list`, `scan`, `promote --dry-run`) detect the preset from the column count and section headers and adapt parsing accordingly. Write operations (`add`, `edit`, `import`, `promote`) preserve the preset that's already in use; the skill never auto-converts a Compact file to Standard or vice versa.

### Continuous preset detail

Continuous deployment has no discrete release cycles, so the file-header fields that Standard / Compact / Lean rely on (`Last promoted:` / `Currently shipping toward:`) have no defined meaning. Continuous files use these equivalents instead:

- **`Last sweep:`** The date of the most recent review in which the user re-rated the Windows. No command writes it: `/unforget scan` is read-only, and `promote` does not apply to Continuous. Update it by hand at the end of a sweep, or ask the session to stamp it then.
- **`Active focus:`** Free-form text naming the current major work theme (e.g., "Q3 latency reduction" or "v2 API migration"). The user updates this manually whenever the focus shifts; there is no automated promotion ritual driving it.

The four Window values (🟢 NOW / 🟡 THIS WEEK / 🔵 THIS MONTH / ⚪ SOMEDAY) replace the four Target values. The promotion concept doesn't apply to Continuous: items don't auto-promote between Windows because there's no release cut driving the move; the user re-rates Windows during weekly or sweep-time reviews.

The Continuous-preset header on a fresh init looks like:

```
**Last sweep:** 2026-05-04
**Active focus:** Q3 latency reduction
```

Standard / Compact files keep `Last promoted:` and `Currently shipping toward:` exactly as documented elsewhere in the spec; only Continuous swaps them.

---

## Anti-patterns

Things this skill deliberately does NOT do, and why:

- **Custom column reordering.** Breaks comparability across projects.
- **Custom rating scales.** Letting one user use 🔴/🟡/🟢/⚪ and another use P0/P1/P2/P3 makes the format un-shareable. *Not an exception:* the HTML report can READ other words through the `report_*_words` registry keys (`reference/html-report.md` § Project vocabulary), so older or imported rows still appear in filtered views. That is a read-only translation for reports, not a second scale; new rows use the standard values.
- **Per-row column visibility.** Hiding columns on some rows but not others. Devolves into chaos.
- **Renaming core columns.** "Call Urgency 'Priority' instead." Skill becomes incompatible with itself. *Not an exception:* `report_effort_column` / `report_roi_column` let the HTML report read a differently headed column in an existing ledger; the format's column names do not change.
- **Multiple files.** UNFORGET.md is the index. Detail files (per-plan markdown) are linked FROM rows, not duplicates of them.
- **Auto-deferring things the AI thinks should be deferred.** Deferral is a user decision. The skill captures, organizes, and surfaces; it doesn't decide on the user's behalf.

### Split safety

Splits preserve the Compact target badge independently of the new headline and check ID,
target, status, verification tier, code-sufficiency declaration, closure and release-blocking
decisions before apply. A split that changes these semantics refuses without writing, even
when the original prose would survive in history. Header-aware extraction keeps quoted
Finding tokens and optional columns from becoming the row's actual Status.
