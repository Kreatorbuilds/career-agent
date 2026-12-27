# Conflicts, proposed corrections, and assumptions

Status: approved by the owner on 2026-12-22. The corrections in section B replace the matching text
in section 6 of `0001-owner-decisions.md`.

The handoff arrived later. `0003-handoff-comparison.md` covers it and answers most of section D here.
The handoff was not available when this was written. This list covers conflicts that the decisions file names, conflicts with the owner's
general Claude Code instructions, and conflicts inside the decisions file. If the earlier documents
turn up, compare them with this list before the next phase starts.

## A. Conflicts and resolutions

| # | Earlier instruction | Decisions file | Resolution |
|---|---|---|---|
| A1 | A "stretch-plus" band covers 70 to 79 | Section 1 removes it | Two bands only. 60 up to 80 is Stretch |
| A2 | A permission rule alone protects the private folder | Section 6 says that is not enough | Use the ejected volume, the build guard, and the sandbox |
| A3 | General instructions: start several subagents in parallel by default | Section 4: conserve the shared Pro allowance | One session. Subagents only when the owner asks |
| A4 | General instructions: every feature needs unit, integration, and browser tests | The prompt lists specific rules to test | Unit and command-line tests now. Browser tests only if a web page is built |
| A5 | General examples use TypeScript | No language is stated | Python. See assumption C1 |

## B. Approved corrections to the decisions file

The original file is kept as written. These corrections apply on top of it.

| # | Current text | Problem | Correction |
|---|---|---|---|
| B1 | Section 6: put the sandbox block in `~/.claude/settings.json` | Settings lists merge, so the block would also stop the operating context from reading its data | Put it in this repo's `.claude/settings.json`. Run the operating context from a different folder |
| B2 | Section 6: block `~/CareerAgentData` | macOS normally mounts a volume at `/Volumes/<name>` | Name the volume `CareerAgentData`. Block and check both locations |
| B3 | Section 6: the sandbox blocks the folder | The sandbox does not cover Claude's file tools | Add `Read` and `Edit` deny rules for both locations |
| B4 | Not mentioned | Hooks and local MCP servers run outside the sandbox | Start build sessions with no MCP servers and with hooks off |

## C. Assumptions

| # | Assumption | Why |
|---|---|---|
| C1 | Python 3.13, using only the standard library for the Phase 0 rules and tests | Already installed, and nothing has to be downloaded |
| C2 | A week runs Monday to Sunday in the owner's time zone | The decisions file does not define a week |
| C3 | An application counts toward the cap when it enters the submission queue | The strictest reading of "up to 5 a week" |
| C4 | `max_external_applications` can be lowered but never raised above 5 | "Enforced in code" |
| C5 | All four ranking factors use a 0 to 100 scale | The weights add up only if the scales match |
| C6 | Ranking ties go to higher goal alignment, then role ID | Keeps results repeatable |

## D. Open questions, by phase

| Question | Needed before |
|---|---|
| How is the fit score calculated? The decisions file sets the bands but not the scoring method | Phase 2 |
| What goal alignment counts as "very high" for the wildcard? | Phase 2 |
| How are external applications submitted, and what does the owner approve each time? | The submission phase |
| What did the original handoff plan after Phase 2? | The end of Phase 2 |
