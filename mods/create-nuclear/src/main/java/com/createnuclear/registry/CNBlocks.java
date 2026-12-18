package com.createnuclear.registry;

import com.createnuclear.CreateNuclear;
import com.createnuclear.content.reactor.NuclearReactorBlock;
import com.createnuclear.content.turbine.SteamTurbineBlock;
import com.simibubi.create.content.kinetics.base.HorizontalAxisKineticBlock;
import com.tterrag.registrate.util.entry.BlockEntry;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.Blocks;
import net.minecraft.world.level.material.MapColor;

public class CNBlocks {
    public static final BlockEntry<NuclearReactorBlock> NUCLEAR_REACTOR =
        CreateNuclear.REGISTRATE.block("nuclear_reactor", NuclearReactorBlock::new)
            .initialProperties(() -> Blocks.NETHERITE_BLOCK)
            .properties(p -> p.mapColor(MapColor.METAL).strength(3.0f, 8.0f))
            .item()
            .build()
            .register();

    public static final BlockEntry<SteamTurbineBlock> STEAM_TURBINE =
        CreateNuclear.REGISTRATE.block("steam_turbine", SteamTurbineBlock::new)
            .initialProperties(() -> Blocks.IRON_BLOCK)
            .properties(p -> p.mapColor(MapColor.COLOR_GRAY).strength(2.5f, 6.0f))
            .item()
            .build()
            .register();

    public static final BlockEntry<Block> REACTOR_CASING =
        CreateNuclear.REGISTRATE.block("reactor_casing", Block::new)
            .initialProperties(() -> Blocks.IRON_BLOCK)
            .properties(p -> p.mapColor(MapColor.METAL).strength(4.0f, 8.0f))
            .item()
            .build()
            .register();

    public static final BlockEntry<Block> DEEPSLATE_URANIUM_ORE =
        CreateNuclear.REGISTRATE.block("deepslate_uranium_ore", Block::new)
            .initialProperties(() -> Blocks.DEEPSLATE)
            .properties(p -> p.mapColor(MapColor.COLOR_GREEN).strength(4.5f, 3.0f))
            .item()
            .build()
            .register();

    public static void register() {
    }
}
