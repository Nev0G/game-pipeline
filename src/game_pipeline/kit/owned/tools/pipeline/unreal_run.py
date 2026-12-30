#!/usr/bin/env python3
"""Unreal Engine sans fenêtre ni son, avec sauvegardes isolées (-UserDir).

    python tools/pipeline/unreal_run.py test [--filter Project]        tests d'automatisation Unreal
    python tools/pipeline/unreal_run.py compile [--config Development] compile le module C++ (Build.bat)
    python tools/pipeline/unreal_run.py build Win64 <dossier>          package le jeu (demande ALLOW_EXPORT=1)
    python tools/pipeline/unreal_run.py python <script.py>             exécute un script Python dans l'éditeur

Passer par Build.bat / RunUAT.bat utilise le SDK .NET embarqué par Unreal, sans dépendre de celui du système.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as cfg


def uproject_path(game: Path) -> Path:
    found = sorted(game.glob("*.uproject"))
    if not found:
        sys.exit(f"Aucun fichier .uproject trouvé dans {game}.")
    return found[0]


def normalize_engine_root(candidate: Path) -> Path | None:
    """Accepte la racine UE_5.x, le dossier Engine/, ou directement un exécutable UnrealEditor*."""
    path = candidate.expanduser()
    if path.is_file():
        for parent in path.parents:
            if (parent / "Engine/Build/Build.version").is_file() or (parent / "Engine/Binaries").is_dir():
                return parent
        return None
    if (path / "Build/Build.version").is_file() and path.name.lower() == "engine":
        return path.parent
    if (path / "Engine").is_dir():
        return path
    return None


def registry_builds() -> dict[str, str]:
    if sys.platform != "win32":
        return {}
    try:
        import winreg
        builds: dict[str, str] = {}
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Epic Games\Unreal Engine\Builds") as key:
            index = 0
            while True:
                try:
                    name, value, _ = winreg.EnumValue(key, index)
                    builds[name] = str(value)
                    index += 1
                except OSError:
                    break
        return builds
    except OSError:
        return {}


def launcher_builds() -> dict[str, str]:
    path = Path("C:/ProgramData/Epic/UnrealEngineLauncher/LauncherInstalled.dat")
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except ValueError:
        return {}
    builds: dict[str, str] = {}
    for item in data.get("InstallationList", []):
        name, location = str(item.get("AppName", "")), str(item.get("InstallLocation", ""))
        if name.startswith("UE_") and location:
            builds[name[3:]] = location
    return builds


def engine_root(uproject: Path) -> Path:
    """Racine d'Unreal Engine : variable UNREAL, registre/Epic Launcher selon EngineAssociation, sinon emplacements usuels."""
    if env_val := os.environ.get("UNREAL"):
        if root := normalize_engine_root(Path(env_val)):
            return root
        # Permet aussi un faux exécutable en test (script .cmd / .sh hors arborescence Engine/).
        if Path(env_val).is_file():
            return Path(env_val)
        sys.exit(f"Variable UNREAL invalide : {env_val}")

    try:
        assoc = str(json.loads(uproject.read_text(encoding="utf-8-sig")).get("EngineAssociation", "")).strip()
    except ValueError:
        assoc = ""

    known = {**launcher_builds(), **registry_builds()}
    if assoc and assoc in known:
        if root := normalize_engine_root(Path(known[assoc])):
            return root

    candidates: list[Path] = []
    if sys.platform == "win32":
        bases = [Path(os.environ.get("ProgramFiles", "C:/Program Files"), "Epic Games"), Path.home() / "Epic Games"]
        for base in bases:
            if assoc:
                candidates.append(base / f"UE_{assoc}")
            elif base.is_dir():
                candidates.extend(sorted(base.glob("UE_*"), reverse=True))
    elif sys.platform == "darwin":
        base = Path("/Users/Shared/Epic Games")
        candidates.append(base / f"UE_{assoc}" if assoc else base)
    else:
        candidates.append(Path.home() / "UnrealEngine")

    for location in known.values():
        candidates.append(Path(location))
    for candidate in candidates:
        if root := normalize_engine_root(candidate):
            return root
    label = f"Unreal Engine {assoc}" if assoc else "Unreal Engine"
    sys.exit(f"{label} introuvable : l'installer, ou régler la variable UNREAL sur son dossier (ex. Z:/Unreal Engine/UE_5.9).")


def editor_cmd(root: Path) -> Path:
    if root.is_file():
        return root
    if sys.platform == "win32":
        rel = "Engine/Binaries/Win64/UnrealEditor-Cmd.exe"
    elif sys.platform == "darwin":
        rel = "Engine/Binaries/Mac/UnrealEditor-Cmd"
    else:
        rel = "Engine/Binaries/Linux/UnrealEditor-Cmd"
    exe = root / rel
    if not exe.is_file():
        sys.exit(f"Exécutable introuvable : {exe}")
    return exe


def batch_script(root: Path, name: str) -> Path:
    if root.is_file():
        return root
    ext = ".bat" if sys.platform == "win32" else ".sh"
    script = root / "Engine/Build/BatchFiles" / f"{name}{ext}"
    if not script.is_file():
        sys.exit(f"Script introuvable : {script}")
    return script


def errors(log: str) -> str:
    lines = list(dict.fromkeys(line.strip() for line in log.splitlines()
                               if re.search(r"Error:|error C\d+|Fatal error|Assertion failed|LogAutomationController: Error", line, re.I)))
    return "\n".join(f"  {line}" for line in lines[:20]) or "\n".join(log.splitlines()[-20:])


def run_editor(config: dict, arguments: list[str], timeout: int, graphics: bool = False, extra_env: dict[str, str] | None = None) -> tuple[int, str]:
    game = cfg.folder(config, "game", ".")
    uproject = uproject_path(game)
    exe = editor_cmd(engine_root(uproject))
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as user_dir:
        command = [str(exe), str(uproject), *([] if graphics else ["-NullRHI"]), "-NoSound", "-Unattended",
                   "-NoSplash", "-NoPause", f"-UserDir={user_dir}", *arguments]
        env = dict(os.environ, **(extra_env or {}))
        try:
            done = subprocess.run(command, cwd=game, env=env, stdin=subprocess.DEVNULL,
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout)
            return done.returncode, done.stdout.decode("utf-8", errors="replace")
        except subprocess.TimeoutExpired as error:
            print(f"Unreal n'a pas fini après {timeout} s.")
            return 124, (error.stdout or b"").decode("utf-8", errors="replace")


def test(config: dict, filt: str, timeout: int) -> int:
    report_dir = cfg.ROOT / ".pipeline/unreal-tests"
    report_dir.mkdir(parents=True, exist_ok=True)
    report_file = report_dir / "index.json"
    report_file.unlink(missing_ok=True)
    args = [f"-ExecCmds=Automation RunTests {filt}; Quit", "-TestExit=Automation Test Queue Empty",
            f"-ReportExportPath={report_dir}", "-Log"]
    code, log = run_editor(config, args, timeout)
    if not report_file.is_file():
        print(f"{errors(log)}\n[ÉCHEC] Aucun rapport de test (code {code}).")
        return 1
    data = json.loads(report_file.read_text(encoding="utf-8-sig"))
    failed = int(data.get("failed", 0))
    passed = int(data.get("passed", 0)) + int(data.get("succeededWithWarnings", 0))
    total = passed + failed
    for item in data.get("tests", []):
        if str(item.get("state", "")).lower() == "fail":
            name = item.get("fullTestPath") or item.get("testDisplayName") or "test"
            entries = [e.get("event", {}).get("message", "") for e in item.get("entries", [])
                       if str(e.get("event", {}).get("type", "")).lower() == "error"]
            detail = ("\n    " + "\n    ".join(entries[:12])) if entries else ""
            print(f"  ÉCHEC : {name}{detail}")
    print(f"{total} test(s), {failed} échec(s)")
    return 1 if failed or not total or code else 0


def compile_project(config: dict, platform: str, configuration: str, timeout: int) -> int:
    game = cfg.folder(config, "game", ".")
    uproject = uproject_path(game)
    targets = sorted((game / "Source").glob("*Editor.Target.cs")) if (game / "Source").is_dir() else []
    if not targets:
        print("Projet Blueprint sans cible C++ (*Editor.Target.cs) : rien à compiler.")
        return 0
    target = targets[0].name.removesuffix(".Target.cs")
    script = batch_script(engine_root(uproject), "Build")
    command = [str(script), target, platform, configuration, f"-Project={uproject}", "-WaitMutex", "-FromMsBuild"]
    try:
        done = subprocess.run(command, cwd=game, stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout)
    except subprocess.TimeoutExpired:
        print(f"Compilation Unreal toujours pas finie après {timeout} s.")
        return 124
    output = done.stdout.decode("utf-8", errors="replace")
    if done.returncode:
        print(f"{errors(output)}\n[ÉCHEC] Compilation {target} (code {done.returncode}).")
        return 1
    print(f"[OK] {target} ({platform} {configuration})")
    return 0


def build(config: dict, platform: str, output: Path, configuration: str, timeout: int) -> int:
    if os.environ.get("ALLOW_EXPORT") != "1":
        sys.exit("Export refusé : attendre la demande de l'utilisateur, puis ALLOW_EXPORT=1.")
    game = cfg.folder(config, "game", ".")
    uproject = uproject_path(game)
    output = output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    uat = batch_script(engine_root(uproject), "RunUAT")
    command = [str(uat), "BuildCookRun", f"-project={uproject}", "-noP4", f"-platform={platform}",
               f"-clientconfig={configuration}", "-cook", "-allmaps", "-build", "-stage", "-pak",
               "-archive", f"-archivedirectory={output}", "-unattended", "-utf8output"]
    try:
        done = subprocess.run(command, cwd=game, stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout)
    except subprocess.TimeoutExpired:
        print(f"Export Unreal toujours pas fini après {timeout} s.")
        return 124
    log = done.stdout.decode("utf-8", errors="replace")
    if done.returncode or not output.exists():
        print(f"{errors(log)}\n[ÉCHEC] Export {platform} (code {done.returncode}).")
        return 1
    print(f"[OK] {output}")
    return 0


def run_python(config: dict, script: Path, graphics: bool, timeout: int) -> int:
    code, log = run_editor(config, [f"-ExecutePythonScript={script.resolve()}"], timeout, graphics=graphics)
    if code:
        print(f"{errors(log)}\n[ÉCHEC] Script Python Unreal (code {code}).")
        return 1
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Unreal Engine sans fenêtre ni son, avec sauvegardes isolées")
    actions = parser.add_subparsers(dest="action", required=True, metavar="action")
    tests = actions.add_parser("test", help="lancer les tests d'automatisation")
    tests.add_argument("--filter", default="Project", help="filtre Unreal Automation (par défaut : Project)")
    comp = actions.add_parser("compile", help="compiler le module C++ Editor via Build.bat")
    comp.add_argument("--platform", default="Win64")
    comp.add_argument("--config", default="Development", choices=["DebugGame", "Development", "Shipping"])
    export = actions.add_parser("build", help="packager le jeu via RunUAT (demande ALLOW_EXPORT=1)")
    export.add_argument("platform", help="Win64, Linux, Mac, Android…")
    export.add_argument("output", type=Path, help="dossier de sortie de l'archive")
    export.add_argument("--config", default="Development", choices=["DebugGame", "Development", "Shipping"])
    py = actions.add_parser("python", help="exécuter un script Python dans UnrealEditor-Cmd")
    py.add_argument("script", type=Path)
    py.add_argument("--graphics", action="store_true")
    for action in (tests, comp, export, py):
        action.add_argument("--timeout", type=int, default=3600, help="secondes")
    options = parser.parse_args()
    config = cfg.load()
    if options.action == "test":
        return test(config, options.filter, options.timeout)
    if options.action == "compile":
        return compile_project(config, options.platform, options.config, options.timeout)
    if options.action == "build":
        return build(config, options.platform, options.output, options.config, options.timeout)
    return run_python(config, options.script, options.graphics, options.timeout)


if __name__ == "__main__":
    sys.exit(main())
