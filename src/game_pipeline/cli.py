"""Installe et met à jour le pipeline dans un projet de jeu.

Deux sortes de fichiers :
- ceux du pipeline (skills, outils) : « update » les remplace, sauf s'ils ont été modifiés dans le projet ;
- ceux du projet (AGENTS.md, SPEC.md, pipeline.toml…) : créés s'ils manquent, jamais retouchés ensuite.
Les modules facultatifs (kit/addons.toml) suivent la règle des fichiers du pipeline.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

from . import __version__

KIT = Path(__file__).resolve().parent / "kit"
MANIFEST = "tools/pipeline/.manifest.json"
ENGINES = {"godot": "Godot", "unity": "Unity", "unreal": "Unreal Engine", "other": "moteur libre"}
GUARD = "tools/pipeline/pre_tool_guard.py"
IGNORED = [".pipeline/", "__pycache__/"]
ADDONS = tomllib.loads((KIT / "addons.toml").read_text(encoding="utf-8"))
SERVERS = (".mcp.json", ".agents/mcp_config.json")  # Claude Code, Antigravity


def digest(data: bytes) -> str:
    # Git peut changer les fins de ligne : elles ne comptent pas comme une modification.
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def download(addon: dict) -> dict[str, bytes]:
    """Skills d'un module, à la version figée. Git vérifie que le contenu correspond à cette version."""
    def git(*arguments: str) -> None:
        subprocess.run(["git", "-c", f"core.hooksPath={os.devnull}", "-c", "core.autocrlf=false", *arguments], cwd=folder, check=True,
                       capture_output=True, stdin=subprocess.DEVNULL, env=dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_LFS_SKIP_SMUDGE="1"))
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        git("init", "-q")
        git("remote", "add", "origin", addon["repository"])
        git("sparse-checkout", "set", "--no-cone", f"/{addon['license']}", *(f"/skills/{skill}/" for skill in addon["skills"]))
        git("fetch", "-q", "--depth", "1", "--filter=blob:none", "origin", addon["commit"])
        git("checkout", "-q", "FETCH_HEAD")
        files = {}
        for skill in addon["skills"]:
            source = Path(folder, "skills", skill)
            files[f".agents/skills/{skill}/LICENSE"] = Path(folder, addon["license"]).read_bytes()
            files |= {f".agents/skills/{skill}/{p.relative_to(source).as_posix()}": p.read_bytes()
                      for p in sorted(source.rglob("*")) if p.is_file() and not p.is_symlink()}
        return files


def detect(root: Path) -> tuple[str, str] | None:
    """(moteur, dossier du jeu), cherché à la racine puis un niveau dessous."""
    folders = [root, *sorted(p for p in root.iterdir() if p.is_dir() and not p.name.startswith("."))] if root.is_dir() else []
    for folder in folders:
        for engine, sign in (("godot", "project.godot"), ("unity", "ProjectSettings/ProjectVersion.txt")):
            if (folder / sign).is_file():
                return engine, folder.relative_to(root).as_posix()
        if any(folder.glob("*.uproject")):
            return "unreal", folder.relative_to(root).as_posix()
    return None


def project_name(root: Path, engine: str, game: str) -> str:
    if engine == "godot" and (file := root / game / "project.godot").is_file():
        if match := re.search(r'^config/name="(.+)"', file.read_text(encoding="utf-8"), re.M):
            return match.group(1)
    if engine == "unity" and (file := root / game / "ProjectSettings/ProjectSettings.asset").is_file():
        if match := re.search(r"^\s*productName: (.+)$", file.read_text(encoding="utf-8", errors="replace"), re.M):
            return match.group(1).strip()
    if engine == "unreal" and (uproject := next((root / game).glob("*.uproject"), None)):
        return uproject.stem
    return root.name


class Installer:
    def __init__(self, root: Path, dry_run: bool, force: bool) -> None:
        self.root, self.dry_run, self.force = root, dry_run, force
        self.report: list[tuple[str, str]] = []
        path = root / MANIFEST
        saved = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
        self.manifest: dict[str, str] = saved.get("files", {})
        self.addons: dict[str, dict] = saved.get("addons", {})
        self.has_starter: bool = saved.get("starter", True)

    def save(self) -> None:
        if not self.dry_run:
            path = self.root / MANIFEST
            path.parent.mkdir(parents=True, exist_ok=True)
            content = {"version": __version__, "files": self.manifest, "addons": self.addons, "starter": self.has_starter}
            path.write_text(json.dumps(content, indent=1) + "\n", encoding="utf-8", newline="\n")

    def write(self, relative: str, data: bytes, action: str) -> None:
        self.report.append((action, relative))
        if not self.dry_run:
            path = self.root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)

    def own(self) -> None:
        """Fichiers du pipeline."""
        source = KIT / "owned"
        files = {re.sub(r"^agents/", ".agents/", file.relative_to(source).as_posix()): file.read_bytes()
                 for file in sorted(source.rglob("*")) if file.is_file() and "__pycache__" not in file.parts}
        self.manifest = self.sync(files, self.manifest)

    def sync(self, files: dict[str, bytes], known: dict[str, str]) -> dict[str, str]:
        """Pose ces fichiers, sans écraser ceux que le projet a modifiés. Rend les empreintes à retenir."""
        fresh: dict[str, str] = {}
        for relative, data in files.items():
            path = self.root / relative
            current = digest(path.read_bytes()) if path.is_file() else None
            if current is None:
                self.write(relative, data, "créé")
            elif current == digest(data):
                pass
            elif current == known.get(relative) or self.force:
                self.write(relative, data, "mis à jour")
            else:
                self.report.append(("gardé, version du projet", relative))
                if relative in known:
                    fresh[relative] = known[relative]
                continue
            fresh[relative] = digest(data)
        for relative in sorted(known.keys() - fresh.keys()):  # Retirés du pipeline depuis.
            path = self.root / relative
            if path.is_file() and digest(path.read_bytes()) == known[relative]:
                self.report.append(("supprimé", relative))
                if not self.dry_run:
                    path.unlink()
        return fresh

    def add(self, name: str) -> None:
        """Module facultatif : un serveur MCP, ou les skills d'un autre dépôt."""
        addon, state = ADDONS[name], self.addons.get(name, {})
        if "package" in addon:
            args = ["--from", addon["from"], addon["package"]] if "from" in addon else [f"{addon['package']}=={addon['version']}"]
            entry = {"command": "uvx", "args": args}
            if addon.get("env"):
                entry["env"] = addon["env"]

            def server(settings: dict) -> None:
                present = settings.setdefault("mcpServers", {}).setdefault(name, entry)
                if "from" in addon:
                    if (present.get("args") or [])[:1] == ["--from"] and (present.get("args") or [""])[-1] == addon["package"]:
                        present["args"] = list(args)
                elif re.fullmatch(re.escape(addon["package"]) + r"==[\w.]+", str((present.get("args") or [""])[0])):
                    present["args"][0] = entry["args"][0]  # Déjà posé par le pipeline : seule la version suit, le reste est au projet.
            for relative in SERVERS:
                self.hook(relative, server, f"serveur « {name} » ajouté")

            if addon.get("ask"):
                def paid(settings: dict) -> None:
                    rules = settings.setdefault("permissions", {}).setdefault("ask", [])
                    rules += [rule for tool in addon["ask"] if (rule := f"mcp__{name}__{tool}") not in rules]
                self.hook(".claude/settings.json", paid, "accord demandé avant les outils payants")
            self.addons[name] = {"version": addon["version"]}
        elif state.get("commit") != addon["commit"] or self.force or not state.get("files"):
            files = self.sync(download(addon), state.get("files", {}))
            self.addons[name] = {"commit": addon["commit"], "files": files}

    def starter(self, engine: str, game: str) -> None:
        """Premiers tests du jeu. Unity n'accepte un projet neuf que dans un dossier vide : attendre qu'il existe."""
        source = KIT / "engines" / engine / "tests"
        place = Path(game) / ("Assets/Tests" if engine == "unity" else "tests")
        self.has_starter = engine != "unity" or (self.root / game / "Assets").is_dir()
        if self.has_starter and source.is_dir():
            for file in sorted(p for p in source.rglob("*") if p.is_file()):
                self.seed((place / file.relative_to(source)).as_posix(), file.read_bytes())

    def seed(self, relative: str, data: bytes) -> None:
        """Fichiers du projet : jamais écrasés."""
        if (self.root / relative).exists():
            self.report.append(("gardé tel quel", relative))
        else:
            self.write(relative, data, "créé")

    def hook(self, relative: str, add, action: str = "garde-fou branché") -> None:
        """Complète un fichier JSON sans toucher au reste."""
        path = self.root / relative
        try:
            settings = json.loads(path.read_text(encoding="utf-8-sig")) if path.is_file() else {}
            before = json.dumps(settings)
            add(settings)
        except (ValueError, TypeError, AttributeError, KeyError):
            self.report.append(("À BRANCHER À LA MAIN (contenu inattendu)", relative))
            return
        if json.dumps(settings) != before:
            self.write(relative, (json.dumps(settings, indent=2, ensure_ascii=False) + "\n").encode(), action)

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
        print("Aucun projet Godot, Unity ou Unreal trouvé ici. Préciser --engine godot, unity, unreal ou other.")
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
    kit.starter(engine, game)
    if engine == "godot" and game == ".":  # Godot n'a pas à importer les images et les scripts du pipeline.
        for folder in ("promo", "docs", "tools/pipeline"):
            kit.seed(f"{folder}/.gdignore", b"")
    kit.own()
    kit.hooks()
    kit.gitignore()
    kit.save()
    kit.print_report()
    if kept_brain:
        print(f"\n{' et '.join(kept_brain)} existai(en)t déjà. Y ajouter :\n"
              "  Pipeline : lire la skill .agents/skills/game-pipeline/SKILL.md, réglages dans pipeline.toml,\n"
              "  vérification par « python tools/pipeline/guard.py --tests ».")
    if not kit.has_starter:
        print(f"\nLe projet Unity n'existe pas encore : le créer dans « {game} », puis « game-pipeline update » y pose les premiers tests.")
    print("\nEnsuite, demander à l'agent : « Applique la skill game-kickoff ».")
    return 0


def installed(root: Path) -> dict | None:
    """Réglages du projet. Un fichier illisible se signale avant de toucher à quoi que ce soit."""
    if not (root / "pipeline.toml").is_file():
        print("Pas de pipeline.toml ici : utiliser « game-pipeline init ».")
        return None
    return tomllib.loads((root / "pipeline.toml").read_text(encoding="utf-8-sig"))


def update(options: argparse.Namespace) -> int:
    root = options.folder.resolve()
    if (config := installed(root)) is None:
        return 1
    kit = Installer(root, options.dry_run, options.force)
    kit.own()
    kit.hooks()
    if not kit.has_starter:
        kit.starter(config["project"]["engine"], config.get("paths", {}).get("game", "."))
    for name in [name for name in kit.addons if name in ADDONS]:
        kit.add(name)
    kit.save()
    kit.print_report()
    return 0


def add(options: argparse.Namespace) -> int:
    root, addon = options.folder.resolve(), ADDONS[options.addon]
    if installed(root) is None:
        return 1
    print(f"{options.addon} : {addon['about']} ({addon['author']})")
    kit = Installer(root, options.dry_run, options.force)
    kit.add(options.addon)
    kit.save()
    kit.print_report()
    print(addon["next"])
    return 0


def main(arguments: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding=None if stream.isatty() else "utf-8", errors="replace")
    parser = argparse.ArgumentParser(prog="game-pipeline", description="Pipeline de création de jeux vidéo, à importer dans un projet.")
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(required=True, metavar="commande")
    shared = argparse.ArgumentParser(add_help=False)
    target = argparse.ArgumentParser(add_help=False)
    target.add_argument("addon", choices=ADDONS, metavar="module", help=", ".join(ADDONS))
    shared.add_argument("folder", type=Path, nargs="?", default=Path("."), help="dossier du projet (par défaut : ici)")
    shared.add_argument("--dry-run", action="store_true", help="montre ce qui serait fait, sans rien écrire")
    shared.add_argument("--force", action="store_true", help="remplace aussi les fichiers du pipeline modifiés dans le projet")
    start = commands.add_parser("init", parents=[shared], help="installer le pipeline dans un projet, neuf ou existant")
    start.add_argument("--engine", choices=ENGINES, help="moteur (détecté si le projet existe)")
    start.add_argument("--game", help="dossier du projet Godot, Unity ou Unreal (détecté, sinon « game »)")
    start.add_argument("--name", help="nom du jeu")
    start.add_argument("--studio", help="nom du studio")
    start.add_argument("--language", default="fr", help="langue de travail (par défaut : fr)")
    start.set_defaults(run=init)
    renew = commands.add_parser("update", parents=[shared], help="passer à la dernière version des skills et des outils")
    renew.set_defaults(run=update)
    more = commands.add_parser("add", parents=[target, shared], help="ajouter un module facultatif", formatter_class=argparse.RawDescriptionHelpFormatter,
                               description="\n".join(f"{name:<9} {addon['about']}" for name, addon in ADDONS.items()))
    more.set_defaults(run=add)
    options = parser.parse_args(arguments)
    try:
        return options.run(options)
    except subprocess.CalledProcessError as error:
        print(f"Téléchargement impossible : {error.stderr.decode('utf-8', errors='replace').strip()}")
        return 1
