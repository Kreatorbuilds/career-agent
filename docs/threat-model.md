# Threat model

## What we protect
Career records, reviews, pay details, agent names, employer names, Claude credentials, Gmail tokens,
and the company watchlist.

## Main risks

| Risk | Protection | Limit |
|---|---|---|
| A build script reads private data | Eject the volume before every build session | Relies on the owner. The guard is the backstop |
| The volume is mounted during a build | The guard refuses to run commands | Covers only commands started through the guard |
| Claude's shell commands read the data | Sandbox deny rules. The program accepts no other location | Anthropic says the sandbox is not a security boundary. A numbered volume is on the sandbox's list but was not part of the proof below |
| Claude's file tools read the data | `Read` and `Edit` deny rules | Does not cover MCP servers |
| An MCP server or hook reads the data | Start build sessions without either | Relies on using the documented start command |
| Data is written to a plain folder named like the volume | The guard also refuses when `~/CareerAgentData` exists | A renamed volume, or one mounted elsewhere, is not detected |
| A job posting contains instructions aimed at the model | Treat postings as data. Code makes approvals and submissions | A posting could still skew a score |
| A tampered feed reaches the Mac | Signature and schema check | Does not make the text trustworthy |
| Private records are saved unencrypted | The program refuses a location that is not a mounted volume, or that macOS does not report as an encrypted disk image. Any doubt counts as not encrypted | Checked at the start of each run only. FileVault is not checked |
| An imported document contains instructions | No model reads it. Its text is stored as plain data | Phase 2 will show chosen quotes to a model, and must treat them as untrusted |
| An imported file, or a tampered reading package, takes control of the reader | The reader is confined by macOS. It cannot open private files, save files, use the internet, or start other programs. Each import first tries all of these and reads nothing unless every one is blocked. Blocked attempts are kept out of the macOS system log. Limits on size, pages, time, memory, and reply length. An import stops if memory use cannot be measured | Apple calls the confinement tool deprecated. If it is removed, imports stop. The reader can still see file names it guesses and its own program files. Practice is not confined. It opens only made-up text files and never loads the PDF or Word packages |
| Document text changes what Terminal shows | The reader removes control and direction characters. The main program refuses any reply that still has them | Look-alike letters are not detected |
| A document overstates a claim | Numbers with their signs, ranges, and units, the meaning of each date, and words such as "helped" or "planned" must match. The database refuses a changed fact that keeps VERIFIED. The owner reviews every suggestion | Fixed rules can miss a change in meaning. A true quote does not prove that the document is right |
| A document holds something untrue, such as a number that AI added | The import asks whether the owner has checked it. An unchecked document never gives VERIFIED. The owner can take the answer back later | Relies on the owner checking carefully |
| A confidential name is missed | A list of names is saved only if every name can be protected. Every record is searched each time, with earlier versions and suggestions, ignoring letter case, spaces, and hyphens | Abbreviations, misspellings, and names not on the list are missed |
| An upgrade damages the database | It is copied first, and a failed upgrade changes nothing | Old backups hold private data and stay on the volume until the owner deletes them |
| The database file or `documents` folder leads to another place | Links, files with a second name, and folders on another disk are refused. Both are owner-only | A program already running as the owner could swap one after the check |
| The database writes temporary data outside the volume | SQLite keeps it in memory, and the program stops if it cannot | macOS can still move memory to disk. FileVault protects that |
| Interview answers stay visible in Terminal | Close the window afterward | Relies on the owner |
| Interview answers are recorded by Claude or an automated job | The real interview runs only in an interactive Terminal outside both | Recognizes Claude Code and common automated jobs only |
| An agent result is exaggerated | Results without evidence, or with an unapproved estimate, are blocked | Code checks that evidence is named, not that it is true |
| An internal role is submitted | Refused in code, whatever the settings say | Depends on roles being marked internal correctly |
| An internal role is not recognized | The interview collects the employer names, but nothing uses them yet. Proposed for the submission phase: stop submissions if the internal employer list is empty | A misspelled employer name could be missed |
| The server is compromised | It holds no personal data and cannot reach the Mac | The watchlist would be exposed |
| Personal data reaches the public repo | Synthetic data only, `.gitignore`, leak checks on files and every commit, review before each push | Scans find known patterns only |
| Claude or Gmail credentials are stolen | Kept off the server and out of the repo. Leak checks before each commit and on GitHub | Anyone using the unlocked Mac has the owner's access |
| A dependency is malicious or vulnerable | Pinned versions and hashes, `pip-audit`, and few packages, each with a recorded reason | A new problem may not be known yet |
| A GitHub Action is changed by an attacker | Actions pinned to exact commits, read-only permissions | Pins must be updated by hand or by Dependabot |
| The OpenRouter key is exposed | Stored as a GitHub secret, used only by a workflow started by hand, $35 monthly limit | Anyone with write access could change that workflow |
| Private data is sent to outside reviewers | gitleaks and the leak check scan exactly what is sent, sending requires `--send`, and requests require zero data retention | The scan finds known patterns only. Account settings must also exclude safety retention |
| Claude takes an external action the owner did not approve | Kill switch, audit log, and rules enforced in code | Not connected until external actions exist |
| The audit log is altered | Each row includes a hash of the row before it | Not detected: removing the newest rows, or rebuilding the whole log. Phase 2 adds an outside copy of the newest hash |
| Career text is stored through phone sessions | Trusted devices, drafts by reference, no pay details | Transcripts are stored on Anthropic's servers |

## Sandbox settings

Checked against Anthropic's documentation on 2026-12-22. Installed Claude Code: 2.1.296.

| Setting | Result |
|---|---|
| `sandbox.enabled` | Valid |
| `sandbox.failIfUnavailable` | Valid. Claude Code refuses to start if the sandbox cannot |
| `sandbox.allowUnsandboxedCommands: false` | Valid. Commands typed after `!` usually still run outside the sandbox |
| `sandbox.credentials.files` with `mode: deny` | Valid for files and folders. Entries merge across settings files |

Sources: [sandbox setup](https://code.claude.com/docs/en/sandbox-setup),
[sandbox reference](https://code.claude.com/docs/en/sandbox-reference),
[settings reference](https://code.claude.com/docs/en/settings-reference), and
[permissions](https://code.claude.com/docs/en/permissions).

### Build settings

Active in this repo as `.claude/settings.json`:

```json
{
  "disableAllHooks": true,
  "permissions": {
    "deny": [
      "Read(~/CareerAgentData/**)",
      "Edit(~/CareerAgentData/**)",
      "Read(//Volumes/CareerAgentData*/**)",
      "Edit(//Volumes/CareerAgentData*/**)"
    ]
  },
  "sandbox": {
    "enabled": true,
    "failIfUnavailable": true,
    "allowUnsandboxedCommands": false,
    "credentials": {
      "files": [
        { "path": "~/CareerAgentData", "mode": "deny" },
        { "path": "/Volumes/CareerAgentData", "mode": "deny" }
      ]
    }
  }
}
```

Start build sessions from a terminal in this folder with `claude --strict-mcp-config`. With no
`--mcp-config` file, this loads no MCP servers.

`disableAllHooks` also turns off the owner's general hooks, such as the push review reminder, in
this repo only.

### Proof, 2026-12-22

Tested with Claude Code 2.1.296, using these settings with a synthetic name in place of
`CareerAgentData`. A synthetic disk image and a synthetic home folder each held one fake file.

| Check | Result |
|---|---|
| Ordinary shell reads both files | Succeeded, so the files were readable |
| Claude reads them with a shell command | Blocked |
| Claude starts a script that reads them | Blocked |
| Claude uses its Read tool | Blocked |
| Guard runs a command while the volume is mounted | Refused, inside and outside the sandbox |
| `--strict-mcp-config` | No MCP servers loaded |

Not tested: a request to run a command outside the sandbox. The test session did not attempt one.
The documentation says `allowUnsandboxedCommands: false` ignores such requests.

Repeat this proof after a major Claude Code update.

## Server hardening (Phase 2)

Follow the 12-step checklist in section 5 of the decisions file. Test the recovery console before
closing SSH.
