package com.createnuclear.content.reactor;

import com.createnuclear.registry.CNFluids;
import com.createnuclear.registry.CNItems;
import com.simibubi.create.foundation.blockEntity.SmartBlockEntity;
import com.simibubi.create.foundation.blockEntity.behaviour.BlockEntityBehaviour;
import com.simibubi.create.foundation.blockEntity.behaviour.fluid.SmartFluidTankBehaviour;
import com.simibubi.create.foundation.fluid.CombinedTankWrapper;
import com.simibubi.create.foundation.fluid.SmartFluidTank;
import net.minecraft.core.BlockPos;
import net.minecraft.core.HolderLookup;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.block.entity.BlockEntityType;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.material.Fluids;
import net.neoforged.neoforge.capabilities.Capabilities;
import net.neoforged.neoforge.fluids.FluidStack;
import net.neoforged.neoforge.fluids.capability.IFluidHandler;
import net.neoforged.neoforge.fluids.capability.IFluidHandler.FluidAction;
import net.neoforged.neoforge.items.ItemStackHandler;

import java.util.List;

public class NuclearReactorBlockEntity extends SmartBlockEntity {

    public static final int WATER_TANK_CAPACITY = 4000;
    public static final int STEAM_TANK_CAPACITY = 8000;
    public static final int WATER_PER_TICK = 25;
    public static final int STEAM_PER_WATER = 16;
    public static final int URANIUM_BURN_TICKS = 12000;

    protected SmartFluidTankBehaviour waterTank;
    protected SmartFluidTankBehaviour steamTank;
    protected final ItemStackHandler fuelInventory = new ItemStackHandler(1) {
        @Override
        public boolean isItemValid(int slot, ItemStack stack) {
            return stack.is(CNItems.URANIUM.get());
        }
    };

    protected int fuelTicks;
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

        burnFuel();
        tryConvertWaterToSteam();
        setChanged();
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

    protected void tryConvertWaterToSteam() {
        if (fuelTicks <= 0)
            return;

        int steamRoom = steamTank.getPrimaryHandler().getSpace();
        if (steamRoom < STEAM_PER_WATER)
            return;

        FluidStack water = waterTank.getPrimaryHandler()
            .drain(WATER_PER_TICK, FluidAction.SIMULATE);
        if (water.isEmpty() || water.getFluid() != Fluids.WATER)
            return;

        waterTank.getPrimaryHandler().drain(water.getAmount(), FluidAction.EXECUTE);
        steamTank.getPrimaryHandler()
            .fill(new FluidStack(CNFluids.STEAM.get(), water.getAmount() * STEAM_PER_WATER), FluidAction.EXECUTE);
        sendData();
    }

    public IFluidHandler getFluidCapability() {
        if (fluidCapability == null)
            fluidCapability = new CombinedTankWrapper(waterTank.getCapability(), steamTank.getCapability());
        return fluidCapability;
    }

    public ItemStackHandler getFuelInventory() {
        return fuelInventory;
    }

    @Override
    public void write(CompoundTag tag, HolderLookup.Provider registries, boolean clientPacket) {
        super.write(tag, registries, clientPacket);
        tag.putInt("FuelTicks", fuelTicks);
        tag.put("FuelInventory", fuelInventory.serializeNBT(registries));
    }

    @Override
    public void read(CompoundTag tag, HolderLookup.Provider registries, boolean clientPacket) {
        super.read(tag, registries, clientPacket);
        fuelTicks = tag.getInt("FuelTicks");
        fuelInventory.deserializeNBT(registries, tag.getCompound("FuelInventory"));
    }
}
