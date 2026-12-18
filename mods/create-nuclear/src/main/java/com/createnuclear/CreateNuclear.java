package com.createnuclear;

import com.createnuclear.content.reactor.NuclearReactorBlockEntity;
import com.createnuclear.content.turbine.SteamTurbineBlockEntity;
import com.createnuclear.registry.CNBlockEntities;
import com.createnuclear.registry.CNBlocks;
import com.createnuclear.registry.CNFluids;
import com.createnuclear.registry.CNItems;
import com.createnuclear.registry.CNMenuTypes;
import com.mojang.logging.LogUtils;
import com.simibubi.create.AllCreativeModeTabs;
import com.simibubi.create.api.stress.BlockStressValues;
import com.simibubi.create.foundation.data.CreateRegistrate;
import net.neoforged.bus.api.IEventBus;
import net.neoforged.fml.common.Mod;
import net.neoforged.fml.event.lifecycle.FMLCommonSetupEvent;
import net.neoforged.neoforge.capabilities.Capabilities;
import net.neoforged.neoforge.capabilities.RegisterCapabilitiesEvent;
import org.slf4j.Logger;

@Mod(CreateNuclear.MOD_ID)
public class CreateNuclear {
    public static final String MOD_ID = "createnuclear";
    public static final Logger LOGGER = LogUtils.getLogger();

    public static final CreateRegistrate REGISTRATE = CreateRegistrate.create(MOD_ID);

    public CreateNuclear(IEventBus modEventBus) {
        REGISTRATE.registerEventListeners(modEventBus);
        REGISTRATE.setCreativeTab(AllCreativeModeTabs.BASE_CREATIVE_TAB);

        CNItems.register();
        CNFluids.register();
        CNBlocks.register();
        CNBlockEntities.register();
        CNMenuTypes.register();

        modEventBus.addListener(this::commonSetup);
        modEventBus.addListener(this::registerCapabilities);

        LOGGER.info("Create: Nuclear initialized");
    }

    private void commonSetup(final FMLCommonSetupEvent event) {
        event.enqueueWork(() -> BlockStressValues.CAPACITIES.register(CNBlocks.STEAM_TURBINE.get(),
            () -> (double) SteamTurbineBlockEntity.STRESS_CAPACITY));
    }

    private void registerCapabilities(final RegisterCapabilitiesEvent event) {
        event.registerBlockEntity(
            Capabilities.FluidHandler.BLOCK,
            CNBlockEntities.NUCLEAR_REACTOR.get(),
            (be, side) -> be.getFluidCapability()
        );
        event.registerBlockEntity(
            Capabilities.ItemHandler.BLOCK,
            CNBlockEntities.NUCLEAR_REACTOR.get(),
            (be, side) -> be.getFuelInventory()
        );
        event.registerBlockEntity(
            Capabilities.FluidHandler.BLOCK,
            CNBlockEntities.STEAM_TURBINE.get(),
            (be, side) -> be.getFluidCapability()
        );
    }
}
