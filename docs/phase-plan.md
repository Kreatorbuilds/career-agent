# Phase plan

Based on `handoff.md` and the decision files. Each phase ends with tests, an outside review, and
owner approval. The owner approved this revision on 2026-12-22.

## Phase 0: foundation

| Step | Work | Status |
|---|---|---|
| 0.1 | New layout, Python 3.12, uv, and pinned tools | Done |
| 0.2 | `make` commands, all run through the build guard | Done |
| 0.3 | Synthetic persona, Alex Example | Done |
| 0.4 | Leak checks and pre-commit hooks | Built. Needs `gitleaks` installed, then `make setup` |
| 0.5 | `paths.py` refuses a data folder inside a repo | Done |
| 0.6 | Kill switch and hash-chained audit log | Done |
| 0.7 | GitHub Actions checks | Built. Not run until the GitHub repo exists |
| 0.8 | Outside review script | Done. Nothing has been sent |
| 0.9 | Project documents and threat model | Done |
| 0.10 | Full checks, outside review, and owner approval | Waiting for owner setup |

The build guard, sandbox proof, and the band, shortlist, internal role, and weekly cap rules were
built earlier.

### Threat model changes
New risks: third-party packages, GitHub Actions secrets, and code sent to outside reviewers.

### Owner setup

| Task | Needed for |
|---|---|
| Install `gitleaks`, then run `make setup` | 0.4 |
| Confirm FileVault is on | Before real data |
| Create the public GitHub repo with secret scanning, push protection, Dependabot, and branch protection | 0.7 on GitHub |
| Set up OpenRouter with zero data retention and a $35 monthly limit, then add the key as a GitHub secret | 0.10 |

## Phase 1: career database and interview

- Full data model with migrations. The `agents` table and evidence checks exist already.
- Import of PDF and DOCX files with exact quotes, claim labels, confidential terms, and trainings.
- The remaining six interview question groups, and the weekly and quarterly check-ins.

## Phase 2: jobs, matching, and drafts

Server, collector, fit scoring, briefs, drafts, claim checks, approval queue, and the digest draft.

## Phase 3: Gmail tracking

Labels and reminders only. Sending, replying, forwarding, deleting, and filters are blocked.

## Phase 4: assisted submission

A visible browser fills forms from an approved file. The owner handles attestations and accounts.

## Scheduled agent tests

| Test | Phase | Status |
|---|---|---|
| An agent result with no evidence is blocked | 1 | Done |
| A pilot agent is never stored as live | 1 | Done for typed answers. Repeat for imported documents |
| A pilot agent never appears as live on a resume | 2 | To do |
| An employer agent never exposes its internal name | 2 | To do |
| The resume section shows no more than 5 agents | 2 | To do |
