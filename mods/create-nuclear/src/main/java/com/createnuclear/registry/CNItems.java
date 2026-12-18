package com.createnuclear.registry;

import com.createnuclear.CreateNuclear;
import com.tterrag.registrate.util.entry.ItemEntry;
import net.minecraft.world.item.Item;

public class CNItems {
    public static final ItemEntry<Item> URANIUM =
        CreateNuclear.REGISTRATE.item("uranium", Item::new)
            .properties(p -> p.stacksTo(16))
            .register();

    public static void register() {
    }
}
