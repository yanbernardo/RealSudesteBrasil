package rsbrelevo;

import me.zed_0xff.zombie_buddy.Patch;

/** K61 (diagnóstico): célula do mundo distante montada a partir do mapa; o Longe anota no console.txt
 *  as que têm peças de marco (quantos quadrados com a cor do marco e a altura deles). */
@Patch(className = "viewpoint.far.FarCell", methodName = "read")
public final class PCelula {
    @Patch.OnExit(suppress = Throwable.class)
    public static void exit(@Patch.Return Object celula) {
        Longe.celula(celula, "montada");
    }
}
