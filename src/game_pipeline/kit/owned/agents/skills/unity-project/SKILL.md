---
name: unity-project
description: >-
  Unity projects under the pipeline: silent tests in a mirror copy, assembly layout, web demo, and which official Unity skill does what.
  Load before running, testing, building or structuring a Unity game.
---

# Unity project

## The mirror

`tools/pipeline/unity_run.py` copies `Assets`, `Packages` and `ProjectSettings` to `.pipeline/unity` and runs Unity there. The user can keep the project open, and the copy carries another product name, so real saves and PlayerPrefs stay untouched. Edit the project, never the mirror.

- `python tools/pipeline/unity_run.py test EditMode` or `test PlayMode`. PlayMode includes the pipeline's monkey, injected into the mirror only.
- `python tools/pipeline/scene_shots.py`: pictures and cost of the scenes.
- `ALLOW_EXPORT=1 python tools/pipeline/unity_run.py build WebGL <folder>`, or `web_demo.py build`: only when the user asks.

The first run imports the whole project and is slow; run it in the background. The editor version comes from `ProjectVersion.txt`; the variable `UNITY` overrides it. "Aucune licence" means the user must activate one in Unity Hub: activation is their decision.

These Unity scripts compile against Unity 6000.7 but have not yet run on a real game. On the first run, compare the number of tests with what the project contains, and report anything odd instead of working around it.

## Layout

- `Assets/Rules/` with its own `.asmdef` and **No Engine References**: pure C#, tested in EditMode in milliseconds.
- `Assets/Game/` with its `.asmdef`: scenes and components, thin, calling the rules.
- `Assets/Tests/EditMode/`: add the name of the rules assembly to `references`. Code outside an `.asmdef` is invisible to tests.
- Content is ScriptableObjects or JSON, one file each, so `[[counts]]` can count it.
- Commit every `.meta` file. Serialise assets as text.
- `Assets/link.xml` keeps types reached only by reflection: web builds strip the rest.

## Official Unity skills, when installed

Prefer them for engine work; this kit adds only the method and the checks.

| Need | Skill |
|---|---|
| New project, packages, editor from the shell | `new-unity-project`, `unity-package-management`, `unity-cli`, `unity-pipeline` |
| Finish and light | `craft-game-floors`, `light-scene`, `urp-postprocessing` |
| Interface | `create-ui` |
| Web size, audio, project audit | `optimize-web`, `optimize-audio`, `project-auditor-fixes` |
| Collisions, online play, translation | `fix-3d-physics-collisions`, `build-multiplayer-game`, `localization` |
