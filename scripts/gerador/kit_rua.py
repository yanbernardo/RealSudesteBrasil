"""Kit Brasil, mobiliário urbano e de praia (PLANO, seção 6.1; ideia do usuário, 07/11/2026).

O que o jogo já tem e NÃO foi refeito (conferido em newtiledefinitions.tiles, 28/12/2026): cadeira de
praia de lona (`furniture_seating_outdoor_01` 24-31), cadeira branca de plástico (16-19), bancos de
praça (0-15), lixeira pública de chão (`trashcontainers_01_21`), postes. O jogo não tem orelhão
(só o telefone americano de poste duplo), banca, abrigo de ônibus, papeleira de poste, guarda-sol
nem quiosque: são estas as peças novas.

Folhas em `kits/tiles/`:
- `rsb_rua_01` (objeto): orelhão azul e laranja (4 lados), papeleira laranja em poste próprio
  (4 lados), ponto de ônibus com cobertura, vidro atrás e banco (3 quadrados de frente; os virados
  para N e O têm mais uma fileira, só com o vidro na borda), banca de jornal (3 x 2 quadrados).
- `rsb_rua_praia_01` (objeto): guarda-sol em 4 cores (2 x 2 quadrados, haste num só), quiosque de
  sapê (3 x 3 quadrados).

Cada peça grande é desenhada inteira (`Conjunto`) e repartida pelos quadrados do chão: cada quadrado
leva os pontos que ficam em cima dele, então a ordem de desenho do jogo monta tudo de novo e um
personagem atrás da banca some atrás dela. O contorno escuro do estilo do jogo só entra na silhueta do
conjunto, nunca na emenda. Luz `LUZ_OBJETO` e sombra 0,16 (K92). As propriedades vêm da peça
equivalente do jogo (`props_*`), sem as de levar embora nas peças de mais de um quadrado (levar um
pedaço deixaria o resto no ar).

Além da folha, grava `<folha>_DEPTH.png` (profundidade por ponto, no formato dos
`media/depthmaps/DEPTH_<folha>.png` do jogo: 255 - 63,75 (x + y) - 127,5 z/andar), para o jogo saber
quem fica na frente dentro do quadrado (ex.: a pessoa embaixo do guarda-sol). Opcional: só vale
se for copiada para o mod.

Uso: python -X utf8 kit_rua.py <pasta Tiles/2x> <newtiledefinitions.tiles> <pasta de saída> [só esta parte]
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parent))
import estilo_pz  # noqa: E402
import kit_botequim as kb  # noqa: E402
import kit_laje as kl  # noqa: E402
import kit_tiles  # noqa: E402
import texturas_favela as tf  # noqa: E402
from kit_casa_laje import LUZ_OBJETO  # noqa: E402

PX_M = tf.PX_M
SOMBRA = 0.16
LADOS = ("S", "L", "N", "O")
FACING = {"S": "S", "L": "E", "N": "N", "O": "W"}
COSTAS = {"S": "N", "L": "W", "N": "S", "O": "E"}        # orient do BuildingEd = costas da peça

# cores (tinta gasta, menos saturada: o filtro de estilo ainda tira 15%)
ACO = np.array([150, 153, 156.0])
ACO_ESC = np.array([92, 95, 99.0])
LARANJA = np.array([214, 104, 38.0])
AZUL_TEL = np.array([48, 92, 158.0])
VERDE_BANCA = np.array([62, 104, 84.0])
CREME = np.array([222, 216, 198.0])
AZUL_PONTO = np.array([40, 74, 122.0])
VIDRO = np.array([168, 196, 200.0])


def _s(a, b, x):
    return tf.sstep(a, b, x)


def _gasto(cor, seed, forca=0.10):
    """Cor chapada com variação larga e suave (tinta de rua), como as peças do jogo."""
    cor = np.array(cor, float)

    def f(u, v, face):
        u, v = np.asarray(u, float), np.asarray(v, float)
        n = tf.fbm((u / 4) % 1, (v / 4) % 1, 10, 10, 4, seed)
        barro = np.clip(1 - v / 0.25, 0, 1) if face != "topo" else 0.0       # pé mais sujo
        return cor * (1 - forca / 2 + forca * n - 0.12 * barro * n)[..., None]
    return f


class Conjunto(kl.Cena):
    """Cena de W x D quadrados (x para leste, y para o sul, z em metros), repartida por quadrado."""
    FOLGA = 0.010                         # cada quadrado avança um tico no vizinho (sem fresta na emenda)

    def __init__(self, w=1, d=1):
        super().__init__()
        self.w, self.d = w, d
        self.vidro = None

    def painel_vidro(self) -> "Conjunto":
        if self.vidro is None:
            self.vidro = Conjunto(self.w, self.d)
        return self.vidro

    def virar(self, lado: str) -> "Conjunto":
        """Desenho feito com a frente para o sul; gira o conjunto inteiro (sem espelhar)."""
        W, D = self.w, self.d
        for c in [self] + ([self.vidro] if self.vidro else []):
            for k in range(len(c.p)):
                p, n = c.p[k].copy(), np.array(c.n[k], float).copy()
                x, y, nx, ny = p[:, 0].copy(), p[:, 1].copy(), n[:, 0].copy(), n[:, 1].copy()
                if lado == "L":
                    p[:, 0], p[:, 1], n[:, 0], n[:, 1] = y, W - x, ny, -nx
                elif lado == "N":
                    p[:, 0], p[:, 1], n[:, 0], n[:, 1] = W - x, D - y, -nx, -ny
                elif lado == "O":
                    p[:, 0], p[:, 1], n[:, 0], n[:, 1] = D - y, x, -ny, nx
                c.p[k], c.n[k] = p, n
            if lado in ("L", "O"):
                c.w, c.d = D, W
        return self

    # -- desenho
    def _pontos(self):
        if not self.p:
            z = np.zeros((0, 3))
            return z, z
        P, C, N, B = (np.concatenate(v) for v in (self.p, self.c, self.n, self.b))
        Nn = N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-6)
        dif = np.clip(Nn @ LUZ_OBJETO, 0, 1)
        H = (LUZ_OBJETO + kl.OLHO) / np.linalg.norm(LUZ_OBJETO + kl.OLHO)
        esp = np.clip(Nn @ H, 0, 1) ** 40 * B
        ao = 1 - 0.28 * np.exp(-P[:, 2] / 0.12) * (Nn[:, 2] < 0.7)
        return P, np.clip(C * (0.5 + 0.62 * dif)[:, None] * ao[:, None] + 255 * esp[:, None], 0, 255)

    def _camada(self, P, cor, i, j, lados, f=None):
        """Pontos em cima do quadrado (i, j), já em pixels finos: cor + alfa e profundidade (-1 = vazio)."""
        s = self.SS
        W, H = 128 * s, 256 * s
        f = self.FOLGA if f is None else f
        x, y = P[:, 0] - i, P[:, 1] - j
        # nas bordas de fora do conjunto, o que passa um pouco do quadrado fica com ele
        x0, x1 = (-0.2 if i == 0 else -f), (1.2 if i == lados[0] - 1 else 1 + f)
        y0, y1 = (-0.2 if j == 0 else -f), (1.2 if j == lados[1] - 1 else 1 + f)
        ok = (x >= x0) & (x < x1) & (y >= y0) & (y < y1)
        x, y, z, cor = x[ok], y[ok], P[ok, 2], cor[ok]
        X = ((63 + 63 * (x - y)) * s).astype(int)
        Y = ((192 + 32 * (x + y) - z * PX_M) * s).astype(int)
        ok = (X >= 0) & (X < W) & (Y >= 0) & (Y < H)
        X, Y, cor = X[ok], Y[ok], cor[ok]
        prof = 254.5 - 63.75 * (x[ok] + y[ok]) - 127.5 * z[ok] / 2.8       # menor = mais perto da câmera
        ordem = np.argsort(-prof, kind="stable")
        img = np.zeros((H, W, 4), dtype=np.uint8)
        dep = np.full((H, W), -1.0)
        img[Y[ordem], X[ordem], :3] = cor[ordem].astype(np.uint8)
        img[Y[ordem], X[ordem], 3] = 255
        dep[Y[ordem], X[ordem]] = np.maximum(prof[ordem], 0)
        # furos de amostragem (um pixel fino)
        cheio = np.array(Image.fromarray(img, "RGBA").filter(ImageFilter.MaxFilter(3)))
        dcheio = np.array(Image.fromarray(dep.astype(np.float32)).filter(ImageFilter.MaxFilter(3)))
        b = (img[..., 3] == 0) & (cheio[..., 3] > 0)
        img[b], dep[b] = cheio[b], dcheio[b]
        return img, dep

    def _sombra(self, P, i, j, sozinho):
        s = self.SS
        W, H = 128 * s, 256 * s
        Q = P[P[:, 2] > 0.01]
        k = 0.55 / LUZ_OBJETO[2]
        x, y = Q[:, 0] - Q[:, 2] * LUZ_OBJETO[0] * k - i, Q[:, 1] - Q[:, 2] * LUZ_OBJETO[1] * k - j
        X = ((63 + 63 * (x - y)) * s).astype(int)
        Y = ((192 + 32 * (x + y)) * s).astype(int)
        ok = (X >= 0) & (X < W) & (Y >= 0) & (Y < H)
        m = np.zeros((H, W), dtype=np.uint8)
        m[Y[ok], X[ok]] = 255
        m = np.array(Image.fromarray(m).filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(3 * s)), float)
        if not sozinho:                    # cada pixel de sombra pertence a um só quadrado do chão
            yy, xx = np.mgrid[0:H, 0:W]
            a, b = (yy / s - 192) / 32, (xx / s - 63) / 63
            gx, gy = (a + b) / 2, (a - b) / 2
            m = m * ((gx >= 0) & (gx < 1) & (gy >= 0) & (gy < 1))
        return m

    def render_quadrados(self) -> dict:
        """{(i, j): (imagem RGBA 128 x 256, profundidade 128 x 256 ou -1)}; quadrado vazio fica de fora."""
        s = self.SS
        lados = (self.w, self.d)
        P, cor = self._pontos()
        Pv, corv = self.vidro._pontos() if self.vidro else (np.zeros((0, 3)), None)
        out = {}
        for i in range(self.w):
            for j in range(self.d):
                img, dep = self._camada(P, cor, i, j, lados)
                if len(Pv):
                    iv, dv = self._camada(Pv, corv, i, j, lados, 0.0)
                    tem = (dv >= 0) & ((dep < 0) | (dv < dep))
                    fundo = tem & (dep >= 0)
                    # vidro sobre peça: mistura; vidro sobre o vazio: translúcido (como as janelas, K80)
                    img[fundo, :3] = (img[fundo, :3] * 0.62 + iv[fundo, :3] * 0.38).astype(np.uint8)
                    so = tem & (dep < 0)
                    img[so] = iv[so]
                    img[so, 3] = 105
                    dep[tem] = dv[tem]
                if not (dep >= 0).any():
                    continue
                tela = np.zeros((256 * s, 128 * s, 4), dtype=np.uint8)
                tela[..., 3] = (self._sombra(P, i, j, self.w * self.d == 1) * SOMBRA).astype(np.uint8)
                som = Image.fromarray(tela, "RGBA")
                som.alpha_composite(Image.fromarray(img, "RGBA"))
                # redução com alfa pré-multiplicado (a borda não puxa o preto do vazio)
                pq = np.array(som, float)
                al = pq[..., 3:] / 255
                pre = [np.array(Image.fromarray((pq[..., k] * al[..., 0]).astype(np.float32)).resize((128, 256), Image.BOX))
                       for k in range(3)]
                a = np.array(Image.fromarray(pq[..., 3].astype(np.float32)).resize((128, 256), Image.BOX))
                rgb = np.stack(pre, -1) / np.maximum(a / 255, 1e-3)[..., None]
                fim = np.dstack([np.clip(rgb, 0, 255), np.clip(a, 0, 255)]).round().astype(np.uint8)
                bl = dep.reshape(256, s, 128, s).transpose(0, 2, 1, 3).reshape(256, 128, -1)
                n = (bl >= 0).sum(-1)
                d = np.where(n >= s * s / 4, np.where(bl >= 0, bl, 0).sum(-1) / np.maximum(n, 1), -1)
                out[(i, j)] = (Image.fromarray(fim, "RGBA"), d)
        return out


def juntar(quadrados: dict) -> tuple[Image.Image, dict]:
    """Monta o conjunto como o jogo (de trás para a frente). Devolve a figura e onde cai cada quadrado."""
    W = 1 + max(i for i, _j in quadrados)
    D = 1 + max(j for _i, j in quadrados)
    tela = Image.new("RGBA", (64 * (W + D) + 2, 256 + 32 * (W + D - 2)), (0, 0, 0, 0))
    pos = {}
    for i, j in sorted(quadrados, key=lambda q: (q[0] + q[1], q[0])):
        pos[(i, j)] = (63 * (i - j) + 63 * (D - 1), 32 * (i + j))
        tela.alpha_composite(quadrados[(i, j)][0], pos[(i, j)])
    return tela, pos


def contorno(cels: dict, quadrados: dict) -> None:
    """Contorno escuro do estilo do jogo (estilo_pz, passo 3), só na silhueta do conjunto."""
    tela, pos = juntar(quadrados)
    al = tela.getchannel("A")
    a = np.array(al, float) / 255
    dentro = np.array(al.filter(ImageFilter.MinFilter(3)), float) / 255
    borda = np.clip(a - dentro, 0, 1) * (a > 0.6)
    for q, (x, y) in pos.items():
        c = cels[q]
        c[..., :3] = np.clip(c[..., :3] * (1 - 0.4 * borda[y:y + 256, x:x + 128])[..., None], 0, 255).astype(np.uint8)


# ================================================================ orelhão
def orelhao(cor) -> Conjunto:
    """Telefone público brasileiro: concha de fibra (ovo cortado na frente e embaixo) num poste de aço.
    Frente para o sul. Altura total 2,2 m, como o telefone público do jogo."""
    c = Conjunto()
    cor = np.array(cor, float)
    cx, cy, cz, ra, rb, rc = 0.5, 0.49, 1.62, 0.39, 0.38, 0.57
    # poste atrás, sapata de concreto, luva que segura a concha
    c.caixa(0.39, 0.0, 0.0, 0.61, 0.20, 0.05, None, kl.concreto_tex(3))
    c.haste((0.5, 0.075, 0.0), (0.5, 0.075, 1.72), 0.038, ACO, 0.25)
    for z in (1.42, 1.64):
        c.caixa(0.45, 0.06, z, 0.55, 0.14, z + 0.05, ACO_ESC)
    th = np.arange(0, 2 * math.pi, 0.0032 / 0.5)
    fi = np.arange(0.0, math.pi, 0.0032 / 0.5)
    T, F = np.meshgrid(th, fi, indexing="ij")
    ux, uy, uz = np.sin(F) * np.cos(T), np.sin(F) * np.sin(T), np.cos(F)
    corte = 0.955 * uy - 0.30 * uz                    # plano da boca: para a frente e um pouco para baixo
    casca = corte < 0.10
    borda = casca & (corte > 0.03)
    pele = tf.fbm((T / (2 * math.pi)) % 1, (F / math.pi) % 1, 6, 6, 3, 11)
    for dentro in (False, True):
        k = 0.955 if dentro else 1.0
        pts = np.stack([cx + ra * k * ux, cy + rb * k * uy, cz + rc * k * uz], -1)
        nor = np.stack([ux / ra, uy / rb, uz / rc], -1)
        cc = cor * (0.94 + 0.12 * pele)[..., None]
        if dentro:
            nor = -nor
            cc = np.broadcast_to(CREME * 0.80, cc.shape).copy()
        cc = np.where(borda[..., None], cor * 0.72, cc)
        if not dentro:                     # fibra velha: escorrido de sujeira descendo e barra mais escura
            esc = tf.vn((T / (2 * math.pi)) % 1, (F / 9) % 1, 40, 2, 13) * tf.vn((T / (2 * math.pi)) % 1, (F / math.pi) % 1, 9, 5, 14)
            cc = tf.mistura(cc, cor * 0.55, 0.55 * _s(0.36, 0.62, esc) * _s(0.75, -0.2, uz))
            cc = cc * (1 - 0.14 * _s(-0.1, -0.9, uz))[..., None]
        # frisos da fibra: duas nervuras fundas de lado a lado
        if not dentro:
            for z0 in (0.42, 0.62):
                cc = np.where((np.abs(uz - z0) < 0.012)[..., None], cc * 0.82, cc)
        m = casca
        c.add(pts[m], cc[m], nor[m], 0.0 if dentro else 0.12)
    # aparelho: caixa de aço azulada, visor, teclado, fone de lado e fio
    y = 0.42
    c.caixa(0.34, 0.26, 1.24, 0.66, y, 1.76, np.array([104, 112, 122.0]), brilho=0.2)
    c.caixa(0.46, y, 1.63, 0.63, y + 0.006, 1.71, np.array([44, 58, 48.0]))
    c.caixa(0.46, y, 1.27, 0.63, y + 0.006, 1.34, np.array([52, 56, 62.0]))                    # gaveta do cartão
    for a in range(3):
        for b in range(4):
            c.caixa(0.47 + a * 0.055, y, 1.38 + b * 0.058, 0.508 + a * 0.055, y + 0.010, 1.418 + b * 0.058,
                    np.array([226, 226, 220.0]))
    preto = np.array([34, 35, 38.0])
    c.haste((0.395, y + 0.04, 1.36), (0.395, y + 0.04, 1.68), 0.024, preto, 0.4)
    for z in (1.35, 1.69):
        c.haste((0.395, y, z), (0.395, y + 0.065, z), 0.036, preto, 0.3)
    c.curva([(0.395, y + 0.04, 1.33), (0.40, y + 0.05, 1.17), (0.46, y + 0.05, 1.11), (0.53, y + 0.02, 1.22)], 0.010, np.array([60, 62, 66.0]))
    return c


# ================================================================ papeleira de poste
def papeleira() -> Conjunto:
    """Lixeira de poste laranja de plástico, sem marca, no próprio poste. Frente (boca) para o sul."""
    c = Conjunto()
    lar = LARANJA
    c.haste((0.5, 0.30, 0.0), (0.5, 0.30, 1.28), 0.026, ACO_ESC, 0.35)
    c.revolucao(0.5, 0.30, lambda z: np.full_like(z, 0.05), 0.0, 0.03, ACO_ESC * 0.8)
    z0, z1 = 0.40, 1.05
    # corpo que abre para cima: fatias finas de caixa com quinas
    zz = np.arange(z0, z1, 0.0022)
    for face in range(4):
        t = np.arange(0, 1, 0.006)
        Z, Tt = np.meshgrid(zz, t, indexing="ij")
        k = 0.84 + 0.16 * (Z - z0) / (z1 - z0)
        hx, y0, y1 = 0.235 * k, 0.335 + 0 * k, 0.335 + 0.31 * k
        if face == 0:
            X, Y, n = 0.5 - hx + 2 * hx * Tt, y1, (0, 1, -0.10)
        elif face == 1:
            X, Y, n = 0.5 + hx, y0 + (y1 - y0) * Tt, (1, 0, -0.08)
        elif face == 2:
            X, Y, n = 0.5 - hx, y0 + (y1 - y0) * Tt, (-1, 0, -0.08)
        else:
            X, Y, n = 0.5 - hx + 2 * hx * Tt, y0, (0, -1, 0)
        quina = np.minimum(Tt, 1 - Tt) < 0.035
        friso = (np.abs((Z - z0) % 0.12 - 0.06) < 0.006) & (Z < z1 - 0.1)
        cc = lar * np.where(quina, 1.06, np.where(friso, 0.84, 1.0))[..., None]
        cc = cc * (0.94 + 0.1 * tf.vn(Tt % 1, (Z / 2) % 1, 9, 9, 5))[..., None]
        c.add(np.stack([X, Y + 0 * X, Z], -1), cc, n, 0.25)
    c.caixa(0.31, 0.335, z0, 0.69, 0.59, z0 + 0.01, lar * 0.6)
    # tampa em capuz: arco de frente para trás com a boca escura na frente
    c.caixa(0.255, 0.335, z1, 0.745, 0.655, z1 + 0.035, lar * 1.03, brilho=0.2)                  # aro
    a = np.arange(0, math.pi / 2, 0.012)
    X, A = np.meshgrid(np.arange(0.27, 0.73, 0.003), a, indexing="ij")
    Y, Z = 0.34 + 0.27 * np.sin(A), z1 + 0.035 + 0.23 * np.cos(A)
    fora = Z > z1 + 0.155
    c.add(np.stack([X, Y, Z], -1)[fora], lar * 1.03, np.stack([0 * A, np.sin(A), np.cos(A)], -1)[fora], 0.35)
    for x, nx in ((0.27, -1), (0.73, 1)):                                                      # lados do capuz
        yy, z_ = np.meshgrid(np.arange(0, 0.27, 0.003), np.arange(0, 0.23, 0.002), indexing="ij")
        d = (yy / 0.27) ** 2 + (z_ / 0.23) ** 2 < 1
        c.add(np.stack([np.full_like(yy, x), 0.34 + yy, z1 + 0.035 + z_], -1)[d], lar, (nx, 0, 0), 0.2)
    c.caixa(0.27, 0.336, z1 + 0.035, 0.73, 0.345, z1 + 0.262, lar * 0.95)                        # costas do capuz
    c.caixa(0.285, 0.36, z1 + 0.035, 0.715, 0.57, z1 + 0.15, np.array([42, 34, 30.0]))          # boca escura
    c.caixa(0.44, 0.27, 0.62, 0.56, 0.336, 0.66, ACO_ESC)                                      # abraçadeiras
    c.caixa(0.44, 0.27, 0.90, 0.56, 0.336, 0.94, ACO_ESC)
    # etiqueta branca sem marca (figura de quem joga o papel no lixo, em blocos)
    c.caixa(0.43, 0.615, 0.64, 0.57, 0.638, 0.85, np.array([232, 226, 214.0]))
    c.caixa(0.47, 0.638, 0.67, 0.53, 0.641, 0.73, lar * 0.7)
    c.caixa(0.49, 0.638, 0.75, 0.51, 0.641, 0.81, lar * 0.7)
    return c


# ================================================================ ponto de ônibus
def ponto_onibus(fundo: float) -> Conjunto:
    """Abrigo de 3 quadrados de frente (sul): pórticos de aço, teto fino com testeira azul, vidro atrás,
    banco de ripas em 2 quadrados e quadro de linhas. `fundo` = y do vidro (0,05 dentro do quadrado;
    negativo quando o vidro tem de cair na borda do quadrado de trás, nas peças viradas para N e O)."""
    D = 1 if fundo >= 0 else 2
    dy = 0.0 if D == 1 else 1.0           # com a fileira de trás, tudo anda um quadrado para o sul
    c = Conjunto(3, D)
    b = dy + fundo
    f1 = dy + 0.93
    zt = 2.36
    for x in (0.10, 1.5, 2.90):
        c.haste((x, b + 0.02, 0.0), (x, b + 0.02, zt), 0.030, ACO, 0.4)
        c.caixa(x - 0.03, b, zt - 0.09, x + 0.03, f1 - 0.03, zt, ACO_ESC)                      # braço do teto
        c.caixa(x - 0.07, b - 0.03, 0.0, x + 0.07, b + 0.08, 0.03, ACO_ESC)
    # teto: chapa clara com nervuras, caimento desenhado só na cor
    def teto(u, v, face):
        u, v = np.asarray(u, float), np.asarray(v, float)
        if face != "topo":
            return np.broadcast_to(ACO * 1.05, u.shape + (3,))
        nerv = np.abs((u * 6) % 1 - 0.5) > 0.45
        q = 0.93 + 0.10 * tf.fbm((u / 3) % 1, (v / 2) % 1, 7, 7, 4, 21)
        return np.array([196, 198, 196.0]) * (q * np.where(nerv, 0.86, 1.0))[..., None]
    c.caixa(0.02, b - 0.02, zt, 2.98, f1 - 0.02, zt + 0.06, None, teto)
    img = kb.texto_img([("PONTO DE ÔNIBUS", (236, 238, 236), 0.66, kb.FONTE)], 900, 72, tuple(int(v) for v in AZUL_PONTO))

    def testeira(u, v, face):
        u, v = np.asarray(u, float), np.asarray(v, float)
        base = np.broadcast_to(AZUL_PONTO, u.shape + (3,))
        if face != "y1":
            return base
        t = kb.amostra(img, np.clip((u - 0.6) / 1.8, 0, 0.9999), np.clip((v - (zt - 0.03)) / 0.144, 0, 0.9999))
        return np.where(((u > 0.6) & (u < 2.4))[..., None], t, base)
    c.caixa(0.0, f1 - 0.02, zt - 0.03, 3.0, f1 + 0.03, zt + 0.115, None, testeira, brilho=0.2)
    # banco de ripas de madeira em pés de aço (quadrados 0 e 1)
    for x in (0.35, 1.05, 1.75):
        c.caixa(x, dy + 0.24, 0.0, x + 0.05, dy + 0.56, 0.42, ACO_ESC)
    for k in range(4):
        y = dy + 0.20 + k * 0.105
        c.caixa(0.22, y, 0.42, 1.92, y + 0.085, 0.465, np.array([150, 112, 78.0]) * (0.95 + 0.05 * (k % 2)), brilho=0.1)
    # quadro de linhas (cartaz) preso no vidro, no 3º quadrado
    cart = np.zeros((90, 60, 3)) + np.array([236, 232, 218.0])
    cart[4:16, 4:56] = AZUL_PONTO
    for k, cor in enumerate(((196, 60, 48), (60, 120, 80), (214, 150, 50), (60, 100, 160), (120, 80, 130))):
        cart[22 + k * 13:30 + k * 13, 5:15] = cor
        cart[23 + k * 13:25 + k * 13, 19:52] = 120
        cart[27 + k * 13:29 + k * 13, 19:44] = 150

    def quadro(u, v, face):
        u, v = np.asarray(u, float), np.asarray(v, float)
        if face != "y1":
            return np.broadcast_to(ACO_ESC, u.shape + (3,))
        return kb.amostra(cart, np.clip((u - 2.02) / 0.62, 0, 0.9999), np.clip((v - 0.85) / 1.0, 0, 0.9999))
    c.caixa(2.02, b + 0.015, 0.85, 2.64, b + 0.045, 1.85, None, quadro)
    # vidro de trás e travessas
    v = c.painel_vidro()
    for x0, x1 in ((0.14, 1.46), (1.54, 2.86)):
        v.caixa(x0, b + 0.005, 0.30, x1, b + 0.013, 2.10, VIDRO, brilho=0.4, faces=("y1", "y0", "topo"))
        for z in (0.28, 2.10):
            c.haste((x0, b + 0.01, z), (x1, b + 0.01, z), 0.014, ACO, 0.3)
    return c


# ================================================================ banca de jornal
CAPAS = [(186, 58, 48), (54, 98, 150), (222, 182, 74), (82, 132, 88), (214, 208, 192), (138, 78, 118),
         (204, 116, 58), (70, 74, 86), (120, 160, 176), (226, 198, 190)]


def _revistas(u, z, seed, por_m=4.3, fila=0.38):
    """Fileiras de capas de revista (figura + título), sem marca."""
    gu, gz = u * por_m, z / fila
    i, j = np.floor(gu).astype(np.int64), np.floor(gz).astype(np.int64)
    fu, fz = gu - i, gz - j
    k = (tf._h(i, j, seed) * len(CAPAS)).astype(int) % len(CAPAS)
    k2 = (tf._h(i, j, seed + 3) * len(CAPAS)).astype(int) % len(CAPAS)
    pal = np.array(CAPAS, float)
    pal = (pal * 0.72 + pal.mean(-1, keepdims=True) * 0.28) * 0.92               # papel desbotado de sol
    cor = pal[k]
    fig = (np.hypot((fu - 0.5) / 0.26, (fz - 0.42) / 0.24) < 1)
    cor = np.where(fig[..., None], pal[k2] * 0.85, cor)
    tit = (fz > 0.74) & (fz < 0.86) & (np.abs(fu - 0.5) < 0.36)
    cor = np.where(tit[..., None], np.array([240, 236, 226.0]), cor)
    vao = (np.abs(fu - 0.5) > 0.46)
    cor = np.where(vao[..., None], np.array([58, 54, 50.0]), cor)
    cor = cor * (1 - 0.38 * _s(0.80, 1.0, fz))[..., None]                     # sombra da prateleira de cima
    prat = fz < 0.09                                                          # borda da prateleira
    return np.where(prat[..., None], np.array([150, 152, 150.0]), cor)


def banca() -> Conjunto:
    """Banca de jornal de chapa, 3 x 2 quadrados, frente para o sul: laterais fechadas, revistas nas
    duas estantes da frente, balcão no meio, toldo de chapa levantado por cima da calçada."""
    c = Conjunto(3, 2)
    vd = VERDE_BANCA
    x0, x1, y0, y1, zt = 0.06, 2.94, 0.06, 1.42, 2.34

    def chapa(u, v, face):
        u, v = np.asarray(u, float), np.asarray(v, float)
        g = (u * 5) % 1
        risco = np.where(g < 0.07, 0.80, np.where(g < 0.14, 1.08, 1.0))
        cor = _gasto(vd, 31)(u, v, face) * risco[..., None]
        rod = v < 0.16
        cor = np.where(rod[..., None], np.array([84, 86, 84.0]), cor)                          # rodapé
        # quinas batidas mais claras e escorrido de ferrugem embaixo do beiral, como na caçamba do jogo
        lado = (x0, x1) if face == "y0" else (y0, y1 - 0.10)
        quina = np.minimum(u - lado[0], lado[1] - u) < 0.022
        cor = np.where(quina[..., None], cor * 1.22 + 10, cor)
        esc = tf.vn((u / 3) % 1, (v * 0.10) % 1, 60, 2, 34) * tf.vn((u / 3) % 1, (v / 3) % 1, 14, 6, 36)
        cor = tf.mistura(cor, np.array([112, 78, 54.0]), 0.55 * _s(0.40, 0.62, esc))
        if face == "y0":                                                                       # venezianas do fundo
            vz = (np.abs(u - 1.5) < 0.62) & (v > 1.45) & (v < 1.95)
            cor = np.where(vz[..., None], vd * np.where((v * 14) % 1 < 0.45, 0.62, 1.12)[..., None], cor)
        else:                                                                                  # cartaz na lateral
            m = (y0 + y1 - 0.10) / 2
            cz_, cu = (v - 0.75) / 1.05, (u - m) / 0.72 + 0.5
            dentro = (cz_ > 0) & (cz_ < 1) & (cu > 0) & (cu < 1)
            pap = np.array([214, 206, 186.0]) * (0.92 + 0.1 * tf.vn((u / 2) % 1, (v / 3) % 1, 9, 9, 38))[..., None]
            pap = np.where(((cz_ > 0.78) & (cz_ < 0.90) & (np.abs(cu - 0.5) < 0.38))[..., None], np.array([150, 52, 42.0]), pap)
            pap = np.where((np.hypot((cu - 0.5) / 0.30, (cz_ - 0.45) / 0.24) < 1)[..., None], np.array([92, 124, 140.0]), pap)
            pap = np.where(((cz_ < 0.14) & (cz_ > 0.08) & (np.abs(cu - 0.5) < 0.30))[..., None], np.array([90, 84, 76.0]), pap)
            pap = np.where((np.minimum(np.minimum(cu, 1 - cu) * 0.72, np.minimum(cz_, 1 - cz_) * 1.05) < 0.03)[..., None], ACO_ESC, pap)
            cor = np.where(dentro[..., None], pap, cor)
        fx = (v > zt - 0.26) & (v < zt - 0.20)
        return np.where(fx[..., None], CREME * 0.95, cor)
    c.caixa(x0, y0, 0.0, x1, y1 - 0.10, zt, None, chapa, faces=("x0", "x1", "y0"))
    # fundo escuro atrás da boca e estantes de revista
    c.caixa(x0 + 0.02, y1 - 0.12, 0.16, x1 - 0.02, y1 - 0.10, zt - 0.02, np.array([56, 50, 44.0]), faces=("y1",))

    def estante(seed):
        def f(u, v, face):
            u, v = np.asarray(u, float), np.asarray(v, float)
            if face == "y1":
                return _revistas(u, v - 0.34, seed)
            return np.broadcast_to(vd * 0.9, u.shape + (3,))
        return f
    for a, b, sd in ((x0, 1.04, 5), (1.96, x1, 8)):
        c.caixa(a, y1 - 0.10, 0.34, b, y1, 1.86, None, estante(sd))
        c.caixa(a, y1 - 0.10, 0.0, b, y1 + 0.02, 0.34, None, _gasto(vd * 0.92, 33))
        c.caixa(a, y1, 0.34, b, y1 + 0.03, 0.37, ACO)
    # balcão do meio com jornais empilhados, jornais pendurados em cima
    c.caixa(1.04, y1 - 0.10, 0.0, 1.96, y1 + 0.10, 0.96, None, _gasto(vd * 0.92, 35))
    c.caixa(1.02, y1 - 0.12, 0.96, 1.98, y1 + 0.13, 1.0, np.array([196, 190, 176.0]), brilho=0.2)
    for x, cor in ((1.10, (226, 222, 210)), (1.40, (216, 212, 200)), (1.68, (222, 214, 196))):
        c.caixa(x, y1 - 0.06, 1.0, x + 0.22, y1 + 0.09, 1.05 + 0.03 * ((x * 10) % 2 > 1), np.array(cor, float))
        c.caixa(x + 0.03, y1 - 0.03, 1.05, x + 0.13, y1 + 0.04, 1.085, np.array([120, 116, 110.0]))

    def pendurados(u, v, face):
        u, v = np.asarray(u, float), np.asarray(v, float)
        return _revistas(u + 0.03, v - 1.58, 12, fila=0.30)
    c.caixa(1.08, y1 - 0.06, 1.60, 1.92, y1 - 0.05, 1.88, None, pendurados, faces=("y1",))
    # letreiro na testeira
    img = kb.texto_img([("BANCA DE JORNAL", (250, 244, 224), 0.72, kb.FONTE)], 1100, 110, (150, 52, 42))

    def letreiro(u, v, face):
        u, v = np.asarray(u, float), np.asarray(v, float)
        if face != "y1":
            return np.broadcast_to(np.array([150, 52, 42.0]), u.shape + (3,))
        return kb.amostra(img, np.clip((u - x0) / (x1 - x0), 0, 0.9999), np.clip((v - 1.98) / 0.30, 0, 0.9999))
    c.caixa(x0, y1 - 0.10, 1.90, x1, y1 + 0.03, zt, None, _gasto(vd, 37))
    c.caixa(x0 + 0.02, y1 + 0.03, 1.98, x1 - 0.02, y1 + 0.05, 2.28, None, letreiro, brilho=0.2)

    # teto de chapa clara com beiral curto e caixa do rolo da porta
    def telha(u, v, face):
        u, v = np.asarray(u, float), np.asarray(v, float)
        if face != "topo":
            return np.broadcast_to(ACO * 0.95, u.shape + (3,))
        g = (u * 4) % 1
        q = 0.86 + 0.24 * tf.fbm((u / 3) % 1, (v / 2) % 1, 8, 8, 4, 41)
        cor = np.array([176, 178, 172.0]) * (q * np.where(g < 0.06, 0.74, np.where(g < 0.12, 1.08, 1.0)))[..., None]
        fer = _s(0.60, 0.74, tf.fbm((u / 3) % 1, (v / 2) % 1, 5, 4, 4, 42))
        return tf.mistura(cor, np.array([140, 104, 78.0]), 0.45 * fer)
    c.caixa(0.0, 0.0, zt, 3.0, y1 + 0.16, zt + 0.09, None, telha)
    c.caixa(0.30, 0.30, zt + 0.09, 0.72, 0.62, zt + 0.21, None, _gasto(ACO * 1.05, 43))           # exaustor
    return c


# ================================================================ guarda-sol
def guarda_sol(cor1, cor2) -> Conjunto:
    """Guarda-sol de praia de 8 gomos em duas cores; 2 x 2 quadrados, a haste cai toda no quadrado (0, 0)."""
    c = Conjunto(2, 2)
    c1, c2 = np.array(cor1, float), np.array(cor2, float)
    cx = cy = 0.965
    R, za, zb = 0.93, 2.22, 1.84
    c.haste((cx, cy, 0.0), (cx, cy, za - 0.02), 0.020, np.array([214, 212, 204.0]), 0.4)
    c.caixa(cx - 0.028, cy - 0.028, 0.86, cx + 0.028, cy + 0.028, 0.95, np.array([170, 170, 166.0]))   # luva da haste
    r, t = np.meshgrid(np.arange(0, 1, 0.0030), np.arange(0, 2 * math.pi, 0.0030), indexing="ij")
    g = (t / (2 * math.pi) * 8 + 0.5) % 8
    i, fg = np.floor(g).astype(int), g % 1
    reto = math.cos(math.pi / 8) / np.cos((fg - 0.5) * math.pi / 4)            # beira reta entre as varetas
    rr = r * R * reto
    barriga = 0.05 * np.sin(math.pi * fg) * r                                 # o pano cede entre as varetas
    z = za - (za - zb) * r ** 1.55 - barriga
    ang = (i - 0.0) * math.pi / 4
    inc = 1.55 * (za - zb) / R * np.maximum(r, 0.05) ** 0.55
    nor = np.stack([np.cos(ang) * inc, np.sin(ang) * inc, np.ones_like(r)], -1)
    cor = np.where((i % 2 == 0)[..., None], c1, c2)
    cor = cor * (0.95 + 0.07 * tf.vn((t / (2 * math.pi)) % 1, r % 1, 24, 6, 9))[..., None]
    cor = np.where((np.minimum(fg, 1 - fg) * r < 0.012)[..., None], cor * 0.86, cor)      # costura
    c.add(np.stack([cx + rr * np.cos(t), cy + rr * np.sin(t), z], -1), cor, nor, 0.0)
    # babado
    h, t2 = np.meshgrid(np.arange(0, 0.10, 0.0025), np.arange(0, 2 * math.pi, 0.0030), indexing="ij")
    g = (t2 / (2 * math.pi) * 8 + 0.5) % 8
    i, fg = np.floor(g).astype(int), g % 1
    reto = math.cos(math.pi / 8) / np.cos((fg - 0.5) * math.pi / 4)
    onda = 0.10 - 0.022 * np.abs(np.sin(fg * 4 * math.pi))
    ok = h < onda
    zz = zb - 0.05 * np.sin(math.pi * fg) - h
    cor = np.where((i % 2 == 0)[..., None], c1, c2) * 0.96
    ang = i * math.pi / 4
    c.add(np.stack([cx + R * reto * np.cos(t2), cy + R * reto * np.sin(t2), zz], -1)[ok], cor[ok],
          np.stack([np.cos(ang), np.sin(ang), 0.15 * np.ones_like(ang)], -1)[ok])
    c.revolucao(cx, cy, lambda q: np.full_like(q, 0.022), za - 0.02, za + 0.05, np.array([226, 224, 216.0]), brilho=0.4)
    return c


# ================================================================ quiosque de sapê
def quiosque() -> Conjunto:
    """Quiosque de orla de 3 x 3 quadrados: balcão em volta, miolo com prateleiras, cobertura de sapê.
    Lado sul: estufa de salgados; lado leste: geladeira de bebidas; cocos no balcão."""
    c = Conjunto(3, 3)
    mad = np.array([150, 104, 66.0])

    def ripas(u, v, face):
        u, v = np.asarray(u, float), np.asarray(v, float)
        g = u * 9
        k = tf._h(np.floor(g).astype(np.int64), np.floor(g).astype(np.int64) * 0 + 2, 7)
        cor = np.array([226, 220, 204.0]) * (0.93 + 0.07 * k)[..., None]
        cor = np.where(((g % 1) < 0.08)[..., None], cor * 0.78, cor)
        fx = (v > 0.72) & (v < 0.84)
        cor = np.where(fx[..., None], np.array([58, 122, 138.0]), cor)
        return np.where((v < 0.10)[..., None], np.array([120, 114, 104.0]), cor)
    a, b = 0.50, 2.50
    c.caixa(a, a, 0.0, b, b, 1.0, None, ripas, faces=("x0", "x1", "y0", "y1"))

    def tampo(u, v, face):
        u, v = np.asarray(u, float), np.asarray(v, float)
        n = tf.fbm((u / 3) % 1, (v * 2) % 1, 5, 30, 4, 51)
        return mad * (0.88 + 0.24 * n)[..., None]
    c.caixa(a - 0.10, a - 0.10, 1.0, b + 0.10, b + 0.10, 1.055, None, tampo, brilho=0.1)

    # miolo: parede baixa com prateleiras de garrafas
    def miolo(u, v, face):
        u, v = np.asarray(u, float), np.asarray(v, float)
        cor = np.broadcast_to(np.array([206, 198, 178.0]), u.shape + (3,)).copy()
        for z in (1.25, 1.62):
            gz = (v - z) / 0.26
            gu = u * 11
            k = (tf._h(np.floor(gu).astype(np.int64), np.full(u.shape, int(z * 100)), 9) * 5).astype(int) % 5
            pal = np.array([(70, 110, 60), (150, 90, 40), (206, 180, 90), (180, 60, 50), (120, 160, 170)], float)
            larg = np.where(gz < 0.62, 0.34, 0.14)
            g_ = (gz > 0) & (gz < 0.92) & (np.abs(gu % 1 - 0.5) < larg)
            cor = np.where(g_[..., None], pal[k], cor)
            cor = np.where(((v > z - 0.035) & (v <= z))[..., None], mad * 0.8, cor)
        return cor
    c.caixa(1.0, 1.0, 1.0, 2.0, 2.0, 2.3, None, miolo, faces=("x1", "y1", "x0", "y0"))
    # quatro esteios de madeira roliça
    for x in (a + 0.02, b - 0.02):
        for y in (a + 0.02, b - 0.02):
            c.haste((x, y, 1.0), (x, y, 2.05), 0.042, mad * 0.85, 0.1)
    # balcão sul: estufa de salgados e guardanapeiro; balcão leste: cocos
    c.caixa(1.12, b - 0.34, 1.055, 1.84, b - 0.02, 1.09, ACO)
    for k in range(6):
        for j in range(2):
            c.revolucao(1.20 + k * 0.113, b - 0.25 + j * 0.13, lambda q: 0.042 * np.sqrt(np.clip(1 - ((q - 1.12) / 0.045) ** 2, 0, 1)),
                        1.085, 1.165, np.array([204, 138, 62.0]) * (0.92 + 0.04 * ((k + j) % 3)))
    c.caixa(1.12, b - 0.34, 1.33, 1.84, b - 0.02, 1.36, ACO, brilho=0.4)
    for x in (1.13, 1.83):
        for y in (b - 0.33, b - 0.03):
            c.haste((x, y, 1.09), (x, y, 1.33), 0.010, ACO, 0.4)
    v = c.painel_vidro()
    v.caixa(1.13, b - 0.33, 1.09, 1.83, b - 0.03, 1.33, VIDRO, brilho=0.4, faces=("y1", "x1"))
    c.caixa(2.12, b - 0.24, 1.055, 2.24, b - 0.12, 1.17, np.array([196, 60, 48.0]))
    coco = np.array([96, 134, 62.0])
    for x, y in ((b - 0.12, 0.86), (b - 0.14, 1.12), (b - 0.10, 1.36), (b - 0.27, 0.99), (b - 0.26, 1.25), (b - 0.15, 2.04)):
        c.revolucao(x, y, lambda q: 0.098 * np.sqrt(np.clip(1 - ((q - 1.165) / 0.115) ** 2, 0, 1)), 1.055, 1.28,
                    coco, cor_f=lambda T, Z, k=x + y: coco * (0.9 + 0.2 * ((T * 1.0 + k * 9) % 1.05 < 0.12) + 0.08 * math.sin(k * 40))[..., None])
        c.disco(x, y, 0.035, lambda R, T: np.full_like(R, 1.281), np.array([222, 214, 188.0]))
    # cobertura de sapê: cone em três camadas com beiral desfiado
    for zb, zt, r0, r1 in ((2.02, 2.52, 1.50, 1.02), (2.40, 2.88, 1.12, 0.58), (2.76, 3.20, 0.70, 0.04)):
        t, h = np.meshgrid(np.arange(0, 2 * math.pi, 0.0030 / max(r0, 0.3)), np.arange(0, 1, 0.0045), indexing="ij")
        fio = tf.vn((t / (2 * math.pi)) % 1, (h * 0.15) % 1, 420, 2, 61)
        fio2 = tf.vn((t / (2 * math.pi)) % 1, (h * 0.5) % 1, 90, 5, 62)
        desf = 0.05 * tf.vn((t / (2 * math.pi)) % 1, 0 * h, 260, 1, 63)         # ponta desfiada
        ok = h > desf * 1.4
        r = r0 + (r1 - r0) * h
        z = zb + (zt - zb) * h - 0.03 * (1 - h) ** 2
        base = np.array([186, 156, 104.0])
        cor = base * (0.72 + 0.34 * fio + 0.16 * fio2)[..., None]
        cor = cor * (1 - 0.30 * np.clip(1 - h / 0.10, 0, 1) * (fio < 0.5))[..., None]
        cor = cor * (0.80 + 0.20 * _s(1.0, 0.82, h))[..., None]                 # sombra da camada de cima
        k = (zt - zb) / (r0 - r1)
        nor = np.stack([np.cos(t) * k, np.sin(t) * k, np.ones_like(t)], -1)
        c.add(np.stack([1.5 + r * np.cos(t), 1.5 + r * np.sin(t), z], -1)[ok], cor[ok], nor[ok])
        # espessura do beiral
        t, h = np.meshgrid(np.arange(0, 2 * math.pi, 0.0030 / max(r0, 0.3)), np.arange(0, 0.07, 0.0025), indexing="ij")
        fio = tf.vn((t / (2 * math.pi)) % 1, 0 * h, 420, 1, 64)
        ok = h < 0.035 + 0.04 * fio
        c.add(np.stack([1.5 + r0 * np.cos(t), 1.5 + r0 * np.sin(t), zb - 0.02 - h], -1)[ok],
              (np.array([150, 120, 74.0]) * (0.7 + 0.4 * fio)[..., None])[ok], np.stack([np.cos(t), np.sin(t), 0 * t], -1)[ok])
    return c


# ================================================================ propriedades (da peça equivalente do jogo)
MUDAR_DE_LUGAR = ("IsMoveAble", "PickUpLevel", "PickUpTool", "PickUpWeight", "PlaceTool", "ScrapSize", "CanScrap",
                  "SpriteGridPos", "ForceSingleItem", "SnowTile", "Material", "Material2", "Material3")


def _props(defs, folha, i, tirar=("SnowTile", "SpriteGridPos"), **trocas):
    """Propriedades da peça do jogo. Sem SnowTile (a neve tem o desenho da peça do jogo)."""
    p = [[k, trocas.pop(k, v)] for k, v in defs[folha]["pecas"][i] if k not in tirar]
    return p + [[k, v] for k, v in trocas.items()]


def _por_facing(defs, folha, idxs, facing):
    return next(i for i in idxs if dict(defs[folha]["pecas"][i]).get("Facing") == facing)


def props_orelhao(defs, lado, cor):
    i = _por_facing(defs, "street_decoration_01", (38, 39, 46, 47), FACING[lado])
    p = _props(defs, "street_decoration_01", i, ("SnowTile", "SpriteGridPos", "MoveType"), GroupName=f"Orelhao {cor}")
    if not any(k == "MaterialType" for k, _v in p):
        p.append(["MaterialType", "Plastic"])
    return p


def props_papeleira(defs, lado):
    return _props(defs, "trashcontainers_01", 21, CustomName="Bin", GroupName="Papeleira", Facing=FACING[lado],
                  MaterialType="Plastic")


def props_banca(defs, lado, frente):
    i = _por_facing(defs, "location_shop_generic_01", (24, 26, 104, 106), FACING[lado])
    p = _props(defs, "location_shop_generic_01", i, MUDAR_DE_LUGAR + ("CanBreak",), CustomName="Banca", MaterialType="Metal_Light")
    return p if frente else [[k, v] for k, v in p if k not in ("container", "ContainerCapacity")]


def props_ponto(defs, lado, tipo):
    f = FACING[lado]
    if tipo == "banco":
        i = _por_facing(defs, "furniture_seating_outdoor_01", (0, 2, 4, 6), f)
        p = _props(defs, "furniture_seating_outdoor_01", i, MUDAR_DE_LUGAR + ("CanBreak",), CustomName="Ponto")
    elif tipo == "livre":
        p = [["BlocksPlacement", ""], ["CustomName", "Ponto"], ["MaterialType", "Metal_Light"]]
    else:
        p = [["CustomName", "Ponto"], ["MaterialType", "Glass_Light"]]
    # o vidro barra a passagem na borda norte (ou oeste) do quadrado, como o parapeito do jogo
    if tipo == "vidro" or lado in ("S", "L"):
        p.append(["collideN" if lado in ("S", "N") else "collideW", ""])
    return p


def props_quiosque(defs, q):
    solido = [["BlocksPlacement", ""], ["CustomName", "Quiosque"], ["MaterialType", "Wood"], ["solidtrans", ""]]
    if q in ((1, 2), (0, 1)):              # estufa de salgados (sul, oeste)
        return solido + [["ContainerCapacity", "20"], ["container", "displaycasebakery"]]
    if q in ((2, 1), (1, 0)):              # geladeira de bebidas (leste, norte)
        som = [[k, v] for k, v in defs["appliances_refrigeration_01"]["pecas"][48] if k.startswith("Container")
               and k != "ContainerPosition"]
        return solido + som + [["IsFridge", ""], ["container", "fridge"]]
    return solido


CORES_GS = [("azul", (44, 96, 160), (228, 224, 212)), ("vermelho", (190, 56, 46), (224, 184, 84)),
            ("verde", (58, 128, 86), (228, 224, 212)), ("laranja", (212, 116, 48), (228, 220, 200))]


def lista_rua(defs):
    """[(chave, descrição, Conjunto pronto (função), lado, props(quadrado))]"""
    out = []
    for nc, cor in (("azul", AZUL_TEL), ("laranja", LARANJA)):
        for l in LADOS:
            out.append((f"orelhao_{nc}", f"orelhão {nc}", lambda cor=cor: orelhao(cor), l,
                        lambda q, l=l, nc=nc: props_orelhao(defs, l, nc.capitalize())))
    for l in LADOS:
        out.append(("papeleira", "papeleira laranja de poste", papeleira, l, lambda q, l=l: props_papeleira(defs, l)))
    for l in LADOS:
        dentro = l in ("S", "L")

        def pp(q, l=l):
            # posição ao longo da frente (0, 1 = banco) e fileira, no desenho virado para o sul
            u = {"S": q[0], "L": 2 - q[1], "N": 2 - q[0], "O": q[1]}[l]
            if (l == "N" and q[1] == 1) or (l == "O" and q[0] == 1):
                return props_ponto(defs, l, "vidro")
            return props_ponto(defs, l, "banco" if u < 2 else "livre")
        out.append(("ponto_onibus", "ponto de ônibus com cobertura", lambda d=dentro: ponto_onibus(0.05 if d else -0.05), l, pp))
    for l in LADOS:
        def pb(q, l=l):
            return props_banca(defs, l, {"S": q[1] == 1, "L": q[0] == 1, "N": q[1] == 0, "O": q[0] == 0}[l])
        out.append(("banca_jornal", "banca de jornal", banca, l, pb))
    return out


def lista_praia(defs):
    out = []
    for nc, c1, c2 in CORES_GS:
        out.append((f"guarda_sol_{nc}", f"guarda-sol de praia {nc}", lambda c1=c1, c2=c2: guarda_sol(c1, c2), "S",
                    lambda q: [["BlocksPlacement", ""], ["MaterialType", "Fabric"]] if q == (0, 0)
                    else [["IsHigh", ""], ["MaterialType", "Fabric"]]))
    out.append(("quiosque_sape", "quiosque de orla com cobertura de sapê", quiosque, "S", lambda q: props_quiosque(defs, q)))
    return out


def _dep_png(folha_dep: np.ndarray, destino: Path) -> None:
    """Como os DEPTH_*.png do jogo: P com 256 cinzas; transparente onde não há peça."""
    v = np.clip(folha_dep.round(), 0, 254).astype(np.uint8)
    v[folha_dep < 0] = 255
    im = Image.fromarray(v, "P")
    im.putpalette([k for g in range(256) for k in (g, g, g)])
    im.save(destino, transparency=255, optimize=True)


def folha(nome: str, lista, saida: Path, so: str | None = None) -> dict:
    pecas, cels, deps, conjuntos, contornos = [], [], [], [], []
    for chave, desc, f, lado, props in lista:
        if so and so not in chave:
            continue
        quads = f().virar(lado).render_quadrados()
        ordem = sorted(quads, key=lambda q: (q[1], q[0]))
        base = len(pecas)
        partes = {}
        for q in ordem:
            partes[q] = len(pecas)
            extra = f", parte {q[0]},{q[1]}" if len(ordem) > 1 else ""
            pecas.append({"peca": f"{nome}_{len(pecas)}", "nome": f"{chave}_{lado.lower()}" + (f"_{q[0]}{q[1]}" if extra else ""),
                          "descricao": f"{desc}, frente para {lado}{extra}", "props": props(q)})
            cels.append(quads[q][0])
            deps.append(quads[q][1])
        conjuntos.append({"nome": chave, "lado": lado, "pecas": {f"{i},{j}": n for (i, j), n in partes.items()}})
        contornos.append((base, ordem, quads))
        print(nome, chave, lado, len(ordem), flush=True)
    linhas = (len(cels) + 7) // 8
    fl = Image.new("RGBA", (1024, linhas * 256), (0, 0, 0, 0))
    dep = np.full((linhas * 256, 1024), -1.0)
    for n, (im, d) in enumerate(zip(cels, deps)):
        fl.paste(im, ((n % 8) * 128, (n // 8) * 256))
        dep[(n // 8) * 256:(n // 8) * 256 + 256, (n % 8) * 128:(n % 8) * 128 + 128] = d
    # filtro de estilo do jogo (D-46) sem o contorno por peça; o contorno vem do conjunto inteiro
    arr = np.array(estilo_pz.filtrar_folha(fl, "objeto", sem_contorno=set(range(len(cels)))))
    for base, ordem, quads in contornos:
        vis = {q: arr[((base + k) // 8) * 256:((base + k) // 8) * 256 + 256, ((base + k) % 8) * 128:((base + k) % 8) * 128 + 128]
               for k, q in enumerate(ordem)}
        contorno(vis, quads)
    saida.mkdir(parents=True, exist_ok=True)
    Image.fromarray(arr, "RGBA").save(saida / f"{nome}.png")
    _dep_png(dep, saida / f"{nome}_DEPTH.png")
    # móveis para o BuildingEd (orient = costas da peça)
    grupos: dict = {}
    for cj in conjuntos:
        grupos.setdefault(cj["nome"], []).append({"orient": COSTAS[cj["lado"]], "tiles": cj["pecas"]})
    rot = "Kit Brasil - Rua" if nome == "rsb_rua_01" else "Kit Brasil - Praia"
    moveis = [{"grupo": rot, "itens": list(grupos.values())}]
    pecas += [{"peca": f"{nome}_{n}", "props": []} for n in range(len(pecas), linhas * 8)]
    man = {"folha": nome, "tipo": "objeto", "pecas": pecas, "buildingtiles": {}, "bt_nomes_prontos": False,
           "moveis": moveis, "estilo": estilo_pz.ESTILO, "conjuntos": conjuntos}
    (saida / f"{nome}.json").write_text(json.dumps(man, ensure_ascii=False, indent=1), encoding="utf-8")
    return {"folha": nome, "pecas": len(cels)}


if __name__ == "__main__":
    tdefs, saida = Path(sys.argv[2]), Path(sys.argv[3])
    so = sys.argv[4] if len(sys.argv) > 4 else None
    defs = {d["nome"]: d for d in kit_tiles.ler_definicoes(tdefs)}
    print(json.dumps([folha("rsb_rua_01", lista_rua(defs), saida, so), folha("rsb_rua_praia_01", lista_praia(defs), saida, so)],
                     ensure_ascii=False))
