"""Arcos da Lapa (Aqueduto da Carioca): RASCUNHO para o usuário aprovar (Etapa 2.4, P4, D-51).

Modelo 3D em código, em módulos que se repetem, para depois ser repartido em peças de 1 tile x 1 andar
(scripts/blender/marco_pecas.py + marco_folha.py), como o Cristo e o bondinho. Passa-se por baixo a pé e
de carro: só os pilares bloqueiam. O bonde amarelo de Santa Teresa fica parado em cima, só cenário (D-20).

Real: 270 m de comprimento, 17,6 m de altura, 42 arcos em duas fileiras, caiado de branco (Wikipédia, "Aqueduto
da Carioca"); espessura média de ~3,4 m e direção quase norte-sul (OpenStreetMap, via 154966398: 940 m2 / 280 m).
Em jogo (D-51): 14 vãos de 4 tiles (3 livres + 1 de pilar) = 57 tiles de norte a sul, 2 de espessura, 4 andares.
A 1:15 seriam 18 tiles por 1,2 de altura.

Eixos: X leste, Y sul, Z para cima; 1.0 = 1 tile; um andar = raiz(6). Origem = centro do tile do pilar norte
(coluna oeste). O modelo desenhado tem 7 vãos; o mapa usa: ponta norte, vão comum (repetido), 2 vãos com o
bonde e a ponta sul (`colocacao`).

Uso (Python do .venv, -X utf8):
  marco_arcos_lapa.py modelo <pasta>                       grava rsb_arcos_lapa.obj/.mtl/.png
  (Blender) marco_pecas.py <pasta>/rsb_arcos_lapa.obj <pasta>/rsb_arcos_lapa.png <pasta>/pecas rsb_arcos_lapa N
  marco_arcos_lapa.py folha <pasta> <raiz de saída>        grava <raiz>/kits/tiles e <raiz>/kits/viewpoint
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parent))
NOME = "rsb_arcos_lapa"
FOLHA = "rsb_arcos_lapa_01"
ANDAR = math.sqrt(6)
P = 4                       # tiles por vão (1 de pilar + 3 livres)
VAOS_MODELO = 7
VAOS = 14                   # no mapa
BONDE_NO_VAO = (8, 9)       # vãos do mapa com o bonde
R = 1.5                     # raio dos arcos
MOLA1, TOPO1 = 1.45, 3.5    # fileira de baixo: nascença do arco e alto do andar de baixo
MOLA2, TOPO2 = 6.75, 9.05   # fileira de cima
PARAPEITO = 9.75
OCULO_Z, OCULO_R = 7.95, 0.34
FACE = 0.47                 # faces norte e sul do pilar um pouco para dentro do tile (em cima da borda, a
#                             face sul ia para a peça do tile vizinho e sumia na ponta do aqueduto)
MEIO_X = 0.5                # eixo do aqueduto (entre as colunas de tiles 0 e 1)
E1, E2 = 0.96, 0.80         # meia espessura embaixo e em cima
TEX = 1024

CORES = {"branco": (255, 253, 246), "sombra": (226, 220, 206), "laje": (150, 146, 136), "trilho": (74, 66, 60),
         "ferro": (58, 60, 60), "amarelo": (240, 186, 40), "amarelo_esc": (196, 142, 30), "teto": (206, 200, 178),
         "vao": (66, 56, 44), "azul": (44, 62, 100), "madeira": (132, 88, 50), "farol": (250, 244, 214)}


def _uv(cor):
    i = list(CORES).index(cor)
    return (i + 0.5) / 16, 1 - (TEX - 32) / TEX


def _uv_parede(y, z):
    """Fachada: um vão inteiro (P tiles) por toda a altura; ocupa a imagem menos a faixa da paleta."""
    # o pilar fica no meio da imagem (y = 0 -> u = 0.5): os vãos vizinhos emendam no meio do arco
    u = ((y / P + 0.5) % 1.0)
    return u, 1 - (1 - z / PARAPEITO) * (TEX - 64) / TEX


class Malha:
    def __init__(self):
        self.v, self.vt, self.f = [], [], []
        self.eixo = 0.0            # eixo leste-oeste da caixa que está sendo feita (0 = o do aqueduto)

    def quad(self, pts, uvs, fora=None):
        """fora = para onde a face olha (a ordem dos pontos é virada se preciso: normais certas no Viewpoint)."""
        if fora is not None:
            a, b_, c = (np.array(pts[i], float) for i in (0, 1, 2))
            n = np.cross(b_ - a, c - a)
            if np.linalg.norm(n) < 1e-9:
                n = np.cross(c - a, np.array(pts[3], float) - a)
            if n @ np.array(fora, float) < 0:
                pts, uvs = pts[::-1], uvs[::-1]
        b = len(self.v)
        self.v += [tuple(p) for p in pts]
        self.vt += [tuple(u) for u in uvs]
        self.f.append([b + i for i in range(len(pts))])

    def cor(self, pts, cor, fora=None):
        self.quad(pts, [_uv(cor)] * len(pts), fora)

    def caixa(self, x0, y0, z0, x1, y1, z1, cor):
        c = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
        for q in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
            meio = np.mean(c, 0)
            self.cor([c[i] for i in q], cor, np.mean([c[i] for i in q], 0) - meio)

    def caixa_parede(self, x0, y0, z0, x1, y1, z1):
        """Caixa caiada (as faces leste e oeste com a textura da fachada)."""
        n = max(1, round((y1 - y0) * 4))
        ys = np.linspace(y0, y1, n + 1)
        self.eixo = (x0 + x1) / 2 - MEIO_X
        for a, b in zip(ys, ys[1:]):
            for x in (x0, x1):
                self.parede(x, a, b, z0, z0, z1, z1)
        self.eixo = 0.0
        self.cor([(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)], "branco", (0, -1, 0))
        self.cor([(x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)], "sombra", (0, 1, 0))
        self.cor([(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], "branco", (0, 0, 1))

    def parede(self, x, y0, y1, za0, za1, zb0, zb1):
        """Faixa da fachada no plano x, de y0 a y1; embaixo za0 -> za1, em cima zb0 -> zb1."""
        e = 1e-4 if (y1 / P + 0.5) % 1.0 < 1e-6 else 0           # não dá a volta na textura
        uv = [_uv_parede(y0 + 1e-6, za0), _uv_parede(y1 - e - 1e-6, za1), _uv_parede(y1 - e - 1e-6, zb1), _uv_parede(y0 + 1e-6, zb0)]
        self.quad([(x, y0, za0), (x, y1, za1), (x, y1, zb1), (x, y0, zb0)], uv, (1 if x > MEIO_X + self.eixo else -1, 0, 0))

    def gravar(self, pasta: Path):
        pasta.mkdir(parents=True, exist_ok=True)
        lin = [f"# {NOME}: Arcos da Lapa (scripts/gerador/marco_arcos_lapa.py)", f"mtllib {NOME}.mtl", f"o {NOME}", f"usemtl {NOME}"]
        lin += [f"v {x:.5f} {y:.5f} {z:.5f}" for x, y, z in self.v]
        lin += [f"vt {u:.5f} {v:.5f}" for u, v in self.vt]
        lin += ["f " + " ".join(f"{i + 1}/{i + 1}" for i in q) for q in self.f]
        (pasta / f"{NOME}.obj").write_text("\n".join(lin) + "\n", encoding="utf-8")
        (pasta / f"{NOME}.mtl").write_text(f"newmtl {NOME}\nKd 1 1 1\nKa .25 .25 .25\nKs 0 0 0\nd 1\nillum 1\nmap_Kd {NOME}.png\n",
                                          encoding="utf-8")
        textura().save(pasta / f"{NOME}.png")


# ---------------------------------------------------------------- textura da fachada (um vão)
def textura() -> Image.Image:
    rng = np.random.default_rng(1750)
    H = TEX - 64
    pxt = TEX / P                                   # px por tile na horizontal
    zpx = H / PARAPEITO                             # px por tile na vertical

    def ruido(ku, kv, a):
        g = rng.random((kv, ku))
        g = np.concatenate([g, g[:, :1]], 1)
        im = Image.fromarray((g * 255).astype(np.uint8)).resize((TEX + TEX // ku, H), Image.BICUBIC).crop((0, 0, TEX, H))
        return (np.asarray(im, float) / 255 - 0.5) * a
    Z = PARAPEITO - (np.arange(H) + 0.5)[:, None] / zpx
    base = np.array(CORES["branco"], float)
    t = 1 + ruido(6, 14, 0.07) + ruido(24, 60, 0.05)
    img = base * t[..., None]
    # escorridos escuros de chuva: embaixo do parapeito, da cornija do meio; umidade no pé
    esc = np.zeros((H, TEX))
    for topo, comp, n in ((TOPO2, 1.5, 46), (TOPO1, 0.9, 34), (PARAPEITO, 0.5, 40)):
        for _ in range(n):
            x, larg, c = rng.integers(0, TEX), rng.integers(4, 16), comp * rng.uniform(0.25, 1.0)
            y0 = int((PARAPEITO - topo) * zpx)
            alt = int(c * zpx)
            faixa = np.linspace(1, 0, alt)[:, None] * rng.uniform(0.25, 0.6)
            xs = np.arange(x, x + larg) % TEX
            parte = esc[y0:y0 + alt][:, xs]
            esc[y0:y0 + alt][:, xs] = np.maximum(parte, faixa[:parte.shape[0]])
            for k, xx in enumerate(xs):
                esc[y0:y0 + alt, xx] = np.maximum(esc[y0:y0 + alt, xx], faixa[:, 0][:esc[y0:y0 + alt].shape[0]])
    esc = np.maximum(esc, np.clip((0.55 - Z) / 0.55, 0, 1) * (0.42 + ruido(16, 40, 0.5)))
    esc = np.asarray(Image.fromarray((np.clip(esc, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(2.2)), float) / 255
    img = img * (1 - 0.42 * esc)[..., None] + np.array([96, 92, 82.0]) * (0.42 * esc)[..., None]
    out = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(out)

    def y_de(z):
        return (PARAPEITO - z) * zpx
    # filetes (sombra da cornija) e os nichos em ogiva do parapeito
    for z in (TOPO1, TOPO2):
        d.rectangle([0, y_de(z) + 1, TEX, y_de(z) + 7], fill=(150, 144, 130))
    passo = pxt / 2
    for k in range(P * 2):
        cx = (k + 0.5) * passo
        w, z0, z1 = pxt * 0.13, TOPO2 + 0.12, PARAPEITO - 0.16
        d.polygon([(cx - w, y_de(z0)), (cx - w, y_de(z0 + 0.22)), (cx, y_de(z1)), (cx + w, y_de(z0 + 0.22)), (cx + w, y_de(z0))],
                  fill=(150, 142, 126))
    # moldura do óculo (em cima do pilar, no meio da imagem)
    r = (OCULO_R + 0.09)
    d.ellipse([TEX / 2 - r * pxt, y_de(OCULO_Z + r), TEX / 2 + r * pxt, y_de(OCULO_Z - r)], outline=(196, 190, 174), width=8)
    tudo = Image.new("RGB", (TEX, TEX))
    tudo.paste(out, (0, 0))
    d = ImageDraw.Draw(tudo)
    for i, c in enumerate(CORES.values()):
        d.rectangle([i * 64, H, i * 64 + 63, TEX], fill=c)
    return tudo


# ---------------------------------------------------------------- geometria
def _arco(y, mola):
    """Altura do intradorso no ponto y do vão (0,5 a 3,5), ou None no pilar."""
    d = y - P / 2
    return mola + math.sqrt(max(R * R - d * d, 0.0)) if abs(d) <= R + 1e-9 else None


def montar(pasta: Path) -> dict:
    m = Malha()
    ya, yb = -0.49, VAOS_MODELO * P + 0.49
    N = 20
    cortes = [P / 2 - R * math.cos(math.pi * k / N) for k in range(N + 1)]       # mais fino perto da nascença

    def fileira(meia, z0, mola, topo):
        x0, x1 = MEIO_X - meia, MEIO_X + meia
        for v in range(VAOS_MODELO):
            b = v * P
            for a, c in zip(cortes, cortes[1:]):
                h0, h1 = _arco(a, mola), _arco(c, mola)
                for x in (x0, x1):
                    m.parede(x, b + a, b + c, h0, h1, topo, topo)
                m.cor([(x0, b + a, h0), (x1, b + a, h0), (x1, b + c, h1), (x0, b + c, h1)],      # intradorso
                      "sombra" if (a + c) / 2 < P / 2 else "branco",
                      (0, P / 2 - (a + c) / 2, -1e-3))
        for j in range(VAOS_MODELO + 1):                                                        # pilares
            c = j * P
            com_oculo = z0 > 1 and 0 < j < VAOS_MODELO
            ys = np.concatenate([[-0.5], np.linspace(-0.45, 0.45, 19), [0.5]]) if 0 < j < VAOS_MODELO else np.linspace(
                -0.49 if j == 0 else -0.5, 0.49 if j else 0.5, 21)
            for a, e in zip(ys, ys[1:]):
                za = math.sqrt(max(OCULO_R ** 2 - a * a, 0)) if com_oculo else 0
                ze = math.sqrt(max(OCULO_R ** 2 - e * e, 0)) if com_oculo else 0
                for x in (x0, x1):
                    if za or ze:
                        m.parede(x, c + a, c + e, z0, z0, OCULO_Z - za, OCULO_Z - ze)
                        m.parede(x, c + a, c + e, OCULO_Z + za, OCULO_Z + ze, topo, topo)
                    else:
                        m.parede(x, c + a, c + e, z0, z0, topo, topo)
                if za or ze:
                    m.cor([(x0, c + a, OCULO_Z - za), (x1, c + a, OCULO_Z - za), (x1, c + e, OCULO_Z - ze), (x0, c + e, OCULO_Z - ze)], "branco", (0, 0, 1))
                    m.cor([(x0, c + a, OCULO_Z + za), (x1, c + a, OCULO_Z + za), (x1, c + e, OCULO_Z + ze), (x0, c + e, OCULO_Z + ze)], "sombra", (0, 0, -1))
            for y, cor, ponta in ((c - FACE, "branco", j == 0), (c + FACE, "sombra", j == VAOS_MODELO)):
                m.cor([(x0, y, z0), (x1, y, z0), (x1, y, topo if ponta else mola), (x0, y, topo if ponta else mola)], cor, (0, y - c, 0))
        m.cor([(x0, ya, topo), (x1, ya, topo), (x1, yb, topo), (x0, yb, topo)], "laje" if z0 > 1 else "sombra", (0, 0, 1))

    fileira(E1, 0.0, MOLA1, TOPO1)
    fileira(E2, TOPO1, MOLA2, TOPO2)
    # pé dos pilares: soco embaixo e, na fileira de cima, a base mais larga (as fotos mostram o degrau)
    for j in range(VAOS_MODELO + 1):
        c = j * P
        m.caixa_parede(MEIO_X - E1 - 0.03, c - 0.495, 0, MEIO_X + E1 + 0.03, c + 0.495, 0.45)
        m.caixa_parede(MEIO_X - E2 - 0.10, c - 0.495, TOPO1, MEIO_X + E2 + 0.10, c + 0.495, TOPO1 + 1.0)
    # cornijas
    for z, meia in ((TOPO1, E1 + 0.05), (TOPO2, E2 + 0.09)):
        for s in (-1, 1):
            xe = MEIO_X + s * meia
            xi = MEIO_X + s * (meia - 0.16)
            m.caixa(min(xe, xi), ya, z - 0.12, max(xe, xi), yb, z + 0.03, "branco")
    # parapeitos
    for s in (-1, 1):
        xe, xi = MEIO_X + s * E2, MEIO_X + s * (E2 - 0.14)
        m.caixa_parede(min(xe, xi), ya, TOPO2, max(xe, xi), yb, PARAPEITO)
    # trilhos
    for x in (MEIO_X - 0.3, MEIO_X + 0.3):
        m.caixa(x - 0.04, ya, TOPO2, x + 0.04, yb, TOPO2 + 0.06, "trilho")
    bonde(m, 4 * P, TOPO2 + 0.06)                     # vãos 3 e 4 do modelo, centrado no pilar 4
    m.gravar(pasta)
    info = {"vertices": len(m.v), "faces": len(m.f), "altura": round(max(v[2] for v in m.v), 2)}
    print(info)
    return info


def bonde(m: Malha, cy, z):
    """Bonde de Santa Teresa: amarelo, aberto dos lados, com bancos, teto claro, faróis e a haste do fio;
    e os postes com o arco do cabo, um de cada lado do pilar."""
    L, W = 2.45, 0.52                                 # meio comprimento e meia largura
    x0, x1 = MEIO_X - W, MEIO_X + W
    m.caixa(x0 + 0.1, cy - L * 0.7, z, x1 - 0.1, cy + L * 0.7, z + 0.22, "ferro")
    m.caixa(x0, cy - L, z + 0.22, x1, cy + L, z + 0.36, "amarelo_esc")
    for s in (-1, 1):                                 # frentes
        a, b = sorted((cy + s * L, cy + s * (L - 0.16)))
        m.caixa(x0, a, z + 0.36, x1, b, z + 1.0, "amarelo")
        m.caixa(x0 + 0.06, a + 0.02, z + 1.0, x1 - 0.06, b - 0.02, z + 1.5, "vao")
        for x in (x0, x1 - 0.09, MEIO_X - 0.045):
            m.caixa(x, a, z + 1.0, x + 0.09, b, z + 1.55, "amarelo")
        f = cy + s * (L + 0.02)
        m.caixa(MEIO_X - 0.12, min(f, f + s * 0.05), z + 0.62, MEIO_X + 0.12, max(f, f + s * 0.05), z + 0.84, "farol")
        m.caixa(x0 + 0.08, min(f, f + s * 0.02), z + 1.36, x1 - 0.08, max(f, f + s * 0.02), z + 1.5, "azul")
    n = 7
    for k in range(n + 1):                            # colunas dos lados e bancos
        y = cy - L + 0.16 + (2 * L - 0.32) * k / n
        for x in (x0, x1 - 0.06):
            m.caixa(x, y - 0.035, z + 0.36, x + 0.06, y + 0.035, z + 1.58, "amarelo")
        if k < n:
            m.caixa(x0 + 0.07, y + 0.12, z + 0.36, x1 - 0.07, y + 0.42, z + 0.66, "madeira")
            m.caixa(x0 + 0.07, y + 0.12, z + 0.66, x1 - 0.07, y + 0.19, z + 0.98, "madeira")
    m.caixa(x0 - 0.05, cy - L - 0.08, z + 1.55, x1 + 0.05, cy + L + 0.08, z + 1.68, "amarelo")
    m.caixa(x0 + 0.05, cy - L, z + 1.68, x1 - 0.05, cy + L, z + 1.78, "teto")
    m.caixa(MEIO_X - 0.16, cy - 1.5, z + 1.78, MEIO_X + 0.16, cy + 1.5, z + 1.9, "teto")
    for s in (-1, 1):                                 # postes em pórtico, em cima dos pilares vizinhos
        y = cy + s * P
        for x in (MEIO_X - E2 + 0.05, MEIO_X + E2 - 0.11):
            m.caixa(x, y - 0.035, TOPO2, x + 0.06, y + 0.035, z + 2.7, "ferro")
        m.caixa(MEIO_X - E2 + 0.05, y - 0.03, z + 2.62, MEIO_X + E2 - 0.05, y + 0.03, z + 2.7, "ferro")


# ---------------------------------------------------------------- folha de peças e colocação no mapa
def colocacao(existe) -> list[tuple[int, int, int, int]]:
    """[(dx, dy, andar, dy no modelo)]: cada tile do aqueduto inteiro e de que tile do modelo ele sai."""
    out = []
    n = VAOS * P
    for dy in range(n + 1):
        vao, r = divmod(dy, P)
        if dy == 0:
            fonte = 0
        elif dy == n:
            fonte = VAOS_MODELO * P
        elif BONDE_NO_VAO[0] * P - P <= dy <= BONDE_NO_VAO[1] * P + P + 0:
            # do pilar do poste norte ao pilar do poste sul (o bonde é centrado no pilar 4 do modelo)
            fonte = 4 * P + (dy - BONDE_NO_VAO[1] * P)
        else:
            fonte = P + r
        for (i, j, k) in existe:
            if j == fonte:
                out.append((i, dy, k, j))
    return out


def acender(pasta: Path) -> None:
    """cor.png (cor chapada) x luz.png (luz por face, como as peças do jogo: topo claro, sul claro, leste mais
    escuro); os dois saem do marco_pecas com a luz trocada (a luz de estúdio do original deixava a face sul
    mais escura que a leste, o contrário dos prédios do jogo)."""
    luz = pasta / "luz.png"
    if not luz.exists():
        return
    cor = np.array(Image.open(pasta / "cor.png").convert("RGBA")).astype(float)
    lz = np.asarray(Image.open(luz).convert("L").resize((cor.shape[1], cor.shape[0])), float) / 255
    cor[..., :3] *= lz[..., None]
    Image.fromarray(np.clip(cor, 0, 255).astype(np.uint8), "RGBA").save(pasta / "cor.png")
    luz.unlink()


def folha(pasta: Path, raiz: Path) -> dict:
    """Usa o marco_folha.py com a raiz trocada (rascunho: nada vai para kits/), depois guarda só as peças usadas."""
    import marco_folha as MF
    MF.RAIZ = raiz
    (raiz / "kits" / "tiles").mkdir(parents=True, exist_ok=True)
    arq = pasta / "pecas" / "pecas.json"
    info = json.loads(arq.read_text(encoding="utf-8"))
    info["solidos"] = [[i, j * P] for i in (0, 1) for j in range(VAOS_MODELO + 1)]
    info["longe"] = False
    arq.write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
    acender(pasta / "pecas")
    r = MF.montar(pasta / "pecas", pasta / f"{NOME}.png", FOLHA, "rsb_marcos")
    man_arq = raiz / "kits" / "tiles" / f"{FOLHA}.json"
    man = json.loads(man_arq.read_text(encoding="utf-8"))
    por_desl = {tuple(p["deslocamento"]): p for p in man["pecas"]}
    col = colocacao(por_desl)
    usadas = sorted({(i, j, k) for i, _dy, k, j in col}, key=lambda t: (t[2], t[1], t[0]))
    velha = Image.open(raiz / "kits" / "tiles" / f"{FOLHA}.png")
    # peças iguais pixel a pixel e com o mesmo lugar no módulo viram uma só
    novo, num, chave_n = [], {}, {}
    for t in usadas:
        p = por_desl[t]
        n = int(p["peca"].rsplit("_", 1)[1])
        cel = velha.crop((n % 8 * 128, n // 8 * 256, n % 8 * 128 + 128, n // 8 * 256 + 256))
        chave = (t[0], t[2], t[1] % P == 0, cel.tobytes())
        if chave not in chave_n:
            chave_n[chave] = len(novo)
            novo.append((p, cel))
        num[t] = chave_n[chave]
    nova = Image.new("RGBA", (1024, (len(novo) + 7) // 8 * 256))
    pecas = []
    for n, (p, cel) in enumerate(novo):
        nova.paste(cel, (n % 8 * 128, n // 8 * 256))
        pecas.append(dict(p, peca=f"{FOLHA}_{n}"))
    nova.save(raiz / "kits" / "tiles" / f"{FOLHA}.png")
    man["pecas"] = pecas
    man["colocacao"] = [[i, dy, k, num[(i, j, k)]] for i, dy, k, j in col]
    man_arq.write_text(json.dumps(man, ensure_ascii=False, indent=1), encoding="utf-8")
    MF.escrever_manifesto(raiz / "kits" / "viewpoint" / "rsb_marcos", "rsb_marcos")
    r = {"pecas_do_modelo": r["pecas"], "pecas_na_folha": len(novo), "objetos_no_mapa": len(col),
         "fora": r["pixels_fora_da_peca"], "tiles": [2, VAOS * P + 1]}
    print(r)
    return r


if __name__ == "__main__":
    if sys.argv[1] == "modelo":
        montar(Path(sys.argv[2]))
    else:
        folha(Path(sys.argv[2]), Path(sys.argv[3]))
