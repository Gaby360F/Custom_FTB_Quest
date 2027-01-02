# Pixel Sandbox — étape 1

Ce dossier contient un mini-projet **Godot 4** original, inspiré des sandbox de particules comme Spike’s Particle Sandbox. Il ne réutilise ni son code ni ses assets.

## Ce que fait cette première étape

Quatre petits carrés physiques tombent à cause de la gravité. Ils collisionnent avec le sol, les murs et entre eux.

C’est volontairement très simple : une scène et aucun script pour l’instant. Chaque pixel est un vrai objet de la physique 2D, pas une particule visuelle sans collision.

## Ouvrir et tester le projet

1. Installer **Godot 4** dans sa version standard. La version .NET n’est pas nécessaire pour cette étape.
2. Dans Godot, choisir **Importer** et sélectionner le fichier `project.godot` de ce dossier.
3. Ouvrir la scène `scenes/main.tscn`.
4. Cliquer sur **Exécuter le projet** ou appuyer sur **F5**.

## Explication des nœuds

- **Main** : la racine de la scène. Tous les autres éléments en sont enfants.
- **Background** : un `ColorRect` qui dessine le fond sombre.
- **Pixel1 à Pixel4** : des `RigidBody2D`. Ce sont des objets physiques qui sont affectés par la gravité et les collisions.
- **Collision** : un `CollisionShape2D` enfant de chaque pixel. C’est la forme invisible que le moteur physique utilise pour détecter les collisions.
- **Visual** : un `ColorRect` enfant de chaque pixel. C’est le carré coloré de 16 × 16 pixels que l’on voit à l’écran.
- **Floor**, **WallLeft** et **WallRight** : des `StaticBody2D`. Ce sont des objets physiques fixes qui ne tombent pas, mais avec lesquels les pixels peuvent collisionner.
- **Title** et **Hint** : deux `Label` pour afficher du texte.

## Réglages importants

- **RectangleShape2D** avec `size = Vector2(16, 16)` : la collision de chaque pixel est un carré de 16 × 16 pixels.
- **gravity_scale = 0.35** : réduit la gravité pour que la chute soit plus lente et plus facile à observer.
- **physics_material_override** : applique les réglages de **friction** et de **rebond** aux collisions.
- **StaticBody2D** : utilisé pour le sol et les murs, car ils doivent rester fixes.

## Pourquoi pas `CPUParticles2D` ?

`CPUParticles2D` sert à afficher des particules visuellement sans créer un corps physique indépendant pour chacune. Ici, chaque pixel doit avoir sa propre collision et réagir physiquement aux autres objets ; `RigidBody2D` est donc le nœud adapté.

## Prochaine étape

Ajouter un petit script pour créer un nouveau pixel physique à l’endroit où l’on clique avec la souris.
