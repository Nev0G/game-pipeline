#!/usr/bin/env python3
"""Contrôle des contacts et des brouillons de messages, sans IA.

Chaque contact a une page publique pour source, aucun doublon, chaque message reste court et sans formule creuse.
Les messages sont les blocs ```text des fichiers drafts_*.md.
"""
from __future__ import annotations

import csv
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config as cfg

COLUMNS = {"creator_name", "channel_url", "contact_value", "source_url", "status"}


def main() -> int:
    config = cfg.load()
    folder = cfg.folder(config, "outreach", "promo/outreach")
    rules = config.get("outreach", {})
    limit = rules.get("max_words", 90)
    issues: list[str] = []
    seen: set[str] = set()
    messages = 0

    queue = folder / "creators_queue.csv"
    if not queue.is_file():
        issues.append(f"{queue} est introuvable")
    else:
        with queue.open(encoding="utf-8-sig", newline="") as file:
            reader = csv.DictReader(file)
            if missing := COLUMNS - set(reader.fieldnames or []):
                issues.append(f"{queue.name} : colonnes manquantes {sorted(missing)}")
            for row in reader:
                line = reader.line_num
                url = (row.get("channel_url") or "").strip().lower().rstrip("/")
                if url and url in seen:
                    issues.append(f"{queue.name}:{line} : {url} est en double")
                seen.add(url)
                if (row.get("contact_value") or "").strip() and not (row.get("source_url") or "").startswith(("http://", "https://")):
                    issues.append(f"{queue.name}:{line} : contact sans page publique pour source")

    for path in sorted(folder.glob("drafts_*.md")):
        blocks = re.findall(r"```text\s*(.*?)\s*```", path.read_text(encoding="utf-8"), re.S)
        if not blocks:
            issues.append(f"{path.name} : aucun bloc ```text, rien n'a pu être contrôlé")
        for number, block in enumerate(blocks, 1):
            messages += 1
            if (words := len(block.split())) > limit:
                issues.append(f"{path.name}, message {number} : {words} mots ({limit} au plus)")
            for phrase in rules.get("forbidden", []):
                if phrase.lower() in block.lower():
                    issues.append(f"{path.name}, message {number} : formule creuse « {phrase} »")

    for issue in issues:
        print(f"  PROBLÈME : {issue}")
    print(f"[ÉCHEC] {len(issues)} problème(s)" if issues else f"[OK] {len(seen - {''})} contact(s), {messages} message(s)")
    return 1 if issues else 0


if __name__ == "__main__":
    sys.exit(main())
