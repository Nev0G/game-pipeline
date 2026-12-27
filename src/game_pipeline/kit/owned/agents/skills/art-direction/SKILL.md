---
name: art-direction
description: >-
  Visual identity, quality bar, animation priorities and the procedural pixel-art kit.
  Load before creating or editing sprites, icons, UI, shaders or effects.
---

# Art direction

Read `docs/art-direction.md` first: theme, vocabulary, palette, and what must never appear.

## Rules that hold for any game

1. **An icon is a specific object with one idea.** It reads at first glance at its real size. A generic shape with sparkles is a redo.
2. **Bosses and key items have character**: a recognisable thing with a twist, never a blob.
3. **8/10 or redo.** Score with `visual-qa-ratchet` before showing anything to the user.
4. **Movement goes to effects first**: buttons, impacts, flames, transitions; icons last.
5. **An effect stays in its frame** and never covers a number the player needs.
6. **Same screen words everywhere**: use the vocabulary of `docs/art-direction.md` in the UI, the tutorial and the store page.
7. **Every layout option gets every change.** Check each one.
8. **Cosmetics never change the rules.**

## Procedural pixel art (Python, reproducible)

`tools/pipeline/art/px.py` gives shapes shaded with 5 tones per material; `sculpt.py` gives lit volumes (signed distances). Write the game's drawings in `tools/art/`, one short function per image:

```python
import sys; sys.path.insert(0, "tools/pipeline/art")
from sculpt import art
ICONS = {}
@art((ICONS, 40), unit=32)          # drawn on a 32-wide plan, rendered in 40x40
def lantern(c):
    c.put(c.box(11, 10, 20, 25, 2), "brass")
    c.fire(16, 23, 7, 10)
ICONS["lantern"].save("assets/icons/lantern.png")
```

Run with `uv run --no-project --with pillow --with numpy python tools/art/<file>.py`. Keep one `export.py` that rebuilds every image. View the result enlarged (`px.sheet`) and at real size.

A character with many animations: propose the `sprites` add-on. Retouching by hand is the user's job in Pixelorama (free) or Aseprite; keep their file as the source from then on.

Outside assets: only to fill a real gap, CC0 preferred, credited in the README and in the game.
