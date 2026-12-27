#!/usr/bin/env python3
"""Démo Godot ou Unity jouable dans un navigateur, réglée dans la section [web] de pipeline.toml.

    python tools/pipeline/web_demo.py build    exporte et range le tout dans un .zip (demande ALLOW_EXPORT=1)
    python tools/pipeline/web_demo.py play     joue ce .zip dans le navigateur, comme le fera la page du jeu
    uv run --no-project --with playwright --with pillow python tools/pipeline/web_demo.py check
                                               la joue sans fenêtre dans Edge, Chrome ou Brave : erreurs, poids, temps, images
"""
from __future__ import annotations

import http.server
import io
import os
import random
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import webbrowser
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as cfg

TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript", ".wasm": "application/wasm", ".png": "image/png",
         ".css": "text/css", ".json": "application/json"}


def build(config: dict, target: Path) -> None:
    if os.environ.get("ALLOW_EXPORT") != "1":
        sys.exit("Export refusé : attendre la demande de l'utilisateur, puis ALLOW_EXPORT=1.")
    with tempfile.TemporaryDirectory() as folder:
        if config["project"]["engine"] == "unity":
            import unity_run
            if unity_run.build(config, "WebGL", Path(folder, "web"), 7200, config["web"].get("define", "")):
                sys.exit(1)
            root, needed = Path(folder, "web"), (".html", ".js", "")
        else:
            godot = cfg.engine_path("godot") or sys.exit("Godot introuvable : régler la variable GODOT sur son exécutable.")
            root, needed = Path(folder), (".html", ".js", ".wasm", ".pck")
            subprocess.run([godot, "--headless", "--audio-driver", "Dummy", "--path", str(cfg.folder(config, "game", ".")),
                            "--export-release", config["web"]["preset"], str(root / "index.html")], check=True, stdout=subprocess.DEVNULL)
        files = sorted(p for p in root.rglob("*") if p.is_file())
        names = [file.relative_to(root).as_posix() for file in files]
        if "index.html" not in names or not all(any(name.endswith(end) for name in names) for end in needed):
            sys.exit(f"Export incomplet : {names}")
        target.parent.mkdir(parents=True, exist_ok=True)
        fresh = target.with_suffix(".tmp")
        with zipfile.ZipFile(fresh, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
            for file, name in zip(files, names):
                archive.write(file, name)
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


def browsers() -> list[str]:
    places = [os.environ.get("CHROMIUM"), *(shutil.which(name) for name in ("chromium", "brave", "brave-browser"))]
    places += [Path(base, "BraveSoftware/Brave-Browser/Application/brave.exe")
               for key in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA") if (base := os.environ.get(key))]
    places.append("/Applications/Brave Browser.app/Contents/MacOS/Brave Browser")
    return [str(place) for place in places if place and Path(place).is_file()]


def check(config: dict, target: Path) -> None:
    try:
        from PIL import Image
        from playwright.sync_api import Error, sync_playwright
    except ImportError:
        sys.exit("À lancer par : uv run --no-project --with playwright --with pillow python tools/pipeline/web_demo.py check")
    if not target.is_file():
        sys.exit(f"{target} n'existe pas encore : lancer « build » d'abord.")
    game = server(target)
    threading.Thread(target=game.serve_forever, daemon=True).start()
    home = f"http://127.0.0.1:{game.server_port}/"
    out = cfg.ROOT / ".pipeline/shots"
    out.mkdir(parents=True, exist_ok=True)
    issues: list[str] = []
    limit = config["web"].get("load_seconds", 60)
    with sync_playwright() as tools:
        # Profil neuf et jetable : les onglets et les comptes du navigateur ne sont pas touchés.
        for choice in [{"executable_path": path} for path in browsers()] + [{"channel": "msedge"}, {"channel": "chrome"}, {}]:
            try:
                browser = tools.chromium.launch(**choice, args=["--mute-audio", "--enable-unsafe-swiftshader"])
                break
            except Error:
                continue
        else:
            sys.exit("Aucun navigateur trouvé (Edge, Chrome, Brave, Chromium) : régler la variable CHROMIUM sur son exécutable.")
        page = browser.new_page(viewport={"width": 1280, "height": 720})
        page.on("pageerror", lambda error: issues.append(f"erreur de la page : {str(error)[:300]}"))
        page.on("console", lambda message: issues.append(f"erreur en console : {message.text[:300]}") if message.type == "error" else None)
        page.on("response", lambda answer: issues.append(f"fichier absent : {answer.url}") if answer.status >= 400 and "favicon" not in answer.url else None)
        page.on("request", lambda call: issues.append(f"demande vers l'extérieur : {call.url[:120]}")
                if not call.url.startswith((home, "data:", "blob:")) else None)

        def picture() -> Image.Image:
            return Image.open(io.BytesIO(page.screenshot())).convert("RGB")

        start = time.monotonic()
        page.goto(home)
        first = picture()
        # Chargé : le jeu dessine dans son canevas, et la barre de chargement ne bouge plus.
        shown, calm = first, 0
        while time.monotonic() - start < limit and calm < 3:
            page.wait_for_timeout(1000)
            fresh = picture()
            busy = page.evaluate("() => { const s = document.querySelector('#status, #unity-loading-bar');"
                                 " return !document.querySelector('canvas') || !!s && getComputedStyle(s).display !== 'none'"
                                 " && getComputedStyle(s).visibility !== 'hidden'; }")
            calm = 0 if busy or fresh.getcolors(16) else calm + 1
            shown = fresh
        seconds = time.monotonic() - start - calm
        shown.save(out / "web_start.png")
        if calm < 3:
            issues.append(f"rien d'affiché après {limit} s")
        dice = random.Random(1)
        for _ in range(60):
            page.mouse.click(dice.randrange(1280), dice.randrange(720))
            page.keyboard.press(dice.choice(["Space", "Enter", "ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight", "w", "a", "s", "d", "e"]))
            page.wait_for_timeout(100)
        picture().save(out / "web_played.png")
        browser.close()
    game.shutdown()
    print(f"  {target.stat().st_size / 1e6:.1f} Mo à télécharger, affiché en {seconds:.0f} s sur cet ordinateur\n  {out / 'web_start.png'}\n  {out / 'web_played.png'}")
    issues = list(dict.fromkeys(issues))
    for issue in issues[:20]:
        print(f"  PROBLÈME : {issue}")
    print(f"[ÉCHEC] {len(issues)} problème(s)" if issues else "[OK] Reste à regarder les images.")
    sys.exit(1 if issues else 0)


def main() -> None:
    action = {"build": build, "play": play, "check": check}.get(sys.argv[1] if len(sys.argv) > 1 else "")
    if action is None:
        sys.exit(__doc__)
    config = cfg.load()
    if "web" not in config:
        sys.exit("Pas de section [web] dans pipeline.toml.")
    action(config, cfg.ROOT / config["web"]["zip"])


if __name__ == "__main__":
    main()
