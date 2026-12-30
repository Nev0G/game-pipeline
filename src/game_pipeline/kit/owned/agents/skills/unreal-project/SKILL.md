---
name: unreal-project
description: >-
  Unreal Engine projects under the pipeline: silent headless tests, C++ compile and packaging via bundled .NET,
  map captures, and project layout. Load before running, testing, building or structuring an Unreal game.
---

# Unreal Engine project

## Running silently

`tools/pipeline/unreal_run.py` locates the engine from `UNREAL`, the Windows registry (`HKCU:\Software\Epic Games\Unreal Engine\Builds`), or Epic Launcher's manifest using `EngineAssociation` in `*.uproject`. It runs `UnrealEditor-Cmd` with `-NullRHI -NoSound -Unattended -NoSplash -UserDir=<tmp>`, so no window opens, no audio plays, and real saves stay untouched.

- `python tools/pipeline/unreal_run.py test --filter Project`: runs Unreal Automation tests and reads `.pipeline/unreal-tests/index.json`.
- `python tools/pipeline/unreal_run.py compile`: compiles the C++ `*Editor` target through `Build.bat` (skips cleanly on Blueprint-only projects).
- `python tools/pipeline/scene_shots.py`: loads each map in `[scenes]`, measures content, and captures every `CameraActor`.
- `ALLOW_EXPORT=1 python tools/pipeline/unreal_run.py build Win64 <folder>`: packages through `RunUAT.bat BuildCookRun`, only when the user asks.

Always compile and package through `Build.bat` / `RunUAT.bat` (which `unreal_run.py` calls): they resolve Unreal's bundled .NET SDK automatically, whereas invoking `UnrealBuildTool.exe` directly depends on the system .NET runtime.

The first run compiles shaders and is slow; run it in the background. These Unreal scripts are tested against a fake editor: on the first real run, compare the reported test count with the project's tests and report anything odd instead of working around it.

## Layout

- Put pure game rules in a standalone C++ module (`Source/<Game>Rules/` with minimal engine dependencies) or clean Blueprint-callable functions, and cover them with `IMPLEMENT_SIMPLE_AUTOMATION_TEST` under `Project.*`.
- Store content as `UDataAsset` or `DataTable` JSON/CSV files, one item per asset or row, so `[[counts]]` in `pipeline.toml` can verify store claims.
- Commit `*.uproject`, `Config/`, `Content/`, `Source/`, and `Plugins/`. Ignore `Binaries/`, `DerivedDataCache/`, `Intermediate/`, and `Saved/`.
- 1 Unreal unit = 1 cm. Blender exports `.glb` in metres; Unreal's Interchange imports `.glb` at 1:1 scale, or convert to `.fbx` with `blender_run.py convert`.
- Unreal 5 has no official browser export: ship a Windows/desktop demo build instead of `[web]`.
- Optional add-ons via `game-pipeline add`: `unreal-skills` (31 UE5 skills), `unreal-api` (exact UE C++ API lookup), `unreal-mcp` (live editor control), `game-assets` (CC0/CC-BY art with Unreal 5.9 plugin).
