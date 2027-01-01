# Capacimètre ESP32-C3 avec SSD1306 et 2N2222

Sketch Arduino pour mesurer la capacité de condensateurs et estimer leur ESR avec un transistor 2N2222.

## Bibliothèques

- Adafruit SSD1306
- Adafruit GFX

## Broches

- GPIO4 : nœud de test A et entrée ADC.
- GPIO0 : nœud d’émetteur E et entrée ADC.
- GPIO5 : base du 2N2222.
- GPIO6 : décharge via une résistance.
- GPIO1 et GPIO3 : SDA et SCL de l’écran SSD1306.

## Mesure de capacité

- Condensateur entre A et GND, borne positive sur A pour un électrolytique.
- Résistance de 100 kΩ entre 3,3 V et A pour la charge RC.
- GPIO4 reste en entrée ADC.
- La décharge se fait par GPIO6 à l’état bas à travers R_E de 33 Ω et R_DIS de 220 Ω, soit 253 Ω au total.
- Le temps de décharge vaut environ quatre constantes de temps RC et est adapté à la capacité estimée pour limiter le courant du GPIO et décharger suffisamment le condensateur.

Le sketch fait trois mesures de capacité, calcule leur moyenne et affiche la valeur E12 la plus proche sous la valeur réelle.

## Circuit ESR avec un 2N2222

Composants :

- Q1 : 2N2222 NPN.
- R_E : 33 Ω, idéalement 0,5 W, entre l’émetteur E et le nœud de test A.
- R_DIS : 220 Ω entre E et GPIO6.
- R_BASE : 470 Ω entre GPIO5 et la base.
- R_BG : 10 kΩ entre la base et GND.

Câblage :

- Collecteur de Q1 sur 3,3 V.
- Émetteur de Q1 sur E.
- E relié à A via R_E de 33 Ω.
- E relié à GPIO6 via R_DIS de 220 Ω.
- Base de Q1 reliée à GPIO5 via R_BASE de 470 Ω.
- Base reliée à GND via R_BG de 10 kΩ.
- A relié à GPIO4 et à la résistance de 100 kΩ vers 3,3 V.
- Borne négative du condensateur sur GND.

## Fonctionnement ESR

Q1 est utilisé en émetteur-suiveur pour amplifier le courant de base en un courant de quelques dizaines de mA depuis 3,3 V.

Pour chaque impulsion :

1. Q1 est bloqué avec GPIO5 à l’état bas.
2. GPIO6 passe à l’état bas pendant 10 ms pour décharger via R_E et R_DIS.
3. GPIO6 repasse en entrée et la tension de référence est lue sur GPIO4.
4. GPIO5 passe à l’état haut. Q1 conduit et alimente A via R_E.
5. Pendant que Q1 conduit, GPIO0 lit VE et GPIO4 lit Vtest.
6. GPIO5 repasse à l’état bas.

Le courant est mesuré aux bornes de R_E :

```text
I = (VE - Vtest) / 33
```

L’ESR est ensuite estimée avec :

```text
ESR = (Vtest - V_reference) / I - temps_impulsion / capacité - R_pointes
```

Le mode rapide utilise 16 impulsions et est effectué uniquement pour une capacité supérieure ou égale à 10 µF.

## Limites

- La mesure ESR n’est pas adaptée aux capacités de l’ordre du nF : la charge pendant l’impulsion devient trop importante et les parasitages dominent.
- Mesure ESR indicative, destinée aux électrolytiques de faible tension.
- Non adaptée aux condensateurs céramiques ou film à très faible ESR.
- La résistance des pointes `ESR_LEAD_RESISTANCE_OHMS` doit être ajustée après calibration.
- L’estimation du diélectrique est seulement heuristique. Les plages d’ESR se chevauchent et ne permettent pas une identification fiable du diélectrique.
- Le sketch n’a pas été compilé ni validé sur montage réel dans le sandbox.

## Théorie AC pour les petites capacités

À haute fréquence, l’impédance d’un condensateur peut être modélisée par :

```text
Z_C = ESR - j X_C
X_C = 1 / (2 π f C)
```

Le module de l’impédance est :

```text
|Z| = sqrt(ESR² + X_C²)
```

Si la réactance capacitive est très inférieure à l’ESR, alors `|Z| ≈ ESR` et la tension AC mesurée vérifie :

```text
V_C ≈ I × ESR
```

Dans le cas général, on peut écrire :

```text
|Z| = V_C / I
ESR = sqrt(|Z|² - X_C²)
```

Pour que l’ESR domine, il faut approximativement :

```text
f >> 1 / (2 π C ESR)
```

Par exemple, avec `C = 100 nF` et `ESR = 0,1 Ω`, il faut une fréquence nettement supérieure à environ 15,9 kHz. Avec `C = 1 nF`, il faut une fréquence nettement supérieure à environ 1,59 MHz.

Un détecteur de crête ou RMS peut convertir cette tension AC en tension continue pour une lecture lente par l’ADC de l’ESP32. Le courant peut être mesuré aux bornes d’une résistance série. Cette partie est seulement théorique : aucun circuit AC n’est implémenté dans le sketch. Pour les céramiques à très faible ESR, l’inductance parasite et les autres parasitages deviennent souvent dominants et nécessitent un appareil LCR dédié.
