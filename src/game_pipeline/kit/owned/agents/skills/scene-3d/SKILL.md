---
name: scene-3d
description: >-
  3D scenes: camera, light, readability, rendering cost, captures from every camera.
  Load before building, lighting or optimising a 3D scene, or judging how one looks.
---

# 3D scenes

`python tools/pipeline/scene_shots.py` opens the scenes of `[scenes]` in `pipeline.toml` with no visible window, saves one image per camera to `.pipeline/shots/`, and compares the cost with the budgets. Put a camera at each view that matters: arrival, main path, fight, worst case for performance.

## Order of work

1. **Grey**: untextured volumes at real scale. Movement, camera and sight lines are settled here (skill `level-design`).
2. **Light**: one key light with shadows, one fill, one accent on the goal. Still grey: if the path does not read now, textures will not save it.
3. **Models**: replace volumes, nearest to the player first (skill `assets-3d`).
4. **Atmosphere**: fog for depth, sky, colour grade, then particles. Bloom last and low.
5. **Cost**: measure, then fix the largest number only.

Take a capture at the end of each step and keep the previous one next to it.

## Reading a capture

- Squint: the player, the threat and the exit stand out by brightness, not only by colour.
- Three depths are visible: foreground, play area, background.
- Nothing floats, nothing sinks, shadows touch the feet.
- Scale is right next to a 1.8 m human.
- The interface stays legible over the brightest and the darkest view.

## Camera

Third person: collide with walls, keep the character off centre, smooth position more than rotation. First person: 75–90° horizontal field of view with a setting. Shake and motion blur can be turned off.

## Cost, from the usual cause to the rare one

Too many shadow lights → too many materials → repeated objects not instanced (`MultiMesh` in Godot, GPU instancing or the SRP Batcher in Unity, `InstancedStaticMesh` or Nanite in Unreal) → large transparent areas → triangles. Static light is baked. Test on the weakest target machine; the development PC proves nothing. The numbers are a guard against drift, not a frame rate: measure that with the engine's profiler.

In Unity, lighting recipes live in the official `light-scene` skill.
