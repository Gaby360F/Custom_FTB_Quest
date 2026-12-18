package com.createnuclear.registry;

import com.createnuclear.CreateNuclear;
import com.createnuclear.content.reactor.NuclearReactorMenu;
import com.createnuclear.content.reactor.NuclearReactorScreen;
import com.tterrag.registrate.util.entry.MenuEntry;

public class CNMenuTypes {
    public static final MenuEntry<NuclearReactorMenu> NUCLEAR_REACTOR =
        CreateNuclear.REGISTRATE.menu("nuclear_reactor",
            NuclearReactorMenu::createClient,
            () -> NuclearReactorScreen::new)
            .register();

    public static void register() {
    }
}
