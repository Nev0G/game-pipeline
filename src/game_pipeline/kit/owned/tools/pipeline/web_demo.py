#!/usr/bin/env python3
"""Démo Godot jouable dans un navigateur, réglée dans la section [web] de pipeline.toml.

    python tools/pipeline/web_demo.py build    exporte et range le tout dans un .zip (demande ALLOW_EXPORT=1)
    python tools/pipeline/web_demo.py play     joue ce .zip dans le navigateur, comme le fera la page du jeu
"""
from __future__ import annotations

import http.server
import os
import subprocess
import sys
import tempfile
import webbrowser
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as cfg

TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript", ".wasm": "application/wasm", ".png": "image/png"}


def build(config: dict, target: Path) -> None:
    if os.environ.get("ALLOW_EXPORT") != "1":
        sys.exit("Export refusé : attendre la demande de l'utilisateur, puis ALLOW_EXPORT=1.")
    godot = cfg.engine_path("godot") or sys.exit("Godot introuvable : régler la variable GODOT sur son exécutable.")
    with tempfile.TemporaryDirectory() as folder:
        subprocess.run([godot, "--headless", "--audio-driver", "Dummy", "--path", str(cfg.folder(config, "game", ".")),
                        "--export-release", config["web"]["preset"], str(Path(folder, "index.html"))],
                       check=True, stdout=subprocess.DEVNULL)
        files = sorted(Path(folder).iterdir())
        if not {"index.html", "index.js", "index.wasm", "index.pck"} <= {file.name for file in files}:
            sys.exit(f"Export incomplet : {[file.name for file in files]}")
        target.parent.mkdir(parents=True, exist_ok=True)
        fresh = target.with_suffix(".tmp")
        with zipfile.ZipFile(fresh, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
            for file in files:
                archive.write(file, file.name)
        os.replace(fresh, target)
    print(f"{target} : {target.stat().st_size / 1e6:.1f} Mo")


def server(path: Path, port: int = 0) -> http.server.ThreadingHTTPServer:
    """Sert le contenu du .zip, sur cet ordinateur seulement."""
    with zipfile.ZipFile(path) as archive:
        files = {"/" + name: archive.read(name) for name in archive.namelist()}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            name = self.path.split("?")[0]
            name = "/index.html" if name == "/" else name
            body = files.get(name)
            self.send_response(200 if body is not None else 404)
            self.send_header("Content-Type", TYPES.get(os.path.splitext(name)[1], "application/octet-stream"))
            self.send_header("Content-Length", str(len(body or b"")))
            self.end_headers()
            self.wfile.write(body or b"")

        def log_message(self, *_args) -> None:
            pass

    return http.server.ThreadingHTTPServer(("127.0.0.1", port), Handler)


def play(config: dict, target: Path) -> None:
    if not target.is_file():
        sys.exit(f"{target} n'existe pas encore : lancer « build » d'abord.")
    # Toujours la même adresse : le navigateur y retrouve la partie enregistrée.
    game = server(target, config["web"].get("port", 21021))
    print("La démo s'ouvre dans le navigateur. Ctrl+C pour arrêter.")
    webbrowser.open(f"http://127.0.0.1:{game.server_port}/")
    try:
        game.serve_forever()
    except KeyboardInterrupt:
        pass


def main() -> None:
    action = {"build": build, "play": play}.get(sys.argv[1] if len(sys.argv) > 1 else "")
    if action is None:
        sys.exit(__doc__)
    config = cfg.load()
    if "web" not in config:
        sys.exit("Pas de section [web] dans pipeline.toml.")
    action(config, cfg.ROOT / config["web"]["zip"])


if __name__ == "__main__":
    main()
