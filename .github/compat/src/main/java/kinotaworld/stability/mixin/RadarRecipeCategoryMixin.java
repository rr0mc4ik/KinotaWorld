package kinotaworld.stability.mixin;

import com.google.gson.JsonElement;
import com.llamalad7.mixinextras.injector.wrapmethod.WrapMethod;
import com.llamalad7.mixinextras.injector.wrapoperation.Operation;
import java.util.Map;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.packs.resources.ResourceManager;
import net.minecraft.util.profiling.ProfilerFiller;
import net.minecraft.world.item.crafting.RecipeManager;
import org.spongepowered.asm.mixin.Mixin;

@Mixin(value = RecipeManager.class, remap = false)
abstract class RadarRecipeCategoryMixin {
    @WrapMethod(method = "apply(Ljava/util/Map;Lnet/minecraft/server/packs/resources/ResourceManager;Lnet/minecraft/util/profiling/ProfilerFiller;)V")
    private void kinotaworld$fixRadarCategories(Map<ResourceLocation, JsonElement> recipes,
            ResourceManager resources, ProfilerFiller profiler, Operation<Void> original) {
        // Normalize before KubeJS and vanilla read the recipes; leave other namespaces and fields alone.
        for (var pair : recipes.entrySet()) {
            if (!"create_radar".equals(pair.getKey().getNamespace()) || !pair.getValue().isJsonObject()) continue;
            var object = pair.getValue().getAsJsonObject();
            var category = object.get("category");
            var type = object.get("type");
            if (type == null || !type.isJsonPrimitive() ||
                !("minecraft:crafting_shaped".equals(type.getAsString()) || "minecraft:crafting_shapeless".equals(type.getAsString()))) continue;
            if (category != null && category.isJsonPrimitive() && category.getAsJsonPrimitive().isString()
                    && "tools".equals(category.getAsString())) object.addProperty("category", "misc");
        }
        original.call(recipes, resources, profiler);
    }
}
