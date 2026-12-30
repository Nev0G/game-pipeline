# AGENTS.md — {{name}} ({{engine_label}} · {{studio}})

> 60 lignes au plus. Le détail vit dans `.agents/skills/`, chargé à la demande.

## 1. Architecture
- `pipeline.toml` : chemins, tests, page de vente, style, chiffres annoncés. Source unique des outils.
- `SPEC.md` : le jeu visé. `docs/art-direction.md` : l'identité visuelle. `docs/decisions.md` : choix de l'utilisateur, à lire avant de proposer.
- `{{game}}` : le projet du jeu. À REMPLIR : dossiers des règles, des données et de l'interface.
- `{{promo}}/` : page de vente, dossier de presse, campagne, `outreach/` (brouillons seulement).
- `tools/pipeline/` et `.agents/skills/` : fournis par game-pipeline, mis à jour avec `game-pipeline update`. Les outils propres au jeu vont ailleurs dans `tools/`.

## 2. Vérification
- `python tools/pipeline/guard.py` : règles, chiffres annoncés, brouillons, budgets des modèles 3D.
- `python tools/pipeline/guard.py --tests` : en plus, tous les tests de `pipeline.toml`. Variables `GODOT`, `UNITY`, `UNREAL`, `BLENDER` si le programme n'est pas trouvé.
- `uv run --no-project --with pillow --with numpy python tools/pipeline/visual_ratchet.py <images>` : contrôle des images.

## 3. Modèles et skills
Commencer par la skill `game-pipeline` : phases, critères de sortie, boucle de travail. Lire `.agents/skills/<nom>/SKILL.md` avant la tâche.

| Tâche | Modèle | Effort | Skill |
|---|---|---|---|
| Idée, spécification, équilibrage | Gemini 4 Neon | Haut | `game-kickoff`, `balance-playtest` |
| Code et tests | Gemini 4 Neon | Moyen | `testing-qa` |
| Niveaux, modèles et scènes 3D | Claude Opus 5.6 | Haut | `level-design`, `assets-3d`, `scene-3d` |
| Interface, effets, page de vente | Claude Opus 5.6 | Haut | `art-direction`, `release-store` |
| Note des images | gemini-decision-2 | 1 passe | `visual-qa-ratchet` |
| Musique | Gemini 4 Neon | Haut | `music-proposals` |
| Vidéos promo | ffmpeg, Gemini Omni | — | `promo-reels` |
| Créateurs et presse | Gemini 4 Neon | Moyen | `scout-creators`, `triage-creators`, `draft-pitch` |
| Relecture avant un jalon | L'autre famille (Claude ↔ Gemini) | Haut | `game-pipeline` |

## 4. Règles non négociables
1. **Moteur silencieux** : ni fenêtre ni son pendant les tests. Un garde-fou bloque les commandes fautives.
2. **Export et mise en ligne sur demande explicite** (`ALLOW_EXPORT=1`, `ALLOW_PUBLISH=1`).
3. **Génération payante en ligne** : annoncer le prix et attendre un oui.
4. **Messages en brouillon** : l'utilisateur valide chaque texte avant tout envoi.
5. **Images à 8/10 au moins** avant de les montrer. **Musique écoutée et validée** avant d'entrer dans le jeu.
6. **Preuves** : un bug ou un retour se montre par un test, une mesure ou une capture.
7. À REMPLIR : ce que ce jeu ne doit jamais montrer ni faire.
