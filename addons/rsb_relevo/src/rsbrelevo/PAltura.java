package rsbrelevo;

import me.zed_0xff.zombie_buddy.Patch;

@Patch(className = "viewpoint.render.FarRelief$Field", methodName = "metresAt")
public final class PAltura {
    @Patch.OnEnter
    public static void enter(@Patch.This Object self,
                             @Patch.Argument(value = 0, readOnly = false) double x,
                             @Patch.Argument(value = 1, readOnly = false) double y) {
        if (Relevo.nossoCampo(self)) {
            x = x - Relevo.x0;
            y = y - Relevo.y0;
        }
    }
}
