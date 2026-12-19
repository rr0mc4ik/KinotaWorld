package kinotaworld.stability.mixin;

import net.neoforged.neoforge.items.IItemHandler;
import net.neoforged.neoforge.items.wrapper.InvWrapper;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Redirect;

@Mixin(targets = "snownee.jade.util.JadeForgeUtils$1", remap = false)
abstract class JadeInventoryMixin {
    @Redirect(method = "getSlotCount(Lnet/neoforged/neoforge/items/IItemHandler;)I",
        at = @At(value = "INVOKE", target = "Lnet/neoforged/neoforge/items/IItemHandler;getSlots()I"), require = 1)
    private int kinotaworld$skipInvalidWrapper(IItemHandler handler) {
        if (handler instanceof InvWrapper wrapper && wrapper.getInv() == null) return 0;
        return handler.getSlots();
    }
}
