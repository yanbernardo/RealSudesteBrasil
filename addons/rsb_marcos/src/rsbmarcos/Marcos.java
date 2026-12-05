package rsbmarcos;

import java.util.function.Consumer;

import viewpoint.api.Addon;
import viewpoint.api.AddonContext;
import viewpoint.api.Registration;
import viewpoint.api.render.DrawCallback;
import viewpoint.api.render.DrawContext;
import viewpoint.api.render.DrawPoint;
import viewpoint.api.render.FrameView;
import viewpoint.api.render.Gpu;
import viewpoint.api.render.GpuBuffer;
import viewpoint.api.render.GpuMesh;
import viewpoint.api.render.GpuProgram;
import viewpoint.api.render.GpuTexture;
import viewpoint.api.render.Picture;
import viewpoint.api.render.Primitive;
import viewpoint.api.view.Vec3;

/**
 * K87: marcos (o Cristo) com o modelo bom em qualquer distância, pela API de addons do Viewpoint.
 *
 * Perto, o Viewpoint desenha cada peça do marco com o seu modelo (pacote rsb_marcos); longe dos
 * chunks carregados, só caixas. Aqui o marco inteiro (as mesmas peças, juntas: scripts/addon_marcos.py)
 * é desenhado depois da parte opaca da cena (AFTER_OPAQUE), em qualquer distância:
 * - posição: o Viewpoint põe o ponto do jogo (X, Y, Z andares) em (-(X - camX), (Z - camZ) * raiz(6) +
 *   relevo, -(Y - camY)); o relevo vem de terrainHeight (andares acima do chão da câmera);
 * - profundidade: a projeção da cena acaba em 400 quadrados. Até ali a profundidade é a da cena (um
 *   pouco atrás, para o modelo do pacote ganhar quando os dois existem); além, uma faixa logo antes do
 *   fundo, ordenada pela distância ao centro do marco, para o marco se esconder direito nele mesmo.
 * - luz: sol fixo e um pouco de névoa de longe (a névoa do Viewpoint não chega aqui).
 * Sem lambdas nem concatenação dinâmica de texto (o carregador de addons só deixa passar a API).
 */
public final class Marcos implements Addon {
    static final float RAIZ6 = 2.4494897f;

    static final String VERT =
        "#version 330 core\n"
        + "layout(location = 0) in vec3 aPos;\n"
        + "layout(location = 1) in vec3 aNor;\n"
        + "layout(location = 2) in vec2 aUv;\n"
        + "uniform mat4 uView;\n"
        + "uniform mat4 uProj;\n"
        + "uniform vec3 uOff;\n"
        + "uniform vec2 uMeio;\n"
        + "out vec3 vNor;\n"
        + "out vec2 vUv;\n"
        + "out vec3 vEye;\n"
        + "flat out float vCentro;\n"
        + "void main() {\n"
        + "  vec3 s = vec3(-(aPos.x + uOff.x), aPos.z + uOff.z, -(aPos.y + uOff.y));\n"
        + "  vec4 e = uView * vec4(s, 1.0);\n"
        + "  vec4 c = uView * vec4(-uOff.x, uMeio.x + uOff.z, -uOff.y, 1.0);\n"
        + "  vCentro = -c.z;\n"
        + "  vEye = e.xyz;\n"
        + "  vNor = vec3(-aNor.x, aNor.z, -aNor.y);\n"
        + "  vUv = vec2(aUv.x, 1.0 - aUv.y);\n"
        + "  gl_Position = uProj * e;\n"
        + "}\n";

    static final String FRAG =
        "#version 330 core\n"
        + "in vec3 vNor;\n"
        + "in vec2 vUv;\n"
        + "in vec3 vEye;\n"
        + "flat in float vCentro;\n"
        + "uniform sampler2D uTex;\n"
        + "uniform vec4 uCena;\n"
        + "uniform vec3 uSol;\n"
        + "uniform vec3 uLuz;\n"
        + "out vec4 cor;\n"
        + "void main() {\n"
        + "  float z = -vEye.z;\n"
        + "  float n = uCena.x, f = uCena.y;\n"
        + "  if (z < f * 0.97) {\n"
        + "    gl_FragDepth = (f / (f - n)) * (1.0 - n / (z * 1.002));\n"
        + "  } else {\n"
        + "    float t = clamp((z - vCentro + 60.0) / 120.0, 0.0, 1.0);\n"
        + "    gl_FragDepth = 1.0 - 1.5e-5 * (1.0 - 0.99 * t);\n"
        + "  }\n"
        + "  vec4 alb = texture(uTex, vUv);\n"
        + "  if (alb.a < 0.4) discard;\n"
        + "  vec3 N = normalize(vNor);\n"
        + "  float sol = abs(dot(N, uSol));\n"
        + "  vec3 c = alb.rgb * alb.rgb * (uLuz.x + uLuz.y * sol);\n"
        + "  float nevoa = 1.0 - exp(-max(length(vEye) - 150.0, 0.0) / uLuz.z);\n"
        + "  c = mix(c, vec3(0.55, 0.62, 0.72) * uCena.z, nevoa * 0.55);\n"
        + "  cor = vec4(c, 1.0);\n"
        + "}\n";

    static final String VERT_L =
        "#version 330 core\n"
        + "layout(location = 0) in vec3 aPos;\n"
        + "uniform mat4 uView;\n"
        + "uniform mat4 uProj;\n"
        + "uniform vec3 uOff;\n"
        + "uniform vec2 uMeio;\n"
        + "out vec3 vEye;\n"
        + "flat out float vCentro;\n"
        + "void main() {\n"
        + "  vec3 s = vec3(-(aPos.x + uOff.x), aPos.z + uOff.z, -(aPos.y + uOff.y));\n"
        + "  vec4 e = uView * vec4(s, 1.0);\n"
        + "  vec4 c = uView * vec4(-uOff.x, uMeio.x + uOff.z, -uOff.y, 1.0);\n"
        + "  vCentro = -c.z;\n"
        + "  vEye = e.xyz;\n"
        + "  gl_Position = uProj * e;\n"
        + "}\n";

    static final String FRAG_L =
        "#version 330 core\n"
        + "in vec3 vEye;\n"
        + "flat in float vCentro;\n"
        + "uniform vec4 uCena;\n"
        + "uniform vec3 uLuz;\n"
        + "uniform vec3 uCor;\n"
        + "out vec4 cor;\n"
        + "void main() {\n"
        + "  float z = -vEye.z;\n"
        + "  float n = uCena.x, f = uCena.y;\n"
        + "  if (z < f * 0.97) {\n"
        + "    gl_FragDepth = (f / (f - n)) * (1.0 - n / (z * 1.002));\n"
        + "  } else {\n"
        + "    float t = clamp((z - vCentro + 60.0) / 120.0, 0.0, 1.0);\n"
        + "    gl_FragDepth = 1.0 - 1.5e-5 * (1.0 - 0.99 * t);\n"
        + "  }\n"
        + "  float nevoa = 1.0 - exp(-max(length(vEye) - 150.0, 0.0) / uLuz.z);\n"
        + "  cor = vec4(mix(uCor, vec3(0.55, 0.62, 0.72) * uCena.z, nevoa * 0.45), 1.0);\n"
        + "}\n";

    /** Um marco: malha (triângulos, ou linhas se tex for "-") e textura, com o centro em quadrados do mundo. */
    static final class Obj {
        String bin, tex;
        double ax, ay;
        volatile float[] verts;
        volatile Picture pic;
        GpuBuffer buf;
        GpuMesh mesh;
        GpuTexture gtex;
        int n;
        float alto = 30f;
        double lift;
        boolean linhas;
    }

    AddonContext ctx;
    Registration reg;
    volatile Obj[] objs = new Obj[0];
    GpuProgram prog, progL;
    boolean avisou;

    @Override
    public void enable(AddonContext c) throws Exception {
        ctx = c;
        c.assets().data().read("marcos.txt").then(new Consumer<byte[]>() {
            @Override
            public void accept(byte[] b) {
                lista(new String(b, java.nio.charset.StandardCharsets.UTF_8));
            }
        });
        reg = c.render().draw(DrawPoint.AFTER_OPAQUE, new DrawCallback() {
            @Override
            public void draw(DrawContext dc) {
                desenhar(dc);
            }
        });
    }

    @Override
    public void disable() {
        if (reg != null) reg.close();
        reg = null;
    }

    void lista(String txt) {
        String[] linhas = txt.split("\n");
        Obj[] out = new Obj[linhas.length];
        int k = 0;
        for (String l : linhas) {
            String[] p = l.trim().split("\\s+");
            if (p.length < 5 || !(p[0].equals("tri") || p[0].equals("lin"))) continue;
            final Obj o = new Obj();
            o.linhas = p[0].equals("lin");
            o.bin = p[1];
            o.tex = p[2];
            o.ax = Double.parseDouble(p[3]);
            o.ay = Double.parseDouble(p[4]);
            out[k++] = o;
            ctx.assets().data().read(o.bin).then(new Consumer<byte[]>() {
                @Override
                public void accept(byte[] b) {
                    o.verts = floats(b, o.linhas ? 3 : 8);
                }
            });
            if (o.linhas) continue;
            ctx.assets().data().read(o.tex).then(new Consumer<byte[]>() {
                @Override
                public void accept(byte[] b) {
                    o.pic = ctx.render().picture(b);
                }
            });
        }
        Obj[] fim = new Obj[k];
        System.arraycopy(out, 0, fim, 0, k);
        objs = fim;
    }

    static float[] floats(byte[] b, int por) {
        int n = le(b, 0);
        float[] f = new float[n * por];
        for (int i = 0; i < f.length; i++) f[i] = Float.intBitsToFloat(le(b, 4 + i * 4));
        return f;
    }

    static int le(byte[] b, int i) {
        return (b[i] & 255) | (b[i + 1] & 255) << 8 | (b[i + 2] & 255) << 16 | (b[i + 3] & 255) << 24;
    }

    void desenhar(DrawContext dc) {
        Obj[] os = objs;
        if (os.length == 0) return;
        Gpu g = dc.gpu();
        FrameView fv = dc.view();
        Vec3 cam = fv.sceneOrigin();
        if (prog == null) prog = g.program(VERT, FRAG);
        if (progL == null) progL = g.program(VERT_L, FRAG_L);
        float[] P = fv.projection().clone();
        float nPerto = P[14] / (P[10] - 1f), fLonge = P[14] / (P[10] + 1f);
        float F = 200000f;
        P[10] = (F + nPerto) / (nPerto - F);
        P[14] = 2f * F * nPerto / (nPerto - F);
        prog.setMatrix("uView", fv.view());
        prog.setMatrix("uProj", P);
        prog.set("uCena", nPerto, fLonge, 1.0f, 0f);
        prog.set("uSol", -0.38f, 0.83f, 0.41f);
        prog.set("uLuz", 0.45f, 0.75f, 2600f);
        progL.setMatrix("uView", fv.view());
        progL.setMatrix("uProj", P);
        progL.set("uCena", nPerto, fLonge, 1.0f, 0f);
        progL.set("uLuz", 0.45f, 0.75f, 2600f);
        progL.set("uCor", 0.035f, 0.035f, 0.04f);
        for (Obj o : os) {
            if (o.mesh == null) {
                float[] v = o.verts;
                Picture pic = o.pic;
                if (v == null || (pic == null && !o.linhas)) continue;
                int por = o.linhas ? 3 : 8;
                o.n = v.length / por;
                float alto = 0f;
                for (int i = 2; i < v.length; i += por) alto = Math.max(alto, v[i]);
                o.alto = alto;
                o.buf = g.buffer(v.length * 4).upload(v);
                o.mesh = o.linhas ? g.mesh(o.buf, 3) : g.mesh(o.buf, 3, 3, 2);
                if (!o.linhas) o.gtex = g.texture(pic);
                o.verts = null;
            }
            try {
                java.util.OptionalDouble h = ctx.view().state().terrainHeight(o.ax, o.ay);
                if (h.isPresent()) o.lift = h.getAsDouble();
            } catch (RuntimeException e) {
                if (!avisou) {
                    avisou = true;
                    System.out.println("[RSB Marcos] relevo indisponivel aqui: " + e);
                }
            }
            GpuProgram pr = o.linhas ? progL : prog;
            pr.set("uOff", (float) (o.ax - cam.x()), (float) (o.ay - cam.y()),
                   (float) ((o.lift - cam.z()) * RAIZ6));
            pr.set("uMeio", o.alto * 0.5f, 0f);
            if (o.linhas) {
                g.draw(pr, o.mesh, Primitive.LINES, 0, o.n);
            } else {
                pr.texture("uTex", 0, o.gtex);
                g.draw(pr, o.mesh, Primitive.TRIANGLES, 0, o.n);
            }
        }
    }
}
