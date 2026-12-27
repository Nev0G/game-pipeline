---
name: scout-creators
description: >-
  Find small and mid-size creators, streamers and press who cover this genre, with public contacts only.
  Load for step 1 of outreach.
---

# Scout creators

Look for people who can realistically answer: 2k to 150k followers, active, already covering this genre or its reference games, in the languages the game supports. Include curators and niche sites.

1. **Read** `creators_queue.csv` in the outreach folder; skip anyone already there.
2. **Collect evidence** for each: the title and URL of a video or article on a similar game, published in the last 90 days.
3. **Contact**: copy it verbatim from a public page (channel "About", Linktree, site) and put that page in `source_url`. Leave it blank when none is published; a guessed address is a false one.
4. **Append** the rows with `status=SCOUTED`, then run `python tools/pipeline/verify_outreach.py`.

Done when the check passes and every row has its evidence. Note any public stance on AI-made games: the user decides whether to write to them.

The queue holds personal contact details: keep it out of public repositories.
