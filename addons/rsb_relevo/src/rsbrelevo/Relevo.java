package rsbrelevo;

import java.io.File;
import java.io.IOException;
import java.lang.reflect.Constructor;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;

/**
 * Real Sudeste Brasil - Relevo (Etapa 2.7, D-26): relevo visual do Viewpoint num mapa RSB.
 *
 * O Viewpoint 0.1.7 guarda o relevo numa grade de alturas lida a partir do quadrado (0, 0) do mundo
 * e só monta essa grade para o mapa original (Muldraugh). O nosso mapa fica longe do (0, 0) (perto de
 * 69000, 65000). Então este addon:
 *   1. lê o nosso arquivo de alturas (media/relevo/rsb_relevo.bin, gravado por scripts/gerador/relevo.py
 *      e instalado junto com o mapa), monta com ele a grade do Viewpoint e a entrega (Relief.loaded),
 *      só quando o mundo carregado é o do arquivo e o Viewpoint não tem relevo próprio;
 *   2. desloca para a origem do arquivo (x0, y0) toda leitura da grade com coordenadas do mundo: no
 *      processador (Field.metresAt/waterAt, ReliefData.node/top/low/blockError, como o addon de relevo
 *      do Real USA) e na placa de vídeo: o texto do shader de relevo é ajustado na memória quando o
 *      Viewpoint o lê (PShader, K57), e toda leitura da grade desconta a origem (uniforme uRsbOrigem).
 *      Assim valem tanto o perto (câmera) quanto o longe (células pela posição absoluta, uCellWorld).
 *      Os arquivos do Viewpoint não mudam.
 *
 * Tudo por reflexão e dentro de try/catch: qualquer erro desliga o addon (o Viewpoint segue sem relevo
 * no nosso mapa) e escreve uma linha "[RSB Relevo]" no console.txt. Não mexe em nada fora do nosso mundo.
 */
public final class Relevo {
    static final String VERSAO = "0.3.7";
    static final String ARQUIVO = "media/relevo/rsb_relevo.bin";

    /** Verdadeiro só com a nossa grade instalada no Viewpoint e o nosso mundo carregado. */
    public static volatile boolean ativo;
    static volatile boolean quebrado;

    static Object campo;          // viewpoint.render.FarRelief$Field
    static Object dado;           // viewpoint.far.ReliefData
    public static int x0, y0;
    static String mapa;
    static boolean semArquivo;
    static String ultimoAviso = "";

    // reflexão (Viewpoint)
    static Field fLoaded, fSceneRelief, fLiftGrid, fLiftCamX, fLiftCamY;
    static Method mLoaded, mWalled, mHas, mSet, mSet1, mSet4;
    static Field fIsoInstance;
    static Method mIsoGetMap;

    private Relevo() {}

    static void log(String s) {
        System.out.println("[RSB Relevo] " + s);
    }

    static void avisar(String s) {
        if (!s.equals(ultimoAviso)) {
            ultimoAviso = s;
            log(s);
        }
    }

    static void falhar(Throwable t) {
        quebrado = true;
        ativo = false;
        log("desligado por erro: " + t);
        try {
            // sem os deslocamentos a grade seria lida no lugar errado: devolve o Viewpoint ao normal
            if (fLoaded != null && dado != null && fLoaded.get(null) == dado) {
                fLoaded.set(null, null);
                if (mWalled != null) mWalled.invoke(null, (Object) null);
            }
        } catch (Throwable ignorado) {
            // nada a fazer
        }
    }

    private static Field campoDe(Class<?> c, String nome) throws ReflectiveOperationException {
        Field f = c.getDeclaredField(nome);
        f.setAccessible(true);
        return f;
    }

    private static Method metodoDe(Class<?> c, String nome, Class<?>... tipos) throws ReflectiveOperationException {
        Method m = c.getDeclaredMethod(nome, tipos);
        m.setAccessible(true);
        return m;
    }

    private static void refletir(ClassLoader cl) throws ReflectiveOperationException {
        Class<?> relief = Class.forName("viewpoint.far.Relief", true, cl);
        Class<?> data = Class.forName("viewpoint.far.ReliefData", true, cl);
        Class<?> field = Class.forName("viewpoint.render.FarRelief$Field", true, cl);
        Class<?> lift = Class.forName("viewpoint.render.FarRelief$Lift", true, cl);
        Class<?> far = Class.forName("viewpoint.render.FarRelief", true, cl);
        Class<?> scene = Class.forName("viewpoint.render.SceneData", true, cl);
        Class<?> prog = Class.forName("viewpoint.platform.GlProgram", true, cl);
        fLoaded = campoDe(relief, "loaded");
        mLoaded = metodoDe(relief, "loaded", data);
        mWalled = metodoDe(far, "walled", field);
        fSceneRelief = campoDe(scene, "relief");
        fLiftGrid = campoDe(lift, "grid");
        fLiftCamX = campoDe(lift, "camX");
        fLiftCamY = campoDe(lift, "camY");
        mHas = metodoDe(prog, "has", String.class);
        mSet = metodoDe(prog, "set", String.class, float.class, float.class);
        try {   // K61 (7º teste): marco de longe; sem isto o resto segue igual
            mSet1 = metodoDe(prog, "set", String.class, float.class);
            mSet4 = metodoDe(prog, "set", String.class, float.class, float.class, float.class, float.class);
        } catch (Throwable e) {
            mSet4 = null;
            log("marcos de longe: sem os uniformes (" + e + "); o Cristo de longe fica como o Viewpoint faz");
        }
        try {
            mAnel = metodoDe(Class.forName("viewpoint.packs.ModelPacks", true, cl), "ring");
        } catch (Throwable e) {
            mAnel = null;
            log("marcos de longe: anel dos pacotes não achado (" + e + "); a coluna usa o padrão (6 chunks)");
        }
    }

    /** Lê o arquivo e monta a grade e o ReliefData do Viewpoint (uma vez). */
    private static boolean carregar(ClassLoader cl) throws IOException, ReflectiveOperationException {
        Class<?> zfs = Class.forName("zombie.ZomboidFileSystem", true, cl);
        Object fs = zfs.getField("instance").get(null);
        String caminho = (String) zfs.getMethod("getString", String.class).invoke(fs, ARQUIVO);
        if (caminho == null || !new File(caminho).isFile()) {
            semArquivo = true;
            avisar("parado: " + ARQUIVO + " não está em nenhum mod ativo");
            return false;
        }
        ByteBuffer b = ByteBuffer.wrap(Files.readAllBytes(new File(caminho).toPath())).order(ByteOrder.LITTLE_ENDIAN);
        byte[] magia = new byte[4];
        b.get(magia);
        int versao = b.getInt();
        if (!"RSBR".equals(new String(magia, StandardCharsets.US_ASCII)) || versao < 1 || versao > 2) {
            throw new IOException("arquivo de relevo desconhecido: " + caminho);
        }
        int ax0 = b.getInt(), ay0 = b.getInt(), w = b.getInt(), h = b.getInt();
        float passo = b.getFloat();
        byte[] nome = new byte[b.getInt()];
        b.get(nome);
        if (passo != 4f || ax0 % 256 != 0 || ay0 % 256 != 0 || w < 2 || h < 2 || b.remaining() < 4L * w * h) {
            throw new IOException("arquivo de relevo fora do formato: " + caminho);
        }
        float[] metros = new float[w * h];
        b.asFloatBuffer().get(metros);
        b.position(b.position() + 4 * w * h);
        // K64: versão 2 traz um byte de degrau por ponto (FarRelief.Field.walls, como as fundações
        // do mapa original): o morro cai rente à grade do mirante, no meio de uma célula da grade
        byte[] degraus = null;
        if (versao >= 2 && b.remaining() >= (long) w * h) {
            degraus = new byte[w * h];
            b.get(degraus);
            int n = 0;
            for (byte d : degraus) if (d != 0) n++;
            log("degraus do relevo: " + n + " células");
        }

        Class<?> cField = Class.forName("viewpoint.render.FarRelief$Field", true, cl);
        Class<?> cData = Class.forName("viewpoint.far.ReliefData", true, cl);
        Class<?> cRules = Class.forName("viewpoint.far.ReliefRules", true, cl);
        Class<?> cCounts = Class.forName("viewpoint.far.ReliefData$Counts", true, cl);
        Object f;
        if (degraus != null) {
            Method of5 = metodoDe(cField, "of", int.class, int.class, float[].class, float[].class, byte[].class);
            f = of5.invoke(null, w, h, metros, null, degraus);
        } else {
            Method of = metodoDe(cField, "of", int.class, int.class, float[].class, float[].class);
            f = of.invoke(null, w, h, metros, null);
        }
        Object regras = campoDe(cRules, "DEFAULTS").get(null);
        Constructor<?> kCounts = cCounts.getDeclaredConstructor(int.class, int.class, int.class, int.class);
        kCounts.setAccessible(true);
        Constructor<?> kData = cData.getDeclaredConstructor(cField, cRules, cCounts, boolean.class);
        kData.setAccessible(true);
        Object d = kData.newInstance(f, regras, kCounts.newInstance(0, 0, 0, 0), Boolean.TRUE);

        x0 = ax0;
        y0 = ay0;
        mapa = new String(nome, StandardCharsets.UTF_8);
        campo = f;
        dado = d;
        log(String.format("arquivo %s: mapa \"%s\", origem %d,%d, %d x %d pontos", caminho, mapa, x0, y0, w, h));
        return true;
    }

    private static boolean nossoMundo(ClassLoader cl) throws ReflectiveOperationException {
        if (mapa == null) return false;
        if (mIsoGetMap == null) {
            Class<?> iw = Class.forName("zombie.iso.IsoWorld", true, cl);
            fIsoInstance = iw.getField("instance");
            mIsoGetMap = iw.getMethod("getMap");
        }
        Object mundo = fIsoInstance.get(null);
        if (mundo == null) return false;
        String m = (String) mIsoGetMap.invoke(mundo);
        if (m == null) return false;
        for (String parte : m.split(";")) {
            if (parte.trim().equals(mapa)) return true;
        }
        return false;
    }

    /** Começo de cada quadro do relevo do Viewpoint (Relief.frame). */
    public static void quadro(Object frame) {
        if (quebrado || semArquivo || frame == null) return;
        try {
            ClassLoader cl = frame.getClass().getClassLoader();
            if (fLoaded == null) {
                refletir(cl);
                log("versão " + VERSAO + " pronta (Viewpoint achado)");
            }
            if (dado == null && !carregar(cl)) return;
            Object atual = fLoaded.get(null);
            boolean nosso = nossoMundo(cl);
            if (atual == dado) {
                if (!nosso) {
                    // saiu do nosso mundo: tira a nossa grade
                    fLoaded.set(null, null);
                    mWalled.invoke(null, (Object) null);
                    ativo = false;
                    log("grade retirada (outro mundo)");
                } else {
                    ativo = true;
                }
                return;
            }
            ativo = false;
            if (!nosso) return;
            if (atual != null) {
                avisar("parado: o Viewpoint já tem outro relevo neste mundo");
                return;
            }
            mLoaded.invoke(null, dado);
            ativo = true;
            log("grade instalada no Viewpoint (mapa \"" + mapa + "\")");
        } catch (Throwable t) {
            falhar(t);
        }
    }

    // ---- K57: shader do relevo com a nossa origem -------------------------------------------------
    static final String ORIGEM = "uRsbOrigem";
    static final String GRADE = "uniform vec4 uReliefGrid;";
    static final String NO_GRID = "ivec2 reliefOnGrid(ivec2 node)";
    static final String NO_AGUA = "float reliefWaterNode(ivec2 node)";
    static final String CLAMP = "clamp(node,";
    static final String DEGRAU_LIMITE = "if (any(lessThan(cell, ivec2(0))) || any(greaterThanEqual(cell, ivec2(uReliefGrid.xy) - 1))) return f;";
    static final String DEGRAU_INDICE = "int at = cell.y * int(uReliefGrid.x) + cell.x;";
    static volatile int degrausAjustados;
    static volatile int shadersAjustados;
    static volatile boolean avisouShader;
    static volatile int programasComOrigem;
    static volatile int programasComMarco;
    // K61 (7º teste): entre os chunks carregados e ~640 quadrados (ou mais nos presets altos) o far.frag
    // descarta as caixas onde há "shell", e as peças do Cristo não aparecem no shell. Na área do marco
    // (uRsbMarco, de rsb_longe.txt) a caixa fica. Perto, o próprio far.frag já descarta as caixas nos
    // chunks carregados (onde o Cristo 3D é desenhado). 8º teste: com uRsbMarcoPerto = anel dos
    // pacotes × 8 (até 136 quadrados), entre o fim dos chunks carregados (72) e ele nada aparecia;
    // agora uRsbMarcoPerto = 0.
    static final String MARCO = "uRsbMarco";
    static final String FAR_DESCARTE = "if (shell > 1.5 || shell > 0.5 && (vFace != 0 || vHeight > 0.01)) discard;";
    // K61 (9ª rodada): os braços. Toda caixa de longe desce até o chão; nas caixas dos braços (linha
    // @braco de rsb_longe.txt) a parede entre o pedestal (ou o chão) e o andar de baixo do braço é
    // descartada, e o braço fica no ar. A altura é medida acima do relevo de verdade, em andares.
    static final String BRACO = "uRsbBraco";
    static final String FAR_NORMAL = "  vec3 n = reliefNormalAt(NORMALS[vFace], world);";
    static volatile int programasComBraco;
    // K61 (9º teste): o Cristo 3D só existe até o anel dos pacotes ("Model packs' models within",
    // lod.packRing; padrão 6 chunks, menor que os chunks carregados) e um anel a mais de folga ao se
    // afastar (ChunkWalk.refresh). Na área do marco, fora desse anel (em chunks, como o Viewpoint
    // conta), a coluna aparece mesmo nos chunks carregados. uRsbMarcoPerto = anel + 1; -1 se os
    // pacotes estão desligados (só a coluna).
    static final String FAR_MASCARA = "      && builtOver(texelFetch(uMask, ivec2(chunk), 0).r)) discard;";
    static final String FAR_PERTO = "  if (uInterior < 0.5 && dot(vPos.xz, vPos.xz) < uNearReach * uNearReach) discard;";
    static Method mAnel;
    static volatile float ultimoAnel = Float.NaN;

    /** Troca o primeiro "clamp(node," depois de 'funcao' (no corpo dela) por 'novo'; -1 se não achou. */
    private static String trocarNoCorpo(String t, String funcao, String novo) {
        int i = t.indexOf(funcao);
        if (i < 0 || t.indexOf(funcao, i + 1) >= 0) return null;
        int fim = t.indexOf("\n}", i);
        int c = t.indexOf(CLAMP, i);
        if (fim < 0 || c < 0 || c > fim) return null;
        return t.substring(0, c) + novo + t.substring(c + CLAMP.length());
    }

    /**
     * Shaders.read: no texto que define as leituras da grade (lib/far_relief.glsl), desconta a origem
     * do nosso arquivo de toda leitura de nó (alturas e água). Fora do nosso mapa a origem é zero e o
     * shader faz o mesmo que antes. Se o texto não for o esperado, não mexe (e a câmera segue deslocada).
     */
    public static String shader(String nome, String texto) {
        if (texto != null && texto.indexOf(FAR_DESCARTE) >= 0 && texto.indexOf("rsbMarco(") < 0) {
            texto = texto.replace(FAR_DESCARTE, "if (!rsbMarco(world, vPos) && (shell > 1.5 || shell > 0.5 && (vFace != 0 || vHeight > 0.01))) discard;");
            log("marcos de longe: caixas do marco liberadas no shell distante (" + nome + ")");
            if (texto.indexOf(FAR_NORMAL) >= 0 && texto.indexOf("const vec2 INSIDE[5]") >= 0 && texto.indexOf("uniform float uInterior;") >= 0) {
                texto = texto.replace(FAR_NORMAL, "  if (uInterior < 0.5 && vFace != 0 && rsbBracoCorta(world + INSIDE[vFace],"
                        + " vHeight + reliefCoarse(world) - relief(world))) discard;\n" + FAR_NORMAL);
                log("marcos de longe: braços cortados embaixo (" + nome + ")");
            }
            if (texto.indexOf(FAR_MASCARA) >= 0 && texto.indexOf(FAR_PERTO) >= 0) {
                texto = texto.replace(FAR_MASCARA, FAR_MASCARA.replace(")) discard;", ") && !rsbMarcoSolto(world, vPos)) discard;"));
                texto = texto.replace(FAR_PERTO, FAR_PERTO.replace(") discard;", " && !rsbMarcoSolto(world, vPos)) discard;"));
                log("marcos de longe: coluna também nos chunks carregados fora do anel dos pacotes (" + nome + ")");
            }
        }
        if (texto == null || texto.indexOf(NO_GRID) < 0 || texto.indexOf(ORIGEM) >= 0) return texto;
        try {
            int g = texto.indexOf(GRADE);
            if (g < 0 || g > texto.indexOf(NO_GRID)) throw new IllegalStateException("sem \"" + GRADE + "\" antes das leituras");
            String t = texto.substring(0, g + GRADE.length()) + "\nuniform vec2 " + ORIGEM + ";"
                    + "\nuniform vec4 " + MARCO + ";\nuniform float " + MARCO + "Perto;"
                    + "\nbool rsbMarco(vec2 world, vec3 rel) { return " + MARCO + ".z > " + MARCO + ".x"
                    + " && all(greaterThanEqual(world, " + MARCO + ".xy)) && all(lessThan(world, " + MARCO + ".zw))"
                    + "; }"
                    + "\nbool rsbMarcoSolto(vec2 world, vec3 rel) { if (!rsbMarco(world, rel)) return false;"
                    + " vec2 d = abs(floor(world / 8.0) - floor((world + rel.xz) / 8.0));"
                    + " return max(d.x, d.y) > " + MARCO + "Perto; }"
                    + "\nuniform vec4 " + BRACO + ";\nuniform vec4 " + BRACO + "Y;\nuniform vec4 " + BRACO + "H;"
                    + "\nbool rsbBracoCorta(vec2 at, float h) { vec2 sq = floor(at);"
                    + " if (" + BRACO + ".z <= " + BRACO + ".x || any(lessThan(sq, " + BRACO + ".xy))"
                    + " || any(greaterThanEqual(sq, " + BRACO + ".zw))) return false;"
                    + " if (sq.y >= " + BRACO + "Y.x && sq.y < " + BRACO + "Y.y) return false;"
                    + " float piso = sq.y >= " + BRACO + "Y.z && sq.y < " + BRACO + "Y.w ? " + BRACO + "H.x : -1.0e9;"
                    + " return h > piso && h < " + BRACO + "H.y; }"
                    + texto.substring(g + GRADE.length());
            t = trocarNoCorpo(t, NO_GRID, "clamp(node - ivec2(" + ORIGEM + " / RELIEF_SPACING),");
            if (t == null) throw new IllegalStateException("leitura de alturas fora do formato");
            // K64: os degraus (reliefBend) leem a célula pela posição absoluta: o índice e o limite
            // passam a descontar a origem; a linha do degrau continua no mundo, como o lado
            if (t.indexOf(DEGRAU_LIMITE) >= 0 && t.indexOf(DEGRAU_INDICE) >= 0) {
                String c = "(cell - ivec2(" + ORIGEM + " / RELIEF_SPACING))";
                t = t.replace(DEGRAU_LIMITE, "if (any(lessThan(" + c + ", ivec2(0))) || any(greaterThanEqual(" + c
                        + ", ivec2(uReliefGrid.xy) - 1))) return f;");
                t = t.replace(DEGRAU_INDICE, "int at = " + c + ".y * int(uReliefGrid.x) + " + c + ".x;");
                if (degrausAjustados++ == 0) log("degraus do relevo ligados no shader (" + nome + ")");
            }
            if (t.indexOf(NO_AGUA) >= 0) {
                t = trocarNoCorpo(t, NO_AGUA, "clamp(node - ivec2(" + ORIGEM + " / RELIEF_WATER_SPACING),");
                if (t == null) throw new IllegalStateException("leitura da água fora do formato");
            }
            shadersAjustados++;
            if (shadersAjustados == 1) log("shader do relevo ajustado (" + nome + "): leituras da grade com a origem do mapa");
            return t;
        } catch (Throwable e) {
            if (!avisouShader) {
                avisouShader = true;
                log("shader do relevo não reconhecido (" + nome + "), mantido como está: " + e.getMessage()
                        + "; ao longe o relevo pode sair errado");
            }
            return texto;
        }
    }

    /**
     * Depois de o Viewpoint enviar o relevo a um programa (FarRelief.apply). Programa com o shader
     * ajustado: recebe a origem (ou zero, fora do nosso mapa) e a câmera fica como o Viewpoint mandou.
     * Programa sem o ajuste (ex.: cópia do shader num pacote de shaders): câmera deslocada, como na 0.1.0.
     */
    public static void camera(Object programa, Object cena) {
        if (quebrado || programa == null || cena == null || mHas == null) return;
        try {
            Object lift = fSceneRelief.get(cena);
            boolean nosso = ativo && lift != null && fLiftGrid.get(lift) == campo;
            if (mSet4 != null && (Boolean) mHas.invoke(programa, MARCO)) {
                float[] a = nosso ? Longe.area : null;
                if (a != null) {
                    mSet4.invoke(programa, MARCO, a[0], a[1], a[2], a[3]);
                    float anel = 7f;
                    if (mAnel != null) {
                        int r = (Integer) mAnel.invoke(null);
                        anel = r < 0 ? -1f : r + 1f;
                    }
                    mSet1.invoke(programa, MARCO + "Perto", anel);
                    if (anel != ultimoAnel) {
                        ultimoAnel = anel;
                        log(anel < 0 ? "marcos de longe: pacotes desligados, só a coluna"
                                : String.format("marcos de longe: coluna a partir de %.0f chunks (anel dos pacotes + 1)", anel + 1));
                    }
                    if (programasComMarco++ == 0)
                        log(String.format("marcos de longe: área %.0f,%.0f a %.0f,%.0f desenhada de longe (fora dos chunks carregados)",
                                a[0], a[1], a[2], a[3]));
                } else {
                    mSet4.invoke(programa, MARCO, 0f, 0f, 0f, 0f);
                }
            }
            if (mSet4 != null && (Boolean) mHas.invoke(programa, BRACO)) {
                float[] b = nosso ? Longe.braco : null;
                if (b != null) {
                    mSet4.invoke(programa, BRACO, b[0], b[1], b[2], b[3]);
                    mSet4.invoke(programa, BRACO + "Y", b[4], b[5], b[6], b[7]);
                    mSet4.invoke(programa, BRACO + "H", b[8], b[9], 0f, 0f);
                    if (programasComBraco++ == 0)
                        log(String.format("marcos de longe: braços de %.0f,%.0f a %.0f,%.0f, do andar %.1f acima do chão",
                                b[0], b[1], b[2], b[3], b[9]));
                } else {
                    mSet4.invoke(programa, BRACO, 0f, 0f, 0f, 0f);
                }
            }
            if ((Boolean) mHas.invoke(programa, ORIGEM)) {
                mSet.invoke(programa, ORIGEM, nosso ? (float) x0 : 0f, nosso ? (float) y0 : 0f);
                if (nosso && programasComOrigem++ == 0) log("origem do mapa enviada aos programas do relevo");
                return;
            }
            if (!nosso || !(Boolean) mHas.invoke(programa, "uReliefCamera")) return;
            float cx = (float) (fLiftCamX.getDouble(lift) - x0);
            float cy = (float) (fLiftCamY.getDouble(lift) - y0);
            mSet.invoke(programa, "uReliefCamera", cx, cy);
        } catch (Throwable t) {
            falhar(t);
        }
    }

    public static boolean nossoCampo(Object f) {
        return ativo && f == campo;
    }

    public static boolean nossoDado(Object d) {
        return ativo && d == dado;
    }
}
