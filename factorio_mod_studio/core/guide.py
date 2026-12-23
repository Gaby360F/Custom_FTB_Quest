"""Built-in, offline guide for the Factorio Mod Studio interface."""


_GUIDE = {
    "en": [
        {
            "id": "start",
            "title": "Getting started",
            "content": (
                "1. Click '+ New Project' on the dashboard.\n"
                "2. Choose an internal name and a display title.\n"
                "3. Factorio Mod Studio creates info.json, data.lua, settings.lua, "
                "locales and graphics folders automatically.\n\n"
                "Projects are stored in ~/factorio-mods by default. You can choose "
                "another folder when launching the program."
            ),
        },
        {
            "id": "assets",
            "title": "Assets and base-game templates",
            "content": (
                "Open a project and click '+ Add Asset'. Each asset type has its own "
                "configuration page: items, tools, ammo, recipes, technologies, machines "
                "and enemies. The preview updates while you edit the form. Select an "
                "existing asset and click Edit to change it without creating a duplicate.\n\n"
                "Choose 'Importer un template du jeu de base' for any asset type. Set the "
                "Factorio data folder in Settings first. The browser finds matching "
                "prototypes, copies their icon and fills the prototype fields. "
                "Recipe and technology lists also have a visual editor with icons, "
                "quantities and drag-and-drop. Lua snippet buttons provide beginner "
                "examples for machines, enemies and recipes. Crafting-category menus "
                "show base-game options first and save project-specific categories; "
                "hand-crafting recipes also update character crafting categories. "
                "The index is cached and refreshed when Lua or PNG files change."
            ),
        },
        {
            "id": "images",
            "title": "Images and animations",
            "content": (
                "Use PNG icons for best compatibility with Factorio. Qt can also "
                "preview JPEG and WebP images.\n\n"
                "Machines can use a picture, a construction size and an animation "
                "sprite sheet. If an image is missing, a placeholder is generated "
                "so the mod can still load. The animation editor previews frames and "
                "can extract them as PNG files. Select an asset and click Viewer to "
                "inspect its icon, picture and animation frames."
            ),
        },
        {
            "id": "validate",
            "title": "Validate, export and deploy",
            "content": (
                "Open Tools to run complete validation, apply a preset, edit settings "
                "and locales, export a versioned ZIP, calculate balance reports, "
                "generate documentation, inspect dependencies and create backups.\n\n"
                "Use Deploy to copy or update the mod in your Factorio mods folder. "
                "The destination defaults to ~/.factorio/mods on Linux."
            ),
        },
        {
            "id": "settings",
            "title": "Settings and language",
            "content": (
                "Settings contains the Factorio data folder, the interface language "
                "(French or English) and the color theme. Choose light, dark or a "
                "high-contrast variant; the theme also updates Lua syntax colors.\n\n"
                "Use Verify next to the folder to check that base-game prototypes and "
                "icons are readable before importing recipes or other asset templates."
            ),
        },
    ],
    "fr": [
        {
            "id": "start",
            "title": "Commencer",
            "content": (
                "1. Clique sur '+ Nouveau projet' dans le tableau de bord.\n"
                "2. Choisis un nom interne et un titre affiché.\n"
                "3. Le studio crée automatiquement info.json, data.lua, settings.lua, "
                "les locales et les dossiers graphics.\n\n"
                "Les projets sont enregistrés dans ~/factorio-mods par défaut. Tu peux "
                "choisir un autre dossier au lancement du programme."
            ),
        },
        {
            "id": "assets",
            "title": "Assets et templates du jeu de base",
            "content": (
                "Ouvre un projet et clique sur '+ Ajouter un asset'. Chaque type possède "
                "sa page de configuration : items, outils, munitions, recettes, "
                "technologies, machines et ennemis. L'aperçu se met à jour pendant "
                "la saisie. Sélectionne un asset existant et clique sur Modifier pour "
                "le changer sans créer de doublon.\n\n"
                "Choisis 'Importer un template du jeu de base' pour tout type d'asset. "
                "Configure d'abord le dossier Factorio dans Paramètres. Le navigateur "
                "trouve les prototypes correspondants, copie leur icône et remplit les "
                "champs du prototype. Les listes de recettes et technologies ont aussi "
                "un éditeur visuel avec icônes, quantités et glisser-déposer. Les boutons "
                "de snippets Lua fournissent des exemples pour les machines, monstres et recettes. "
                "Les menus de catégories affichent d'abord le jeu de base et sauvegardent "
                "les options du projet ; le craft manuel met aussi à jour les catégories du personnage. "
                "L'index est mis en cache et actualisé si les fichiers Lua "
                "ou PNG changent."
            ),
        },
        {
            "id": "images",
            "title": "Images et animations",
            "content": (
                "Utilise de préférence des icônes PNG pour Factorio. Qt peut aussi "
                "afficher des images JPEG et WebP.\n\n"
                "Les machines peuvent avoir une picture, une taille de construction "
                "et une animation en sprite sheet. Si une image manque, un placeholder "
                "est généré pour que le mod charge quand même. L'éditeur d'animation "
                "permet de voir les frames et de les extraire en PNG. Sélectionne un asset "
                "et clique sur Viewer pour voir son icône, sa picture et ses frames."
            ),
        },
        {
            "id": "validate",
            "title": "Valider, exporter et déployer",
            "content": (
                "Ouvre Outils pour lancer la validation complète, appliquer un preset, "
                "éditer settings et les locales, exporter un ZIP versionné, calculer "
                "des rapports de balance, générer la documentation, inspecter les "
                "dépendances et créer des sauvegardes.\n\n"
                "Utilise Déployer pour copier ou mettre à jour le mod dans ton dossier "
                "mods Factorio. Sous Linux, la destination est ~/.factorio/mods."
            ),
        },
        {
            "id": "settings",
            "title": "Paramètres et langue",
            "content": (
                "Les Paramètres contiennent le dossier de données Factorio, la langue "
                "de l'interface (français ou anglais) et le thème de couleurs. Choisis "
                "clair, sombre ou une variante haut contraste ; le Lua change aussi de palette.\n\n"
                "Clique sur Vérifier à côté du dossier pour contrôler que les prototypes "
                "et les icônes du jeu de base sont lisibles avant d'importer des recettes "
                "ou d'autres templates d'assets."
            ),
        },
    ],
}


def guide_sections(language: str = "en") -> list[dict]:
    return _GUIDE.get(language, _GUIDE["en"])
