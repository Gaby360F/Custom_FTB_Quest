# Hybrid Pixel Sandbox — étape 1

Ce dossier contient un mini-projet **Godot 4** original, inspiré des sandbox de particules comme Spike’s Particle Sandbox. Il ne réutilise ni son code ni ses assets.

## Architecture hybride

Le projet combine deux systèmes :

- **La grille générale** gère les cellules vides, les solides fixes, les liquides et les gaz.
- **Chaque solide mobile** est un `RigidBody2D` avec sa propre grille locale de pixels et sa collision physique.

Le sol, les murs et la plateforme fixe utilisent des `StaticBody2D` pour que les solides mobiles collisionnent avec eux.

## Comportement des matériaux

- **Solide fixe** : reste à sa place et bloque les liquides et les gaz dans la grille générale.
- **Liquide** : tombe, glisse sur les côtés et peut échanger sa place avec un gaz.
- **Gaz** : monte, se disperse et peut traverser un liquide en échangeant sa place avec lui.
- **Solide mobile** : tombe grâce à la gravité, collisionne avec les décors et les autres solides mobiles, et déplace les liquides ou gaz situés sous sa zone.

## Mise à jour adaptative

La grille générale ne parcourt pas tous ses pixels à chaque frame :

- `active_cells` ne contient que les liquides et les gaz susceptibles de bouger.
- Après chaque mise à jour, seuls les voisins des cellules déplacées sont réactivés.
- Le rendu ne parcourt que les cellules occupées via `occupied`.
- La grille locale d’un `RigidBody2D` se déplace avec son corps ; ses pixels ne sont pas simulés un par un à chaque frame.

## Commandes

- **1** : sélectionner le solide fixe.
- **2** : sélectionner le liquide.
- **3** : sélectionner le gaz.
- **0** : sélectionner le vide.
- **Clic gauche ou glisser** : peindre le matériau sélectionné dans la grille générale.
- **Clic droit** : créer un solide mobile avec son `RigidBody2D` et sa grille locale.

## Ouvrir et tester le projet

1. Installer **Godot 4** dans sa version standard. La version .NET n’est pas nécessaire.
2. Dans Godot, choisir **Importer** et sélectionner `project.godot`.
3. Ouvrir `scenes/main.tscn` si nécessaire.
4. Appuyer sur **F5**.

## Fichiers principaux

- `scripts/main.gd` : crée la scène, les décors et les solides mobiles.
- `scripts/general_grid.gd` : simulation adaptive des solides fixes, liquides et gaz.
- `scripts/movable_solid.gd` : corps physique et grille locale d’un solide mobile.
- `scenes/main.tscn` : scène racine avec le script principal.

## Prochaines étapes possibles

- Générer automatiquement les collisions des solides fixes peints dans la grille générale.
- Permettre aux grilles locales des solides mobiles de se déformer ou de se briser.
- Ajouter la température, la viscosité, la densité et d’autres matériaux.
- Sauvegarder et charger une scène.
