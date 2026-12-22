# Handoff compared with the decisions and the work so far

Status: approved by the owner on 2026-12-22, with the Terminal interview (A2) and the MIT license (C1).
The handoff arrived after the first build work was committed.
Order of authority: `0001`, then the approved corrections in `0002`, then `docs/handoff.md`.

## A. Conflicts and proposed resolutions

| # | Handoff | Conflicts with | Proposed resolution |
|---|---|---|---|
| A1 | The volume mounts at `~/CareerAgentData` | Approved correction B2: `/Volumes/CareerAgentData` | Keep `/Volumes`. A mount point in the home folder can remain as an ordinary, unencrypted folder after ejecting. Set the `CAREER_DATA_DIR` default to match |
| A2 | Claude runs the interview and saves a transcript | The Terminal interview already built, where Claude never sees answers | Keep the Terminal interview (owner choice) |
| A3 | A Claude Code hook, `guard_bash.py`, checks shell commands | Approved correction B4: hooks are off in build sessions | Keep hooks off. Every `make` target runs through the build guard |
| A4 | Python 3.12 with uv, Pydantic, Typer, pytest, ruff, and mypy | Assumption C1: Python 3.13, standard library only | Follow the handoff |
| A5 | Code lives in `src/career_agent/` in topic folders | Code is in `career_agent/` | Move it |
| A6 | The weekly cap is checked at submission | Assumption C3: counted when queued | Count when queued, and check again at submission. Release the place if the approval expires or is withdrawn |
| A7 | Interview answers are STATED claims | Results need evidence (`0001`, section 8) | Allow STATED claims generally. Agent results still need evidence |

## B. Questions the handoff answers

| Earlier question | Answer |
|---|---|
| How is the fit score calculated? | Weighted requirements. See `docs/rubric.md` |
| What does the career record hold? | The handoff's data model |
| How are applications submitted and approved? | Phase 4: a 72-hour approval tied to the exact file |
| What comes after Phase 2? | Phase 3, Gmail tracking. Phase 4, assisted submission |

## C. Gaps that remain

| # | Gap | Needed before | Proposal |
|---|---|---|---|
| C1 | No license is named | Making the repo public | MIT (owner choice) |
| C2 | Goal alignment, pay fit, and freshness have no scoring method | Phase 2 | Propose methods in the Phase 2 plan |
| C3 | "Very high" goal alignment for the wildcard is undefined | Phase 2 | Propose a threshold in the Phase 2 plan |
| C4 | The fit formula fails when a posting lists no requirements | Phase 2 | Do not score it. Show it as "needs review" |
| C5 | A hard requirement may be unclear, neither passed nor failed | Phase 2 | Ask the owner. Do not exclude it automatically |
| C6 | Outside review model names, prices, and data retention are unconfirmed | The first outside review | Confirm in OpenRouter, as the handoff says |
| C7 | The commit author email is a personal address | The first push | Switch to GitHub's private address |

## D. Current work compared with the handoff

| Built | Handoff phase | Keep? |
|---|---|---|
| Build guard, sandbox settings, and proof | 0 | Yes |
| Bands and shortlist | 2 | Yes, built early |
| Internal role block and weekly cap | 2 and 4 | Yes, built early. Add the kill switch and file approval later |
| Agents database and evidence checks | 1 | Yes. Add timestamps, sources, and migrations with the full data model |
| Terminal interview with the 13 agent questions | 1 | Depends on A2. The other six question groups are missing |

The first Phase 0 covered only the decisions file. Most of the handoff's Phase 0 is still to do.
