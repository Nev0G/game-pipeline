#!/usr/bin/env python3
"""Vérifications sans IA du projet, réglées dans pipeline.toml.

    python tools/pipeline/guard.py            règles, chiffres annoncés, brouillons, budgets 3D (quelques secondes au plus)
    python tools/pipeline/guard.py --tests    en plus, lance les tests du jeu, sans fenêtre, sans son,
                                              et sans toucher aux vraies sauvegardes
"""
from __future__ import annotations

import argparse
import os
import re
import shlex
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as cfg
import model_check
from pre_tool_guard import check as check_command

# Godot plante parfois en se fermant, une fois le travail fini : un seul nouvel essai, deux plantages font un échec.
CRASHES = (0xC0000005, -11)
SEND = re.compile(r"\b(?:smtplib|sendgrid|resend\.Emails|Send-MailMessage)\b", re.I)


def check_docs() -> tuple[list[str], list[str]]:
    issues, notes = [], []
    agents = cfg.ROOT / "AGENTS.md"
    if not agents.is_file():
        issues.append("AGENTS.md manque")
    elif (lines := len(agents.read_text(encoding="utf-8").splitlines())) > 60:
        issues.append(f"AGENTS.md : {lines} lignes (60 au plus) ; déplacer le détail dans .agents/skills/")
    for path in [agents, cfg.ROOT / "SPEC.md", cfg.ROOT / "pipeline.toml", *sorted((cfg.ROOT / "docs").glob("*.md"))]:
        if path.is_file() and (count := path.read_text(encoding="utf-8").count("À REMPLIR")):
            notes.append(f"{path.relative_to(cfg.ROOT).as_posix()} : {count} champ(s) « À REMPLIR »")
    return issues, notes


def check_counts(config: dict) -> tuple[list[str], list[str]]:
    """Compare chaque nombre annoncé dans la promo au contenu réel du jeu."""
    issues, notes = [], []
    for rule in config.get("counts", []):
        name = rule["name"]
        real = sum(1 for p in cfg.ROOT.glob(rule["glob"]) if p.is_file())
        notes.append(f"{name} : {real} dans le jeu")
        if real == 0:
            issues.append(f"{name} : aucun fichier pour « {rule['glob']} », motif à corriger")
            continue
        for relative in rule["files"]:
            path = cfg.ROOT / relative
            if not path.is_file():
                issues.append(f"{name} : {relative} est introuvable")
                continue
            for match in re.finditer(rule["pattern"], path.read_text(encoding="utf-8"), re.I):
                found = int(match.group(1))
                if found != real and found >= rule.get("ignore_below", 0):
                    issues.append(f"{relative} annonce « {match.group(0)} », le jeu en a {real}")
    return issues, notes


def check_outreach(config: dict) -> list[str]:
    outreach = cfg.folder(config, "outreach", "promo/outreach")
    return [f"{path.relative_to(cfg.ROOT).as_posix()} : code d'envoi détecté, les messages restent en brouillon"
            for path in outreach.rglob("*.py") if SEND.search(path.read_text(encoding="utf-8", errors="replace"))]


def isolated_env(folder: str) -> dict:
    """Le jeu écrit ses sauvegardes dans un dossier jetable."""
    env = dict(os.environ, PIPELINE_ISOLATED="1")
    if sys.platform == "win32":
        env["APPDATA"] = folder
    elif sys.platform == "darwin":
        env["HOME"] = folder
    else:
        env["XDG_DATA_HOME"] = folder
    return env


def run_test(test: dict, game: str) -> tuple[list[str], str]:
    """(problèmes, sortie du test)"""
    command, limit = test["run"], test.get("timeout", 300)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        values = {"game": game, "root": str(cfg.ROOT), "tmp": folder, "python": sys.executable}
        for engine in ("godot", "unity", "unreal"):
            if "{%s}" % engine in command:
                values[engine] = cfg.engine_path(engine)
                if not values[engine]:
                    return [f"{engine} introuvable, régler la variable {engine.upper()} sur son exécutable"], ""
        parts = shlex.split(command)  # Découpe avant de remplacer : les chemins gardent leurs « \ » et leurs espaces.
        for key, value in values.items():
            parts = [part.replace("{%s}" % key, value) for part in parts]
        if reason := check_command(subprocess.list2cmdline(parts)):
            return [reason], ""
        # unity_run.py et unreal_run.py protègent les sauvegardes à leur façon et ont besoin du vrai profil utilisateur.
        env = None if ("unity_run.py" in command or "unreal_run.py" in command) else isolated_env(folder)
        try:
            for _attempt in range(2):
                done = subprocess.run(parts, cwd=cfg.ROOT, env=env, stdin=subprocess.DEVNULL,
                                      stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=limit)
                if done.returncode not in CRASHES:
                    break
                print(f"  note : {test['name']} a planté (accès mémoire)", flush=True)
        except subprocess.TimeoutExpired as error:
            return [f"toujours pas fini après {limit} s"], (error.stdout or b"").decode("utf-8", errors="replace")
        except OSError as error:
            return [f"impossible à lancer ({error})"], ""
    output = done.stdout.decode("utf-8", errors="replace")
    problems = [f"code {done.returncode}"] if done.returncode else []
    # Godot peut finir avec le code 0 malgré une erreur de script : lire aussi la sortie.
    problems += [f"« {text} » dans la sortie" for text in test.get("fail_on", []) if text in output]
    if test.get("expect") and test["expect"] not in output:
        problems.append(f"« {test['expect']} » absent de la sortie")
    return problems, output


def run_tests(config: dict) -> list[str]:
    issues = []
    tests = config.get("tests", [])
    if not tests:
        return ["aucun test dans pipeline.toml ([[tests]])"]
    game = str(cfg.folder(config, "game", "."))
    # Unity et Unreal verrouillent le projet / le compilateur ; ailleurs, chaque test a son dossier et peut tourner en parallèle.
    serial = ("{unity}", "unity_run.py", "{unreal}", "unreal_run.py")
    workers = 1 if any(token in test["run"] for test in tests for token in serial) else min(4, max(1, (os.cpu_count() or 2) // 2))
    with ThreadPoolExecutor(workers) as pool:
        for test, (problems, output) in zip(tests, pool.map(lambda test: run_test(test, game), tests)):
            print(f"  [{'ÉCHEC' if problems else 'OK'}] {test['name']}", flush=True)
            if problems:
                issues.append(f"{test['name']} : {', '.join(problems)}")
                print("\n".join("      " + line for line in output.strip().splitlines()[-25:]))
    return issues


def main() -> int:
    parser = argparse.ArgumentParser(description="Vérifications sans IA du projet")
    parser.add_argument("--tests", action="store_true", help="lancer aussi les tests du jeu")
    options = parser.parse_args()
    config = cfg.load()
    print(f"=== {config.get('project', {}).get('name', cfg.ROOT.name)} ===")
    issues, notes = check_docs()
    for result in (check_counts(config), (check_outreach(config), []), model_check.check(config)):
        issues += result[0]
        notes += result[1]
    if options.tests:
        issues += run_tests(config)
    for note in notes:
        print(f"  note : {note}")
    for issue in issues:
        print(f"  PROBLÈME : {issue}")
    print(f"[ÉCHEC] {len(issues)} problème(s)" if issues else "[OK] Tout est en règle.")
    return 1 if issues else 0


if __name__ == "__main__":
    sys.exit(main())
