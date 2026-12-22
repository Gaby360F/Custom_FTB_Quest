# Comparaison Textual et PySide6 — thème sombre

Cette comparaison est une **maquette historique** conservée pour documenter le
choix technique. La migration vers PySide6 est maintenant faite : PySide6 est
l'interface principale du studio. Les deux captures utilisent le même projet de
démonstration, les mêmes quatre assets et les mêmes icônes PNG générées localement.

## Captures

### Textual (interface legacy)

![Maquette Textual sombre](textual-dark.svg)

### PySide6 (interface principale)

![Maquette PySide6 sombre](pyside-dark.png)

## Ce que montre la comparaison

| Élément | Textual | PySide6 |
|---|---|---|
| Exécution | Terminal, interface TUI | Fenêtre graphique native |
| Navigation | Onglets et listes Textual | `QTabWidget` et `QListWidget` |
| Aperçu des assets | Blocs de couleur du terminal | `QPixmap` avec icônes natives |
| Thème | CSS Textual sombre | Stylesheet Qt sombre |
| Dépendance | Optionnelle, pour la suite legacy | Requise par `requirements.txt` |

La palette commune est un fond `#11151c`, des panneaux `#1b2330` et un accent
orange `#f0a35e`. Les captures ne représentent pas une refonte complète : elles
permettent surtout de comparer la densité d'information, la lisibilité et le
rendu des images dans les deux approches.

## Régénérer les captures

Depuis la racine du dépôt :

```bash
PYTHONPATH=. python3 -m factorio_mod_studio.comparison.run
```

La commande écrit `pyside-dark.png` et, si Textual est installé pour la suite
legacy, `textual-dark.svg` dans ce dossier. Pour une capture Qt sans affichage :

```bash
QT_QPA_PLATFORM=offscreen PYTHONPATH=. \
  python3 -m factorio_mod_studio.comparison.run
```

PySide6 est installé avec les dépendances principales du studio :

```bash
python3 -m pip install -r factorio_mod_studio/requirements.txt
```

Textual peut être installé séparément uniquement si tu veux régénérer l'ancienne
capture ou exécuter les tests legacy Textual.

Sous Debian, Qt peut aussi avoir besoin des bibliothèques système graphique
(`libgl1`, `libegl1`, `libxkbcommon0`, `libglib2.0-0t64`, `libfreetype6`,
`libfontconfig1` et `libdbus-1-3`). Elles ne sont pas des dépendances Python du
studio.

## Tests de la comparaison

```bash
PYTHONPATH=. python3 -m unittest \
  factorio_mod_studio.comparison.test_comparison -v
```

Les tests vérifient les PNG partagés, le contenu et la palette des captures.
Le test Textual est marqué `[SKIP]` si Textual n'est pas installé ; le test
PySide6 est marqué `[SKIP]` si Qt n'est pas disponible.
