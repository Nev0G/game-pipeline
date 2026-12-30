# game-pipeline

**A game production pipeline for AI coding agents.** One command adds it to a Godot, Unity, Unreal Engine or other game project, and
Claude Code or Antigravity then follows the same method, tests and quality checks from the first idea to release.

## What it is for

An AI agent can write game code quickly. Left alone, it also skips tests, forgets past decisions, ships weak art, announces wrong
numbers on the store page and opens game windows while you work. This kit gives it what a small studio has:

- **A method:** phases in order, each with a clear condition to meet before the next one.
- **Skills:** short instructions the agent loads when it needs them, from game design to press outreach.
- **Tools:** scripts that test the game, measure assets and catch mistakes without using AI.
- **Guardrails:** commands the agent cannot run by accident, such as exporting, publishing or sending an email.

You stay the director: you approve the spec, the music, every message and every release.

It is not a game engine, a game template or a one-click game generator. It was extracted from the making of OVER 21, a 2D Godot game.

## Features at a glance

| Area | What you get |
|---|---|
| Design | Spec, decision log, level design method, balance measured with bots |
| Testing | Rule tests and a random-input "monkey" test, with no window or sound and with real saves kept safe |
| 2D art | Art direction, Python drawing toolkit, image scoring out of 10 |
| 3D | Scripted Blender modelling, contact sheets, model budgets, a picture and rendering cost for each scene camera |
| Audio | Music briefs, synth toolkit, loop measurements |
| Web demo | Build, play, and automatic check in a real browser |
| Release | Store page, press kit, promo clips, and numbers checked against the game files |
| Outreach | Creator research and pitch drafts; nothing is sent |
| Add-ons | Live Blender control, animated 2D sprites, three.js |

### Engine support

| Engine | Status |
|---|---|
| Godot 4 | Full support, tested with Godot 4.7 |
| Unity 6 | **Not yet run in the Unity editor.** The C# scripts compile against Unity 6000.7 and the Python side is tested with a fake editor |
| Unreal Engine 5 | **Not yet run on a real UE project.** Detection, headless tests, C++ compile, packaging and map captures are tested with a fake editor |
| Other | Method, skills and general tools; you declare your own test commands |

## Installation

### 1. Install the requirements

- [Git](https://git-scm.com/downloads)
- [Python](https://www.python.org/downloads/) 3.11 or newer, available in the terminal (`python` on Windows, `python3` elsewhere)
- [uv](https://docs.astral.sh/uv/getting-started/installation/), which downloads and runs the kit
- An AI agent: Claude Code or Antigravity
- Your game engine, and Blender 4.2 or newer for 3D models

Windows is the main platform. Hidden-window captures use a Windows script; on Linux, Godot scene captures need `xvfb-run`.

### 2. Add the kit to your game

Open a terminal in the game folder.

**Existing Godot, Unity or Unreal project** (engine and game name are detected):

```powershell
uvx --from git+https://github.com/Nev0G/game-pipeline game-pipeline init
```

**New game in an empty folder** (use `godot`, `unity`, `unreal` or `other`; the game project goes in `game/`):

```powershell
uvx --from git+https://github.com/Nev0G/game-pipeline game-pipeline init --engine godot --name "My Game" --studio "My Studio" --language en
```

Existing files are never overwritten. Add `--dry-run` to see what would be written first.
If you already have an `AGENTS.md` or a `CLAUDE.md`, the command prints the lines to add to it.

### 3. Tell the tools where your programs are

Only needed for programs that are not found automatically. On Windows, run this once, then reopen the terminal:

```powershell
setx GODOT "C:\path\to\Godot.exe"
setx BLENDER "C:\path\to\blender.exe"
```

| Variable | Used for |
|---|---|
| `GODOT`, `UNITY`, `UNREAL`, `BLENDER` | Path to each program (for Unreal, engine root folder or `UnrealEditor-Cmd.exe`) |
| `CHROMIUM` | Browser for the web demo check, if Edge, Chrome or Brave is not found |
| `GEMINI_API_KEY` | Optional: AI image scoring, and promo clips (paid) |

### 4. Start working

Open the agent in the game folder and ask:

> Apply the game-kickoff skill.

It asks about your game, writes `SPEC.md` and prepares the first tasks. To check the project at any time:

```powershell
python tools/pipeline/guard.py --tests
```

A new project fails this check until it has a main scene. That is expected.

### Update

```powershell
uvx --refresh --from git+https://github.com/Nev0G/game-pipeline game-pipeline update
```

Skills and tools you changed are kept and listed. `--force` replaces them.

### Language

Skills are written in English. Command messages, tool output and the document templates are in French for now.
`--language` sets the project's working language in `pipeline.toml`; it does not translate them.

## How a game moves forward

| Phase | Skills | Move on when |
|---|---|---|
| 1. Idea | `game-kickoff` | You approved `SPEC.md` |
| 2. Core loop | `testing-qa` | A full run is playable from start to end |
| 3. Balance | `balance-playtest` | Bot win rates are measured |
| 4. Levels, art, sound | `level-design`, `assets-3d`, `scene-3d`, `art-direction`, `visual-qa-ratchet`, `music-proposals` | Images score 8/10 and you approved the music by ear |
| 5. Demo and store page | `release-store`, `promo-reels` | Announced numbers match the game |
| 6. Creators and press | `scout-creators`, `triage-creators`, `draft-pitch` | You approved every message |
| 7. Player feedback | `balance-playtest` | Every remark has been measured |

`game-pipeline` is the entry skill: it holds this map and the working loop. `unity-project` is added for Unity games, and `unreal-project` for Unreal Engine games.

## Optional add-ons

```powershell
uvx --from git+https://github.com/Nev0G/game-pipeline game-pipeline add blender
```

| Add-on | What it adds | Source |
|---|---|---|
| `blender` | The agent models live in your open Blender | [ahujasid/mcp-for-blender](https://github.com/ahujasid/mcp-for-blender) 2.7.0, GPL-3.0 |
| `sprites` | Animated characters, effects and 2D maps from generated images | [0x0funky/agent-sprite-forge](https://github.com/0x0funky/agent-sprite-forge), MIT |
| `threejs` | 3D games in the browser | [CloudAI-X/threejs-skills](https://github.com/CloudAI-X/threejs-skills), MIT |
| `unreal-skills` | 31 Unreal Engine 5 skills (C++, GAS, StateTrees, Niagara, PCG, UMG, networking, tests) | [quodsoler/unreal-engine-skills](https://github.com/quodsoler/unreal-engine-skills), MIT |
| `unreal-api` | Instant, exact Unreal Engine C++ API lookups (no hallucinated signatures or `#include`s) | [fuatcankoseoglu/unreal-api-mcp](https://github.com/fuatcankoseoglu/unreal-api-mcp) 0.3.2, MIT |
| `unreal-mcp` | Live Unreal Engine 5 editor control (scenes, Blueprints, assets, viewport) | [GenOrca/unreal-mcp](https://github.com/GenOrca/unreal-mcp) 2.2.0, Apache-2.0 |
| `game-assets` | Free CC0/CC-BY art with license check, auto credits and direct import into Unreal, Blender, Godot or Unity | [Rare-Works/game-assets](https://github.com/Rare-Works/game-assets) 0.92.0, MIT |

Add-ons come from their own repositories, at versions pinned in `kit/addons.toml`.

**Finish the Blender setup:**

1. Install the Blender extension: `$env:PYTHONUTF8=1; uvx mcp-for-blender==2.7.0 install-addon`
2. In Blender, open Edit > Preferences > Add-ons and enable "MCP for Blender".
3. Keep Blender open, restart the agent and accept the `blender` server.

Save your work first: the agent runs Python inside Blender. Safe mode is on, which blocks direct file and network access from scripts,
though Blender's own save and export commands still work. Telemetry is off, and Claude Code asks before each tool that can cost money.
Scripted modelling with `blender_run.py` needs no add-on.

Image and video generation in `sprites` uses online services that often charge.

## Reference

<details>
<summary><b>Files added to your project</b></summary>

| File | Role | Owner |
|---|---|---|
| `pipeline.toml` | All settings: paths, tests, style, announced numbers, AI models | You |
| `AGENTS.md`, `CLAUDE.md` | Project rules for the agent, 60 lines at most | You |
| `SPEC.md`, `docs/` | Target game, art direction, decisions, music brief | You |
| `promo/` | Store page, press kit, campaign, contacts | You |
| `<game>/tests/`, or `Assets/Tests/` in Unity | Starter tests | You |
| `.agents/skills/` | The 17 skills | Kit |
| `tools/pipeline/` | The tools | Kit |
| `.claude/settings.json`, `.agents/hooks.json` | Guardrail hook, added to your settings | Shared |

Your files are created once and never touched again. Kit files follow updates.

</details>

<details>
<summary><b>Tools</b></summary>

All of them live in `tools/pipeline/`. Full commands are at the top of each file.

| Tool | Effect |
|---|---|
| `guard.py` | Checks project rules, announced numbers, message drafts and 3D budgets; `--tests` also runs the game tests |
| `blender_run.py script` / `sheet` / `convert` | Models from a script, renders four views of a model, converts formats |
| `model_check.py` | Measures `.glb` and `.gltf` models: triangles, materials, textures, size, origin |
| `scene_shots.py` | One picture per camera of each 3D scene, with its cost against the budget |
| `unity_run.py test` / `build` | Runs Unity without a window, in a copy of the project |
| `unreal_run.py test` / `compile` / `build` | Runs Unreal Engine without a window or sound, with isolated saves (`-UserDir`) |
| `web_demo.py build` / `play` / `check` | Builds the browser demo, opens it, or checks it in a real browser |
| `visual_ratchet.py` | Checks images technically; `--ai` adds a Gemini score |
| `audio_check.py` | Measures a music loop |
| `promo_reel.py` | Makes a short promo clip from an image (paid) |
| `verify_outreach.py` | Checks contacts and message drafts |
| `hidden_desktop.ps1` | Captures the game with no visible window (Windows) |
| `art/`, `audio/synth.py`, `blender/kit3d.py` | Python toolkits for drawing, composing and modelling |

</details>

<details>
<summary><b>Guardrails</b></summary>

Before each agent command, a hook blocks:

- Godot, Unity or Unreal Engine started with a window, or Godot/Unreal with sound;
- an export without `ALLOW_EXPORT=1`;
- a publication (butler, steamcmd) without `ALLOW_PUBLISH=1`;
- an email without `ALLOW_LIVE_SEND=1`.

This is a net against mistakes, not a security barrier: an agent could work around it.

</details>

<details>
<summary><b>Tools reviewed and left out (December 2026)</b></summary>

| Tool | Reason |
|---|---|
| Hunyuan3D 2 | Its license excludes the European Union, the United Kingdom and South Korea |
| AudioCraft (MusicGen) | Model weights are for non-commercial use only |
| elevenlabs-mcp | Archived repository, paid service |
| chongdashu/unreal-mcp | No license shown on GitHub, no change since April 2025 (replaced by `GenOrca/unreal-mcp`) |
| godot-mcp, Unity-MCP | Overlap with this kit's tools and Unity's official one |
| glTF-Transform, playwright-mcp | Need Node.js; replaced by `model_check.py` and `web_demo.py check` |
| ComfyUI | Needs a strong graphics card; images already go through Gemini |
| superpowers | General development method that overlaps with this one |

Skills by other authors that work well alongside this kit: `grill-me`, `code-review`, `diagnosing-bugs`, `tdd`, `emil-design-eng`, `impeccable`.

</details>

<details>
<summary><b>Changing the kit</b></summary>

- Skills and tools: `src/game_pipeline/kit/owned/`. Document templates: `kit/seeded/`. Engine presets: `kit/engines/`.
- Raise `__version__` in `src/game_pipeline/__init__.py`.
- Test with `python -m unittest discover -s tests`.
- Without uv: clone the repository, then run `python -m game_pipeline init <game folder>` from `src`.

</details>

## License

[MIT](LICENSE). Games made with this kit are yours. Optional add-ons keep their own licenses, listed above.
