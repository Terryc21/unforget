#!/usr/bin/env python3
r"""Reach checks: re-run a reach-rare row's command so an expired rating is noticed.

A "reach-rare" row is rated rare or improbable only because today's code cannot
reach it. It carries two labels (reference/format.md § Reach checks):

    **Reachable when:** <the event that would make it reachable>
    **Reach check:** `<read-only command>` expect: no output | output | exit N

`verify_ledger.py --run-reach-checks` calls `run_all` to run every unfinished
row's check and compare the result with the row's stated expectation. Plain
`verify` only calls `incomplete_findings`, which runs nothing.

The command comes from a markdown file that many hands edit, so it is treated as
untrusted input (DESIGN-v2.16-reach-checks.md § Part 3). It is never given to a
shell. It runs only if:
  - it has no shell syntax (operators, expansions, unquoted globs or `~`), which
    is refused rather than passed through as literal text;
  - its program is one of grep, rg, test, ls, find, named bare and resolved
    against a fixed PATH;
  - it uses none of the options that make those programs run or write
    (find -exec/-delete/..., rg --pre/--search-zip/...), or that follow symlinks
    while recursing (grep -R/-S/-O, rg -L, find -L, ls -L), anywhere in the command;
  - no argument names an existing path outside the project root;
  - its expectation can change: `test`, or grep/rg with -q, prints nothing either
    way, so it needs `expect: exit N` (check_expectation);
and then with a minimal environment, stdin closed, a timeout and an output cap.

Usage (standalone, for debugging one ledger; verify is the normal entry):
  python3 reach_check.py --file <UNFORGET.md> [--project-root DIR] [--timeout 30] [--run]
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import parse_status  # noqa: E402

try:  # POSIX only; on other systems the output cap falls back to reading less.
    import resource
except ImportError:  # pragma: no cover
    resource = None

ALLOWED_PROGRAMS = ("grep", "rg", "test", "ls", "find")
# Searched in this order instead of the caller's PATH, so a `grep` planted in the
# project or in a node_modules/.bin earlier on PATH is never the one that runs.
SAFE_PATH = "/usr/bin:/bin:/usr/local/bin:/opt/homebrew/bin"

FIND_FORBIDDEN = {"-exec", "-execdir", "-ok", "-okdir", "-delete", "-rm",
                  "-fprint", "-fprint0", "-fprintf", "-fls"}
RG_FORBIDDEN_LONG = ("--pre", "--pre-glob", "--hostname-bin", "--search-zip")
# Options that follow symlinks while recursing, which would carry a check outside the
# project through a link inside it: (short letters, long names) per program. grep
# covers both implementations: GNU -R follows links; BSD grep (macOS) follows them with
# -S, or -O for links named on the command line. Without these, recursion does not
# follow links, and every path named on the command line is already checked.
FOLLOW_OPTIONS = {"grep": ("RSO", ("--dereference-recursive",)),
                  "rg": ("L", ("--follow",)),
                  "ls": ("L", ("--dereference",))}
# find takes -L alone or, on BSD (getopt), in a cluster of its leading options
# (-xL, -sL); -follow is a whole-word primary.
FIND_FOLLOW = {"-follow"}
FIND_LEADING_CLUSTER = re.compile(r"^-[EHLPXdfsx]+$")

# Generous on purpose: a timeout is an error that blocks promote, and a first grep over
# an 807-file tree on a cold external drive took over 5 s (measured 12/04/2026).
DEFAULT_TIMEOUT = 30.0
HEAD_LINES = 20          # lines of output kept in the report
HEAD_BYTES = 4096        # bytes of output kept in the report
FILE_SIZE_LIMIT = 1 << 20  # RLIMIT_FSIZE for the child: output past 1 MiB stops it

# Findings on these ratings mean "the low rating has expired". A row re-rated
# above them already reflects reachability, so a flip is no longer a finding.
LOW_RATINGS = {"rare", "improbable", None}

REACH_CHECK_LABEL = "**Reach check:**"
REACHABLE_WHEN_LABEL = "**Reachable when:**"
CODE_SPAN_RE = re.compile(r"(`+)(.+?)(?<!`)\1(?!`)")
EXPECT_RE = re.compile(r"expect:\s*([^.;,()]*)", re.IGNORECASE)
# Matched as a leading phrase, so "expect: no output while P3 is unwired" reads.
NO_OUTPUT_WORDS = ("no output", "no matches", "no match", "nothing", "empty")
OUTPUT_WORDS = ("some output", "non-empty", "nonempty", "a match", "matches", "output")
EXIT_RE = re.compile(r"^exit\s+(\d{1,3})\b")


# ---------------------------------------------------------------------------
# Parsing the labels


def _label_text(source: str, label: str) -> str | None:
    """Text after the first `label` in `source`, up to the end of its line."""
    i = source.find(label)
    if i < 0:
        return None
    rest = source[i + len(label):]
    return rest.split("\n", 1)[0]


def _cell_tail(text: str) -> str:
    """Cut at the next bold label or unescaped table pipe: the clause that follows
    the code span belongs to this check, not to a later Verify-still-open."""
    stop = len(text)
    for m in (re.search(r"\*\*", text), re.search(r"(?<!\\)\|", text)):
        if m:
            stop = min(stop, m.start())
    return text[:stop]


def parse_expectation(tail: str) -> tuple[dict | None, str | None]:
    """({"kind": ..., "code": ...}, None), or (None, reason) for an unreadable one."""
    m = EXPECT_RE.search(tail)
    if not m:
        return {"kind": "no-output"}, None
    words = re.sub(r"\s+", " ", m.group(1)).strip().strip("`*_ ").lower()
    def leads(phrases):
        return any(words == ph or words.startswith(ph + " ") for ph in phrases)
    if leads(NO_OUTPUT_WORDS):
        return {"kind": "no-output"}, None
    if leads(OUTPUT_WORDS):
        return {"kind": "output"}, None
    em = EXIT_RE.match(words)
    if em:
        return {"kind": "exit", "code": int(em.group(1))}, None
    return None, (f"unreadable expectation {m.group(1).strip()!r}; write "
                  "'expect: no output', 'expect: output' or 'expect: exit N'")


def expectation_text(expect: dict | None) -> str:
    if not expect:
        return "?"
    if expect["kind"] == "exit":
        return f"exit {expect['code']}"
    return "no output" if expect["kind"] == "no-output" else "output"


def parse_reach(source: str, in_table_row: bool) -> dict | None:
    """The reach check in one source (a table row or a detail bullet), or None."""
    after = _label_text(source, REACH_CHECK_LABEL)
    if after is None:
        return None
    span = CODE_SPAN_RE.search(after)
    if not span or after[:span.start()].strip(" —–-:"):
        return {"command": None, "expect": None,
                "parse_error": "the label is not followed by a `command` in backticks"}
    command = span.group(2).strip()
    if in_table_row:
        # GFM renders an escaped \| in a cell as |, code spans included.
        command = command.replace("\\|", "|")
    tail = _cell_tail(after[span.end():])
    expect, err = parse_expectation(tail)
    return {"command": command, "expect": expect, "parse_error": err}


def collect(text: str) -> list[dict]:
    """Every table row with either label. Row text wins over its detail bullet."""
    details = parse_status.detail_blocks(text)
    out = []
    for line, headers in parse_status.row_contexts(text):
        rid = parse_status.ROW_ID_RE.match(line)[1]
        detail = details.get(rid, "")
        spec = parse_reach(line, True)
        source = "row"
        if spec is None:
            spec = parse_reach(detail, False)
            source = "detail"
        when = _label_text(line, REACHABLE_WHEN_LABEL)
        if when is None:
            when = _label_text(detail, REACHABLE_WHEN_LABEL)
        if spec is None and when is None:
            continue
        parsed = parse_status.parse_row(line, headers, detail)
        if when is not None:
            when = _cell_tail(when).strip() or None
        out.append({
            "id": rid,
            "completed": bool(parsed.get("completed")),
            "likelihood": parsed.get("likelihood"),
            "reachable_when": when,
            "has_reachable_when": _label_text(line + "\n" + detail, REACHABLE_WHEN_LABEL) is not None,
            "spec": spec,
            "source": source if spec else None,
        })
    return out


def incomplete_findings(text: str, rows: list[dict] | None = None) -> list[dict]:
    """warn: an unfinished row carrying one label without the other. Runs nothing."""
    rows = collect(text) if rows is None else rows
    out = []
    for r in rows:
        if r["completed"]:
            continue
        if r["spec"] is None:
            out.append(_finding("warn", "reach-check-incomplete", r["id"],
                                "has 'Reachable when:' but no 'Reach check:' command, so nothing "
                                "can tell when the rating expires; add one, or rate the row path-rare"))
        elif not r["has_reachable_when"]:
            out.append(_finding("warn", "reach-check-incomplete", r["id"],
                                "has a 'Reach check:' but no 'Reachable when:' naming the event "
                                "it watches for"))
    return out


# ---------------------------------------------------------------------------
# Validating a command


class Refused(Exception):
    pass


def _words(command: str) -> list[tuple[str, bool, bool]]:
    """Split like a POSIX shell would, without expanding anything.

    Returns (word, has_unquoted_glob, starts_with_unquoted_tilde) per word, and
    raises Refused for any syntax a shell would have acted on: without a shell it
    would reach the program as literal text and change what the check means.
    """
    words: list[tuple[str, bool, bool]] = []
    cur: list[str] = []
    in_word = glob = tilde = False
    quote = None
    i, n = 0, len(command)
    while i < n:
        c = command[i]
        if quote == "'":
            if c == "'":
                quote = None
            else:
                cur.append(c)
            i += 1
            continue
        if c in "\n\r":
            raise Refused("the command spans more than one line")
        if c == "`":
            raise Refused("backtick command substitution")
        if c == "$" and i + 1 < n and re.match(r"[A-Za-z_{(0-9@*#?$!-]", command[i + 1]):
            raise Refused("'$' expansion; reach checks run without a shell, so put the text in single quotes")
        if quote == '"':
            if c == '"':
                quote = None
            elif c == "\\" and i + 1 < n and command[i + 1] in '"\\$`':
                cur.append(command[i + 1])
                i += 1
            else:
                cur.append(c)
            i += 1
            continue
        # unquoted
        if c.isspace():
            if in_word:
                words.append(("".join(cur), glob, tilde))
            cur, in_word, glob, tilde = [], False, False, False
            i += 1
            continue
        if c in "|&;<>()":
            raise Refused(f"shell operator {c!r}; reach checks run without a shell, so pipes, "
                          "redirections and command lists cannot work (use the program's own options)")
        if c in "'\"":
            quote = c
            in_word = True
            i += 1
            continue
        if c == "\\":
            if i + 1 < n:
                cur.append(command[i + 1])
                in_word = True
            i += 2
            continue
        if c == "~" and not in_word:
            tilde = True
        if c in "*?[":
            glob = True
        cur.append(c)
        in_word = True
        i += 1
    if quote:
        raise Refused("unbalanced quote")
    if in_word:
        words.append(("".join(cur), glob, tilde))
    return words


def _inside(root: Path, p: Path) -> bool:
    try:
        p.relative_to(root)
        return True
    except ValueError:
        return False


def _check_paths(argv: list[str], root: Path) -> None:
    """Refuse any argument naming an existing path outside the project root.

    A word that names nothing on disk is left alone: it cannot be read, and grep
    patterns such as "/api/v1" look like absolute paths."""
    real_root = Path(os.path.realpath(root))
    for word in argv[1:]:
        candidates = [word]
        if word.startswith("-") and "=" in word:
            candidates = [word.split("=", 1)[1]]
        elif word.startswith("-") and not word.startswith("--") and len(word) > 2 and "/" in word:
            # A value glued to a short option, possibly after a cluster of flags:
            # -f/etc/x, -rf/etc/x. Try the text after each leading option letter.
            candidates = []
            for k in range(2, len(word)):
                candidates.append(word[k:])
                if not word[k].isalpha():
                    break
        elif word.startswith("-"):
            continue
        for cand in candidates:
            if not cand:
                continue
            p = Path(cand) if os.path.isabs(cand) else root / cand
            if os.path.lexists(p) and not _inside(real_root, Path(os.path.realpath(p))):
                raise Refused(f"argument {cand!r} names a path outside the project root")


def _short_cluster(a: str) -> bool:
    return a.startswith("-") and not a.startswith("--") and len(a) > 1


# grep and ls parse long options with getopt_long, which accepts any unambiguous
# prefix: `grep --deref` is --dereference-recursive. rg's own parser takes only whole
# names. A prefix that could stand for a forbidden option is refused, even one getopt
# would reject as ambiguous.
PREFIX_LONG_OPTIONS = {"grep", "ls"}


def _is_long(prog: str, a: str, name: str) -> bool:
    opt = a.split("=", 1)[0]
    if opt == name:
        return True
    return prog in PREFIX_LONG_OPTIONS and len(opt) > 2 and opt.startswith("--") and name.startswith(opt)


def _check_program_options(prog: str, args: list[str]) -> None:
    """Every argument is checked, a `--` included: rg -e -- --pre=cat takes "--" as
    the pattern and still reads --pre as an option, so stopping at `--` would let it
    through. A pattern that only looks like a forbidden option is refused too; the
    refusal says why, and the check can be rewritten."""
    if prog == "find":
        for a in args:
            if a in FIND_FORBIDDEN:
                raise Refused(f"find {a} runs or writes; reach checks are read-only")
            if a in FIND_FOLLOW or (FIND_LEADING_CLUSTER.match(a) and "L" in a):
                raise Refused(f"find {a} follows symlinks, which can lead outside the project")
        return
    if prog in FOLLOW_OPTIONS:
        letter, longs = FOLLOW_OPTIONS[prog]
        for a in args:
            long_hit = any(_is_long(prog, a, name) for name in longs)
            short_hit = next((ch for ch in letter if _short_cluster(a) and ch in a[1:]), None)
            if long_hit or short_hit:
                raise Refused(f"{prog} {a.split('=', 1)[0] if long_hit else '-' + short_hit} follows symlinks, "
                              "which can lead outside the project")
    if prog == "rg":
        for a in args:
            if any(a == f or a.startswith(f + "=") for f in RG_FORBIDDEN_LONG):
                raise Refused(f"rg {a.split('=')[0]} runs other programs; reach checks may not")
            if _short_cluster(a) and "z" in a[1:]:
                raise Refused("rg -z runs decompression programs; reach checks may not")


def _prints_nothing(prog: str, args: list[str]) -> bool:
    """True when the program never prints, whatever it finds: `test`, and grep/rg
    told to be quiet. Only an exit-status expectation can tell its states apart."""
    if prog == "test":
        return True
    if prog not in ("grep", "rg"):
        return False
    for a in args:
        if any(_is_long(prog, a, name) for name in ("--quiet", "--silent")):
            return True
        if a.startswith("-") and not a.startswith("--"):
            for ch in a[1:]:
                if ch in "ef":  # -e/-f take a value; the rest of the word is that value
                    break
                if ch == "q":
                    return True
    return False


def check_expectation(argv: list[str], expect: dict) -> None:
    """Refuse a check whose expectation cannot change: one about output, on a
    program that never prints, reads the same in both states and never flips."""
    if expect["kind"] != "exit" and _prints_nothing(argv[0], argv[1:]):
        raise Refused(f"{argv[0]} {'prints nothing' if argv[0] == 'test' else 'with -q prints nothing'} "
                      f"either way, so 'expect: {expectation_text(expect)}' can never change; "
                      "write 'expect: exit 0' or 'expect: exit 1'")


def validate(command: str, root: Path) -> list[str]:
    """argv ready to run, or raise Refused naming the reason."""
    if not command or not command.strip():
        raise Refused("empty command")
    words = _words(command)
    if not words:
        raise Refused("empty command")
    try:  # belt and braces: our splitter and shlex must agree on the words
        if shlex.split(command) != [w for w, _, _ in words]:
            raise Refused("the command's quoting is ambiguous")
    except ValueError as exc:
        raise Refused(f"unreadable quoting ({exc})") from None
    prog = words[0][0]
    if "/" in prog or prog not in ALLOWED_PROGRAMS:
        raise Refused(f"program {prog!r} is not allowed; reach checks may use only "
                      + ", ".join(ALLOWED_PROGRAMS))
    for word, glob, tilde in words[1:]:
        if tilde:
            raise Refused(f"'~' in {word!r} would be expanded by a shell but not here")
        if glob and not word.startswith("-"):
            raise Refused(f"unquoted glob in {word!r} would be expanded by a shell but not here; "
                          "quote it if it is a pattern, or use --include/-name")
    argv = [w for w, _, _ in words]
    _check_program_options(prog, argv[1:])
    _check_paths(argv, root)
    return argv


# ---------------------------------------------------------------------------
# Running a command


def resolve_program(prog: str) -> str | None:
    return shutil.which(prog, path=SAFE_PATH)


CPU_SECONDS = 60


def _limit_child():  # runs in the child between fork and exec (POSIX)
    if resource is not None:
        resource.setrlimit(resource.RLIMIT_FSIZE, (FILE_SIZE_LIMIT, FILE_SIZE_LIMIT))
        resource.setrlimit(resource.RLIMIT_CPU, (CPU_SECONDS, CPU_SECONDS))


def _error_exit(prog: str, code: int) -> bool:
    """True when the exit status means the program itself failed."""
    if code < 0:
        return True
    if prog in ("grep", "rg", "test"):
        return code >= 2
    if prog == "find":
        return code != 0
    return False  # ls: a missing path (exit 1 or 2) is the signal some checks want


def run_command(argv: list[str], root: Path, timeout: float) -> dict:
    exe = resolve_program(argv[0])
    if exe is None:
        return {"state": "failed", "reason": f"{argv[0]} not found on {SAFE_PATH}"}
    env = {"PATH": SAFE_PATH, "LC_ALL": "C"}
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        try:
            proc = subprocess.Popen(
                [exe] + argv[1:], cwd=str(root), env=env, shell=False,
                stdin=subprocess.DEVNULL, stdout=out, stderr=err,
                preexec_fn=_limit_child if resource is not None else None,
                start_new_session=True, close_fds=True,
            )
        except OSError as exc:
            return {"state": "failed", "reason": f"could not start {argv[0]}: {exc}"}
        try:
            code = proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(proc.pid, 9)
            except (OSError, AttributeError):
                proc.kill()
            proc.wait()
            return {"state": "failed", "reason": f"timed out after {timeout:g}s"}
        out.seek(0)
        data = out.read(FILE_SIZE_LIMIT + 1)
        err.seek(0)
        errtext = err.read(HEAD_BYTES).decode("utf-8", "replace").strip()
    text = data.decode("utf-8", "replace")
    lines = text.splitlines()
    head, size = [], 0
    for ln in lines[:HEAD_LINES]:
        if size + len(ln) > HEAD_BYTES:
            break
        head.append(ln)
        size += len(ln) + 1
    # SIGXFSZ: the child hit the 1 MiB output cap. It printed plenty, so the
    # answer to "is there output?" is known; only its exit status is not.
    overflow = code == -getattr(signal, "SIGXFSZ", 25)
    return {
        "exit": code,
        "overflow": overflow,
        "has_output": bool(text.strip()),
        "output_head": head,
        "output_lines": len(lines),
        "truncated": len(head) < len(lines) or len(data) > FILE_SIZE_LIMIT,
        "stderr_head": errtext.splitlines()[:3],
    }


def evaluate(prog: str, expect: dict, res: dict) -> tuple[str, str | None]:
    """(state, reason) from a finished run."""
    code = res["exit"]
    if res.get("overflow"):
        if expect["kind"] == "exit":
            return "failed", "output passed the 1 MiB cap before the program exited, so its exit status is unknown"
    elif _error_exit(prog, code):
        why = "; ".join(res.get("stderr_head") or []) or f"exit {code}"
        return "failed", f"{prog} reported an error ({why}); an erroring check cannot vouch for the rating"
    if expect["kind"] == "no-output":
        still = not res["has_output"]
    elif expect["kind"] == "output":
        still = res["has_output"]
    else:
        still = code == expect["code"]
    return ("unreachable" if still else "reachable"), None


def _finding(sev: str, check: str, rid: str, message: str) -> dict:
    return {"severity": sev, "check": check, "id": rid, "message": message}


def project_root_for(ledger: Path) -> Path | None:
    try:
        top = subprocess.run(["git", "-C", str(ledger.resolve().parent), "rev-parse", "--show-toplevel"],
                             capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return Path(top.stdout.strip()) if top.returncode == 0 and top.stdout.strip() else None


def run_all(text: str, root: Path | None, timeout: float = DEFAULT_TIMEOUT,
            rows: list[dict] | None = None) -> tuple[list[dict], list[dict]]:
    """Run every unfinished row's reach check. Returns (results, findings).

    Severity is error for reach-flipped, reach-check-refused and
    reach-check-failed (DESIGN-v2.16 Decision 2): each means the low rating can no
    longer be shown to hold.
    """
    rows = collect(text) if rows is None else rows
    results, findings = [], []
    for r in rows:
        spec = r["spec"]
        if spec is None:
            continue
        entry = {"id": r["id"], "command": spec["command"], "expect": expectation_text(spec["expect"]),
                 "source": r["source"], "likelihood": r["likelihood"],
                 "reachable_when": r["reachable_when"]}
        results.append(entry)
        if r["completed"]:
            entry["state"] = "skipped"
            entry["reason"] = "row is closed"
            continue
        reason = spec.get("parse_error")
        argv = None
        if reason is None:
            if root is None:
                entry.update(state="failed", reason="no project root: the ledger is not in a git "
                                                    "repository; pass --project-root")
                findings.append(_finding("error", "reach-check-failed", r["id"], entry["reason"]))
                continue
            try:
                argv = validate(spec["command"], root)
                check_expectation(argv, spec["expect"])
            except Refused as exc:
                argv = None
                reason = str(exc)
        if argv is None:
            entry.update(state="refused", reason=reason)
            findings.append(_finding("error", "reach-check-refused", r["id"],
                                     f"reach check not run: {reason}"))
            continue
        res = run_command(argv, root, timeout)
        entry.update({k: v for k, v in res.items() if k not in ("state", "reason")})
        if res.get("state") == "failed":
            entry.update(state="failed", reason=res["reason"])
        else:
            state, why = evaluate(argv[0], spec["expect"], res)
            entry["state"] = state
            if why:
                entry["reason"] = why
        if entry["state"] == "failed":
            findings.append(_finding("error", "reach-check-failed", r["id"], entry["reason"]))
        elif entry["state"] == "reachable" and r["likelihood"] in LOW_RATINGS:
            rated = r["likelihood"] or "unrated"
            findings.append(_finding(
                "error", "reach-flipped", r["id"],
                f"reach check no longer matches 'expect: {entry['expect']}' "
                f"(exit {entry.get('exit')}, {entry.get('output_lines', 0)} line(s) of output), "
                f"so the {rated} rating has expired"
                + (f" (reachable when: {r['reachable_when']})" if r["reachable_when"] else "")
                + "; re-rate the row on the path it now has, or rewrite the check"))
    return results, findings


def main() -> int:
    ap = argparse.ArgumentParser(description="List (or with --run, run) a ledger's reach checks.")
    ap.add_argument("--file", required=True)
    ap.add_argument("--project-root")
    ap.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT)
    ap.add_argument("--run", action="store_true", help="run the checks (default: only list them)")
    args = ap.parse_args()
    path = Path(args.file)
    if not path.exists():
        print(json.dumps({"error": f"file not found: {path}"}), file=sys.stderr)
        return 2
    text = path.read_text(encoding="utf-8", errors="replace")
    rows = collect(text)
    if not args.run:
        json.dump({"file": str(path), "rows": rows, "findings": incomplete_findings(text, rows)}, sys.stdout)
        sys.stdout.write("\n")
        return 0
    root = Path(args.project_root) if args.project_root else project_root_for(path)
    results, findings = run_all(text, root, args.timeout, rows)
    json.dump({"file": str(path), "project_root": str(root) if root else None,
               "reach_checks": results, "findings": incomplete_findings(text, rows) + findings},
              sys.stdout)
    sys.stdout.write("\n")
    return 1 if any(f["severity"] == "error" for f in findings) else 0


if __name__ == "__main__":
    sys.exit(main())
