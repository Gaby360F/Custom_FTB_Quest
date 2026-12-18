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
  1 lingot = 10 minutes de fission. Chaque tick, il consomme 25 mB d'eau et produit 400 mB de vapeur.
  Si le réservoir de vapeur est plein, il s'arrête (l'uranium continue de brûler : gérez votre production !).
- **Turbine à vapeur** : consomme jusqu'à 200 mB de vapeur/tick, génère 48 RPM, restitue l'eau
  condensée dans le réservoir d'entrée et l'éjecte automatiquement vers les réservoirs voisins.
- **Fluide `createnuclear:steam`** : la vapeur est un fluide virtuel transférable avec les canalisations
  fluides de Create (Create 6 n'expose pas la sienne).

Les deux blocs se trouvent dans l'onglet créatif de Create.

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

## Licence

MIT
