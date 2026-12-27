# Career interview: AI agents

The `agents` table and this interview are built. Phase 2 builds the resume section and
matching. The other six question groups in `handoff.md` are part of
Phase 1 and are not built yet.

## How to run it

Run the interview yourself in the Terminal app, not through Claude, so your answers stay on the
encrypted volume. The program refuses real answers inside Claude Code. If it asks you to run
`make setup`, eject the volume first.

1. Try it first with made-up answers. Nothing is saved:

   ```bash
   ~/dev/career-agent/scripts/interview --practice
   ```

2. For real answers, close any Claude Code session for this repo and open the encrypted volume.
   Then run:

   ```bash
   ~/dev/career-agent/scripts/interview
   ```

3. Close the Terminal window afterward, because it still shows your answers. Eject the volume.

It asks one question at a time and saves each answer. Type `skip` to leave a gap, `back` to redo the
last answer, or `stop` to finish later. For the monthly check-in, add `--check-in`.

## Questions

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
