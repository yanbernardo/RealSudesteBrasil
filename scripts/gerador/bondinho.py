"""Bondinho do Pão de Açúcar como cenário (D-28; pedido do usuário em 04/12/2026: "no isométrico e no
3D", só visual, sem embarcar). Monta o modelo 3D (.obj) de estações, cabos e cabines, para depois ser
repartido em peças de 1 tile x 1 andar como o Cristo (scripts/blender/marco_pecas.py e
scripts/gerador/marco_folha.py) e carimbado no mapa pelo marcos.py (marco "cenario").

Por que descontar o relevo: o Viewpoint levanta cada peça de pacote inteira pela altura do relevo no
pé dela (mesh_vertex.glsl: reliefUpright com o pé do modelo; só os 0,25 de baixo acompanham o chão).
O cabo, no 3D, precisa ficar reto entre as estações, por cima do morro e do mar. Então cada pedaço
que cai num tile é baixado pela altura do relevo no centro daquele tile: no jogo o Viewpoint devolve
a mesma altura e o cabo fica no lugar certo. Os pedaços de cada tile são cortados na borda do tile
antes de baixar (cada tile tem o seu desconto). No isométrico (chão plano) o cabo aparece no ar, mais
alto sobre o mar e o vale, e as estações de cima ficam no chão, nos topos fechados pelo
morro_visual.py.

Cabines cabem num tile só (descontadas por inteiro, sem se partir); estações têm 3 x 3 tiles e sobem
cada coluna do chão do tile até o piso da estação (no topo mais alto dos 9 tiles).

Tamanhos acima da escala (D-51): na escala 1:15 a cabine real (~4 m) teria 0,27 tile e sumiria.

Escala vertical: o relevo, em quadrados, é a altura real / relevo.ESCALA (Height padrão 0,5 do
Viewpoint). Com outro Height, o cabo fica um pouco fora das estações.

Uso (Python do .venv do KnoxMap, -I -X utf8):
  bondinho.py <config do mapa .json> <pasta lots> <saída: pasta> [--figura]
Grava <saída>/rsb_bondinho.obj, .mtl, .png (paleta) e bondinho.json (posições e alturas).
Depois: marco_pecas.py <saída>/rsb_bondinho.obj <saída>/rsb_bondinho.png <pasta peças> rsb_bondinho N
"""
from __future__ import annotations

import argparse
import json
import math
import shutil
import sys
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
sys.path.insert(0, str(AQUI))
sys.path.insert(0, str(AQUI.parent))
import grade  # noqa: E402
import morro_visual as MV  # noqa: E402

ANDAR = math.sqrt(6)
NOME = "rsb_bondinho"

# estações (lat, lon reais) e onde procurar o topo do relevo em volta (tiles); a 1ª é o centro do marco
# Pedido do usuário (05/12/2026): sem a estação da Praia Vermelha (e sem a favela ao lado); só a
# ligação entre os dois morros.
ESTACOES = [
    {"nome": "Morro da Urca", "lat": -22.95218, "lon": -43.16330, "busca": 7},
    {"nome": "Pão de Açúcar", "lat": -22.94880, "lon": -43.15570, "busca": 5},
]
MEIO = 1            # estação de (2 * MEIO + 1)² tiles
ALTURA_EST = 2.2    # quadrados do piso ao teto da estação (um pouco menos que 1 andar)
TETO = 0.3
CABO_ALT = 1.7      # altura do cabo na estação (acima do piso)
CABO_ESP = 0.35     # metade da distância entre os dois cabos (tiles)
CABO_R = 0.05       # meia espessura do cabo
FLECHA = 0.035      # barriga do cabo: fração do comprimento do vão
CABINE = (0.8, 0.65, 0.8)   # comprimento (ao longo do cabo), largura, altura
FOLGA_MIN = 2.0       # o cabo passa pelo menos isto (quadrados) acima do chão fora das estações
BASE_ISO = 0.15       # piso das estações acima do chão no isométrico (e mínimo no 3D)
CABINE_DESCE = 0.9  # do cabo ao teto da cabine
CABINES_T = [(0.35, 0.65)]   # onde ficam as duas cabines de cada vão (fração do vão);
#  no 1º vão a encosta da Urca sobe perto do cabo: cabines mais perto da praia

# paleta (u, v no centro de cada pixel de uma imagem 4 x 2)
CORES = {"cabo": (38, 38, 42), "parede": (226, 222, 212), "teto": (128, 128, 132), "base": (150, 140, 128),
         "vidro": (150, 188, 205), "moldura": (232, 160, 40), "carro": (85, 85, 92), "janela": (70, 90, 105)}


def _uv(cor: str) -> tuple[float, float]:
    i = list(CORES).index(cor)
    return ((i % 4) + 0.5) / 4, 1 - ((i // 4) + 0.5) / 2


class Malha:
    def __init__(self):
        self.v: list[tuple[float, float, float]] = []
        self.f: list[tuple[list[int], str]] = []

    def caixa(self, x0, y0, z0, x1, y1, z1, cor):
        """Caixa alinhada aos eixos (coordenadas do modelo)."""
        b = len(self.v)
        for z in (z0, z1):
            for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
                self.v.append((x, y, z))
        for q in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
            self.f.append(([b + i for i in q], cor))

    def tubo(self, a, c, r, cor):
        """Barra de seção quadrada de a até c (pontos do modelo), meia espessura r."""
        a, c = np.array(a, float), np.array(c, float)
        d = c - a
        n = np.linalg.norm(d)
        if n < 1e-6:
            return
        d /= n
        up = np.array([0, 0, 1.0]) if abs(d[2]) < 0.9 else np.array([1.0, 0, 0])
        s = np.cross(d, up)
        s /= np.linalg.norm(s)
        t = np.cross(s, d)
        b = len(self.v)
        for p in (a, c):
            for u, w in ((1, 1), (-1, 1), (-1, -1), (1, -1)):
                self.v.append(tuple(p + r * (u * s + w * t)))
        for q in ((0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (0, 3, 2, 1), (4, 5, 6, 7)):
            self.f.append(([b + i for i in q], cor))

    def gravar(self, pasta: Path, nome: str = NOME) -> None:
        pasta.mkdir(parents=True, exist_ok=True)
        lin = [f"# {NOME}: bondinho do Pão de Açúcar (scripts/gerador/bondinho.py)",
               "# X leste, Y sul, Z para cima; 1.0 = 1 tile; origem no centro do tile da 1a estação",
               f"mtllib {NOME}.mtl", f"o {NOME}", f"usemtl {NOME}"]
        lin += [f"v {x:.5f} {y:.5f} {z:.5f}" for x, y, z in self.v]
        lin += [f"vt {u:.5f} {v:.5f}" for u, v in (_uv(c) for c in CORES)]
        idx = {c: i + 1 for i, c in enumerate(CORES)}
        lin += ["f " + " ".join(f"{i + 1}/{idx[cor]}" for i in q) for q, cor in self.f]
        (pasta / f"{nome}.obj").write_text("\n".join(lin) + "\n", encoding="utf-8")
        (pasta / f"{NOME}.mtl").write_text(f"newmtl {NOME}\nKd 1 1 1\nKa .25 .25 .25\nKs 0 0 0\nd 1\nillum 1\n"
                                          f"map_Kd {NOME}.png\n", encoding="utf-8")
        from PIL import Image
        img = Image.new("RGB", (4, 2))
        for i, c in enumerate(CORES.values()):
            img.putpixel((i % 4, i // 4), c)
        # o Viewpoint e o Blender filtram a textura: cada cor vira um bloco de 16 x 16
        img.resize((64, 32), Image.NEAREST).save(pasta / f"{NOME}.png")


def montar(lots: Path, cfg: dict, saida: Path) -> dict:
    """Grava duas versões do mesmo bondinho (mesmos tiles, alturas diferentes nos cabos):
    - rsb_bondinho.obj (desenho isométrico): o cabo desconta o relevo de forma suave (altura do relevo
      em cada ponto), então no isométrico ele sai como uma linha contínua, sem degraus;
    - rsb_bondinho_3d.obj (Viewpoint): cada pedaço desconta o relevo do centro do seu tile, que é o que
      o Viewpoint devolve; no 3D o cabo fica reto entre as estações.
    Estações e cabines são iguais nas duas. modelos_3d() troca os .obj das peças pela versão 3D."""
    caixa = [69830, 65960, 69990, 66070]
    H = MV.alturas(lots, cfg, caixa)

    def T(tx: int, ty: int) -> float:
        """Altura no jogo (quadrados) no centro do tile (tx, ty)."""
        return float(H[ty - caixa[1], tx - caixa[0]])

    def Tsuave(wx: float, wy: float) -> float:
        """Altura do relevo num ponto qualquer (interpola entre os centros dos tiles)."""
        gx, gy = wx - 0.5 - caixa[0], wy - 0.5 - caixa[1]
        i0, j0 = math.floor(gx), math.floor(gy)
        fx, fy = gx - i0, gy - j0
        a, b = H[j0, i0], H[j0, i0 + 1]
        c, d = H[j0 + 1, i0], H[j0 + 1, i0 + 1]
        return float((a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy)

    # estações: perto do lugar real, num tile alto de onde o cabo não raspa no morro (o vão desce
    # reto, com uma flecha pequena; o morro em volta do topo é arredondado e pode cortar a linha)
    def piso_de(x, y):
        return max(T(x + dx, y + dy) for dx in range(-MEIO, MEIO + 1) for dy in range(-MEIO, MEIO + 1))

    def folga(a, b):
        """Menor altura do cabo (do meio dos dois) sobre o chão, fora das estações."""
        (xa, ya, pa), (xb, yb, pb) = a, b
        L = math.hypot(xb - xa, yb - ya)
        menor = 1e9
        for t in np.linspace(0, 1, int(L * 6) + 2):
            x, y = xa + 0.5 + (xb - xa) * t, ya + 0.5 + (yb - ya) * t
            tx, ty = math.floor(x), math.floor(y)
            if max(abs(tx - xa), abs(ty - ya)) <= MEIO or max(abs(tx - xb), abs(ty - yb)) <= MEIO:
                continue
            z = pa + CABO_ALT + (pb - pa) * t - 4 * FLECHA * L * t * (1 - t)
            menor = min(menor, z - T(tx, ty))
        return menor

    lugar = [tuple(int(round(v)) for v in grade.latlon_para_tile(e["lat"], e["lon"])) for e in ESTACOES]
    pos = [(x, y, piso_de(x, y)) for x, y in lugar]
    for _volta in range(3):                         # cada estação olha os vãos dos dois lados
        for i, e in enumerate(ESTACOES):
            x, y = lugar[i]
            r = e["busca"]
            melhor = None
            for dx in range(-r, r + 1):
                for dy in range(-r, r + 1):
                    c = (x + dx, y + dy, piso_de(x + dx, y + dy))
                    f = min(folga(pos[i - 1], c) if i > 0 else 1e9, folga(c, pos[i + 1]) if i < len(pos) - 1 else 1e9)
                    nota = (min(f, FOLGA_MIN), T(c[0], c[1]))   # folga mínima garantida, depois o mais alto
                    if melhor is None or nota > melhor[0]:
                        melhor = (nota, c)
            pos[i] = melhor[1]
    est = [{"nome": e["nome"], "tile": [x, y], "piso": round(pz, 2)} for e, (x, y, pz) in zip(ESTACOES, pos)]
    folgas = [round(folga(pos[i], pos[i + 1]), 2) for i in range(len(pos) - 1)]
    ax, ay = est[0]["tile"]

    def mod(wx: float, wy: float) -> tuple[float, float]:
        """Mundo (tile x vai de x a x+1) -> modelo (origem no centro do tile da 1ª estação)."""
        return wx - (ax + 0.5), wy - (ay + 0.5)

    iso, m3d = Malha(), Malha()
    ambas = (iso, m3d)
    # ---------------------------------------------------------------- estações
    # bloco cheio em cada tile (sem frestas entre os tiles), faixa de janelas nos tiles da borda,
    # teto com beiral; cada coluna sobe do chão do seu tile até o piso
    # K88 (usuário, 05/12/2026: "estações aparecendo bugadas"): cada estação é um prédio inteiro (não mais
    # uma coluna por tile). No 3D, base de pedra que entra no morro até abaixo do chão mais baixo do pé,
    # corpo branco, faixa de janelas, boca escura do lado do cabo e laje com beiral. As alturas do 3D são
    # as de verdade (o addon rsb-marcos do Viewpoint desenha o bondinho inteiro de uma vez).
    for i, e in enumerate(est):
        x, y = e["tile"]
        outro = est[1 - i] if len(est) > 1 else e
        dx_c, dy_c = outro["tile"][0] - x, outro["tile"][1] - y
        x0, y0 = mod(x - MEIO, y - MEIO)
        x1, y1 = mod(x + MEIO + 1, y + MEIO + 1)
        chao = min(T(x + dx, y + dy) for dx in range(-MEIO, MEIO + 1) for dy in range(-MEIO, MEIO + 1))
        for M, base, p0 in ((m3d, chao - 1.0, e["piso"]), (iso, 0.0, BASE_ISO)):
            tp = p0 + ALTURA_EST
            M.caixa(x0 - 0.06, y0 - 0.06, base, x1 + 0.06, y1 + 0.06, p0, "base")
            M.caixa(x0 + 0.08, y0 + 0.08, p0, x1 - 0.08, y1 - 0.08, tp, "parede")
            ex = 0.03
            M.caixa(x0 + 0.08 - ex, y0 + 0.08 - ex, p0 + 0.75, x1 - 0.08 + ex, y1 - 0.08 + ex, p0 + 1.55, "janela")
            # boca do cabo, no lado que olha para a outra estação
            cx_m, cy_m = mod(x + 0.5, y + 0.5)
            if abs(dx_c) >= abs(dy_c):
                xf = x1 - 0.08 if dx_c > 0 else x0 + 0.08
                M.caixa(xf - 0.05, cy_m - 0.6, p0 + 0.35, xf + 0.05, cy_m + 0.6, tp - 0.25, "carro")
            else:
                yf = y1 - 0.08 if dy_c > 0 else y0 + 0.08
                M.caixa(cx_m - 0.6, yf - 0.05, p0 + 0.35, cx_m + 0.6, yf + 0.05, tp - 0.25, "carro")
            M.caixa(x0 - 0.2, y0 - 0.2, tp, x1 + 0.2, y1 + 0.2, tp + TETO, "teto")
            M.caixa(x0 + 0.5, y0 + 0.5, tp + TETO, x1 - 0.5, y1 - 0.5, tp + TETO + 0.35, "teto")
    # ---------------------------------------------------------------- cabos e cabines
    cabines = []
    linhas3d = []
    folga_iso, folga_3d = 1e9, (1e9,)
    for i in range(len(est) - 1):
        a, b = est[i], est[i + 1]
        pa = np.array([a["tile"][0] + 0.5, a["tile"][1] + 0.5, a["piso"] + CABO_ALT])
        pb = np.array([b["tile"][0] + 0.5, b["tile"][1] + 0.5, b["piso"] + CABO_ALT])
        d = pb[:2] - pa[:2]
        L = float(np.linalg.norm(d))
        lado = np.array([-d[1], d[0]]) / L
        for k, sinal in enumerate((-1, 1)):
            off = lado * CABO_ESP * sinal

            def ponto(t):
                p = pa + (pb - pa) * t
                p[:2] += off
                p[2] -= 4 * FLECHA * L * t * (1 - t)
                return p
            # pontos: muitos ao longo do vão + todo cruzamento com a borda de um tile
            ts = set(np.linspace(0, 1, int(L * 4) + 2).tolist())
            p0, p1 = ponto(0.0), ponto(1.0)
            for eixo in (0, 1):
                lo, hi = sorted((p0[eixo], p1[eixo]))
                for n in range(math.ceil(lo), math.floor(hi) + 1):
                    if p1[eixo] != p0[eixo]:
                        ts.add((n - p0[eixo]) / (p1[eixo] - p0[eixo]))
            ts = sorted(t for t in ts if 0 <= t <= 1)
            # isométrico: desconta o relevo liso e acerta as pontas nas estações (piso a BASE_ISO)
            ka = a["piso"] - Tsuave(*ponto(0.0)[:2]) - BASE_ISO
            kb = b["piso"] - Tsuave(*ponto(1.0)[:2]) - BASE_ISO

            def ziso(q, t):
                return q[2] - Tsuave(q[0], q[1]) - ((1 - t) * ka + t * kb)
            for t0, t1 in zip(ts, ts[1:]):
                q0, q1 = ponto(t0), ponto(t1)
                meio = ponto((t0 + t1) / 2)
                h = T(math.floor(meio[0]), math.floor(meio[1]))        # tile deste pedaço
                m3d.tubo((*mod(q0[0], q0[1]), q0[2]), (*mod(q1[0], q1[1]), q1[2]), CABO_R, "cabo")
                linhas3d.append(((*mod(q0[0], q0[1]), q0[2]), (*mod(q1[0], q1[1]), q1[2])))
                iso.tubo((*mod(q0[0], q0[1]), ziso(q0, t0)), (*mod(q1[0], q1[1]), ziso(q1, t1)), CABO_R, "cabo")
                folga_iso = min(folga_iso, ziso(meio, (t0 + t1) / 2))
                folga_3d = min(folga_3d, (round(meio[2] - h, 2), math.floor(meio[0]), math.floor(meio[1]), round((t0 + t1) / 2, 3), i))
            # cabine: perto da fração pedida, onde o cabo passa mais perto do centro de um tile
            tc = CABINES_T[i][k]
            melhor = min((abs(ponto(t)[0] % 1 - 0.5) + abs(ponto(t)[1] % 1 - 0.5) + abs(t - tc) * 2, t)
                         for t in np.linspace(tc - 0.08, tc + 0.08, 81))[1]
            c = ponto(melhor)
            tx, ty = math.floor(c[0]), math.floor(c[1])
            cx, cy = mod(tx + 0.5, ty + 0.5)       # cabine no centro do tile, embaixo do cabo
            ang = math.atan2(d[1], d[0])
            cl, cw, ch = CABINE
            ca, sa = math.cos(ang), math.sin(ang)
            for M, h in ((m3d, 0.0), (iso, c[2] - ziso(c, melhor))):
                topo = c[2] - CABINE_DESCE - h
                # caixa da cabine girada ao longo do cabo (cabe no tile: diagonal < 1)
                base = len(M.v)
                for z in (topo - ch, topo):
                    for u, w in ((-cl / 2, -cw / 2), (cl / 2, -cw / 2), (cl / 2, cw / 2), (-cl / 2, cw / 2)):
                        M.v.append((cx + u * ca - w * sa, cy + u * sa + w * ca, z))
                for q in ((0, 3, 2, 1), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
                    M.f.append(([base + j for j in q], "vidro"))
                M.f.append(([base + j for j in (4, 5, 6, 7)], "moldura"))
                M.caixa(cx - 0.3, cy - 0.3, topo - ch - 0.08, cx + 0.3, cy + 0.3, topo - ch, "moldura")
                cm = (*mod(c[0], c[1]), c[2] - h)
                M.tubo((cx, cy, topo), (cm[0], cm[1], cm[2] - 0.1), 0.04, "carro")
                M.caixa(cm[0] - 0.18, cm[1] - 0.18, cm[2] - 0.18, cm[0] + 0.18, cm[1] + 0.18, cm[2] + 0.05, "carro")
            cabines.append({"vao": f"{a['nome']} - {b['nome']}", "tile": [tx, ty],
                            "altura_no_ar": round(c[2] - CABINE_DESCE - ch - T(tx, ty), 1)})
    perfil(est, T, Tsuave, saida / "perfil.png")
    iso.gravar(saida)
    m3d.gravar(saida, f"{NOME}_3d")
    info = {"estacoes": est, "centro_tiles": [ax, ay], "cabines": cabines,
            "chao_centro": round(T(ax, ay), 3), "cabos_3d": [[list(map(lambda v: round(v, 4), a_)),
                                                             list(map(lambda v: round(v, 4), b_))]
                                                            for a_, b_ in linhas3d],
            "cabo_menor_altura": {"isometrico": round(folga_iso, 2), "3d": folga_3d, "vaos": folgas},
            "vertices": len(iso.v), "faces": len(iso.f),
            "altura_max_no_modelo": round(max(v[2] for v in iso.v), 1),
            "andares": math.ceil(max(v[2] for v in iso.v) / ANDAR)}
    (saida / "bondinho.json").write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
    return info


def perfil(est: list[dict], T, Tsuave, arq: Path) -> None:
    """Figura de lado (para conferir e mostrar ao usuário): o morro pelo caminho do bondinho (relevo
    do jogo, em quadrados; 1 quadrado de altura = 1 tile), o cabo, as estações e o mar."""
    from PIL import Image, ImageDraw, ImageFont
    try:
        fonte = ImageFont.truetype("arial.ttf", 15)
    except OSError:
        fonte = ImageFont.load_default()
    pts = []            # (distância, chão, cabo)
    d0 = 0.0
    for i in range(len(est) - 1):
        a, b = est[i], est[i + 1]
        pa = np.array([a["tile"][0] + 0.5, a["tile"][1] + 0.5])
        pb = np.array([b["tile"][0] + 0.5, b["tile"][1] + 0.5])
        L = float(np.linalg.norm(pb - pa))
        for t in np.linspace(0, 1, int(L * 4) + 2):
            x, y = pa + (pb - pa) * t
            z = a["piso"] + CABO_ALT + (b["piso"] - a["piso"]) * t - 4 * FLECHA * L * t * (1 - t)
            pts.append((d0 + L * t, Tsuave(x, y), z))
        d0 += L
    E = 12              # pixels por quadrado (mesma escala na horizontal e na vertical)
    hmax = max(max(c, g) for _d, g, c in pts) + 6
    W, H = int(d0 * E) + 160, int(hmax * E) + 60

    def P(d, z):
        return 40 + d * E, H - 30 - z * E
    im = Image.new("RGB", (W, H), (190, 215, 235))
    dr = ImageDraw.Draw(im)
    dr.polygon([P(0, 0)] + [P(d, g) for d, g, _c in pts] + [P(d0, 0)], fill=(70, 110, 60))
    dr.rectangle([P(-3, 0), P(d0 + 3, -2)], fill=(40, 80, 140))
    dr.line([P(d, c) for d, _g, c in pts], fill=(20, 20, 20), width=3)
    d = 0.0
    for i, e in enumerate(est):
        if i:
            a, b = est[i - 1]["tile"], e["tile"]
            d += math.dist(a, b)
        x0, y0 = P(d - MEIO - 0.5, e["piso"] + ALTURA_EST + TETO)
        x1, y1 = P(d + MEIO + 0.5, e["piso"] - 1)
        dr.rectangle([x0, y0, x1, y1], fill=(150, 150, 140), outline=(40, 40, 40))
        dr.text((x0, y0 - 20), e["nome"], fill=(0, 0, 0), font=fonte)
    dr.text((10, 8), "Bondinho: perfil pelo caminho do cabo (1 quadrado de altura = 1 tile)", fill=(0, 0, 0), font=fonte)
    arq.parent.mkdir(parents=True, exist_ok=True)
    im.save(arq)


def _ler_obj(arq: Path):
    vs, faces = [], []
    vts = []
    for ln in arq.read_text(encoding="utf-8").splitlines():
        if ln.startswith("v "):
            vs.append(tuple(float(c) for c in ln.split()[1:4]))
        elif ln.startswith("vt "):
            vts.append(tuple(float(c) for c in ln.split()[1:3]))
        elif ln.startswith("f "):
            faces.append([tuple(int(c) for c in t.split("/")[:2]) for t in ln.split()[1:]])
    return vs, vts, faces


def modelos_3d(saida: Path, pecas: Path) -> dict:
    """Troca os .obj das peças (pecas/modelos, do marco_pecas.py com a versão isométrica) pela versão
    3D: toda a geometria 3D de uma coluna de tile vai para a peça mais baixa dessa coluna (as alturas
    contadas do chão do andar dela; o Viewpoint levanta a peça inteira pelo relevo do pé), e as outras
    peças da coluna ficam com um triângulo minúsculo escondido (o Viewpoint precisa de um modelo para
    cada peça, K50)."""
    info = json.loads((pecas / "pecas.json").read_text(encoding="utf-8"))
    vs, vts, faces = _ler_obj(saida / f"{NOME}_3d.obj")
    coluna: dict[tuple[int, int], list] = {}
    for f in faces:
        cx = sum(vs[i - 1][0] for i, _t in f) / len(f)
        cy = sum(vs[i - 1][1] for i, _t in f) / len(f)
        coluna.setdefault((math.floor(cx + 0.5), math.floor(cy + 0.5)), []).append(f)
    dono: dict[tuple[int, int], dict] = {}
    for p in info["pecas"]:
        c = (p["i"], p["j"])
        if c not in dono or p["k"] < dono[c]["k"]:
            dono[c] = p
    sem_peca = sorted(c for c in coluna if c not in dono)
    for p in info["pecas"]:
        c = (p["i"], p["j"])
        base = (p["i"], p["j"], p["k"] * ANDAR)
        lin = [f"# {NOME}_{p['n']} (versão 3D, scripts/gerador/bondinho.py): tile {p['i']:+d},{p['j']:+d}, andar {p['k']}",
               f"mtllib {NOME}.mtl", f"o {NOME}_{p['n']}", f"usemtl {NOME}"]
        lista = []   # K88: no Viewpoint o addon rsb-marcos desenha o bondinho inteiro; as peças ficam vazias
        if not lista:
            # triângulo minúsculo, por dentro do cabo/telhado
            lin += ["v 0 0 0.5", "v 0.001 0 0.5", "v 0 0.001 0.5", "vt 0.125 0.75", "vn 0 0 1", "f 1/1/1 2/1/1 3/1/1"]
        else:
            usados, vn = {}, []
            corpo = []
            for f in lista:
                pts = [np.array(vs[i - 1]) for i, _t in f]
                n = np.cross(pts[1] - pts[0], pts[2] - pts[0])
                n = n / (np.linalg.norm(n) or 1)
                vn.append(n)
                ids = []
                for i, t in f:
                    if i not in usados:
                        usados[i] = len(usados) + 1
                    ids.append(f"{usados[i]}/{t}/{len(vn)}")
                corpo.append("f " + " ".join(ids))
            orden = sorted(usados, key=usados.get)
            lin += [f"v {vs[i - 1][0] - base[0]:.5f} {vs[i - 1][1] - base[1]:.5f} {vs[i - 1][2] - base[2]:.5f}" for i in orden]
            lin += [f"vt {u:.5f} {v:.5f}" for u, v in vts]
            lin += [f"vn {n[0]:.4f} {n[1]:.4f} {n[2]:.4f}" for n in vn]
            lin += corpo
        (pecas / "modelos" / f"{NOME}_{p['n']}.obj").write_text("\n".join(lin) + "\n", encoding="utf-8")
    # só as estações bloqueiam a passagem (o cabo baixo perto delas não); sem coluna de longe (K61)
    b = json.loads((saida / "bondinho.json").read_text(encoding="utf-8"))
    ax, ay = b["centro_tiles"]
    info["solidos"] = sorted([e["tile"][0] - ax + dx, e["tile"][1] - ay + dy] for e in b["estacoes"]
                             for dx in range(-MEIO, MEIO + 1) for dy in range(-MEIO, MEIO + 1))
    info["longe"] = "addon"
    (pecas / "pecas.json").write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
    # K88: o bondinho inteiro, com as alturas de verdade, para o addon rsb-marcos (scripts/addon_marcos.py)
    vp = RAIZ / "kits" / "viewpoint" / "rsb_marcos"
    shutil.copy2(saida / f"{NOME}_3d.obj", vp / f"addon_{NOME}.obj")
    (vp / f"addon_{NOME}.json").write_text(json.dumps(
        {"centro_tiles": b["centro_tiles"], "chao_centro": b["chao_centro"], "cabos": b["cabos_3d"]},
        ensure_ascii=False), encoding="utf-8")
    return {"pecas": len(info["pecas"]), "colunas": len(coluna), "colunas_sem_peca": sem_peca,
            "solidos": len(info["solidos"])}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("config", type=Path)
    ap.add_argument("lots", type=Path)
    ap.add_argument("saida", type=Path)
    ap.add_argument("--modelos3d", type=Path, help="pasta do marco_pecas.py: troca os .obj das peças pela versão 3D")
    a = ap.parse_args()
    if a.modelos3d:
        print(json.dumps(modelos_3d(a.saida, a.modelos3d), ensure_ascii=False))
    else:
        cfg = json.loads(a.config.read_text(encoding="utf-8"))
        print(json.dumps(montar(a.lots, cfg, a.saida), ensure_ascii=False, indent=1))
