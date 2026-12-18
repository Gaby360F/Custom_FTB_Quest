package com.createnuclear.content.reactor;

import com.createnuclear.registry.CNBlockEntities;
import net.minecraft.core.BlockPos;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.EntityBlock;
import net.minecraft.world.level.block.entity.BlockEntity;
import net.minecraft.world.level.block.state.BlockState;
import org.jetbrains.annotations.Nullable;

public class NuclearReactorBlock extends Block implements EntityBlock {

    public NuclearReactorBlock(Properties properties) {
        super(properties);
    }

    @Override
    public @Nullable BlockEntity newBlockEntity(BlockPos pos, BlockState state) {
        return CNBlockEntities.NUCLEAR_REACTOR.create(pos, state);
    }
}
