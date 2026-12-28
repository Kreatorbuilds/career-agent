# Architecture

The safety rules, the career database, document import, and the interview are built so far. See `phase-plan.md` for the order.

## Three separate places

| Place | Holds | Must never hold |
|---|---|---|
| Build repo (this folder, public) | Code, tests, synthetic data, example settings | Personal data, real employer names, watchlist, search keywords |
| Operating context (Mac, `workspace` folder on the encrypted volume) | Runs the system using the encrypted data volume | Build sessions |
| Collector server (from Phase 2) | Job collector, private watchlist, signed feed | Personal data, Claude credentials, Gmail tokens |

The build repo and the operating context use different folders so that each has its own Claude Code
settings. Build settings block the data; operating settings allow it.

## How a role moves through the system

1. **Collect (code).** The server gathers postings from approved job boards only and signs the feed.
2. **Verify (code).** The Mac checks the signature and schema. The text is still untrusted.
3. **Filter (code).** Remove duplicates and apply location and pay rules. Mark internal roles.
4. **Score (model).** At most 25 postings a week, cached by posting hash.
5. **Shortlist (code).** Up to 3 per band. Internal roles go to their own section.
6. **Brief (model).** Write "Why you can do this" for each shortlisted role.
7. **Choose (owner).** Full drafts are made only for roles the owner selects.
8. **Validate (code).** Block any claim without evidence.
9. **Submit (code, after owner approval).** External roles only, 5 a week at most.

Internal roles stop at step 7. The owner applies directly and can mark the role as applied so that
follow-ups are tracked. Internal drafts are written only on request.

## Safety rules in code

These are small functions with no network or model calls. Settings cannot switch them off.

| Module | Rule |
|---|---|
| `match/bands.py` | Assigns a band from the unrounded score |
| `match/shortlist.py` | Limits each band to 3, never pads, separates internal roles, excludes failed hard requirements |
| `submit/queue.py` | Refuses internal roles and a sixth external application |
| `safety/build_guard.py` | Refuses to run a command while the data volume is mounted |
| `safety/evidence.py` | Blocks an agent result without evidence |
| `safety/claims.py` | Decides whether a quote proves a statement |
| `safety/encryption.py` | Refuses a volume that macOS does not report as encrypted |
| `safety/kill_switch.py` | Stops external actions unless the switch is clearly off |
| `audit/log.py` | Records actions so that edits can be detected |
| `paths.py` | Refuses private data in a plain folder or inside any Git repo |

All modules are in `src/career_agent/`. The kill switch and audit log are ready but not connected to
anything, because no external actions exist yet. Every action added in Phases 2 to 4 must use both.

## Model use

| Work | Tool |
|---|---|
| Collecting, deduplicating, filters, claim validation, approvals | Code |
| Extracting requirements, classifying email | Smaller model |
| Scoring, briefs, drafts | Stronger model |

A posting is scored again only when the rubric or evidence changes. Every job saves progress and
resumes after a usage limit. Heavy runs are not scheduled during a build session.

## Private database

The folder comes from `CAREER_DATA_DIR`. The default is `/Volumes/CareerAgentData`. Only that
volume, or a numbered copy such as `CareerAgentData 1`, is accepted.

A SQLite file, `career.db`, on the encrypted volume. The `agents` table fields are listed in
`interview.md`. The owner runs the `career` command in Terminal, so records do not pass through
Claude. An upgrade copies the database first and changes nothing if it fails. Backups stay beside the
database.

### How a document becomes a career record

1. **Read (code, separate process).** Limits on size, pages, and time. Only plain text comes back.
2. **Save.** Every line is kept as an exact quote with its location.
3. **Suggest (code, fixed rules).** No model reads the documents.
4. **Review (owner).** Accept, edit, or skip each suggestion.
5. **Label (code).** VERIFIED only when a quote from a document the owner has checked says the same
   thing, with the same numbers. Everything else is STATED. The database also enforces this.

## Phone access

Remote Control works while the Mac is awake and online. Transcripts are stored on Anthropic's
servers, so show drafts by reference and keep pay details out of phone sessions. The Gmail digest
contains role titles, scores, and status only.
