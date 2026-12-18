package com.createnuclear.content.reactor;

import net.minecraft.ChatFormatting;
import net.minecraft.network.chat.Component;

import java.util.List;

final class CreateLangHelper {
    private CreateLangHelper() {
    }

    static void forGoggles(List<Component> tooltip, String labelKey, String value, ChatFormatting color) {
        tooltip.add(Component.translatable(labelKey)
            .withStyle(ChatFormatting.GRAY));
        tooltip.add(Component.literal(" " + value)
            .withStyle(color));
    }
}
