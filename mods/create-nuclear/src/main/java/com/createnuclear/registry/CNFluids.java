package com.createnuclear.registry;

import com.createnuclear.CreateNuclear;
import com.simibubi.create.AllFluids;
import com.tterrag.registrate.util.entry.FluidEntry;
import net.minecraft.world.level.material.Fluid;

public class CNFluids {
    public static final FluidEntry<com.simibubi.create.content.fluids.VirtualFluid> STEAM =
        CreateNuclear.REGISTRATE.virtualFluid("steam")
            .lang("Steam")
            .register();

    public static boolean isSteam(Fluid fluid) {
        return STEAM.is(fluid);
    }

    public static void register() {
    }
}
