package rsbrelevo;

import me.zed_0xff.zombie_buddy.Patch;

/** K61 (diagnóstico, 7º teste): ShellMesher.thing desenha a arte de uma peça solta no shell distante. */
@Patch(className = "viewpoint.far.ShellMesher", methodName = "thing")
public final class PShellCoisa {
    @Patch.OnExit(suppress = Throwable.class)
    public static void exit(@Patch.Argument(1) Object tile, @Patch.Argument(2) int x, @Patch.Argument(3) int y,
                            @Patch.Argument(4) int z, @Patch.Argument(6) int leve, @Patch.Return boolean feito) {
        Longe.shell(leve != 0 ? "thing leve" : "thing cheio", tile, x, y, z, feito);
    }
}
