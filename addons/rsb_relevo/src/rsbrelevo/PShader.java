package rsbrelevo;

import me.zed_0xff.zombie_buddy.Patch;

/**
 * K57: o chão e as árvores ao longe (far.vert, far_tree.vert) leem o relevo pela posição absoluta da
 * célula (uCellWorld), sem passar pela câmera. Este patch ajusta, na memória, o texto do shader de
 * relevo do Viewpoint quando ele é lido: toda leitura da grade passa a descontar a origem do nosso
 * arquivo (uniforme uRsbOrigem, zero fora do nosso mapa). Os arquivos do Viewpoint não mudam.
 */
@Patch(className = "viewpoint.platform.Shaders", methodName = "read")
public final class PShader {
    @Patch.OnExit(suppress = Throwable.class)
    public static void exit(@Patch.Argument(0) String nome, @Patch.Return(readOnly = false) String texto) {
        texto = Relevo.shader(nome, texto);
    }
}
