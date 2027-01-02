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
| 0.10 | Full checks, outside review, and owner approval | Done. Findings answered in `decisions/0005`. Owner approved on 2026-12-27 |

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
| Set up OpenRouter with zero data retention and a $35 monthly limit, then add the key as a GitHub secret | 0.10 | Done. Owner confirmed the retention settings, with no safety retention exceptions, and the limit on 2026-12-28 |

## Phase 1: career database and interview

The owner approved this plan on 2026-12-27. Choices made are in `decisions/0006`.

| Step | Work | Status |
|---|---|---|
| 1.1 | Career database with evidence, dates, and upgrades that make a backup first | Built |
| 1.2 | Refuse a volume that is not confirmed as encrypted | Built. Owner confirmed it against real test images on 2026-12-27 |
| 1.3 | Import PDF, DOCX, TXT, and MD files with exact quotes and locations | Built |
| 1.4 | Owner reviews each suggestion. Repeats are grouped and differences are flagged | Built |
| 1.5 | Find every place a confidential name appears | Built |
| 1.6 | The other six interview question groups | Built |
| 1.7 | Weekly, monthly, and quarterly check-ins | Built |
| 1.8 | Confine the document reader, so that it cannot reach private files or the internet | Built. Owner confirmed it with `scripts/check_document_reader` on 2026-12-28, again on 2026-12-29 after the second review, and again on 2027-01-02 after the memory check fix |
| 1.9 | `career` command with add and edit, guides, full checks, outside review, and owner approval | Done. Two outside reviews on 2026-12-28, with 11 and 12 fixes. Owner approved on 2027-01-02, without a third review of the later fixes |

### Before real data
The owner turns on FileVault, creates the encrypted volume, and downloads documents straight onto it.

## Phase 2: jobs, matching, and drafts

Server, collector, fit scoring, briefs, drafts, claim checks, approval queue, and the digest draft.

From the Phase 0 review:
- Save the weekly cap in the database, and work out the week in code from the owner's time zone.
- Check each employer against the private internal list when a role is queued and again before
  submission. Stop if the list is empty.
- Fill that list from the interview answer about internal employers, and test it from the answer to the
  refusal. The Phase 1 outside review raised this.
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
| A pilot agent is never stored as live | 1 | Done for typed answers and imported documents |
| A pilot agent never appears as live on a resume | 2 | To do |
| An employer agent never exposes its internal name | 2 | To do |
| The resume section shows no more than 5 agents | 2 | To do |
