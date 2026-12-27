---
name: release-store
description: >-
  Exports, free demo, store page, pricing, press kit, release day.
  Load before exporting, uploading, or editing anything in the promo folder.
---

# Release and store page

## Gates

- **Export only when the user asks**; after a change, propose it. Then set `ALLOW_EXPORT=1` for that command.
- **Upload only when the user asks** (`ALLOW_PUBLISH=1`). The full game stays off the public page until release day.
- Run `python tools/pipeline/guard.py --tests` before each export, then start the exported build once.

## Demo

- Same project, separate export tag. One file holds its limits (last act, open content, store link).
- It has its own save folder; the full game picks the progress up.
- It must reach the moment where the depth shows. Measure how long an average player takes to finish it.
- A browser version removes the download barrier: `[web]` in `pipeline.toml`, then `web_demo.py build`, `check` and `play`. Export without threads so that Safari and itch.io run it.

## Store page

- The first line states the twist. Then a GIF of it, then the rest.
- Every number comes from the game: declare it under `[[counts]]` so that `guard.py` catches drift.
- **The live page is the truth.** Once the user edited it online, start from a saved copy of the live text, never from the old draft. After saving, reload the public page and check that the change is there.
- Price: check whether the store adds tax to it, and note the date of the exchange rate.
- AI disclosure: fill the store's field according to what was really generated. The user decides the wording; an honest answer is ready if someone asks.
- Unsigned Windows build: explain the "Windows protected your PC" message in the install notes.

## Captures

Redo screenshots, GIFs and trailers only when the user asks: it is long, and they must upload everything again. Say which ones now show an outdated rule.
