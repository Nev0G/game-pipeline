"""Lecture de pipeline.toml, partagée par tous les outils du pipeline (bibliothèque standard seulement)."""
from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

if sys.version_info < (3, 11):
    sys.exit("Le pipeline demande Python 3.11 ou plus récent.")
import tomllib

# <projet>/tools/pipeline/config.py
ROOT = Path(__file__).resolve().parents[2]

# Modèles de l'API Gemini, essayés le 27/12/2026. Ils changent souvent : les corriger ici profite à tous les projets
# après « game-pipeline update ». Un projet peut imposer les siens dans [models] de pipeline.toml.
MODELS = {
    "decision": "gemini-decision-2",
    "vision": "gemini-3.5-flash-lite",
    "image": "gemini-nano-banana-3",
    "video": "gemini-omni-1.2-flash",
}

# Sortie redirigée (agent, fichier) : toujours en UTF-8, même si Windows propose cp1252.
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding=None if _stream.isatty() else "utf-8", errors="replace")


def load() -> dict:
    path = ROOT / "pipeline.toml"
    if not path.is_file():
        sys.exit(f"pipeline.toml introuvable dans {ROOT}")
    try:
        return tomllib.loads(path.read_text(encoding="utf-8-sig"))
    except tomllib.TOMLDecodeError as error:
        sys.exit(f"pipeline.toml illisible : {error}")


def folder(config: dict, key: str, default: str) -> Path:
    return ROOT / config.get("paths", {}).get(key, default)


def model(config: dict, use: str) -> str:
    return config.get("models", {}).get(use) or MODELS[use]


def engine_path(name: str) -> str | None:
    """Exécutable du moteur : variable GODOT, UNITY ou UNREAL, sinon le PATH."""
    return os.environ.get(name.upper()) or shutil.which(name)


def blender_path() -> str | None:
    """Exécutable de Blender : variable BLENDER, PATH, puis installation habituelle (la plus récente)."""
    if found := engine_path("blender"):
        return found
    program_files = Path(os.environ.get("ProgramFiles", "C:/Program Files"))
    places = [*sorted(program_files.glob("Blender Foundation/Blender */blender.exe"), reverse=True),
              Path("/Applications/Blender.app/Contents/MacOS/Blender")]
    return next((str(path) for path in places if path.is_file()), None)
