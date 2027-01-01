# Capacimètre ESP32-C3 avec SSD1306

Sketch Arduino pour mesurer la capacité de condensateurs et estimer leur ESR avec un circuit à impulsions.

## Bibliothèques

- Adafruit SSD1306
- Adafruit GFX

## Mesure de capacité

- GPIO4 : nœud de mesure et entrée ADC.
- Résistance de 100 kΩ entre 3,3 V et GPIO4.
- Condensateur entre GPIO4 et GND, borne positive vers GPIO4 pour un électrolytique.
- SSD1306 I2C : SDA sur GPIO1, SCL sur GPIO3, VCC sur 3,3 V et GND sur GND.

Le sketch fait trois mesures de capacité, calcule leur moyenne et affiche la valeur E12 la plus proche sous la valeur réelle.

## Circuit ESR indicatif

Composants supplémentaires :

- Q1 : PNP BC327 ou 2N3906.
- Q2 : NPN BC337 ou 2N3904.
- R32 : 33 Ω entre le collecteur de Q1 et le nœud de test.
- R22 : 1 Ω entre le nœud de test et le collecteur de Q2.
- R1 et R2 : 470 Ω entre les bases et GPIO5/GPIO6.
- R3 et R4 : 10 kΩ base-émetteur de Q1 et Q2.

Câblage :

- Q1 émetteur sur 3,3 V.
- Q1 collecteur sur R32, puis nœud de test.
- Q1 base sur R1 vers GPIO5.
- Q2 collecteur sur R22, puis nœud de test.
- Q2 émetteur sur GND.
- Q2 base sur R2 vers GPIO6.
- Nœud de test sur GPIO4 et sur la résistance de 100 kΩ vers 3,3 V.
- Borne négative du condensateur sur GND.

GPIO5 à l’état haut maintient Q1 bloqué. GPIO5 à l’état bas crée une impulse de courant courte. GPIO6 à l’état haut active Q2 pour décharger le condensateur entre les impulsions.

La mesure ESR est effectuée uniquement pour une capacité supérieure ou égale à 10 µF. Elle utilise 128 impulsions, lit la tension pendant l’impulsion et soustrait la tension de référence mesurée avant chaque impulse.

## Limites

- Mesure ESR indicative, destinée aux électrolytiques de faible tension.
- Non adaptée aux condensateurs céramiques ou film à très faible ESR.
- Le courant de test et la résistance des pointes sont approximatifs ; ajuster `ESR_TEST_CURRENT_AMPS` et `ESR_LEAD_RESISTANCE_OHMS` après calibration.
- L’estimation du diélectrique est seulement heuristique. Les plages d’ESR se chevauchent et ne permettent pas une identification fiable du diélectrique.
- Le sketch n’a pas été compilé ni validé sur montage réel dans le sandbox.
