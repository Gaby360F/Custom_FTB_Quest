package com.createnuclear.content.reactor;

import com.createnuclear.registry.CNBlocks;
import com.createnuclear.registry.CNFluids;
import com.createnuclear.registry.CNItems;
import com.createnuclear.registry.CNMenuTypes;
import com.simibubi.create.api.equipment.goggles.IHaveGoggleInformation;
import com.simibubi.create.foundation.blockEntity.SmartBlockEntity;
import com.simibubi.create.foundation.blockEntity.behaviour.BlockEntityBehaviour;
import com.simibubi.create.foundation.blockEntity.behaviour.fluid.SmartFluidTankBehaviour;
import com.simibubi.create.foundation.fluid.CombinedTankWrapper;
import com.simibubi.create.foundation.fluid.SmartFluidTank;
import net.minecraft.ChatFormatting;
import net.minecraft.core.BlockPos;
import net.minecraft.core.HolderLookup;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.network.chat.Component;
import net.minecraft.world.MenuProvider;
import net.minecraft.world.entity.player.Inventory;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.inventory.AbstractContainerMenu;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.entity.BlockEntityType;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.material.Fluids;
import net.neoforged.neoforge.capabilities.Capabilities;
import net.neoforged.neoforge.fluids.FluidStack;
import net.neoforged.neoforge.fluids.capability.IFluidHandler;
import net.neoforged.neoforge.fluids.capability.IFluidHandler.FluidAction;
import net.neoforged.neoforge.items.ItemStackHandler;

import java.util.List;

public class NuclearReactorBlockEntity extends SmartBlockEntity implements IHaveGoggleInformation, MenuProvider {

    public static final int WATER_TANK_CAPACITY = 4000;
    public static final int STEAM_TANK_CAPACITY = 8000;
    public static final int WATER_PER_TICK = 25;
    public static final int URANIUM_BURN_TICKS = 12000;

    public static final int FORMATION_CHECK_INTERVAL = 20;
    public static final float FORMED_HEAT_SCALE = 0.5f;
    public static final float FORMED_COOL_PER_CONVERT = 0.8f;
    public static final int FORMED_WATER_PER_TICK = 50;
    public static final int FORMED_STEAM_RATIO_BONUS = 4;

    public static final float AMBIENT_TEMPERATURE = 20f;
    public static final float MAX_TEMPERATURE = 1000f;
    public static final float SCRAM_TEMPERATURE = 900f;
    public static final float RECOVERY_TEMPERATURE = 750f;
    public static final float MIN_OPERATING_TEMPERATURE = 150f;

    public static final float MELTDOWN_WARNING_TEMPERATURE = 850f;
    public static final float STANDALONE_MELTDOWN_POWER = 6f;
    public static final float FORMED_MELTDOWN_POWER = 10f;

    protected SmartFluidTankBehaviour waterTank;
    protected SmartFluidTankBehaviour steamTank;
    protected final ItemStackHandler fuelInventory = new ItemStackHandler(1) {
        @Override
        public boolean isItemValid(int slot, ItemStack stack) {
            return stack.is(CNItems.URANIUM.get());
        }

        @Override
        protected void onContentsChanged(int slot) {
            sendData();
        }
    };

    protected int fuelTicks;
    protected float temperature = AMBIENT_TEMPERATURE;
    protected boolean scrammed;
    protected boolean formed;
    protected int formationCheckTimer;
    protected IFluidHandler fluidCapability;

    public NuclearReactorBlockEntity(BlockEntityType<?> type, BlockPos pos, BlockState state) {
        super(type, pos, state);
    }

    @Override
    public void addBehaviours(List<BlockEntityBehaviour> behaviours) {
        waterTank = new SmartFluidTankBehaviour(SmartFluidTankBehaviour.INPUT, this, 1, WATER_TANK_CAPACITY, true)
            .forbidExtraction();
        waterTank.getPrimaryHandler()
            .setValidator(stack -> stack.getFluid() == Fluids.WATER);

        steamTank = new SmartFluidTankBehaviour(SmartFluidTankBehaviour.OUTPUT, this, 1, STEAM_TANK_CAPACITY, true)
            .forbidInsertion();
        steamTank.getPrimaryHandler()
            .setValidator(stack -> CNFluids.isSteam(stack.getFluid()));

        behaviours.add(waterTank);
        behaviours.add(steamTank);
    }

    @Override
    public void tick() {
        super.tick();
        if (level.isClientSide)
            return;

        if (++formationCheckTimer % FORMATION_CHECK_INTERVAL == 0)
            checkFormation();

        burnFuel();
        updateTemperature();
        tryConvertWaterToSteam();
        setChanged();
    }

    /**
     * The multiblock is formed when all 26 blocks around the core are reactor casings.
     */
    protected void checkFormation() {
        boolean allCasings = true;
        outer:
        for (int dx = -1; dx <= 1; dx++) {
            for (int dy = -1; dy <= 1; dy++) {
                for (int dz = -1; dz <= 1; dz++) {
                    if (dx == 0 && dy == 0 && dz == 0)
                        continue;
                    BlockState neighbor = level.getBlockState(worldPosition.offset(dx, dy, dz));
                    if (!CNBlocks.REACTOR_CASING.has(neighbor)) {
                        allCasings = false;
                        break outer;
                    }
                }
            }
        }
        if (formed != allCasings) {
            formed = allCasings;
            sendData();
        }
    }

    protected int waterThroughput() {
        return formed ? FORMED_WATER_PER_TICK : WATER_PER_TICK;
    }

    protected void burnFuel() {
        if (fuelTicks <= 0) {
            ItemStack fuel = fuelInventory.getStackInSlot(0);
            if (fuel.is(CNItems.URANIUM.get())) {
                fuelInventory.extractItem(0, 1, false);
                fuelTicks = URANIUM_BURN_TICKS;
                sendData();
            }
            return;
        }
        fuelTicks--;
    }

    protected void updateTemperature() {
        boolean burning = fuelTicks > 0;
        boolean hasWater = !waterTank.getPrimaryHandler().isEmpty();

        if (scrammed) {
            temperature = Math.max(AMBIENT_TEMPERATURE, temperature - 2.5f);
            if (temperature <= RECOVERY_TEMPERATURE)
                scrammed = false;
            return;
        }

        float heatScale = formed ? FORMED_HEAT_SCALE : 1f;
        if (burning) {
            temperature += (hasWater ? 1.25f : 3.5f) * heatScale;
            if (hasWater && temperature >= SCRAM_TEMPERATURE)
                scrammed = true;
            if (temperature >= MAX_TEMPERATURE)
                meltdown();
        } else {
            temperature = Math.max(AMBIENT_TEMPERATURE, temperature - 0.5f * heatScale);
        }
    }

    /**
     * A reactor still burning uranium with no water left at all explodes when the
     * core reaches 1000 degrees: the SCRAM cannot save it because there is nothing
     * to cool. A formed 3x3x3 core holds more energy and detonates harder.
     */
    protected void meltdown() {
        float power = formed ? FORMED_MELTDOWN_POWER : STANDALONE_MELTDOWN_POWER;
        ItemStack fuel = fuelInventory.getStackInSlot(0);

        level.removeBlockEntity(worldPosition);
        level.setBlock(worldPosition, net.minecraft.world.level.block.Blocks.AIR.defaultBlockState(), 3);

        if (!fuel.isEmpty())
            net.minecraft.world.level.block.Block.popResource(level, worldPosition, fuel);

        level.explode(null, worldPosition.getX() + 0.5, worldPosition.getY() + 0.5, worldPosition.getZ() + 0.5,
            power, Level.ExplosionInteraction.TNT);
    }

    protected void tryConvertWaterToSteam() {
        if (fuelTicks <= 0 || scrammed)
            return;
        if (temperature < MIN_OPERATING_TEMPERATURE)
            return;

        int steamPerWater = steamRatio();
        int steamRoom = steamTank.getPrimaryHandler().getSpace();
        if (steamRoom < steamPerWater)
            return;

        FluidStack water = waterTank.getPrimaryHandler()
            .drain(waterThroughput(), FluidAction.SIMULATE);
        if (water.isEmpty() || water.getFluid() != Fluids.WATER)
            return;

        waterTank.getPrimaryHandler().drain(water.getAmount(), FluidAction.EXECUTE);
        steamTank.getPrimaryHandler()
            .fill(new FluidStack(CNFluids.STEAM.get(), water.getAmount() * steamPerWater), FluidAction.EXECUTE);
        float cooling = formed ? FORMED_COOL_PER_CONVERT : 0.4f;
        temperature = Math.max(AMBIENT_TEMPERATURE, temperature - cooling);
        sendData();
    }

    /**
     * Steam produced per mB of water, growing with core temperature:
     * ~9x when cold, up to ~32x at 1000 degrees (+4 when the multiblock is formed).
     */
    protected int steamRatio() {
        float efficiency = 8f + (temperature / MAX_TEMPERATURE) * 24f;
        return Math.round(efficiency) + (formed ? FORMED_STEAM_RATIO_BONUS : 0);
    }

    @Override
    public boolean addToGoggleTooltip(List<Component> tooltip, boolean isPlayerSneaking) {
        CreateLangHelper.forGoggles(tooltip, "createnuclear.goggle.core_temperature",
            (int) temperature + "°C", scrammed ? ChatFormatting.RED : ChatFormatting.GOLD);

        CreateLangHelper.forGoggles(tooltip, "createnuclear.goggle.structure",
            formed ? "3x3x3 FORMED" : "standalone",
            formed ? ChatFormatting.AQUA : ChatFormatting.GRAY);

        CreateLangHelper.forGoggles(tooltip, "createnuclear.goggle.fuel",
            fuelTicks > 0 ? (fuelTicks / 1200 + " min") : "empty",
            fuelTicks > 0 ? ChatFormatting.GREEN : ChatFormatting.GRAY);

        if (scrammed)
            CreateLangHelper.forGoggles(tooltip, "createnuclear.goggle.scram", "COOLING DOWN", ChatFormatting.RED);
        else if (fuelTicks > 0 && waterAmount() <= 0 && temperature >= MELTDOWN_WARNING_TEMPERATURE)
            CreateLangHelper.forGoggles(tooltip, "createnuclear.goggle.meltdown", "NO WATER - RUN", ChatFormatting.DARK_RED);

        containedFluidTooltip(tooltip, isPlayerSneaking, getFluidCapability());
        return true;
    }

    public IFluidHandler getFluidCapability() {
        if (fluidCapability == null)
            fluidCapability = new CombinedTankWrapper(waterTank.getCapability(), steamTank.getCapability());
        return fluidCapability;
    }

    public ItemStackHandler getFuelInventory() {
        return fuelInventory;
    }

    public float getTemperature() {
        return temperature;
    }

    public boolean isScrammed() {
        return scrammed;
    }

    public boolean isFormed() {
        return formed;
    }

    public int fuelTicks() {
        return fuelTicks;
    }

    public int waterAmount() {
        return waterTank.getPrimaryHandler().getFluidAmount();
    }

    public int steamAmount() {
        return steamTank.getPrimaryHandler().getFluidAmount();
    }

    @Override
    public Component getDisplayName() {
        return Component.translatable("block.createnuclear.nuclear_reactor");
    }

    @Override
    public AbstractContainerMenu createMenu(int id, Inventory inventory, Player player) {
        return new NuclearReactorMenu(CNMenuTypes.NUCLEAR_REACTOR.get(), id, inventory, this);
    }

    @Override
    public void write(CompoundTag tag, HolderLookup.Provider registries, boolean clientPacket) {
        super.write(tag, registries, clientPacket);
        tag.putInt("FuelTicks", fuelTicks);
        tag.putFloat("Temperature", temperature);
        tag.putBoolean("Scrammed", scrammed);
        tag.put("FuelInventory", fuelInventory.serializeNBT(registries));
    }

    @Override
    public void read(CompoundTag tag, HolderLookup.Provider registries, boolean clientPacket) {
        super.read(tag, registries, clientPacket);
        fuelTicks = tag.getInt("FuelTicks");
        temperature = tag.getFloat("Temperature");
        scrammed = tag.getBoolean("Scrammed");
        fuelInventory.deserializeNBT(registries, tag.getCompound("FuelInventory"));
    }
}
