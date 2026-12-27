#!/usr/bin/env python3
"""Blender sans fenêtre : modéliser par script, contrôler et convertir des modèles 3D.

    python tools/pipeline/blender_run.py script tools/models/lantern.py    lance un script (« import kit3d as k »)
    python tools/pipeline/blender_run.py sheet assets/models/lantern.glb   quatre vues dans .pipeline/sheets/
    python tools/pipeline/blender_run.py convert source.fbx cible.glb      glb, gltf, fbx, obj, blend vers glb ou fbx

Blender 4.2 ou plus récent : variable BLENDER sur son exécutable, sinon le PATH ou l'installation habituelle.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as cfg

HERE = Path(__file__).resolve().parent / "blender"


def run(script: Path, arguments: list[str], timeout: int) -> int:
    blender = cfg.blender_path() or sys.exit("Blender introuvable : régler la variable BLENDER sur son exécutable.")
    env = dict(os.environ, PYTHONPATH=str(HERE), PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    # --factory-startup : ni les réglages ni les extensions de l'utilisateur n'entrent en jeu.
    command = [blender, "--background", "--factory-startup", "--python-use-system-env", "--python-exit-code", "1",
               "--python", str(script), "--", *arguments]
    try:
        done = subprocess.run(command, cwd=cfg.ROOT, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, timeout=timeout)
    except subprocess.TimeoutExpired:
        print(f"Blender n'a pas fini après {timeout} s.")
        return 1
    lines = done.stdout.decode("utf-8", errors="replace").splitlines()
    noise = ("Blender ", "Blender quit", "Fra:", "Saved:", " Time:", "Time:", "INFO", "Read blend")
    shown = lines if done.returncode else [line for line in lines if line.strip() and not line.startswith(noise) and "| INFO:" not in line]
    print("\n".join(shown[-40:]))
    return done.returncode


def main() -> int:
    parser = argparse.ArgumentParser(description="Blender sans fenêtre")
    actions = parser.add_subparsers(dest="action", required=True, metavar="action")
    script = actions.add_parser("script", help="lancer un script Python dans Blender")
    script.add_argument("file", type=Path)
    script.add_argument("arguments", nargs="*")
    sheet = actions.add_parser("sheet", help="planche de contrôle d'un ou plusieurs modèles")
    sheet.add_argument("models", type=Path, nargs="+")
    sheet.add_argument("--out", type=Path, default=cfg.ROOT / ".pipeline/sheets")
    convert = actions.add_parser("convert", help="changer de format")
    convert.add_argument("source", type=Path)
    convert.add_argument("target", type=Path)
    for action in (script, sheet, convert):
        action.add_argument("--timeout", type=int, default=300, help="secondes")
    options = parser.parse_args()

    needed = {"script": lambda: [options.file], "sheet": lambda: options.models, "convert": lambda: [options.source]}[options.action]()
    if missing := [str(path) for path in needed if not path.is_file()]:
        print(f"Introuvable : {', '.join(missing)}")
        return 1
    if options.action == "script":
        return run(options.file.resolve(), options.arguments, options.timeout)
    if options.action == "convert":
        return run(HERE / "actions.py", ["convert", str(options.source.resolve()), str(options.target.resolve())], options.timeout)
    codes = [run(HERE / "actions.py", ["sheet", str(model.resolve()), str((options.out / f"{model.stem}.png").resolve())], options.timeout)
             for model in options.models]
    return max(codes)


if __name__ == "__main__":
    sys.exit(main())
