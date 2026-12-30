#!/usr/bin/env python3
"""Garde-fou avant chaque commande d'un agent (Claude Code et Antigravity).

1. Moteur de jeu silencieux : jamais de fenêtre qui vole le focus, jamais de son.
2. Export sur demande : ALLOW_EXPORT=1.
3. Mise en ligne sur demande : ALLOW_PUBLISH=1.
4. Mails et messages en brouillon seulement : ALLOW_LIVE_SEND=1.

C'est un filet contre les oublis d'un agent, pas une barrière de sécurité.
"""
from __future__ import annotations

import json
import os
import re
import sys

# Ce qui peut précéder un programme sans en être un : variables, « & », timeout...
PREFIX = r"^\s*(?:(?:[\w.]+=\S*|&|\(|env|nohup|exec|time|timeout\s+\S+|start-process(?:\s+-filepath)?|start)\s+)*&?\s*"
GODOT = re.compile(PREFIX + r"""(?:"[^"]*?|'[^']*?|[^\s"']*?)(?<![\w-])godot[\w.-]*["']?(?=\s|$)""", re.I)
GODOT_VAR = re.compile(PREFIX + r"""["']?\$(?:env:|\{)?godot\b""", re.I)
UNITY = re.compile(PREFIX + r"""["']?[^"']*?[\\/]editor[\\/]unity(?:\.exe)?["']?(?=\s|$)|""" + PREFIX + r"""["']?\$(?:env:|\{)?unity\b""", re.I)
UNREAL = re.compile(PREFIX + r"""(?:"[^"]*?|'[^']*?|[^\s"']*?)(?<![\w-])unrealeditor(?:-cmd)?(?:\.exe)?["']?(?=\s|$)|"""
                    + PREFIX + r"""["']?\$(?:env:|\{)?unreal\b""", re.I)
INFO = re.compile(r"\s(?:--version|--help|-h)\b", re.I)

EXPORT = re.compile(r"""\s--export-(?:release|debug|pack|patch)\b|\s-build\w*player\b|\s-executemethod\s+\S*build|"""
                    + PREFIX + r"""["']?(?:[^"'\s]*[\\/])?unity(?:\.exe)?["']?\s+build\b|\bunity_run\.py["']?\s+build\b|"""
                    + r"""\brunuat(?:\.bat|\.sh)?["']?\s+buildcookrun\b|\bunreal_run\.py["']?\s+build\b|\bweb_demo\.py["']?\s+build\b""", re.I)
PUBLISH = re.compile(r"\bbutler(?:\.exe)?[\"']?\s+push\b|\bsteamcmd\b.*\+run_app_build\b", re.I)
SEND = re.compile(r"\b(?:sendmail|send-mailmessage|smtplib\.smtp\w*|api\.resend\.com/emails|api\.sendgrid\.com)\b", re.I)


def allowed(name: str, command: str) -> bool:
    return os.environ.get(name) == "1" or bool(re.search(name + r"""\s*=\s*["']?1\b""", command, re.I))


def check(command: str) -> str | None:
    """Raison du refus, ou None si la commande passe."""
    joined = re.sub(r"[`\\]\r?\n", " ", command)  # Commandes continuées sur plusieurs lignes.
    for part in re.split(r"&&|\|\||[;|\n]|(?<=\S)\s+&\s+(?=\S)", joined):
        if INFO.search(part):
            continue
        if GODOT.search(part) or GODOT_VAR.search(part):
            if not (re.search(r"\s--headless\b", part, re.I) and re.search(r"\s--audio-driver[\s=]+[\"']?dummy\b", part, re.I)):
                return ("Godot doit tourner sans fenêtre ni son : ajouter --headless --audio-driver Dummy. "
                        "Godot 4 n'a plus --no-window ; pour une image rendue, passer par tools/pipeline/hidden_desktop.ps1.")
        if UNITY.search(part) and not re.search(r"\s-batchmode\b", part, re.I):
            return "Unity doit tourner sans fenêtre : ajouter -batchmode (et -nographics si aucune image n'est rendue)."
        if UNREAL.search(part):
            if not (re.search(r"\s-nullrhi\b", part, re.I) and re.search(r"\s-nosound\b", part, re.I) and re.search(r"\s-unattended\b", part, re.I)):
                return ("Unreal Engine doit tourner sans fenêtre ni son : utiliser tools/pipeline/unreal_run.py "
                        "(ou UnrealEditor-Cmd avec -NullRHI -NoSound -Unattended).")
        if EXPORT.search(part) and not allowed("ALLOW_EXPORT", command):
            return "Export bloqué : attendre la demande explicite de l'utilisateur, puis ALLOW_EXPORT=1."
        if PUBLISH.search(part) and not allowed("ALLOW_PUBLISH", command):
            return "Mise en ligne bloquée : attendre la demande explicite de l'utilisateur, puis ALLOW_PUBLISH=1."
        if SEND.search(part) and not allowed("ALLOW_LIVE_SEND", command):
            return "Envoi bloqué : préparer un brouillon, l'utilisateur valide et envoie."
    return None


def main() -> None:
    try:
        payload = json.loads(sys.stdin.buffer.read().decode("utf-8-sig"))
    except ValueError:
        payload = {}
    call = payload.get("toolCall")
    if call is not None:  # Antigravity
        args = call.get("args") or {}
        reason = check(str(args.get("CommandLine") or args.get("command") or ""))
        print(json.dumps({"decision": "deny", "reason": reason} if reason else {"decision": "allow"}))
        return
    reason = check(str((payload.get("tool_input") or {}).get("command") or ""))
    if reason:  # Claude Code. Sans refus, ne rien dire : les permissions habituelles s'appliquent.
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                                 "permissionDecisionReason": reason}}))


if __name__ == "__main__":
    main()
