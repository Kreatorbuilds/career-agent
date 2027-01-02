# Phase 1 choices

The owner approved these on 2026-12-27. Item 6 replaces an earlier rule that AI-written text could never
be proof.

1. Claude does not read the owner's documents in this phase. Fixed rules suggest records, and the
   owner confirms them in Terminal.
2. The owner's own words count as evidence, labeled STATED. Only a document quote gives VERIFIED. AI
   agent results still need separate proof.
3. Job, draft, and application tables wait for the phases that use them.
4. Scanned documents are not supported. The file needs selectable text.
5. TXT and MD files are supported as well as PDF and DOCX.
6. What matters is whether the owner has checked a document, not who typed it. The import asks, "Have
   you checked that everything in this document is true?" Until the answer is yes, its records stay
   STATED. The next import asks again.
7. Repeats are grouped, and different numbers or dates are flagged. An item already accepted or
   rejected, with the same words in the same job, is not asked about again.
8. `career add` saves one thing at any time. `career edit` corrects or removes it. A change is compared
   with the documents again, so it can lose or regain VERIFIED. Removal also deletes earlier versions,
   but not database backups.

9. Dates must mean the same as in the document. A quote that says 2015 to 2018 cannot verify reversed
   dates or a current job. Episodes and hours need their unit in the quote.
10. Everything about one suggestion is saved together. Stopping partway saves none of it, and the next
    import asks again.

11. The document reader is confined with `sandbox-exec`, which is built into macOS. An import is refused
    if the confinement cannot be shown to work. Apple marks the tool as deprecated, but the
    replacement needs a signed Mac app. Review this choice at each macOS upgrade.

12. The program outside the confinement treats the reader's reply as untrusted. It refuses a reply
    with hidden characters, and refuses to import if macOS cannot report the reader's memory use.
    Blocked attempts are kept out of the system log.
13. Signs, comparisons, ranges, and words that continue a number count as part of it. "Saved <5%" does
    not verify "Saved 5%". When this is unclear, the record stays STATED.
14. Hours can have decimals. Every other number must be whole, and nothing is rounded.
15. A decision is copied to a repeat only while the saved record is unchanged. Going back on a decision
    also undoes its copies.
16. `career edit` can change whether a document was checked, or forget it so that it can be imported
    again. Forgetting keeps the saved records as STATED.

Items 9 to 11 came from the first outside review on 2026-12-28, and items 12 to 16 from the second.

## Differences from the handoff

| Handoff | Built | Why |
|---|---|---|
| Separate tables for goals, voice, leadership, and preferences | One `answers` table with a fixed key for each question, plus the history | Each is a single answer. Later phases read them by key |
| `interviewer` skill | `career interview` in Terminal | Approved in `0003`. Answers do not pass through Claude |
| Confidential terms tagged on each record | Mentions are searched for each time | A saved tag could be out of date after a new name is added |
| `source_ids` column | `claim_evidence` table | One record can have several quotes |
| `checkins`: changes applied | The transcript, with changes kept in each record's history | Avoids storing the same change twice |

## Known limits

- A title and dates on separate resume lines give a STATED role, because one quote must hold the
  whole claim.
- Text in Word headers and footers is not imported.
- One date beside a job or degree is not enough to verify its start date.
- After "no" to "Did it go live later?", choosing back does not restore live. Use `career edit`.
- The importer cannot tell whether a document is true.
- Forgetting a document keeps the stage it gave an AI agent. Use `career edit` to change it.
