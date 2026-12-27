# Career agent: decisions that override the handoff

How to use this: save it in the repo as `docs/decisions/0001-owner-decisions.md`, then paste the prompt at the bottom into Claude Code after the master kickoff prompt. Where this file and the original handoff disagree, this file wins.

This file is safe for a public repo. It uses placeholders and contains no personal data.

## 1. Role bands

There are two bands. The earlier "stretch-plus" band (70 to 79) is removed.

| Fit score | Band | Handling |
|---|---|---|
| 80 and up | Fit | Eligible for the Fit top 3. At 96 and up, add a note to check seniority and pay |
| 60 to 79 | Stretch, the target zone | Eligible for the Stretch top 3. No penalty for any score inside the band |
| Below 60 | Hidden | One optional wildcard a week when goal alignment is very high |
| Hard requirement failed | Excluded | Log the reason, such as a required license or location |

Use the unrounded score. 79.9 is Stretch.

Show up to 3 roles per band each week. If fewer than 3 qualify, show fewer. Never pad a list or move a role between bands to fill it.

### Ranking inside each band

| Factor | Fit weight | Stretch weight |
|---|---|---|
| Goal alignment and career growth | 0.30 | 0.55 |
| Fit score | 0.50 | 0.25 |
| Pay fit | 0.10 | 0.10 |
| Freshness | 0.10 | 0.10 |

These weights are starting values. Tune them against the owner's blind ratings of 20 real postings.

## 2. The "Why you can do this" brief

Every shortlisted role includes a brief, shown before the job description:

1. Requirements already met, each with linked evidence.
2. Requirements met through transferable experience, with the connection named.
3. Strengths that are missing from the resume but supported by reviews, interviews, or training records.
4. Real gaps, each labeled "learn on the job", "close before interview", or "genuine risk".
5. A one-sentence verdict on why the role is worth pursuing.

Tone is confident and specific. Do not hide a genuine risk, and do not present a preferred qualification as a required one. When the owner rejects a role only because of unmet requirements, show items 1 to 3 once and ask for confirmation.

## 3. Weekly volume and internal roles

- External applications: up to 5 a week, enforced in code.
- Internal roles: separate section, not counted toward the 5, no limit on how many are shown.
- The system never submits an internal role. The owner handles those.
- Internal resumes and cover letters are drafted only when the owner asks, to conserve plan usage.
- The owner can mark an internal role as applied so that follow-ups are tracked.

```yaml
bands:
  fit_min: 80
  stretch_min: 60
weekly:
  top_n_per_band: 3
  pad_when_short: false
  max_external_applications: 5
  internal_counts_toward_cap: false
internal:
  employers: []          # real values live only in the private data folder
  allow_submission: false # enforced in code, not only in config
  draft_on_request: true
```

## 4. Claude plan: Pro

Claude chat and Claude Code share the same usage limits on this plan. Design for that:

- Use ordinary code, not a model, for collecting, deduplicating, location and pay filters, claim validation, and approvals.
- Prefilter postings in code. Send at most 25 a week to the model for full scoring.
- Cache extracted requirements by posting hash. Never score the same posting twice unless the rubric or evidence changes.
- Use a smaller model for extracting requirements and classifying email. Save the stronger model for scoring, briefs, and drafts.
- Do full drafts only for roles the owner selects, up to 5 external a week.
- Make every job resumable. If a usage limit is reached, save progress and continue after the reset.
- Do not turn on paid overage automatically. Any overage needs a cap set by the owner.
- Do not schedule heavy runs while a build session is active.

## 5. VPS

Buy this at the start of Phase 2. Phases 0 and 1 do not need it.

- Provider: DigitalOcean, Basic Droplet, Regular, 1 GB memory, 1 vCPU, 25 GB disk, US region.
- System: current Ubuntu LTS.
- Purpose: the job collector only. Do not share it with another agent.

Hardening checklist:

1. Turn on two-factor authentication for the provider account.
2. Create the server with an SSH key. Never enable password login.
3. Install Tailscale on the server and the Mac. Confirm SSH works over Tailscale.
4. Attach a provider cloud firewall with no public inbound rules. This includes SSH. Keep the provider's recovery console as the fallback, and test it before closing SSH.
5. Set a Tailscale access rule that allows the Mac to reach the server on SSH, and does not allow the server to reach the Mac.
6. Turn on automatic security updates.
7. Run the collector in a rootless container under its own user, with a read-only filesystem except the feed folder.
8. Restrict the Mac's collector key to read-only file transfer from the feed folder.
9. Allow the collector to contact only approved job board hosts.
10. Sign each feed. The Mac verifies the signature and schema before using it, and still treats the text as untrusted.
11. Keep all personal data, Claude credentials, and Gmail tokens off the server.
12. Do not pay for backups. The server is disposable, and a script must rebuild it from the public repo.

The company watchlist and search keywords do reveal search interests. Keep them in a private config file on the server, not in the public repo.

## 6. Correction to the build safeguards

The handoff blocks Claude Code from reading the private folder with a permission rule. That alone is not enough, because a script started by Claude Code could still read the folder. Use three layers:

1. Eject the encrypted data volume before every build session. This is the primary control.
2. Add a startup check that refuses to run build commands while the volume is mounted.
3. Turn on Claude Code's sandbox and block the folder there too:

```json
{
  "sandbox": {
    "enabled": true,
    "failIfUnavailable": true,
    "allowUnsandboxedCommands": false,
    "credentials": {
      "files": [{ "path": "~/CareerAgentData", "mode": "deny" }]
    }
  }
}
```

Merge this into the user-level `~/.claude/settings.json` for build sessions. Anthropic's documentation says the sandbox is not a full security boundary, which is why ejecting the volume comes first. The operating context needs its own settings because it must read the data. In Phase 0, check these keys against the current documentation and prove the block works with a synthetic test file.

## 7. Phone access

- Remote Control works on the Pro plan while the Mac is awake and online.
- Turn on "Require trusted devices" in Claude settings.
- Remote Control stores the session transcript on Anthropic's servers. Career text shown in a phone session is therefore stored outside the Mac. Show drafts by reference where possible and keep pay details out of phone sessions.
- The Gmail digest contains role titles, scores, and status only. No pay details, review content, or resume text.

## 8. AI agents built, deployed, and managed

Treat agents as their own evidence type, equal to roles and achievements. They appear on the resume, in the match scoring, in the "Why you can do this" brief, and in interview preparation.

### Agent record

Add an `agents` table to the private database:

| Field | Purpose |
|---|---|
| name, public_name | Real name, plus a generalized name that is safe to publish |
| context | Employer, client, own business, or personal |
| problem | What was slow, risky, costly, or missing before |
| what_it_does | Plain description of the work the agent performs |
| owner_role | Built, deployed, managed, or led the team that did. Several can apply |
| stage | Prototype, pilot, live, or retired, with dates |
| results | Metric, baseline, how it was measured, and evidence link |
| oversight | What a person reviews, how errors are caught, and when work is escalated |
| business_use | Who uses the output and which decision or process it supports |
| success_reporting | What is reported, to whom, and how often |
| platform | Tools and models used |
| confidentiality | Public, generalize, or confidential |

### Resume section

Title: "AI Agents Built and Managed". Use 3 to 5 agents, chosen for the role being applied to. Each entry takes no more than three short lines:

```
[Agent public name] | [Built, Deployed, Managed] | [Stage, year]
Problem: [the business problem in one line]
Agent: [what it does in one line]
Results: [measured outcome, or the verified operational change]
```

Placement:

- AI governance, enablement, and architecture roles: directly after the summary.
- GRC and RegTech leadership roles: after the most recent role, or inside it when space is tight.

Keep the labels as plain text in a single column so applicant tracking systems can read them.

### Agent leadership as a core strength

The agents show what was built. The owner's larger value is the judgment around them. Track these five strengths separately, each with its own evidence:

1. **Managing agents:** setting scope, permissions, ownership, and performance expectations.
2. **Reviewing output:** testing quality, catching errors, and deciding what needs human review.
3. **Choosing the right draft:** comparing versions and knowing which one is accurate and usable.
4. **Applying it to the business:** turning output into a decision, control, or process change.
5. **Communicating success:** defining measures and explaining results to leaders and nontechnical teams.

Use them in the resume summary, one or two role bullets, the cover letter, and match scoring. Match them to requirements such as human oversight, model risk, AI governance, adoption, change leadership, and executive reporting. Show each strength through a real example. Do not list it as a bare claim.

### Interview questions

Ask one at a time. Repeat questions 2 to 12 for each agent.

1. Which AI agents have you built, deployed, or managed at work, for clients, or for your own businesses? Include small ones and ones that were retired.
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

At each monthly check-in ask: any new agents, stage changes, new results, or notable mistakes caught?

### Rules

- Built, deployed, and managed are separate claims. Use only the ones that are true for that agent.
- A prototype or pilot is labeled as one. It never appears as live.
- Results need a number with a source, or a verified change described without a number. Estimates must be labeled as estimates and approved.
- An agent with no result yet can appear with its purpose and stage, and the Results line is replaced with "Status".
- An agent that did not work well is not presented as a success. It can support an interview story about judgment and lessons learned.
- Agents built for an employer or client default to "generalize". Remove internal system names, client names, control gaps, and security details.

## Prompt to paste into Claude Code

```
Read docs/decisions/0001-owner-decisions.md in full. It overrides CLAUDE.md, the master kickoff
prompt, and the phase prompts wherever they disagree.

Before writing any code:
1. List every conflict between that file and the earlier instructions, and how you will resolve it.
2. Update CLAUDE.md, config.example.yaml, docs/architecture.md, docs/interview.md, docs/rubric.md,
   and docs/threat-model.md to match. Create any that do not exist yet.
3. Verify the Claude Code sandbox and permission settings against the current official documentation.
4. Add tests for: the band edges 59.9, 60, 79.9, and 80; no padding when a band is short; internal
   roles never entering the submission queue; internal roles not counting toward the cap of 5; the
   sixth external application being refused; and the build refusing to run while the private data
   volume is mounted.
   Schedule these agent tests for the phase that builds the feature: a pilot agent never rendering as
   live; an agent result with no evidence being blocked; an employer agent never exposing its internal
   name; and the resume section showing no more than 5 agents.
   Put the agents table and interview questions in Phase 1, and the resume section and matching in
   Phase 2.
5. Show me the updated Phase 0 plan and stop for my approval.

Use synthetic data only. Do not read the private data folder.
```
