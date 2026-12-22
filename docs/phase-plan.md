# Phase plan

Each phase ends with owner approval. Phases 0 to 2 come from the decisions file. Later phases are
not planned because the original handoff was not available.

## Phase 0: safety foundations

Uses synthetic data only. No server, no accounts, no model calls, and no private data.

| Step | Work | Done when | Status |
|---|---|---|---|
| 0.1 | Owner reviews the conflicts, corrections, and assumptions | Each is approved or changed | Done |
| 0.2 | Add the build settings to `.claude/settings.json` | The proofs in `threat-model.md` pass | Done |
| 0.3 | Build the guard | Guard tests pass, and builds are refused while a synthetic volume is mounted | Done |
| 0.4 | Build the band and shortlist rules | Band and shortlist tests pass | Done |
| 0.5 | Build the submission rules | Internal role and weekly cap tests pass | Done |
| 0.6 | Owner creates the encrypted volume, using `volume-setup.md` | It mounts at `/Volumes/CareerAgentData`, then is ejected | Waiting for owner |
| 0.7 | Report results | Owner approves Phase 1 | Waiting for owner |

The submission rules only decide whether a role may be queued. Phase 0 cannot submit anything.

In step 0.6 the owner sets the password and does not share it with Claude.

## Phase 1: career record and interview

| Work | Status |
|---|---|
| Private database, including the `agents` table | Done |
| Interview, asked one question at a time, with a monthly check-in | Done |
| Evidence checks for agent results | Done |
| Records for roles, achievements, reviews, and training | Waiting: the decisions file does not define them |
| Owner completes the real interview | Waiting for the encrypted volume |

## Phase 2: collecting, matching, and resume

- Buy and harden the server at the start of this phase.
- Job collector, signed feed, filters, scoring, and briefs.
- Weekly wildcard role, and a logged reason for each excluded role.
- Agent matching and the "AI Agents Built and Managed" resume section.

## Scheduled agent tests

Write each test before its feature.

| Test | Phase | Reason |
|---|---|---|
| An agent result with no evidence is blocked | 1 | Done, in `tests/test_evidence.py` |
| A pilot agent never appears as live | 2 | Needs the resume section |
| An employer agent never exposes its internal name | 2 | Needs the resume section |
| The resume section shows no more than 5 agents | 2 | Needs the resume section |
