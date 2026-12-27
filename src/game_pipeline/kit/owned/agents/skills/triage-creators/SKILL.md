---
name: triage-creators
description: >-
  Score scouted creators from 0 to 100 and keep the best leads. Load for step 2 of outreach.
---

# Triage creators

Score each `SCOUTED` row of `creators_queue.csv`:

| Criterion | Weight | Full marks |
|---|---|---|
| Genre fit | 40 | Covers the reference games of `SPEC.md` regularly |
| Reachability | 25 | 2k to 150k followers |
| Recent activity | 20 | Published in the last 30 days, with comments |
| Verified contact | 15 | Public address or open messages, with `source_url` |

- **HOT** (75 and up): next batch, 15 a week at most.
- **WARM** (55 to 74): reserve.
- **SKIP** (under 55): kept in the file so that nobody scouts them again.

Write the score, the status and a one-line reason in `notes`. Done when no row is left at `SCOUTED`.
