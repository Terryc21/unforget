# DESIGN v2.16: reach checks, so a low rating notices when the code catches up

**Status:** SPEC, decided. Written 12/04/2026, before code. The maintainer took both
recommendations the same day: the baseline lives in the row (Decision 1, option A), and a flip,
a refused check or a failed check is an `error` (Decision 2).
**Scope:** two row labels (`**Reachable when:**`, `**Reach check:**`), an opt-in
`verify_ledger.py --run-reach-checks` mode that runs the checks under an allow-list, and the
docs and tests for both. No other check changes, and `verify` without the flag behaves exactly
as it does today.

---

## Why

Some findings are rated `rare` or `improbable` only because today's code cannot reach them: the
caller does not exist yet, a feature flag is off, a phase is not wired. Call these
**reach-rare**. Their rating has an expiry date, but the date is an event in the code, not a
day on the calendar, and nothing in the ledger notices when the event happens.

An adopting project found this the hard way: a finding that would roll back a context holding a
person's unsaved edits was rated Improbable because no app code created the store yet. It was
found again by chance, when a session looked outside its own files. A count that morning found
85 of 554 open rows rated Rare or Improbable, and 15 said in prose that the rating depended on
today's code, with no way to tell when that stopped being true.

The project's rule now asks every reach-rare row for a command whose output changes when the
row becomes reachable. This design makes `verify` run those commands, so the expiry is checked
by a tool instead of by memory.

## Part 1: the row format

Two labels, in the style of the existing `**Verify-still-open:**` recipe. Either may sit in the
row (usually the Finding cell) or in the row's detail bullet; the row wins if both have one.

```
**Reachable when:** P3 wires ExampleStore into the app.
**Reach check:** `grep -rln "ExampleStore" Sources --exclude-dir=ExampleCore` expect: no output
```

- **`Reachable when:`** is prose: the event that would make the row reachable (a phase gate, a
  row id, "code gains a caller"). Tools only check that it is present.
- **`Reach check:`** is one inline code span holding the command, then an optional expectation:

| Expectation | The row is still unreachable while | Use it for |
|---|---|---|
| `expect: no output` (the default when none is written) | the command prints nothing | `grep`, `rg`, `find`: "nobody calls this yet" |
| `expect: output` | the command prints something | "the flag is still set to false" |
| `expect: exit N` | the command exits with status N | `test`, which prints nothing either way |

Anything else after the code span (`(no output = still unreachable)`, a sentence) is narration
and is ignored, so lines already written in the project's style keep working with the default.

**Label, not a token.** The other machine fields are `@name:value` tokens, but a token value
cannot hold spaces or quotes, and a command needs both. The label form matches
`Verify-still-open`, which sessions already write, and keeps the command readable in the table.
A row is "reach-rare" for the tools because it carries a `Reach check:`; no new `@` token is
added.

**No `|` in a table row.** A `|` inside a cell splits the table, so in a row the command must
avoid it (use `grep -E` alternation inside the detail bullet, or `-e` twice). An escaped `\|` in
a cell is read as `|`, as GitHub renders it.

## Part 2: what `--run-reach-checks` does

```
python3 verify_ledger.py --file UNFORGET.md --run-reach-checks [--project-root DIR] [--reach-timeout 30]
```

For every unfinished row with a `Reach check:`, it runs the command (Part 3 says how) from the
project root and reports, per row: the command, the expectation, the exit status, the first
lines of output, and a state:

| State | Means |
|---|---|
| `unreachable` | The output matches the expectation: the low rating still stands. |
| `reachable` | The output no longer matches. The rating has expired. |
| `refused` | The command is not allowed (Part 3). Nothing was run. |
| `failed` | The program reported an error (a missing path for `grep`, `test` given bad syntax) or timed out. An erroring check must never read as "still unreachable." |

Closed rows (`done-verified`, `withdrawn`) are listed as `skipped`, not run.

**Findings.** A `reachable` row is a finding (`reach-flipped`) only while it is still rated
`rare` or `improbable` (or not rated). Once someone re-rates it on the path it now has, the
flip is the expected state, and the row is reported as `reachable` with no finding. That gives
the finding a clean exit: re-rate the row, or rewrite its check.

`refused` and `failed` rows produce `reach-check-refused` and `reach-check-failed` findings.
A row with `Reachable when:` and no `Reach check:` (or the reverse) produces a
`reach-check-incomplete` warning; this one is reported even without the flag, since it needs
nothing run.

The JSON result gains `reach_checks` (every row's result) and `reach_flipped` (the ids of
`reach-flipped` findings), alongside `this_open`.

**Where the flag is used.** The project rule names three moments: each phase gate, a change to
code a check reads, and the release promotion. `promote` (reference/promotion.md) runs
`verify --run-reach-checks` when the ledger carries any `Reach check:` line, and the skill docs
tell a session to run it after touching code a check reads. Plain `verify`, and the gate that
`archive` runs, do not execute anything.

### Decision 1: where the "still unreachable" baseline lives

| Option | How | For | Against |
|---|---|---|---|
| **A. In the row (recommended)** | The expectation is written after the command: `expect: no output` (default), `expect: output`, or `expect: exit N`. | One source of truth, the same file the reader sees; nothing to keep in step; robust to unrelated edits. Matches the rule's own wording ("no output = still unreachable"). | Cannot express "the count was 3, flag it at 4." |
| B. Sidecar file | `--record-reach-baselines` writes `.unforget-reach.json` beside the ledger: each row's command, exit status and an output hash. A run compares against it. | Any command works; detects any change. | `grep -rn` output includes line numbers, so an unrelated edit above a match flips the row: the alarm goes off for nothing and is learned to be ignored. A second file to commit and keep matched to the rows (format.md lists "multiple files" as an anti-pattern). A row edited without re-recording silently compares against a stale baseline. |

**Recommendation: A.** The checks the rule asks for are yes/no questions ("does anything call
this yet?"), and a stated yes/no answer is the baseline. A sidecar measures change, and most
change is noise.

### Decision 2: is a flip a `warn` or an `error`?

| Option | Effect |
|---|---|
| **error (recommended)** | `reach-flipped` fails `gate_pass` for that run, so a `promote` that runs the checks refuses until the row is re-rated or its check rewritten. `refused` and `failed` are errors too: a check that cannot run cannot vouch for the rating, and a warn there would let a disallowed command dodge the gate. |
| warn | All reach findings are warnings: reported, never blocking. |

**Recommendation: error.** The project rule says to "re-rate the ones whose output changed
before the gate passes," and a primary-data row that becomes reachable is due at that event.
The cost is contained: the checks run only with the flag, so plain `verify` and `archive` are
never blocked by them. `reach-check-incomplete` stays a warning either way.

## Part 3: running commands from a markdown file safely

### Threat model

The command comes from a markdown file, and a ledger's text has many authors: the maintainer,
any session (which may itself be following injected instructions from a web page or an
imported audit), a pull request, an import from another tool. So treat every `Reach check:` as
**untrusted input that will be executed on the maintainer's machine**. What an attacker who can
write one line into the ledger would want:

1. **Run arbitrary code.** `rm -rf`, a download-and-run, a reverse shell.
2. **Change files.** Overwrite source or the ledger itself; `sed -i`, `find -delete`, a `>`.
3. **Reach the network.** Send the project's contents somewhere.
4. **Read outside the project** into the JSON report, which a model then reads: a secret
   leaked into a session's context, or text crafted to steer that session.
5. **Hang or flood** the run: a command that never ends or prints gigabytes.

### Controls

| Control | Stops |
|---|---|
| **Opt-in only.** Nothing runs without `--run-reach-checks`. | All, by default. |
| **No shell.** The command is split with `shlex` and run with `subprocess` as an argument list. Pipes, `;`, `&&`, redirections, `$(…)`, backticks, globs and `~` are never interpreted. | 1, 2 |
| **Refuse shell syntax instead of ignoring it.** An unquoted `\| ; & < > ( )`, a `$` expansion outside single quotes, or an unquoted glob or `~` in a path argument is refused with a reason. Without a shell they would be passed through as literal text and silently change the check's meaning (a glob that matches nothing reads as "no output", that is "still unreachable"). | the silent wrong answer |
| **Allow-list of read-only programs:** `grep`, `rg`, `test`, `ls`, `find`. The name must be bare (no `/`), and it is resolved against a fixed system `PATH`, never the inherited one, so a `grep` planted in the project or a `node_modules/.bin` is not picked up. | 1, 2, 3 |
| **Per-program argument checks.** `find`: refuse `-exec`, `-execdir`, `-ok`, `-okdir`, `-delete`, `-fprint`, `-fprint0`, `-fprintf`, `-fls`. `rg`: refuse `--pre`, `--pre-glob`, `--hostname-bin`, and `-z`/`--search-zip`, which run other programs. `grep`, `test` and `ls` have no option that writes or executes. Options that follow symlinks while recursing are refused as well: `grep -R`/`--dereference-recursive` (and BSD grep's `-S`/`-O`), `rg -L`/`--follow`, `find -L`/`-follow` (`-L` alone or in a BSD cluster such as `-xL`), `ls -L`/`--dereference`, with long options also refused by any abbreviation grep and ls accept. Every argument is checked, a `--` included: `rg -e -- --pre=cat` takes `--` as the pattern and still reads `--pre` as an option. | 1, 2, 4 |
| **Inside the project root.** The working directory is the git top level (or `--project-root`). An argument naming an existing path outside the root is refused: an absolute path, a `..` that leaves the root, a symlink that points out, or a value glued to a short option (`-f/etc/x`, `-rf/etc/x`). A word that names nothing on disk is left alone, since grep patterns such as `/api/v1` look like paths; a leading unquoted `~` is refused as shell syntax. | 4 |
| **An expectation that can change.** `test`, and `grep`/`rg` with `-q`, `--quiet` or `--silent`, print nothing whether or not the code changed, so they are refused unless the row says `expect: exit N`. | the silent wrong answer |
| **Minimal environment:** only `PATH` (fixed) and `LC_ALL=C`. No `RIPGREP_CONFIG_PATH`, `GREP_OPTIONS` or other variables that change a program's behavior. stdin is closed. | 1 (config-driven `--pre`), 4 |
| **Timeout** (default 30 s per check, `--reach-timeout`; a first run over an 807-file tree on a cold external drive took more than 5 s, and a timeout is an error) and a 60 s CPU limit, and an **output cap** (the report keeps the first 20 lines and 4 KB; the full output is counted, not stored). | 5 |
| **Refusals are findings,** not silent skips, so a blocked command is visible. | an attacker hiding a check |

**Network.** None of the five programs opens a socket, so the allow-list is what keeps the
network out. There is no portable OS sandbox in the standard library; macOS `sandbox-exec` is
deprecated and Linux namespaces need privileges. The design note says so plainly rather than
claiming a sandbox it does not have.

**What is left.** A read-only command can still read any file inside the project, including
untracked secrets such as a `.env`, and print it into the report. That is the same exposure a
session already has, since sessions read the project anyway. Symlinks inside the project that
point outside it are not followed: the options that follow them while recursing are refused,
and every path named on the command line is resolved before it runs. Running the checks on a ledger from someone you do not trust
is still a decision to read their commands first: `--run-reach-checks` prints each command it
ran.

## Part 4: tests and docs

- `tests/test_reach_checks.py`: parsing (row vs detail, the three expectations, escaped `\|`),
  each refusal (shell syntax, unlisted program, path with `/`, `find -exec`, `rg --pre`, an
  absolute or escaping path), each state against a temporary git project, the likelihood rule
  for findings, closed rows skipped, a timeout, and that plain `verify` runs nothing.
- `tests/fixtures/reach-project/`: a small sanitized project (no names from any real app) with
  a ledger holding one row of each state.
- Docs: `reference/format.md` (the labels), `reference/verify.md` and
  `reference/commands/verify.md` (the flag, the states, the threat model in brief),
  `reference/promotion.md` (promote runs the checks), `SKILL.md`, `README.md`, `CHANGELOG.md`
  (an Unreleased entry; the version number and release are the maintainer's).
