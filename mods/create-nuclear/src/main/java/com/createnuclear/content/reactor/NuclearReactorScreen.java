package com.createnuclear.content.reactor;

import com.createnuclear.CreateNuclear;
import net.minecraft.client.gui.GuiGraphics;
import net.minecraft.client.gui.screens.inventory.AbstractContainerScreen;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.entity.player.Inventory;
import net.minecraft.world.item.ItemStack;

import java.util.List;

public class NuclearReactorScreen extends AbstractContainerScreen<NuclearReactorMenu> {

    private static final ResourceLocation BACKGROUND =
        ResourceLocation.fromNamespaceAndPath(CreateNuclear.MOD_ID, "textures/gui/nuclear_reactor.png");

    public NuclearReactorScreen(NuclearReactorMenu menu, Inventory inv, Component title) {
        super(menu, inv, title);
        imageWidth = 176;
        imageHeight = 166;
    }

    @Override
    protected void renderBg(GuiGraphics graphics, float partialTick, int mouseX, int mouseY) {
        graphics.blit(BACKGROUND, leftPos, topPos, 0, 0, imageWidth, imageHeight);
    }

    @Override
    public void render(GuiGraphics graphics, int mouseX, int mouseY, float partialTick) {
        super.render(graphics, mouseX, mouseY, partialTick);

        int temp = menu.temperature();
        int tempColor = menu.scrammed() ? 0xFF5555 : (temp >= 600 ? 0xFFAA00 : 0x55FF55);
        graphics.drawString(font, "Core: " + temp + "°C", leftPos + 8, topPos + 20, tempColor, false);
        graphics.drawString(font, "Water: " + menu.waterAmount() + " mB", leftPos + 8, topPos + 31, 0x5555FF, false);
        graphics.drawString(font, "Steam: " + menu.steamAmount() + " mB", leftPos + 8, topPos + 42, 0xAAAAAA, false);

        if (menu.scrammed())
            graphics.drawString(font, "SCRAM!", leftPos + 108, topPos + 20, 0xFF5555, false);

        String structure = menu.formed() ? "3x3x3 OK" : "standalone";
        graphics.drawString(font, structure, leftPos + 108, topPos + 31, menu.formed() ? 0x55FFFF : 0x888888, false);

        int fuelMinutes = menu.fuelTicks() / 1200;
        String fuelText = menu.fuelTicks() > 0 ? fuelMinutes + " min" : "Empty";
        graphics.drawString(font, "Fuel: " + fuelText, leftPos + 62, topPos + 55, 0x55FF55, false);

        renderTooltip(graphics, mouseX, mouseY);
    }

    @Override
    protected void renderLabels(GuiGraphics graphics, int mouseX, int mouseY) {
        graphics.drawString(font, title, leftPos + 8, topPos + 6, 0x404040, false);
        graphics.drawString(font, playerInventoryTitle, leftPos + 8, topPos + 69, 0x404040, false);
    }

    @Override
    public List<Component> getTooltipFromContainerItem(ItemStack stack) {
        return super.getTooltipFromContainerItem(stack);
    }
}
