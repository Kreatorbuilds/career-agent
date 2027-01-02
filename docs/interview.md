# Career records: import, interview, and check-ins

Run these commands yourself in the Terminal app, not through Claude, so your records stay on the
encrypted volume. The program refuses real records inside Claude Code. If it asks you to run
`make setup`, eject the volume first.

## Try it first

Practice uses made-up documents, and nothing is saved:

```bash
~/dev/career-agent/scripts/career import --practice
```

```bash
~/dev/career-agent/scripts/career interview --practice
```

## Use it for real

1. Close any Claude Code session for this repo, then open the encrypted volume. See
   `volume-setup.md`.
2. Save your documents in the volume's `documents` folder. Download them straight there. The first
   run creates the folder if it is missing.
3. Before your first import, and after each macOS upgrade, check that the document reader is confined.
   Every line should end in True. If the system log line says "could not be checked", your Mac account
   may not be allowed to read that log. Use an administrator account for this check. It writes one
   harmless test message to the log, to prove that its search works:

```bash
~/dev/career-agent/scripts/check_document_reader
```

4. Run any of these:

| Command | What it does |
|---|---|
| `scripts/career import` | Reads new documents and asks you to review each suggestion |
| `scripts/career interview` | Asks the seven groups of questions |
| `scripts/career interview --topic pay` | Asks one group only |
| `scripts/career check-in weekly` | Asks what is new. Also `monthly` and `quarterly` |
| `scripts/career add` | Adds one thing at any time, such as a project, skill, or training |
| `scripts/career edit` | Corrects or removes something you saved |
| `scripts/career status` | Counts your records and shows where confidential names appear |

5. Close the Terminal window afterward, because it still shows your answers. Eject the volume.

Each answer is saved at once. Type `skip` to leave a gap, `back` to redo the last one, or `stop` to
finish later.

## Reviewing documents

For each file, say what it is and whether you have checked that everything in it is true. It does not
matter if AI helped write it. If you answer `not yet`, the next import asks again. For each suggestion,
answer `yes`, `no`, or `edit`.

| Label | Meaning |
|---|---|
| VERIFIED | A document you checked says the same thing, with the same numbers |
| STATED | Your own words, or wording that goes beyond the document |

## Keeping it up to date

You import each document once. Job applications are never imported.

- **New project or result:** use `career add`, or answer the next check-in.
- **Updated resume:** save it in the `documents` folder and run `career import`. It asks only about
  items that are new or different. The older file can stay.
- **Mistake:** use `career edit`.
- **Mistake about a document:** use `career edit`, then `imported document`. You can take back that you
  checked it. If you chose the wrong type, forget the document and import it again. Your saved
  records stay.
- **After an edit:** if a later document has the original wording, the import asks you about it again.

## Question groups

1. **Direction** (`direction`)
2. **Pay and logistics** (`pay`)
3. **Undervalued strengths** (`strengths`)
4. **Leadership and voice** (`leadership`)
5. **AI agents** (`agents`), described below
6. **Deal breakers** (`deal-breakers`)
7. **Boundaries** (`boundaries`). Project, system, and client names given here join the confidential
   names list

The questions are in `src/career_agent/interview/topics.py`.

## AI agent questions

1. Which AI agents have you built, deployed, or managed at work, for clients, or for your own
   businesses? Include small ones and ones that were retired.
2. What problem did it solve, and who felt that problem?
3. What does the agent do, from the input it receives to the output it produces?
4. What was your part? Built it, deployed it, manage it, led the team, or a mix?
5. What stage is it in: prototype, pilot, live, or retired? Since when?
6. What changed because of it? Consider time, errors, cost, coverage, risk, and speed.
7. What was the situation before, and how do you know the number is right?
8. How do you review its output, and what do you look for first?
9. Describe a time it was wrong, or gave you several drafts. How did you know which was correct?
10. How did the output get used in the business? What decision or process did it change?
11. How do you measure success, and how do you explain it to leaders?
12. What can be said publicly, and what must be generalized or left out?
13. Across all your agents, what do you do that someone who only builds them would miss?

**Monthly check-in:** Any new agents, stage changes, new results, or notable mistakes caught?

## Agent record

The program asks short follow-ups for fields that the 13 questions do not cover directly.

| Field in the decisions file | Database fields | From question |
|---|---|---|
| name, public_name | name, public_name | 1, follow-up |
| context | context | Follow-up |
| problem | problem | 2 |
| what_it_does | what_it_does | 3 |
| owner_role | owner_role (several can apply) | 4 |
| stage | stage, stage_since | 5 |
| results | result_claim, result_kind, result_baseline, result_method, result_evidence, estimate_approved | 6, 7, follow-ups |
| oversight | oversight_review, oversight_escalation, oversight_mistake | 8, 9, follow-up |
| business_use | business_use | 10 |
| success_reporting | success_reporting | 11 |
| platform | platform | Follow-up |
| confidentiality | confidentiality, confidentiality_notes | 12, follow-up |

Each agent holds one main result for now. Earlier versions are kept when a check-in changes one.

## Rules for using the answers

- Built, deployed, and managed are separate claims. Use only the ones that are true.
- Label a prototype or pilot as one. It never appears as live.
- A result needs a number with a source, or a verified change described without a number. Label
  estimates and get owner approval.
- An agent with no result yet shows "Status" in place of "Results".
- Do not present an agent that worked poorly as a success. It can support an interview story.
- Employer and client agents default to "generalize". Remove internal system names, client names,
  control gaps, and security details.

## Resume section (Phase 2)

Title: "AI Agents Built and Managed". Use 3 to 5 agents chosen for the role, in plain text and a
single column.

```
[Agent public name] | [Built, Deployed, Managed] | [Stage, year]
Problem: [the business problem in one line]
Agent: [what it does in one line]
Results: [measured outcome, or the verified operational change]
```

- AI governance, enablement, and architecture roles: place directly after the summary.
- GRC and RegTech leadership roles: place after the most recent role, or inside it if space is tight.
