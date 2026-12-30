---
name: testing-qa
description: >-
  Silent background tests, the five kinds of game test, rendered captures without a visible window,
  and cheap AI playtests. Load before running the engine or claiming that something works.
---

# Testing

`python tools/pipeline/guard.py --tests` runs every `[[tests]]` entry of `pipeline.toml` without window, sound or contact with real saves. It needs the `GODOT`, `UNITY` or `UNREAL` variable when the engine is not detected automatically.

## Silent engine

The user works on the same PC.
- Godot: `--headless --audio-driver Dummy`. Unity: through `tools/pipeline/unity_run.py` only (skill `unity-project`). Unreal: through `tools/pipeline/unreal_run.py` only (skill `unreal-project`).
- Godot 4 has no `--no-window`: the option is ignored and a window opens.
- `--headless` renders nothing. For a 3D scene, use `scene_shots.py`; for any other image or video, `tools/pipeline/hidden_desktop.ps1` (Windows) with `--write-movie`.

## Five kinds of test, in the order to add them

1. **Rules**: pure logic, no interface. Each test returns `true` at its end, so a script error that cuts it short counts as a failure.
2. **Content**: every data file loads, has its icon and its translation, and every number quoted in the tutorial is true.
3. **Monkey**: random clicks and keys for thousands of steps; fails when the game stops reacting. Finds soft locks.
4. **UI tour**: opens every screen by mouse, keyboard and gamepad; run it for each layout option.
5. **Screen sizes**: from 640×360 to ultrawide and portrait; the image is whole and clicks land in the right place.

Godot can exit with code 0 after a script error: use `expect` and `fail_on` in `pipeline.toml` to read the output too.

## Web demo

`web_demo.py check` plays the zip in a real browser with no window: page errors, missing files, calls to other sites, load time, random input. Look at both pictures it saves. Full command at the top of the file.

## AI playtest

Give a cheap model the game, a persona (beginner, fan of the genre) and the question "would you buy it?". Treat its report as leads: reproduce each one before fixing, and tell the user which ones you dismissed.

## Bug fix

Write the failing test first. When a save format changes, load a save from every older version.
