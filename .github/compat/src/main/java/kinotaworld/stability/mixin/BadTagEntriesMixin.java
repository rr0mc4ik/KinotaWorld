package kinotaworld.stability.mixin;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.packs.resources.ResourceManager;
import net.minecraft.tags.TagEntry;
import net.minecraft.tags.TagLoader;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfoReturnable;

@Mixin(value = TagLoader.class, remap = false)
abstract class BadTagEntriesMixin {
    @Inject(method = "load", at = @At("RETURN"), require = 1)
    private void kinotaworld$repairKnownEntries(ResourceManager resources,
            CallbackInfoReturnable<Map<ResourceLocation, List<TagLoader.EntryWithSource>>> callback) {
        var tags = callback.getReturnValue();
        ResourceLocation smokeleaf = ResourceLocation.parse("smokeleafindustries:has_structure/smokeleaf_house_biomes");
        var biomes = tags.get(smokeleaf);
        if (biomes != null) {
            var corrected = new ArrayList<TagLoader.EntryWithSource>();
            boolean changed = false;
            for (var entry : biomes) {
                if ("mod/smokeleafindustries".equals(entry.source()) && "#miencraft:is_plains".equals(entry.entry().toString())) {
                    corrected.add(new TagLoader.EntryWithSource(TagEntry.element(ResourceLocation.parse("minecraft:plains")), entry.source()));
                    corrected.add(new TagLoader.EntryWithSource(TagEntry.element(ResourceLocation.parse("minecraft:sunflower_plains")), entry.source()));
                    changed = true;
                } else corrected.add(entry);
            }
            if (changed) tags.put(smokeleaf, corrected);
        }
        ResourceLocation wrench = ResourceLocation.parse("create:wrench_pickup");
        var blocks = tags.get(wrench);
        if (blocks != null) {
            var corrected = new ArrayList<TagLoader.EntryWithSource>();
            boolean changed = false;
            for (var entry : blocks) {
                String id = entry.entry().toString();
                if ("mod/createbb".equals(entry.source()) && (id.equals("createbb:brass_call_bell") || id.equals("createbb:trapped_brass_call_bell"))) {
                    corrected.add(new TagLoader.EntryWithSource(TagEntry.optionalElement(ResourceLocation.parse(id)), entry.source()));
                    changed = true;
                } else corrected.add(entry);
            }
            if (changed) tags.put(wrench, corrected);
        }
    }
}
