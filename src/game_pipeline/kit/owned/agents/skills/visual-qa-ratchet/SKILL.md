---
name: visual-qa-ratchet
description: >-
  Score icons, sprites and captures against the 8/10 bar and redo the weak ones, three passes at most.
  Load after generating any image and before showing it to the user.
---

# Visual ratchet (v1 → v2 → v3)

1. **Score** the batch:
   ```
   uv run --no-project --with pillow --with numpy python tools/pipeline/visual_ratchet.py <image or folder> --ai --report .pipeline/ratchet_v1.json
   ```
   `--ai` needs `GEMINI_API_KEY`. Without it the tool only checks size, emptiness, contrast and cut edges.
   First use in a project: score three images the user already approved. If they fail, the bar is wrong, not the images: adjust `[art] threshold`.
2. **Look** at every image yourself, at real size and enlarged. The tool cannot judge **style**: set the image beside approved ones and against `docs/art-direction.md`. When you and the tool disagree, keep the lower mark.
3. **Redo** each image under the bar by fixing the criterion that failed, not by adding detail. Score again.
4. **Stop** when all pass, or after v3. Then show the user a contact sheet, with the images still under the bar named and explained.

The mark only goes up: keep the previous version when a new pass scores lower.
