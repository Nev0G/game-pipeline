# game-pipeline

Le pipeline de création de jeux né sur OVER 21, à importer dans n'importe quel projet : Godot, Unity ou autre.
Il donne aux agents (Claude Code, Antigravity) les mêmes règles, les mêmes étapes et les mêmes contrôles à chaque jeu.

## Importer

Dans le dossier du jeu, neuf ou existant :

```powershell
uvx --from git+https://github.com/Nev0G/game-pipeline game-pipeline init
```

Puis demander à l'agent : « Applique la skill game-kickoff ».

Godot et Unity sont détectés, ainsi que le nom du jeu. Pour un dossier vide, ajouter `--engine godot` (ou `unity`, `other`) :
le projet du jeu ira dans `game/`. `--studio "Nom"` remplit le studio, `--dry-run` montre sans rien écrire.

Un fichier déjà présent (`AGENTS.md`, tests, `.claude/settings.json`…) n'est jamais écrasé.

**Mettre à jour** les skills et les outils :

```powershell
uvx --refresh --from git+https://github.com/Nev0G/game-pipeline game-pipeline update
```

Une skill ou un outil modifié dans le projet est gardé et signalé ; `--force` le remplace.

**Sans uv :** cloner ce dépôt, puis `python -m game_pipeline init C:\chemin\du\jeu` depuis son dossier `src`.
Il faut Python 3.11 ou plus récent.

## Ce qui est installé

| Fichier | Rôle | À qui |
|---|---|---|
| `pipeline.toml` | Tous les réglages : chemins, tests, style, chiffres annoncés, modèles | Projet |
| `AGENTS.md`, `CLAUDE.md` | Règles du projet, 60 lignes au plus | Projet |
| `SPEC.md`, `docs/` | Jeu visé, direction artistique, décisions, brief des musiques | Projet |
| `promo/` | Page de vente, dossier de presse, campagne, contacts | Projet |
| `<jeu>/tests/` | Tests des règles et test du singe (Godot seulement) | Projet |
| `.agents/skills/` | Les 12 skills | Pipeline |
| `tools/pipeline/` | Les outils | Pipeline |
| `.claude/settings.json`, `.agents/hooks.json` | Branchement du garde-fou | Ajout |

Les fichiers « Projet » sont créés une fois, puis vous appartiennent. Les fichiers « Pipeline » suivent les mises à jour.

## Les étapes

| Étape | Skill | On passe à la suite quand |
|---|---|---|
| 1. Idée | `game-kickoff` | `SPEC.md` est validé |
| 2. Boucle de jeu | `testing-qa` | Une partie se joue du début à la fin |
| 3. Équilibrage | `balance-playtest` | Les taux de victoire des bots sont mesurés |
| 4. Images, effets, sons | `art-direction`, `visual-qa-ratchet`, `music-proposals` | Images à 8/10, musiques validées à l'oreille |
| 5. Démo et page de vente | `release-store`, `promo-reels` | Les chiffres annoncés sont ceux du jeu |
| 6. Créateurs et presse | `scout-creators`, `triage-creators`, `draft-pitch` | Chaque message est validé |
| 7. Retours de joueurs | `balance-playtest` | Chaque remarque est mesurée |

`game-pipeline` est la skill d'entrée : elle contient cette carte et la boucle de travail.

## Les outils

| Commande | Effet |
|---|---|
| `python tools/pipeline/guard.py` | Contrôle les règles, les chiffres annoncés et les brouillons |
| `python tools/pipeline/guard.py --tests` | Lance aussi les tests, sans fenêtre, sans son, sauvegardes à l'abri |
| `python tools/pipeline/web_demo.py build` / `play` | Fabrique et essaie la démo navigateur (Godot) |
| `python tools/pipeline/verify_outreach.py` | Contrôle les contacts et les brouillons |
| `tools/pipeline/visual_ratchet.py` | Note les images (pixels, et Gemini avec `--ai`) |
| `tools/pipeline/audio_check.py` | Mesure une musique en boucle |
| `tools/pipeline/promo_reel.py` | Clip promo de 8 s à partir d'une image (payant) |
| `tools/pipeline/hidden_desktop.ps1` | Captures et vidéos du jeu sans fenêtre visible (Windows) |
| `tools/pipeline/art/`, `audio/synth.py` | Boîtes à outils pour dessiner et composer en Python |

Les commandes complètes sont en tête de chaque fichier. Si Godot ou Unity n'est pas dans le PATH, régler la variable
`GODOT` ou `UNITY` sur son exécutable. `GEMINI_API_KEY` sert à la note des images et aux clips.

## Le garde-fou

Avant chaque commande d'un agent, il bloque :

- Godot ou Unity avec une fenêtre ou du son ;
- un export sans `ALLOW_EXPORT=1`, une mise en ligne (butler, steamcmd) sans `ALLOW_PUBLISH=1` ;
- un envoi de mail sans `ALLOW_LIVE_SEND=1`.

C'est un filet contre les oublis, pas une barrière de sécurité : un agent peut le contourner.

## Skills utiles en complément

Elles viennent d'autres auteurs et ne sont pas copiées ici : `grill-me`, `code-review`, `diagnosing-bugs`, `tdd`,
`emil-design-eng`, `impeccable`. Le pipeline marche sans elles.

## Modifier le pipeline

- Skills et outils : `src/game_pipeline/kit/owned/`. Modèles de documents : `kit/seeded/`. Moteurs : `kit/engines/`.
- Augmenter `__version__` dans `src/game_pipeline/__init__.py`.
- Tester : `python -m unittest discover -s tests`.
