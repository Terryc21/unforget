<!-- unforget-format: v2 -->
# UNFORGET: reach-check fixture

A sanitized project for `tests/test_reach_checks.py`. Each row shows one state of
`verify_ledger.py --run-reach-checks`, run with `--project-root` set to this folder.

## 3. Audit findings

| # | Target | Finding | Urgency | Risk: Fix | Risk: No Fix | ROI | Blast Radius | Fix Effort | Status |
|---|---|---|---|---|---|---|---|---|---|
| A1 | 🟡 LATER | LegacyCache drops a pending write on eviction. No caller outside the cache yet. **Reachable when:** app code uses LegacyCache. **Reach check:** `grep -rln "LegacyCache" app --exclude-dir=cache` expect: no output | 🟡 HIGH | 🟢 Medium | 🟡 High | 🟢 Good | ⚪ 1 file | Small | `@status:open` `@likelihood:rare` `@basis:reasoned` Unreachable today. |
| A2 | 🟡 LATER | BetaSync retries forever on a revoked token. **Reachable when:** the app imports BetaSync. **Reach check:** `grep -rln "BetaSync" app` expect: no output | 🟡 HIGH | 🟢 Medium | 🟡 High | 🟢 Good | ⚪ 1 file | Small | `@status:open` `@likelihood:improbable` `@basis:reasoned` Rated before main imported it. |
| A3 | 🔵 NEXT | BetaSync logs the token on retry. **Reachable when:** the app imports BetaSync. **Reach check:** `grep -rln "BetaSync" app` | 🟢 MEDIUM | ⚪ Low | 🟢 Medium | 🟢 Good | ⚪ 1 file | Trivial | `@status:open` `@likelihood:likely` `@basis:reasoned` Re-rated once the import landed. |
| A4 | 🟡 LATER | Export writes a partial file when cancelled. **Reachable when:** the export screen exists. **Reach check:** `test -e app/feature/Export.txt` expect: exit 1 | 🟢 MEDIUM | 🟢 Medium | 🟢 Medium | 🟢 Good | ⚪ 1 file | Small | `@status:open` `@likelihood:rare` `@basis:reasoned` No export screen yet. |
| A5 | ⚪ SOMEDAY | A check written with a forbidden option. **Reachable when:** never, this row tests refusal. **Reach check:** `find app -name "*.tmp" -delete` | ⚪ LOW | ⚪ Low | ⚪ Low | 🟡 Marginal | ⚪ 1 file | Trivial | `@status:open` `@likelihood:improbable` `@basis:reasoned` Refused, never run. |
| A6 | 🟡 LATER | Closed row whose check would flip. **Reachable when:** the app imports BetaSync. **Reach check:** `grep -rln "BetaSync" app` | ⚪ LOW | ⚪ Low | ⚪ Low | 🟢 Good | ⚪ 1 file | Trivial | `@status:withdrawn` Superseded; skipped, not run. |
| A7 | 🟡 LATER | Rated reach-rare with no command to check it. **Reachable when:** phase 3. | ⚪ LOW | ⚪ Low | 🟢 Medium | 🟢 Good | ⚪ 1 file | Small | `@status:open` `@likelihood:rare` `@basis:reasoned` Needs a reach check. |
| A8 | 🟡 LATER | Export to disk skips the size check; the feature flag is still off. → see detail block **A8** | 🟢 MEDIUM | 🟢 Medium | 🟢 Medium | 🟢 Good | ⚪ 1 file | Small | `@status:open` `@likelihood:improbable` `@basis:reasoned` Flag off. |

### Detail - Audit findings

- **A8** - The export path never checks free space. Unreachable while the flag is false.
  **Reachable when:** the export flag is turned on.
  **Reach check:** `grep -n "exportEnabled = false" app/config.txt` expect: output (the flag is still off)
