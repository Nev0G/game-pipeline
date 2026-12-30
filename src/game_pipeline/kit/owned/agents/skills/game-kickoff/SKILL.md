---
name: game-kickoff
description: >-
  Turn a game idea into SPEC.md, an art direction and a first playable slice.
  Load for a new game, or an existing project that has no SPEC.md.
---

# Game kickoff

1. **Interview** (3 to 6 questions, one at a time, each with your recommendation; use `grill-me` if installed). Cover:
   - the **twist**: the one rule that makes this game itself, in one sentence;
   - the reference game, and what must differ from it;
   - length of a run, target platform, price or free;
   - visual identity: theme, vocabulary, what must never appear.
   Done when you can state the twist and the user says "yes, that".
2. **Write `SPEC.md`** from the template. Keep numbers in it: targets, durations, amounts of content.
   Done when no `À REMPLIR` is left and the user approved it.
3. **Write `docs/art-direction.md`**, then copy its one-line summary into `[art] style` and `forbidden` in `pipeline.toml`: the ratchet rejects what is forbidden, and promo prompts reuse both.
4. **Fill `AGENTS.md`** (60 lines at most) and the tests in `pipeline.toml`.
5. **Cut tickets**, each one a vertical slice the user can play. The first is the core loop with placeholder art: one round, one decision, one consequence.
   Done when `python tools/pipeline/guard.py --tests` passes on an empty but running game.

## Architecture that pays off later

- Pure rules in their own folder, with no reference to a scene or an object on screen. Tests and balance bots run on them directly.
- One object holds the state of a run. The interface sends it commands and listens to its signals.
- Content is data (`.tres`, ScriptableObject, DataAsset, JSON): adding an item means adding a file, and `guard.py` can count it.
- The save folder can be changed by code. The random seed too.
