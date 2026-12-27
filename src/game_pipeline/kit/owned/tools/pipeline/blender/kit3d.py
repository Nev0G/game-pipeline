"""Modélisation 3D en Python, dans Blender sans fenêtre : des pièces simples, biseautées, assemblées puis exportées.
Unités : mètres. Z vers le haut, l'avant du modèle regarde vers -Y ; l'export glTF convertit pour le moteur.

    import kit3d as k
    k.reset()
    brass = k.material("brass", "b0742a", metal=1, rough=0.35)
    glass = k.material("glow", "ffb03a", glow=3)
    parts = [k.cylinder("base", 0.12, 0.05, mat=brass, bevel=0.01),
             k.lathe("bulb", [(0, 0.05), (0.08, 0.08), (0.1, 0.18), (0.05, 0.28), (0, 0.3)], mat=glass)]
    k.save(k.join("Lantern", parts), "assets/models/lantern.glb")

Lancer : python tools/pipeline/blender_run.py script <fichier.py>
"""
import math
import os

import bmesh
import bpy
from mathutils import Matrix, Vector


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def linear(color):
    """'b0742a' ou (r, g, b) de 0 à 1, en sRVB comme dans un logiciel de dessin."""
    if isinstance(color, str):
        color = [int(color.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in color]


def material(name, color, metal=0.0, rough=0.6, glow=0.0, alpha=1.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    shader = next(node for node in mat.node_tree.nodes if node.type == "BSDF_PRINCIPLED")
    rgba = (*linear(color), 1.0)
    shader.inputs["Base Color"].default_value = rgba
    shader.inputs["Metallic"].default_value = metal
    shader.inputs["Roughness"].default_value = rough
    shader.inputs["Alpha"].default_value = alpha
    if glow:
        shader.inputs["Emission Color"].default_value = rgba
        shader.inputs["Emission Strength"].default_value = glow
    if alpha < 1:
        mat.surface_render_method = "BLENDED"
    mat.diffuse_color = rgba
    return mat


def _object(name, bm, mat, at, turn, bevel, smooth):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    if mat:
        mesh.materials.append(mat)
    obj.matrix_world = Matrix.Translation(at) @ Matrix.LocRotScale(None, _euler(turn), None)
    if bevel:  # Aucun objet réel n'a d'arête parfaite : le biseau accroche la lumière.
        mod = obj.modifiers.new("bevel", "BEVEL")
        mod.width, mod.segments, mod.limit_method, mod.angle_limit = bevel, 2, "ANGLE", math.radians(40)
        mod.harden_normals = False
    apply(obj)
    obj.data.shade_smooth()
    obj.data.set_sharp_from_angle(angle=math.radians(smooth))
    return obj


def _euler(degrees):
    from mathutils import Euler
    return Euler([math.radians(a) for a in degrees])


def apply(obj):
    """Fige les modificateurs dans le maillage."""
    graph = bpy.context.evaluated_depsgraph_get()
    mesh = bpy.data.meshes.new_from_object(obj.evaluated_get(graph))
    obj.modifiers.clear()
    old, obj.data = obj.data, mesh
    bpy.data.meshes.remove(old)
    return obj


# Chaque forme est posée sur son point « at » : le centre de sa base.
def box(name, size, at=(0, 0, 0), turn=(0, 0, 0), mat=None, bevel=0.0, smooth=35, taper=1.0):
    """size : (largeur, profondeur, hauteur). taper : taille du dessus par rapport à la base."""
    x, y, z = size
    bm = bmesh.new()
    low = [bm.verts.new((sx * x / 2, sy * y / 2, 0)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    top = [bm.verts.new((v.co.x * taper, v.co.y * taper, z)) for v in low]
    bm.faces.new(low[::-1])
    bm.faces.new(top)
    for i in range(4):
        bm.faces.new((low[i], low[(i + 1) % 4], top[(i + 1) % 4], top[i]))
    return _object(name, bm, mat, at, turn, bevel, smooth)


def cylinder(name, radius, height, at=(0, 0, 0), turn=(0, 0, 0), mat=None, bevel=0.0, sides=20, top=None, smooth=35):
    """top : rayon du dessus ; 0 donne un cône."""
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=sides, radius1=radius, radius2=radius if top is None else top, depth=height)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.translate(bm, verts=bm.verts, vec=(0, 0, height / 2))
    return _object(name, bm, mat, at, turn, bevel, smooth)


def sphere(name, radius, at=(0, 0, 0), mat=None, detail=2, squash=(1, 1, 1), smooth=60):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=detail, radius=radius)
    bmesh.ops.scale(bm, verts=bm.verts, vec=squash)
    bmesh.ops.translate(bm, verts=bm.verts, vec=(0, 0, radius * squash[2]))
    return _object(name, bm, mat, at, (0, 0, 0), 0, smooth)


def lathe(name, profile, at=(0, 0, 0), turn=(0, 0, 0), mat=None, sides=20, smooth=40):
    """Profil [(rayon, hauteur), …] tourné autour de l'axe : vase, lampe, pied de table."""
    bm = bmesh.new()
    verts = [bm.verts.new((r, 0, z)) for r, z in profile]
    edges = [bm.edges.new(pair) for pair in zip(verts, verts[1:])]
    bmesh.ops.spin(bm, geom=verts + edges, axis=(0, 0, 1), cent=(0, 0, 0), angle=math.tau, steps=sides, use_merge=True)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    return _object(name, bm, mat, at, turn, 0, smooth)


def tube(name, points, radius, mat=None, sides=8, smooth=60):
    """Câble, tuyau ou branche passant par des points."""
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions, curve.bevel_depth, curve.bevel_resolution, curve.use_fill_caps = "3D", radius, max(0, sides // 4 - 1), True
    line = curve.splines.new("POLY")
    line.points.add(len(points) - 1)
    for point, target in zip(line.points, points):
        point.co = (*target, 1)
    holder = bpy.data.objects.new(name, curve)
    bpy.context.scene.collection.objects.link(holder)
    bm = bmesh.new()
    bm.from_mesh(bpy.data.meshes.new_from_object(holder.evaluated_get(bpy.context.evaluated_depsgraph_get())))
    bpy.data.objects.remove(holder)
    return _object(name, bm, mat, (0, 0, 0), (0, 0, 0), 0, smooth)


def ring(count, make):
    """Répète une pièce autour de l'axe : make(i, angle en degrés, cosinus, sinus) rend un objet."""
    return [make(i, 360 * i / count, math.cos(math.tau * i / count), math.sin(math.tau * i / count)) for i in range(count)]


def join(name, objects, pivot="base"):
    """Un seul objet, échelle et rotation figées. pivot : « base » (posé au sol), « center » ou un point (x, y, z)."""
    bm = bmesh.new()
    materials = []
    for obj in objects:
        slots = []
        for mat in obj.data.materials or [None]:
            if mat not in materials:
                materials.append(mat)
            slots.append(materials.index(mat))
        part = obj.data.copy()
        part.transform(obj.matrix_world)
        start = len(bm.faces)
        bm.from_mesh(part)
        bm.faces.ensure_lookup_table()
        for face in bm.faces[start:]:
            face.material_index = slots[min(face.material_index, len(slots) - 1)]
        bpy.data.meshes.remove(part)
        bpy.data.objects.remove(obj)
    corners = [v.co for v in bm.verts]
    low = Vector([min(c[i] for c in corners) for i in range(3)])
    high = Vector([max(c[i] for c in corners) for i in range(3)])
    middle = (low + high) / 2
    origin = Vector((middle.x, middle.y, low.z)) if pivot == "base" else middle if pivot == "center" else Vector(pivot)
    bmesh.ops.translate(bm, verts=bm.verts, vec=-origin)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    for mat in materials:
        if mat:
            mesh.materials.append(mat)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def unwrap(obj):
    """Dépliage UV automatique, nécessaire avant de poser une texture ou de cuire la lumière."""
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.02)
    bpy.ops.object.mode_set(mode="OBJECT")
    return obj


def save(objects, path):
    """Exporte vers .glb (conseillé) ou .fbx, et rend le chemin complet."""
    path = os.path.abspath(path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects if isinstance(objects, (list, tuple)) else [objects]:
        obj.select_set(True)
        for child in obj.children_recursive:
            child.select_set(True)
    if path.lower().endswith(".fbx"):
        bpy.ops.export_scene.fbx(filepath=path, use_selection=True, apply_scale_options="FBX_SCALE_ALL", bake_space_transform=True,
                                 path_mode="COPY", embed_textures=True, add_leaf_bones=False)
    else:
        bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_apply=True, export_animations=True)
    print(f"Modèle enregistré : {path}")
    return path
