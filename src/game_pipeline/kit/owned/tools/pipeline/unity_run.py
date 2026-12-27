#!/usr/bin/env python3
"""Unity sans fenêtre, dans une copie du projet (.pipeline/unity).

    python tools/pipeline/unity_run.py test EditMode          tests des règles
    python tools/pipeline/unity_run.py test PlayMode          tests en jeu, dont le singe du pipeline
    python tools/pipeline/unity_run.py build WebGL <dossier>  export (demande ALLOW_EXPORT=1)

La copie a trois avantages : le projet peut rester ouvert dans l'éditeur, les tests n'écrivent pas dans les vraies
sauvegardes (le jeu y porte un autre nom), et le singe comme les outils d'export n'entrent jamais dans vos Assets.
Le premier lancement importe tout le projet : il est long. Les suivants ne reprennent que ce qui a changé.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ElementTree
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as cfg

HERE = Path(__file__).resolve().parent / "unity"
INJECTED = "Assets/GamePipeline"
PARTS = ("Assets", "Packages", "ProjectSettings")


def editor_path(game: Path) -> str:
    """L'éditeur de la version du projet : variable UNITY, sinon l'emplacement habituel d'Unity Hub."""
    if os.environ.get("UNITY"):
        return os.environ["UNITY"]
    file = game / "ProjectSettings/ProjectVersion.txt"
    match = re.search(r"m_EditorVersion: (\S+)", file.read_text(encoding="utf-8")) if file.is_file() else None
    if not match:
        sys.exit(f"{game} n'est pas un projet Unity.")
    version = match.group(1)
    if sys.platform == "win32":
        folders, tail = [Path(os.environ.get("ProgramFiles", "C:/Program Files"), "Unity/Hub/Editor")], "Editor/Unity.exe"
        choice = Path(os.environ.get("APPDATA", ""), "UnityHub/secondaryInstallPath.json")
        if choice.is_file() and (other := json.loads(choice.read_text(encoding="utf-8") or '""')):
            folders.append(Path(other))
    elif sys.platform == "darwin":
        folders, tail = [Path("/Applications/Unity/Hub/Editor")], "Unity.app/Contents/MacOS/Unity"
    else:
        folders, tail = [Path.home() / "Unity/Hub/Editor"], "Editor/Unity"
    for folder in folders:
        if (folder / version / tail).is_file():
            return str(folder / version / tail)
    sys.exit(f"Unity {version} introuvable : l'installer, ou régler la variable UNITY sur son exécutable.")


def mirror(source: Path, target: Path) -> None:
    """Copie ce qui a changé, retire ce qui a disparu."""
    wanted = set()
    for path in source.rglob("*"):
        relative = path.relative_to(source)
        wanted.add(relative)
        copy = target / relative
        if path.is_dir():
            copy.mkdir(parents=True, exist_ok=True)
            continue
        old, new = (copy.stat() if copy.is_file() else None), path.stat()
        if old is None or old.st_size != new.st_size or int(old.st_mtime) != int(new.st_mtime):
            copy.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, copy)
    for path in sorted(target.rglob("*"), reverse=True) if target.is_dir() else []:
        relative = path.relative_to(target)
        # Un .meta fabriqué par Unity reste tant que son fichier existe : l'effacer changerait les références.
        if relative in wanted or (path.suffix == ".meta" and relative.with_suffix("") in wanted):
            continue
        path.rmdir() if path.is_dir() and not any(path.iterdir()) else path.unlink() if path.is_file() else None


def prepare(game: Path, copy: Path, testing: bool) -> None:
    kept = {}
    for part in PARTS:
        if part == "Assets" and (copy / INJECTED).is_dir():
            # Mis de côté le temps de la copie, pour garder les .meta déjà fabriqués.
            kept[INJECTED] = copy / "PipelineKept"
            shutil.rmtree(kept[INJECTED], ignore_errors=True)
            (copy / INJECTED).rename(kept[INJECTED])
            (copy / (INJECTED + ".meta")).unlink(missing_ok=True)
        mirror(game / part, copy / part)
    if kept:
        kept[INJECTED].rename(copy / INJECTED)
    mirror(HERE, copy / INJECTED)

    manifest = copy / "Packages/manifest.json"
    packages = json.loads(manifest.read_text(encoding="utf-8-sig"))
    wanted = packages.setdefault("dependencies", {})
    wanted.setdefault("com.unity.test-framework", "1.4.5")  # Unity prend la version livrée avec l'éditeur si elle est plus récente.
    for name, value in wanted.items():
        if value.startswith("file:") and not Path(value[5:]).is_absolute():
            wanted[name] = "file:" + (game / "Packages" / value[5:]).resolve().as_posix()
    manifest.write_text(json.dumps(packages, indent=2), encoding="utf-8")

    if testing:  # Un autre nom de produit donne un autre dossier de sauvegarde et d'autres PlayerPrefs.
        settings = copy / "ProjectSettings/ProjectSettings.asset"
        text, count = re.subn(r"(?m)^(\s*productName: ).*$", r"\1Pipeline Tests", settings.read_text(encoding="utf-8"), count=1)
        if not count:
            sys.exit("productName introuvable dans ProjectSettings.asset (format texte attendu) : les sauvegardes ne seraient pas à l'abri.")
        settings.write_text(text, encoding="utf-8", newline="\n")


def launch(config: dict, arguments: list[str], timeout: int, graphics: bool = False, testing: bool = True) -> tuple[int, str]:
    """(code de sortie, journal)"""
    game = cfg.folder(config, "game", ".")
    editor = editor_path(game)
    copy = cfg.ROOT / ".pipeline/unity"
    copy.mkdir(parents=True, exist_ok=True)
    prepare(game, copy, testing)
    log = copy / "pipeline.log"
    log.unlink(missing_ok=True)
    command = [editor, "-batchmode", *([] if graphics else ["-nographics"]), "-projectPath", str(copy), "-logFile", str(log), *arguments]
    try:
        code = subprocess.run(command, cwd=copy, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=timeout).returncode
    except subprocess.TimeoutExpired:
        print(f"Unity n'a pas fini après {timeout} s.")
        code = 124
    text = log.read_text(encoding="utf-8", errors="replace") if log.is_file() else ""
    if "No valid Unity Editor license found" in text:
        sys.exit("Aucune licence Unity active : l'activer dans Unity Hub (Licences), puis relancer.")
    return code, text


def errors(log: str) -> str:
    lines = list(dict.fromkeys(line.strip() for line in log.splitlines() if re.search(r"error CS\d+|Exception:|^Error|Scripts have compiler errors", line)))
    return "\n".join(f"  {line}" for line in lines[:20]) or "\n".join(log.splitlines()[-20:])


def test(config: dict, mode: str, timeout: int) -> int:
    results = cfg.ROOT / f".pipeline/unity-{mode}.xml"
    results.unlink(missing_ok=True)
    code, log = launch(config, ["-runTests", "-testPlatform", mode, "-testResults", str(results)], timeout)  # Surtout pas -quit : les tests seraient coupés.
    if not results.is_file():
        print(f"{errors(log)}\n[ÉCHEC] Aucun résultat de test (code {code}).")
        return 1
    run = ElementTree.parse(results).getroot()
    for case in run.iter("test-case"):
        if case.get("result") == "Failed":
            message = (case.findtext("failure/message") or "").strip()
            print(f"  ÉCHEC : {case.get('fullname')}\n    " + "\n    ".join(message.splitlines()[:12]))
    total, failed = int(run.get("total", 0)), int(run.get("failed", 0))
    print(f"{total} test(s), {failed} échec(s)")
    return 1 if failed or not total or code else 0


def build(config: dict, target: str, output: Path, timeout: int, define: str = "") -> int:
    if os.environ.get("ALLOW_EXPORT") != "1":
        sys.exit("Export refusé : attendre la demande de l'utilisateur, puis ALLOW_EXPORT=1.")
    output = output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    code, log = launch(config, ["-buildTarget", target, "-executeMethod", "GamePipeline.Commands.Build", "-pipelineTarget", target,
                                "-pipelineOutput", str(output), *(["-pipelineDefine", define] if define else [])], timeout, testing=False)
    if code or not output.exists():
        print(f"{errors(log)}\n[ÉCHEC] Export {target} (code {code}).")
        return 1
    print(f"[OK] {output}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Unity sans fenêtre, dans une copie du projet")
    actions = parser.add_subparsers(dest="action", required=True, metavar="action")
    tests = actions.add_parser("test")
    tests.add_argument("mode", choices=["EditMode", "PlayMode"])
    export = actions.add_parser("build")
    export.add_argument("target", help="WebGL, StandaloneWindows64, StandaloneOSX, StandaloneLinux64, Android…")
    export.add_argument("output", type=Path, help="dossier (WebGL) ou fichier du jeu")
    export.add_argument("--define", default="", help="symbole de compilation, par exemple DEMO")
    for action in (tests, export):
        action.add_argument("--timeout", type=int, default=3600, help="secondes")
    options = parser.parse_args()
    config = cfg.load()
    if options.action == "test":
        return test(config, options.mode, options.timeout)
    return build(config, options.target, options.output, options.timeout, options.define)


if __name__ == "__main__":
    sys.exit(main())
