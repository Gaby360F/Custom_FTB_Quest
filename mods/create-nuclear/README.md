# Create: Nuclear

Addon **[Create](https://createmod.com)** pour **Minecraft 1.21.1 / NeoForge** (Create 6.0.x).

Un réacteur nucléaire fait bouillir de l'eau en **vapeur** grâce à l'uranium, et des **turbines à vapeur**
recondensent cette vapeur en eau tout en générant de la **rotation (SU)** pour vos machines.

## Le cycle

```
Uranium ─┐
         ├─► [Réacteur nucléaire] ── vapeur ──► [Turbine à vapeur] ──► rotation (48 RPM, 1024 SU)
   Eau ──┘         1 mB eau ─► 16 mB vapeur         16 mB vapeur ─► 1 mB eau (recondensée)
```

- **Réacteur nucléaire** : reçoit de l'eau (côté fluide) et des lingots d'uranium (interface d'objet).
  1 lingot = 10 minutes de fission. Il produit d'autant plus de vapeur que le cœur est chaud
  (voir *température* ci-dessous). Si le réservoir de vapeur est plein, il s'arrête
  (l'uranium continue de brûler : gérez votre production !).
- **Turbine à vapeur** : consomme jusqu'à 200 mB de vapeur/tick, génère 48 RPM, restitue l'eau
  condensée dans le réservoir d'entrée et l'éjecte automatiquement vers les réservoirs voisins.
- **Fluide `createnuclear:steam`** : la vapeur est un fluide virtuel transférable avec les canalisations
  fluides de Create (Create 6 n'expose pas la sienne).

Les deux blocs se trouvent dans l'onglet créatif de Create.

## Interface du réacteur

Clic droit sur le réacteur : une interface s'ouvre avec :
- l'emplacement de combustible (shift-clic des lingots d'uranium),
- la température du cœur, la charge restante (minutes), l'eau et la vapeur en mB,
- un indicateur **SCRAM** en cas de surchauffe.

Le même accès reste possible par entonnoirs/funnels (slot de combustible) et
canalisations fluides (eau/vapeur).

## Turbine animée

Les faces latérales de la turbine utilisent une texture animée (8 images, interpolées)
qui suggère la rotation des aubes, et la turbine émet un **sifflement de vapeur dont la
hauteur et le volume suivent le débit** : plus elle consomme de vapeur, plus elle tourne
vite (16 → 64 RPM) et plus le son est aigu.

## Multibloc 3×3×3

Entoure le cœur du réacteur des **26 blocs de Reactor Casing** (fer + plomb via le tag
`c:ingots/lead`, fourni par TFMG) pour former le multibloc :

| | Autonome | Multibloc formé |
|---|---|---|
| Eau consommée / tick | 25 mB | **50 mB** |
| Vapeur / mB d'eau | 9–32× | 9–32× **+ 4** |
| Montée en température | ×1 | **×0,5** (inertie thermique) |
| Refroidissement par ébullition | 0,4 °C | 0,8 °C |

La formation est vérifiée toutes les 20 ticks ; casser un casing désactive le bonus.
L'état est visible dans l'interface et sur les lunettes d'ingénieur.

## Température du cœur

Le réacteur a une température interne (visible avec les **lunettes d'ingénieur**) :

| Température | Effet |
|---|---|
| 20 °C | ambiant, éteint |
| ≥ 150 °C | la fission commence à produire de la vapeur |
| ~600 °C | rendement nominal (~23 mB vapeur / mB eau) |
| 1000 °C | rendement max (~32 mB vapeur / mB eau) |
| ≥ 900 °C | **SCRAM d'urgence** (eau présente) : production stoppée jusqu'à refroidissement < 750 °C |
| ≥ 850 °C sans eau | avertissement **MELTDOWN IMMINENT** sur les lunettes d'ingénieur |

Sans eau, la température monte 3× plus vite et le SCRAM ne peut pas la sauver :
à **1000 °C avec zéro eau et de l'uranium encore actif, le réacteur EXPLOSE**
(force 6 seul, **force 10 en multibloc 3×3×3** — de quoi raser le quartier).
Le baril d'uranium est éjecté avant la détonation, le reste est de la chance.
Prévoyez un approvisionnement en eau, ou une vanne de secours !
La conversion d'eau en vapeur refroidit légèrement le cœur : un réacteur bien alimenté
stabilise sa température vers 600–800 °C.

## Obtenir de l'uranium

1. **Minerai** : le *minerai d'uranium en ardoise profonde* se génère dans l'overworld
   (de la bedrock à la couche 16, pioche en fer minimum). Il lâche 1–2 *uranium brut*.
2. **Fusion** : l'uranium brut fond en lingot (four ou four à blindage).
3. **Broyeur** : le minerai broyé donne 2 uranium brut + 50 % de poussière d'uranium.

### Synthèse longue (sans minerai)

Un cycle de synthesis dans les machines de Create permet de fabriquer de l'uranium
à partir de matériaux communs :

```
2 cuivre + 2 fer + 3 poudre de blaze
   └─► [Mixeur, surchauffé, 400 ticks] ─► 1 poussière d'uranium
         └─► [Lavage (spout/bassin)] ─► 1 pépite d'uranium (75 %)
               └─► 9 pépites ─► 1 lingot d'uranium
```

## Recettes de craft

- **Réacteur nucléaire** :
  ```
  Fer     Bloc de redstone  Fer
  Cuivre  Uranium           Cuivre
  Fer     Bloc de fer       Fer
  ```
- **Turbine à vapeur** :
  ```
  Fer            Fer            Fer
  Cuivre         Arbre (Create) Cuivre
  Alliage d'ando Alliage d'ando Alliage d'ando
  ```

## Comment le mod est construit (pas à pas)

### 1. Le squelette du mod

- `gradle.properties` — les métadonnées (modid `createnuclear`, versions MC/NeoForge/Create) et les
  dépendances : Create, Ponder, Flywheel, Registrate.
- `build.gradle` — le plugin `net.neoforged.moddev` configure la compilation contre NeoForge et
  déclare les artefacts Create sur `maven.createmod.net`.
- `src/main/templates/META-INF/neoforge.mods.toml` — le manifeste du mod (rempli automatiquement par
  Gradle). Il déclare la dépendance stricte à `create >= 6.0.0`.

### 2. Le point d'entrée — `CreateNuclear.java`

Un addon Create utilise **Registrate** (la bibliothèque d'enregistrement de Create) :

```java
public static final CreateRegistrate REGISTRATE = CreateRegistrate.create(MOD_ID);

public CreateNuclear(IEventBus modEventBus) {
    REGISTRATE.registerEventListeners(modEventBus);   // Registrate écoute les événements de registre
    REGISTRATE.setCreativeTab(AllCreativeModeTabs.BASE_CREATIVE_TAB); // on setVisible dans l'onglet Create
    CNItems.register();  // le chargement des classes déclenche l'enregistrement
    ...
}
```

La classe enregistre aussi (événements de cycle de vie) :
- les **capacités NeoForge** (`RegisterCapabilitiesEvent`) : qui peut extraire/insérer des fluides et
  des objets sur nos blocs — c'est ce qui permet aux canalisations et entonnoirs de Create d'interagir ;
- la **capacité de stress** de la turbine (`BlockStressValues.CAPACITIES`) : sans elle, la turbine
  tournerait mais ne pourrait alimenter aucune machine (0 SU).

### 3. L'enregistrement — `registry/`

- `CNItems` : le lingot d'uranium.
- `CNFluids` : la vapeur, un *fluide virtuel* (`virtualFluid`, comme le thé de Create) — rendu avec
  `textures/fluid/steam_still.png` / `steam_flow.png`.
- `CNBlocks` : les deux blocs, avec `initialProperties` (nettérite pour le réacteur, fer pour la turbine).
- `CNBlockEntities` : les deux types de `BlockEntity` reliés à leurs blocs via `validBlocks(...)`.

### 4. Le réacteur — `content/reactor/`

- `NuclearReactorBlock` : un `Block` + `EntityBlock` qui crée le `BlockEntity`.
- `NuclearReactorBlockEntity` (le cœur) :
  - étend `SmartBlockEntity` de Create, qui donne `tick()`, la sauvegarde NBT et les *behaviours* ;
  - deux `SmartFluidTankBehaviour` (INPUT eau avec `forbidExtraction`, OUTPUT vapeur avec
    `forbidInsertion`) — les réservoirs se sauvegardent et se synchronisent tout seuls ;
  - un `ItemStackHandler` d'une case qui n'accepte que l'uranium (`isItemValid`) ;
  - `burnFuel()` : consomme 1 uranium → `fuelTicks = 12000` puis décrémente chaque tick ;
  - `tryConvertWaterToSteam()` : si du combustible actif et de la place pour la vapeur,
    25 mB d'eau → 400 mB de vapeur ;
  - `write`/`read` persistent le combustible et l'inventaire.

### 5. La turbine — `content/turbine/`

- `SteamTurbineBlock` : étend `HorizontalAxisKineticBlock` (l'axe de rotation vient du bloc, rotation
  possible à la clé), implémente `IBE<>` de Create (fournit le ticker du BlockEntity) et `IWrenchable`.
- `SteamTurbineBlockEntity` :
  - étend `GeneratingKineticBlockEntity` — la classe de Create pour les *générateurs* de rotation ;
  - `getGeneratedSpeed()` renvoie la vitesse actuelle (0 ou 48 RPM) ;
  - `tick()` consomme la vapeur, produit de l'eau, puis appelle `updateGeneratedRotation()` dès que la
    vitesse change — Create recalcule alors tout le réseau cinétique ;
  - `TurbineFluidHandler` (implémentation `IFluidHandler`) : on ne peut **remplir** que la vapeur et
    **vider** que l'eau — l'inverse est impossible ;
  - `ejectWater()` pousse l'eau condensée vers les réservoirs voisins via la capacité fluide NeoForge.

### 6. Les assets — `src/main/resources/assets/createnuclear/`

- `blockstates/*.json` : quel modèle pour quel état de bloc (la turbine a 3 variantes selon l'axe).
- `models/block|item/*.json` : les modèles (cubes `cube_bottom_top` / `cube_column`).
- `textures/` : textures 16×16.
- `lang/en_us.json` : les noms.

## Compiler

```bash
./gradlew build          # jar dans build/libs/
./gradlew runClient      # lance un client de test
```

> Note : la décompilation de Minecraft par NeoForm demande beaucoup de RAM ; sur une machine limitée,
> réduire le `-Xmx` du daemon Gradle aide (voir `gradle.properties`).

## Installer & itérer

**1. Test rapide dans une instance (recommandé)**
1. Renseigne le chemin du dossier `mods` de ton instance dans `gradle.properties` :
   `mc_instance_mods_dir=C:/Users/moi/Instances/MonPack/minecraft/mods`
2. Après chaque modification : `./gradlew installMod` (construit **et** copie le jar).
   Relance simplement le jeu — le jar est remplacé.

**2. Client de dev intégré** : `./gradlew runClient` lance un jeu directement depuis les
sources (aucune installation). Les changements de code demandent un redémarrage,
mais c'est l'itération la plus fiable. Pour jouer avec Create/Ton pack en dev, dépose
les jars de Create dans le dossier `run/mods` du répertoire de lancement.

**3. Build automatique sur GitHub** : le workflow `.github/workflows/build-mod.yml`
(construit sur chaque push touchant `mods/create-nuclear/`) produit un artefact
`createnuclear-jar` téléchargeable dans l'onglet *Actions* du dépôt — pas besoin de
Gradle en local pour récupérer le dernier jar.

## Feuille de route (multibloc & rotor 3D)

- **Multibloc** : Create 6 fournit `ConnectivityHandler` + `IMultiBlockEntityContainer` pour
  *fusionner des blocs identiques* (réservoirs, coffres) — pas de structure façonnée type
  casing/cœur. Un multibloc 3×3×3 (cœur + caisses blindées) demandera une logique de formation
  custom (validation de la forme, contrôleur agrégé, rendu). Design envisagé : le cœur contrôle,
  chaque caisse ajoute de la capacité d'eau/vapeur et de l'inertie thermique.
- **Rotor 3D animé** : renderer `BlockEntityRenderer` ou instances Flywheel
  (`SmartBlockEntity` + `BlockEntityVisual`), avec partial models pour les aubes.

## Licence

MIT
