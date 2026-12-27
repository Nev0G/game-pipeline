"""Actions lancées par blender_run.py à l'intérieur de Blender : sheet (planche de contrôle) et convert."""
import math
import os
import sys
import tempfile

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kit3d


def load(path):
    """Ouvre un modèle et rend ses maillages."""
    kind = os.path.splitext(path)[1].lower()
    if kind == ".blend":
        bpy.ops.wm.open_mainfile(filepath=path)
    else:
        kit3d.reset()
        if kind in (".glb", ".gltf"):
            bpy.ops.import_scene.gltf(filepath=path)
        elif kind == ".fbx":
            bpy.ops.import_scene.fbx(filepath=path)
        elif kind == ".obj":
            bpy.ops.wm.obj_import(filepath=path)
        else:
            sys.exit(f"Format inconnu : {path}")
    # L'import glTF ajoute une petite sphère invisible pour dessiner les os : ce n'est pas le modèle.
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH" and o.visible_get()]
    if not meshes:
        sys.exit(f"Aucun maillage dans {path}")
    return meshes


def bounds(meshes):
    graph = bpy.context.evaluated_depsgraph_get()
    points = [o.matrix_world @ Vector(c) for o in meshes for c in o.evaluated_get(graph).bound_box]
    return [Vector([f(p[i] for p in points) for i in range(3)]) for f in (min, max)]


def light(name, power, position, target, size):
    data = bpy.data.lights.new(name, "AREA")
    data.energy, data.size = power, size
    obj = bpy.data.objects.new(name, data)
    obj.location = position
    obj.rotation_euler = (target - position).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.collection.objects.link(obj)


def wire(meshes):
    """Montre le maillage : un fil sombre sur une matière claire."""
    clay, ink = kit3d.material("clay", "c8c4bc", rough=0.9), kit3d.material("ink", "101010", rough=1)
    low, high = bounds(meshes)
    for obj in meshes:
        obj.data = obj.data.copy()
        obj.data.materials.clear()
        obj.data.materials.append(clay)
        obj.data.materials.append(ink)
        obj.data.polygons.foreach_set("material_index", [0] * len(obj.data.polygons))
        mod = obj.modifiers.new("wire", "WIREFRAME")
        mod.thickness, mod.use_replace, mod.material_offset = (high - low).length * 0.002 / max(obj.matrix_world.median_scale, 1e-6), False, 1


def sheet(source, target, size=512):
    """Quatre vues dans une image : trois quarts avant, trois quarts arrière, côté, maillage."""
    meshes = load(source)
    scene = bpy.context.scene
    for obj in list(scene.objects):
        if obj.type in ("CAMERA", "LIGHT"):
            bpy.data.objects.remove(obj)
    graph = bpy.context.evaluated_depsgraph_get()
    triangles = sum(sum(len(p.vertices) - 2 for p in o.evaluated_get(graph).data.polygons) for o in meshes)
    low, high = bounds(meshes)
    middle, reach = (low + high) / 2, max((high - low).length / 2, 1e-4)

    engines = scene.render.bl_rna.properties["engine"].enum_items.keys()
    scene.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in engines else "BLENDER_EEVEE"
    scene.render.resolution_x = scene.render.resolution_y = size
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "Standard"
    world = bpy.data.worlds.new("fond")
    scene.world = world
    world.use_nodes = True
    ground = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
    ground.inputs["Color"].default_value, ground.inputs["Strength"].default_value = (0.16, 0.17, 0.19, 1), 1.0
    # Puissance au carré de la taille : un bouton et une maison reçoivent la même lumière.
    for name, power, direction in (("key", 90, (-1.2, -1.6, 1.8)), ("fill", 30, (1.9, -0.9, 0.7)), ("rim", 80, (0.6, 1.9, 1.5))):
        light(name, power * reach ** 2, middle + Vector(direction) * reach * 1.6, middle, reach * 1.5)
    camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    scene.collection.objects.link(camera)
    scene.camera = camera
    camera.data.lens, camera.data.clip_start, camera.data.clip_end = 60, reach / 100, reach * 100
    distance = reach / math.sin(camera.data.angle / 2) * 1.05

    tiles = []
    with tempfile.TemporaryDirectory() as folder:
        for i, direction in enumerate(((-1, -1.5, 0.8), (1.2, 1.4, 0.6), (1, 0, 0.05), (-1, -1.5, 0.8))):
            if i == 3:
                wire(meshes)
            camera.location = middle + Vector(direction).normalized() * distance
            camera.rotation_euler = (middle - camera.location).to_track_quat("-Z", "Y").to_euler()
            scene.render.filepath = os.path.join(folder, f"{i}.png")
            bpy.ops.render.render(write_still=True)
            image = bpy.data.images.load(scene.render.filepath)
            tiles.append(np.array(image.pixels[:], dtype=np.float32).reshape(size, size, 4))
            bpy.data.images.remove(image)
    whole = np.vstack([np.hstack(tiles[2:]), np.hstack(tiles[:2])])  # Blender compte les lignes depuis le bas.
    out = bpy.data.images.new("planche", size * 2, size * 2)
    out.pixels = whole.ravel()
    out.filepath_raw, out.file_format = os.path.abspath(target), "PNG"
    os.makedirs(os.path.dirname(out.filepath_raw), exist_ok=True)
    out.save()
    extent = high - low
    print(f"Planche : {out.filepath_raw}\n  {triangles} triangles, {extent.x:.2f} x {extent.y:.2f} x {extent.z:.2f} m (largeur, profondeur, hauteur)")


def convert(source, target):
    load(source)
    roots = [o for o in bpy.context.scene.objects if o.parent is None and o.type in ("MESH", "ARMATURE", "EMPTY")]
    kit3d.save(roots, target)


if __name__ == "__main__":
    name, *arguments = sys.argv[sys.argv.index("--") + 1:]
    {"sheet": sheet, "convert": convert}[name](*arguments)
