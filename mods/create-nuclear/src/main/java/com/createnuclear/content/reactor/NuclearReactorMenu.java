package com.createnuclear.content.reactor;

import com.createnuclear.registry.CNMenuTypes;
import net.minecraft.network.RegistryFriendlyByteBuf;
import net.minecraft.network.chat.Component;
import net.minecraft.world.entity.player.Inventory;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.inventory.AbstractContainerMenu;
import net.minecraft.world.inventory.ContainerData;
import net.minecraft.world.inventory.SimpleContainerData;
import net.minecraft.world.inventory.Slot;
import net.minecraft.world.item.ItemStack;
import net.minecraft.core.BlockPos;
import net.minecraft.world.inventory.MenuType;
import net.neoforged.neoforge.items.IItemHandler;
import net.neoforged.neoforge.items.ItemStackHandler;
import net.neoforged.neoforge.items.SlotItemHandler;

public class NuclearReactorMenu extends AbstractContainerMenu {

    public static final int DATA_COUNT = 6;
    public static final int DATA_FUEL_TICKS = 0;
    public static final int DATA_TEMPERATURE = 1;
    public static final int DATA_WATER = 2;
    public static final int DATA_STEAM = 3;
    public static final int DATA_SCRAM = 4;
    public static final int DATA_FORMED = 5;

    private final IItemHandler fuelHandler;
    private final ContainerData data;

    public static NuclearReactorMenu createClient(MenuType<NuclearReactorMenu> type, int id, Inventory inv,
        RegistryFriendlyByteBuf buf) {
        BlockPos pos = buf.readBlockPos();
        if (inv.player.level().getBlockEntity(pos) instanceof NuclearReactorBlockEntity be)
            return new NuclearReactorMenu(type, id, inv, be);
        return new NuclearReactorMenu(type, id, inv, new ItemStackHandler(1), new SimpleContainerData(DATA_COUNT));
    }

    public NuclearReactorMenu(MenuType<NuclearReactorMenu> type, int id, Inventory inv, NuclearReactorBlockEntity be) {
        this(type, id, inv, be.getFuelInventory(), new ReactorData(be));
    }

    public NuclearReactorMenu(MenuType<NuclearReactorMenu> type, int id, Inventory inv, IItemHandler fuel,
        ContainerData data) {
        super(type, id);
        this.fuelHandler = fuel;
        this.data = data;

        addSlot(new SlotItemHandler(fuelHandler, 0, 79, 35));

        for (int row = 0; row < 3; row++)
            for (int col = 0; col < 9; col++)
                addSlot(new Slot(inv, col + row * 9 + 9, 8 + col * 18, 83 + row * 18));
        for (int col = 0; col < 9; col++)
            addSlot(new Slot(inv, col, 8 + col * 18, 141));

        addDataSlots(data);
    }

    @Override
    public ItemStack quickMoveStack(Player player, int index) {
        Slot slot = slots.get(index);
        if (!slot.hasItem())
            return ItemStack.EMPTY;

        ItemStack stack = slot.getItem();
        ItemStack original = stack.copy();

        if (index == 0) {
            if (!moveItemStackTo(stack, 1, slots.size(), true))
                return ItemStack.EMPTY;
        } else {
            if (!(fuelHandler instanceof ItemStackHandler handler)
                || !handler.isItemValid(0, stack)
                || !moveItemStackTo(stack, 0, 1, false))
                return ItemStack.EMPTY;
        }

        if (stack.isEmpty())
            slot.setByPlayer(ItemStack.EMPTY);
        else
            slot.setChanged();
        return original;
    }

    @Override
    public boolean stillValid(Player player) {
        return true;
    }

    public int fuelTicks() {
        return data.get(DATA_FUEL_TICKS);
    }

    public int temperature() {
        return data.get(DATA_TEMPERATURE);
    }

    public int waterAmount() {
        return data.get(DATA_WATER);
    }

    public int steamAmount() {
        return data.get(DATA_STEAM);
    }

    public boolean scrammed() {
        return data.get(DATA_SCRAM) != 0;
    }

    public boolean formed() {
        return data.get(DATA_FORMED) != 0;
    }

    private static class ReactorData implements ContainerData {
        private final NuclearReactorBlockEntity be;

        ReactorData(NuclearReactorBlockEntity be) {
            this.be = be;
        }

        @Override
        public int get(int index) {
            return switch (index) {
                case DATA_FUEL_TICKS -> be.fuelTicks();
                case DATA_TEMPERATURE -> (int) be.getTemperature();
                case DATA_WATER -> be.waterAmount();
                case DATA_STEAM -> be.steamAmount();
                case DATA_SCRAM -> be.isScrammed() ? 1 : 0;
                case DATA_FORMED -> be.isFormed() ? 1 : 0;
                default -> 0;
            };
        }

        @Override
        public void set(int index, int value) {
        }

        @Override
        public int getCount() {
            return DATA_COUNT;
        }
    }
}
