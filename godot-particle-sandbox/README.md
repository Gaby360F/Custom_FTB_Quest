# Particle Sandbox — étape 1

Ce dossier contient un mini-projet **Godot 4** original, inspiré des sandbox de particules comme Spike’s Particle Sandbox. Il ne réutilise ni son code ni ses assets.

## Ce que fait cette première étape

Un émetteur de particules apparaît en haut de l’écran. Il produit de petites particules bleues qui tombent ensuite grâce à la gravité.

C’est volontairement très simple : une scène, une texture et aucun script pour l’instant.

## Ouvrir et tester le projet

1. Installer **Godot 4** dans sa version standard. La version .NET n’est pas nécessaire pour cette étape.
2. Dans Godot, choisir **Importer** et sélectionner le fichier `project.godot` de ce dossier.
3. Ouvrir la scène `scenes/main.tscn`.
4. Cliquer sur **Exécuter le projet** ou appuyer sur **F5**.

## Explication des nœuds

- **Main** : la racine de la scène. Tous les autres éléments en sont enfants.
- **Background** : un `ColorRect` qui dessine le fond sombre.
- **Title** et **Hint** : deux `Label` pour afficher du texte.
- **Particles** : un `CPUParticles2D`. C’est lui qui crée et fait bouger les particules.

Nous utilisons `CPUParticles2D` parce que ses réglages sont plus simples à comprendre pour débuter que ceux de `GPUParticles2D`.

## Réglages importants

- **amount** : nombre maximal de particules vivantes simultanément.
- **lifetime** : durée de vie d’une particule, en secondes.
- **preprocess** : simule déjà quelques secondes au démarrage pour éviter un écran vide au début.
- **emission_sphere_radius** : taille de la zone d’où les particules apparaissent.
- **direction** et **spread** : direction initiale et dispersion des particules.
- **gravity** : accélération appliquée aux particules. Ici, `(0, 90)` les attire vers le bas.
- **initial_velocity_min** et **initial_velocity_max** : vitesse initiale minimale et maximale.
- **scale_amount_min** et **scale_amount_max** : taille minimale et maximale.
- **texture** : forme affichée pour chaque particule. Le cercle blanc est recoloré en bleu par **color**.

## Prochaine étape

Ajouter un petit script pour déplacer l’émetteur avec la souris et produire une gerbe de particules lorsque l’on clique.
