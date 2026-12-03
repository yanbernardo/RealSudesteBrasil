package rsbrelevo;

import java.io.File;
import java.lang.reflect.Field;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.HashMap;
import java.util.Map;

/**
 * K61: marcos (o Cristo) vistos de longe no Viewpoint.
 *
 * Fora dos chunks carregados, o Viewpoint 0.1.7 monta o "mundo distante" a partir dos arquivos do mapa:
 * cada peça vira uma coluna (caixa) com a cor de uma tabela que só tem as peças do jogo original
 * (FarColours); peça nova fica com a cor do chão. No Corcovado, o Cristo virava uma coluna verde, igual
 * à mata, e sumia. Para cada peça listada em media/relevo/rsb_longe.txt (scripts/gerador/marco_longe.py)
 * este código ajusta o tipo devolvido por FarTiles.of:
 *   - cor: a da lista (pedra clara);
 *   - coluna 1 (pedestal e corpo): caixa sólida do andar inteiro; coluna 0 (braços, no ar): sem caixa,
 *     para não virar uma parede até o chão;
 *   - a peça em relevo (a mesma figura isométrica, em 3D) passa a ser desenhada em todas as distâncias
 *     do mundo distante (S_THING com north = 1, que o Viewpoint guarda até no modo leve).
 * Só mexe em peças da lista; nunca nos tipos compartilhados do Viewpoint (EMPTY e afins). Qualquer erro
 * desliga só esta parte e escreve uma linha "[RSB Relevo]" no console.txt.
 */
public final class Longe {
    static final String ARQUIVO = "media/relevo/rsb_longe.txt";
    static final byte SOLID = 4, NONE = 0, S_THING = 3;

    static volatile boolean quebrado;
    static Map<String, float[]> tabela;      // nome -> {coluna, altura, cor}
    static long proximaTentativa;
    static Field fKind, fHeight, fColour, fShell, fNorth, fPage, fMesh, fVerts;
    static Object[] compartilhados;
    static volatile int ajustadas;
    static volatile boolean avisouSemArte;

    private Longe() {}

    /** Lê a lista uma vez (ou de novo a cada 10 s enquanto ela não aparece, p.ex. antes dos mods). */
    private static synchronized Map<String, float[]> tabela(ClassLoader cl) throws Exception {
        if (tabela != null) return tabela;
        long agora = System.currentTimeMillis();
        if (agora < proximaTentativa) return null;
        proximaTentativa = agora + 10_000;
        Class<?> zfs = Class.forName("zombie.ZomboidFileSystem", true, cl);
        Object fs = zfs.getField("instance").get(null);
        if (fs == null) return null;
        String caminho = (String) zfs.getMethod("getString", String.class).invoke(fs, ARQUIVO);
        if (caminho == null || !new File(caminho).isFile()) return null;
        Map<String, float[]> t = new HashMap<>();
        for (String l : Files.readAllLines(new File(caminho).toPath(), StandardCharsets.UTF_8)) {
            l = l.trim();
            if (l.isEmpty() || l.startsWith("#")) continue;
            String[] p = l.split("\\s+");
            if (p.length < 6) continue;
            int cor = (Integer.parseInt(p[3]) & 255) << 16 | (Integer.parseInt(p[4]) & 255) << 8 | (Integer.parseInt(p[5]) & 255);
            t.put(p[0], new float[] {Integer.parseInt(p[1]), Float.parseFloat(p[2]), cor});
        }
        tabela = t;
        Relevo.log("marcos de longe: " + t.size() + " peças lidas de " + caminho);
        return t;
    }

    private static Field campo(Class<?> c, String nome) throws ReflectiveOperationException {
        Field f = c.getDeclaredField(nome);
        f.setAccessible(true);
        return f;
    }

    private static void refletir(Class<?> tile) throws ReflectiveOperationException {
        Class<?> tiles = tile.getDeclaringClass();   // viewpoint.far.FarTiles
        fKind = campo(tile, "kind");
        fHeight = campo(tile, "height");
        fColour = campo(tile, "colour");
        fShell = campo(tile, "shell");
        fNorth = campo(tile, "north");
        fPage = campo(tile, "page");
        fMesh = campo(tile, "mesh");
        compartilhados = new Object[] {campo(tiles, "EMPTY").get(null), campo(tiles, "SPOT").get(null),
                campo(tiles, "PLACEHOLDER_SPOT").get(null)};
    }

    /** Saída de FarTiles.of(nome): ajusta o tipo das peças de marco da lista. */
    public static void tile(String nome, Object tile) {
        if (quebrado || nome == null || tile == null || !nome.startsWith("rsb_")) return;
        try {
            Map<String, float[]> t = tabela(tile.getClass().getClassLoader());
            if (t == null) return;
            float[] v = t.get(nome);
            if (v == null) return;
            if (fKind == null) refletir(tile.getClass());
            for (Object c : compartilhados) {
                if (c == tile) {
                    if (!avisouSemArte) {
                        avisouSemArte = true;
                        Relevo.log("marcos de longe: a peça " + nome + " ainda não tinha imagem; fica como o Viewpoint fez");
                    }
                    return;
                }
            }
            fKind.setByte(tile, v[0] != 0 ? SOLID : NONE);
            fHeight.setFloat(tile, v[1]);
            fColour.setInt(tile, (int) v[2]);
            Object mesh = fMesh.get(tile);
            if (mesh != null && fPage.get(tile) != null) {
                if (fVerts == null) fVerts = campo(mesh.getClass(), "vertCount");
                if (fVerts.getInt(mesh) > 0) {
                    fShell.setByte(tile, S_THING);
                    fNorth.setByte(tile, (byte) 1);
                }
            }
            if (ajustadas++ == 0) Relevo.log("marcos de longe: cor e forma ajustadas no mundo distante (" + nome + ")");
        } catch (Throwable e) {
            quebrado = true;
            Relevo.log("marcos de longe desligados por erro: " + e);
        }
    }
}
