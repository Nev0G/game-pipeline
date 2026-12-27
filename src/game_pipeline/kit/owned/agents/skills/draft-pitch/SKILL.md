---
name: draft-pitch
description: >-
  Write short, personal pitches for HOT creators, as drafts for the user to approve. Load for step 3 of outreach.
---

# Draft pitches

Everything stays a draft. The user approves each text, and sending needs their explicit go for that exact batch.

1. Write to `drafts_YYYY-MM-DD.md` in the outreach folder, one ` ```text ` block per message, in the creator's language. Set `status=DRAFTED`.
2. Shape, 90 words at most:
   - what their channel covers, with the video you noted (say it exists; do not claim to have watched it);
   - the twist of the game in one sentence;
   - the link to the free demo, release date and price;
   - a key offered, nothing asked in return;
   - the user's name.
3. Plain words, one idea per sentence, no superlatives.
4. Run `python tools/pipeline/verify_outreach.py` until it passes.
5. After sending, set `status=SENT` with the date. One message per person: check this before any new batch.

## Communities (Reddit, forums)

One post a day at most, a different text for each place, and answer comments before posting elsewhere. Read the rules of the community and the account's history first: young accounts are filtered. Show each text to the user before posting.
