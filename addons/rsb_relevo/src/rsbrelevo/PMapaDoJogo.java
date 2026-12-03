package rsbrelevo;

import me.zed_0xff.zombie_buddy.Patch;

@Patch(className = "viewpoint.far.ReliefPyramid", methodName = "file")
public final class PMapaDoJogo {
    @Patch.OnExit(suppress = Throwable.class)
    public static void exit(@Patch.Return(readOnly = false) java.io.File arquivo) {
        if (Relevo.ativo) {
            arquivo = null;
        }
    }
}
