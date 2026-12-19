package kinotaworld.stability.mixin;

import com.sk89q.worldedit.util.Direction;
import java.util.Locale;
import java.util.Map;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.StateDefinition;
import net.minecraft.world.level.block.state.properties.DirectionProperty;
import net.minecraft.world.level.block.state.properties.EnumProperty;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Redirect;

@Mixin(targets = "com.sk89q.worldedit.neoforge.internal.NeoForgeTransmogrifier", remap = false)
abstract class WorldEditDirectionMixin {
    @Redirect(method = "transmogToMinecraftProperties", at = @At(value = "INVOKE",
        target = "Ljava/util/Map$Entry;getValue()Ljava/lang/Object;"), require = 1)
    private static Object kinotaworld$normalizeEnum(Map.Entry<?, ?> entry,
            StateDefinition<?, ?> definition, BlockState state, Map<?, ?> states) {
        Object value = entry.getValue();
        if (value instanceof Direction direction &&
                entry.getKey() instanceof com.sk89q.worldedit.registry.state.Property<?> key) {
            var property = definition.getProperty(key.getName());
            if (property instanceof EnumProperty<?> && !(property instanceof DirectionProperty)) {
                String serialized = direction.name().toLowerCase(Locale.ROOT);
                // Only coerce values which the actual property accepts.
                if (property.getValue(serialized).isPresent()) return serialized;
            }
        }
        return value;
    }
}
