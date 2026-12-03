package rsbrelevo;

import me.zed_0xff.zombie_buddy.Patch;

/** K61 (diagnóstico): célula do mundo distante lida do cache do Viewpoint (LodCache). */
@Patch(className = "viewpoint.far.FarCell", methodName = "decode")
public final class PCelulaCache {
    @Patch.OnExit(suppress = Throwable.class)
    public static void exit(@Patch.Return Object celula) {
        Longe.celula(celula, "do cache");
    }
}
