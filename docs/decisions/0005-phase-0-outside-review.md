# Phase 0 outside review

Two independent models reviewed commit `2143184` on 2026-12-27: Kimi K3.1 Pro (K) and GPT-6.1 Sol
(S). They returned 23 findings. Each was checked against the code. The owner approved the fixes on
2026-12-27.

## Fixed

| Finding | Rated | Fix |
|---|---|---|
| K-R2, S-R1, S-R4: a link could send the database outside the volume, and an existing file could stay readable by others | High | Links and files with a second name are refused. The file is always set to owner-only |
| K-R1, S-R2: the check before sending misses some kinds of key | High | gitleaks scans exactly what is sent. If it cannot run, nothing is sent |
| S-R3, K-R5: the sandbox may not cover every data location | High | Real data is accepted only on `/Volumes/CareerAgentData` or a numbered copy of that name |
| K-R4, S-R9: leaks that were added and later deleted are missed | Medium | `make leakcheck` also reads every commit. A partial history fails the check |
| S-R5: folder names with brackets, or folders that cannot be checked, pass the guard | Medium | Names are taken literally, and a failed check refuses the build |
| S-R12: the guard and interview use whichever Python is installed | Medium | The guard also runs on Apple's Python 3.9. The interview uses the project's Python 3.12 |
| S-R10: tests and review could cover different code | Medium | The phase gate and review refuse uncommitted changes |
| S-R11: an internal role that fails a hard requirement is still listed | Medium | Excluded, as the approved rubric says |
| K-R3: the real interview can run where answers are recorded | Medium | It runs only in an interactive Terminal, and never inside Claude Code or an automated job |
| S-R8: the build tool's version is not fixed | Medium | Pinned to 0.14.0 |

## Scheduled

| Finding | When |
|---|---|
| K-R8: the program does not confirm that the volume is encrypted | Phase 1, before any real data |
| K-R6, S-R7: the weekly cap is not saved, and trusts the week it is given | Phase 2 |
| K-R7: the internal role block trusts a label set elsewhere | Phase 2 |
| S-R6: two kill switch changes at the same moment can conflict | Phase 2, before the first external action |
| K-R9: someone who can write to the database can rebuild the audit log | Phase 2, before the first external action |

## No change

| Finding | Reason |
|---|---|
| K-R10: the gitleaks download does not follow redirects | Incorrect. The command includes `-L`, and the GitHub check passes |
| K-R11: reviews are shown on a public page | They cover only public code and synthetic data, and that content is scanned before it is sent |
| K-R1, in part: the scan cannot recognize names, employers, or career text | No pattern can do this reliably. Real data never enters the repo, and the owner reviews each push |
