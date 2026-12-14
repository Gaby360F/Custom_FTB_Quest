# Pack de quêtes FTBQuests — « Usine & Ciel » (Create 1.21.1)

Progression type **Create: Above and Beyond** pour ton modpack 1.21.1 NeoForge
(Create 6, TFMG, Crafts & Additions, Aeronautics, Power Loader, Connected,
Sophisticated Storage/Backpacks, Storage Drawers, FTB Quests).

## Installation

Copie le contenu de ce dossier `quests/` dans :

```
<instance>/config/ftbquests/quests/
```

(colle `chapters/`, `reward_tables/`, `chapter_groups.snbt` et `data.json`).

En jeu : `/ftbquests editing_mode` pour ajuster, puis `/ftbquests reload`.

## Structure — 7 chapitres, 60 quêtes, dépendances en chaîne

| # | Chapitre | Contenu |
|---|----------|---------|
| 0 | Bienvenue dans l'Usine | Andésite, alliage andésite, rouages, roue hydraulique, moulin |
| 1 | Les Fondations Mécaniques | Presse, creuset, malaxeur, brûleur à blaze, broyage, zinc, laiton |
| 2 | L'Âge du Laiton | Artisan mécanique, assemblage séquencé, bras, déployeur, fluides, vapeur, trains |
| 3 | L'Ère Industrielle (TFMG) | Cokerie, créosote, fer industriel, acier, béton, moteur à combustion, pétrole |
| 4 | Logistique & Stockage | Sac à dos sophistiqué, upgrades, coffres sophistiqués, tiroirs, stock ticker, item gates |
| 5 | L'Électrification (Crafts & Additions) | Fils de cuivre/or, moteur, alternateur, accumulateurs, laminoir, interface portable |
| 6 | Vers les Cieux | Palier physique, dirigeable, chunk loader, générateur de grille, usine volante, quête finale |

Chaque quête dépend des précédentes (`dependencies`), et chaque chapitre se
termine par une quête « Passerelle » (tâche checkmark) requise par la première
quête des chapitres suivants : impossible de sauter les étapes.

Récompenses : XP, items, deux tables de butin (`Coffre du bricoleur`,
`Trésor de l'industriel`) et des récompenses au choix sur les jalons.

## ⚠️ IDs à vérifier en jeu (EMI/JEDI)

Les IDs des addons évoluent selon les versions. Vérifie surtout :

- `create_aeronautics:physics_bearing` et `create_aeronautics:airship` (Aeronautics 0.7)
- `create_power_loader:chunk_loader` / `grid_generator`
- `sophisticatedstorage:wooden_chest` et les upgrades de tier
- `tfmg:creosote`, `tfmg:concrete`, `tfmg:pumpjack`, `tfmg:combustion_engine`

Si un ID diffère, édite la ligne `item:` de la tâche correspondante dans le
chapitre concerné (ou remplace l'objet de la quête en mode édition).

Note : ta modlist contient deux versions de Create Connected
(`1.2.4-mc1.20.1` **et** `1.3.4-mc1.21.1`) — ne garde que celle pour 1.21.1.
