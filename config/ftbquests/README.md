# Pack de quêtes FTBQuests — « Usine & Ciel » (Create 1.21.1)

Progression type **Create: Above and Beyond** pour ton modpack 1.21.1 NeoForge
(Create 6, TFMG, Crafts & Additions, Aeronautics, Power Loader, Connected,
Sophisticated Storage/Backpacks, Storage Drawers, FTB Quests).

## Installation

Copie le contenu de ce dossier `quests/` dans :

```
<instance>/config/ftbquests/quests/
```

(colle `chapters/`, `reward_tables/`, `lang/` et `data.snbt`).

### Mise à jour depuis une version précédente (important)

Si tu avais déjà installé l'ancienne version du pack, des fichiers parasites
(`Unnamed`, fichiers nommés par ID hexadécimal) ont pu s'accumuler. Avant de
mettre à jour :

1. Ferme le jeu.
2. Supprime **tout** le contenu de `config/ftbquests/quests/`.
3. Copie la nouvelle version (ou `git pull` + `git clean -fd config/ftbquests/quests` si le dossier est lié au dépôt).
4. Relance le jeu : plus aucune duplication (le pack est au format natif FTBQuests 1.21.1, `version: 13`).

La progression des joueurs est stockée dans la sauvegarde du monde, pas dans
ce dossier : elle est conservée.

En jeu : `/ftbquests editing_mode` pour ajuster, puis `/ftbquests reload`.

## Structure — 8 chapitres, 70 quêtes, dépendances en chaîne

| # | Chapitre | Contenu |
|---|----------|---------|
| 0 | Bienvenue dans l'Usine | Andésite, alliage andésite, rouages, roue hydraulique, moulin |
| 1 | Les Fondations Mécaniques | Presse, creuset, malaxeur, brûleur à blaze, broyage, zinc, laiton |
| 2 | L'Âge du Laiton | Artisan mécanique, assemblage séquencé, bras, déployeur, fluides, vapeur, trains |
| 3 | L'Ère Industrielle (TFMG) | Cokerie, créosote, fer industriel, acier, béton, moteur à combustion, pétrole |
| 4 | Logistique & Stockage | Sac à dos sophistiqué, upgrades, coffres sophistiqués, tiroirs, stock ticker, item gates |
| 5 | L'Électrification (Crafts & Additions) | Fils de cuivre/or, moteur, alternateur, accumulateurs, laminoir, interface portable |
| 6 | Vers les Cieux | Palier physique, dirigeable, chunk loader, générateur de grille, usine volante, quête finale |
| 7 | Âge Nucléaire (Going Nuclear) | Caverne radioactive, yellowcake, centrifugeuses, réacteur BWR, boucle d'eau, salle de contrôle, retraitement, quête finale |

Chaque quête dépend des précédentes (`dependencies`), et chaque chapitre se
termine par une quête « Passerelle » (tâche checkmark) requise par la première
quête des chapitres suivants : impossible de sauter les étapes.

Récompenses : XP, items, deux tables de butin (`Coffre du bricoleur`,
`Trésor de l'industriel`) et des récompenses au choix sur les jalons.

## Correspondance des IDs (vérifiés dans les sources des mods)

- Create 6 : `train_station` → **`create:track_station`**, `train_controls` → **`create:controls`**
- TFMG 1.2.0 : fer industriel → **`tfmg:cast_iron_block`**, moteur à combustion → **`tfmg:regular_engine`**,
  pompe pétrolière = multibloc (`pumpjack_base` + `pumpjack_crank` + `pumpjack_hammer`)
- Create Connected 1.3.x : `item_gate` supprimé → quête remplacée par le **`item_silo`**
- Sophisticated Storage : coffre en bois = **`sophisticatedstorage:oak_chest`**
- Create Crafts & Additions : **`createaddition:modular_accumulator`** (l'ancien `accumulator` n'existe plus)
- Create Aeronautics (closed-source) : quêtes en tâches à cocher, à valider manuellement en jeu
