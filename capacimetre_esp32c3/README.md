# Capacimètre ESP32-C3 avec SSD1306

Sketch Arduino pour mesurer la capacité de condensateurs et estimer leur ESR.

## Bibliothèques

- Adafruit SSD1306
- Adafruit GFX

## Mesure de capacité

- GPIO4 : nœud de mesure et entrée ADC.
- Résistance de 100 kΩ entre 3,3 V et GPIO4.
- Condensateur entre GPIO4 et GND, borne positive vers GPIO4 pour un électrolytique.
- SSD1306 I2C : SDA sur GPIO1, SCL sur GPIO3, VCC sur 3,3 V et GND sur GND.

Le sketch fait trois mesures de capacité, calcule leur moyenne et affiche la valeur E12 la plus proche sous la valeur réelle.

## Circuit ESR sans FET

Aucun FET n’est nécessaire pour la version actuelle.

Composant supplémentaire :

- R_ESR : 180 Ω entre GPIO6 et le nœud de test.

Câblage :

- GPIO6 relié au nœud de test via R_ESR de 180 Ω.
- GPIO4 reste relié au nœud de test pour la mesure ADC.
- Borne positive du condensateur sur le nœud de test.
- Borne négative du condensateur sur GND.
- Résistance de 100 kΩ toujours présente entre 3,3 V et le nœud de test.

## Fonctionnement

En mode capacité, GPIO6 est une entrée à haute impédance et ne perturbe pas la mesure.

Pour chaque impulsion ESR :

1. GPIO6 passe en sortie à l’état bas pendant 10 ms pour décharger le condensateur via R_ESR.
2. GPIO6 repasse en entrée à haute impédance et la tension de référence est lue sur GPIO4.
3. GPIO6 passe en sortie à l’état haut. Un courant d’environ 18 mA circule via R_ESR dans le condensateur.
4. Pendant que GPIO6 est à l’état haut, GPIO4 lit la tension du condensateur.
5. GPIO6 repasse à l’état bas pour commencer la décharge.

Le courant est estimé avec :

```text
I = (3,3 - V_test) / 180
```

L’ESR est ensuite estimée avec :

```text
ESR = (V_test - V_reference) / I - temps_impulsion / capacité - R_pointes
```

La mesure utilise 128 impulsions et est effectuée uniquement pour une capacité supérieure ou égale à 10 µF.

## Limites

- Le courant est limité par la capacité de sortie d’un GPIO à environ 18 mA.
- Les très faibles ESR sont difficiles à mesurer avec ce courant.
- Mesure ESR indicative, destinée aux électrolytiques de faible tension.
- Non adaptée aux condensateurs céramiques ou film à très faible ESR.
- La résistance des pointes `ESR_LEAD_RESISTANCE_OHMS` doit être ajustée après calibration.
- L’estimation du diélectrique est seulement heuristique. Les plages d’ESR se chevauchent et ne permettent pas une identification fiable du diélectrique.
- Le sketch n’a pas été compilé ni validé sur montage réel dans le sandbox.
