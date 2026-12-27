# Phase plan

Based on `handoff.md` and the decision files. Each phase ends with tests, an outside review, and
owner approval. The owner approved this revision on 2026-12-22.

## Phase 0: foundation

| Step | Work | Status |
|---|---|---|
| 0.1 | New layout, Python 3.12, uv, and pinned tools | Done |
| 0.2 | `make` commands, all run through the build guard | Done |
| 0.3 | Synthetic persona, Alex Example | Done |
| 0.4 | Leak checks and pre-commit hooks | Done |
| 0.5 | `paths.py` refuses a data folder inside a repo | Done |
| 0.6 | Kill switch and hash-chained audit log | Done |
| 0.7 | GitHub Actions checks | Done. All four checks pass on the Phase 0 pull request |
| 0.8 | Outside review script | Done. Two reviewers finished on 2026-12-27 |
| 0.9 | Project documents and threat model | Done |
| 0.10 | Full checks, outside review, and owner approval | Findings answered in `decisions/0005`. Waiting for owner approval |

The build guard, sandbox proof, and the band, shortlist, internal role, and weekly cap rules were
built earlier.

### Threat model changes
New risks: third-party packages, GitHub Actions secrets, and code sent to outside reviewers.

### Owner setup

| Task | Needed for | Status |
|---|---|---|
| Install `gitleaks`, then run `make setup` | 0.4 | Done |
| Confirm FileVault is on | Before real data | To do |
| Create the public GitHub repo and protect `main` | 0.7 on GitHub | Done |
| Confirm secret scanning and push protection are on | 0.7 on GitHub | Done |
| Turn on Dependabot alerts and the dependency graph | 0.7 on GitHub | Done |
| Turn on private vulnerability reporting | 0.7 on GitHub | To do |
| Set up OpenRouter with zero data retention and a $35 monthly limit, then add the key as a GitHub secret | 0.10 | Key works. Owner to confirm the retention setting and limit |

## Phase 1: career database and interview

- Full data model with migrations. The `agents` table and evidence checks exist already.
- Import of PDF and DOCX files with exact quotes, claim labels, confidential terms, and trainings.
- The remaining six interview question groups, and the weekly and quarterly check-ins.
- Confirm that the volume is encrypted before any real data is saved.

## Phase 2: jobs, matching, and drafts

Server, collector, fit scoring, briefs, drafts, claim checks, approval queue, and the digest draft.

From the Phase 0 review:
- Save the weekly cap in the database, and work out the week in code from the owner's time zone.
- Check each employer against the private internal list when a role is queued and again before
  submission. Stop if the list is empty.
- Before the first external action, make kill switch changes safe when two happen at once, and keep
  a copy of the newest audit log hash and row count outside the database.

## Phase 3: Gmail tracking

Labels and reminders only. Sending, replying, forwarding, deleting, and filters are blocked.

## Phase 4: assisted submission

A visible browser fills forms from an approved file. The owner handles attestations and accounts.

## After the build: extra GitHub checks

The owner asked for these on 2026-12-27. They start after Phase 4 is approved and never delay an
earlier phase. Keep them on this list until each one is done.

| Item | Work | Status |
|---|---|---|
| Code scanning | Turn it on, let one scan pass, then require it on `main` | To do |
| Code quality | Check the cost first. Turn it on, then require it on `main` | To do |
| Coverage | Upload coverage results, then set a minimum on `main`. `make test` already requires 80% | To do |
| Deployments | Decide whether a release step is useful, since the app runs on each user's computer | To do |

## Scheduled agent tests

| Test | Phase | Status |
|---|---|---|
| An agent result with no evidence is blocked | 1 | Done |
| A pilot agent is never stored as live | 1 | Done for typed answers. Repeat for imported documents |
| A pilot agent never appears as live on a resume | 2 | To do |
| An employer agent never exposes its internal name | 2 | To do |
| The resume section shows no more than 5 agents | 2 | To do |
