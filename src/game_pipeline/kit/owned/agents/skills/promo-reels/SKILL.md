---
name: promo-reels
description: >-
  Trailers, GIFs and short vertical clips, from real gameplay or from a generated start frame.
  Load when making or refreshing promo video.
---

# Promo video

Drafts go to the `reels` folder of `pipeline.toml`. Finished trailers are replaced only when the user asks.

## Real gameplay (first choice)

1. Work in a **copy** of the project, never in the game itself.
2. Write one `Promo` scene that plays each shot with a fixed seed and scripted inputs, so that every take has the same timing.
3. Record with Godot's `--write-movie <file>.avi --fixed-fps 60 --resolution 1920x1080` through `tools/pipeline/hidden_desktop.ps1`: no window, no stolen focus. Record pixel-art GIFs at the native resolution.
4. Cut with ffmpeg. Sound at −14 LUFS, true peak under −1 dB.
5. First 2 seconds: the twist, visible without sound. Vertical version: reframe each shot, keep text away from the edges.

## Generated clip (teaser, mood)

```
uv run --no-project --with "google-genai>=2" python tools/pipeline/promo_reel.py --image promo/cover.png --motion "slow push-in, steam rising" --aspect 9:16 --name teaser --dry-run
```

Drop `--dry-run` to spend credits, once the user agreed. Put `[art] style` and `forbidden` in the prompt. Never present a generated clip as gameplay.
