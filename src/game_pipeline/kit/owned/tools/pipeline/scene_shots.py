#!/usr/bin/env python3
"""Une image par caméra de chaque scène, et ce qu'elle coûte face à la section [scenes] de pipeline.toml.

    python tools/pipeline/scene_shots.py                     scènes déclarées
    python tools/pipeline/scene_shots.py res://scenes/A.tscn une scène

Images dans .pipeline/shots/. Aucune fenêtre visible. Godot sous Windows (ou Linux avec xvfb-run) ; Unity et Unreal partout.
Chiffres : Godot compte ce qui est vraiment dessiné, ombres comprises ; Unity et Unreal comptent le contenu de la scène, avant regroupement.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as cfg
from guard import isolated_env

HERE = Path(__file__).resolve().parent
LIMITS = (("triangles", "triangles"), ("draw_calls", "appels d'affichage"), ("shadow_lights", "lumières avec ombres"), ("materials", "matières"))


def godot(config: dict, scenes: list[str], out: Path, report: Path, timeout: int) -> str:
    engine = cfg.engine_path("godot") or sys.exit("Godot introuvable : régler la variable GODOT sur son exécutable.")
    game = cfg.folder(config, "game", ".")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        log = Path(folder, "godot.log")
        options = json.dumps({"scenes": scenes, "out": out.as_posix(), "report": report.as_posix()})
        arguments = ["--path", str(game), "--audio-driver", "Dummy", "--resolution", "1280x720", "--fixed-fps", "60",
                     "--log-file", str(log), "--script", str(HERE / "godot/scene_shots.gd"), "--", options]
        env = isolated_env(folder)
        if sys.platform == "win32":
            # PowerShell reçoit le programme et ses arguments par des variables : aucun guillemet à protéger.
            env |= {"PIPELINE_EXE": engine, "PIPELINE_ARGS": subprocess.list2cmdline(arguments), "PIPELINE_SCRIPT": str(HERE / "hidden_desktop.ps1")}
            command = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command",
                       f"& $env:PIPELINE_SCRIPT -Exe $env:PIPELINE_EXE -CmdArgs $env:PIPELINE_ARGS -TimeoutMs {timeout * 1000}; exit $LASTEXITCODE"]
        elif shutil.which("xvfb-run"):
            command = ["xvfb-run", "-a", engine, *arguments]
        else:
            sys.exit("Captures Godot sans fenêtre : Windows, ou Linux avec xvfb-run.")
        subprocess.run(command, cwd=game, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, timeout=timeout + 30)
        return log.read_text(encoding="utf-8", errors="replace") if log.is_file() else ""


def unity(config: dict, scenes: list[str], out: Path, report: Path, timeout: int) -> str:
    import unity_run
    return unity_run.launch(config, ["-executeMethod", "GamePipeline.Commands.Shots", "-pipelineScenes", ";".join(scenes),
                                     "-pipelineOutput", str(out), "-pipelineReport", str(report)], timeout, graphics=True)[1]


def unreal(config: dict, scenes: list[str], out: Path, report: Path, timeout: int) -> str:
    import unreal_run
    env = {"PIPELINE_SCENES": ";".join(scenes), "PIPELINE_OUT": str(out), "PIPELINE_REPORT": str(report)}
    return unreal_run.run_editor(config, [f"-ExecutePythonScript={HERE / 'unreal/scene_shots.py'}"], timeout, graphics=True, extra_env=env)[1]


def main() -> int:
    parser = argparse.ArgumentParser(description="Images et coût des scènes")
    parser.add_argument("scenes", nargs="*")
    parser.add_argument("--timeout", type=int, default=0, help="secondes (180 pour Godot, 1800 pour Unity/Unreal)")
    options = parser.parse_args()
    config = cfg.load()
    budget = config.get("scenes", {})
    scenes = options.scenes or budget.get("files", [])
    if not scenes:
        print("Aucune scène : en nommer une, ou remplir [scenes] files dans pipeline.toml.")
        return 1
    engine = config.get("project", {}).get("engine")
    if engine not in ("godot", "unity", "unreal"):
        print("Captures de scènes : Godot, Unity et Unreal seulement.")
        return 1
    out = cfg.ROOT / ".pipeline/shots"
    out.mkdir(parents=True, exist_ok=True)
    report = out / "report.json"
    report.unlink(missing_ok=True)
    runner = {"godot": godot, "unity": unity, "unreal": unreal}[engine]
    log = runner(config, scenes, out, report, options.timeout or (180 if engine == "godot" else 1800))
    issues = [line.strip() for line in dict.fromkeys(log.splitlines()) if "SCRIPT ERROR" in line or "error CS" in line]
    if not report.is_file():
        print("\n".join(log.splitlines()[-25:]))
        print("[ÉCHEC] Le moteur n'a rendu aucun résultat.")
        return 1
    for shot in json.loads(report.read_text(encoding="utf-8-sig")):
        name = Path(shot["scene"]).stem + (f" / {shot['camera']}" if shot.get("camera") else "")
        if shot.get("error"):
            issues.append(f"{name} : {shot['error']}")
            continue
        print(f"  {name} : " + ", ".join(f"{shot[key]} {label}" for key, label in LIMITS if key in shot) + f"\n    {shot['image']}")
        issues += [f"{name} : {shot[key]} {label}, {budget[key]} au plus" for key, label in LIMITS if shot.get(key, 0) > budget.get(key, float("inf"))]
        issues += [f"{name} : {problem}" for problem in shot.get("problems", [])]
    for issue in issues:
        print(f"  PROBLÈME : {issue}")
    print(f"[ÉCHEC] {len(issues)} problème(s)" if issues else "[OK] Reste à regarder les images.")
    return 1 if issues else 0


if __name__ == "__main__":
    sys.exit(main())
