"""Quadras de favela desenhadas por regra para o BuildingEd (pedido do usuário, 04/12/2026: o Rio tem
várias classes econômicas; "faça barracos, casas de favela e também casas de classe média").

Cada planta é um módulo de W x H tiles (frente para o SUL, a rua na borda y = H) com várias casas
coladas e um beco de cimento no meio que sai na rua (e, nas quadras largas, um beco de lado):
- casa de favela: 1 a 3 andares, cada uma com a sua parede (tijolo baiano aparente, bloco, reboco cru
  ou pintado e desbotado), escada por dentro, laje no alto (crua ou com manta) com caixa d'água,
  ferro de espera, pilar com ferro, varal, antena, pilha de tijolos ou churrasqueira; embaixo
  sala-cozinha (fogão, botijão, geladeira, pia, mesa com cadeira de fio, TV) e banheiro com
  chuveiro; em cima, quartos; janela de correr de madeira ou alumínio;
- barraco: 1 andar, tábuas de madeira, um cômodo só (cama, fogão, botijão, mesinha), laje de manta
  remendada.
Só móveis do jogo base (D-16) e objetos do Kit Brasil (com 3D, kit_3d.py, e com a função da peça do
jogo). Nada de nomes de comunidades reais nas plantas (D-31/R15).

As cópias não giram no KnoxMap (K35): cada planta sai nas 4 frentes (S, E, N, W).

Uso: python -I -X utf8 favela_tbx.py <pasta de saída>
Grava favela_<W>x<H>_<n>_<frente>.tbx e lista as chaves em favela_plantas.json.
"""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
from tbx_mao import Predio  # noqa: E402
from predio_br_tbx import DE_PAREDE, FRENTES, JOGO, pecas8  # noqa: E402
from casa_br_tbx import CATALOGO, KIT, Casa  # noqa: E402

PAREDES = "rsb_paredes_favela_01"
PISOS = "rsb_pisos_favela_01"
LAJES = "rsb_lajes_01"
LAJE_OBJ = "rsb_objetos_laje_01"
JAN = "rsb_janelas_casa_01"
ESTILOS_CASA = [0, 0, 4, 16, 20, 20, 32, 36, 48, 52, 64]     # tijolo aparece mais (pecas8 da folha)
BARRACO = 68
TAMANHOS = [(12, 12), (10, 10), (8, 10), (6, 8)]
VARIANTES = 6


class Modulo(Casa):
    def escada2(self, nivel, x, y, d, tile):
        """Escada de 3 tiles na planta: d "N" = coluna x, tiles y..y+2; "W" = linha y, tiles x..x+2.
        Girada, a ponta de cima pode trocar de lado: as duas pontas ficam livres na casa."""
        pts = [self.t(x, y + i) if d == "N" else self.t(x + i, y) for i in range(3)]
        xs, ys = {a for a, _b in pts}, {b for _a, b in pts}
        if len(xs) == 1:
            self.p.escada(nivel, xs.pop(), min(ys), "N", tile)
        else:
            self.p.escada(nivel, min(xs), ys.pop(), "W", tile)

    def parede(self, nivel, x, y, borda, comprimento, tile, tile_int=0):
        """Parede posta à mão, girada um tile por vez."""
        for i in range(comprimento):
            xx, yy = (x + i, y) if borda == "N" else (x, y + i)
            x2, y2, d2 = self.borda(xx, yy, borda)
            self.p.parede(nivel, x2, y2, d2, 1, tile, tile_int)


def planejar(W, H, rnd):
    """Lotes das casas (x0, y0, w, h) e tiles do beco. Beco principal vertical até a rua; nas quadras
    de 10+ de largura, um beco de lado no meio da altura."""
    bx = W // 2 - (1 if rnd.random() < 0.5 else 0)
    beco = {(bx, y) for y in range(1, H)}
    by = None
    if W >= 10 and H >= 10:
        by = rnd.randint(H // 2 - 1, H // 2)
        beco |= {(x, by) for x in range(W)}
    casas = []
    for x0, x1 in ((0, bx), (bx + 1, W)):
        if x1 - x0 < 2:
            continue
        faixas = [(0, by), (by + 1, H)] if by is not None else [(0, H)]
        for y0, y1 in faixas:
            y = y0
            while y < y1:
                resta = y1 - y
                h = resta if resta <= 5 else rnd.choice((3, 4, 5, 5)) if resta >= 8 else resta - 3
                casas.append((x0, y, x1 - x0, h))
                y += h
    return casas, beco


def montar(W, H, semente, frente="S") -> Predio:
    rnd = random.Random(semente)
    casas, beco = planejar(W, H, rnd)
    andares, barracos = [], []
    for (_x, _y, w, h) in casas:
        barraco = w * h <= 12 and rnd.random() < 0.45
        barracos.append(barraco)
        # escada do jogo: 3 tiles e uma ponta livre de cada lado, então só cabe com 5 de fundo ou de largura
        cabe = max(w, h) >= 5 and min(w, h) >= 2
        andares.append(1 if barraco or not cabe else rnd.choices((1, 2, 3), (2, 5, 3))[0])
    maxa = max(andares)
    k = FRENTES[frente]
    base = Predio(W, H, maxa) if k % 2 == 0 else Predio(H, W, maxa)
    p = Modulo(base, k, W, H)
    E = p.entrada
    porta = E("doors", {"West": "fixtures_doors_01_000", "North": "fixtures_doors_01_001",
                        "WestOpen": "fixtures_doors_01_002", "NorthOpen": "fixtures_doors_01_003"})
    moldura = E("door_frames", {"West": "fixtures_doors_frames_01_000", "North": "fixtures_doors_frames_01_001"})
    jan_madeira = E("windows", {"West": f"{JAN}_24", "North": f"{JAN}_25"})
    jan_alu = E("windows", {"West": f"{JAN}_0", "North": f"{JAN}_1"})
    escada = E("stairs", {"West1": "rsb_escadas_favela_01_0", "West2": "rsb_escadas_favela_01_1",
                          "West3": "rsb_escadas_favela_01_2", "North1": "rsb_escadas_favela_01_8",
                          "North2": "rsb_escadas_favela_01_9", "North3": "rsb_escadas_favela_01_10"})
    cap = E("roof_caps", {"CapRiseE1": "walls_exterior_roofs_01_096", "CapRiseE2": "walls_exterior_roofs_01_097",
                          "CapRiseE3": "walls_exterior_roofs_01_098", "CapFallE1": "walls_exterior_roofs_01_104",
                          "CapFallE2": "walls_exterior_roofs_01_105", "CapFallE3": "walls_exterior_roofs_01_106",
                          "CapRiseS1": "walls_exterior_roofs_01_109", "CapRiseS2": "walls_exterior_roofs_01_108",
                          "CapRiseS3": "walls_exterior_roofs_01_107", "CapFallS1": "walls_exterior_roofs_01_101",
                          "CapFallS2": "walls_exterior_roofs_01_100", "CapFallS3": "walls_exterior_roofs_01_099"})
    slope = E("roof_slopes", {"SlopeS1": "roofs_01_000", "SlopeS2": "roofs_01_001", "SlopeS3": "roofs_01_002",
                              "SlopeE1": "roofs_01_005", "SlopeE2": "roofs_01_004", "SlopeE3": "roofs_01_003"})
    forro = E("ceiling", {"Ceiling": "ceilings_01_000"})
    ext_padrao = E("exterior_walls", pecas8(PAREDES, 20))
    base.attrs = {"ExteriorWall": ext_padrao, "ExteriorWallTrim": 0, "Door": porta, "DoorFrame": moldura,
                  "Window": jan_madeira, "Curtains": 0, "Shutters": 0, "Stairs": escada, "RoofCap": cap,
                  "RoofSlope": slope, "RoofTop": E("roof_tops", {k2: f"{LAJES}_000" for k2 in
                                                                ("West1", "West2", "West3", "North1", "North2", "North3")}),
                  "GrimeWall": 0}
    M = {n: p.movel(n, o) for n, o in {**JOGO, **KIT, **CATALOGO}.items()}
    M.update({n: p.movel(n, o, "WallFurniture") for n, o in DE_PAREDE.items()})
    CORES = {"livingroom": "233 112 19", "bedroom": "26 26 52", "bathroom": "15 66 251", "kitchen": "200 40 40"}

    dono = {}            # (nivel, x, y) -> índice da casa
    for i, ((x0, y0, w, h), a) in enumerate(zip(casas, andares)):
        for nv in range(a):
            for y in range(y0, y0 + h):
                for x in range(x0, x0 + w):
                    dono[(nv, x, y)] = i

    for y in range(H):                      # beco de cimento
        for x in range(W):
            if (0, x, y) not in dono:
                p.peca_chao(0, x, y, f"{PISOS}_00{rnd.choice((0, 0, 1))}")

    def fora_do_modulo_ou_beco(x, y):
        return not (0 <= x < W and 0 <= y < H) or (x, y) in beco

    for i, ((x0, y0, w, h), a, barraco) in enumerate(zip(casas, andares, barracos)):
        x1, y1 = x0 + w - 1, y0 + h - 1
        estilo = BARRACO if barraco else rnd.choice(ESTILOS_CASA)
        ext = E("exterior_walls", pecas8(PAREDES, estilo))
        par_int = E("interior_walls", pecas8(PAREDES, BARRACO if barraco else rnd.choice((64, 20, estilo))))
        piso = E("floors", {"Floor": f"{PISOS}_00{rnd.choice((0, 1, 4, 5, 6, 7) if not barraco else (0, 1))}"})
        piso_cima = E("floors", {"Floor": f"{PISOS}_00{rnd.choice((2, 6, 7))}"})
        janela = jan_madeira if barraco or rnd.random() < 0.6 else jan_alu
        # K76: o telhado plano usa UMA peça na laje inteira; peça com detalhe único (poça 1, rachadura
        # 2, entulho 3, remendo 6, ralo 7) vira padrão de manchas repetidas. Só lajes lisas aqui.
        topo = E("roof_tops", {k2: f"{LAJES}_{(4 if barraco else rnd.choice((0, 0, 0, 4, 5))):03d}"
                               for k2 in ("West1", "West2", "West3", "North1", "North2", "North3")})
        ids = {}

        def comodo(nome, pis):
            if (nome, pis) not in ids:
                ids[(nome, pis)] = p.comodo(nome, CORES[nome], par_int, pis, forro)
            return ids[(nome, pis)]

        # ---- paredes de fora desta casa (cada casa com a sua cor), andar por andar
        for nv in range(a):
            for x in range(x0, x1 + 1):
                for y, yb in ((y0, y0 - 1), (y1 + 1, y1 + 1)):        # borda N da linha y (de cima/de baixo)
                    viz = dono.get((nv, x, yb))
                    if viz != i and viz is None:
                        p.parede(nv, x, y, "N", 1, ext, par_int)
            for y in range(y0, y1 + 1):
                for x, xb in ((x0, x0 - 1), (x1 + 1, x1 + 1)):
                    viz = dono.get((nv, xb, y))
                    if viz != i and viz is None:
                        p.parede(nv, x, y, "W", 1, ext, par_int)

        # ---- porta da rua: na borda que dá para o beco ou para a rua (frente)
        livres = []
        for x in range(x0, x1 + 1):
            if fora_do_modulo_ou_beco(x, y1 + 1) and (y1 + 1 == H or (x, y1 + 1) in beco):
                livres.append(((x, y1 + 1, "N"), (x, y1)))
            if (x, y0 - 1) in beco:
                livres.append(((x, y0, "N"), (x, y0)))
        for y in range(y0, y1 + 1):
            if (x0 - 1, y) in beco:
                livres.append(((x0, y, "W"), (x0, y)))
            if (x1 + 1, y) in beco:
                livres.append(((x1 + 1, y, "W"), (x1, y)))
        if not livres:
            continue                                           # (não acontece: toda casa encosta no beco ou na rua)
        (dx, dy, dd), dentro = rnd.choice(livres)
        p.porta(0, dx, dy, dd, porta, moldura)
        reserva = {(0, *dentro)}

        # ---- janelas: nas bordas de fora que não são a porta (até 2 por andar)
        for nv in range(a):
            cands = []
            for x in range(x0, x1 + 1):
                if dono.get((nv, x, y1 + 1)) is None and fora_do_modulo_ou_beco(x, y1 + 1):
                    cands.append((x, y1 + 1, "N"))
                if dono.get((nv, x, y0 - 1)) is None:
                    cands.append((x, y0, "N"))
            for y in range(y0, y1 + 1):
                if dono.get((nv, x0 - 1, y)) is None:
                    cands.append((x0, y, "W"))
                if dono.get((nv, x1 + 1, y)) is None:
                    cands.append((x1 + 1, y, "W"))
            cands = [c for c in cands if not (nv == 0 and c == (dx, dy, dd))]
            for c in rnd.sample(cands, min(len(cands), 1 if barraco else 2)):
                p.janela(nv, *c, janela)

        livre = {(nv, x, y) for nv in range(a) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)} - reserva

        def por(nv, nome, rect, ordem=("N", "W", "E", "S")):
            """Encosta o móvel numa parede do cômodo, num lugar livre."""
            rx0, ry0, rx1, ry1 = rect
            ori = JOGO.get(nome) or KIT.get(nome) or CATALOGO.get(nome)
            for o in ordem:
                if o not in ori:
                    continue
                pes = [tuple(map(int, k.split(","))) for k in ori[o]]
                lw, lh = max(a_ for a_, _ in pes) + 1, max(b for _, b in pes) + 1
                if o == "N":
                    pos = [(x, ry0) for x in range(rx0, rx1 - lw + 2)]
                elif o == "S":
                    pos = [(x, ry1 - lh + 1) for x in range(rx0, rx1 - lw + 2)]
                elif o == "W":
                    pos = [(rx0, y) for y in range(ry0, ry1 - lh + 2)]
                else:
                    pos = [(rx1 - lw + 1, y) for y in range(ry0, ry1 - lh + 2)]
                rnd.shuffle(pos)
                for x, y in pos:
                    t = {(nv, x + a_, y + b) for a_, b in pes}
                    if t <= livre:
                        livre.difference_update(t)
                        p.mob(nv, M[nome], x, y, o)
                        return (x, y, o)
            return False

        def fogao_e_botijao(nv, rect):
            """Fogão encostado na parede e o botijão do lado dele (nunca na frente; sem lugar, sem botijão)."""
            fg = por(nv, "fogao", rect)
            if not fg:
                return
            fx, fy, o = fg
            lados = ((fx - 1, fy), (fx + 1, fy)) if o in ("N", "S") else ((fx, fy - 1), (fx, fy + 1))
            for x, y in lados:
                if (nv, x, y) in livre and rect[0] <= x <= rect[2] and rect[1] <= y <= rect[3]:
                    livre.discard((nv, x, y))
                    p.mob(nv, M["botijao"], x, y, o)
                    return

        if barraco:
            p.sala(0, comodo("bedroom", piso), x0, y0, w, h)
            por(0, "cama_solteiro", (x0, y0, x1, y1))
            fogao_e_botijao(0, (x0, y0, x1, y1))
            for nome in ("mesinha", "cadeira_fio"):
                por(0, nome, (x0, y0, x1, y1))
            p.mob(0, M["interruptor"], x0, y0, "N")
        else:
            # escada na coluna de oeste, subindo para o norte (casas de 2+ andares e 3+ de fundo)
            # escada encostada na parede de oeste (ou de norte), com as duas pontas livres
            esc = a > 1
            if esc:
                d_e = "N" if h >= 5 else "W"
                ex, ey = (x0, y0 + 1) if d_e == "N" else (x0 + 1, y0)
                pts = [(ex, ey + j) if d_e == "N" else (ex + j, ey) for j in range(-1, 4)]   # pontas + 3 degraus
                for nv in range(a - 1):
                    p.escada2(nv, ex, ey, d_e, escada)
                    for lv in (nv, nv + 1):
                        livre.difference_update({(lv, *q) for q in pts})
            ban = None
            if w >= 3 and h >= 3 and w * h >= 12 and not (esc and (x1 <= x0 + 1 or (not h >= 5 and True))):
                ban = (x1, y0, x1, y0 + 1)                     # banheiro 1 x 2 no canto de trás
            if a == 1 and w * h >= 12 and h >= 4:              # térrea: quarto no fundo, sala-cozinha na frente
                qy1 = y0 + h // 2 - 1
                quarto = (x0, y0, x1 - (1 if ban else 0), qy1)
                cozinha = (x0, qy1 + 1, x1, y1)
                if ban and ban[3] > qy1:
                    ban = (x1, y0, x1, qy1)
            else:
                quarto, cozinha = None, (x0, y0, x1, y1)
            # cômodos (a sala-cozinha pega o resto do térreo)
            tiles_b = set()
            if ban:
                tiles_b = {(x, y) for x in range(ban[0], ban[2] + 1) for y in range(ban[1], ban[3] + 1)}
            tiles_q = set()
            if quarto:
                tiles_q = {(x, y) for x in range(quarto[0], quarto[2] + 1) for y in range(quarto[1], quarto[3] + 1)}
            c_coz = comodo("kitchen", piso)
            for y in range(y0, y1 + 1):
                for x in range(x0, x1 + 1):
                    c = comodo("bathroom", piso) if (x, y) in tiles_b else comodo("bedroom", piso) if (x, y) in tiles_q else c_coz
                    p.sala(0, c, x, y, 1, 1)
            # portas de dentro
            if ban:
                bx_, by_ = ban[0], ban[3]
                if quarto and by_ <= quarto[3]:
                    p.porta(0, bx_, by_, "W", porta, moldura)       # banheiro abre para o quarto
                    livre.discard((0, bx_ - 1, by_))
                else:
                    p.porta(0, bx_, by_ + 1, "N", porta, moldura)   # abre para a sala-cozinha
                    livre.discard((0, bx_, by_ + 1))
                livre.discard((0, bx_, by_))
                por(0, "box_chuveiro", ban, ("N",))
                por(0, "vaso", ban, ("E", "S", "W"))
            if quarto:
                xq = min(quarto[2], quarto[0] + 1)
                p.porta(0, xq, quarto[3] + 1, "N", porta, moldura)
                livre.discard((0, xq, quarto[3]))
                livre.discard((0, xq, quarto[3] + 1))
                por(0, "cama_casal", quarto) or por(0, "cama_solteiro", quarto)
                por(0, "guarda_roupa", quarto) or por(0, "comoda", quarto)
                p.mob(0, M["interruptor"], quarto[0], quarto[1], "N")
            cz = cozinha
            fogao_e_botijao(0, cz)
            for nome in ("pia_cozinha", "geladeira", "mesinha", "cadeira_fio", "tv", "sofa"):
                por(0, nome, cz)
            p.mob(0, M["interruptor"], cz[0], cz[3], "W")
            # andares de cima: quartos
            for nv in range(1, a):
                p.sala(nv, comodo("bedroom", piso_cima), x0, y0, w, h)
                rect = (x0, y0, x1, y1)
                por(nv, "cama_casal" if nv == 1 else "cama_solteiro", rect) or por(nv, "cama_solteiro", rect)
                if w * h >= 12:
                    por(nv, "cama_solteiro", rect)
                por(nv, "guarda_roupa", rect) or por(nv, "comoda", rect)
                por(nv, "tv", rect)
                p.mob(nv, M["interruptor"], x0, y1, "W")

        # ---- laje: telhado plano e o que fica em cima dela
        p.laje(a - 1, x0, y0, w, h, topo, cap, slope)
        topo_t = [(x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)]
        rnd.shuffle(topo_t)
        coisas = [] if barraco else [f"{LAJE_OBJ}_{rnd.choice((0, 0, 1, 2))}"]          # caixa d'água
        extras = [f"{LAJE_OBJ}_5", f"{LAJE_OBJ}_6", f"{LAJE_OBJ}_6", f"{LAJE_OBJ}_13",
                  f"{LAJE_OBJ}_{7 + rnd.randrange(4)}", f"{LAJE_OBJ}_{11 + rnd.randrange(2)}", f"{LAJE_OBJ}_3"]
        coisas += rnd.sample(extras, rnd.randint(1, 3) if not barraco else 1)
        for (x, y), peca in zip(topo_t, coisas):
            if peca.endswith(("_11", "_12")):          # varal: x ou y conforme o giro
                peca = f"{LAJE_OBJ}_{11 if (peca.endswith('_11')) == (k % 2 == 0) else 12}"
            p.pintar(a, x, y, peca)
    return base


def main() -> int:
    pasta = Path(sys.argv[1])
    pasta.mkdir(parents=True, exist_ok=True)
    chaves = {}
    for W, H in TAMANHOS:
        for n in range(VARIANTES):
            chave = f"favela_{W}x{H}_{n}"
            for f in FRENTES:
                (pasta / f"{chave}_{f}.tbx").write_text(montar(W, H, f"{chave}", f).texto(), encoding="utf-8")
            chaves[chave] = [W, H]
    (pasta / "favela_plantas.json").write_text(json.dumps(chaves, indent=1) + "\n", encoding="utf-8")
    print(f"{len(chaves) * 4} plantas de favela em {pasta}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
