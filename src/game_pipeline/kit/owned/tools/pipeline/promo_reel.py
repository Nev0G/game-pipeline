#!/usr/bin/env python3
"""Court clip promo : image de départ (existante ou générée), puis vidéo qui part de cette image.

    uv run --no-project --with "google-genai>=2" python tools/pipeline/promo_reel.py `
        --image promo/cover.png --motion "slow push-in, steam rising" --aspect 9:16 --name teaser --dry-run

Demande GEMINI_API_KEY (payant), sauf avec --dry-run.
"""
from __future__ import annotations

import argparse
import base64
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as cfg

MIME = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}


def main() -> int:
    config = cfg.load()
    parser = argparse.ArgumentParser(description="Image de départ, puis clip")
    start = parser.add_mutually_exclusive_group(required=True)
    start.add_argument("--image", type=Path, help="image de départ existante")
    start.add_argument("--keyframe-prompt", help="description de l'image de départ à générer")
    parser.add_argument("--motion", required=True, help="mouvement de la scène et de la caméra")
    parser.add_argument("--aspect", default="16:9", choices=["16:9", "9:16"])
    parser.add_argument("--duration", type=int, default=8, choices=range(3, 16), metavar="3-15", help="secondes")
    parser.add_argument("--name", default="reel", help="nom du fichier produit")
    parser.add_argument("--dry-run", action="store_true", help="montre ce qui serait fait, sans appel payant")
    options = parser.parse_args()

    folder = cfg.folder(config, "reels", "promo/reels_draft")
    image_model, video_model = cfg.model(config, "image"), cfg.model(config, "video")
    keyframe = options.image or folder / f"{options.name}_keyframe.png"
    video_path = folder / f"{options.name}.mp4"
    if options.image and not (keyframe.is_file() and keyframe.suffix.lower() in MIME):
        print(f"Image introuvable, ou d'un format inconnu : {keyframe}")
        return 1
    print(f"1. Image : {keyframe}" + ("" if options.image else f" (par {image_model})"))
    print(f"2. Clip  : {video_path} ({video_model}, {options.duration} s, {options.aspect})")
    if options.dry_run:
        return 0
    key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not key:
        print("GEMINI_API_KEY n'est pas réglée.")
        return 2

    from google import genai
    from google.genai import types

    client = genai.Client(api_key=key)
    folder.mkdir(parents=True, exist_ok=True)
    if options.image:
        data, mime = keyframe.read_bytes(), MIME[keyframe.suffix.lower()]
    else:
        answer = client.models.generate_content(model=image_model, contents=options.keyframe_prompt,
                                                config=types.GenerateContentConfig(response_modalities=["IMAGE"]))
        images = [part.inline_data for part in answer.candidates[0].content.parts if getattr(part, "inline_data", None)]
        if not images:
            print(f"{image_model} n'a rendu aucune image.")
            return 1
        data, mime = images[0].data, images[0].mime_type or "image/png"
        keyframe.write_bytes(data)

    clip = client.interactions.create(
        model=video_model,
        input=[{"type": "image", "data": base64.b64encode(data).decode(), "mime_type": mime},
               {"type": "text", "text": f"Use this image as the exact first frame. {options.motion}"}],
        response_format={"type": "video", "aspect_ratio": options.aspect, "duration": f"{options.duration}s"},
        generation_config={"video_config": {"task": "image_to_video"}})
    if not (clip.output_video and clip.output_video.data):
        print(f"{video_model} n'a rendu aucun clip.")
        return 1
    video_path.write_bytes(base64.b64decode(clip.output_video.data))
    print(f"Clip enregistré : {video_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
