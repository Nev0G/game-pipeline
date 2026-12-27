#!/usr/bin/env python3
"""Mesure les modèles 3D .glb et .gltf face aux budgets de pipeline.toml ([[models3d]]). guard.py le lance aussi.

    python tools/pipeline/model_check.py                       tous les modèles déclarés
    python tools/pipeline/model_check.py assets/models/a.glb   un modèle, avec le budget de son dossier s'il en a un
"""
from __future__ import annotations

import argparse
import base64
import json
import re
import struct
import sys
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as cfg

IDENTITY = (1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1)  # Matrices rangées par colonnes, comme dans glTF.


def read(path: Path) -> tuple[dict, bytes]:
    data = path.read_bytes()
    if data[:4] != b"glTF":
        return json.loads(data), b""
    length = struct.unpack_from("<I", data, 8)[0]
    if length != len(data):
        raise ValueError("fichier tronqué")
    size = struct.unpack_from("<I", data, 12)[0]
    document = json.loads(data[20:20 + size])
    return document, data[28 + size:] if len(data) > 28 + size else b""


def multiply(a: tuple, b: tuple) -> tuple:
    return tuple(sum(a[k * 4 + row] * b[col * 4 + k] for k in range(4)) for col in range(4) for row in range(4))


def local(node: dict) -> tuple:
    if "matrix" in node:
        return tuple(node["matrix"])
    x, y, z, w = node.get("rotation", (0, 0, 0, 1))
    sx, sy, sz = node.get("scale", (1, 1, 1))
    tx, ty, tz = node.get("translation", (0, 0, 0))
    return ((1 - 2 * (y * y + z * z)) * sx, 2 * (x * y + z * w) * sx, 2 * (x * z - y * w) * sx, 0,
            2 * (x * y - z * w) * sy, (1 - 2 * (x * x + z * z)) * sy, 2 * (y * z + x * w) * sy, 0,
            2 * (x * z + y * w) * sz, 2 * (y * z - x * w) * sz, (1 - 2 * (x * x + y * y)) * sz, 0, tx, ty, tz, 1)


def image_size(data: bytes) -> tuple[int, int] | None:
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return struct.unpack(">II", data[16:24])
    if data[:2] == b"\xff\xd8":
        at = 2
        while at + 9 < len(data):
            if data[at] != 0xFF:
                return None
            if data[at + 1] in (0xC0, 0xC1, 0xC2):
                height, width = struct.unpack(">HH", data[at + 5:at + 9])
                return width, height
            at += 2 + struct.unpack(">H", data[at + 2:at + 4])[0]
    if data[:12] == b"\xabKTX 20\xbb\r\n\x1a\n":
        return struct.unpack_from("<II", data, 20)
    return None


def measure(path: Path) -> dict:
    document, binary = read(path)
    accessors, meshes, nodes = document.get("accessors", []), document.get("meshes", []), document.get("nodes", [])
    result = {"triangles": 0, "surfaces": 0, "materials": len(document.get("materials", [])), "texture": 0, "bones": 0,
              "animations": [a.get("name", "sans nom") for a in document.get("animations", [])], "problems": []}
    problems = result["problems"]
    low, high = [float("inf")] * 3, [float("-inf")] * 3

    def visit(index: int, parent: tuple) -> None:
        node = nodes[index]
        world = multiply(parent, local(node))
        for child in node.get("children", []):
            visit(child, world)
        if "mesh" not in node:
            return
        mesh = meshes[node["mesh"]]
        name = node.get("name") or mesh.get("name") or f"maillage {node['mesh']}"
        axes = [sum(world[c * 4 + r] ** 2 for r in range(3)) ** 0.5 for c in range(3)]
        if "skin" not in node and max(axes) > 1.01 * min(axes):
            problems.append(f"{name} : échelle inégale non figée ({', '.join(f'{a:.2f}' for a in axes)})")
        for part in mesh["primitives"]:
            result["surfaces"] += 1
            position = accessors[part["attributes"]["POSITION"]]
            count = accessors[part["indices"]]["count"] if "indices" in part else position["count"]
            result["triangles"] += {4: count // 3, 5: max(0, count - 2), 6: max(0, count - 2)}.get(part.get("mode", 4), 0)
            if "NORMAL" not in part["attributes"]:
                problems.append(f"{name} : pas de normales")
            if "material" not in part:
                problems.append(f"{name} : une partie n'a pas de matière")
            elif "TEXCOORD_0" not in part["attributes"] and re.search(r'"index"', json.dumps(document["materials"][part["material"]])):
                problems.append(f"{name} : texture posée sans dépliage UV")
            for corner in range(8):
                point = [position["max" if corner >> i & 1 else "min"][i] for i in range(3)]
                for row in range(3):
                    value = sum(world[c * 4 + row] * point[c] for c in range(3)) + world[12 + row]
                    low[row], high[row] = min(low[row], value), max(high[row], value)

    scenes = document.get("scenes", [])
    if scenes:
        for index in scenes[document.get("scene", 0)].get("nodes", []):
            visit(index, IDENTITY)
    if not result["surfaces"]:
        problems.append("aucun maillage")
        low, high = [0.0] * 3, [0.0] * 3
    result["size"] = [h - l for l, h in zip(low, high)]
    result["base"] = low[1]
    result["bones"] = max((len(skin["joints"]) for skin in document.get("skins", [])), default=0)
    for number, image in enumerate(document.get("images", [])):
        name = image.get("name") or image.get("uri", "")[:40] or f"image {number}"
        if "bufferView" in image:
            view = document["bufferViews"][image["bufferView"]]
            data = binary[view.get("byteOffset", 0):view.get("byteOffset", 0) + view["byteLength"]]
        elif image.get("uri", "").startswith("data:"):
            data = base64.b64decode(image["uri"].split(",", 1)[1])
        else:
            file = path.parent / urllib.parse.unquote(image.get("uri", ""))
            if not file.is_file():
                problems.append(f"texture introuvable : {image.get('uri')}")
                continue
            data = file.read_bytes()
        size = image_size(data)
        if size is None:
            problems.append(f"{name} : taille de texture illisible")
        else:
            result["texture"] = max(result["texture"], *size)
    return result


def judge(model: dict, budget: dict) -> list[str]:
    issues = list(model["problems"])
    for key, label in (("triangles", "triangles"), ("surfaces", "surfaces (appels d'affichage)"), ("materials", "matières"),
                       ("texture", "pixels de texture"), ("bones", "os")):
        if key in budget and model[key] > budget[key]:
            issues.append(f"{model[key]} {label}, {budget[key]} au plus")
    longest = max(model["size"])
    if longest < budget.get("min_size", 0) or longest > budget.get("max_size", float("inf")):
        issues.append(f"{longest:.2f} m de long, attendu de {budget.get('min_size', 0)} à {budget.get('max_size', 'l’infini')} m : unité ou échelle à revoir")
    if budget.get("pivot") == "base" and abs(model["base"]) > max(0.01, model["size"][1] * 0.02):
        issues.append(f"origine à {-model['base']:.2f} m du sol, attendue à la base")
    for name in budget.get("animations", []):
        if name not in model["animations"]:
            issues.append(f"animation « {name} » absente (présentes : {', '.join(model['animations']) or 'aucune'})")
    return issues


def check(config: dict, only: list[Path] | None = None) -> tuple[list[str], list[str]]:
    """(problèmes, résumé de chaque modèle)"""
    issues, notes, seen = [], [], set()
    jobs = []
    for budget in config.get("models3d", []):
        files = sorted(p for p in cfg.ROOT.glob(budget["glob"]) if p.is_file())
        if not files and only is None:
            notes.append(f"modèles : rien pour « {budget['glob']} »")
        jobs += [(path, budget) for path in files]
    if only is not None:
        budgets = {path.resolve(): budget for path, budget in jobs}
        jobs = [(path, budgets.get(path.resolve(), {})) for path in only]
    for path, budget in jobs:
        if path in seen:
            continue
        seen.add(path)
        name = path.relative_to(cfg.ROOT).as_posix() if path.is_relative_to(cfg.ROOT) else str(path)
        try:
            model = measure(path)
        except (OSError, ValueError, KeyError, IndexError, struct.error) as error:
            issues.append(f"{name} : illisible ({type(error).__name__} : {error})")
            continue
        issues += [f"{name} : {issue}" for issue in judge(model, budget)]
        notes.append(f"{name} : {model['triangles']} triangles, {model['surfaces']} surface(s), {model['materials']} matière(s), "
                     f"texture {model['texture'] or 'aucune'}, {' x '.join(f'{s:.2f}' for s in model['size'])} m"
                     + (f", {model['bones']} os" if model["bones"] else "")
                     + (f", animations : {', '.join(model['animations'])}" if model["animations"] else ""))
    return issues, notes


def main() -> int:
    parser = argparse.ArgumentParser(description="Budgets des modèles 3D")
    parser.add_argument("files", type=Path, nargs="*")
    options = parser.parse_args()
    issues, notes = check(cfg.load(), [path.absolute() for path in options.files] or None)
    for note in notes:
        print(f"  {note}")
    for issue in issues:
        print(f"  PROBLÈME : {issue}")
    print(f"[ÉCHEC] {len(issues)} problème(s)" if issues else f"[OK] {len(notes)} modèle(s)")
    return 1 if issues else 0


if __name__ == "__main__":
    sys.exit(main())
