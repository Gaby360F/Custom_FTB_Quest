# Comparaison Textual et PySide6 — thème sombre

Cette comparaison est une **maquette facultative**, pas une migration du studio.
L'application existante reste en Textual et ne change pas. Les deux captures
utilisent les mêmes projet de démonstration, les mêmes quatre assets et les
mêmes icônes PNG générées localement.

## Captures

### Textual (application existante)

![Maquette Textual sombre](textual-dark.svg)

### PySide6 (maquette facultative)

![Maquette PySide6 sombre](pyside-dark.png)

## Ce que montre la comparaison

| Élément | Textual | PySide6 |
|---|---|---|
| Exécution | Terminal, interface TUI | Fenêtre graphique native |
| Navigation | Onglets et listes Textual | `QTabWidget` et `QListWidget` |
| Aperçu des assets | Blocs de couleur du terminal | `QPixmap` avec icônes natives |
| Thème | CSS Textual sombre | Stylesheet Qt sombre |
| Dépendance | Déjà requise par le studio | Facultative, non ajoutée à `requirements.txt` |

La palette commune est un fond `#11151c`, des panneaux `#1b2330` et un accent
orange `#f0a35e`. Les captures ne représentent pas une refonte complète : elles
permettent surtout de comparer la densité d'information, la lisibilité et le
rendu des images dans les deux approches.

## Régénérer les captures

Depuis la racine du dépôt :

```bash
PYTHONPATH=. python3 -m factorio_mod_studio.comparison.run
```

La commande écrit `textual-dark.svg` et, si PySide6 est disponible,
`pyside-dark.png` dans ce dossier. Pour une capture Qt sans affichage :

```bash
QT_QPA_PLATFORM=offscreen PYTHONPATH=. \
  python3 -m factorio_mod_studio.comparison.run
```

PySide6 peut être installé séparément avec :

```bash
python3 -m pip install PySide6-Essentials
```

Sous Debian, Qt peut aussi avoir besoin des bibliothèques système graphique
(`libgl1`, `libegl1`, `libxkbcommon0`, `libglib2.0-0t64`, `libfreetype6`,
`libfontconfig1` et `libdbus-1-3`). Elles ne sont pas des dépendances Python du
studio.

## Tests de la comparaison

```bash
PYTHONPATH=. python3 -m unittest \
  factorio_mod_studio.comparison.test_comparison -v
```

Les tests vérifient les PNG partagés, le contenu et la palette de la capture
Textual, ainsi que la capture PySide6. Le test PySide6 est marqué `[SKIP]` si
PySide6 n'est pas installé ; il ne devient jamais une dépendance obligatoire.
