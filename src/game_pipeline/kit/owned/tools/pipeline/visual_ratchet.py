#!/usr/bin/env python3
"""Note les images d'un jeu (icônes, sprites, captures) face à un seuil, 8/10 par défaut.

1. Toujours, sans IA : taille, transparence, bords coupés, contraste. Cela écarte les images ratées,
   cela ne dit pas qu'une image est belle.
2. Avec --ai et GEMINI_API_KEY : sujet, originalité, lisibilité, cadrage, et refus de ce que [art] forbidden interdit.

Le style ne se note pas ici : comparer à l'œil avec des images déjà validées du jeu.

    uv run --no-project --with pillow --with numpy python tools/pipeline/visual_ratchet.py <image ou dossier>
    ... visual_ratchet.py <image ou dossier> --ai --report .pipeline/ratchet_v1.json

L'offre gratuite de Gemini laisse passer environ 45 images par minute : un gros dossier prend le temps qu'il faut.
Seuil, interdits et modèles : sections [art] et [models] de pipeline.toml.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import random
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as cfg

API = "https://generativelanguage.googleapis.com/v1beta"
MIME = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}


# Questions courtes, une idée chacune : le modèle répond par une probabilité de « oui ». Essayées le 27/12/2026 sur des
# icônes validées et des images ratées : elles les séparent bien. Une question sur le style, elle, notait pareil les deux.
# (nom, poids, question, vrai si « oui » est la bonne réponse)
RUBRIC = [
    ("recognizable_subject", 0.35, "Does this game image show a clearly recognizable subject?", True),
    ("specific", 0.20, "Is this image generic or meaningless?", False),
    ("small_scale_clarity", 0.25, "Is the silhouette bold and readable at small size?", True),
    ("clean_framing", 0.20, "Is it cleanly framed, with nothing cut off or covering text?", True),
]


def questions(config: dict) -> dict[str, str]:
    asked = {name: text for name, _, text, _ in RUBRIC}
    if forbidden := config.get("art", {}).get("forbidden"):
        asked["forbidden"] = f"Does this image contain any of: {forbidden}?"
    return asked


def verdict(engine: str, yes: dict[str, float], hint: str = "") -> dict:
    """yes : réponse à chaque question, de 0 (non) à 10 (oui)."""
    marks = {name: round(yes[name] if good else 10 - yes[name], 1) for name, _, _, good in RUBRIC}
    result = {"engine": engine, "criteria": marks, "ai_score": round(sum(marks[name] * weight for name, weight, _, _ in RUBRIC), 2)}
    if hint:
        result["fix_hint"] = hint
    if yes.get("forbidden", 0) > 5:
        result |= {"ai_score": 0.0, "fix_hint": "contient ce que [art] forbidden interdit"}
    return result


def pixel_audit(path: Path, size: tuple[int, int] | None) -> dict:
    pixels = np.asarray(Image.open(path).convert("RGBA"))
    height, width = pixels.shape[:2]
    alpha = pixels[:, :, 3]
    visible = alpha > 10
    fill = float(visible.mean())
    border = float((np.concatenate([alpha[0], alpha[-1], alpha[:, 0], alpha[:, -1]]) > 20).mean())
    contrast = 0.0
    if visible.any():
        light = pixels[:, :, :3][visible].astype(np.float32) @ np.array([0.299, 0.587, 0.114], np.float32)
        contrast = float(np.percentile(light, 95) - np.percentile(light, 5))
    score, warnings = 10.0, []
    if size and (width, height) != size:
        score -= 2.5
        warnings.append(f"taille {width}x{height} au lieu de {size[0]}x{size[1]}")
    if fill < 0.08:
        score -= 4.0
        warnings.append(f"presque vide ({fill:.0%})")
    if contrast < 35:
        score -= 2.0 if contrast >= 15 else 4.0
        warnings.append(f"peu contrastée ({contrast:.0f})")
    if border > 0.35 and not visible.all():  # Une image pleine (fond, capture) touche forcément les bords.
        score -= 1.5
        warnings.append(f"coupée au bord ({border:.0%})")
    return {"file": str(path), "size": f"{width}x{height}", "pixel_score": round(max(0.0, score), 2), "warnings": warnings}


def post(url: str, key: str, body: dict, timeout: int) -> dict:
    # La clé voyage dans un en-tête : elle n'apparaît ni dans une adresse ni dans un message d'erreur.
    request = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json", "x-goog-api-key": key})
    for attempt in range(6):
        try:
            with urllib.request.urlopen(request, timeout=timeout) as answer:
                return json.load(answer)
        except urllib.error.HTTPError as error:
            if error.code not in (429, 503) or attempt == 5:
                raise
            # Trop de requêtes, ou service occupé : reprendre après le délai demandé.
            wait = error.headers.get("Retry-After") or ""
            time.sleep((min(int(wait), 60) if wait.isdigit() else 3 * 2 ** attempt) + random.random() * 3)
    raise AssertionError


def ai_audit(path: Path, key: str, config: dict) -> dict:
    asked = questions(config)
    image = base64.b64encode(path.read_bytes()).decode()
    mime = MIME[path.suffix.lower()]
    errors = []

    model = cfg.model(config, "decision")
    try:
        data = post(f"{API}/decisions", key, {
            "model": model, "input": [{"type": "image", "data": image, "mime_type": mime}],
            "questions": {name: {"type": "noul", "instructions": text} for name, text in asked.items()}}, 30)
        return verdict(model, {name: float(data["answers"][name]["noul"]) * 10 for name in asked})
    except (OSError, ValueError, KeyError, TypeError) as error:
        errors.append(f"{model} : {type(error).__name__} {getattr(error, 'code', '')}".strip())

    model = cfg.model(config, "vision")
    prompt = ('Judge this game asset strictly. Answer each question from 0 (no) to 10 (yes). Return only JSON: '
              '{"criteria": {<key>: <number>}, "fix_hint": "short actionable fix"}.\n'
              + "\n".join(f"- {name}: {text}" for name, text in asked.items()))
    try:
        data = post(f"{API}/models/{model}:generateContent", key, {
            "contents": [{"parts": [{"text": prompt}, {"inline_data": {"mime_type": mime, "data": image}}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.1}}, 60)
        answer = json.loads(data["candidates"][0]["content"]["parts"][0]["text"])
        return verdict(model, {name: float(answer["criteria"][name]) for name in asked}, str(answer.get("fix_hint", "")))
    except (OSError, ValueError, KeyError, IndexError, TypeError) as error:
        errors.append(f"{model} : {type(error).__name__} {getattr(error, 'code', '')}".strip())
    return {"ai_error": " ; ".join(errors)}


def main() -> int:
    parser = argparse.ArgumentParser(description="Note les images d'un jeu")
    parser.add_argument("target", type=Path, help="image, ou dossier d'images")
    parser.add_argument("--threshold", type=float, help="note minimale (sinon [art] threshold)")
    parser.add_argument("--size", help="taille attendue, par exemple 40x40")
    parser.add_argument("--ai", action="store_true", help="ajoute la note de Gemini (GEMINI_API_KEY)")
    parser.add_argument("--limit", type=int, default=0, help="nombre maximal d'images")
    parser.add_argument("--report", type=Path, help="enregistre le détail en JSON")
    options = parser.parse_args()

    config = cfg.load()
    threshold = options.threshold if options.threshold is not None else config.get("art", {}).get("threshold", 8.0)
    size = tuple(int(v) for v in options.size.lower().split("x")) if options.size else None
    files = [options.target] if options.target.is_file() else sorted(p for p in options.target.glob("*") if p.suffix.lower() in MIME)
    if options.limit:
        files = files[:options.limit]
    if not files:
        print(f"Aucune image dans {options.target}")
        return 1
    key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if options.ai and not key:
        print("GEMINI_API_KEY n'est pas réglée : --ai est impossible.")
        return 2

    def audit(path: Path) -> dict:
        result = pixel_audit(path, size)
        if options.ai:
            result |= ai_audit(path, key, config)
        # La note de l'IA ne rattrape pas un défaut mesuré, et une IA muette ne vaut pas un « oui ».
        result["score"] = min(result["pixel_score"], result.get("ai_score", 0.0 if options.ai else 10.0))
        result["passed"] = result["score"] >= threshold
        return result

    results = []
    with ThreadPoolExecutor(4) as pool:
        for result in pool.map(audit, files):
            results.append(result)
            if options.ai and len(results) % 10 == 0:
                print(f"  {len(results)}/{len(files)} notées", flush=True)
    results.sort(key=lambda r: r["score"])
    failed = sum(not r["passed"] for r in results)

    print(f"=== {len(results)} image(s), seuil {threshold}/10, {'pixels + IA' if options.ai else 'pixels seulement'} ===")
    for r in results[:max(15, failed)]:
        details = [*r["warnings"], *([r["fix_hint"]] if r.get("fix_hint") else []), *([r["ai_error"]] if r.get("ai_error") else [])]
        mark = "?" if r.get("ai_error") else f"{int(r['score'] * 10) / 10}"  # Vers le bas : 7.96 ne s'affiche pas 8.0.
        state = "NON NOTÉE" if r.get("ai_error") else "OK" if r["passed"] else "À REFAIRE"
        print(f"  [{state}] {mark}/10  {Path(r['file']).name} ({r['size']})" + (f" : {' ; '.join(details)}" if details else ""))
    if options.report:
        options.report.parent.mkdir(parents=True, exist_ok=True)
        options.report.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"{len(results) - failed}/{len(results)} au-dessus du seuil."
          + (" Le style reste à juger à l'œil." if options.ai else " Pixels seulement : relancer avec --ai pour noter le sujet."))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
