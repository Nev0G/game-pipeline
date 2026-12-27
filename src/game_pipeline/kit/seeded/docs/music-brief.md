# Brief des musiques — {{name}}

- **Univers et ambiance** : À REMPLIR
- **Morceaux voulus et moment où ils jouent** : À REMPLIR
- **Musique déjà en jeu, dont il faut se démarquer** (tempo, tonalité, timbres) : À REMPLIR
- **Interdit** : imiter ou citer une œuvre existante, télécharger un échantillon ou un MIDI.

## Fabrication
- Synthèse en Python avec `tools/pipeline/audio/synth.py`, importé sans le modifier.
- Écrire seulement dans `music_proposals/<morceau>/`. Aucun son joué sur le PC, aucune fenêtre. Rendu en moins d'une minute.
- OGG Vorbis stéréo 44,1 kHz, écrit par blocs de 8192 échantillons. Pic à 0,95 au plus.
- Boucle parfaite : un nombre entier de mesures, les queues de réverbération reviennent au début.

## Exigence
- Un vrai morceau : mélodie mémorable (motif, réponse, variation), forme A A' B A'' ou mieux, entrées et sorties d'instruments, un passage dépouillé.
- Jeu humain : vélocités, micro-décalages, timbres qui bougent.
- Mix : une voix principale à la fois, basse et grosse caisse séparées, aigus doux, médiums dégagés pour les effets du jeu.
- Au moins deux passes de correction après `tools/pipeline/audio_check.py`.

## Rendu
Titre, tempo, tonalité, forme avec les temps, fichiers, mesures, faiblesses connues.
