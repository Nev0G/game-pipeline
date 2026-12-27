---
name: level-design
description: >-
  Levels in 2D or 3D: teaching order, grey blockout, tile maps the user can edit, automatic checks.
  Load before designing, building or reviewing a level, a map or a room.
---

# Level design

## Each level in one line

Write it in `SPEC.md` before building: **what it teaches, what it tests, what the player remembers**. A level with nothing in one of the three is cut or merged.

- A new idea appears alone and safe, then with a risk, then combined with an old one.
- The goal is visible, or its direction is, within five seconds.
- Alternate tension and rest. Put a checkpoint before each difficulty, never before a dialogue.

## Blockout

Build in grey boxes at real scale and play it before any art. Fix the metrics first and keep them in one place in the code: walk speed, jump height and length, door width, attack range. Every gap and step derives from them.

## 2D maps

Keep maps in files the user can open and repaint, never as coordinates in code.
- Simple tile maps: the engine's own editor.
- Many linked rooms, entities with fields, automatic tiles: **LDtk** (free, MIT, https://ldtk.io). Its `.ldtk` file is plain JSON: write it by script, then the user adjusts it by eye. Ask before adding the importer to the engine.

## Automatic checks

Add them to the content tests (skill `testing-qa`), for every level file:
1. It loads, has one entry and at least one exit.
2. The exit is reachable with the real jump and walk metrics (graph or navigation search).
3. No spawn point sits inside a wall, no key sits behind its own door.
4. A bot finishes it, or the monkey test runs in it without getting stuck.

Done when the checks pass and the user has played it once from the start.
