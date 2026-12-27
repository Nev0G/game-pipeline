"""Installe et met à jour le pipeline dans un projet de jeu.

Deux sortes de fichiers :
- ceux du pipeline (skills, outils) : « update » les remplace, sauf s'ils ont été modifiés dans le projet ;
- ceux du projet (AGENTS.md, SPEC.md, pipeline.toml…) : créés s'ils manquent, jamais retouchés ensuite.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import tomllib
from pathlib import Path

from . import __version__

KIT = Path(__file__).resolve().parent / "kit"
MANIFEST = "tools/pipeline/.manifest.json"
ENGINES = {"godot": "Godot", "unity": "Unity", "other": "moteur libre"}
GUARD = "tools/pipeline/pre_tool_guard.py"
IGNORED = [".pipeline/", "__pycache__/"]


def digest(data: bytes) -> str:
    # Git peut changer les fins de ligne : elles ne comptent pas comme une modification.
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def detect(root: Path) -> tuple[str, str] | None:
    """(moteur, dossier du jeu), cherché à la racine puis un niveau dessous."""
    folders = [root, *sorted(p for p in root.iterdir() if p.is_dir() and not p.name.startswith("."))] if root.is_dir() else []
    for folder in folders:
        for engine, sign in (("godot", "project.godot"), ("unity", "ProjectSettings/ProjectVersion.txt")):
            if (folder / sign).is_file():
                return engine, folder.relative_to(root).as_posix()
    return None


def project_name(root: Path, engine: str, game: str) -> str:
    if engine == "godot" and (file := root / game / "project.godot").is_file():
        if match := re.search(r'^config/name="(.+)"', file.read_text(encoding="utf-8"), re.M):
            return match.group(1)
    if engine == "unity" and (file := root / game / "ProjectSettings/ProjectSettings.asset").is_file():
        if match := re.search(r"^\s*productName: (.+)$", file.read_text(encoding="utf-8", errors="replace"), re.M):
            return match.group(1).strip()
    return root.name


class Installer:
    def __init__(self, root: Path, dry_run: bool, force: bool) -> None:
        self.root, self.dry_run, self.force = root, dry_run, force
        self.report: list[tuple[str, str]] = []
        path = root / MANIFEST
        self.manifest: dict[str, str] = json.loads(path.read_text(encoding="utf-8"))["files"] if path.is_file() else {}

    def write(self, relative: str, data: bytes, action: str) -> None:
        self.report.append((action, relative))
        if not self.dry_run:
            path = self.root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)

    def own(self) -> None:
        """Fichiers du pipeline."""
        source = KIT / "owned"
        fresh: dict[str, str] = {}
        for file in sorted(p for p in source.rglob("*") if p.is_file() and "__pycache__" not in p.parts):
            relative = re.sub(r"^agents/", ".agents/", file.relative_to(source).as_posix())
            data, path = file.read_bytes(), self.root / relative
            current = digest(path.read_bytes()) if path.is_file() else None
            if current is None:
                self.write(relative, data, "créé")
            elif current == digest(data):
                pass
            elif current == self.manifest.get(relative) or self.force:
                self.write(relative, data, "mis à jour")
            else:
                self.report.append(("gardé, version du projet", relative))
                if relative in self.manifest:
                    fresh[relative] = self.manifest[relative]
                continue
            fresh[relative] = digest(data)
        for relative in sorted(self.manifest.keys() - fresh.keys()):  # Retirés du pipeline depuis.
            path = self.root / relative
            if path.is_file() and digest(path.read_bytes()) == self.manifest[relative]:
                self.report.append(("supprimé", relative))
                if not self.dry_run:
                    path.unlink()
        if not self.dry_run:
            path = self.root / MANIFEST
            path.write_text(json.dumps({"version": __version__, "files": fresh}, indent=1) + "\n", encoding="utf-8", newline="\n")

    def seed(self, relative: str, data: bytes) -> None:
        """Fichiers du projet : jamais écrasés."""
        if (self.root / relative).exists():
            self.report.append(("gardé tel quel", relative))
        else:
            self.write(relative, data, "créé")

    def hook(self, relative: str, add) -> None:
        """Ajoute le garde-fou à un fichier JSON sans toucher au reste."""
        path = self.root / relative
        try:
            settings = json.loads(path.read_text(encoding="utf-8-sig")) if path.is_file() else {}
            before = json.dumps(settings)
            add(settings)
        except (ValueError, TypeError, AttributeError, KeyError):
            self.report.append(("À BRANCHER À LA MAIN (contenu inattendu)", relative))
            return
        if json.dumps(settings) != before:
            self.write(relative, (json.dumps(settings, indent=2, ensure_ascii=False) + "\n").encode(), "garde-fou branché")

    def hooks(self) -> None:
        python = "python" if sys.platform == "win32" else "python3"

        def claude(settings: dict) -> None:
            groups = settings.setdefault("hooks", {}).setdefault("PreToolUse", [])
            if GUARD not in json.dumps(groups):
                groups.append({"matcher": "Bash|PowerShell", "hooks": [
                    {"type": "command", "command": python, "args": ["${CLAUDE_PROJECT_DIR}/" + GUARD], "timeout": 10}]})

        def antigravity(settings: dict) -> None:
            settings.setdefault("game-pipeline-guard", {"enabled": True, "PreToolUse": [
                {"matcher": "run_command", "hooks": [{"type": "command", "command": f"{python} ./{GUARD}", "timeout": 10}]}]})

        self.hook(".claude/settings.json", claude)
        self.hook(".agents/hooks.json", antigravity)

    def gitignore(self) -> None:
        path = self.root / ".gitignore"
        text = path.read_text(encoding="utf-8") if path.is_file() else ""
        missing = [line for line in IGNORED if line not in text.splitlines()]
        if missing:
            text += ("\n" if text and not text.endswith("\n") else "") + "\n".join(missing) + "\n"
            self.write(".gitignore", text.encode(), "complété")

    def print_report(self) -> None:
        width = max((len(action) for action, _ in self.report), default=0)
        for action, relative in self.report:
            print(f"  {action:<{width}}  {relative}")
        if not self.report:
            print("  Déjà à jour.")
        if self.dry_run:
            print("Essai : rien n'a été écrit.")


def init(options: argparse.Namespace) -> int:
    root = options.folder.resolve()
    if (root / "pipeline.toml").is_file():
        print("Le pipeline est déjà installé ici : utiliser « game-pipeline update ».")
        return 1
    found = detect(root)
    engine = options.engine or (found[0] if found else None)
    if engine is None:
        print("Aucun projet Godot ou Unity trouvé ici. Préciser --engine godot, unity ou other.")
        return 2
    game = options.game or (found[1] if found and found[0] == engine else "game")
    name = options.name or project_name(root, engine, game)
    studio = options.studio or "À REMPLIR"
    values = {"name": name, "studio": studio, "engine": engine, "engine_label": ENGINES[engine], "game": game, "promo": "promo",
              "engine_toml": (KIT / "engines" / engine / "engine.toml").read_text(encoding="utf-8").strip()}
    # Une chaîne JSON est aussi une chaîne TOML valide.
    values |= {f"{key}_toml": json.dumps(value, ensure_ascii=False)
               for key, value in (("name", name), ("studio", studio), ("game", game), ("language", options.language))}

    print(f"{name} ({ENGINES[engine]}, jeu dans « {game} »)")
    kit = Installer(root, options.dry_run, options.force)
    kept_brain = [file for file in ("AGENTS.md", "CLAUDE.md") if (root / file).exists()]
    for file in sorted(p for p in (KIT / "seeded").rglob("*") if p.is_file()):
        text = re.sub(r"\{\{(\w+)\}\}", lambda m: values[m.group(1)], file.read_text(encoding="utf-8"))
        kit.seed(file.relative_to(KIT / "seeded").as_posix(), text.encode())
    tests = KIT / "engines" / engine / "tests"
    if tests.is_dir():
        for file in sorted(tests.iterdir()):
            kit.seed((Path(game) / "tests" / file.name).as_posix(), file.read_bytes())
    if engine == "godot" and game == ".":  # Godot n'a pas à importer les images et les scripts du pipeline.
        for folder in ("promo", "docs", "tools/pipeline"):
            kit.seed(f"{folder}/.gdignore", b"")
    kit.own()
    kit.hooks()
    kit.gitignore()
    kit.print_report()
    if kept_brain:
        print(f"\n{' et '.join(kept_brain)} existai(en)t déjà. Y ajouter :\n"
              "  Pipeline : lire la skill .agents/skills/game-pipeline/SKILL.md, réglages dans pipeline.toml,\n"
              "  vérification par « python tools/pipeline/guard.py --tests ».")
    print("\nEnsuite, demander à l'agent : « Applique la skill game-kickoff ».")
    return 0


def update(options: argparse.Namespace) -> int:
    root = options.folder.resolve()
    if not (root / "pipeline.toml").is_file():
        print("Pas de pipeline.toml ici : utiliser « game-pipeline init ».")
        return 1
    with (root / "pipeline.toml").open("rb") as file:
        tomllib.load(file)  # Un réglage illisible se signale avant de toucher à quoi que ce soit.
    kit = Installer(root, options.dry_run, options.force)
    kit.own()
    kit.hooks()
    kit.print_report()
    return 0


def main(arguments: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding=None if stream.isatty() else "utf-8", errors="replace")
    parser = argparse.ArgumentParser(prog="game-pipeline", description="Pipeline de création de jeux vidéo, à importer dans un projet.")
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(required=True, metavar="commande")
    shared = argparse.ArgumentParser(add_help=False)
    shared.add_argument("folder", type=Path, nargs="?", default=Path("."), help="dossier du projet (par défaut : ici)")
    shared.add_argument("--dry-run", action="store_true", help="montre ce qui serait fait, sans rien écrire")
    shared.add_argument("--force", action="store_true", help="remplace aussi les fichiers du pipeline modifiés dans le projet")
    start = commands.add_parser("init", parents=[shared], help="installer le pipeline dans un projet, neuf ou existant")
    start.add_argument("--engine", choices=ENGINES, help="moteur (détecté si le projet existe)")
    start.add_argument("--game", help="dossier du projet Godot ou Unity (détecté, sinon « game »)")
    start.add_argument("--name", help="nom du jeu")
    start.add_argument("--studio", help="nom du studio")
    start.add_argument("--language", default="fr", help="langue de travail (par défaut : fr)")
    start.set_defaults(run=init)
    renew = commands.add_parser("update", parents=[shared], help="passer à la dernière version des skills et des outils")
    renew.set_defaults(run=update)
    options = parser.parse_args(arguments)
    return options.run(options)
