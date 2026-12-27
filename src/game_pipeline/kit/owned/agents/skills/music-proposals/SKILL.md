---
name: music-proposals
description: >-
  Commission looping game music from sub-agents, check it by measurement, and get the user's approval by ear.
  Load when adding or replacing music.
---

# Music

No track enters the game before the user has heard it and said yes.

1. **Fill `docs/music-brief.md`**: mood, tempo range, what the track must differ from, where it plays.
2. **One folder per proposal** (`music_proposals/<name>/`). The composer writes only there, plays no sound on the PC, and renders in under a minute. Several proposals can be made in parallel by sub-agents, each with the full brief.
3. **Synthesis kit**: `tools/pipeline/audio/synth.py` (oscillators, FM, bells, filters, envelopes, `reverb_loop` whose tail wraps to the start). Write OGG in blocks of 8192 samples: libsndfile crashes on long single writes.
4. **Measure**, fix, repeat at least twice:
   ```
   uv run --no-project --with numpy --with scipy --with soundfile python tools/pipeline/audio_check.py <track.ogg> [stems...]
   ```
   Peak ≤ 0.95, seam ≤ 1, stems of equal length. Check by computation that no melody note clashes with its chord.
5. **Present** the files with title, tempo, key, form and known weaknesses. You cannot hear them: report what you measured.
6. **Once approved**: add it to the game, to the README table (moment → track → file) and to `docs/decisions.md`.

In game: one track at a time with a crossfade; a boss gets its own track alone; stems let the intensity follow the action.
