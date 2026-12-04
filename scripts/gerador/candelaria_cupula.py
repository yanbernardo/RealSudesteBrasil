"""Cúpula e coroamento das torres da Igreja da Candelária (pedido do usuário, 04/12/2026).

O prédio é entrável e feito como os do jogo (`candelaria_tbx.py`); só o que fica ACIMA do telhado é
modelo 3D: a cúpula (tambor com janelas e colunas, cúpula com nervuras, lanterna e cruz) e, em cada
torre, o campanário com aberturas em arco e o bulbo com lanterna e cruz. Como o Cristo e o bondinho,
o modelo é repartido em peças de 1 tile x 1 andar (`scripts/blender/marco_pecas.py`) e vira a folha
`rsb_cupula_candelaria_01` + modelos do Viewpoint (`marco_folha.py`); as peças são pintadas no .tbx
(camada Furniture, no tile e no andar delas), então andam junto com o prédio.

Eixos: X leste, Y sul, Z para cima; 1.0 = 1 tile; um andar = raiz(6). A origem (0, 0) é o centro do
tile 0 do marco_pecas; o centro da cúpula fica em (-0.5, -0.5), na quina entre 4 tiles, que no .tbx é
o centro do cruzeiro. Z = 0 é o chão do andar onde a cúpula começa (em cima do telhado da nave).

Uso: python -I -X utf8 candelaria_cupula.py <pasta de saída> [planta.json do candelaria_tbx]
Grava rsb_cupula_candelaria.obj, .mtl e .png (paleta).
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np

NOME = "rsb_cupula_candelaria"
ANDAR = math.sqrt(6)
# a luz do Blender escurece ~25%: cores mais claras que a pedra das paredes (kit_candelaria.cantaria)
CORES = {"pedra": (252, 248, 236), "pedra_esc": (222, 218, 206), "cupula": (238, 240, 236),
         "nervura": (255, 254, 248), "vao": (52, 54, 62), "cruz": (70, 66, 58), "dourado": (220, 182, 92),
         "telhado": (214, 218, 216)}

# posições (em relação ao centro da cúpula) e alturas, gravadas pelo candelaria_tbx.py na planta
PADRAO = {"torres": [[-9.5, 27.0], [9.5, 27.0]], "torre_dz": ANDAR, "tambor_r": 4.2}


def _uv(cor: str) -> tuple[float, float]:
    i = list(CORES).index(cor)
    return ((i % 4) + 0.5) / 4, 1 - ((i // 4) + 0.5) / 2


class Malha:
    def __init__(self):
        self.v: list[tuple[float, float, float]] = []
        self.f: list[tuple[list[int], str]] = []

    def caixa(self, x0, y0, z0, x1, y1, z1, cor):
        b = len(self.v)
        for z in (z0, z1):
            for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
                self.v.append((x, y, z))
        for q in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
            self.f.append(([b + i for i in q], cor))

    def caixa_girada(self, cx, cy, ang, meia_l, meia_p, z0, z1, cor, desloc=0.0):
        """Caixa com o lado 'l' tangente ao círculo, girada para o ângulo ang (radianos)."""
        t = np.array([-math.sin(ang), math.cos(ang)])
        n = np.array([math.cos(ang), math.sin(ang)])
        c = np.array([cx, cy]) + n * desloc
        b = len(self.v)
        cantos = [c - t * meia_l - n * meia_p, c + t * meia_l - n * meia_p, c + t * meia_l + n * meia_p,
                  c - t * meia_l + n * meia_p]
        for z in (z0, z1):
            for p in cantos:
                self.v.append((float(p[0]), float(p[1]), z))
        for q in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
            self.f.append(([b + i for i in q], cor))

    def girar_perfil(self, cx, cy, perfil, lados, cores, fechar_topo=True, fase=0.0):
        """Superfície de revolução: perfil = [(r, z)] de baixo para cima; cores = uma por faixa."""
        b = len(self.v)
        angs = [fase + 2 * math.pi * k / lados for k in range(lados)]
        for r, z in perfil:
            for a in angs:
                self.v.append((cx + r * math.cos(a), cy + r * math.sin(a), z))
        for s in range(len(perfil) - 1):
            for k in range(lados):
                k2 = (k + 1) % lados
                q = [b + s * lados + k, b + s * lados + k2, b + (s + 1) * lados + k2, b + (s + 1) * lados + k]
                self.f.append((q, cores[min(s, len(cores) - 1)]))
        if fechar_topo and perfil[-1][0] > 1e-6:
            top = len(perfil) - 1
            self.v.append((cx, cy, perfil[-1][1]))
            c = len(self.v) - 1
            for k in range(lados):
                self.f.append(([b + top * lados + k, b + top * lados + (k + 1) % lados, c], cores[-1]))
        # fundo fechado (não aparece, mas evita buracos no 3D)
        self.v.append((cx, cy, perfil[0][1]))
        c = len(self.v) - 1
        for k in range(lados):
            self.f.append(([b + (k + 1) % lados, b + k, c], cores[0]))

    def tubo(self, a, c, r, cor):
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
                self.v.append(tuple(float(x) for x in p + r * (u * s + w * t)))
        for q in ((0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (0, 3, 2, 1), (4, 5, 6, 7)):
            self.f.append(([b + i for i in q], cor))

    def gravar(self, pasta: Path) -> None:
        pasta.mkdir(parents=True, exist_ok=True)
        lin = [f"# {NOME}: cúpula e torres da Candelária (scripts/gerador/candelaria_cupula.py)",
               "# X leste, Y sul, Z para cima; 1.0 = 1 tile", f"mtllib {NOME}.mtl", f"o {NOME}", f"usemtl {NOME}"]
        lin += [f"v {x:.5f} {y:.5f} {z:.5f}" for x, y, z in self.v]
        lin += [f"vt {u:.5f} {v:.5f}" for u, v in (_uv(c) for c in CORES)]
        idx = {c: i + 1 for i, c in enumerate(CORES)}
        lin += ["f " + " ".join(f"{i + 1}/{idx[cor]}" for i in q) for q, cor in self.f]
        (pasta / f"{NOME}.obj").write_text("\n".join(lin) + "\n", encoding="utf-8")
        (pasta / f"{NOME}.mtl").write_text(f"newmtl {NOME}\nKd 1 1 1\nKa .25 .25 .25\nKs 0 0 0\nd 1\nillum 1\n"
                                          f"map_Kd {NOME}.png\n", encoding="utf-8")
        from PIL import Image
        img = Image.new("RGB", (4, 2))
        for i, c in enumerate(CORES.values()):
            img.putpixel((i % 4, i // 4), c)
        img.resize((64, 32), Image.NEAREST).save(pasta / f"{NOME}.png")


def cruz(m: Malha, cx, cy, z0, alto, cor="cruz"):
    m.tubo((cx, cy, z0), (cx, cy, z0 + alto), 0.07, cor)
    za = z0 + alto * 0.68
    m.tubo((cx, cy - alto * 0.3, za), (cx, cy + alto * 0.3, za), 0.06, cor)   # braços de norte a sul (vistos de frente do sul... e de lado)


def cupula(m: Malha, cx, cy, R):
    """Tambor (com colunas e janelas), cúpula com nervuras, lanterna e cruz. Devolve a altura do topo."""
    L = 32
    z_tambor = 0.55 * ANDAR + 2.4            # base (embasamento) + corpo do tambor
    # embasamento quadrado-octogonal sobre o cruzeiro
    m.girar_perfil(cx, cy, [(R + 0.6, 0.0), (R + 0.6, 0.55 * ANDAR)], 8, ["pedra_esc"], fase=math.pi / 8)
    m.girar_perfil(cx, cy, [(R + 0.75, 0.55 * ANDAR), (R + 0.75, 0.55 * ANDAR + 0.18)], 8, ["nervura"], fase=math.pi / 8)
    zb = 0.55 * ANDAR + 0.18
    # tambor
    m.girar_perfil(cx, cy, [(R, zb), (R, z_tambor)], L, ["pedra"])
    for k in range(8):
        a = 2 * math.pi * (k + 0.5) / 8
        # janela alta em cada face (vão escuro, um pouco para fora da parede)
        m.caixa_girada(cx, cy, a, 0.45, 0.05, zb + 0.45, z_tambor - 0.4, "vao", desloc=R + 0.02)
        m.caixa_girada(cx, cy, a, 0.55, 0.06, z_tambor - 0.42, z_tambor - 0.3, "nervura", desloc=R + 0.04)
        # par de colunas entre as janelas
        b = 2 * math.pi * k / 8
        for d in (-0.16, 0.16):
            m.caixa_girada(cx, cy, b + d / R, 0.11, 0.14, zb, z_tambor, "nervura", desloc=R + 0.12)
    # cornija
    zc = z_tambor
    m.girar_perfil(cx, cy, [(R + 0.35, zc), (R + 0.35, zc + 0.28)], L, ["nervura"])
    # cúpula: perfil um pouco alteado (mais alto que meia esfera), com nervuras
    alt = R * 1.25
    perfil = []
    for k in range(13):
        t = k / 12 * (math.pi / 2)
        perfil.append((max(R * math.cos(t), 0.0), zc + 0.28 + alt * math.sin(t) ** 0.85))
    r_topo = 0.85
    perfil = [p for p in perfil if p[0] >= r_topo] + [(r_topo, zc + 0.28 + alt * 0.985)]
    m.girar_perfil(cx, cy, perfil, L, ["cupula"], fechar_topo=True)
    for k in range(16):
        a = 2 * math.pi * k / 16
        pts = [(cx + (r + 0.05) * math.cos(a), cy + (r + 0.05) * math.sin(a), z) for r, z in perfil]
        for p, q in zip(pts, pts[1:]):
            m.tubo(p, q, 0.06, "nervura")
    # lanterna
    zl = perfil[-1][1]
    m.girar_perfil(cx, cy, [(r_topo, zl), (r_topo, zl + 1.5)], 16, ["pedra"])
    for k in range(8):
        a = 2 * math.pi * (k + 0.5) / 8
        m.caixa_girada(cx, cy, a, 0.15, 0.03, zl + 0.3, zl + 1.2, "vao", desloc=r_topo + 0.01)
    m.girar_perfil(cx, cy, [(r_topo + 0.15, zl + 1.5), (r_topo + 0.15, zl + 1.65)], 16, ["nervura"])
    zt = zl + 1.65
    m.girar_perfil(cx, cy, [(r_topo, zt), (r_topo * 0.7, zt + 0.45), (0.2, zt + 0.8), (0.12, zt + 0.95)], 16,
                   ["cupula", "cupula", "nervura"])
    m.girar_perfil(cx, cy, [(0.15, zt + 0.95), (0.2, zt + 1.05), (0.12, zt + 1.15)], 8, ["dourado"])
    cruz(m, cx, cy, zt + 1.15, 1.3)
    return zt + 2.45


def torre(m: Malha, cx, cy, z0, larg, prof):
    """Campanário (com aberturas em arco) e bulbo com lanterna e cruz, sobre a laje da torre."""
    hx, hy = larg / 2 - 0.15, prof / 2 - 0.15
    zb = z0 + 2.3
    # corpo do campanário (quadrado de quinas cortadas)
    m.caixa(cx - hx, cy - hy, z0, cx + hx, cy + hy, z0 + 0.3, "pedra_esc")
    r = min(hx, hy) - 0.25
    m.girar_perfil(cx, cy, [(r / math.cos(math.pi / 8), z0 + 0.3), (r / math.cos(math.pi / 8), zb)], 8, ["pedra"],
                   fase=math.pi / 8)
    for k in range(4):
        a = math.pi / 2 * k
        m.caixa_girada(cx, cy, a, 0.55, 0.05, z0 + 0.7, zb - 0.35, "vao", desloc=r + 0.02)
        m.caixa_girada(cx, cy, a, 0.7, 0.07, zb - 0.38, zb - 0.26, "nervura", desloc=r + 0.04)
        for d in (-1, 1):                                  # pilastras nas quinas
            b = a + d * math.pi / 4
            m.caixa_girada(cx, cy, b, 0.14, 0.12, z0 + 0.3, zb, "nervura", desloc=r / math.cos(math.pi / 8) - 0.02)
    # urnas nas quinas da laje
    for sx in (-1, 1):
        for sy in (-1, 1):
            ux, uy = cx + sx * (hx - 0.35), cy + sy * (hy - 0.35)
            m.girar_perfil(ux, uy, [(0.18, z0 + 0.3), (0.28, z0 + 0.6), (0.12, z0 + 0.95), (0.05, z0 + 1.1)], 8,
                           ["pedra", "pedra", "nervura"])
    zc = zb
    rr = r / math.cos(math.pi / 8)
    m.girar_perfil(cx, cy, [(rr + 0.25, zc), (rr + 0.25, zc + 0.25)], 8, ["nervura"], fase=math.pi / 8)
    zc += 0.25
    # bulbo
    perfil = [(rr * 0.95, zc), (rr * 1.02, zc + 0.6), (rr * 0.9, zc + 1.2), (rr * 0.55, zc + 1.8),
              (rr * 0.3, zc + 2.2), (rr * 0.22, zc + 2.45)]
    m.girar_perfil(cx, cy, perfil, 24, ["telhado"])
    zl = zc + 2.45
    m.girar_perfil(cx, cy, [(0.4, zl), (0.4, zl + 0.75)], 8, ["pedra"])
    for k in range(4):
        m.caixa_girada(cx, cy, math.pi / 2 * k + math.pi / 4, 0.1, 0.03, zl + 0.15, zl + 0.6, "vao", desloc=0.38)
    m.girar_perfil(cx, cy, [(0.45, zl + 0.75), (0.3, zl + 1.0), (0.08, zl + 1.25)], 8, ["telhado", "dourado"])
    cruz(m, cx, cy, zl + 1.25, 1.0)


def montar(saida: Path, planta: dict | None = None) -> dict:
    p = dict(PADRAO, **(planta or {}))
    m = Malha()
    cx, cy = -0.5, -0.5
    topo = cupula(m, cx, cy, p["tambor_r"])
    for tx, ty, larg, prof in p.get("torres_caixa", [[t[0], t[1], 7, 6] for t in p["torres"]]):
        torre(m, cx + tx, cy + ty, p["torre_dz"], larg, prof)
    # igreja com a fachada para o leste (candelaria_tbx.py --frente E): o modelo é montado com a
    # fachada ao sul e girado em volta do centro da cúpula, sul -> leste ((dx, dy) -> (dy, -dx))
    for _ in range(int(p.get("giro", 0)) % 4):
        m.v = [(cx + (y - cy), cy - (x - cx), z) for x, y, z in m.v]
    m.gravar(saida)
    info = {"vertices": len(m.v), "faces": len(m.f), "topo_cupula": round(topo, 2),
            "andares_cupula": math.ceil(topo / ANDAR)}
    (saida / "cupula.json").write_text(json.dumps(info, indent=1), encoding="utf-8")
    return info


if __name__ == "__main__":
    pl = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8")) if len(sys.argv) > 2 else None
    print(json.dumps(montar(Path(sys.argv[1]), pl)))
