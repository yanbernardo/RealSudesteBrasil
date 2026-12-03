package rsbrelevo;

import me.zed_0xff.zombie_buddy.Patch;

@Patch(className = "viewpoint.render.FarRelief", methodName = "apply")
public final class PCamera {
    @Patch.OnExit(suppress = Throwable.class)
    public static void exit(@Patch.Argument(0) Object programa, @Patch.Argument(1) Object cena) {
        Relevo.camera(programa, cena);
    }
}
