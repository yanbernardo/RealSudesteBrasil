package rsbrelevo;

import me.zed_0xff.zombie_buddy.Patch;

@Patch(className = "viewpoint.far.ReliefData", methodName = "blockError")
public final class PBloco {
    @Patch.OnEnter
    public static void enter(@Patch.This Object self,
                             @Patch.Argument(value = 0, readOnly = false) int x,
                             @Patch.Argument(value = 1, readOnly = false) int y) {
        if (Relevo.nossoDado(self)) {
            x = x - Relevo.x0 / 64;
            y = y - Relevo.y0 / 64;
        }
    }
}
