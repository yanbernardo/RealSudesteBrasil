"""Moldura de pedra em relevo das janelas da Candelária no Viewpoint (peça nossa só de 3D).

A janela continua sendo a do jogo (`fixtures_windows_church` 18/19): o Viewpoint a desenha plana. Ligar um
modelo a ela mudaria todas as janelas iguais do mapa e tiraria o vidro (K80). Aqui a moldura é uma
peça à parte no mesmo quadrado, como as da cúpula: sem arte no isométrico (um pixel quase invisível), sem
propriedades (não barra nada) e com modelo 3D no pacote rsb_marcos. O candelaria_tbx.py a pinta em cada
janela: peça 0 na borda oeste do quadrado, peça 1 na borda norte.

Medidas da própria arte da janela 18/19: vão de -0,4375 a 0,406 ao longo da parede, peitoril a 0,78,
começo do arco a 1,80 e alto do arco a 2,10 (tiles; o andar tem 2,449). A moldura sai para os dois lados
da parede, porque a mesma peça serve com a rua de qualquer lado.

Uso: python -X utf8 candelaria_molduras.py [raiz]     (padrão: a raiz do projeto; grava kits/tiles/
     rsb_molduras_candelaria_01.png/.json e os modelos em kits/viewpoint/rsb_marcos)
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

from PIL import Image

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import estilo_pz  # noqa: E402

FOLHA = "rsb_molduras_candelaria_01"
NOME = "rsb_moldura_candelaria"
PLANO = {"W": -0.46875, "N": -0.4375}         # onde o Viewpoint desenha a parede de oeste e a de norte
MEIO, MEIA_L = -0.0157, 0.4218                # centro e meia largura do vão
PEITORIL, NASCE, ALTO = 0.78, 1.80, 2.10
# pedra das paredes (média da arte: 207, 198, 182), um pouco mais clara para o relevo aparecer
CORES = {"pedra": (222, 214, 197), "filete": (204, 196, 179)}


class Malha:
    def __init__(self):
        self.v, self.f = [], []               # f: (índices, cor); v: (ao longo, para fora, altura)

    def face(self, pts, cor):
        self.f.append(([len(self.v) + i for i in range(len(pts))], cor))
        self.v += pts

    def prisma(self, contorno, p, cor):
        """Contorno convexo (ao longo, altura) com p para cada lado da parede."""
        n = len(contorno)
        for lado in (p, -p):
            self.face([(u, lado, z) for u, z in contorno], cor)
        for i in range(n):
            (u0, z0), (u1, z1) = contorno[i], contorno[(i + 1) % n]
            self.face([(u0, -p, z0), (u1, -p, z1), (u1, p, z1), (u0, p, z0)], cor)

    def obj(self, nome, lado):
        def mundo(u, d, z):                   # X leste, Y sul, Z para cima; origem no centro do tile
            return (u, PLANO["N"] + d, z) if lado == "N" else (PLANO["W"] + d, u, z)
        v = [mundo(*q) for q in self.v]
        cores = list(CORES)
        lin = [f"# {nome} (scripts/gerador/candelaria_molduras.py): X leste, Y sul, Z para cima; 1.0 = 1 tile",
               f"mtllib {NOME}.mtl", f"o {nome}", f"usemtl {NOME}"]
        lin += [f"v {x:.5f} {y:.5f} {z:.5f}" for x, y, z in v]
        lin += [f"vt {(i + 0.5) / len(cores):.4f} 0.5" for i in range(len(cores))]
        normais, corpo = [], []
        for ids, cor in self.f:
            a, b, c = (v[i] for i in ids[:3])
            p, q = [b[k] - a[k] for k in range(3)], [c[k] - a[k] for k in range(3)]
            n = (p[1] * q[2] - p[2] * q[1], p[2] * q[0] - p[0] * q[2], p[0] * q[1] - p[1] * q[0])
            t = math.sqrt(sum(k * k for k in n)) or 1
            for s, seq in ((1, ids), (-1, ids[::-1])):      # as duas faces, como no kit_3d
                normais.append(tuple(s * k / t for k in n))
                corpo.append("f " + " ".join(f"{i + 1}/{cores.index(cor) + 1}/{len(normais)}" for i in seq))
        lin += [f"vn {x:.4f} {y:.4f} {z:.4f}" for x, y, z in normais]
        return "\n".join(lin + corpo) + "\n"


def _linha(d, n=10):
    """Contorno do vão afastado d para fora: do peitoril, pela ombreira, pelo arco, até o outro lado."""
    h = ALTO - NASCE
    r = (MEIA_L ** 2 + h ** 2) / (2 * h)
    zc, a, rd = ALTO - r, MEIA_L + d, r + d
    ang = math.asin(min(1.0, a / rd))
    arco = [(MEIO + rd * math.sin(t), zc + rd * math.cos(t)) for t in (-ang + 2 * ang * i / n for i in range(n + 1))]
    return [(MEIO - a, PEITORIL), *arco, (MEIO + a, PEITORIL)]


def moldura() -> Malha:
    m = Malha()
    for dentro, fora, p, cor in ((-0.02, 0.045, 0.085, "pedra"), (0.045, 0.085, 0.05, "filete")):
        a, b = _linha(dentro), _linha(fora)
        for i in range(len(a) - 1):
            m.prisma([a[i], a[i + 1], b[i + 1], b[i]], p, cor)
    u0, u1 = MEIO - MEIA_L, MEIO + MEIA_L
    m.prisma([(u0 - 0.1, PEITORIL - 0.1), (u1 + 0.1, PEITORIL - 0.1), (u1 + 0.1, PEITORIL), (u0 - 0.1, PEITORIL)], 0.12, "pedra")
    m.prisma([(u0 - 0.05, PEITORIL - 0.15), (u1 + 0.05, PEITORIL - 0.15), (u1 + 0.05, PEITORIL - 0.1), (u0 - 0.05, PEITORIL - 0.1)],
             0.07, "filete")
    m.prisma([(MEIO - 0.05, ALTO - 0.03), (MEIO + 0.05, ALTO - 0.03), (MEIO + 0.085, ALTO + 0.14), (MEIO - 0.085, ALTO + 0.14)],
             0.115, "pedra")                                        # pedra de fecho do arco
    return m


def gravar(raiz: Path = RAIZ) -> dict:
    vp, tiles = raiz / "kits" / "viewpoint" / "rsb_marcos", raiz / "kits" / "tiles"
    vp.mkdir(parents=True, exist_ok=True)
    tiles.mkdir(parents=True, exist_ok=True)
    m = moldura()
    pecas = []
    folha = Image.new("RGBA", (1024, 256), (0, 0, 0, 0))
    for i, lado in enumerate("WN"):
        (vp / f"{NOME}_{i}.obj").write_text(m.obj(f"{NOME}_{i}", lado), encoding="utf-8")
        folha.putpixel((i * 128 + 64, 224), (128, 128, 128, 1))     # a peça precisa existir no pacote
        pecas.append({"peca": f"{FOLHA}_{i}", "nome": f"{NOME}_{i}", "props": [],
                      "descricao": f"Candelária: moldura em relevo da janela {'oeste' if lado == 'W' else 'norte'} (só no Viewpoint)"})
    folha.save(tiles / f"{FOLHA}.png")
    (tiles / f"{FOLHA}.json").write_text(json.dumps(
        {"folha": FOLHA, "tipo": "objeto", "estilo": estilo_pz.ESTILO, "marco": NOME, "longe": False,
         "pecas": pecas, "moveis": []}, ensure_ascii=False, indent=1), encoding="utf-8")
    im = Image.new("RGB", (len(CORES), 1))
    im.putdata(list(CORES.values()))
    im.resize((32 * len(CORES), 32), Image.NEAREST).save(vp / f"{NOME}.png")
    (vp / f"{NOME}.mtl").write_text(
        f"newmtl {NOME}\nKd 1 1 1\nKa .25 .25 .25\nKs 0 0 0\nd 1\nillum 1\nmap_Kd {NOME}.png\n", encoding="utf-8")
    # no fim do manifesto do pacote, sem mexer nas linhas dos outros marcos
    man = vp / "pack.properties"
    linhas = man.read_text(encoding="utf-8").splitlines() if man.exists() else ["id=rsb-marcos", "name=Real Sudeste Brasil - marcos"]
    novas = [x for i in range(2) for x in (f"model.{NOME}_{i}={NOME}_{i}.obj", f"bind.{FOLHA}_{i}={NOME}_{i},0,0,0,0,1")]
    linhas += [x for x in novas if x not in linhas]
    man.write_text("\n".join(linhas) + "\n", encoding="utf-8")
    return {"pecas": 2, "faces": len(m.f), "vertices": len(m.v)}


if __name__ == "__main__":
    print(json.dumps(gravar(Path(sys.argv[1]) if len(sys.argv) > 1 else RAIZ)))
