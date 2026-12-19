package kinotaworld.stability.mixin;

import net.minecraft.network.protocol.common.custom.CustomPacketPayload;
import net.neoforged.neoforge.network.handling.IPayloadContext;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Redirect;

@Mixin(targets = "org.dimdev.dimdoors.DimensionalDoorsNeoForge$PlayPayloadHandlerReturnable", remap = false)
abstract class DimDoorsReplyMixin {
    @Redirect(method = "handle", at = @At(value = "INVOKE",
        target = "Lnet/neoforged/neoforge/network/handling/IPayloadContext;handle(Lnet/minecraft/network/protocol/common/custom/CustomPacketPayload;)V"), require = 1)
    private void kinotaworld$replyToRemote(IPayloadContext context, CustomPacketPayload payload) {
        context.reply(payload);
    }
}
