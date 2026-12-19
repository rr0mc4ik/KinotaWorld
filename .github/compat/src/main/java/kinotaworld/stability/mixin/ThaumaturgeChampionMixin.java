package kinotaworld.stability.mixin;

import com.llamalad7.mixinextras.injector.wrapmethod.WrapMethod;
import com.llamalad7.mixinextras.injector.wrapoperation.Operation;
import java.util.concurrent.atomic.AtomicBoolean;
import net.neoforged.neoforge.event.entity.living.LivingDropsEvent;
import org.slf4j.LoggerFactory;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.Unique;

@Mixin(targets = "com.leclowndu93150.thaumaturge.content.entity.champion.ChampionEvents", remap = false)
abstract class ThaumaturgeChampionMixin {
    @Unique private static final AtomicBoolean kinotaworld$reported = new AtomicBoolean();
    @WrapMethod(method = "onLivingDrops")
    private static void kinotaworld$guardChampionBonus(LivingDropsEvent event, Operation<Void> original) {
        try {
            original.call(event);
        } catch (ArrayIndexOutOfBoundsException exception) {
            // Do not abort other mods' normal LivingDropsEvent listeners. Do not retry partially-awarded bonuses.
            if (kinotaworld$reported.compareAndSet(false, true)) {
                LoggerFactory.getLogger("KinotaWorldStability").warn(
                    "Thaumaturge champion bonus failed; normal drop processing can continue. Further identical failures are suppressed.", exception);
            }
        }
    }
}
