# unforget scripts/

Deterministic helpers invoked by `SKILL.md` and `reference/*.md` prose. Each script reads JSON or a path argument and writes structured JSON to stdout. Errors go to stderr with a non-zero exit code.

**Design constraints (all scripts):**

1. **Python standard library only.** No `pip install` required. Scripts import only standard-library modules and the sibling helpers in this directory (`parse_status`, `registry`, `managed_block`, and so on). Helpers support **Python 3.9+** with postponed annotations, including the format-v2 scripts.
2. **JSON in / JSON out.** Each script reads a path or stdin and writes structured JSON to stdout. The LLM parses the JSON; it does not re-derive the algorithm.
3. **Pure where possible.** No global state, no side effects beyond what each CLI advertises. `prune_backups.py` and `ledger_backup.py` delete old backups; `move_ledger.py --apply` removes a source ledger only after a verified copy; registry/recall/branch/tally helpers write their documented artifacts, and row_budget writes only with `--apply`. Read/verify/scan modes are read-only.
4. **Algorithm fallback in prose.** When Python is unavailable, each `reference/*.md` file that delegates to a script keeps an "Algorithm fallback" paragraph. The fallback is functional but slower and non-deterministic.

## Scripts

| Script | Purpose | Used by |
|---|---|---|
| `encode_project_path.py` | Encode an absolute path to Claude Code's per-project memory-dir name (slash → dash, whitespace → dash, leading dash). | `reference/surfaces.md` § Surface 6 |
| `scan_surfaces.py` | Scan a project root for deferred-work artifacts across the six surfaces + Surface 1b. Read-only. Pass `--unforget-md <path>` to enable memory-dir pin resolution and emit `pin_action` for Surface 6. | `reference/init.md` Phase 2; `reference/commands/import.md` § `/unforget import` |
| `dedup_findings.py` | Fuzzy-merge duplicate candidate findings across surfaces (Jaccard on tokenized headlines). | `reference/surfaces.md` § Cross-surface deduplication |
| `check_format_version.py` | Read `<!-- unforget-format: vN -->` marker; report whether the skill can write or must operate read-only. | `SKILL.md` § Format-version contract |
| `prune_backups.py` | Backup rotation. Lists `UNFORGET.md.bak-YYYY-MM-DD-HHMMSS`, sorts by timestamp, deletes any beyond the most recent N (default 5). | `reference/promotion.md` § Retention |
| `ledger_backup.py` | The one backup contract: `backup --file <ledger>` copies the ledger to `<name>.bak-<stamp>` and keeps that ledger's newest 5; `atomic_write` for rewrites. Used by promote, archive, `row_budget.py --apply`, `set_aside.py convert --apply` and `move_ledger.py`. | `reference/promotion.md` § Backups and recovery |
| `move_ledger.py` | Moves a ledger for `init`'s migration: copies, proves the copy byte-identical (bytes and SHA-256), and only then backs up and removes the source or leaves a MOVED pointer. Dry run by default. | `reference/init.md` § Phase 6b |
| `row_age.py` | Row ages for `scan`, `list --stale` and `--age=`: first-seen and last-changed dates per row from one `git log -p` pass, falling back to dates written in the row when the ledger isn't in git, each labeled with its source. Applies the `stale_days_*` thresholds by Target. Read-only. | `reference/commands/scan.md` § /unforget scan |
| `verify_install.py` | Verify companion-file integrity (all `reference/*.md` + `scripts/*.py` reachable) and report recall-trigger status. | `reference/commands/version.md` § `/unforget --version` |
| `check_header_order.py` | Lint every UNFORGET-ledger table header in a tree for canonical core-column order (Target before Finding before …). Read-only. Tolerates abbreviations, appended extra columns, and preset omissions; skips non-ledger tables (roadmap/feedback docs). | `tests/run.sh` (repo invariant) |
| `parse_status.py` | (format v2+) Parse a row's `@status`/`@verified` tokens; validate the tier rule and detect a token↔narration contradiction; report `archivable`/`blocks_release`. Read-only. | `reference/status.md`; `list`/`archive`/`edit` |
| `registry.py` | (format v2+) Read/write the registry (README-canonical block + `.unforget.json` cache); report cache-vs-README drift. README wins on disagreement. | `reference/registry.md` |
| `verify_ledger.py` | (format v2+) Run the integrity lint (contradiction, tier, unknown-value, THIS-blocker, char-budget, stale-recipe, registry drift, reach-check labels); return a severity-ranked finding list and a gate pass/fail. Read-only; with `--run-reach-checks` it also runs reach checks through `reach_check.py`. | `reference/verify.md`; before `archive`/`promote` |
| `reach_check.py` | Parse `**Reachable when:**` / `**Reach check:**` labels; validate each command (no shell, allow-listed read-only programs, no forbidden options, no path outside the project) and run it with a fixed PATH, minimal env, timeout and output cap. Library for `verify_ledger.py`; standalone `--file X [--run]` lists or runs them. | `reference/verify.md` § Reach checks |
| `defer_tally.py` | (format v2+) The deferral gate's deterministic half: route a would-be deferral (trivial tripwire + why-not-now allow-list) and keep the per-session defer/fix tally with the defer-heavy flag. Writes the ephemeral `.unforget-session.json` state file. | `reference/deferral-gate.md`; `/unforget add`, `list` |
| `branch_create.py` | (format v2+) Atomically create a child ledger — scaffold the child header, write the parent's pointer row, register the child, and (when maintained) update the recall block, all-or-none (rolls back on any failure). Guards refuse a duplicate name / a lifespan child with no death condition / an unconfirmed non-human actor. Reuses `registry.py` + `recall_block.py`. | `reference/branching.md`; `/unforget branch` |
| `recall_block.py` | (format v2+) Write/read/update the maintained Deferred Work Index block in CLAUDE.md/AGENTS.md, rendered from the registry. Rewrites only between its markers; `check` reports staleness vs the registry. | `reference/init.md`; `/unforget init`, `import`, `branch` |
| `import_drift.py` | (format v2+) Reconcile the registry against reality — registered-but-missing, found-but-unregistered, posture-mismatch, stale-recall. Read-only; severity-ranked findings. Reuses `registry.py` + `recall_block.py`. | `reference/init.md`; `/unforget import` |
| `row_budget.py` | (format v2+) Row-length discipline: `check` flags Finding/Status cells over the char budget (registry `row_char_budget`, default 400); `split` produces a bounded index row + a detail-block bullet holding the full content verbatim — lossless-verified, refuses any split it can't prove preserves every character. | `reference/format.md` § Row-length discipline; `/unforget scan`, `verify --fix` |
| `companions.py` | (format v2+) Companion-skill handoffs: read/write the GLOBAL manifest (5 fixed functions → user-owned skill/invoke/url), `resolve` a function to its install-state expression (detection by INVOCABLE name passed via `--invocable`, never a dir find), `rotcheck` for entries neither installed nor reachable. | `reference/skill-handoffs.md`; `/unforget edit --status=done`, `promote`, `verify` |
| `set_aside.py` | (format v2+) `classify` lists open rows rated `@likelihood:rare`/`improbable` that are not yet set aside, and sorts each into policy-eligible or needs-the-user (THIS target, High/Critical Risk: No Fix, no Risk column, or a protected-class phrase); applies the registry's `park_policy` (a policy needs a `@basis:` of reviewed or stronger); returns the `Set aside: N (…)` summary line. Read-only. `convert` turns written "Likelihood: …" prose into `@likelihood:`/`@basis:` tokens: preview by default, `--apply` writes a backup and inserts only the tokens. | `reference/pickup.md` § Setting rows aside by likelihood |
| `display_prefs.py` | (format v2+) Display-preference resolution: `resolve` applies `flag > registry > default` and reports a `sources` map; `framing` picks the first-run vs re-run lead-in for `--fresh`; `build-patch` turns interview answers into a `registry.py write --merge` payload carrying only answered keys. Fails safe — missing README, bad enum, or garbage threshold all fall back to defaults. | `reference/commands/list-preferences.md` § Display-preference interview; `/unforget list`, `scan`, `list --fresh` |

## Invoking from the skill

Each subcommand spec in `reference/*.md` includes a "Preferred implementation" line that points at the script and an "Algorithm fallback" paragraph for environments without Python 3. The pattern is:

```
To <do thing>, run `python3 scripts/<name>.py <args>` and parse the JSON.
Algorithm fallback if Python is unavailable: see `reference/<file>.md` § Algorithm fallback.
```

## Running standalone

The scripts are usable outside Claude Code (CI, GitHub Actions, cron):

```bash
# Validate a project's UNFORGET.md format version
python3 scripts/check_format_version.py /path/to/UNFORGET.md

# Discover deferred-work artifacts across a project
python3 scripts/scan_surfaces.py --root /path/to/project

# Discover artifacts AND get a pin_action for Surface 6 memory-dir
python3 scripts/scan_surfaces.py --root /path/to/project --unforget-md /path/to/UNFORGET.md

# Pipe scan output through dedup
python3 scripts/scan_surfaces.py --root . | python3 scripts/dedup_findings.py --candidates -

# Rotate backups
python3 scripts/prune_backups.py --keep 5 --dir /path/to/UNFORGET.md/dir
```

All scripts support `--help`.

## Tests

Run `bash tests/run.sh` from the repo root. It diffs each deterministic helper against a golden file built from `tests/fixtures/`, runs the unit tests in `tests/test_*.py`, and checks the plugin manifests. `tests/README.md` lists what is and isn't covered.

## HTML report

`html_report.py` creates read-only, self-contained HTML from explicit ledger inputs, with filters, ordered ranking, optional editorial annotations, source hashes and browser controls. See [the report reference](../reference/html-report.md). Python 3.9+, standard library only. Run `python3 scripts/html_report.py --help`. Regression tests: `python3 -m unittest discover -s tests -p test_html_report.py`.

### Shared integrity contracts (v2.9.1)

`managed_block.py` validates marker pairs for registry and recall writes.
`parse_status.py` owns header-aware closure, code-sufficiency and legacy completion decisions.
`display_prefs.py` persists boolean ledger scope through build-patch/merge/resolve.
`recipe.py` executes only the opt-in count subset documented in `reference/verify.md`.
Historical releases live in root `CHANGELOG.md`; version reconciliation reads it first.
