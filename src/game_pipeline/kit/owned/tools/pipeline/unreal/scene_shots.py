"""Exécuté dans UnrealEditor-Cmd par tools/pipeline/scene_shots.py.

Charge chaque map, compte le contenu (triangles, sections/appels, lumières avec ombres, matières),
et prend une image par caméra placée dans le niveau.
"""
import json
import os
import re
from pathlib import Path

import unreal


def safe_name(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", text).strip("_") or "shot"


def measure_level() -> tuple[int, int, int, int, list[str]]:
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()
    triangles, draw_calls, shadow_lights = 0, 0, 0
    materials: set[str] = set()
    problems: list[str] = []
    for actor in actors:
        for comp in actor.get_components_by_class(unreal.StaticMeshComponent):
            mesh = comp.get_editor_property("static_mesh")
            if mesh is None:
                problems.append(f"{actor.get_actor_label()} : StaticMesh manquant")
                continue
            try:
                num_sections = mesh.get_num_sections(0)
            except Exception:
                num_sections = 1
            draw_calls += max(1, num_sections)
            try:
                triangles += unreal.EditorStaticMeshLibrary.get_number_verts(mesh, 0) // 3
            except Exception:
                pass
            for mat in comp.get_materials():
                if mat is not None:
                    materials.add(mat.get_path_name())
        for light in actor.get_components_by_class(unreal.LightComponent):
            if light.get_editor_property("cast_shadows"):
                shadow_lights += 1
    return triangles, draw_calls, shadow_lights, len(materials), problems


def main() -> None:
    scenes = [s for s in os.environ.get("PIPELINE_SCENES", "").split(";") if s]
    out = Path(os.environ["PIPELINE_OUT"])
    report_path = Path(os.environ["PIPELINE_REPORT"])
    out.mkdir(parents=True, exist_ok=True)

    level_sub = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    actor_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    shots = []

    for scene in scenes:
        if not level_sub.load_level(scene):
            shots.append({"scene": scene, "camera": "", "error": "impossible de charger la map"})
            continue
        triangles, draw_calls, shadow_lights, materials, problems = measure_level()
        cameras = [a for a in actor_sub.get_all_level_actors() if isinstance(a, unreal.CameraActor)]
        if not cameras:
            shots.append({"scene": scene, "camera": "", "error": "aucune CameraActor dans la map"})
            continue
        for cam in cameras:
            label = cam.get_actor_label()
            image = out / f"{safe_name(Path(scene).stem)}_{safe_name(label)}.png"
            try:
                unreal.AutomationLibrary.take_high_res_screenshot(1280, 720, str(image), camera=cam)
            except Exception as err:
                shots.append({"scene": scene, "camera": label, "error": str(err)})
                continue
            shots.append({
                "scene": scene, "camera": label, "image": str(image), "error": "",
                "triangles": triangles, "draw_calls": draw_calls,
                "shadow_lights": shadow_lights, "materials": materials, "problems": problems,
            })

    report_path.write_text(json.dumps(shots, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
