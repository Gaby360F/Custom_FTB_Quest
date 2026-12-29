# Firmware ATtiny1616

Contrôleur d’alimentation pour LattePanda Mu, écrit pour l’ATtiny1616 alimenté en 3,3 V. L’oscillateur interne 20 MHz est divisé par 2 pour obtenir une horloge CPU de 10 MHz, compatible avec cette tension.

## Compilation

Prérequis : `gcc-avr`, `avr-libc` et `binutils-avr`.

```sh
cd firmware/attiny1616
make
```

Le fichier `attiny1616_controller.hex` est produit dans ce dossier. Exemple de programmation avec `usbasp` :

```sh
avrdude -c usbasp -p attiny1616 -U flash:w:attiny1616_controller.hex:i
```

## Broches

| Signal | Broche | Configuration |
| --- | --- | --- |
| `PWR_BTN#` LattePanda Mu | PA1 | Open-drain : sortie basse pour appuyer, entrée pour relâcher |
| `PG_5V` | PA2 | Entrée, niveau haut = rail présent |
| `PG_3V3` | PA3 | Entrée, niveau haut = rail présent |
| `MAIN_REG_EN` | PA5 | Sortie active à l’état haut |
| Bouton PA6 vers GND | PA6 | Entrée avec pull-up interne, interruption frontale descendante en sleep |
| `PLTRST#` | PA7 | Entrée, niveau haut = hors reset |
| `SLS_S3` | PB5 | Entrée, niveau haut valide |
| APA102 CKI | PC0 | Sortie d’horloge logicielle |
| APA102 SDI | PC1 | Sortie de données logicielles |

L’APA102 est pilotée en bit-banging : sur l’ATtiny1616, PC0 est SCK en SPI matériel, mais PC1 est MISO et ne peut pas servir de MOSI.

## Comportement

- Au reset, une impulsion blanche faible de 60 ms est affichée, puis le contrôleur se met en power-down.
- Un appui sur PA6 réveille le contrôleur. `MAIN_REG_EN` est activé et l’attente de `PG_5V` et `PG_3V3` dispose d’un timeout de 1 s.
- PA1 est ensuite maintenu bas pendant 150 ms pour simuler un appui sur `PWR_BTN#`.
- Le démarrage est validé lorsque `PLTRST#` et `SLS_S3` sont tous deux hauts, avec un timeout de 15 s.
- En fonctionnement normal, la LED verte est faiblement allumée. Une perte des signaux power-good déclenche une erreur.
- Un appui court sur le bouton maintient PA1 bas au moins 150 ms, puis attend l’extinction avec un timeout de 30 s.
- Un maintien de 5 s force la procédure d’extinction. PA1 reste bas pendant l’attente des signaux bas, avec un timeout de 5 s.
- L’extinction est validée lorsque `PLTRST#` et `SLS_S3` sont tous deux bas. `MAIN_REG_EN` est ensuite coupé avant le retour en sleep.
- En cas d’erreur, PA1 est relâché, `MAIN_REG_EN` est coupé et la LED affiche en boucle la couleur et le nombre de clignotements de l’erreur. Une nouvelle pression sur PA6 éteint la LED et retourne en sleep.

### Couleurs des étapes

| Étape | Couleur |
| --- | --- |
| Impulsion de confirmation au reset | Blanche |
| Activation des régulateurs et attente de `PG_5V`/`PG_3V3` | Bleue |
| Impulsion de `PWR_BTN#` sur PA1 ou demande d’extinction | Orange |
| Attente de `PLTRST#` et `SLS_S3` au démarrage | Jaune |
| LattePanda démarré et fonctionnement normal | Verte |
| Extinction propre en cours | Magenta |
| Extinction forcée en cours | Rouge |
| Sleep ou extinction terminée | Éteinte |

Les couleurs d’erreur priment sur les couleurs des étapes pendant l’affichage d’un code d’erreur.

## Codes d’erreur

Le nombre de clignotements correspond au numéro du code.

| Code | Erreur | Couleur |
| --- | --- | --- |
| 1 | `PG_5V` et `PG_3V3` absents au timeout de 1 s | Rouge |
| 2 | `PG_5V` absent au timeout de 1 s | Orange |
| 3 | `PG_3V3` absent au timeout de 1 s | Jaune |
| 4 | `PLTRST#` non haut au timeout de démarrage | Magenta |
| 5 | `SLS_S3` non haut au timeout de démarrage | Cyan |
| 6 | `PLTRST#` non bas au timeout d’extinction | Bleu |
| 7 | `SLS_S3` non bas au timeout d’extinction | Violet |
| 8 | Perte de `PG_5V` en fonctionnement | Blanche |
| 9 | Perte de `PG_3V3` en fonctionnement | Orange clair |
| 10 | Perte simultanée de `PG_5V` et `PG_3V3` | Verte |

## Points matériels

- PA1 ne doit jamais être piloté à l’état haut. La ligne `PWR_BTN#` doit disposer d’un pull-up, généralement déjà présent sur le LattePanda Mu ; prévoyez sinon une résistance vers 3,3 V.
- PA6 n’a normalement pas besoin de pull-up externe. Une résistance de 10 kΩ vers 3,3 V peut être ajoutée pour des fils longs ou un environnement bruité.
- PA2 et PA3 doivent recevoir des signaux logiques compatibles 3,3 V. Le montage open-drain avec pull-up 3,3 V décrit pour `PG_5V` est directement compatible.
- `PLTRST#` et `SLS_S3` doivent également être compatibles 3,3 V et ne pas être back-alimentés lorsque le LattePanda Mu est éteint.
- L’APA102 doit être alimentée en 3,3 V permanent, et non par le rail commuté par `MAIN_REG_EN`, pour rester visible pendant l’affichage des erreurs.
- Les timeouts de démarrage et d’extinction sont des valeurs conservatrices à ajuster après mesure sur votre carte. Ils sont regroupés dans `main.c`.
