package rsbrelevo;

import me.zed_0xff.zombie_buddy.Patch;

/**
 * K61: o mundo distante do Viewpoint classifica cada peça do mapa uma vez (FarTiles.of) e guarda o
 * resultado. Para as peças de marco listadas em media/relevo/rsb_longe.txt, este patch ajusta o
 * resultado: cor de pedra em vez da cor do chão, caixa só no corpo do marco e a peça em relevo
 * desenhada em todas as distâncias (Longe.tile).
 */
@Patch(className = "viewpoint.far.FarTiles", methodName = "of")
public final class PLonge {
    @Patch.OnExit(suppress = Throwable.class)
    public static void exit(@Patch.Argument(0) String nome, @Patch.Return Object tile) {
        Longe.tile(nome, tile);
    }
}
