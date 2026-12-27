---
name: game-pipeline
description: >-
  Map of the game production pipeline: phases, exit gates, and which skill covers each phase.
  Load when starting a game, choosing what to do next, or closing a milestone.
---

# Game pipeline

Facts live in `pipeline.toml` (paths, tests, store, art, counters). Decisions live in `docs/decisions.md`.

| Phase | Skill | Exit gate |
|---|---|---|
| 1. Kickoff | `game-kickoff` | `SPEC.md` approved by the user, first tickets written |
| 2. Core loop | `testing-qa` | A full run is playable start to end; rule tests green |
| 3. Balance | `balance-playtest` | Bot win rates measured and recorded for each skill level |
| 4. Art, juice, sound | `art-direction`, `visual-qa-ratchet`, `music-proposals` | Every asset passes the ratchet; the user approved each track by ear |
| 5. Demo | `release-store` | Demo has its own saves and ends on a wish for more |
| 6. Store page and promo | `release-store`, `promo-reels` | `guard.py` finds no drift between promo and game |
| 7. Outreach | `scout-creators` → `triage-creators` → `draft-pitch` | The user approved every message |
| 8. Player feedback | `balance-playtest` | Each remark measured, then kept or dismissed with a reason |

## The loop for every change

1. **Read** `docs/decisions.md`: a settled choice stays settled.
2. **Build** the smallest version the user can see or play.
3. **Verify** with `python tools/pipeline/guard.py --tests`.
4. **Show** one image, GIF or audio file. The user judges by eye and ear; words are not proof.
5. **Record** the decision, its date and its reason in `docs/decisions.md`.

## Milestone gate

Before a demo, a release or an export: ask a model of the **other family** for a fresh-eyes review (it gets the spec and the diff, not your conclusions). Verify each finding with a failing test, a measurement or a capture; fix what holds; list what you dismissed and why.
