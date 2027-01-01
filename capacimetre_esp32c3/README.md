# Capacimètre ESP32-C3 avec SSD1306

Sketch Arduino pour mesurer la capacité de condensateurs et estimer leur ESR avec deux FET N canal.

## Bibliothèques

- Adafruit SSD1306
- Adafruit GFX

## Mesure de capacité

- GPIO4 : nœud de mesure et entrée ADC.
- Résistance de 100 kΩ entre 3,3 V et GPIO4.
- Condensateur entre GPIO4 et GND, borne positive vers GPIO4 pour un électrolytique.
- SSD1306 I2C : SDA sur GPIO1, SCL sur GPIO3, VCC sur 3,3 V et GND sur GND.

Le sketch fait trois mesures de capacité, calcule leur moyenne et affiche la valeur E12 la plus proche sous la valeur réelle.

## Circuit ESR avec FET N

Composants supplémentaires :

- Q1 et Q2 : FET N canal de type logic-level, avec une tension de seuil suffisamment faible pour fonctionner avec une grille à 3,3 V.
- R32 : 33 Ω entre la source de Q1 et le nœud de test.
- R22 : 1 Ω entre le nœud de test et le drain de Q2.
- R1 et R2 : 470 Ω entre les grilles et GPIO5/GPIO6.
- R3 et R4 : 10 kΩ grille-source de Q1 et Q2.

Câblage :

- Q1 drain sur 3,3 V.
- Q1 source sur le nœud S, puis R32 vers le nœud de test.
- Q1 grille sur R1 vers GPIO5.
- Q2 drain sur R22, puis nœud de test.
- Q2 source sur GND.
- Q2 grille sur R2 vers GPIO6.
- Nœud de test sur GPIO4 et sur la résistance de 100 kΩ vers 3,3 V.
- Nœud S sur GPIO0, deuxième entrée ADC.
- Borne négative du condensateur sur GND.

GPIO0 est une entrée ADC1 de l’ESP32-C3. Ne pas brancher d’horloge 32 kHz sur cette broche.

## Fonctionnement

En mode capacité, GPIO5 et GPIO6 sont à l’état bas : Q1 et Q2 sont bloqués et le montage de capacité fonctionne normalement.

Pour une impulsion ESR :

1. GPIO6 passe à l’état haut pour décharger le condensateur avec Q2.
2. GPIO6 repasse à l’état bas et la tension de référence est lue sur GPIO4.
3. GPIO5 passe à l’état haut. Q1 conduit en source suiveur et alimente le condensateur via R32.
4. Pendant que Q1 conduit, GPIO0 lit la tension S et GPIO4 lit la tension du condensateur.
5. GPIO5 repasse à l’état bas pour terminer l’impulsion.

Le courant est calculé à partir de la tension aux bornes de R32 :

```text
I = (V_S - V_test) / 33
```

L’ESR est ensuite estimée avec :

```text
ESR = (V_test - V_reference) / I - temps_impulsion / capacité - R_pointes
```

La mesure utilise 128 impulsions et est effectuée uniquement pour une capacité supérieure ou égale à 10 µF.

## Limites

- Les FET doivent être de type logic-level ; un FET N standard avec un seuil trop élevé peut ne pas conduire correctement avec une grille à 3,3 V.
- Q1 fonctionne en source suiveur : le courant disponible dépend du FET et peut être limité. Si le courant mesuré est trop faible, l’affichage indique `ESR : non dispo`.
- Mesure ESR indicative, destinée aux électrolytiques de faible tension.
- Non adaptée aux condensateurs céramiques ou film à très faible ESR.
- La résistance des pointes `ESR_LEAD_RESISTANCE_OHMS` doit être ajustée après calibration.
- L’estimation du diélectrique est seulement heuristique. Les plages d’ESR se chevauchent et ne permettent pas une identification fiable du diélectrique.
- Le sketch n’a pas été compilé ni validé sur montage réel dans le sandbox.
