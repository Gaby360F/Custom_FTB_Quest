package com.createnuclear.registry;

import com.createnuclear.CreateNuclear;
import com.createnuclear.content.reactor.NuclearReactorBlockEntity;
import com.createnuclear.content.turbine.SteamTurbineBlockEntity;
import com.tterrag.registrate.util.entry.BlockEntityEntry;

public class CNBlockEntities {
    public static final BlockEntityEntry<NuclearReactorBlockEntity> NUCLEAR_REACTOR =
        CreateNuclear.REGISTRATE.blockEntity("nuclear_reactor", NuclearReactorBlockEntity::new)
            .validBlocks(CNBlocks.NUCLEAR_REACTOR)
            .register();

    public static final BlockEntityEntry<SteamTurbineBlockEntity> STEAM_TURBINE =
        CreateNuclear.REGISTRATE.blockEntity("steam_turbine", SteamTurbineBlockEntity::new)
            .validBlocks(CNBlocks.STEAM_TURBINE)
            .register();

    public static void register() {
    }
}
