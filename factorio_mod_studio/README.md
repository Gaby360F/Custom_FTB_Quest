# Factorio Mod Studio

Un studio de création de mods Factorio avec une interface texte intuitive (Textual TUI).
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

1. **Nouveau projet** : touche `n` sur le dashboard
2. **Ouvrir un projet** : bouton « Open » sur la carte du projet
3. **Ajouter un asset** : touche `a` ou bouton « + Add Asset »
4. **Parcourir les fichiers** : onglet « Detected Files » ou touche `b`
5. **Régénérer le code** : touche `r`

## Structure du code

```
factorio_mod_studio/
├── app.py              # Point d'entrée Textual
├── core/
│   ├── project.py      # Gestion des projets (création, chargement)
│   ├── assets.py       # Détection d'assets (images, sons)
│   ├── generator.py    # Génération du code Lua
│   └── templates.py    # Templates Lua pour chaque type d'asset
└── ui/
    ├── screens.py      # Écrans Textual (dashboard, éditeur, formulaires)
    └── widgets.py      # Widgets personnalisés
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
