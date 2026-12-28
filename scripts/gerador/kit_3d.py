"""Modelos 3D do Viewpoint para objetos do Kit Brasil (D-07; usuário, 04/12/2026: "se fizer tiles,
devem existir também o modelo 3D para eles").

Formas simples (caixas e cilindros), na mesma convenção dos marcos (scripts/blender/marco_pecas.py):
X para leste, Y para o sul, Z para cima, 1.0 = 1 tile, origem no centro do tile, no chão do andar;
um andar tem sqrt(6) tiles de altura. Cor por uma paleta pequena (rsb_kit.png), um pixel por cor.

Peças (as mesmas do isométrico, com a função do jogo já na folha `kits/tiles/*.json`):
- rsb_objetos_casa_01_0..3: tanque de lavar roupa de granilite (frente S, L, N, O), com a coluna, a
  cuba, a borda, o esfregador de estrias e a torneira; encostado na parede de trás;
- rsb_objetos_laje_01_0 / _1: caixa d'água azul de 1000 L e 500 L (cilindro com tampa);
- rsb_rua_01 e rsb_rua_praia_01: mobiliário urbano e de praia (kit_rua.py), repartido por quadrado.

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
N_CORES_BASE = len(PALETA)               # cores novas só depois daqui: os .obj antigos ficam iguais byte a byte
# mobiliário urbano e de praia (kit_rua.py, 28/12/2026)
PALETA.update({"rua_azul": (48, 92, 158), "rua_laranja": (208, 104, 44), "rua_creme": (222, 216, 198),
               "banca_verde": (62, 104, 84), "banca_letreiro": (150, 52, 42), "banca_teto": (174, 176, 170),
               "ponto_azul": (40, 74, 122), "aco": (150, 153, 156), "sape": (186, 156, 104),
               "sape_escuro": (166, 136, 88), "gs_azul": (46, 96, 156), "gs_vermelho": (186, 60, 50),
               "gs_amarelo": (218, 180, 86), "gs_verde": (60, 126, 86), "quiosque_faixa": (58, 122, 138)})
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
        usadas = max([N_CORES_BASE] + [CORES.index(cor) + 1 for _ids, cor in self.f])
        lin += [f"vt {u:.4f} {v:.4f}" for u, v in (_uv(c) for c in CORES[:usadas])]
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


# ---------------------------------------------------------------- mobiliário urbano e de praia (kit_rua.py)
# Mesmas medidas do isométrico. Cada conjunto é montado inteiro (x, y em quadrados a partir do canto
# noroeste, z em metros, frente para o sul), girado como lá e cortado na borda de cada quadrado: cada
# peça leva só o pedaço que fica em cima dela, então remover uma peça tira só o pedaço dela.
def _cortar(pol, n, d):
    """Parte do polígono convexo com n . p <= d (Sutherland-Hodgman)."""
    out = []
    for a, b in zip(pol, pol[1:] + pol[:1]):
        da, db = sum(n[k] * a[k] for k in range(3)) - d, sum(n[k] * b[k] for k in range(3)) - d
        if da <= 1e-9:
            out.append(a)
        if (da < -1e-9 and db > 1e-9) or (da > 1e-9 and db < -1e-9):
            t = da / (da - db)
            out.append(tuple(a[k] + t * (b[k] - a[k]) for k in range(3)))
    return out


def _limpo(pol):
    """Sem pontos repetidos; vazio se não tem área."""
    out = []
    for q in pol:
        if not out or max(abs(q[k] - out[-1][k]) for k in range(3)) > 1e-6:
            out.append(q)
    if len(out) > 1 and max(abs(out[0][k] - out[-1][k]) for k in range(3)) <= 1e-6:
        out.pop()
    if len(out) < 3:
        return []
    for i in range(1, len(out) - 1):       # o 1º trio tem de ter área: dele sai a normal
        u = [out[i][k] - out[0][k] for k in range(3)]
        w = [out[i + 1][k] - out[0][k] for k in range(3)]
        if abs(u[1] * w[2] - u[2] * w[1]) + abs(u[2] * w[0] - u[0] * w[2]) + abs(u[0] * w[1] - u[1] * w[0]) > 1e-7:
            return [out[0]] + out[i:] + out[1:i]
    return []


class Solido:
    """Conjunto de w x d quadrados; polígonos em (x, y em quadrados, z em metros)."""
    def __init__(self, w=1, d=1):
        self.w, self.d, self.f = w, d, []

    def pol(self, pts, cor):
        self.f.append(([tuple(map(float, q)) for q in pts], cor))

    def caixa(self, x0, y0, z0, x1, y1, z1, cor):
        for pts in ([(x0, y0, z1), (x0, y1, z1), (x1, y1, z1), (x1, y0, z1)],
                    [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)],
                    [(x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)],
                    [(x1, y0, z0), (x0, y0, z0), (x0, y0, z1), (x1, y0, z1)],
                    [(x1, y1, z0), (x1, y0, z0), (x1, y0, z1), (x1, y1, z1)],
                    [(x0, y0, z0), (x0, y1, z0), (x0, y1, z1), (x0, y0, z1)]):
            self.pol(pts, cor)

    def tubo(self, a, b, r, cor, n=8):
        """Barra redonda entre dois pontos (r em quadrados; no z, em metros quase igual)."""
        d = [b[k] - a[k] for k in range(3)]
        t = math.sqrt(sum(k * k for k in d)) or 1
        d = [k / t for k in d]
        ref = (0, 0, 1) if abs(d[2]) < 0.9 else (1, 0, 0)
        e1 = (d[1] * ref[2] - d[2] * ref[1], d[2] * ref[0] - d[0] * ref[2], d[0] * ref[1] - d[1] * ref[0])
        t = math.sqrt(sum(k * k for k in e1))
        e1 = [k / t for k in e1]
        e2 = (d[1] * e1[2] - d[2] * e1[1], d[2] * e1[0] - d[0] * e1[2], d[0] * e1[1] - d[1] * e1[0])
        aros = [[tuple(p[k] + r * (math.cos(2 * math.pi * i / n) * e1[k] + math.sin(2 * math.pi * i / n) * e2[k])
                       for k in range(3)) for i in range(n)] for p in (a, b)]
        for i in range(n):
            j = (i + 1) % n
            self.pol([aros[0][i], aros[0][j], aros[1][j], aros[1][i]], cor)
        self.pol(aros[0][::-1], cor)
        self.pol(aros[1], cor)

    def cone(self, cx, cy, r0, z0, r1, z1, cor, n=24):
        """Lateral de cone/cilindro; `cor` pode ser função do gomo."""
        for i in range(n):
            a, b = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
            pts = [(cx + r0 * math.cos(a), cy + r0 * math.sin(a), z0), (cx + r0 * math.cos(b), cy + r0 * math.sin(b), z0),
                   (cx + r1 * math.cos(b), cy + r1 * math.sin(b), z1), (cx + r1 * math.cos(a), cy + r1 * math.sin(a), z1)]
            self.pol(pts, cor(i) if callable(cor) else cor)

    def bola(self, cx, cy, cz, rx, ry, rz, cor, n=14, m=8, plano=None):
        """Elipsoide; `plano` = ((nx, ny, nz), d) no espaço da esfera unitária: fica n . u <= d."""
        for i in range(n):
            for j in range(m):
                a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
                b0, b1 = math.pi * j / m, math.pi * (j + 1) / m
                u = [(math.sin(b) * math.cos(a), math.sin(b) * math.sin(a), math.cos(b))
                     for a, b in ((a0, b0), (a1, b0), (a1, b1), (a0, b1))]
                if plano:
                    u = _cortar(u, *plano)
                if len(u) >= 3:
                    self.pol([(cx + rx * q[0], cy + ry * q[1], cz + rz * q[2]) for q in u], cor)

    def quadros(self, x0, z0, x1, z1, y, cor):
        """Retângulo na frente (sul), no plano y."""
        self.pol([(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)], cor)

    def texto(self, txt, x0, x1, z0, z1, y, cor):
        """Letras de 3 x 5 quadradinhos no plano y, virado para o sul, uma faixa por trecho cheio."""
        pu = (x1 - x0) / (len(txt) * 4 - 1)
        pz = (z1 - z0) / 5
        for k, ch in enumerate(txt):
            for lin, fila in enumerate(LETRAS_RUA[ch]):
                col = 0
                while col < 3:
                    fim = col
                    while fim < 3 and fila[fim] == "#":
                        fim += 1
                    if fim > col:
                        a = x0 + (k * 4 + col) * pu
                        self.quadros(a, z1 - (lin + 1) * pz, a + (fim - col) * pu, z1 - lin * pz, y, cor)
                    col = max(fim, col + 1)

    def partes(self, lado: str) -> dict[tuple[int, int], Modelo]:
        """Gira (como kit_rua.Conjunto.virar) e corta por quadrado."""
        W, D = self.w, self.d
        gira = {"S": lambda x, y: (x, y), "L": lambda x, y: (y, W - x), "N": lambda x, y: (W - x, D - y),
                "O": lambda x, y: (D - y, x)}[lado]
        w, d = (D, W) if lado in ("L", "O") else (W, D)
        out = {}
        for pol, cor in self.f:
            pol = [(*gira(x, y), _m(z)) for x, y, z in pol]
            for i in range(max(0, math.floor(min(q[0] for q in pol))), min(w - 1, math.floor(max(q[0] for q in pol))) + 1):
                for j in range(max(0, math.floor(min(q[1] for q in pol))), min(d - 1, math.floor(max(q[1] for q in pol))) + 1):
                    q = pol
                    # borda de fora do conjunto não corta (beiral que passa um tico do quadrado)
                    for n, dd, corta in (((-1, 0, 0), -i, i > 0), ((1, 0, 0), i + 1, i < w - 1),
                                         ((0, -1, 0), -j, j > 0), ((0, 1, 0), j + 1, j < d - 1)):
                        if corta and q:
                            q = _cortar(q, n, dd)
                    q = _limpo(q)
                    if q:
                        out.setdefault((i, j), Modelo()).quad([(x - i - 0.5, y - j - 0.5, z) for x, y, z in q], cor)
        return out


FOLHAS_RUA = RAIZ / "kits" / "tiles"      # de onde vem a numeração das peças
LETRAS_RUA = {"A": ("###", "#.#", "###", "#.#", "#.#"), "B": ("##.", "#.#", "##.", "#.#", "##."),
              "C": ("###", "#..", "#..", "#..", "###"), "D": ("##.", "#.#", "#.#", "#.#", "##."),
              "E": ("###", "#..", "##.", "#..", "###"), "I": ("###", ".#.", ".#.", ".#.", "###"),
              "J": ("..#", "..#", "..#", "#.#", "###"), "L": ("#..", "#..", "#..", "#..", "###"),
              "N": ("##.", "#.#", "#.#", "#.#", "#.#"), "O": ("###", "#.#", "#.#", "#.#", "###"),
              "P": ("###", "#.#", "###", "#..", "#.."), "R": ("##.", "#.#", "##.", "#.#", "#.#"),
              "S": ("###", "#..", "###", "..#", "###"), "T": ("###", ".#.", ".#.", ".#.", ".#."),
              "U": ("#.#", "#.#", "#.#", "#.#", "###"), " ": ("...",) * 5}


def orelhao_3d(cor: str) -> Solido:
    m = Solido()
    m.caixa(0.39, 0.0, 0.0, 0.61, 0.20, 0.05, "cimento")
    m.tubo((0.5, 0.075, 0.0), (0.5, 0.075, 1.72), 0.038, "aco")
    for z in (1.42, 1.64):
        m.caixa(0.45, 0.06, z, 0.55, 0.14, z + 0.05, "metal")
    boca = ((0.0, 0.955, -0.30), 0.10)
    m.bola(0.5, 0.49, 1.62, 0.39, 0.38, 0.57, cor, 20, 14, boca)
    m.bola(0.5, 0.49, 1.62, 0.372, 0.363, 0.544, "rua_creme", 20, 14, boca)
    y = 0.42
    m.caixa(0.34, 0.26, 1.24, 0.66, y, 1.76, "metal")
    m.quadros(0.46, 1.63, 0.63, 1.71, y + 0.006, "preto")
    m.quadros(0.46, 1.27, 0.63, 1.34, y + 0.006, "ferro")
    for a in range(3):
        for b in range(4):
            m.quadros(0.47 + a * 0.055, 1.38 + b * 0.058, 0.508 + a * 0.055, 1.418 + b * 0.058, y + 0.008, "branco")
    m.tubo((0.395, y + 0.04, 1.36), (0.395, y + 0.04, 1.68), 0.024, "preto", 6)
    for z in (1.35, 1.69):
        m.tubo((0.395, y, z), (0.395, y + 0.065, z), 0.036, "preto", 6)
    cabo = [(0.395, y + 0.04, 1.33), (0.40, y + 0.05, 1.17), (0.46, y + 0.05, 1.11), (0.53, y + 0.02, 1.22)]
    for a, b in zip(cabo, cabo[1:]):
        m.tubo(a, b, 0.010, "ferro", 4)
    return m


def papeleira_3d() -> Solido:
    m, lar = Solido(), "rua_laranja"
    m.tubo((0.5, 0.30, 0.0), (0.5, 0.30, 1.28), 0.026, "ferro")
    z0, z1 = 0.40, 1.05
    b0 = [(0.3026, 0.335), (0.6974, 0.335), (0.6974, 0.5954), (0.3026, 0.5954)]
    b1 = [(0.265, 0.335), (0.735, 0.335), (0.735, 0.645), (0.265, 0.645)]
    for i in range(4):
        j = (i + 1) % 4
        m.pol([(*b0[i], z0), (*b0[j], z0), (*b1[j], z1), (*b1[i], z1)], lar)
    m.pol([(*q, z0) for q in b0], lar)
    m.caixa(0.255, 0.335, z1, 0.745, 0.655, z1 + 0.035, lar)
    zc, n = z1 + 0.035, 6
    arco = [(0.34 + 0.27 * math.sin(math.pi / 2 * i / n), zc + 0.23 * math.cos(math.pi / 2 * i / n)) for i in range(n + 1)]
    for (ya, za), (yb, zb) in zip(arco, arco[1:]):
        if zb >= zc + 0.10:
            m.pol([(0.27, ya, za), (0.73, ya, za), (0.73, yb, zb), (0.27, yb, zb)], lar)
    for x in (0.27, 0.73):
        m.pol([(x, 0.34, zc)] + [(x, a, b) for a, b in arco], lar)
    m.quadros(0.27, zc, 0.73, zc + 0.23, 0.34, lar)
    m.caixa(0.285, 0.36, zc, 0.715, 0.57, zc + 0.115, "preto")
    for z in (0.62, 0.90):
        m.caixa(0.44, 0.27, z, 0.56, 0.336, z + 0.04, "ferro")
    m.caixa(0.43, 0.61, 0.64, 0.57, 0.638, 0.85, "branco")
    m.quadros(0.47, 0.67, 0.53, 0.73, 0.641, "ferro")
    m.quadros(0.49, 0.75, 0.51, 0.81, 0.641, "ferro")
    return m


def ponto_onibus_3d(fundo: float) -> Solido:
    """Sem a placa de vidro (o pacote só tem cor opaca, K80): ficam as travessas e duas faixas de segurança."""
    d = 1 if fundo >= 0 else 2
    dy = float(d - 1)
    m = Solido(3, d)
    b, f1, zt = dy + fundo, dy + 0.93, 2.36
    for x in (0.10, 1.5, 2.90):
        m.tubo((x, b + 0.02, 0.0), (x, b + 0.02, zt), 0.030, "aco")
        m.caixa(x - 0.03, b, zt - 0.09, x + 0.03, f1 - 0.03, zt, "metal")
        m.caixa(x - 0.07, b - 0.03, 0.0, x + 0.07, b + 0.08, 0.03, "metal")
    m.caixa(0.02, b - 0.02, zt, 2.98, f1 - 0.02, zt + 0.06, "aluminio_claro")
    m.caixa(0.0, f1 - 0.02, zt - 0.03, 3.0, f1 + 0.03, zt + 0.115, "ponto_azul")
    m.texto("PONTO DE ONIBUS", 0.80, 2.20, zt - 0.005, zt + 0.09, f1 + 0.034, "branco")
    for x in (0.35, 1.05, 1.75):
        m.caixa(x, dy + 0.24, 0.0, x + 0.05, dy + 0.56, 0.42, "metal")
    for k in range(4):
        y = dy + 0.20 + k * 0.105
        m.caixa(0.22, y, 0.42, 1.92, y + 0.085, 0.465, "madeira_quadro")
    m.caixa(2.02, b + 0.015, 0.85, 2.64, b + 0.045, 1.85, "letreiro_fundo")
    m.quadros(2.06, 1.67, 2.60, 1.80, b + 0.049, "ponto_azul")
    for k, cor in enumerate(("fio_vermelho", "fio_verde", "gs_amarelo", "gs_azul", "terracota")):
        z = 1.52 - k * 0.144
        m.quadros(2.07, z, 2.17, z + 0.08, b + 0.049, cor)
        m.quadros(2.22, z + 0.02, 2.56, z + 0.05, b + 0.049, "letreiro_texto")
    for x0, x1 in ((0.14, 1.46), (1.54, 2.86)):
        for z in (0.28, 2.10):
            m.tubo((x0, b + 0.01, z), (x1, b + 0.01, z), 0.014, "aco", 6)
        for z in (1.02, 1.12):
            m.caixa(x0, b + 0.005, z, x1, b + 0.013, z + 0.03, "vidro")
    return m


CAPAS_3D = ("banca_letreiro", "gs_azul", "gs_amarelo", "banca_verde", "rua_creme", "terracota", "azul_escuro",
            "quiosque_faixa", "cimento", "madeira_clara")


def banca_3d() -> Solido:
    m, vd = Solido(3, 2), "banca_verde"
    x0, x1, y0, y1, zt = 0.06, 2.94, 0.06, 1.42, 2.34
    m.caixa(x0, y0, 0.0, x1, y1 - 0.10, zt, vd)
    for k in range(4):                                                     # rodapé e faixa clara em volta
        a, b, c, d = ((x0 - .004, y0 - .004, x1 + .004, y0), (x0 - .004, y0 - .004, x0, y1 - .1),
                      (x1, y0 - .004, x1 + .004, y1 - .1), (x0, y0 - .004, x1, y0))[k]
        m.caixa(a, b, 0.0, c, d, 0.16, "cimento_escuro")
        m.caixa(a, b, zt - 0.26, c, d, zt - 0.20, "rua_creme")
    m.quadros(x0 + 0.02, 0.16, x1 - 0.02, zt - 0.02, y1 - 0.095, "madeira_sombra")
    for z in range(7):                                                      # venezianas do fundo
        m.caixa(0.88, y0 - 0.012, 1.45 + z * 0.0714, 2.12, y0, 1.48 + z * 0.0714, "preto")
    ym = (y0 + y1 - 0.10) / 2                                               # cartaz nas laterais
    for x, s in ((x0, -1), (x1, 1)):
        for e, a, b, c, d, cor in ((0.006, 0.0, 1.0, 0.0, 1.0, "rua_creme"), (0.010, 0.12, 0.88, 0.78, 0.90, "banca_letreiro"),
                                   (0.010, 0.25, 0.75, 0.25, 0.65, "quiosque_faixa"), (0.010, 0.2, 0.8, 0.08, 0.14, "letreiro_texto")):
            ya, yb, za, zb = ym + (a - 0.5) * 0.72, ym + (b - 0.5) * 0.72, 0.75 + c * 1.05, 0.75 + d * 1.05
            m.pol([(x + s * e, ya, za), (x + s * e, yb, za), (x + s * e, yb, zb), (x + s * e, ya, zb)], cor)
    # estantes: capas de revista em 4 fileiras
    for a, b, sd in ((x0, 1.04, 1), (1.96, x1, 4)):
        m.caixa(a, y1 - 0.10, 0.34, b, y1, 1.86, vd)
        m.caixa(a, y1 - 0.10, 0.0, b, y1 + 0.02, 0.34, vd)
        n = 4
        lw = (b - a) / n
        for lin in range(4):
            z = 0.36 + lin * 0.375
            m.caixa(a, y1, z, b, y1 + 0.02, z + 0.03, "aco")
            for k in range(n):
                c1 = CAPAS_3D[(k * 3 + lin * 7 + sd) % 10]
                c2 = CAPAS_3D[(k * 3 + lin * 7 + sd + 4) % 10]
                xa = a + k * lw + 0.012
                xb = a + (k + 1) * lw - 0.012
                m.quadros(xa, z + 0.03, xb, z + 0.345, y1 + 0.006, c1)
                m.quadros(xa + lw * 0.24, z + 0.07, xb - lw * 0.24, z + 0.22, y1 + 0.010, c2)
                m.quadros(xa + 0.02, z + 0.27, xb - 0.02, z + 0.31, y1 + 0.010, "branco")
    # balcão com jornais, revistas penduradas, letreiro, teto
    m.caixa(1.04, y1 - 0.10, 0.0, 1.96, y1 + 0.10, 0.96, vd)
    m.caixa(1.02, y1 - 0.12, 0.96, 1.98, y1 + 0.13, 1.0, "letreiro_fundo")
    for x in (1.10, 1.40, 1.68):
        m.caixa(x, y1 - 0.06, 1.0, x + 0.22, y1 + 0.09, 1.05, "rua_creme")
        m.caixa(x + 0.03, y1 - 0.03, 1.05, x + 0.13, y1 + 0.04, 1.06, "letreiro_texto")
    for k in range(4):
        xa = 1.08 + k * 0.21
        m.quadros(xa + 0.01, 1.60, xa + 0.20, 1.88, y1 - 0.05, CAPAS_3D[(k * 3 + 2) % 10])
        m.quadros(xa + 0.03, 1.80, xa + 0.18, 1.84, y1 - 0.046, "branco")
    m.caixa(x0, y1 - 0.10, 1.90, x1, y1 + 0.03, zt, vd)
    m.caixa(x0 + 0.02, y1 + 0.03, 1.98, x1 - 0.02, y1 + 0.05, 2.28, "banca_letreiro")
    m.texto("BANCA DE JORNAL", 0.45, 2.55, 2.04, 2.22, y1 + 0.054, "rua_creme")
    m.caixa(0.0, 0.0, zt, 3.0, y1 + 0.16, zt + 0.09, "banca_teto")
    for k in range(1, 12):
        m.caixa(k * 0.25, 0.0, zt + 0.09, k * 0.25 + 0.015, y1 + 0.16, zt + 0.098, "cimento_escuro")
    m.caixa(0.30, 0.30, zt + 0.09, 0.72, 0.62, zt + 0.21, "aco")
    return m


def guarda_sol_3d(c1: str, c2: str) -> Solido:
    m = Solido(2, 2)
    c, R, za, zb = 0.965, 0.93, 2.22, 1.84
    m.tubo((c, c, 0.0), (c, c, za + 0.05), 0.020, "cano")
    m.tubo((c, c, 0.86), (c, c, 0.95), 0.032, "metal")
    perfil = [(r * R, za - (za - zb) * r ** 1.55) for r in (0.0, 0.35, 0.7, 1.0)]
    for i in range(8):
        a, b = (i - 0.5) * math.pi / 4, (i + 0.5) * math.pi / 4
        cor = c1 if i % 2 == 0 else c2
        def p(r, z, ang):
            return (c + r * math.cos(ang), c + r * math.sin(ang), z)
        for (r0, z0), (r1, z1) in zip(perfil, perfil[1:]):
            m.pol([p(r0, z0, a), p(r1, z1, a), p(r1, z1, b), p(r0, z0, b)], cor)
        m.pol([p(R, zb, a), p(R, zb, b), p(R, zb - 0.09, b), p(R, zb - 0.09, a)], cor)
    return m


def quiosque_3d() -> Solido:
    m = Solido(3, 3)
    a, b = 0.50, 2.50
    m.caixa(a, a, 0.0, b, b, 1.0, "letreiro_fundo")
    m.caixa(a - 0.004, a - 0.004, 0.0, b + 0.004, b + 0.004, 0.10, "cimento_escuro")
    m.caixa(a - 0.004, a - 0.004, 0.72, b + 0.004, b + 0.004, 0.84, "quiosque_faixa")
    m.caixa(a - 0.10, a - 0.10, 1.0, b + 0.10, b + 0.10, 1.055, "madeira_quadro")
    m.caixa(1.0, 1.0, 1.0, 2.0, 2.0, 2.3, "rua_creme")
    cores = ("folha", "terracota", "gs_amarelo", "gs_vermelho", "vidro")
    for z in (1.25, 1.62):                                                  # garrafas nas quatro faces do miolo
        m.caixa(0.95, 0.95, z - 0.035, 2.05, 2.05, z, "madeira")
        for k in range(9):
            t = 1.06 + k * 0.105
            for x, y in ((t, 2.0), (2.0, t), (t, 0.965), (0.965, t)):
                m.caixa(x, y, z, x + 0.035, y + 0.035, z + 0.22, cores[(k * 2 + int(z * 10)) % 5])
    for x in (a + 0.02, b - 0.02):
        for y in (a + 0.02, b - 0.02):
            m.tubo((x, y, 1.0), (x, y, 2.10), 0.042, "madeira")
    m.caixa(1.12, b - 0.34, 1.055, 1.84, b - 0.02, 1.09, "aco")                 # estufa de salgados
    m.caixa(1.12, b - 0.34, 1.33, 1.84, b - 0.02, 1.36, "aco")
    for x in (1.13, 1.83):
        for y in (b - 0.33, b - 0.03):
            m.tubo((x, y, 1.09), (x, y, 1.33), 0.010, "aco", 4)
    for k in range(6):
        for j in range(2):
            m.bola(1.20 + k * 0.113, b - 0.25 + j * 0.13, 1.125, 0.042, 0.042, 0.042, "madeira_clara", 6, 4)
    m.caixa(2.12, b - 0.24, 1.055, 2.24, b - 0.12, 1.17, "fio_vermelho")
    for x, y in ((b - 0.12, 0.86), (b - 0.14, 1.12), (b - 0.10, 1.36), (b - 0.27, 0.99), (b - 0.26, 1.25), (b - 0.15, 2.04)):
        m.bola(x, y, 1.165, 0.098, 0.098, 0.115, "folha", 8, 6)
        m.caixa(x - 0.03, y - 0.03, 1.27, x + 0.03, y + 0.03, 1.284, "rua_creme")
    for zb, zt, r0, r1 in ((2.02, 2.52, 1.50, 1.02), (2.40, 2.88, 1.12, 0.58), (2.76, 3.20, 0.70, 0.0)):
        m.cone(1.5, 1.5, r0, zb, r1, zt, lambda i, z=zb: "sape" if (i * 7 + int(z * 50)) % 5 else "sape_escuro", 48)
        m.cone(1.5, 1.5, r0, zb - 0.07, r0, zb, "sape_escuro", 36)
    return m


def mesa_plastico_3d() -> Solido:
    """Mesa de plástico branca do botequim (medidas de kit_botequim.mesa), usada na calçada dos bares."""
    m = Solido(1, 1)
    for x in (0.2, 0.8):
        for y in (0.2, 0.8):
            m.tubo((x + (x - 0.5) * 0.12, y + (y - 0.5) * 0.12, 0.0), (x, y, 0.7), 0.026, "branco")
    m.caixa(0.12, 0.12, 0.66, 0.88, 0.88, 0.74, "branco")
    return m


def rua() -> dict[str, Modelo]:
    """Peças de rsb_rua_01 e rsb_rua_praia_01, na numeração gravada pelo kit_rua.py (`conjuntos` no .json)."""
    import json
    fazer = {"orelhao_azul": lambda l: orelhao_3d("rua_azul"), "orelhao_laranja": lambda l: orelhao_3d("rua_laranja"),
             "papeleira": lambda l: papeleira_3d(), "ponto_onibus": lambda l: ponto_onibus_3d(0.05 if l in "SL" else -0.05),
             "banca_jornal": lambda l: banca_3d(), "quiosque_sape": lambda l: quiosque_3d(),
             "guarda_sol_azul": lambda l: guarda_sol_3d("gs_azul", "rua_creme"),
             "guarda_sol_vermelho": lambda l: guarda_sol_3d("gs_vermelho", "gs_amarelo"),
             "guarda_sol_verde": lambda l: guarda_sol_3d("gs_verde", "rua_creme"),
             "guarda_sol_laranja": lambda l: guarda_sol_3d("rua_laranja", "rua_creme")}
    out = {}
    for folha in ("rsb_rua_01", "rsb_rua_praia_01"):
        js = FOLHAS_RUA / f"{folha}.json"
        if not js.exists():
            continue
        for c in json.loads(js.read_text(encoding="utf-8"))["conjuntos"]:
            partes = fazer[c["nome"]](c["lado"]).partes(c["lado"])
            for q, n in c["pecas"].items():
                out[f"{folha}_{n}"] = partes[tuple(int(v) for v in q.split(","))]
    if out:
        out["rsb_botequim_01_23"] = mesa_plastico_3d().partes("S")[(0, 0)]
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
    out.update(rua())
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
