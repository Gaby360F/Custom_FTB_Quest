# Factorio Mod Studio

Un studio de création de mods Factorio avec une interface graphique intuitive (PySide6 / Qt).
Conçu pour les débutants en modding Factorio — génères du code Lua/JSON valide qui
funcionne dans le jeu sans modification.

## Installation

```bash
pip install -r requirements.txt
```

## Lancement

```bash
python -m factorio_mod_studio
# ou avec un dossier de projets personnalisé :
python -m factorio_mod_studio /chemin/vers/mes/mods
```

Par défaut, les projets sont créés dans `~/factorio-mods/`.

## Interface PySide6

Le lanceur principal ouvre une fenêtre Qt avec quatre thèmes disponibles :
sombre, clair, sombre haut contraste et clair haut contraste. Le tableau de
bord liste les projets ; le double-clic ouvre un projet et sa liste d'assets.
Les formulaires sont générés depuis les types d'assets, avec des champs
spécifiques et des boutons de sélection de fichiers. La page projet propose
**Modifier** pour rouvrir un asset avec ses valeurs actuelles et mettre à jour
le Lua sans changer son identifiant. Le bouton **Importer un template du jeu de
base** remplit les champs du type courant à partir d'un prototype Factorio.
La boîte de création affiche aussi un **Aperçu** actualisé avec le nom, le type
et l'image choisis. Les champs de recettes et technologies ont un **éditeur
visuel** avec recherche d'assets, icônes, quantités et glisser-déposer. Les
animations peuvent être prévisualisées frame par frame et extraites en PNG.
Un bouton **Insérer un snippet Lua** propose des exemples pour les machines,
les monstres, les recettes et le code général. Les menus de catégories de craft
affichent d'abord les catégories du jeu de base, puis les options du projet.
Le bouton **＋ Option** ajoute une catégorie personnalisée dans
`.fms_project.json` et génère son prototype `recipe-category`. La case
**Fabricable à la main** ajoute la catégorie aux contrôleurs du personnage dans
le Lua généré (Factorio exige aussi l'absence d'ingrédients ou produits fluides).

Les icônes, pictures et animations sont affichées avec `QPixmap`, ce qui permet
de charger aussi les JPEG, WebP et autres formats pris en charge par Qt. Le
bouton **Viewer** affiche les images natives à gauche et les tests en temps réel
à droite. Le code Lua est sélectionnable, copiable et coloré.

## Thèmes

Ouvre **Paramètres → Thème** pour choisir **Sombre**, **Clair**, **Sombre —
haut contraste** ou **Clair — haut contraste**. Le choix est enregistré dans les
préférences et appliqué immédiatement à l'interface Qt, aux aperçus et à la
coloration syntaxique Lua, y compris dans les fenêtres déjà ouvertes.

## Traduction JSON

Ouvre **Settings → Langue** pour choisir **Français** ou **English**. La langue
est enregistrée dans les préférences et appliquée à l'interface sans redémarrage.
Les traductions sont des fichiers JSON plats dans `factorio_mod_studio/i18n/` :
`fr.json` et `en.json`. Le chargeur `core/i18n.py` vérifie leur format, utilise
l'anglais comme fallback et conserve la clé si une traduction manque.

## Guide intégré

Le bouton **Guide** du tableau de bord (ou de la page projet) ouvre un guide
hors ligne avec un sommaire et des sections en français ou en anglais : création
d'un projet, assets et templates, images/animations, validation, export et
paramètres. Il ne nécessite aucune connexion internet.

Sous Debian, si Qt signale une bibliothèque graphique absente, installe les
dépendances système habituelles de Qt (`libgl1`, `libegl1`, `libxkbcommon0`,
`libglib2.0-0t64`, `libfreetype6`, `libfontconfig1` et `libdbus-1-3`).

## Fonctionnalités

### Système de projets
- Crée la structure standard d'un mod Factorio :
  - `info.json` (métadonnées)
  - `data.lua` (données du jeu)
  - `data-final-fixes.lua`
  - `settings.lua`
  - `locale/en/<mod>.cfg` (localisation)
  - `graphics/icons/`, `graphics/entities/`, `sounds/`

### Types d'assets supportés
| Type | Description |
|------|-------------|
| `item` | Objet simple (ressource, munition...) |
| `tool` | Outil avec durabilité |
| `ammo` | Munition avec catégorie et propriétés Factorio |
| `recipe` | Recette de craft |
| `technology` | Technologie de recherche |
| `entity` | Machine / bâtiment |
| `item_group` | Onglet personnalisé dans l'inventaire |

### Détection d'assets
Le programme scanne automatiquement le dossier du projet pour détecter :
- Les images (PNG, JPG) → suggere leur usage (icône, entité, etc.)
- Les sons (OGG, WAV, MP3)

Les fichiers détectés apparaissent dans l'onglet « Detected Files ».

### Génération de code
Le code Lua est généré automatiquement à chaque ajout/modification d'asset.
Le mod généré est **prêt à l'emploi** dans Factorio 2.0.

## Utilisation

L'interface est **entièrement utilisable à la souris** :
- **Double-clic sur un projet** (ou bouton **Open**) → ouvre le projet
- **Clic sur « + New Project »** → formulaire de création de mod
- **Clic sur une ligne d'asset** → aperçu natif de l'icône ; **Details / Code** ouvre le Lua
- **Clic sur « + Add Asset »** → formulaire d'ajout avec **page de configuration par type** :
  - *Item / Outil* : subgroup, order, taille de stack, durabilité (outil)
  - *Recette* : catégorie, énergie, activée ou non, ingrédients et résultats (`nom:quantité, ...`)
  - *Technologie* : prérequis/liens, **fioles** (science packs `pack:quantité, ...`), nombre d'unités, temps, déblocages (`unlock-recipe:recette, ...`), position
  - *Entité / Machine* : type d'entité, image dans le monde (optionnel), **taille en tuiles (largeur × hauteur)** — le studio dimensionne le collision box et redimensionne les placeholders icône/picture en conséquence (1 tuile = 32 px), **animation de fonctionnement automatique** (2 frames, ou image d'animation custom + nombre de frames), catégories de craft acceptées, vitesse, consommation d'énergie, minable, etc.
  - *Monstre* : prototype `unit` (like biter) — points de vie, vitesse, vision, dégâts/portée/rechargement d'attaque, animation de course automatique ou custom

**Machines et monstres** ont un champ **« Code Lua personnalisé »** (zone multiligne) : le code y écrit est ajouté à la fin du bloc généré dans `data.lua` (spawner `unit-spawner`, modification `data.raw`, etc.). Pour du comportement/script de spawn avancé, ajoute aussi un `control.lua` à la racine du mod (édition full custom).

Le sélecteur de types **sépare chaque type** : 📦 Item, 🔧 Outil, 🗂️ Groupe d'items, ⚗️ Recette, 🔬 Technologie, 🏭 Entité / Machine, 👹 Monstre.

**Voir le code d'un asset** : clique sur **Details / Code** ou fais un double-clic sur une ligne. Le code Lua s'affiche dans une zone **sélectionnable**, avec un bouton **Copy code** pour le copier dans le presse-papiers.

**Coloration syntaxique Lua** : les zones de code Qt utilisent un colorateur Lua natif dont les couleurs suivent le thème actif. L'ancienne coloration tree-sitter reste disponible dans l'interface legacy Textual.

**Déploiement** : bouton **Deploy** dans l'éditeur de projet. Choisis le dossier mods de Factorio (pré-rempli avec `~/.factorio/mods` sous Linux, `%APPDATA%/Factorio/mods` sous Windows) : le dossier du mod y est copié, ou **mis à jour** s'il existe déjà. Les métadonnées du studio ne sont pas copiées.

**Images manquantes** : Factorio exige une icône pour chaque item et une picture pour chaque entité. Si tu n'en fournis pas, le studio génère automatiquement un **placeholder damier violet/noir (style Minecraft)** dans `graphics/icons/placeholder.png` et `graphics/entities/placeholder.png`, référencés dans le Lua généré — le mod charge donc toujours dans le jeu. Les dimensions des images personnalisées sont lues automatiquement.
  - *Groupe d'items* : order + icône
  - Les valeurs invalides sont rejetées avec un message d'erreur explicite
- **Browse Files** : double-clic sur un fichier (ou **Copy Factorio path**) pour copier son chemin `__mod/chemin` dans le presse-papiers
- Les listes et formulaires Qt gèrent naturellement le défilement et le redimensionnement

La navigation principale se fait à la souris ; les anciens raccourcis Textual sont documentés dans la suite legacy.

## Structure du code

```
factorio_mod_studio/
├── app.py              # Point d'entrée PySide6
├── legacy/             # Ancienne interface Textual et viewer legacy
│   ├── app.py
│   ├── screens.py
│   ├── viewer.py
│   └── ...
├── i18n/
│   ├── en.json         # Traduction anglaise
│   └── fr.json         # Traduction française
├── core/
│   ├── i18n.py         # Chargeur JSON des langues
│   ├── guide.py        # Contenu du guide intégré
│   ├── themes.py       # Palettes clair, sombre et haut contraste
│   ├── visual.py       # Édition visuelle des listes recipe/technology
│   ├── crafting.py     # Catégories de craft et craft manuel
│   ├── snippets.py     # Bibliothèque de snippets Lua
│   ├── factorio_assets.py # Index Factorio avec cache
│   ├── base_templates.py  # Templates du jeu de base pour tous les types
│   ├── lua_lite.py     # Lecture des littéraux Lua des prototypes
│   ├── prototype_config.py # Conversion des prototypes en champs du studio
│   ├── project.py      # Gestion des projets (création, chargement)
│   ├── assets.py       # Détection d'assets (images, sons)
│   ├── generator.py    # Génération du code Lua
│   └── templates.py    # Templates Lua pour chaque type d'asset
└── ui/
    ├── pyside_app.py   # Fenêtre principale Qt
    ├── pyside_dialogs.py # Projets, assets, préférences et navigateur Factorio
    ├── pyside_list_editor.py # Listes visuelles recipe/technology
    ├── pyside_crafting.py # Menus des catégories de craft
    ├── pyside_animation_editor.py # Spritesheets et extraction des frames
    ├── pyside_snippets.py # Navigateur de snippets Lua
    ├── pyside_guide.py # Guide intégré Qt
    └── pyside_tools.py # Outils projet et viewer d'images Qt
```

## Exemple de mod généré

Un mod « mon-mod » avec un item « cuivre-brut » produit :

**data.lua :**
```lua
data:extend({
  {
    type = "item",
    name = "mon-mod-cuivre-brut",
    localised_name = { "item-name.mon-mod-cuivre-brut" },
    subgroup = "raw-material",
    order = "a",
    stack_size = 50,
    localised_description = { "item-description.mon-mod-cuivre-brut" },
  }
})
```

**locale/en/mon-mod.cfg :**
```
[item-name]
mon-mod-cuivre-brut=Cuivre Brut

[item-description]
mon-mod-cuivre-brut=Du cuivre brut
```

## Pour aller plus loin (full custom)

Les fichiers `data.lua`, `data-final-fixes.lua` et `settings.lua` sont des fichiers
standard Factorio. Vous pouvez les éditer manuellement pour du contrôle total.
Le studio régénère `data.lua` à chaque modification d'asset via l'UI — pour figer
le code, supprimez le fichier `.fms_project.json` du projet.

## Documentation Factorio

- [Modding docs officiel](https://lua-api.factorio.com/)
- [Tutoriel de modding](https://wiki.factorio.com/Modding)

## Tests

`test_all` réunit le moteur, l'interface legacy Textual et les **22 tests
PySide6** (143 tests au total) :

```bash
python -m factorio_mod_studio.test_all
python -m factorio_mod_studio.test_all --verbose
python -m factorio_mod_studio.test_all --live
```

En mode `--live`, les fenêtres Textual et PySide6 s'ouvrent sur un bureau
interactif pendant les tests. Le terminal d'origine reçoit les résultats
colorés en temps réel ([RUN], [PASS], [FAIL], [SKIP]). Si aucun terminal ou
affichage n'est disponible, les interfaces passent en mode headless pour
permettre quand même l'exécution des tests.

La suite Qt peut aussi être lancée seule en offscreen :

```bash
QT_QPA_PLATFORM=offscreen python -m unittest factorio_mod_studio.test_pyside -v
```

Les tests souris Textual legacy restent dans `test_mouse.py`. Si Textual est
absent, ses tests sont ignorés ; si PySide6 est absent, les tests `[PYSIDE]`
sont ignorés avec une explication.

## Validation graphique des assets

```bash
python -m factorio_mod_studio.validate <dossier_du_mod>
```

Vérifie les assets **comme Factorio les chargera** (module `core/validator.py`
qui utilise la config finale du générateur) :
- **Textures (icônes)** : fichier présent, PNG valide, `icon_size` cohérent
- **Pictures et animations (sprite sheets)** : géométrie des frames
  (largeur/hauteur par frame, `line_length`, `direction_count`)
- **Interface machine** : icône + picture obligatoires, catégories de craft
  cohérentes avec les recettes du mod

Rapport `[OK]` / `[WARN]` / `[ERROR]` coloré, code de sortie `1` en cas d'erreur.

Dans l'interface, clique sur une ligne d'asset puis bouton **Tester** : la
validation graphique est exécutée pour **cet asset seul** (`validate_asset`),
avec le résultat coloré affiché dans la fenêtre ([OK] vert, [ERROR] rouge,
[WARN] jaune).

## Viewer graphique Qt

Dans la page d'un projet, sélectionne un asset puis clique sur **Viewer** :
la fenêtre Qt affiche **l'icône, la picture et les frames d'animation avec
QPixmap** à gauche, et **les tests en temps réel** à droite. Qt charge
nativement les images PNG, JPEG, WebP et les autres formats pris en charge.
L'ancien viewer Textual (`python -m factorio_mod_studio.viewer ...`) reste
disponible pour la suite legacy.

## Coloration syntaxique Lua

La nouvelle interface Qt utilise `LuaHighlighter`, intégré à `pyside_common.py`.
Les paquets `tree-sitter` et `tree-sitter-lua` restent dans `requirements.txt`
pour l'ancienne interface Textual et ses tests de coloration.

## Outils projet (bouton **Tools**)

Le menu **Tools** de l'éditeur de projet donne accès à huit aides :

- **Validation complète** : en plus des textures et animations, le studio
  vérifie `info.json`, les locales, les références entre assets du mod et la
  syntaxe Lua. Si `luac` est installé, il fait une vraie vérification syntaxique ;
  sinon un contrôle des délimiteurs/chaînes est utilisé et un avertissement
  l'explique. La commande `python -m factorio_mod_studio.validate <dossier>`
  utilise aussi ce rapport complet.
- **Presets** : `production_chain` crée une chaîne cuivre complète
  (extracteur, assembleur, recettes, technologie) et `defensive_base` crée
  une machine, une récompense craftable, une technologie et deux ennemis avec
  butin. Les références sont générées avec le préfixe du projet.
- **Settings & locales** : édite `settings.lua`, la locale anglaise et une
  locale française facultative. La syntaxe Lua, les clés obligatoires et les
  doublons sont validés avant toute écriture. Les traductions custom sont
  conservées quand de nouveaux assets sont régénérés.
- **Export ZIP** : incrémente la version (`patch`, `minor` ou `major`),
  ajoute une entrée dans `CHANGELOG.md` et produit un ZIP Factorio avec un
  dossier racine `<nom-du-mod>/`, sans les métadonnées du studio.
- **Balance** : calcule le temps de craft effectif, la production par minute,
  la consommation en kW, le temps de recherche et le DPS des ennemis
  (60 ticks/seconde), avec des avertissements pour les configurations invalides.
- **Documentation** : génère un README Markdown listant tous les assets,
  recettes, technologies, machines et ennemis. Un README personnalisé n'est
  jamais écrasé : le contenu généré va alors dans `MOD_DOCUMENTATION.md`.

Les tests correspondants font partie de `test_all.py`, y compris les parcours
souris du menu Tools.

## Graphe de dépendances, import et sauvegardes

- **Dependency graph** (menu **Tools**) : arbre visuel cliquable reliant les
  items, recettes, machines, technologies et butin des ennemis. Les relations
  `ingredient`, `result`, `machine`, `prerequisite`, `unlock` et `loot` sont
  affichées ; les prototypes du jeu de base et les références manquantes sont
  identifiable. Un asset du mod peut être ouvert depuis le graphe.
- **Import d'un mod existant** (bouton **+ Import**) : copie un
  dossier Factorio contenant `info.json` dans les projets. Le `data.lua`
  d'origine est conservé dans `custom-data.lua` et chargé par un `require` ;
  les assets Studio peuvent ensuite être ajoutés sans supprimer ce Lua. Les
  locales importées sont conservées.
- **Backups & restore** (menu **Tools**) : crée une archive ZIP complète,
  `.fms_project.json` inclus. La restauration peut produire un nouveau dossier
  ou remplacer le projet après avoir créé automatiquement une sauvegarde de
  sécurité. Les chemins d'archive dangereux (`..`, chemins absolus) sont
  refusés.

Ces fonctions ont leurs tests cœur et UI dans `test_all.py`.

## Presets complets et assets du jeu de base

Les templates complets sont dans **Tools → Apply a ready-made preset** :
`production_chain` (chaîne cuivre complète) et `defensive_base` (machine,
récompense, technologie et ennemis avec butin).

Pour créer une recette avec les ressources du jeu de base :
1. Ouvre **Settings** sur le dashboard et indique le dossier
   de données Factorio, par exemple `/opt/factorio/data`,
   `/usr/share/factorio/data` ou le dossier `data/base` de ton installation.
   Les préférences sont enregistrées dans la configuration utilisateur. Clique
   **Vérifier** : le studio indexe les prototypes et affiche aussi le nombre
   d'items trouvés. Les arborescences `data/base` des installations Factorio sont
   prises en charge.
2. Dans **Add Asset**, choisis le type **Recette**, puis clique
   **Base game assets**.
3. Recherche un nom, filtre le type, sélectionne une ligne pour afficher son
   icône avec `QPixmap`, puis choisis **Ingrédients**, **Résultats** ou **Fioles**
   avant **Use selected**. Le nom est inséré au format `nom:1` dans le formulaire.

Pour un **item ou un outil**, le bouton **Template item du jeu de base** permet
au contraire de créer un nouvel asset à partir d'un prototype : l'icône est
copiée dans le projet et les champs utiles (`subgroup`, `order`, `stack_size`,
flags/carburant...) sont préremplis. Le scanner met en cache les résultats dans
le dossier cache utilisateur et ne reparse les Lua que lorsque les fichiers
Lua/PNG changent. Il ne lance pas Factorio et ne modifie pas l'installation.

## Comparaison visuelle Textual / PySide6

Une maquette historique en thème sombre compare les deux approches avec les
mêmes données et les mêmes icônes. PySide6 est maintenant l'interface principale ;
Textual est conservé uniquement pour la comparaison et les tests legacy :
[voir la comparaison et les captures](docs/dark-comparison/README.md).

Pour régénérer les captures :

```bash
PYTHONPATH=. python3 -m factorio_mod_studio.comparison.run
```
