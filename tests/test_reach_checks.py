#!/usr/bin/env python3
"""Reach checks: a reach-rare row's command is re-run, safely, only when asked.

Why this file exists
--------------------
A row rated rare or improbable only because today's code cannot reach it carries a
`**Reach check:**` command (DESIGN-v2.16-reach-checks.md). `verify_ledger.py
--run-reach-checks` runs those commands so an expired rating is noticed. The
commands come from a markdown file many hands edit, so most of this file tests the
refusals: anything outside a read-only allow-list, any shell syntax, any path
outside the project. The rest pins the states (unreachable, reachable, refused,
failed, skipped), the rule that only a still-low rating makes a flip a finding,
and that plain `verify` runs nothing.

Run:  python3 -m unittest discover -s tests -p test_reach_checks.py
"""
from __future__ import annotations

import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "skills" / "unforget" / "scripts"
FIXTURE = ROOT / "tests" / "fixtures" / "reach-project"
sys.path.insert(0, str(SCRIPTS))
import reach_check  # noqa: E402
import verify_ledger  # noqa: E402


def run_verify(*args: str) -> tuple[int, dict]:
    proc = subprocess.run([sys.executable, str(SCRIPTS / "verify_ledger.py"), *args],
                          capture_output=True, text=True)
    return proc.returncode, json.loads(proc.stdout)


HEADER = ("| # | Target | Finding | Urgency | Risk: Fix | Risk: No Fix | ROI | Blast Radius "
          "| Fix Effort | Status |\n|---|---|---|---|---|---|---|---|---|---|\n")


def ledger(*rows: str, detail: str = "") -> str:
    text = "<!-- unforget-format: v2 -->\n## 3. Audit findings\n\n" + HEADER + "\n".join(rows) + "\n"
    if detail:
        text += "\n### Detail - Audit findings\n\n" + detail + "\n"
    return text


def row(rid: str, finding: str, status: str = "`@status:open` `@likelihood:rare` `@basis:reasoned` x") -> str:
    return (f"| {rid} | 🟡 LATER | {finding} | 🟢 MEDIUM | ⚪ Low | 🟢 Medium | 🟢 Good | ⚪ 1 file "
            f"| Small | {status} |")


class FixtureStates(unittest.TestCase):
    """The sanitized fixture holds one row per state."""

    @classmethod
    def setUpClass(cls):
        cls.code, cls.out = run_verify("--file", str(FIXTURE / "UNFORGET.md"),
                                       "--run-reach-checks", "--project-root", str(FIXTURE))
        cls.states = {r["id"]: r["state"] for r in cls.out["reach_checks"]}
        cls.checks = {(f["check"], f["id"]): f["severity"] for f in cls.out["findings"]}

    def test_each_row_reaches_its_state(self):
        self.assertEqual(self.states, {
            "A1": "unreachable", "A2": "reachable", "A3": "reachable", "A4": "unreachable",
            "A5": "refused", "A6": "skipped", "A8": "unreachable"})

    def test_flip_on_a_still_low_rating_is_an_error(self):
        self.assertEqual(self.checks.get(("reach-flipped", "A2")), "error")
        self.assertEqual(self.out["reach_flipped"], ["A2"])
        self.assertFalse(self.out["gate_pass"])
        self.assertEqual(self.code, 1)

    def test_flip_on_a_re_rated_row_is_not_a_finding(self):
        self.assertNotIn(("reach-flipped", "A3"), self.checks)

    def test_refusal_is_an_error_and_nothing_ran(self):
        self.assertEqual(self.checks.get(("reach-check-refused", "A5")), "error")
        a5 = next(r for r in self.out["reach_checks"] if r["id"] == "A5")
        self.assertNotIn("exit", a5)

    def test_label_without_command_warns(self):
        self.assertEqual(self.checks.get(("reach-check-incomplete", "A7")), "warn")

    def test_detail_bullet_check_and_output_expectation(self):
        a8 = next(r for r in self.out["reach_checks"] if r["id"] == "A8")
        self.assertEqual((a8["source"], a8["expect"]), ("detail", "output"))

    def test_reach_check_path_does_not_trip_stale_recipe(self):
        self.assertNotIn(("stale-recipe", "A4"), self.checks)

    def test_advisory_names_the_expired_row(self):
        self.assertIn("1 rating(s) expired: A2", self.out["advisory"])


class PlainVerifyRunsNothing(unittest.TestCase):
    def test_no_flag_no_execution(self):
        argv = ["verify_ledger.py", "--file", str(FIXTURE / "UNFORGET.md")]
        buf = io.StringIO()
        with mock.patch.object(sys, "argv", argv), \
                mock.patch.object(reach_check, "run_command", side_effect=AssertionError("ran")), \
                mock.patch.object(reach_check.subprocess, "Popen", side_effect=AssertionError("ran")), \
                redirect_stdout(buf):
            verify_ledger.main()
        out = json.loads(buf.getvalue())
        self.assertNotIn("reach_checks", out)
        self.assertNotIn("reach-flipped", {f["check"] for f in out["findings"]})
        # The label check needs nothing run, so it is always on.
        self.assertIn("reach-check-incomplete", {f["check"] for f in out["findings"]})


class Refusals(unittest.TestCase):
    """validate() must refuse before anything runs."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        (self.tmp / "app").mkdir()
        (self.tmp / "app" / "a.txt").write_text("x\n")

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def refused(self, command: str, why: str):
        with self.assertRaises(reach_check.Refused, msg=command) as ctx:
            reach_check.validate(command, self.tmp)
        self.assertIn(why, str(ctx.exception), command)

    def test_shell_syntax(self):
        for cmd in ('grep x app | head', 'grep x app; rm -rf app', 'grep x app && ls',
                    'grep x app > out.txt', 'grep x < app/a.txt', 'grep x app &', '(grep x app)'):
            self.refused(cmd, "shell operator")
        for cmd in ('grep $(whoami) app', 'grep "$HOME" app', 'grep ${X} app', 'grep $X app'):
            self.refused(cmd, "'$' expansion")
        self.refused('grep "x app', "unbalanced quote")
        self.refused("grep x app\nrm -rf app", "more than one line")

    def test_programs_outside_the_allow_list(self):
        for cmd in ("cat app/a.txt", "sed -n 1p app/a.txt", "rm -rf app", "python3 -c 1",
                    "sh -c 'grep x app'", "curl http://example.invalid", "/usr/bin/grep x app",
                    "./grep x app", "xargs grep x"):
            self.refused(cmd, "not allowed")

    def test_options_that_run_or_write(self):
        for cmd in ("find app -delete", "find app -exec cat {} +", "find app -execdir ls +",
                    "find app -ok ls", "find app -fprint out.txt", "find app -fls out.txt"):
            self.refused(cmd, "read-only")
        for cmd in ("rg --pre cat x app", "rg --pre=cat x app", "rg --pre-glob '*' x app",
                    "rg --hostname-bin=sh x app", "rg --search-zip x app"):
            self.refused(cmd, "runs other programs")
        for cmd in ("rg -z x app", "rg -nz x app"):
            self.refused(cmd, "decompression")
        # A "--" that is an option's value is not the end of options: rg still reads
        # --pre after "-e --", so the scan never stops at "--".
        for cmd in ("rg -e -- --pre=cat x app", "rg -e -- --pre cat x app", "rg -e -- --search-zip x app"):
            self.refused(cmd, "runs other programs")
        self.refused("rg -e -- -z x app", "decompression")

    def test_options_that_follow_symlinks(self):
        for cmd in ("grep -R x app", "grep -rnR x app", "grep --dereference-recursive x app",
                    "rg -L x app", "rg -nL x app", "rg --follow x app", "rg -e -- --follow x app",
                    "find -L app -name x", "find app -follow -name x", "ls -L app", "ls -lL app",
                    "ls --dereference app",
                    # getopt_long takes any unambiguous prefix of a long option
                    "grep --dereference x app", "grep --deref x app", "ls --deref app",
                    # BSD grep (macOS): -S follows all links, -O those named on the command line
                    "grep -rS x app", "grep -rO x app",
                    # BSD find clusters its leading options
                    "find -xL app -name x", "find -sL app"):
            self.refused(cmd, "follows symlinks")
        # same letters, other meanings: grep -L lists files without a match, rg -l lists files
        for cmd in ("grep -rL x app", "rg -l x app", "test -L app/a.txt", "find -x app -name x"):
            reach_check.validate(cmd, self.tmp)

    def test_paths_outside_the_project(self):
        self.refused("grep -r x ..", "outside the project root")
        self.refused(f"grep -r x {self.tmp.parent}", "outside the project root")
        self.refused("ls /", "outside the project root")
        if Path("/etc/hosts").exists():
            self.refused("grep -f/etc/hosts app", "outside the project root")
            self.refused("grep --file=/etc/hosts app", "outside the project root")
            # a value glued after a cluster of flags: grep reads -rf/etc/hosts as -r -f /etc/hosts
            self.refused("grep -rf/etc/hosts app", "outside the project root")
            self.refused("grep -rnf/etc/hosts app", "outside the project root")
        os.symlink(self.tmp.parent, self.tmp / "out")
        self.refused("grep -r x out", "outside the project root")

    def test_expansions_a_shell_would_do(self):
        self.refused("ls ~/", "'~'")
        self.refused("grep x app/*.txt", "unquoted glob")
        self.refused("find app -name *.txt", "unquoted glob")

    def test_allowed_commands_pass(self):
        for cmd, argv in (
            ('grep -rln "x" app --exclude-dir=cache', ["grep", "-rln", "x", "app", "--exclude-dir=cache"]),
            ('grep -rnE "a|b" app', ["grep", "-rnE", "a|b", "app"]),
            ("grep --include=*.txt -rl x app", ["grep", "--include=*.txt", "-rl", "x", "app"]),
            ('grep -rn "/api/v1" app', ["grep", "-rn", "/api/v1", "app"]),
            ('grep "end$" app/a.txt', ["grep", "end$", "app/a.txt"]),
            ("grep 'cost: $5' app", ["grep", "cost: $5", "app"]),
            ("test -e app/missing.txt", ["test", "-e", "app/missing.txt"]),
            ('find app -name "*.txt"', ["find", "app", "-name", "*.txt"]),
            ("rg -n x app", ["rg", "-n", "x", "app"]),
            ("ls app", ["ls", "app"]),
        ):
            self.assertEqual(reach_check.validate(cmd, self.tmp), argv, cmd)


class Parsing(unittest.TestCase):
    def spec(self, text: str, table=True):
        return reach_check.parse_reach(text, table)

    def test_expectations(self):
        base = "**Reach check:** `grep -rn X app`"
        cases = {
            "": {"kind": "no-output"},
            " (no output = still unreachable)": {"kind": "no-output"},
            " expect: no output while P3 is unwired": {"kind": "no-output"},
            " — expect: empty.": {"kind": "no-output"},
            " expect: output (flag still off)": {"kind": "output"},
            " expect: exit 1": {"kind": "exit", "code": 1},
        }
        for tail, want in cases.items():
            s = self.spec(base + tail)
            self.assertEqual((s["expect"], s["parse_error"]), (want, None), tail)

    def test_unreadable_expectation_is_refused(self):
        s = self.spec("**Reach check:** `grep X app` expect: a green light")
        self.assertIsNone(s["expect"])
        self.assertIn("unreadable expectation", s["parse_error"])

    def test_later_verify_recipe_expectation_is_not_borrowed(self):
        s = self.spec("**Reach check:** `grep X app` **Verify-still-open:** `grep Y app` expect: output")
        self.assertEqual(s["expect"], {"kind": "no-output"})

    def test_escaped_pipe_in_a_table_cell(self):
        self.assertEqual(self.spec(r"**Reach check:** `grep -E 'a\|b' app`")["command"], "grep -E 'a|b' app")
        self.assertEqual(self.spec(r"**Reach check:** `grep 'a\|b' app`", table=False)["command"],
                         r"grep 'a\|b' app")

    def test_label_without_code_span(self):
        s = self.spec("**Reach check:** grep X app")
        self.assertIsNone(s["command"])
        self.assertIn("backticks", s["parse_error"])

    def test_row_wins_over_detail(self):
        text = ledger(row("A1", "f. **Reachable when:** P3. **Reach check:** `grep ROW app`"),
                      detail="- **A1** - body. **Reach check:** `grep DETAIL app`")
        [r] = reach_check.collect(text)
        self.assertEqual((r["spec"]["command"], r["source"]), ("grep ROW app", "row"))

    def test_incomplete_both_directions(self):
        text = ledger(row("A1", "f. **Reachable when:** P3."),
                      row("A2", "f. **Reach check:** `grep X app`"),
                      row("A3", "f. **Reachable when:** P3.", "`@status:withdrawn` gone"))
        found = {(f["id"]) for f in reach_check.incomplete_findings(text)}
        self.assertEqual(found, {"A1", "A2"})


class Running(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        (self.tmp / "app").mkdir()
        (self.tmp / "app" / "a.txt").write_text("hello\n")

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def run_ledger(self, finding: str, root=None, likelihood="rare"):
        text = ledger(row("A1", "f. **Reachable when:** P3. " + finding,
                          f"`@status:open` `@likelihood:{likelihood}` `@basis:reasoned` x"))
        return reach_check.run_all(text, self.tmp if root is None else root, 5)

    def test_a_check_that_prints_nothing_needs_an_exit_expectation(self):
        # test and grep -q print nothing whether or not the code changed, so an
        # output expectation (the default included) would read unreachable forever.
        for check in ("`test -e app/a.txt`", "`test -e app/a.txt` expect: output",
                      "`grep -rq hello app`", "`grep --quiet hello app`", "`rg -q hello app`",
                      "`grep -rlq hello app`", "`grep --qui hello app`"):
            [res], findings = self.run_ledger("**Reach check:** " + check)
            self.assertEqual(res["state"], "refused", check)
            self.assertIn("expect: exit", res["reason"], check)
            self.assertEqual([f["check"] for f in findings], ["reach-check-refused"], check)
        for check, state in (("`test -e app/a.txt` expect: exit 1", "reachable"),
                             ("`grep -rq hello app` expect: exit 1", "reachable"),
                             ("`grep -rq nope app` expect: exit 1", "unreachable"),
                             ("`grep -eq app/a.txt`", "unreachable")):  # -eq: the pattern is "q"
            [res], _ = self.run_ledger("**Reach check:** " + check)
            self.assertEqual(res["state"], state, check)

    def test_program_error_is_failed_not_unreachable(self):
        # A typo'd path makes grep exit 2 with no output: it must not read as "still unreachable".
        [res], findings = self.run_ledger("**Reach check:** `grep -rn hello app/nope`")
        self.assertEqual(res["state"], "failed")
        self.assertEqual([(f["check"], f["severity"]) for f in findings], [("reach-check-failed", "error")])

    def test_no_project_root_is_failed(self):
        text = ledger(row("A1", "f. **Reachable when:** P3. **Reach check:** `grep x app`"))
        [res], findings = reach_check.run_all(text, None)
        self.assertEqual(res["state"], "failed")
        self.assertEqual(findings[0]["check"], "reach-check-failed")

    def test_unrated_row_counts_as_low(self):
        text = ledger(row("A1", "f. **Reachable when:** P3. **Reach check:** `grep -rl hello app`",
                          "`@status:open` x"))
        _, findings = reach_check.run_all(text, self.tmp)
        self.assertEqual([f["check"] for f in findings], ["reach-flipped"])

    def test_program_missing_from_safe_path(self):
        with mock.patch.object(reach_check, "SAFE_PATH", str(self.tmp / "empty")):
            [res], _ = self.run_ledger("**Reach check:** `grep x app`")
        self.assertEqual(res["state"], "failed")
        self.assertIn("not found", res["reason"])

    def test_timeout(self):
        res = reach_check.run_command(["sleep", "5"], self.tmp, 0.2)
        self.assertEqual(res["state"], "failed")
        self.assertIn("timed out", res["reason"])

    @unittest.skipIf(reach_check.resource is None, "needs POSIX resource limits")
    def test_output_cap_stops_a_flood(self):
        res = reach_check.run_command(["yes"], self.tmp, 10)
        self.assertTrue(res["overflow"] and res["has_output"] and res["truncated"])
        self.assertLessEqual(len(res["output_head"]), reach_check.HEAD_LINES)
        self.assertEqual(reach_check.evaluate("grep", {"kind": "no-output"}, res)[0], "reachable")
        self.assertEqual(reach_check.evaluate("test", {"kind": "exit", "code": 1}, res)[0], "failed")

    def test_child_gets_a_minimal_environment(self):
        with mock.patch.dict(os.environ, {"UNFORGET_SECRET": "s3cret", "RIPGREP_CONFIG_PATH": "/x"}):
            res = reach_check.run_command(["env"], self.tmp, 5)
        names = sorted(line.split("=", 1)[0] for line in res["output_head"])
        self.assertEqual(names, ["LC_ALL", "PATH"])

    def test_runs_in_the_project_root(self):
        [res], _ = self.run_ledger("**Reach check:** `ls app` expect: output")
        self.assertEqual((res["state"], res["output_head"]), ("unreachable", ["a.txt"]))

    def test_default_root_is_the_git_top_level(self):
        if shutil.which("git") is None:
            self.skipTest("git not installed")
        subprocess.run(["git", "init", "-q", str(self.tmp)], check=True)
        sub = self.tmp / "docs"
        sub.mkdir()
        (sub / "UNFORGET.md").write_text(ledger(row(
            "A1", "f. **Reachable when:** P3. **Reach check:** `grep -rl hello app`")))
        code, out = run_verify("--file", str(sub / "UNFORGET.md"), "--run-reach-checks")
        self.assertEqual(Path(out["project_root"]).resolve(), self.tmp.resolve())
        self.assertEqual(out["reach_flipped"], ["A1"])
        self.assertEqual(code, 1)


if __name__ == "__main__":
    unittest.main()
