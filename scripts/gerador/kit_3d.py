"""Modelos 3D do Viewpoint para objetos do Kit Brasil (D-07; usuário, 04/12/2026: "se fizer tiles,
devem existir também o modelo 3D para eles").

Formas simples (caixas e cilindros), na mesma convenção dos marcos (scripts/blender/marco_pecas.py):
X para leste, Y para o sul, Z para cima, 1.0 = 1 tile, origem no centro do tile, no chão do andar;
um andar tem sqrt(6) tiles de altura. Cor por uma paleta pequena (rsb_kit.png), um pixel por cor.

Peças (as mesmas do isométrico, com a função do jogo já na folha `kits/tiles/*.json`):
- rsb_objetos_casa_01_0..3: tanque de lavar roupa de cimento (frente S, L, N, O), com a coluna, a
  cuba, a borda e a "tábua" de esfregar inclinada; encostado na parede de trás;
- rsb_objetos_laje_01_0 / _1: caixa d'água azul de 1000 L e 500 L (cilindro com tampa).

Grava kits/viewpoint/rsb_kit/ (pack.properties, rsb_kit.mtl, rsb_kit.png, um .obj por peça); o
pipeline instala o pacote no mod junto com o dos marcos.
Uso: python -I -X utf8 kit_3d.py
"""
from __future__ import annotations

import math
from pathlib import Path

from PIL import Image

RAIZ = Path(__file__).resolve().parents[2]
PASTA = RAIZ / "kits" / "viewpoint" / "rsb_kit"
NOME = "rsb_kit"
PALETA = {"cimento": (168, 166, 160), "cimento_escuro": (120, 118, 112), "agua": (90, 120, 140),
          "azul": (40, 90, 170), "azul_escuro": (28, 62, 120), "cano": (235, 235, 230),
          "fio_vermelho": (200, 40, 40), "fio_azul": (40, 80, 200), "fio_verde": (40, 160, 70),
          "metal": (140, 140, 145), "tijolo": (176, 86, 52), "preto": (30, 30, 30), "folha": (50, 120, 40),
          "terracota": (160, 90, 60), "botijao": (110, 130, 150), "amianto": (150, 150, 138),
          "vidro": (130, 170, 192), "aluminio": (176, 180, 186), "branco": (236, 236, 232),
          "madeira": (125, 80, 45), "branco_sombra": (190, 190, 186), "madeira_sombra": (92, 58, 32)}
CORES = list(PALETA)
G = 8                                    # textura: grade de G x G cores


def _uv(cor):
    i = CORES.index(cor)
    return ((i % G) + 0.5) / G, 1 - ((i // G) + 0.5) / G


class Modelo:
    def __init__(self):
        self.v, self.f = [], []          # f: (índices dos vértices, cor)

    def quad(self, pts, cor):
        base = len(self.v)
        self.v += pts
        self.f.append(([base + i for i in range(len(pts))], cor))

    def caixa(self, x0, x1, y0, y1, z0, z1, cor, sem_baixo=True):
        P = lambda x, y, z: (x, y, z)
        self.quad([P(x0, y0, z1), P(x0, y1, z1), P(x1, y1, z1), P(x1, y0, z1)], cor)     # topo
        if not sem_baixo:
            self.quad([P(x0, y0, z0), P(x1, y0, z0), P(x1, y1, z0), P(x0, y1, z0)], cor)
        self.quad([P(x0, y1, z0), P(x1, y1, z0), P(x1, y1, z1), P(x0, y1, z1)], cor)     # sul
        self.quad([P(x1, y0, z0), P(x0, y0, z0), P(x0, y0, z1), P(x1, y0, z1)], cor)     # norte
        self.quad([P(x1, y1, z0), P(x1, y0, z0), P(x1, y0, z1), P(x1, y1, z1)], cor)     # leste
        self.quad([P(x0, y0, z0), P(x0, y1, z0), P(x0, y1, z1), P(x0, y0, z1)], cor)     # oeste

    def cilindro(self, cx, cy, r, z0, z1, cor, cor_topo=None, n=20):
        for i in range(n):
            a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
            p0, p1 = (cx + r * math.cos(a0), cy + r * math.sin(a0)), (cx + r * math.cos(a1), cy + r * math.sin(a1))
            self.quad([(*p1, z0), (*p0, z0), (*p0, z1), (*p1, z1)], cor)
        topo = [(cx + r * math.cos(2 * math.pi * i / n), cy + r * math.sin(2 * math.pi * i / n), z1) for i in range(n)]
        self.quad(topo[::-1], cor_topo or cor)

    def girado(self, quartos: int) -> "Modelo":
        """O mesmo modelo girado em volta do centro do tile, quartos de volta de sul para oeste
        (frente S -> O -> N -> L, como o relógio visto de cima com Y para o sul)."""
        m = Modelo()
        m.f = list(self.f)
        for x, y, z in self.v:
            for _ in range(quartos % 4):
                x, y = -y, x
            m.v.append((x, y, z))
        return m

    def obj(self, nome: str) -> str:
        lin = [f"# {nome} (scripts/gerador/kit_3d.py): X leste, Y sul, Z para cima; 1.0 = 1 tile; origem no centro do tile",
               f"mtllib {NOME}.mtl", f"o {nome}", f"usemtl {NOME}"]
        lin += [f"v {x:.4f} {y:.4f} {z:.4f}" for x, y, z in self.v]
        lin += [f"vt {u:.4f} {v:.4f}" for u, v in (_uv(c) for c in CORES)]
        normais, corpo = [], []
        for ids, cor in self.f:
            a, b, c = (self.v[i] for i in ids[:3])
            u = [b[k] - a[k] for k in range(3)]
            w = [c[k] - a[k] for k in range(3)]
            n = (u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0])
            t = math.sqrt(sum(k * k for k in n)) or 1
            # as duas faces (Y para o sul inverte o sentido; assim não importa o lado que o Viewpoint desenha)
            for lado, seq in ((1, ids), (-1, ids[::-1])):
                normais.append(tuple(lado * k / t for k in n))
                corpo.append("f " + " ".join(f"{i + 1}/{CORES.index(cor) + 1}/{len(normais)}" for i in seq))
        lin += [f"vn {a:.4f} {b:.4f} {c:.4f}" for a, b, c in normais]
        return "\n".join(lin + corpo) + "\n"


def tanque_s() -> Modelo:
    """Tanque de cimento com a frente para o sul, encostado na parede norte (y = -0.5)."""
    m = Modelo()
    m.caixa(-0.12, 0.12, -0.45, -0.2, 0.0, 0.62, "cimento_escuro")                 # coluna
    m.caixa(-0.32, 0.32, -0.48, 0.12, 0.62, 0.66, "cimento", sem_baixo=False)      # fundo da cuba
    for x0, x1, y0, y1 in ((-0.32, 0.32, -0.48, -0.42), (-0.32, -0.26, -0.48, 0.12),
                           (0.26, 0.32, -0.48, 0.12), (-0.32, 0.32, 0.06, 0.12)):
        m.caixa(x0, x1, y0, y1, 0.66, 0.88, "cimento")                             # bordas
    m.quad([(-0.26, -0.15, 0.68), (-0.26, 0.06, 0.84), (0.0, 0.06, 0.84), (0.0, -0.15, 0.68)], "cimento_escuro")  # tábua
    m.caixa(-0.26, 0.0, -0.42, -0.15, 0.66, 0.7, "agua")                           # água no fundo
    m.caixa(0.1, 0.14, -0.5, -0.44, 0.88, 1.05, "cano")                            # torneira
    return m


def caixa_dagua(r: float, h: float) -> Modelo:
    m = Modelo()
    m.cilindro(0, 0, r * 0.86, 0.0, h * 0.75, "azul")
    m.cilindro(0, 0, r, h * 0.75, h * 0.9, "azul")
    m.cilindro(0, 0, r * 0.55, h * 0.9, h, "azul_escuro")                         # tampa
    m.caixa(r * 0.8, r * 1.05, -0.04, 0.04, 0.1, 0.18, "cano", sem_baixo=False)  # saída
    return m


ANDAR = math.sqrt(6)


def botijao() -> Modelo:
    m = Modelo()
    m.cilindro(0, 0, 0.16, 0.0, 0.42, "botijao", n=14)
    m.cilindro(0, 0, 0.06, 0.42, 0.5, "metal", n=8)
    return m


def espada_sao_jorge() -> Modelo:
    m = Modelo()
    m.cilindro(0, 0, 0.16, 0.0, 0.3, "terracota", n=12)
    for i, (dx, dy) in enumerate(((0, 0), (0.06, 0.04), (-0.06, 0.03), (0.03, -0.06), (-0.04, -0.05))):
        m.caixa(dx - 0.025, dx + 0.025, dy - 0.01, dy + 0.01, 0.3, 0.75 + 0.08 * (i % 2), "folha")
    return m


def cadeira_fio_s(cor: str) -> Modelo:
    """Cadeira de fio (de praia/varanda) virada para o sul: encosto ao norte, inclinado."""
    m = Modelo()
    for x in (-0.2, 0.18):
        for y in (-0.18, 0.18):
            m.caixa(x, x + 0.02, y, y + 0.02, 0.0, 0.38, "metal")
    m.caixa(-0.2, 0.2, -0.2, 0.2, 0.36, 0.4, cor, sem_baixo=False)                # assento
    m.quad([(-0.2, -0.2, 0.4), (0.2, -0.2, 0.4), (0.2, -0.3, 0.95), (-0.2, -0.3, 0.95)], cor)   # encosto
    return m


def na_parede_n(x0, x1, z0, z1, cor, fundo=0.06) -> Modelo:
    m = Modelo()
    m.caixa(x0, x1, -0.5, -0.5 + fundo, z0, z1, cor, sem_baixo=False)
    return m


def grade_n(losango: bool) -> Modelo:
    m = Modelo()
    z0, z1 = 0.85, 2.0
    for i in range(6):
        x = -0.4 + i * 0.16
        m.caixa(x, x + 0.02, -0.5, -0.47, z0, z1, "preto")
    for z in ((z0, z1) if losango else (z0, (z0 + z1) / 2, z1)):
        m.caixa(-0.42, 0.42, -0.5, -0.47, z - 0.01, z + 0.01, "preto")
    if losango:
        for i in range(4):
            xa = -0.4 + i * 0.2
            m.quad([(xa, -0.47, z0), (xa + 0.02, -0.47, z0), (xa + 0.22, -0.47, z1), (xa + 0.2, -0.47, z1)], "preto")
    return m


def relogio_luz_n() -> Modelo:
    m = na_parede_n(-0.18, 0.18, 0.9, 1.5, "cimento")
    m.caixa(-0.1, 0.1, -0.44, -0.42, 1.1, 1.35, "preto", sem_baixo=False)            # visor
    m.caixa(0.14, 0.17, -0.47, -0.44, 1.5, 2.4, "metal")                            # cano de entrada
    return m


def interfone_n() -> Modelo:
    m = na_parede_n(-0.3, -0.05, 0.9, 1.3, "metal")                                # caixa de correio
    m.caixa(0.05, 0.17, -0.5, -0.45, 1.2, 1.45, "cimento_escuro", sem_baixo=False)  # interfone
    m.caixa(0.2, 0.36, -0.5, -0.48, 1.6, 1.75, "cano", sem_baixo=False)             # número
    return m


def caixa_amianto() -> Modelo:
    m = Modelo()
    m.caixa(-0.42, 0.42, -0.35, 0.35, 0.0, 0.7, "amianto", sem_baixo=False)
    m.caixa(-0.45, 0.45, -0.38, 0.38, 0.7, 0.76, "cimento_escuro", sem_baixo=False)
    return m


def churrasqueira_s() -> Modelo:
    m = Modelo()
    m.caixa(-0.45, 0.45, -0.45, 0.2, 0.0, 0.8, "tijolo", sem_baixo=False)
    m.caixa(-0.35, 0.35, 0.18, 0.22, 0.45, 0.7, "preto", sem_baixo=False)          # boca
    m.caixa(-0.15, 0.15, -0.4, -0.1, 0.8, 1.9, "tijolo")                            # chaminé
    return m


def pilar_ferro() -> Modelo:
    m = Modelo()
    m.caixa(-0.5, -0.25, -0.5, -0.25, 0.0, 0.9, "cimento")
    for dx, dy in ((0.04, 0.04), (0.17, 0.04), (0.04, 0.17), (0.17, 0.17)):
        m.caixa(-0.5 + dx, -0.48 + dx, -0.5 + dy, -0.48 + dy, 0.9, 1.6, "terracota")
    return m


def ferro_espera() -> Modelo:
    m = Modelo()
    m.caixa(-0.2, 0.2, -0.2, 0.2, 0.0, 0.08, "cimento_escuro", sem_baixo=False)
    for dx, dy in ((-0.1, -0.1), (0.1, -0.1), (-0.1, 0.1), (0.1, 0.1)):
        m.caixa(dx, dx + 0.02, dy, dy + 0.02, 0.08, 0.7, "terracota")
    return m


def antena_w() -> Modelo:
    """Antena parabólica com o prato virado para o oeste."""
    m = Modelo()
    m.caixa(-0.03, 0.03, -0.03, 0.03, 0.0, 0.7, "metal")
    n = 14
    for i in range(n):
        a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        m.quad([(-0.05, 0, 0.85), (-0.12, 0.38 * math.cos(a0), 0.85 + 0.38 * math.sin(a0)),
                (-0.12, 0.38 * math.cos(a1), 0.85 + 0.38 * math.sin(a1))], "cano")
    m.caixa(-0.35, -0.3, -0.02, 0.02, 0.83, 0.87, "metal")                          # braço do LNB
    return m


def varal_x() -> Modelo:
    m = Modelo()
    for x in (-0.45, 0.43):
        m.caixa(x, x + 0.03, -0.02, 0.01, 0.0, 1.6, "metal")
    for y in (-0.15, 0.0, 0.15):
        m.caixa(-0.45, 0.46, y, y + 0.01, 1.55, 1.56, "metal")
    for i, (x, cor) in enumerate(((-0.3, "fio_vermelho"), (-0.05, "cano"), (0.2, "fio_azul"))):
        y = (-0.15, 0.0, 0.15)[i]
        m.caixa(x, x + 0.2, y, y + 0.005, 1.1, 1.55, cor)                            # roupa estendida
    return m


def tijolos() -> Modelo:
    m = Modelo()
    m.caixa(-0.35, 0.35, -0.3, 0.3, 0.0, 0.55, "tijolo", sem_baixo=False)
    m.caixa(-0.35, 0.1, -0.3, 0.3, 0.55, 0.7, "tijolo")
    return m


# ---- janelas de correr (kit_janelas_br.py): vão da janela comum das paredes, u 0,214-0,770 do tile e
# 1,08-2,10 m de altura (kit_ciep._vao_padrao); 2,8 m = um andar
JA, JB = 0.214 - 0.5, 0.770 - 0.5
JZ0, JZ1 = 1.08 / 2.8 * ANDAR, 2.10 / 2.8 * ANDAR
JANELA_TIPOS = {0: ("aluminio", None), 8: ("branco", None), 16: ("branco", "branco"), 24: ("madeira", "madeira")}


def janela_n(base: int, estado: str) -> Modelo:
    """Janela de correr na parede N (y = -0.5); a câmera vê o lado de +y (o de fora, na fachada)."""
    caix, ven = JANELA_TIPOS[base]
    m = Modelo()
    y0 = -0.5
    meio = (JA + JB) / 2

    def folha(x0, x1, d, vidro=True, quebrado=False):
        if vidro:
            z1 = JZ0 + (JZ1 - JZ0) * (0.35 if quebrado else 1.0)     # caco embaixo
            m.quad([(x0, y0 + d, JZ0), (x1, y0 + d, JZ0), (x1, y0 + d, z1), (x0, y0 + d, z1)], "vidro")
        m.caixa(x0, x1, y0 + d - 0.008, y0 + d + 0.008, JZ0, JZ0 + 0.04, caix)
        m.caixa(x0, x1, y0 + d - 0.008, y0 + d + 0.008, JZ1 - 0.04, JZ1, caix)
        m.caixa(x0, x0 + 0.03, y0 + d - 0.008, y0 + d + 0.008, JZ0, JZ1, caix)
        m.caixa(x1 - 0.03, x1, y0 + d - 0.008, y0 + d + 0.008, JZ0, JZ1, caix)

    def veneziana(x0, x1, d):
        m.caixa(x0, x1, y0 + d - 0.01, y0 + d + 0.01, JZ0, JZ1, ven)
        z = JZ0 + 0.08
        while z < JZ1 - 0.06:
            m.caixa(x0 + 0.03, x1 - 0.03, y0 + d + 0.01, y0 + d + 0.014, z, z + 0.025, f"{ven}_sombra")
            z += 0.09

    m.caixa(JA - 0.02, JB + 0.02, y0, y0 + 0.05, JZ0 - 0.03, JZ0, caix)          # marco
    m.caixa(JA - 0.02, JB + 0.02, y0, y0 + 0.05, JZ1, JZ1 + 0.03, caix)
    m.caixa(JA - 0.02, JA, y0, y0 + 0.05, JZ0, JZ1, caix)
    m.caixa(JB, JB + 0.02, y0, y0 + 0.05, JZ0, JZ1, caix)
    sv, qb = estado == "sem_vidro", estado == "quebrada"
    if ven is None:
        if estado == "aberta":
            folha(JA, meio + 0.03, 0.01)
            folha(JA + 0.01, meio + 0.04, 0.03)
        else:
            folha(JA, meio + 0.03, 0.01, not sv, qb)
            folha(meio - 0.03, JB, 0.03, not sv, qb)
    elif estado == "fechada":
        folha(JA, meio + 0.03, 0.005)
        folha(meio - 0.03, JB, 0.017)
        veneziana(JA, meio + 0.03, 0.035)
        veneziana(meio - 0.03, JB, 0.055)
    else:
        folha(JA, meio + 0.03, 0.005, not sv)
        if qb:
            folha(meio - 0.03, JB, 0.017, True, True)
        veneziana(JA, meio + 0.03, 0.035)
        veneziana(JA + 0.01, meio + 0.04, 0.055)
    return m


def para_oeste(n: Modelo) -> Modelo:
    """A peça da parede N espelhada para a parede O (x <-> y): o lado aberto fica no mesmo u do desenho
    (u cresce de oeste para leste na parede N e de norte para sul na O)."""
    m = Modelo()
    m.f = list(n.f)
    m.v = [(y, x, z) for x, y, z in n.v]
    return m


def janelas() -> dict[str, Modelo]:
    out = {}
    for base in JANELA_TIPOS:
        for desloc, estado in ((0, "fechada"), (2, "aberta"), (4, "quebrada"), (6, "sem_vidro")):
            n = janela_n(base, estado)
            out[f"rsb_janelas_casa_01_{base + desloc}"] = para_oeste(n)
            out[f"rsb_janelas_casa_01_{base + desloc + 1}"] = n
    return out


def pecas() -> dict[str, Modelo]:
    t = tanque_s()
    cad = {c: cadeira_fio_s(c) for c in ("fio_vermelho", "fio_azul", "fio_verde")}
    out = {}
    for i, c in enumerate(("fio_vermelho", "fio_azul", "fio_verde")):
        # s, l, n, o: virada para S, L (girada 3 quartos), N, O
        for j, q in enumerate((0, 3, 2, 1)):
            out[f"rsb_objetos_casa_01_{6 + 4 * i + j}"] = cad[c].girado(q)
    for base, mod in ((18, relogio_luz_n()), (19, interfone_n()), (20, grade_n(False)), (21, grade_n(True))):
        out[f"rsb_objetos_casa_01_{base}"] = mod                     # parede N
        out[f"rsb_objetos_casa_01_{base + 4}"] = mod.girado(3)       # parede O (um quarto leva N -> L; três, N -> O)
    ant = antena_w()
    out.update({"rsb_objetos_casa_01_4": botijao(), "rsb_objetos_casa_01_5": espada_sao_jorge(),
                "rsb_objetos_laje_01_2": caixa_amianto(), "rsb_objetos_laje_01_3": churrasqueira_s(),
                "rsb_objetos_laje_01_4": churrasqueira_s().girado(3), "rsb_objetos_laje_01_5": pilar_ferro(),
                "rsb_objetos_laje_01_6": ferro_espera(),
                "rsb_objetos_laje_01_7": ant, "rsb_objetos_laje_01_8": ant.girado(1),     # O -> N -> L -> S
                "rsb_objetos_laje_01_9": ant.girado(2), "rsb_objetos_laje_01_10": ant.girado(3),
                "rsb_objetos_laje_01_11": varal_x(), "rsb_objetos_laje_01_12": varal_x().girado(1),
                "rsb_objetos_laje_01_13": tijolos()})
    out.update(janelas())
    return {   # nome da peça do jogo -> modelo
        **out,
        "rsb_objetos_casa_01_0": t,                # frente S
        "rsb_objetos_casa_01_1": t.girado(3),      # frente L (leste)
        "rsb_objetos_casa_01_2": t.girado(2),      # frente N
        "rsb_objetos_casa_01_3": t.girado(1),      # frente O (oeste)
        "rsb_objetos_laje_01_0": caixa_dagua(0.62, 0.95),
        "rsb_objetos_laje_01_1": caixa_dagua(0.48, 0.8),
    }


def main() -> int:
    PASTA.mkdir(parents=True, exist_ok=True)
    for f in PASTA.glob("*.obj"):
        f.unlink()
    img = Image.new("RGB", (G, G), (255, 0, 255))
    for i, c in enumerate(CORES):
        img.putpixel((i % G, i // G), PALETA[c])
    img.resize((64, 64), Image.NEAREST).save(PASTA / f"{NOME}.png")
    (PASTA / f"{NOME}.mtl").write_text(f"newmtl {NOME}\nKd 1 1 1\nKa .25 .25 .25\nKs 0 0 0\nd 1\nillum 1\nmap_Kd {NOME}.png\n",
                                       encoding="utf-8")
    props = ["id=rsb-kit", "name=Real Sudeste Brasil - Kit Brasil"]
    for peca, m in pecas().items():
        modelo = peca.replace("rsb_", "rsbk_")
        (PASTA / f"{modelo}.obj").write_text(m.obj(modelo), encoding="utf-8")
        props += [f"model.{modelo}={modelo}.obj", f"bind.{peca}={modelo},0,0,0,0,1"]
    (PASTA / "pack.properties").write_text("\n".join(props) + "\n", encoding="utf-8")
    print(f"{len(props) // 2 - 1} peças com modelo 3D em {PASTA}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
