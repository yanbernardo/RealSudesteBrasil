"""Modelos 3D do Viewpoint para objetos do Kit Brasil (D-07; usuário, 04/12/2026: "se fizer tiles,
devem existir também o modelo 3D para eles").

Formas simples (caixas e cilindros), na mesma convenção dos marcos (scripts/blender/marco_pecas.py):
X para leste, Y para o sul, Z para cima, 1.0 = 1 tile, origem no centro do tile, no chão do andar;
um andar tem sqrt(6) tiles de altura. Cor por uma paleta pequena (rsb_kit.png), um pixel por cor.

Peças (as mesmas do isométrico, com a função do jogo já na folha `kits/tiles/*.json`):
- rsb_objetos_casa_01_0..3: tanque de lavar roupa de granilite (frente S, L, N, O), com a coluna, a
  cuba, a borda, o esfregador de estrias e a torneira; encostado na parede de trás;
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
          "madeira": (125, 80, 45), "branco_sombra": (190, 190, 186), "madeira_sombra": (92, 58, 32),
          # CIEP (kit_ciep.py)
          "ferro": (60, 62, 66), "azul_carteira": (40, 80, 150), "madeira_clara": (200, 160, 110),
          "inox": (196, 200, 206), "verde_quadro": (40, 86, 62), "madeira_quadro": (150, 108, 64),
          "letreiro_fundo": (238, 236, 228), "letreiro_azul": (40, 70, 140), "letreiro_texto": (60, 60, 60),
          "aluminio_claro": (214, 216, 220),
          # escadas maciças da favela (kit_favela.escadas)
          "escada_cru": (158, 154, 146), "escada_vermelha": (128, 54, 46),
          # portões da casa (kit_casa_laje.portoes)
          "verde_portao": (40, 92, 60), "chapa_branca": (240, 240, 236), "chapa_marrom": (120, 76, 52),
          "perfil": (70, 70, 74),
          # tanque de granilite (kit_casa_laje.tanque, 06/12/2026)
          "granilite": (226, 223, 214), "granilite_sombra": (190, 187, 180)}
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
    """Tanque de granilite com coluna, frente para o sul, encostado na parede norte (y = -0.5).
    Mesmas medidas do isométrico (kit_casa_laje.tanque, x e y do tile menos 0,5): cuba à esquerda,
    esfregador de estrias à direita, torneira cromada saindo da parede, sabão em barra."""
    m = Modelo()
    X0, X1, Y0, Y1, ZT, XC, e, ZF = -0.4, 0.4, -0.46, 0.16, 0.92, 0.03, 0.05, 0.6
    m.caixa(-0.14, 0.14, -0.38, 0.0, 0.0, 0.04, "granilite_sombra")                  # pé da coluna
    m.caixa(-0.11, 0.11, -0.36, -0.04, 0.04, ZF - 0.04, "granilite")                 # coluna
    m.caixa(X0, X1, Y0, Y1, ZF - 0.04, ZF, "granilite", sem_baixo=False)              # base da cuba
    m.caixa(X0 + e, XC, Y0 + e, Y1 - e, ZF, ZF + 0.005, "granilite_sombra")          # fundo da cuba
    for x0, x1, y0, y1 in ((X0, XC, Y0, Y0 + e), (X0, XC, Y1 - e, Y1), (X0, X0 + e, Y0, Y1)):
        m.caixa(x0, x1, y0, y1, ZF, ZT, "granilite")                                  # bordas da cuba
    m.caixa(XC, X1, Y0, Y1, ZF, ZT - 0.03, "granilite")                               # esfregador
    for x0, x1, y0, y1 in ((XC, XC + e, Y0, Y1), (X1 - e, X1, Y0, Y1), (XC, X1, Y0, Y0 + e), (XC, X1, Y1 - e, Y1)):
        m.caixa(x0, x1, y0, y1, ZT - 0.03, ZT, "granilite")
    for k in range(7):
        y = Y0 + e + 0.03 + k * 0.068
        m.caixa(XC + e, X1 - e, y, y + 0.03, ZT - 0.03, ZT - 0.012, "granilite_sombra")  # estrias
    m.caixa(-0.3, -0.26, -0.5, -0.28, 1.1, 1.14, "inox")                              # torneira (cano)
    m.caixa(-0.3, -0.26, -0.3, -0.26, 1.02, 1.12, "inox")                             # bica
    m.caixa(-0.34, -0.22, -0.43, -0.41, 1.19, 1.21, "inox")                           # cruzeta
    m.caixa(0.23, 0.33, -0.4, -0.31, ZT - 0.012, ZT + 0.035, "fio_azul")              # sabão em barra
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
    for i in range(6 if not losango else 0):
        x = -0.4 + i * 0.16
        m.caixa(x, x + 0.02, -0.5, -0.47, z0, z1, "preto")
    for x in (-0.42, 0.40):
        m.caixa(x, x + 0.02, -0.5, -0.47, z0, z1, "preto")
    for z in ((z0, z1) if losango else (z0, (z0 + z1) / 2, z1)):
        m.caixa(-0.42, 0.42, -0.5, -0.47, z - 0.01, z + 0.01, "preto")
    if losango:   # mesmo desenho do isométrico (kit_casa_laje.grade_janela): losangos largos (K84)
        xa, xb = -0.42, 0.42
        w = xb - xa
        for k in range(-2, 3):
            base = xa + w * k / 2
            for sinal in (1, -1):
                # reta de (base, z0) a (base + sinal * w / 2, z1), cortada dentro da grade
                ta, tb = ((xl - base) / (sinal * w / 2) for xl in (xa, xb))
                t0, t1 = max(0.0, min(ta, tb)), min(1.0, max(ta, tb))
                if t1 - t0 < 0.02:
                    continue
                pa = (base + sinal * w / 2 * t0, z0 + (z1 - z0) * t0)
                pb = (base + sinal * w / 2 * t1, z0 + (z1 - z0) * t1)
                e = 0.012
                m.quad([(pa[0] - e, -0.47, pa[1]), (pa[0] + e, -0.47, pa[1]), (pb[0] + e, -0.47, pb[1]), (pb[0] - e, -0.47, pb[1])], "preto")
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


# ---- janelas (kit_janelas_br.py, kit_ciep.janelas): SEM modelo no pacote. O Viewpoint monta as janelas
# sozinho a partir da imagem (viewpoint.world.WindowGlass), como as do jogo, que não têm modelo em pacote
# nenhum; o vidro semitransparente da imagem vira vidro transparente (K80). Um modelo nosso ficava fora
# do plano do buraco da parede e com vidro opaco.


# ---- CIEP (kit_ciep.py): mesmas medidas do desenho isométrico. Lá: x e y de 0 a 1 a partir do canto
# noroeste do tile, z em metros (um andar = 2,8 m); frente para o sul; L, N, O = girado(3), (2), (1)
# (kit_botequim.girar: L = (y, 1 - x)); objeto de parede O = o da parede N girado(3), como o isométrico.
def _m(z: float) -> float:
    return z / 2.8 * ANDAR


def _cx(m: Modelo, x0, y0, z0, x1, y1, z1, cor, sem_baixo=True):
    """Caixa nas coordenadas do kit_ciep (canto noroeste, z em metros)."""
    m.caixa(min(x0, x1) - 0.5, max(x0, x1) - 0.5, min(y0, y1) - 0.5, max(y0, y1) - 0.5,
            _m(min(z0, z1)), _m(max(z0, z1)), cor, sem_baixo)


def carteira_s() -> Modelo:
    """Carteira universitária virada para o sul: assento e encosto azuis, prancheta de madeira."""
    m = Modelo()
    for x, y in ((0.3, 0.35), (0.68, 0.35), (0.3, 0.72), (0.68, 0.72)):
        _cx(m, x - 0.012, y - 0.012, 0.0, x + 0.012, y + 0.012, 0.44, "ferro")
    _cx(m, 0.27, 0.33, 0.44, 0.71, 0.75, 0.47, "azul_carteira", False)               # assento
    _cx(m, 0.27, 0.3, 0.52, 0.71, 0.34, 0.86, "azul_carteira", False)                # encosto
    for x in (0.3, 0.68):
        _cx(m, x - 0.01, 0.32, 0.47, x + 0.01, 0.34, 0.86, "ferro")
    _cx(m, 0.62, 0.46, 0.7, 0.86, 0.9, 0.725, "madeira_clara", False)                # prancheta
    _cx(m, 0.69, 0.49, 0.47, 0.71, 0.56, 0.7, "ferro")
    _cx(m, 0.32, 0.4, 0.12, 0.66, 0.7, 0.14, "ferro", False)                         # porta-livros
    return m


def bebedouro_s() -> Modelo:
    m = Modelo()
    _cx(m, 0.3, 0.3, 0.0, 0.7, 0.7, 0.9, "inox")
    _cx(m, 0.26, 0.26, 0.9, 0.74, 0.74, 0.98, "inox", False)
    _cx(m, 0.32, 0.32, 0.975, 0.68, 0.68, 0.985, "metal", False)                     # cuba
    for x in (0.42, 0.58):
        _cx(m, x - 0.012, 0.61, 0.98, x + 0.012, 0.63, 1.04, "cano")                 # esguichos
    _cx(m, 0.36, 0.7, 0.75, 0.64, 0.71, 0.82, "preto", False)                        # botão
    return m


def quadro_n(metade: int) -> Modelo:
    """Quadro verde de giz em 2 peças na parede N (metade 0 = a de oeste), moldura e calha."""
    m = Modelo()
    x0, x1 = (0.08, 1.0) if metade == 0 else (0.0, 0.92)
    _cx(m, x0, 0.0, 0.88, x1, 0.04, 2.02, "madeira_quadro", False)
    _cx(m, x0 + (0.03 if metade == 0 else 0), 0.04, 0.9, x1 - (0.03 if metade else 0), 0.045, 2.0, "verde_quadro", False)
    _cx(m, x0, 0.0, 0.84, x1, 0.09, 0.88, "madeira_quadro", False)                   # calha do giz
    # escrita de giz (traços claros, como as linhas do desenho)
    for i, (z, l0, l1) in enumerate(((1.8, 0.15, 0.45), (1.6, 0.15, 1.3), (1.25, 0.15, 1.15))):
        a, b = max(l0 - metade, x0 + 0.04), min(l1 - metade, x1 - 0.04)
        if b > a:
            _cx(m, a, 0.045, z, b, 0.05, z + 0.06, "branco", False)
    return m


# letreiro "CIEP 501": 3 peças lado a lado (u de 0 a 3), 2 m de altura, letras em relevo
LETRAS = {"C": ("###", "#..", "#..", "#..", "###"), "I": ("###", ".#.", ".#.", ".#.", "###"),
          "E": ("###", "#..", "##.", "#..", "###"), "P": ("###", "#.#", "###", "#..", "#.."),
          "5": ("###", "#..", "###", "..#", "###"), "0": ("###", "#.#", "#.#", "#.#", "###"),
          "1": (".#.", "##.", ".#.", ".#.", "###"), " ": ("...",) * 5}


def letreiro_n(parte: int) -> Modelo:
    from kit_ciep import LETREIRO_PARTES, LETREIRO_Z, NOME_ESCOLA
    z0, z1 = LETREIRO_Z
    m = Modelo()
    caixas = [(0.0, 0.0, z0, LETREIRO_PARTES, 0.06, z1, "letreiro_fundo")]
    borda = 0.05
    for a, b, c, d in ((0, z0, LETREIRO_PARTES, z0 + borda), (0, z1 - borda, LETREIRO_PARTES, z1),
                       (0, z0, borda / 2, z1), (LETREIRO_PARTES - borda / 2, z0, LETREIRO_PARTES, z1)):
        caixas.append((a, 0.06, b, c, 0.07, d, "letreiro_azul"))
    # nome da escola: letras de 3 x 5 quadradinhos, centradas
    texto = NOME_ESCOLA.upper()
    pu, pz = 0.085, 0.13                       # tamanho do quadradinho (tile, metro)
    largura = (len(texto) * 4 - 1) * pu
    u0, ztopo = (LETREIRO_PARTES - largura) / 2, z1 - 0.2
    for k, ch in enumerate(texto):
        for lin, fila in enumerate(LETRAS.get(ch, LETRAS[" "])):
            for col, q in enumerate(fila):
                if q == "#":
                    u = u0 + (k * 4 + col) * pu
                    z = ztopo - (lin + 1) * pz
                    caixas.append((u, 0.06, z, u + pu, 0.085, z + pz, "letreiro_azul"))
    # "ESCOLA ESTADUAL" e "DE TEMPO INTEGRAL": faixas de texto escuro
    for z, w in ((z0 + 0.62, 2.0), (z0 + 0.32, 2.2)):
        a = (LETREIRO_PARTES - w) / 2
        caixas.append((a, 0.06, z, a + w, 0.07, z + 0.14, "letreiro_texto"))
    for a, y0, b0, c, y1, d, cor in caixas:          # recorta na peça desta parte
        aa, cc = max(a, parte), min(c, parte + 1)
        if cc > aa:
            _cx(m, aa - parte, y0, b0, cc - parte, y1, d, cor, False)
    return m


def ciep() -> dict[str, Modelo]:
    out = {}
    o = "rsb_objetos_ciep_01"
    c, b = carteira_s(), bebedouro_s()
    for i, q in enumerate((0, 3, 2, 1)):            # S, L, N, O
        out[f"{o}_{i}"] = c.girado(q)
    out[f"{o}_4"], out[f"{o}_5"] = b, b.girado(3)
    for base, parede in ((6, 0), (11, 3)):          # parede N; parede O = girado(3)
        out[f"{o}_{base}"] = quadro_n(0).girado(parede)
        out[f"{o}_{base + 1}"] = quadro_n(1).girado(parede)
        for p in range(3):
            out[f"{o}_{base + 2 + p}"] = letreiro_n(p).girado(parede)
    return out


# ---- escadas maciças da favela (kit_favela.escadas): como as do jogo (fixtures_stairs_01), cada peça
# sobe 1/3 de andar em 4 degraus; a de oeste sobe para o oeste (pé a leste), a de norte para o norte.
# Maciças: cada degrau é um bloco desde o chão.
def escada_w(trecho: int, cor: str) -> Modelo:
    m = Modelo()
    for s in range(4):
        x0, x1 = 0.5 - 0.25 * (s + 1), 0.5 - 0.25 * s
        m.caixa(x0, x1, -0.5, 0.5, 0.0, (trecho * 4 + s + 1) * ANDAR / 12, cor)
    return m


def escadas_favela() -> dict[str, Modelo]:
    out = {}
    e = "rsb_escadas_favela_01"
    for base_w, base_n, cor in ((0, 8, "escada_cru"), (3, 11, "escada_vermelha")):
        for t in range(3):                       # 0 = pé, 1 = meio, 2 = topo
            w = escada_w(t, cor)
            out[f"{e}_{base_w + t}"] = w
            out[f"{e}_{base_n + t}"] = w.girado(1)       # sobe para o norte
    return out


# ---------------------------------------------------------------- portões (rsb_portoes_casa_01)
# Mesmo desenho do isométrico (kit_casa_laje.portao_social / portao_garagem), na parede N; a peça
# da parede O é o mesmo modelo girado. Fechado e aberto têm modelo: sem ele o Viewpoint não
# desenha o portão aberto (K84).
def _haste(m: Modelo, a, b, r, cor):
    """Barra reta entre dois pontos que diferem em um só eixo."""
    (x0, y0, z0), (x1, y1, z1) = a, b
    m.caixa(min(x0, x1) - r, max(x0, x1) + r, min(y0, y1) - r, max(y0, y1) + r, min(z0, z1), max(z0, z1) + (r if z0 == z1 else 0), cor)


def portao_social_n(estilo: str, aberto: bool) -> Modelo:
    m = Modelo()
    alt = 2.1
    ferro = "verde_portao" if estilo == "grade_verde" else "preto"
    # pontas do painel (coordenadas do isométrico, 0..1 a partir do canto noroeste)
    (x0, y0), (x1, y1) = ((0.04, 0.02), (0.04, 0.98)) if aberto else ((0.02, 0.02), (0.98, 0.02))
    x0, y0, x1, y1 = x0 - 0.5, y0 - 0.5, x1 - 0.5, y1 - 0.5
    dx, dy = x1 - x0, y1 - y0
    zb = 0.05
    if estilo == "chapa_branca":
        zb = alt * 0.7
        if abs(dx) > abs(dy):
            m.caixa(x0, x1, y0, y0 + 0.025, 0.05, zb, "chapa_branca", sem_baixo=False)
        else:
            m.caixa(x0, x0 + 0.025, y0, y1, 0.05, zb, "chapa_branca", sem_baixo=False)
    for k in range(10):
        t = 0.05 + k * 0.1
        x, y = x0 + dx * t, y0 + dy * t
        _haste(m, (x, y, zb), (x, y, alt), 0.012, ferro)
    for z in sorted({0.05, zb, alt * 0.5 if estilo != "chapa_branca" else zb, alt}):
        _haste(m, (x0, y0, z), (x1, y1, z), 0.014, ferro)
    _haste(m, (x0, y0, 0.0), (x0, y0, alt + 0.05), 0.025, ferro)
    _haste(m, (x1, y1, 0.0), (x1, y1, alt + 0.05), 0.025, ferro)
    return m


def portao_garagem_n(cor: str, pos: int, aberto: bool) -> Modelo:
    """Portão de correr de chapa, 3 tiles; aberto: só o trilho e a guia (a chapa correu)."""
    m = Modelo()
    alt = 2.2
    if not aberto:
        m.caixa(-0.5, 0.5, -0.5, -0.465, 0.03, alt, cor, sem_baixo=False)
        if pos == 1:
            m.caixa(-0.04, 0.04, -0.465, -0.445, 1.0, 1.08, "perfil")
    m.caixa(-0.5, 0.5, -0.51, -0.45, 0.0, 0.03, "perfil")
    m.caixa(-0.5, 0.5, -0.51, -0.44, alt, alt + 0.05, "perfil")
    if pos in (0, 2):
        x = -0.5 if pos == 0 else 0.46
        m.caixa(x, x + 0.04, -0.52, -0.43, 0.0, alt + 0.05, "perfil")
    return m


def portoes() -> dict[str, Modelo]:
    """Numeração de kit_casa_laje.portoes: blocos de 4 (fechado O, fechado N, aberto O, aberto N)
    para os sociais; garagem a partir de 16 e 32: fechado 0-5, aberto 8-13 (O 0-2, N 3-5)."""
    out, nome = {}, "rsb_portoes_casa_01"
    for b, estilo in ((0, "grade_preta"), (4, "chapa_branca"), (8, "grade_verde")):
        for k, (aberto, lado) in enumerate(((False, "O"), (False, "N"), (True, "O"), (True, "N"))):
            mod = portao_social_n(estilo, aberto)
            out[f"{nome}_{b + k}"] = mod if lado == "N" else mod.girado(3)
    for b, cor in ((16, "chapa_branca"), (32, "chapa_marrom")):
        for aberto, off in ((False, 0), (True, 8)):
            for lado, l0 in (("O", 0), ("N", 3)):
                for pos in range(3):
                    mod = portao_garagem_n(cor, pos, aberto)
                    out[f"{nome}_{b + off + l0 + pos}"] = mod if lado == "N" else mod.girado(3)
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
    out.update(ciep())
    out.update(escadas_favela())
    out.update(portoes())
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
