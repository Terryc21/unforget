# unforget

![Version](https://img.shields.io/github/v/tag/Terryc21/unforget?label=version&cacheSeconds=3600&v=2.16.0) ![Last commit](https://img.shields.io/github/last-commit/Terryc21/unforget?cacheSeconds=3600) ![Stars](https://img.shields.io/github/stars/Terryc21/unforget?style=flat&cacheSeconds=3600) ![Issues](https://img.shields.io/github/issues/Terryc21/unforget?cacheSeconds=3600) ![License](https://img.shields.io/github/license/Terryc21/unforget?cacheSeconds=3600) ![Codex + Claude Code](https://img.shields.io/badge/Codex%20%2B%20Claude%20Code-Skill-blueviolet)

> **One file. Four sections. Nothing slips.**

**Everything you meant to come back to, in one place.**

You put things off: a bug you couldn't reproduce, a plan you paused, a warning you'd rather
fix later. Right now those live in a `TODO` comment, a plan file, an audit report, a note to
yourself, and your memory. Months later, "what did I put off?" means checking all of them.

unforget puts them in one file, sorted by whether they block your next release. When you want
to look at that file, it shows you the slice you care about: the ten most urgent things, the
quick wins, or only what stands between you and shipping.

*5 min read · [every command](skills/unforget/reference/commands.md) · [the format](skills/unforget/reference/format.md) · [reports](skills/unforget/reference/html-report.md)*

---

## What it makes

One `UNFORGET.md` in your project. Each row is something you deferred. It's plain markdown, so
GitHub shows the file as a table like this one:

| # | Target | Finding | Urgency | Effort | Status |
|---|---|---|---|---|---|
| A1 | 🔴 THIS | Paywall lists a feature that ships free | 🟡 HIGH | Trivial | `@status:done-verified` `@verified:device` |
| A2 | 🔵 NEXT | Slow loading on the inventory screen | 🟢 MEDIUM | Small | `@status:open` |
| A3 | ⚪ SOMEDAY | Export stalls on a 10,000-item library | 🟢 MEDIUM | Medium | `@status:open` `@likelihood:rare` `@basis:reviewed` `@parked:likelihood` |

The words starting with `@` are for the tools, so they can read each row without guessing. A1 is
done and was checked on a real device. A2 is still open. A3 is real but rare: a reviewer agreed
it rarely happens, so it was set aside and stays out of your views until you pick it.

This example uses the short six-column layout. The default layout adds four rating columns: the
risk of fixing, the risk of leaving it, the value for the effort, and how many files it touches.

**Target** is the column that matters: *when does this have to be done?*

| Target | Must be done by |
|---|---|
| 🔴&nbsp;**THIS** | this release. The only target that stops you shipping. |
| 🔵&nbsp;**NEXT** | the release after this one. |
| 🟡&nbsp;**LATER** | two or more releases out. |
| ⚪&nbsp;**SOMEDAY** | no date. Written down so it isn't lost. |

The words are what count; the colored dots are only decoration. A ledger can use other markers
instead, such as 🚢 THIS, 🚢+1 NEXT, 🚢+2 LATER and 🌫️ SOMEDAY, which say "which release"
without reusing the red and yellow of the Urgency column.

When you're ready to ship, `/unforget promote` checks that every THIS row is really done, then
moves NEXT up to THIS and LATER up to NEXT. Nothing moves until you run it.

Underneath the table, each row gets a few lines of detail: why it matters, which files, and a
command to check whether it's still a problem. The table is the index; the detail is the story.

**[See a full example →](examples/UNFORGET.md)**

---

## Why "done" isn't good enough

Every row carries a status the skill can read, and there are two kinds of done:

- **`done-verified`:** fixed, and somebody checked.
- **`done-unverified`:** the code is written, but nobody has confirmed it works.

That second one still counts as **open**. It shows up in your list, and it stops a release
until it's proven.

> This exists because of a specific mistake: marking something done, believing it, and shipping.
> A row that says "done" because someone *said* so is not the same as a row that says done
> because it was checked, and only one of them should let you ship.

### When "rare" only means "not yet"

Some bugs are rated rare because nothing in today's code can reach them: no caller yet, a flag
turned off, a feature not wired up. That rating expires the day someone adds the caller, and
nobody remembers to look. So a row like that can carry a command that answers "can the code reach
this yet?":

```
**Reachable when:** the export screen ships.
**Reach check:** `grep -rln "ExportWriter" Sources --exclude-dir=Export` expect: no output
```

`verify --run-reach-checks` runs every such command and fails when a row still rated rare has
become reachable, so the rating gets revisited when the code changes, not when someone happens
to notice. The commands come from a markdown file, so they run without a shell and only from a
short list of read-only programs (`grep`, `rg`, `test`, `ls`, `find`), inside the project, with a
timeout. Anything else is refused and reported. Plain `verify` runs nothing.
[How it works →](skills/unforget/reference/verify.md#reach-checks---run-reach-checks)

---

## See your ledger your way

The file is the record. When you want to *look* at it, ask for a view. You get a standalone
page you can search, sort, filter and print, in light or dark mode. It opens in your browser as
soon as it's ready, and you're told where it's saved so you can open it again later. (Say "don't
open it" if you'd rather it didn't.) Making a view never changes your ledger.

Here is the default view (`/unforget report`), made from the bundled sample ledger, with the
two optional columns, **Likelihood** and **1-Star Risk**, added:

[![Default unfinished-work view of the sample ledger: summary counts, action filters, a search box, and a table whose column titles each carry a sort control](examples/unfinished-ledger.png)](examples/README.md)

**[Open the live table in your browser](https://terryc21.github.io/unforget/examples/unfinished-ledger.html)**
to try the sorting, filters and search yourself. It runs on the sample ledger, so nothing you
click there changes anything.

**Sort by any column.** Click a column title (ID, Item, Release target, Status, User impact and
the rest) to sort the table by it, and click the same title again to reverse the order.
**Reset filters & ranking** puts the report's own ranking back. To narrow the rows instead, type
in the search box, or set the **Release status** menu to **Blockers only**.

**Likelihood and 1-Star Risk** are not in your own reports until you ask for them, for example
`/unforget report: add the likelihood and 1-star risk columns`. Both sort by band, so their
titles sort like any other column.

The default table puts **who acts next** and **the next action** beside each item's release
target, status and user impact. Assignments inferred from the work are marked **Suggested**;
confirmed assignments show their source in the expandable details. If responsibility is
unclear, it stays **Unassigned**. Your label defaults to **You**, and the assistant's to
**Coding assistant**. Each project can save its own name and labels in its ledger registry;
names never carry over from another project.

Use **Needs me**, **Ready to work on**, **Awaiting verification**, or **Needs reconciliation**
to focus the table. Summary counts remain visible while you filter. Expand an item for its
source, ratings, dependencies and verification instructions. **Last checked** appears only
when an actual check and its evidence are recorded; generating a report does not verify work.
See [report settings and assignment rules](skills/unforget/reference/html-report.md#project-aware-identity)
for details.

Ask in plain words. These are the ready-made views and what to type for each:

| View | What to type | What you get |
|---|---|---|
| **Top 10 by urgency** | `/unforget report: show me the ten most urgent things` | The ten things that most need doing, ship blockers first |
| **Quick wins** | `/unforget report: quick wins` | Trivial and small fixes, best value for the effort first |
| **Trivial fixes only** | `/unforget report: only trivial fixes` | Only the fixes rated trivial, plus a count of rows it couldn't rate |
| **Best value first** | `/unforget report: best value first` | Everything open, ranked by value for the effort |
| **Ship blockers** | `/unforget report: ship blockers only` | Only what stands between you and your next release |

**Your own mix.** Describe the cut you want in your own words, combining ledgers, statuses,
release targets, urgency, effort, value, columns and order. For example:

> /unforget report: include all my ledgers, show high-urgency NEXT work, and rank smaller fixes
> first.

Every view keeps three promises:

- **It tells you what it left out.** A shortened list says so, for example "Showing 10 of 47".
- **It never hides a ship blocker.** If something blocking your release ranks below the cut, it
  is shown anyway and counted separately.
- **It tells you what it couldn't read.** If some rows say "Done" or "N/A" where an effort
  rating belongs, a "trivial fixes only" view reports how many rows it couldn't sort into a
  level. An empty list never pretends your ledger is clean.

A quick-wins list is worth a look on its own. unforget's rule is that trivial fixes get done,
not written down, so anything that shows up there probably slipped through.

Here is the Quick wins view of the bundled sample ledger. Note the line under the scope:
"Showing 5 of 8 matching rows".

[![Quick wins view: trivial and small fixes, best value first, cut to five rows, with a visible Showing 5 of 8 note](examples/quick-wins.png)](examples/README.md)

**[See every view in the example gallery](examples/README.md)**: a preview of each one, what
to type for it, and a download of the real interactive page.

### When rows use other rating words

unforget's scale rates effort as **trivial, small, medium or large**, and value for the effort
(ROI) as **excellent, good, fair, marginal or poor**. Rows written in other words, such as T-shirt
sizes, story points, "High" or "OK", or a column headed "Size" instead of "Fix Effort", usually
come from older notes or another tool. Reports can still read them: map the words once.

Setup creates a settings table in the README of your ledger folder. Add a row for each set of
words:

```markdown
| report_effort_column | Size |
| report_effort_words  | XS=trivial, S=small, M=medium, L=large |
| report_roi_words     | High=good, OK=fair, Low=poor |
```

Your words are added to the built-in ones, and yours win if the two disagree. Anything unforget
can't make sense of is listed in the report rather than guessed at. When a view finds rows it
can't classify, your assistant can suggest a mapping and add only what you approve.

This only teaches reports to *read* those words. It doesn't change your ledger or add a second
scale, and new rows should still use the standard words, so the file stays readable by anyone
who knows the format.

Prefer exact options? `--limit`, `--effort`, `--roi` and the rest are in the
[report reference](skills/unforget/reference/html-report.md).

**Coming next:** offering these views at the moments you'd want them, such as before a release
or after a session changed your list, instead of waiting to be asked. The plan is in
[DESIGN-v2.10](DESIGN-v2.10-ledger-view-offers.md).

---

## Install for Codex or Claude Code

Version 2.16.0 uses **one shared skill**, including the same report generator. Choose
one installation method per host. Python 3.9 or later runs the bundled helpers.

The skill itself lives in `skills/unforget/` (its `SKILL.md`, `scripts/`, `reference/` and
`assets/`), the layout Claude Code plugins expect. The repository root holds the plugin
manifest, documentation, examples and tests. A skills folder must point at
`skills/unforget`, not at the repository root.

### Codex

In Codex, ask:

> $skill-installer Install the unforget skill from https://github.com/Terryc21/unforget (path `skills/unforget`).

Or clone the repository and link its skill folder into the personal skills folder:

```bash
mkdir -p "$HOME/.local/share" "$HOME/.agents/skills"
git clone https://github.com/Terryc21/unforget.git "$HOME/.local/share/unforget"
ln -s "$HOME/.local/share/unforget/skills/unforget" "$HOME/.agents/skills/unforget"
```

Then use `$unforget init` in your project. Restart Codex if the new skill does not
appear. Update with `git -C "$HOME/.local/share/unforget" pull --ff-only`.

### Claude Code

Run these **one at a time** in Claude Code:

```text
/plugin marketplace add Terryc21/unforget
```

```text
/plugin install unforget@unforget
```

Then use `/unforget:unforget init`. A standalone skill uses `/unforget init`;
the `/` menu shows the command exposed by your installation. Follow Claude Code's
plugin update flow for marketplace installs.

### Use both tools from one checkout (macOS / Linux)

For a new installation, clone once and link the same skill folder into both tools:

```bash
mkdir -p "$HOME/.local/share" "$HOME/.agents/skills" "$HOME/.claude/skills"
git clone https://github.com/Terryc21/unforget.git "$HOME/.local/share/unforget"
ln -s "$HOME/.local/share/unforget/skills/unforget" "$HOME/.agents/skills/unforget"
ln -s "$HOME/.local/share/unforget/skills/unforget" "$HOME/.claude/skills/unforget"
```

**Upgrading a link made before this layout:** an older link points at the repository root,
which no longer holds `SKILL.md`. After pulling, re-point it at the skill folder, for example
`ln -sfn "$HOME/.local/share/unforget/skills/unforget" "$HOME/.claude/skills/unforget"`
(and the same for `.agents`). `-n` replaces the link itself rather than writing inside it.
Scripts are now run from `skills/unforget/scripts/`; update any hook or command that called
them at the old `scripts/` path.

These commands assume neither destination exists. For an existing installation,
first preserve any customizations and replace only the chosen unforget install;
do not force links over an existing directory. If you already have a checkout,
link its absolute path instead of cloning again. Avoid installing the marketplace
copy in Claude Code as well.

One update then updates both tools:

```bash
git -C "$HOME/.local/share/unforget" pull --ff-only
```

Start fresh sessions after updating. Use `$unforget --version` in Codex and the
equivalent `--version` request through Claude's listed command to confirm the
loaded version and resources. Version-pinned checkouts need an explicit checkout
of the next release tag instead of a pull. Windows users can install a full copy
in each personal skills directory or use a supported directory link.

The examples elsewhere use `/unforget` as shorthand. In Codex, substitute
`$unforget`; for the Claude plugin, substitute `/unforget:unforget`. Both use your
existing `UNFORGET.md`. New project recall pointers go in `AGENTS.md` for Codex and
`CLAUDE.md` for Claude; both can point to the same ledger.

Setup takes 5 to 15 minutes, once per project. It discovers existing deferred work
and asks about what you still mean to do. Reuse the existing ledger when switching
tools rather than running init again.

This installation targets Codex and Claude Code. It does not install a custom GPT
in ordinary ChatGPT. Native plugin distribution can be packaged from this same
source later without maintaining a second implementation.

Official installation conventions: [Codex skills](https://developers.openai.com/codex/skills/)
and [Claude Code skills](https://code.claude.com/docs/en/skills).

---

## Day to day

Something comes up while you're working on something else:

```
/unforget add "rate limiter returns 429 even when under quota"
```

Takes seconds. If it took longer, you'd stop doing it.

Got a spare half hour?

```
/unforget report: quick wins
```

Getting ready to ship:

```
/unforget list --target=THIS
```

That's your blocking list. Fix them, then `/unforget promote` checks they're really done and
rolls everything forward.

**[All the commands →](skills/unforget/reference/commands.md)**

---

## Is this for you?

**Probably yes if:** you work alone or in a small team, the things you've deferred are scattered
across several places, and you'd like your AI assistant to be able to read the list.

**Probably not if:** people outside your dev team need to file or read tickets, or you need
sprints and story points. Jira and Linear do that; this doesn't try to.

They work together fine: unforget for the technical debt near your code, the other tracker for
work that crosses teams.

### What makes it different from a to-do list

- **It's a file, not an app.** Plain markdown. Renders on GitHub, opens in any editor, follows
  your repo. Nothing to lock you in.
- **It knows about shipping.** One column says when, and one moment each release moves everything
  forward.
- **Your AI reads it without being asked.** Setup wires it into your AGENTS.md or CLAUDE.md.
- **Your AI doesn't wander into it.** A session reports rows freely but starts one only when you
  name it, it blocks the release, or it sits directly in the path of the task at hand. Rows a
  session logs on its own stay parked until you look at them.
- **Rare problems can wait without being lost.** Rate a row rare or improbable and set it
  aside: it stays in the file, but views and release counts leave it out until you pick it.
  Anything touching data loss, privacy, security or money waits for your own yes first.
- **You see it the way you want.** The ten most urgent, the quick wins, or only the ship
  blockers, with a clear count of anything left out, even when older rows use other words.
- **It notices things going stale.** `/unforget scan` finds rows sitting far longer than their
  priority suggests.

### The part nobody designed: it turns into case law

This one wasn't planned, and it's the most interesting thing the format does.

Three features got added for small, separate reasons: rows can link to each other (`[[A72]]`),
each closed row keeps a detail block explaining *why* it was fixed that way, and those blocks
record the dead ends, meaning the hypotheses you tried and threw away. None of that was meant to
build anything bigger.

But past a certain number of closed rows, they cross a line together. A new bug stops being
solved from scratch and starts being *argued against precedent*: "this is the same shape as that
row we closed in June, so make the fix look like that one." A wrong-but-plausible fix gets caught
by a closed row that already says *don't do the obvious thing here, and here's why.* The ledger
quietly became a place you compare a current problem against related problems you already solved.

**Why git can't do this.** Grepping your commit history finds fixes that *shipped*. It cannot
find the two things that actually save time on the next bug: the hypotheses you tried and
abandoned (you don't commit a theory you disproved), and the reason a plausible fix is wrong.
Those live in the closed rows, not the diff.

Once a ledger is mature enough, it's worth naming that second use explicitly. A `PRECEDENTS.md`
file (a one-line-per-entry index that *points at* the closed rows carrying reusable shapes and
traps, without copying them) makes "what did we already learn about this?" a lookup instead of a
memory. It references the rows; the rows stay the source of truth.

🛑 **Only build the index on a mature ledger.** With three closed rows, an index manufactures
false precedent from whatever you happened to fix *first*: superstition wearing a CANON label.
The signals that say a ledger is ready: a real share of rows closed (not a handful), many rows
cited by other rows, a reference shape that recurred across months rather than one early fix, and
citations that point at *closed* work. Measure before you formalize. On a young ledger, skip it.
The format is a to-do list first, and only earns the second use with age.

---

## Where it's solid, where it isn't

**Solid.** The format has been through a real App Store release cycle on
[Stuffolio](https://stuffolio.app), the app it came from. Setup has been tested twice against
different project shapes, which caught 13 gaps that are now fixed.

**Untested.** It knows one shape well: a single developer shipping an app in distinct releases.
Web services, libraries, continuous deployment and non-Apple stacks are less proven. There's a
Continuous preset for time-based work instead of release-based, but nobody has really put it
through its paces.

**Real limits, worth knowing before you start:**

- **It assumes one person keeps the file tidy.** Teams can share it through git, but there's no
  assigning, no comment threads, no notifications.
- **It doesn't sync to anything.** No Jira, no Linear, no GitHub Issues. You can paste links; nothing
  updates itself.
- **You decide when to run the release check.** Forget, and nothing moves forward on its own.

**What would help most:** try it on a project that isn't a mobile app and tell me where the format
falls apart. [Open an issue](https://github.com/Terryc21/unforget/issues). Small repos, web
backends, Android, libraries, or a Cursor or Aider workflow are all more useful than another
iOS report.

---

## Fits with what you already use

Audit tools and linters drop their unfixed findings straight in. Paused plans become a row that
points back at the plan file. Any AI that reads your project instructions can read the file:
Cursor, Copilot, Aider, Continue. It works with no AI at all, since it's just markdown.

It commits to git like any other file. After a merge conflict, open it in a preview to check the
table survived, because a misplaced `|` breaks a table quietly.

**[Pairing it with the bug-finding skills →](docs/POST_FIX_SWEEP.md)** ·
**[If the file gets mangled →](docs/RECOVERY.md)**

---

## Digging deeper

| | |
|---|---|
| **[Every command](skills/unforget/reference/commands.md)** | Full detail on each one |
| **[The format](skills/unforget/reference/format.md)** | Columns, statuses, and the optional 1-star-risk column |
| **[Reports](skills/unforget/reference/html-report.md)** | Views, filters, row limits, and reading other rating words |
| **[Setup](skills/unforget/reference/init.md)** | What `init` does, step by step |
| **[Settings](skills/unforget/reference/registry.md)** | The settings table in your ledger folder's README |
| **[Surface, don't start](skills/unforget/reference/pickup.md)** | When your AI may start a row it read, parked rows, and revisit points |
| **[Release ritual](skills/unforget/reference/promotion.md)** | What `promote` checks before letting you ship |
| **[Splitting the file](skills/unforget/reference/branching.md)** | When a sprint or someone else's list earns its own |
| **[Recovery](docs/RECOVERY.md)** | Repairing a broken file |
| **[CHANGELOG.md](CHANGELOG.md)** | Current and historical release notes |
| **[SKILL.md](skills/unforget/SKILL.md)** | Shared Codex / Claude Code skill instructions |

**Reading the file outside Claude.** Ten columns is wide. GitHub and GitLab render it fine, as do
VS Code's preview, Obsidian, Typora, Bear, MacDown, iA Writer, and Marked 2. If a table looks
broken in a narrow terminal, the file is fine; the window is too small.

---

## Contributing

The format is stable. What it needs is exposure to project shapes it hasn't seen.

Pull requests welcome for new presets, better staleness rules, integrations, and clearer errors.

Three things it won't take, because each breaks a promise the format makes: hiding columns on
some rows, renaming or reordering the core columns, and splitting UNFORGET.md into several files.

---

## Related skills

- [**bug-echo**](https://github.com/Terryc21/bug-echo): find the same bug elsewhere after a fix
- [**bug-prospector**](https://github.com/Terryc21/bug-prospector): hunt for bugs before a release
- [**workflow-audit**](https://github.com/Terryc21/workflow-audit): trace SwiftUI behaviour
- [**time-bomb**](https://github.com/Terryc21/time-bomb): Swift code that crashes on aged data
- [**ui-enhancer**](https://github.com/Terryc21/ui-enhancer): screen-by-screen SwiftUI review
- [**prompter**](https://github.com/Terryc21/prompter): rewrite prompts before running them
- [**skill-reviewer**](https://github.com/Terryc21/skill-reviewer): candid reviews of other skills
- [**tutorial-creator**](https://github.com/Terryc21/tutorial-creator): lessons from your own code

---

**New to Claude Code?** A *skill* is a set of written instructions Claude Code knows how to
follow. Type `/unforget add "..."` and it adds a row to your file and tells you what it did.
Nothing to memorise, and the file stays plain markdown you can edit yourself.

<p>
<a href="https://darkroastcoding.com/"><picture>
  <source media="(prefers-color-scheme: dark)" srcset=".github/assets/dark-roast-coding-logo-dark.png">
  <img src=".github/assets/dark-roast-coding-logo-light.png" width="96" alt="Dark Roast Coding logo">
</picture></a>
</p>

**Terry Nyberg**, [Dark Roast Coding LLC](https://darkroastcoding.com/). It came out of
[Stuffolio](https://stuffolio.app), where deferred work had spread across five different places
and pre-release prep meant checking all of them. If unforget has caught something for you,
[a coffee](https://buymeacoffee.com/stuffolio) is appreciated, though a note about how it went
on a project unlike mine is worth more.

[![Buy Me A Coffee](https://img.shields.io/badge/Buy%20Me%20A%20Coffee-FFDD00?style=flat&logo=buy-me-a-coffee&logoColor=black)](https://www.buymeacoffee.com/stuffolio)

Apache 2.0. See [LICENSE](LICENSE).

## Privacy

unforget collects no data of its own. It has no server, no accounts, no telemetry and no analytics, and it sends nothing to its author. It reads and edits the ledger files you create (UNFORGET.md and any child ledgers), their backups, and a small registry in the ledger folder, and it may read project notes and planning files you point it at. Its helper scripts use only the Python standard library and make no network requests. HTML reports are written as local files. Anything it saves stays on your own machine. What you ask it to read is processed by Claude in your own session, under your own Anthropic terms and settings. Anthropic's plugin directory may show the author aggregate install counts; those come from the directory, not from the plugin.
