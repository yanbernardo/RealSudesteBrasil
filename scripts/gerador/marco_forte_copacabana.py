"""Forte de Copacabana entrável: RASCUNHO para o usuário aprovar (Etapa 2.4, P4, D-49, D-51).

Real: construção de 1908-1914, ~111 x 75 m na ponta de Copacabana (OpenStreetMap, via 371926003), paredes
externas de 12 m de concreto, cúpula "Duque de Caxias" (2 canhões Krupp de 305 mm), cúpula "André Vidal" (2 de
190 mm) e 2 torres menores de 75 mm; dentro, usina elétrica com 2 geradores, câmaras de tiro, depósitos de
víveres e munição, refeitório, cozinha, alojamentos e sala de curativos (Wikipédia, "Forte de Copacabana").
Fotos (Wikimedia Commons, categoria "Forte de Copacabana"): casco baixo de concreto escuro, arredondado para o
mar; pátio recortado no casco do lado da terra, com fachada caiada de blocos com juntas pretas, ameias e portal
em arco; bandeira em cima do portal; no teto, cúpulas de aço claro com os canhões.

Em jogo: 34 x 22 tiles (a 1:15 seriam 7 x 5). O pátio fica no canto sudoeste, aberto para oeste (terra, como o
real) e para o sul: a fachada branca do portal olha para o SUL, porque a câmera do jogo só mostra faces sul e
leste. O teto é o mirante com os canhões; sobe-se por uma escada no pátio.

Uso (Python do .venv, -X utf8):
  marco_forte_copacabana.py folhas <Tiles/2x> <pasta kits/tiles do rascunho>      paredes e pisos novos
  marco_forte_copacabana.py modelo <pasta> topo|base                               .obj das peças 3D
  marco_forte_copacabana.py folha3d <pasta> <raiz do rascunho> topo|base            folha + pacote do Viewpoint
  marco_forte_copacabana.py tbx <raiz do rascunho> <saída.tbx>
"""
from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path

import numpy as np
from PIL import Image

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
sys.path.insert(0, str(AQUI))
import tbx_mao  # noqa: E402
from tbx_mao import Predio  # noqa: E402

W, H = 34, 22
PAREDES, PISOS = "rsb_paredes_forte_01", "rsb_pisos_forte_01"
PATIO = (0, 16, 10, 6)                    # x, y, largura, fundo
PORTAL = (4, 7)                           # x do corpo do portal (saliente 1 tile para o sul)
CUPULA305, CUPULA190 = (27.0, 8.0), (17.0, 12.0)


def no_casco(x: int, y: int) -> bool:
    """O tile faz parte do forte (casco de concreto ou cômodo)? Reto do lado da terra, redondo no mar."""
    if not (0 <= x < W and 0 <= y < H):
        return False
    px, py, pw, ph = PATIO
    if px <= x < px + pw and py <= y < py + ph:
        return y == py and PORTAL[0] <= x <= PORTAL[1]
    d = abs(y + 0.5 - H / 2) / (H / 2)
    xmax = 19.5 + 14.5 * math.sqrt(max(0.0, 1 - d ** 2.2))
    chanfro = max(0, 3 - y)                                  # quina noroeste cortada
    return chanfro <= x and x + 0.5 <= xmax


# ================================================================ paredes e pisos novos
def folhas(tiles2x: Path, saida: Path) -> None:
    import kit_botequim as kb
    import kit_favela as kf
    import texturas_favela as tf
    PX_M = tf.PX_M

    def casco(seed=301):
        """Concreto velho: faixas da fôrma, manchas de umidade escorrendo, borda de cima gasta e clara."""
        U, Z = tf.grade_parede()
        v = Z / 192
        cor = np.array([142, 138, 128.0]) * (0.88 + 0.2 * tf.fbm(U, v, 4, 5, 4, seed))[..., None]
        cor = cor * (0.95 + 0.1 * tf.fbm(U, v, 30, 30, 3, seed + 1))[..., None]
        faixa = Z / (192 / 5)
        f = faixa - np.floor(faixa)
        junta = np.minimum(f, 1 - f) * 192 / 5 < 0.7
        cor = np.where(junta[..., None], cor * 0.8, cor)
        esc = tf.sstep(0.52, 0.74, tf.fbm(U, v * 0.25, 9, 3, 3, seed + 2)) * (0.35 + 0.65 * v)
        cor = tf.mistura(cor, np.array([74, 72, 66.0]), esc * 0.55)
        topo = Z > 183
        cor = np.where(topo[..., None], np.array([176, 171, 158.0]) * (0.92 + 0.12 * tf.fbm(U, v, 12, 12, 3, seed + 3))[..., None], cor)
        return cor, np.where(junta, -0.8, 0.0) + 0.3 * tf.vn(U, v, 90, 160, seed + 4)

    def caiado(seed=311):
        """Blocos caiados com juntas pretas largas (a fachada do pátio), cornija preta no alto."""
        U, Z = tf.grade_parede()
        m = Z / PX_M
        n = 5
        fz = Z / (178 / n)
        lin = np.floor(fz).astype(np.int64)
        gu = U + 0.5 * (lin % 2)
        fu = gu - np.floor(gu)
        fy = fz - lin
        junta = (np.minimum(fu, 1 - fu) * 63 < 1.25) | (np.minimum(fy, 1 - fy) * 178 / n < 1.45)
        cor = np.array([240, 238, 230.0]) * (0.95 + 0.06 * tf.fbm(U, Z / 192, 6, 8, 4, seed))[..., None]
        cor = np.where(junta[..., None], np.array([44, 42, 40.0]), cor)
        h = np.where(junta, -1.0, 0.2)
        corn = Z > 178
        cor = np.where(corn[..., None], np.array([240, 238, 230.0]), cor)
        filete = (np.abs(Z - 180) < 2.2) | (Z > 189.5)
        cor = np.where(filete[..., None], np.array([44, 42, 40.0]), cor)
        pe = m < 0.16
        cor = np.where(pe[..., None], np.array([120, 116, 108.0]), cor)
        return cor, h

    def interno(seed=321):
        """Cal branca com barra cinza de óleo até 1,2 m (interior de quartel antigo)."""
        U, Z = tf.grade_parede()
        m, v = Z / PX_M, Z / 192
        cor = np.array([222, 218, 206.0]) * (0.95 + 0.07 * tf.fbm(U, v, 5, 6, 4, seed))[..., None]
        barra = np.array([122, 134, 124.0]) * (0.94 + 0.08 * tf.fbm(U, v, 6, 9, 4, seed + 1))[..., None]
        cor = np.where((m < 1.2)[..., None], barra, cor)
        fio = np.abs(m - 1.2) < 0.025
        cor = np.where(fio[..., None], np.array([62, 68, 62.0]), cor)
        cor = np.where((m < 0.1)[..., None], np.array([70, 70, 66.0]), cor)
        return cor, 0.15 * tf.vn(U, v, 60, 120, seed + 2)
    estilos = [("forte_casco", "Forte: casco de concreto velho", casco), ("forte_caiado", "Forte: blocos caiados com juntas pretas (pátio)", caiado),
               ("forte_interno", "Forte: cal branca com barra cinza-esverdeada (interior)", interno)]
    molde = Image.open(tiles2x / "location_community_church_small_01.png").convert("RGBA")      # vão em arco
    ref = kf._celula(molde, 4)
    Lref = np.median(kf._lum(ref)[ref[..., 3] > 200])
    folha = Image.new("RGBA", (1024, 4 * 256))
    pecas = [{"peca": f"{PAREDES}_{i}", "props": []} for i in range(32)]
    ent = {}
    for k, (chave, desc, f) in enumerate(estilos):
        texs, b, papel = kb._iluminar(*f()), (k // 2) * 16 + (k % 2) * 4, {}
        for off, face, prop in kf.PAPEIS:
            i = b + off
            folha.alpha_composite(kf.peca_parede_tex(kf._celula(molde, 4 + off), face, texs, Lref), (i % 8 * 128, i // 8 * 256))
            papel[prop] = i
            props = [["MaterialType", "Stone"], [prop, ""], ["wall", ""]] if prop.startswith("Wall") else [[prop, ""], ["wall", ""]]
            pecas[i] = {"peca": f"{PAREDES}_{i}", "nome": f"{chave} {prop}", "descricao": desc, "props": props}
        nw = papel["WallNW"]
        pecas[nw]["props"] = [["CornerNorthWall", f"{PAREDES}_{papel['WallN']}"], ["CornerWestWall", f"{PAREDES}_{papel['WallW']}"]] + pecas[nw]["props"]
        ent[chave] = {"West": papel["WallW"], "North": papel["WallN"], "NorthWest": nw, "SouthEast": papel["WallSE"], "WestWindow": papel["WindowW"],
                      "NorthWindow": papel["WindowN"], "WestDoor": papel["DoorWallW"], "NorthDoor": papel["DoorWallN"]}
    print(kf._gravar(folha, PAREDES, "parede", pecas, saida, {"exterior_walls": [ent["forte_casco"], ent["forte_caiado"]],
                                                              "interior_walls": [ent["forte_interno"]]}))

    def pedra(preta, seed=331):
        """Pedra portuguesa: pedrinhas irregulares claras; preta = com faixa preta no meio do tile."""
        S, T = tf.grade_piso()
        n = 9
        gs, gt = S * n, T * n
        i, j = np.floor(gs).astype(np.int64), np.floor(gt).astype(np.int64)
        fs, ft = gs - i + 0.22 * (tf._h(i % n, j % n, seed) - 0.5), gt - j + 0.22 * (tf._h(i % n, j % n, seed + 1) - 0.5)
        borda = np.minimum(np.minimum(fs, 1 - fs), np.minimum(ft, 1 - ft))
        cor = np.array([214, 210, 198.0]) * (0.88 + 0.16 * tf._h(i % n, j % n, seed + 2))[..., None]
        if preta == "faixa":
            cor = np.where(((j % n) // 3 == 1)[..., None], np.array([62, 60, 58.0]) * (0.85 + 0.3 * tf._h(i % n, j % n, seed + 3))[..., None], cor)
        elif preta == "faixa_v":
            cor = np.where(((i % n) // 3 == 1)[..., None], np.array([62, 60, 58.0]) * (0.85 + 0.3 * tf._h(i % n, j % n, seed + 3))[..., None], cor)
        junta = borda < 0.09
        return np.where(junta[..., None], cor * 0.72, cor), np.where(junta, -0.6, 0.1)

    def teto(seed=341):
        """Concreto do teto do casco: manchado, com juntas largas a cada tile em um sentido só."""
        S, T = tf.grade_piso()
        cor = np.array([128, 124, 115.0]) * (0.86 + 0.24 * tf.fbm(S, T, 3, 3, 4, seed))[..., None]
        cor = cor * (0.95 + 0.1 * tf.fbm(S, T, 26, 26, 3, seed + 1))[..., None]
        return cor, 0.25 * tf.vn(S, T, 80, 80, seed + 2)
    pf = Image.new("RGBA", (1024, 256))
    pp = []
    for n, (nome, desc, t) in enumerate((("forte_teto", "Forte: concreto do teto do casco", teto()),
                                        ("forte_pedra", "Forte: pedra portuguesa clara", pedra(None)),
                                        ("forte_pedra_faixa", "Forte: pedra portuguesa com faixa preta (leste-oeste)", pedra("faixa")),
                                        ("forte_pedra_faixa_v", "Forte: pedra portuguesa com faixa preta (norte-sul)", pedra("faixa_v")))):
        pf.alpha_composite(kf.peca_piso(t, tiles2x), (n * 128, 0))
        pp.append({"peca": f"{PISOS}_{n}", "nome": nome, "descricao": desc,
                   "props": [["MaterialType", "Stone"], ["diamondFloor", ""], ["solidfloor", ""]]})
    pp += [{"peca": f"{PISOS}_{n}", "props": []} for n in range(4, 8)]
    print(kf._gravar(pf, PISOS, "piso", pp, saida, {"floors": [{"Floor": i} for i in range(4)]}))


# ================================================================ peças 3D
CORES = {"aco": (196, 200, 198), "aco_esc": (150, 154, 152), "cano": (178, 184, 184), "boca": (36, 36, 38),
         "concreto": (150, 146, 136), "concreto_cl": (176, 171, 160), "branco": (246, 244, 238), "preto": (40, 38, 38),
         "verde": (0, 132, 60), "amarelo": (246, 206, 30), "azul": (30, 56, 130), "ferro": (92, 98, 94),
         "oliva": (92, 100, 70), "vermelho": (150, 44, 36)}


def _uv(cor):
    i = list(CORES).index(cor)
    return (i % 4 + 0.5) / 4, 1 - (i // 4 + 0.5) / 4


class Malha:
    def __init__(self):
        self.v, self.f = [], []

    def face(self, pts, cor, fora):
        a, b, c = (np.array(pts[i], float) for i in (0, 1, 2))
        n = np.cross(b - a, c - a)
        if np.linalg.norm(n) < 1e-9 and len(pts) > 3:
            n = np.cross(c - a, np.array(pts[3], float) - a)
        if n @ np.array(fora, float) < 0:
            pts = pts[::-1]
        k = len(self.v)
        self.v += [tuple(float(q) for q in p) for p in pts]
        self.f.append((list(range(k, k + len(pts))), cor))

    def caixa(self, x0, y0, z0, x1, y1, z1, cor):
        c = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
        m = np.mean(c, 0)
        for q in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
            p = [c[i] for i in q]
            self.face(p, cor, np.mean(p, 0) - m)

    def revolucao(self, cx, cy, perfil, cores, lados=32):
        an = [2 * math.pi * k / lados for k in range(lados + 1)]
        P = lambda r, z, a: (cx + r * math.cos(a), cy + r * math.sin(a), z)  # noqa: E731
        for s, ((r0, z0), (r1, z1)) in enumerate(zip(perfil, perfil[1:])):
            for a, b in zip(an, an[1:]):
                m = (a + b) / 2
                fora = (math.cos(m) * (z1 - z0), math.sin(m) * (z1 - z0), r0 - r1)
                pts = [P(r0, z0, a), P(r0, z0, b), P(r1, z1, b), P(r1, z1, a)]
                if r1 < 1e-6:
                    pts = pts[:3]
                self.face(pts, cores[min(s, len(cores) - 1)], fora)

    def cano(self, a, b, r0, r1, cor, lados=14, tampa="boca"):
        a, b = np.array(a, float), np.array(b, float)
        d = (b - a) / np.linalg.norm(b - a)
        s = np.cross(d, [0, 0, 1.0])
        s /= np.linalg.norm(s)
        t = np.cross(s, d)
        an = [2 * math.pi * k / lados for k in range(lados + 1)]
        for p, q in zip(an, an[1:]):
            u, w = math.cos(p) * s + math.sin(p) * t, math.cos(q) * s + math.sin(q) * t
            self.face([a + r0 * u, a + r0 * w, b + r1 * w, b + r1 * u], cor, u + w)
            self.face([b + r1 * u, b + r1 * w, b], cor, d)
            if tampa:
                e = b + d * 0.012
                self.face([e + r1 * 0.62 * u, e + r1 * 0.62 * w, e], tampa, d)

    def gravar(self, pasta: Path, nome: str):
        pasta.mkdir(parents=True, exist_ok=True)
        lin = [f"# {nome} (scripts/gerador/marco_forte_copacabana.py)", f"mtllib {nome}.mtl", f"o {nome}", f"usemtl {nome}"]
        lin += [f"v {x:.5f} {y:.5f} {z:.5f}" for x, y, z in self.v]
        lin += ["vt {:.5f} {:.5f}".format(*_uv(c)) for c in CORES]
        ix = {c: i + 1 for i, c in enumerate(CORES)}
        lin += ["f " + " ".join(f"{i + 1}/{ix[c]}" for i in q) for q, c in self.f]
        (pasta / f"{nome}.obj").write_text("\n".join(lin) + "\n", encoding="utf-8")
        (pasta / f"{nome}.mtl").write_text(f"newmtl {nome}\nKd 1 1 1\nKa .25 .25 .25\nKs 0 0 0\nd 1\nillum 1\nmap_Kd {nome}.png\n", encoding="utf-8")
        im = Image.new("RGB", (4, 4))
        for i, c in enumerate(CORES.values()):
            im.putpixel((i % 4, i // 4), c)
        im.resize((64, 64), Image.NEAREST).save(pasta / f"{nome}.png")


def torre(m: Malha, cx, cy, r, alt, ang, comp, calibre, dois=True):
    """Cúpula encouraçada baixa: gola de concreto, anel, calota de aço com rebites e um ou dois canhões."""
    m.revolucao(cx, cy, [(r + 0.55, 0), (r + 0.42, 0.14), (r + 0.1, 0.16)], ["concreto_cl"])
    m.revolucao(cx, cy, [(r + 0.1, 0.1), (r + 0.1, 0.3), (r, 0.32)], ["aco_esc"])
    n = 9
    perf = [(r * math.cos(math.pi / 2 * k / n), 0.32 + alt * math.sin(math.pi / 2 * k / n)) for k in range(n + 1)]
    perf[-1] = (0.0, perf[-1][1])
    m.revolucao(cx, cy, perf, ["aco"])
    m.revolucao(cx, cy, [(r * 0.2, 0.32 + alt * 0.95), (r * 0.2, 0.32 + alt + 0.12), (0, 0.32 + alt + 0.12)], ["aco_esc"], 16)
    d = np.array([math.cos(ang), math.sin(ang), 0.07])
    lado = np.array([-math.sin(ang), math.cos(ang), 0])
    for s in ((-1, 1) if dois else (0,)):
        a = np.array([cx, cy, 0.32 + alt * 0.42]) + lado * s * r * 0.3 + d * r * 0.6
        m.cano(a, a + d * r * 0.5, calibre * 1.75, calibre * 1.6, "aco_esc", tampa="boca")
        m.cano(a, a + d * comp * 0.55, calibre * 1.25, calibre * 1.1, "cano", tampa=None)
        m.cano(a + d * comp * 0.5, a + d * comp, calibre * 1.0, calibre * 0.85, "cano", tampa=None)
        m.cano(a + d * comp, a + d * (comp + 0.14), calibre * 1.05, calibre * 1.05, "cano")


def ameias(m: Malha, x0, y0, x1, y1, alt=0.34):
    """Mureta caiada com ameias e filete preto, no retângulo fino dado (corre no lado mais comprido)."""
    m.caixa(x0, y0, 0, x1, y1, alt, "branco")
    m.caixa(x0 - 0.02, y0 - 0.02, alt - 0.07, x1 + 0.02, y1 + 0.02, alt - 0.02, "preto")
    ao_x = (x1 - x0) >= (y1 - y0)
    L = (x1 - x0) if ao_x else (y1 - y0)
    n = max(1, round(L / 0.5))
    p = L / n
    for k in range(n):
        a, b = (k + 0.16) * p, (k + 0.84) * p
        if ao_x:
            m.caixa(x0 + a, y0, alt, x0 + b, y1, alt + 0.32, "branco")
        else:
            m.caixa(x0, y0 + a, alt, x1, y0 + b, alt + 0.32, "branco")


def modelo(parte: str) -> Malha:
    """Eixos: X leste, Y sul, Z cima; o tile (x, y) do .tbx tem o centro em (x, y); z = 0 no piso do andar."""
    m = Malha()
    if parte == "topo":
        torre(m, *CUPULA305, 2.55, 1.15, 0.0, 5.0, 0.2)
        torre(m, *CUPULA190, 1.75, 0.85, math.radians(62), 4.2, 0.145)
        torre(m, 12.0, 4.0, 0.8, 0.45, math.radians(-150), 1.5, 0.085, dois=False)
        torre(m, 23.0, 18.0, 0.8, 0.45, math.radians(75), 1.5, 0.085, dois=False)
        for x, y in ((6, 6), (20, 5), (21, 13), (14, 19)):                 # respiros
            m.revolucao(x, y, [(0.3, 0), (0.3, 0.28), (0.38, 0.3), (0.38, 0.4), (0, 0.46)], ["concreto_cl", "concreto_cl", "aco_esc", "aco_esc"], 14)
        yb = PATIO[1] - 0.5                                                 # linha da fachada (borda norte do pátio)
        ameias(m, 1.52, yb - 0.27, PORTAL[0] - 0.5, yb - 0.03)
        ameias(m, PORTAL[1] + 0.5, yb - 0.27, 8.48, yb - 0.03)
        px0, px1 = PORTAL[0] - 0.47, PORTAL[1] + 0.47                       # ático do portal, mais alto
        ameias(m, px0, yb + 0.71, px1, yb + 0.97, 0.72)
        ameias(m, px0, yb + 0.03, px0 + 0.26, yb + 0.69, 0.72)
        ameias(m, px1 - 0.26, yb + 0.03, px1, yb + 0.69, 0.72)
        m.caixa((px0 + px1) / 2 - 0.95, yb + 0.965, 0.2, (px0 + px1) / 2 + 0.95, yb + 0.99, 0.52, "preto")
        xp = PATIO[0] + PATIO[2] - 0.5                                       # lado leste do pátio
        ameias(m, xp + 0.03, yb + 0.03, xp + 0.27, H - 0.55)
        # mastro e bandeira do Brasil
        fx, fy = 6.0, 14.0
        for k in range(9):
            m.revolucao(fx, fy, [(0.05, k * 0.55), (0.05, (k + 1) * 0.55), (0, (k + 1) * 0.55)], ["verde" if k % 2 else "amarelo"], 8)
        m.revolucao(fx, fy, [(0.22, 0), (0.22, 0.3), (0, 0.3)], ["branco"], 10)
        z1, z0, L, e = 4.85, 3.75, 1.65, 0.03
        for s in (1, -1):
            yy = fy + s * 0.012
            P = lambda u, w: (fx + 0.06 + u * L, yy + s * e * 0, z0 + w * (z1 - z0))  # noqa: E731,B023
            m.face([P(0, 0), P(1, 0), P(1, 1), P(0, 1)], "verde", (0, s, 0))
            yy = fy + s * 0.022
            m.face([P(0.08, 0.5), P(0.5, 0.1), P(0.92, 0.5), P(0.5, 0.9)], "amarelo", (0, s, 0))
            yy = fy + s * 0.032
            c = [P(0.5 + 0.175 * math.cos(a), 0.5 + 0.175 * L / (z1 - z0) * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 18)[:-1]]
            m.face(c, "azul", (0, s, 0))
            yy = fy + s * 0.042
            m.face([P(0.335, 0.53), P(0.66, 0.42), P(0.665, 0.48), P(0.335, 0.59)], "branco", (0, s, 0))
    else:                                                                    # base giratória da cúpula de 305 mm
        m.revolucao(0, 0, [(1.42, 0), (1.42, 0.16), (1.2, 0.18), (1.2, 1.0), (1.3, 1.02), (1.3, 1.18), (0.95, 1.2), (0.95, 2.15), (0, 2.2)],
                    ["aco_esc", "aco_esc", "ferro", "aco_esc", "aco_esc", "aco_esc", "ferro", "ferro"], 28)
        for k in range(12):
            a = 2 * math.pi * k / 12
            x, y = 1.21 * math.cos(a), 1.21 * math.sin(a)
            m.caixa(x - 0.05, y - 0.05, 0.18, x + 0.05, y + 0.05, 1.0, "aco_esc")
        for s in (-0.4, 0.4):                                                # culatras
            m.cano((0.5, s, 1.62), (1.38, s, 1.55), 0.24, 0.26, "cano")
        m.revolucao(-0.1, 1.32, [(0.1, 0), (0.1, 0.9), (0, 0.9)], ["vermelho"], 10)
    return m


def folha3d(pasta: Path, raiz: Path, parte: str) -> None:
    import marco_arcos_lapa as AL
    import marco_folha as MF
    nome = f"rsb_forte_{parte}"
    (raiz / "kits" / "tiles").mkdir(parents=True, exist_ok=True)
    MF.RAIZ = raiz
    AL.acender(pasta / "pecas")
    arq = pasta / "pecas" / "pecas.json"
    info = json.loads(arq.read_text(encoding="utf-8"))
    if parte == "topo":                     # só a calota das cúpulas bloqueia (canhão e gola: passa por baixo/por cima)
        sol = []
        for (cx, cy), r in ((CUPULA305, 2.3), (CUPULA190, 1.6), ((12, 4), 0.6), ((23, 18), 0.6)):
            sol += [[x, y] for x in range(W) for y in range(H) if math.hypot(x - cx, y - cy) <= r]
        info["solidos"] = sol + [[6, 14]]
    info["longe"] = False
    arq.write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
    r = MF.montar(pasta / "pecas", pasta / f"{nome}.png", f"{nome}_01", "rsb_marcos")
    print({k: v for k, v in r.items() if k != "escondidas"}, "escondidas", len(r["escondidas"]))


# ================================================================ planta
_BF = None


def oficial(peca: str) -> dict:
    """Móvel do BuildingFurniture.txt oficial que contém a peça: {orient: {"x,y": peça}} (orient = costas, K91)."""
    global _BF
    if _BF is None:
        t = (RAIZ / "ferramentas/knoxmap-1.8.7.2/vendor/PZMappingTools/config/BuildingFurniture.txt").read_text(encoding="utf-8", errors="replace")
        _BF = []
        for bloco in re.split(r"\n\s*furniture\s*\n?\s*\{", t)[1:]:
            o = {}
            for e in re.finditer(r"entry\s*\{([^}]*)\}", bloco):
                ori = re.search(r"orient\s*=\s*(\w+)", e.group(1))
                ts = re.findall(r"(\d+,\d+)\s*=\s*(\S+)", e.group(1))
                if ori and ts and ori.group(1) in "WNES":
                    o.setdefault(ori.group(1), dict(ts))
            _BF.append(o)
    cand = [o for o in _BF if any(peca in ts.values() for ts in o.values())]
    if not cand:
        raise ValueError(f"{peca}: não está no BuildingFurniture.txt")
    return min(cand, key=lambda o: (max(len(t) for t in o.values()), -len(o)))


MOVEIS = {"beliche": "furniture_bedding_01_084", "bau": "furniture_storage_02_028", "armario_mil": "location_military_generic_01_022",
          "caixote": "location_military_generic_01_000", "tambor": "location_military_generic_01_014", "mesa_ref": "furniture_tables_high_01_000",
          "cadeira": "furniture_seating_indoor_02_004", "fogao": "appliances_cooking_01_020", "bancada": "fixtures_counters_01_033",
          "pia": "fixtures_sinks_01_032", "geladeira": "appliances_refrigeration_01_022", "vaso": "fixtures_bathroom_01_000",
          "mictorio": "fixtures_bathroom_01_008", "lavatorio": "fixtures_sinks_01_012", "maca": "furniture_bedding_01_076",
          "gaveteiro": "location_community_medical_01_036", "estante": "furniture_shelving_01_040", "metal": "furniture_shelving_01_024",
          "papelao": "furniture_storage_02_016", "tanque": "industry_02_064", "soro": "location_community_medical_01_048",
          "exame": "location_community_medical_01_000", "lixeira": "trashcontainers_01_020", "lixao": "trashcontainers_01_016"}


def pecas8(folha, b):
    n = lambda i: f"{folha}_{i:03d}"  # noqa: E731
    return {"West": n(b), "North": n(b + 1), "NorthWest": n(b + 2), "SouthEast": n(b + 3), "WestWindow": n(b + 8), "NorthWindow": n(b + 9),
            "WestDoor": n(b + 10), "NorthDoor": n(b + 11)}


def planta(raiz: Path) -> Predio:
    import candelaria_tbx as CD
    import predio_br_tbx as PB
    topo3d = json.loads((raiz / "kits/tiles/rsb_forte_topo_01.json").read_text(encoding="utf-8"))["pecas"]
    base3d = json.loads((raiz / "kits/tiles/rsb_forte_base_01.json").read_text(encoding="utf-8"))["pecas"]
    p = Predio(W, H, 2 + max(d["deslocamento"][2] for d in topo3d))
    E = p.entrada
    ext = E("exterior_walls", pecas8(PAREDES, 0))
    caiado = E("exterior_walls", pecas8(PAREDES, 4))
    inte = E("interior_walls", pecas8(PAREDES, 16))
    portao = E("doors", {"West": CD.ig(64), "North": CD.ig(65), "WestOpen": CD.ig(66), "NorthOpen": CD.ig(67)})
    porta = E("doors", {k: f"fixtures_doors_01_{i:03d}" for k, i in (("West", 32), ("North", 33), ("WestOpen", 34), ("NorthOpen", 35))})
    moldura = E("door_frames", {"West": "fixtures_doors_frames_01_000", "North": "fixtures_doors_frames_01_001"})
    janela = E("windows", {"West": "fixtures_windows_church_018", "North": "fixtures_windows_church_019"})
    escada = E("stairs", {"West1": "fixtures_stairs_01_000", "West2": "fixtures_stairs_01_001", "West3": "fixtures_stairs_01_002",
                          "North1": "fixtures_stairs_01_008", "North2": "fixtures_stairs_01_009", "North3": "fixtures_stairs_01_010"})
    pisos = {k: E("floors", {"Floor": v}) for k, v in (("cimento", "rsb_pisos_favela_01_000"), ("ceramica", "rsb_pisos_casa_01_003"),
                                                      ("xadrez", "rsb_pisos_botequim_01_001"), ("madeira", "floors_interior_tilesandwood_01_040"))}
    forro = E("ceiling", {"Ceiling": "ceilings_01_000"})
    p.attrs = {"ExteriorWall": ext, "ExteriorWallTrim": 0, "Door": porta, "DoorFrame": moldura, "Window": janela, "Curtains": 0, "Shutters": 0,
               "Stairs": escada, "RoofCap": 0, "RoofSlope": 0, "RoofTop": 0, "GrimeWall": 0}
    M = {k: p.movel(k, oficial(v)) for k, v in MOVEIS.items()}
    for k in ("mesa", "cadeira_escritorio"):
        M[k] = p.movel(k, CD.JOGO[k])
    M["banco"] = p.movel("banco", CD.JOGO["banco"])
    M["planta"] = p.movel("planta", PB.JOGO["planta"])
    M["sofa"] = p.movel("sofa", PB.JOGO["sofa"])
    M["quadro"] = p.movel("quadro", {"W": {"0,0": "walls_decoration_01_034"}, "N": {"0,0": "walls_decoration_01_035"}}, "WallFurniture")
    M["relogio"] = p.movel("relogio", {"W": {"0,0": "walls_decoration_01_104"}, "N": {"0,0": "walls_decoration_01_105"}}, "WallFurniture")
    M["interruptor"] = p.movel("interruptor", CD.DE_PAREDE["interruptor"], "WallFurniture")
    M["arandela"] = p.movel("arandela", CD.DE_PAREDE["arandela"], "WallFurniture")

    def sala(nome, cor, piso, *caixas):
        c = p.comodo(nome, cor, inte, pisos[piso], forro)
        for x, y, w, h in caixas:
            p.sala(0, c, x, y, w, h)
    # nomes de cômodo do jogo (catalogo/CATALOGO.md): o loot sai por eles
    sala("lobby", "37 228 228", "cimento", (2, 12, 8, 4), (4, 16, 4, 1))           # guarda, com o portal
    sala("hall", "150 200 220", "cimento", (2, 10, 22, 2))                          # galeria central
    sala("bedroom", "200 180 120", "cimento", (2, 3, 8, 7))                         # alojamento
    sala("bathroom", "60 120 220", "ceramica", (10, 3, 3, 7))
    sala("kitchen", "230 120 120", "ceramica", (13, 5, 4, 5))
    sala("storage", "110 110 110", "cimento", (13, 2, 4, 3))                        # depósito de víveres
    sala("cafeteria", "240 200 120", "xadrez", (17, 2, 7, 8))                       # refeitório
    sala("armystorage", "90 120 70", "cimento", (24, 5, 6, 7))                      # câmara de tiro (305 mm)
    sala("policegunstorage", "60 90 50", "cimento", (24, 12, 5, 5))                 # paiol
    sala("office", "150 90 200", "madeira", (10, 12, 4, 6))                         # comando
    sala("medicaloffice", "200 240 240", "ceramica", (14, 12, 4, 6))                # sala de curativos
    sala("garagestorage", "130 100 70", "cimento", (18, 12, 6, 6))                  # usina elétrica

    # ---- portas
    for x in (5, 6):
        p.porta(0, x, 17, "N", portao, moldura)                                      # portal em arco, duas folhas
    p.porta(0, 5, 12, "N", porta, moldura)                                           # guarda -> galeria
    p.porta(0, 8, 10, "N", porta, moldura)                                           # alojamento
    p.porta(0, 11, 10, "N", porta, moldura)                                          # banheiro
    p.porta(0, 15, 10, "N", porta, moldura)                                          # cozinha
    p.porta(0, 14, 5, "N", porta, moldura)                                           # víveres -> cozinha
    p.porta(0, 17, 8, "W", porta, moldura)                                           # cozinha -> refeitório
    p.porta(0, 20, 10, "N", porta, moldura)                                          # refeitório
    p.porta(0, 24, 10, "W", porta, moldura)                                          # câmara de tiro
    p.porta(0, 28, 12, "N", porta, moldura)                                          # paiol -> câmara
    p.porta(0, 12, 12, "N", porta, moldura)                                          # comando
    p.porta(0, 16, 12, "N", porta, moldura)                                          # curativos
    p.porta(0, 20, 12, "N", porta, moldura)                                          # usina
    for x in (2, 8):
        p.janela(0, x, 16, "N", janela)                                              # janelas em arco da fachada
    p.janela(0, 10, 17, "W", janela)                                                 # comando, para o pátio

    # ---- fachada caiada (no lugar da parede externa) e casco de concreto em volta
    for x in range(2, 10):
        if not PORTAL[0] <= x <= PORTAL[1]:
            p.parede(0, x, 16, "N", 1, caiado, inte)
    for x in range(PORTAL[0], PORTAL[1] + 1):
        p.parede(0, x, 17, "N", 1, caiado, inte)
    p.parede(0, PORTAL[0], 16, "W", 1, caiado, inte)
    p.parede(0, PORTAL[1] + 1, 16, "W", 1, caiado, inte)
    for y in range(16, H):
        if no_casco(10, y):
            p.parede(0, 10, y, "W", 1, caiado, inte if y < 18 else ext)
    g = p.niveis[0]["grade"]
    sala_em = lambda x, y: 0 <= x < W and 0 <= y < H and g[y][x]  # noqa: E731
    for x in range(W + 1):
        for y in range(H + 1):
            for borda, viz in (("N", (x, y - 1)), ("W", (x - 1, y))):
                a, b = no_casco(x, y), no_casco(*viz)
                if a != b and not sala_em(x, y) and not sala_em(*viz) and not (borda == "W" and x == 10 and y >= 16):
                    p.parede(0, x, y, borda, 1, ext, ext)
    # ---- chão do miolo do casco (fechado), teto do forte = mirante, pátio de pedra portuguesa
    for x in range(W):
        for y in range(H):
            if no_casco(x, y):
                if not g[y][x]:
                    p.peca_chao(0, x, y, f"{PISOS}_000")
                p.peca_chao(1, x, y, f"{PISOS}_000")
    px, py, pw, ph = PATIO
    for x in range(px, px + pw):
        for y in range(py, py + ph):
            if not no_casco(x, y):
                borda_h, borda_v = y in (H - 1,), x in (0,)
                n = 2 if borda_h else 3 if borda_v or x in (4, 7) else 1
                p.peca_chao(0, x, y, f"{PISOS}_{n:03d}")
    p.escada(0, 9, 16, "N", escada)                                                  # pátio -> teto (pé em y = 19)

    def mob(nome, x, y, o):
        p.mob(0, M[nome], x, y, o)
    # ---- guarda: balcão de identificação, bancos, armários
    mob("mesa", 2, 13, "W");
    mob("banco", 9, 13, "E"); mob("relogio", 7, 12, "N"); mob("quadro", 3, 12, "N"); mob("planta", 2, 12, "N")
    mob("lixeira", 9, 12, "E")
    # ---- alojamento: beliches na parede norte e na oeste, baú ao lado, armários no leste
    for x in (2, 4, 6):
        mob("beliche", x, 3, "N")
    mob("beliche", 2, 7, "W")
    for x in (3, 5, 7):
        mob("bau", x, 3, "N")
    for y in (4, 5, 6, 7):
        mob("armario_mil", 9, y, "E")
    # ---- banheiro
    for y in (4, 6):
        mob("vaso", 12, y, "E")
    mob("mictorio", 10, 4, "W"); mob("mictorio", 10, 5, "W")
    mob("lavatorio", 10, 7, "W"); mob("lavatorio", 10, 8, "W")
    # ---- cozinha e víveres
    mob("fogao", 13, 6, "W"); mob("bancada", 13, 7, "W"); mob("pia", 13, 8, "W"); mob("geladeira", 16, 5, "N"); mob("lixao", 13, 9, "W")
    for x in (15, 16):
        mob("caixote", x, 2, "N")
    mob("papelao", 13, 2, "W"); mob("papelao", 16, 4, "E")
    # ---- refeitório: duas mesas compridas com cadeiras dos dois lados
    for y in (3, 6):
        for x in (18, 21):
            mob("mesa_ref", x, y, "W")
        for x in (18, 19, 21, 22):
            mob("cadeira", x, y - 1, "N"); mob("cadeira", x, y + 1, "S")
    mob("lixeira", 23, 9, "E"); mob("relogio", 20, 2, "N"); mob("quadro", 17, 4, "W")
    # ---- câmara de tiro: base giratória, granadas encaixotadas
    for d in base3d:
        i, j, k = d["deslocamento"]
        p.pintar(k, 27 + i, 8 + j, d["peca"][: d["peca"].rfind("_")] + f"_{int(d['peca'].rsplit('_', 1)[1]):03d}")
    for y in (5, 6):
        mob("caixote", 24, y, "W")
    # ---- paiol
    for x in (24, 25, 26):
        mob("caixote", x, 16, "S")
    for y in (13, 14, 15):
        mob("armario_mil", 24, y, "W")
    mob("caixote", 28, 16, "S"); mob("metal", 28, 14, "E")
    # ---- comando: mesa com a cadeira atrás, estantes, armário
    mob("mesa", 11, 15, "N"); mob("cadeira_escritorio", 11, 14, "N")
    mob("estante", 10, 13, "W"); mob("estante", 10, 16, "W"); mob("lixeira", 13, 17, "S"); mob("armario_mil", 13, 13, "E")
    mob("planta", 10, 12, "N"); mob("quadro", 10, 15, "W")
    # ---- curativos: duas macas com soro, mesa de exame, armário de remédios
    mob("maca", 14, 14, "W"); mob("maca", 14, 16, "W"); mob("soro", 14, 15, "W"); mob("soro", 14, 17, "W")
    mob("gaveteiro", 17, 14, "E"); mob("gaveteiro", 17, 15, "E"); mob("lavatorio", 17, 16, "E"); mob("lixeira", 17, 17, "E")
    mob("relogio", 14, 13, "W")
    # ---- usina: tanque de óleo dos geradores, tambores, bancada de oficina
    mob("tanque", 19, 16, "S")
    mob("tambor", 18, 13, "W"); mob("tambor", 18, 14, "W")
    mob("bancada", 23, 13, "E"); mob("bancada", 23, 14, "E")
    # ---- interruptor em cada cômodo (tbx_mao acerta a ponta) e arandelas na galeria
    for x, y, d in ((3, 12, "N"), (2, 10, "W"), (9, 9, "E"), (10, 9, "W"), (13, 5, "W"), (13, 3, "W"), (17, 5, "W"), (24, 9, "W"), (26, 12, "N"),
                    (10, 12, "N"), (14, 12, "N"), (18, 12, "N")):
        p.mob(0, M["interruptor"], x, y, d)
    for x in (9, 18):
        p.mob(0, M["arandela"], x, 10, "N")
    # ---- teto: cúpulas, ameias, bandeira
    for d in topo3d:
        i, j, k = d["deslocamento"]
        if 0 <= i <= W and 0 <= j <= H:
            f, n = d["peca"].rsplit("_", 1)
            p.pintar(1 + k, i, j, f"{f}_{int(n):03d}")
        else:
            print("fora do prédio:", d["deslocamento"])
    return p


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "folhas":
        folhas(Path(a[1]), Path(a[2]))
    elif a[0] == "modelo":
        mm = modelo(a[2])
        mm.gravar(Path(a[1]), f"rsb_forte_{a[2]}")
        print(a[2], len(mm.v), "vértices")
    elif a[0] == "folha3d":
        folha3d(Path(a[1]), Path(a[2]), a[3])
    else:
        pr = planta(Path(a[1]))
        Path(a[2]).write_text(pr.texto(), encoding="utf-8")
        print("gravado", a[2], len(pr.comodos), "cômodos,", len(pr.niveis), "níveis")
