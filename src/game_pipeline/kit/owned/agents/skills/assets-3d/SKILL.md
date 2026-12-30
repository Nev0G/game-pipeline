---
name: assets-3d
description: >-
  3D models: scripted or live modelling in Blender, contact sheets, budgets, export and import.
  Load before creating, editing, buying or importing a mesh, a texture for a mesh, or a 3D animation.
---

# 3D assets

Read `docs/art-direction.md` first. Decide the budget before modelling: write it as `[[models3d]]` in `pipeline.toml`. `guard.py` enforces it.

## Choose the route

| Need | Route |
|---|---|
| Props, architecture, anything hard-edged or in series | **Scripted**: reproducible, reviewable, no window |
| Shaping by eye with the user, fixing an existing `.blend` | **Live**: Blender MCP, after `game-pipeline add blender` |
| Creatures, faces, cloth | Bought or CC0 (Poly Haven, Poly Pizza, Kenney): check the licence, credit it, then run the same checks |

**Scripted.** One short file per model in `tools/models/`, built with `tools/pipeline/blender/kit3d.py` (its docstring lists the helpers):
`python tools/pipeline/blender_run.py script tools/models/lantern.py`

**Live.** The user keeps Blender open with the add-on on. Ask them to save first, work in small steps, call `look` after each one, and finish by exporting a `.glb`. Safe mode is on: scripts reach `bpy`, not the disk or the network. `generate_*`, `rig_model` and `render_cloud` can cost money: state the price and get a yes before each call.

## Check every model

1. `python tools/pipeline/blender_run.py sheet <model.glb>` gives four views and the wireframe. Look at it at full size.
2. `python tools/pipeline/model_check.py <model.glb>` measures triangles, surfaces, materials, textures, size, origin and animations.
3. See it in the game's own light and at its real distance with `scene_shots.py` (skill `scene-3d`). A model that only works on its sheet is a redo.

Done when the silhouette is recognisable at game distance, the budget holds, and the user has seen the picture.

## Conventions

- 1 unit = 1 metre. Origin where the object is held or placed. Scale applied.
- One material per prop when possible: each extra one is a draw call. Share an atlas or a palette texture across a family.
- Detail goes where the player looks; flat areas get none. Bevel hard edges so they catch light.
- Godot reads `.glb` and builds lower detail levels itself. Unity needs `com.unity.cloud.gltfast` for `.glb`, or an `.fbx` made by `blender_run.py convert`. Unreal imports `.glb` directly via Interchange (converting metres to centimetres), or `.fbx` via `blender_run.py convert`.
