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
 *      do Real USA) e na placa de vídeo, corrigindo a posição da câmera que o Viewpoint envia aos
 *      shaders (uniforme uReliefCamera, só usado pelo relevo), sem reescrever shader nenhum.
 *
 * Tudo por reflexão e dentro de try/catch: qualquer erro desliga o addon (o Viewpoint segue sem relevo
 * no nosso mapa) e escreve uma linha "[RSB Relevo]" no console.txt. Não mexe em nada fora do nosso mundo.
 */
public final class Relevo {
    static final String VERSAO = "0.1.0";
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
    static Method mLoaded, mWalled, mHas, mSet;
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
        if (!"RSBR".equals(new String(magia, StandardCharsets.US_ASCII)) || versao != 1) {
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

        Class<?> cField = Class.forName("viewpoint.render.FarRelief$Field", true, cl);
        Class<?> cData = Class.forName("viewpoint.far.ReliefData", true, cl);
        Class<?> cRules = Class.forName("viewpoint.far.ReliefRules", true, cl);
        Class<?> cCounts = Class.forName("viewpoint.far.ReliefData$Counts", true, cl);
        Method of = metodoDe(cField, "of", int.class, int.class, float[].class, float[].class);
        Object f = of.invoke(null, w, h, metros, null);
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

    /** Depois de o Viewpoint enviar o relevo a um programa (FarRelief.apply): câmera na nossa origem. */
    public static void camera(Object programa, Object cena) {
        if (!ativo || programa == null || cena == null) return;
        try {
            Object lift = fSceneRelief.get(cena);
            if (lift == null || fLiftGrid.get(lift) != campo) return;
            if (!(Boolean) mHas.invoke(programa, "uReliefCamera")) return;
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
