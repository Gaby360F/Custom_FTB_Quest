package com.createnuclear.content.turbine;

import com.createnuclear.registry.CNBlocks;
import com.createnuclear.registry.CNFluids;
import com.simibubi.create.AllSoundEvents;
import com.simibubi.create.content.kinetics.base.GeneratingKineticBlockEntity;
import net.minecraft.core.BlockPos;
import net.minecraft.core.Direction;
import net.minecraft.core.HolderLookup;
import net.minecraft.nbt.CompoundTag;
import net.minecraft.world.level.block.entity.BlockEntityType;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.material.Fluids;
import net.neoforged.neoforge.capabilities.Capabilities;
import net.neoforged.neoforge.fluids.FluidStack;
import net.neoforged.neoforge.fluids.capability.IFluidHandler;
import net.neoforged.neoforge.fluids.capability.IFluidHandler.FluidAction;
import net.neoforged.neoforge.fluids.capability.templates.FluidTank;

import java.util.List;

public class SteamTurbineBlockEntity extends GeneratingKineticBlockEntity {

    public static final int STEAM_TANK_CAPACITY = 4000;
    public static final int WATER_TANK_CAPACITY = 2000;
    public static final int STEAM_PER_TICK = 200;
    public static final int STEAM_PER_WATER = 16;
    public static final int MIN_GENERATED_RPM = 16;
    public static final int MAX_GENERATED_RPM = 64;
    public static final int STRESS_CAPACITY = 1024;
    public static final int EJECT_INTERVAL = 16;

    protected final FluidTank steamTank = new FluidTank(STEAM_TANK_CAPACITY,
        stack -> CNFluids.isSteam(stack.getFluid()));
    protected final FluidTank waterTank = new FluidTank(WATER_TANK_CAPACITY,
        stack -> stack.getFluid() == Fluids.WATER);

    protected int ejectTimer;
    protected float generatedSpeed;
    protected int lastSteamUsed;
    protected int soundCooldown;

    public SteamTurbineBlockEntity(BlockEntityType<?> type, BlockPos pos, BlockState state) {
        super(type, pos, state);
    }

    @Override
    public float getGeneratedSpeed() {
        if (!CNBlocks.STEAM_TURBINE.has(getBlockState()))
            return 0;
        return generatedSpeed;
    }

    @Override
    public void tick() {
        super.tick();
        if (level.isClientSide) {
            tickAudio();
            return;
        }

        int consumed = consumeSteam();
        lastSteamUsed = consumed;
        float target = targetSpeed(consumed);
        if (generatedSpeed != target) {
            generatedSpeed = target;
            updateGeneratedRotation();
        }

        ejectWater();

        setChanged();
    }

    protected float targetSpeed(int consumed) {
        if (consumed <= 0)
            return 0;
        float fraction = Math.min(1f, consumed / (float) STEAM_PER_TICK);
        return MIN_GENERATED_RPM + (MAX_GENERATED_RPM - MIN_GENERATED_RPM) * fraction;
    }

    @Override
    public void tickAudio() {
        super.tickAudio();
        if (getSpeed() == 0)
            return;
        if (--soundCooldown > 0)
            return;

        float speedFraction = Math.abs(getTheoreticalSpeed()) / (float) MAX_GENERATED_RPM;
        float pitch = 0.6f + speedFraction * 0.9f;
        float volume = 0.15f + speedFraction * 0.35f;
        AllSoundEvents.STEAM.playAt(level, worldPosition, volume, pitch, false);
        soundCooldown = 8;
    }

    protected int consumeSteam() {
        FluidStack steam = steamTank.drain(STEAM_PER_TICK, FluidAction.SIMULATE);
        if (steam.isEmpty()) {
            if (lastSteamUsed != 0) {
                lastSteamUsed = 0;
                sendData();
            }
            return 0;
        }

        steamTank.drain(steam.getAmount(), FluidAction.EXECUTE);
        int water = steam.getAmount() / STEAM_PER_WATER;
        if (water > 0)
            waterTank.fill(new FluidStack(Fluids.WATER, water), FluidAction.EXECUTE);
        return steam.getAmount();
    }

    protected void ejectWater() {
        if (waterTank.isEmpty())
            return;
        if (++ejectTimer % EJECT_INTERVAL != 0)
            return;

        for (Direction side : Direction.values()) {
            var target = level.getCapability(Capabilities.FluidHandler.BLOCK,
                worldPosition.relative(side), side.getOpposite());
            if (target == null)
                continue;

            FluidStack water = waterTank.drain(waterTank.getFluidAmount(), FluidAction.SIMULATE);
            if (water.isEmpty())
                return;

            int accepted = target.fill(water, FluidAction.EXECUTE);
            if (accepted > 0)
                waterTank.drain(accepted, FluidAction.EXECUTE);
        }
    }

    public FluidTank getSteamTank() {
        return steamTank;
    }

    public FluidTank getWaterTank() {
        return waterTank;
    }

    public IFluidHandler getFluidCapability() {
        return new TurbineFluidHandler();
    }

    public class TurbineFluidHandler implements IFluidHandler {

        @Override
        public int getTanks() {
            return 2;
        }

        @Override
        public FluidStack getFluidInTank(int tank) {
            return tank == 0 ? steamTank.getFluid() : waterTank.getFluid();
        }

        @Override
        public int getTankCapacity(int tank) {
            return tank == 0 ? STEAM_TANK_CAPACITY : WATER_TANK_CAPACITY;
        }

        @Override
        public boolean isFluidValid(int tank, FluidStack stack) {
            return tank == 0 ? CNFluids.isSteam(stack.getFluid()) : stack.getFluid() == Fluids.WATER;
        }

        @Override
        public int fill(FluidStack resource, FluidAction action) {
            if (!CNFluids.isSteam(resource.getFluid()))
                return 0;
            return steamTank.fill(resource, action);
        }

        @Override
        public FluidStack drain(FluidStack resource, FluidAction action) {
            if (resource.getFluid() != Fluids.WATER)
                return FluidStack.EMPTY;
            return waterTank.drain(resource, action);
        }

        @Override
        public FluidStack drain(int maxDrain, FluidAction action) {
            return waterTank.drain(maxDrain, action);
        }
    }


    @Override
    public void write(CompoundTag tag, HolderLookup.Provider registries, boolean clientPacket) {
        super.write(tag, registries, clientPacket);
        tag.put("SteamTank", steamTank.writeToNBT(registries, new CompoundTag()));
        tag.put("WaterTank", waterTank.writeToNBT(registries, new CompoundTag()));
        tag.putFloat("GeneratedSpeed", generatedSpeed);
    }

    @Override
    public void read(CompoundTag tag, HolderLookup.Provider registries, boolean clientPacket) {
        super.read(tag, registries, clientPacket);
        steamTank.readFromNBT(registries, tag.getCompound("SteamTank"));
        waterTank.readFromNBT(registries, tag.getCompound("WaterTank"));
        generatedSpeed = tag.getFloat("GeneratedSpeed");
    }
}
