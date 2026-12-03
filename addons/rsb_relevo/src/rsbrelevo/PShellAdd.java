package rsbrelevo;

import me.zed_0xff.zombie_buddy.Patch;

/** K61 (diagnóstico, 7º teste): de perto do mar até ~640 quadrados, o Viewpoint não desenha as caixas do
 *  mundo distante onde há "shell" (far.frag descarta), só a arte das peças (ShellMesher.add/thing).
 *  Este patch anota no console.txt se as peças do Cristo passam por ali e se são desenhadas. */
@Patch(className = "viewpoint.far.ShellMesher", methodName = "add")
public final class PShellAdd {
    @Patch.OnExit(suppress = Throwable.class)
    public static void exit(@Patch.Argument(1) Object tile, @Patch.Argument(3) int x, @Patch.Argument(4) int y,
                            @Patch.Argument(5) int z, @Patch.Return boolean feito) {
        Longe.shell("add", tile, x, y, z, feito);
    }
}
