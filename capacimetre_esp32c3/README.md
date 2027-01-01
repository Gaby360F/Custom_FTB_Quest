# Capacimètre ESP32-C3 avec SSD1306 et 2N2222

![Schéma du montage auto-plage](schema_auto_plage.svg)

[Schéma du montage auto-plage](schema_auto_plage.svg)

Sketch Arduino pour mesurer de très faibles capacités avec une auto-plage et calculer l’écart par rapport à la valeur E12 la plus proche.

## Bibliothèques

- Adafruit SSD1306
- Adafruit GFX

## Broches

- GPIO4 : nœud de test A et entrée ADC.
- GPIO0 : nœud d’émetteur E et entrée ADC.
- GPIO5 : base du 2N2222.
- GPIO6 : décharge via une résistance.
- GPIO1 et GPIO3 : SDA et SCL de l’écran SSD1306.

## Principe de l’auto-plage

- R_BIG de 10 MΩ est toujours reliée entre 3,3 V et A.
- En plage lente, le 2N2222 est bloqué : seule R_BIG charge le condensateur. Cette plage convient aux petites capacités.
- En plage rapide, le 2N2222 est en émetteur-suiveur et ajoute une branche de R_SMALL de 100 kΩ entre E et A. Le sketch calcule la résistance et la tension équivalentes à partir de la tension E mesurée sur GPIO0.
- GPIO6 est relié directement à A via R_DIS de 220 Ω pour la décharge. Le temps de décharge est adapté à la capacité estimée, environ quatre constantes de temps, pour limiter le courant du GPIO.
- GPIO4 reste en entrée ADC pendant la charge et la mesure.

## Circuit

Composants :

- Q1 : 2N2222 NPN.
- R_BIG : 10 MΩ entre 3,3 V et A.
- R_SMALL : 100 kΩ entre E et A.
- R_DIS : 220 Ω entre A et GPIO6.
- R_BASE : 470 Ω entre GPIO5 et la base.
- R_BG : 10 kΩ entre la base et GND.

Câblage :

- Collecteur de Q1 sur 3,3 V.
- Émetteur de Q1 sur E.
- E relié à A via R_SMALL de 100 kΩ.
- Base de Q1 reliée à GPIO5 via R_BASE de 470 Ω.
- Base reliée à GND via R_BG de 10 kΩ.
- A relié à GPIO4, à R_BIG vers 3,3 V et à R_DIS vers GPIO6.
- Borne négative du condensateur sur GND.
- E relié à GPIO0 pour la mesure en plage rapide.

## Fonctionnement

1. Le sketch essaie d’abord la plage lente avec R_BIG de 10 MΩ et le transistor bloqué.
2. Si la capacité est trop grande pour cette plage, il active le 2N2222 et utilise la branche de 100 kΩ.
3. La tension équivalente en plage rapide est calculée avec :

```text
R_eq = R_BIG || R_SMALL
V_eq = (3,3 / R_BIG + V_E / R_SMALL) / (1 / R_BIG + 1 / R_SMALL)
```

4. La capacité est calculée avec :

```text
C = -t / (R_eq × ln(1 - fraction_charge))
```

5. Trois mesures sont moyennées. L’écran affiche la capacité moyenne, la valeur E12 la plus proche et l’écart en pourcentage :

```text
Ecart E12 = (mesure - standard) / standard × 100
```

La plage théorique du modèle va de quelques pF à plusieurs centaines de µF. La plage pratique dépend du câblage, de l’ADC et des parasitages.

## Limites

- L’option ESR est désactivée.
- La mesure des très faibles capacités reste à valider sur montage réel.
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
