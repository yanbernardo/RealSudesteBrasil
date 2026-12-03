package rsbrelevo;

import me.zed_0xff.zombie_buddy.Patch;

@Patch(className = "viewpoint.far.Relief", methodName = "frame")
public final class PQuadro {
    @Patch.OnEnter
    public static void enter(@Patch.Argument(0) Object frame) {
        Relevo.quadro(frame);
    }
}
