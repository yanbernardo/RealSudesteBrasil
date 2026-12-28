"""Igreja da Candelária entrável, desenhada à mão para o BuildingEd (pedido do usuário, 04/12/2026).

Planta em cruz latina, como a real (fachada com duas torres, nave com naves laterais, transepto,
cúpula sobre o cruzeiro e capela-mor atrás), em escala de jogo: 26 x 44 tiles. A real tem a fachada
para o leste; aqui ela fica para o SUL, porque é assim que a igreja cabe no Centro gerado (quarteirões
de até ~26 tiles de fundo com a frente para o leste; 26 x 46 com a frente para o norte ou o sul; a
cópia do prédio não gira, K35).

Coordenadas do .tbx: x de oeste para leste (0..25), y de norte para sul (0..43); fachada em y = 44.
- y 0..8: sacristia (oeste), capela-mor (meio), escritório, banheiro e depósito (leste);
- y 9..18: transepto (0..25) com o cruzeiro no meio (8..17), debaixo da cúpula;
- y 19..37: nave (3..22): nave central (8..17) com bancos, colunas em x = 7 e 18, naves laterais;
- y 38..43: torres (0..6 e 19..25, 4 andares com escada) e vestíbulo (7..18) com 3 portas de igreja;
  no 1º andar, o coro alto com o órgão, sobre o vestíbulo, com janelas para a nave.
A nave, o transepto e a capela-mor sobem 3 andares por fora (paredes no 1º e 2º andar, sem piso, como
uma fachada alta) e têm laje no alto do 2º andar; a cúpula e o alto das torres são peças 3D
(`candelaria_cupula.py`, folha `rsb_cupula_candelaria_01`) pintadas em cima das lajes.

Peças: paredes e pisos do Kit Brasil (`kit_candelaria.py`: cantaria por fora, mármore por dentro, pisos
de mármore); do jogo: janela de igreja em arco que abre (`fixtures_windows_church` 18/19, no vão em arco
da parede), porta de igreja (`location_community_church_small_01` 64-67), escada, bancos, altar, púlpito,
órgão, cruzes, estandartes, colunas, lustres de cristal, arandelas e um interruptor em cada cômodo.

Uso: python -I -X utf8 candelaria_tbx.py <saída.tbx> [pasta Tiles/2x] [pasta das peças da cúpula] [--frente E]
  --frente E: fachada para o leste, como a real (no Rio piloto, no lugar real; classe Girado)
  sem a pasta das peças, a igreja sai sem cúpula (só o prédio); grava também <saída>.planta.json
  (posição da cúpula e das torres) e, com Tiles/2x, a prévia <saída>.png e <saída>_terreo.png.
"""
from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
sys.path.insert(0, str(AQUI))
from tbx_mao import Predio  # noqa: E402

W, H = 26, 44
NIVEL_CUPULA = 3              # a cúpula começa em cima da laje da nave (alto do 2º andar)
NIVEL_TORRES = 4              # o alto das torres começa em cima da laje delas (alto do 3º andar)
CENTRO_CUPULA = (13, 14)      # quina entre 4 tiles, no meio do cruzeiro (8..17 x 9..18)
TORRES = [(0, 38, 7, 6), (19, 38, 7, 6)]      # x, y, largura, fundo
PAREDES = "rsb_paredes_candelaria_01"
PISOS = "rsb_pisos_candelaria_01"
CUPULA = "rsb_cupula_candelaria_01"
MOLDURAS = "rsb_molduras_candelaria_01"      # moldura em relevo das janelas, só no Viewpoint (candelaria_molduras.py)
IG = "location_community_church_small_01"


def pecas8(folha, b):
    n = lambda i: f"{folha}_{i:03d}"
    return {"West": n(b), "North": n(b + 1), "NorthWest": n(b + 2), "SouthEast": n(b + 3),
            "WestWindow": n(b + 8), "NorthWindow": n(b + 9), "WestDoor": n(b + 10), "NorthDoor": n(b + 11)}


def ig(i):
    return f"{IG}_{i:03d}"


# móveis do jogo (orient = lado das COSTAS; as peças por orientação conferidas na folha da igreja)
JOGO = {
    "banco": {"W": {"0,0": ig(50), "0,1": ig(49), "0,2": ig(48)}, "E": {"0,0": ig(61), "0,1": ig(60), "0,2": ig(59)},
              "N": {"0,0": ig(51), "1,0": ig(52), "2,0": ig(53)}, "S": {"0,0": ig(56), "1,0": ig(57), "2,0": ig(58)}},
    "altar": {"W": {"0,0": ig(43), "0,1": ig(42)}, "N": {"0,0": ig(40), "1,0": ig(41)}},
    "pulpito": {"W": {"0,0": ig(45)}, "N": {"0,0": ig(44)}, "E": {"0,0": ig(47)}, "S": {"0,0": ig(46)}},
    "orgao": {"W": {"0,0": ig(210), "0,1": ig(209), "0,2": ig(208)}, "N": {"0,0": ig(88), "1,0": ig(89), "2,0": ig(90)},
              "E": {"0,0": ig(226), "0,1": ig(225), "0,2": ig(224)}, "S": {"0,0": ig(211), "1,0": ig(212), "2,0": ig(213)}},
    "mesa_igreja": {"W": {"0,0": ig(101), "0,1": ig(100), "0,2": ig(99)}, "N": {"0,0": ig(93), "1,0": ig(94), "2,0": ig(95)}},
    "banqueta": {"W": {"0,0": ig(92)}, "N": {"0,0": ig(91)}},
    "coluna": {"W": {"0,0": ig(79)}, "N": {"0,0": ig(87)}},
    "gloria": {"N": {"0,0": ig(74), "1,0": ig(75)}},
    "cruz_dourada": {"N": {"0,0": ig(82)}},
    # lustres de cristal (pendurados; peças do jogo em lighting_indoor_03)
    "lustre_cuba": {"W": {"0,1": "lighting_indoor_03_000", "1,0": "lighting_indoor_03_001"}},
    "mesa": {"W": {"0,0": "location_business_office_generic_01_001", "0,1": "location_business_office_generic_01_000"},
             "N": {"0,0": "location_business_office_generic_01_005", "1,0": "location_business_office_generic_01_006"}},
    "cadeira_escritorio": {"N": {"0,0": "furniture_seating_indoor_01_050"}, "S": {"0,0": "furniture_seating_indoor_01_051"},
                           "E": {"0,0": "furniture_seating_indoor_01_048"}, "W": {"0,0": "furniture_seating_indoor_01_049"}},
    "estante": {"W": {"0,0": "furniture_shelving_01_041"}, "N": {"0,0": "furniture_shelving_01_040"},
                "E": {"0,0": "furniture_shelving_01_042"}, "S": {"0,0": "furniture_shelving_01_043"}},
    "prateleira": {"W": {"0,0": "furniture_shelving_01_002"}, "N": {"0,0": "furniture_shelving_01_001"},
                   "E": {"0,0": "furniture_shelving_01_003"}, "S": {"0,0": "furniture_shelving_01_004"}},
    "vaso": {"W": {"0,0": "fixtures_bathroom_01_001"}, "N": {"0,0": "fixtures_bathroom_01_000"},
             "E": {"0,0": "fixtures_bathroom_01_002"}, "S": {"0,0": "fixtures_bathroom_01_003"}},
    "pia_banheiro": {"N": {"0,0": "fixtures_sinks_01_012"}, "W": {"0,0": "fixtures_sinks_01_013"},
                     "E": {"0,0": "fixtures_sinks_01_029"}, "S": {"0,0": "fixtures_sinks_01_028"}},
}
DE_PAREDE = {   # camada WallFurniture: ficam na parede do lado do orient
    "interruptor": {"W": {"0,0": "lighting_indoor_01_001"}, "N": {"0,0": "lighting_indoor_01_000"},
                    "E": {"0,0": "lighting_indoor_01_002"}, "S": {"0,0": "lighting_indoor_01_003"}},
    "arandela": {"W": {"0,0": "lighting_indoor_02_060"}, "N": {"0,0": "lighting_indoor_02_061"},
                 "E": {"0,0": "lighting_indoor_02_062"}, "S": {"0,0": "lighting_indoor_02_063"}},
    "cruz_parede": {"W": {"0,0": ig(22)}, "N": {"0,0": ig(23)}},
    "estandarte": {"W": {"0,0": ig(85)}, "N": {"0,0": ig(77)}},
    "estandarte2": {"W": {"0,0": ig(84)}, "N": {"0,0": ig(78)}},
}


GIRO = {"N": "W", "W": "S", "S": "E", "E": "N"}        # lado que vira qual, de sul para leste
# móvel sem a versão girada no jogo: troca (ou sai, com None). A glória dourada só existe para a parede
# norte; na igreja virada para o leste, o retábulo fica na parede oeste e ganha a cruz de parede.
TROCA = {("gloria", "W"): "cruz_parede", ("cruz_parede", "S"): None}


class Girado:
    """A igreja com a fachada para o LESTE, como a real (pedido do usuário, 04/12/2026). Recebe tudo nas
    coordenadas da planta com a fachada ao sul (W x H) e grava girado, sul -> leste:
    tile (x, y) -> (y, W-1-x); borda N do tile (x, y) -> borda W do tile (y, W-1-x); borda W -> borda N de (y, W-x).
    A capela-mor fica a oeste (para a Av. Rio Branco, onde termina a Presidente Vargas) e as torres a leste."""

    def __init__(self, base: Predio, largura: int):
        self.p, self.W = base, largura

    def __getattr__(self, nome):            # entrada, movel, comodo, moveis...
        return getattr(self.p, nome)

    def _t(self, x, y):
        return y, self.W - 1 - x

    def _borda(self, x, y, d):
        return (y, self.W - 1 - x, "W") if d == "N" else (y, self.W - x, "N")

    def sala(self, nivel, c, x, y, w, h):
        self.p.sala(nivel, c, y, self.W - x - w, h, w)

    def porta(self, nivel, x, y, d, tile, moldura=0):
        self.p.porta(nivel, *self._borda(x, y, d), tile, moldura)

    def janela(self, nivel, x, y, d, tile, cortina=0):
        self.p.janela(nivel, *self._borda(x, y, d), tile, cortina)

    def parede(self, nivel, x, y, borda, comprimento, tile, tile_int=0):
        for k in range(comprimento):
            xx, yy = (x + k, y) if borda == "N" else (x, y + k)
            nx, ny, nd = self._borda(xx, yy, borda)
            self.p.parede(nivel, nx, ny, "N" if nd == "N" else "W", 1, tile, tile_int)

    def escada(self, nivel, x, y, d, tile):
        assert d == "N", "só escada N gira para W (a ponta de cima vai para oeste)"
        self.p.escada(nivel, *self._t(x, y), "W", tile)

    def laje(self, nivel, x, y, w, h, topo, cap, slope):
        self.p.laje(nivel, y, self.W - x - w, h, w, topo, cap, slope)

    def mob(self, nivel, movel, x, y, orient):
        nome, _camada, orients = self.p.moveis[movel]
        pes = [tuple(map(int, k.split(","))) for k in orients[orient]]
        novo = orient if nome.startswith("lustre") else GIRO[orient]     # lustre pendurado: sem lado
        if novo not in orients:
            troca = TROCA.get((nome, novo), "?")
            if troca == "?":
                raise ValueError(f"{nome}: sem a versão {novo} para a igreja virada para o leste")
            if troca is None:
                return
            movel = self.p.moveis.index(next(m for m in self.p.moveis if m[0] == troca))
            orients = self.p.moveis[movel][2]
        girados = [self._t(x + dx, y + dy) for dx, dy in pes]
        self.p.mob(nivel, movel, min(a for a, _b in girados), min(b for _a, b in girados), novo)


def montar(pecas_cupula: list[dict] | None = None, frente: str = "S") -> Predio:
    andares = NIVEL_CUPULA + 1
    if pecas_cupula:
        andares = max(andares, max(NIVEL_CUPULA + d["k"] for d in pecas_cupula) + 1)
    base = Predio(W, H, andares) if frente == "S" else Predio(H, W, andares)
    p = base if frente == "S" else Girado(base, W)
    E = p.entrada
    cantaria = pecas8(PAREDES, 0)
    ext = E("exterior_walls", cantaria)
    ext_topo = E("exterior_walls", pecas8(PAREDES, 16))                   # com cornija (último andar)
    trim = E("exterior_wall_trim", pecas8(PAREDES, 20))                  # embasamento, só no térreo
    marmore = E("interior_walls", pecas8(PAREDES, 4))
    cantaria_int = E("interior_walls", cantaria)
    porta_igreja = E("doors", {"West": ig(64), "North": ig(65), "WestOpen": ig(66), "NorthOpen": ig(67)})
    porta = E("doors", {"West": "fixtures_doors_01_000", "North": "fixtures_doors_01_001",
                        "WestOpen": "fixtures_doors_01_002", "NorthOpen": "fixtures_doors_01_003"})
    moldura = E("door_frames", {"West": "fixtures_doors_frames_01_000", "North": "fixtures_doors_frames_01_001"})
    janela = E("windows", {"West": "fixtures_windows_church_018", "North": "fixtures_windows_church_019"})
    escada = E("stairs", {"West1": "fixtures_stairs_01_000", "West2": "fixtures_stairs_01_001", "West3": "fixtures_stairs_01_002",
                          "North1": "fixtures_stairs_01_008", "North2": "fixtures_stairs_01_009", "North3": "fixtures_stairs_01_010"})
    losangos = E("floors", {"Floor": f"{PISOS}_000"})
    vermelho = E("floors", {"Floor": f"{PISOS}_001"})
    branco = E("floors", {"Floor": f"{PISOS}_002"})
    xadrez = E("floors", {"Floor": f"{PISOS}_003"})
    madeira = E("floors", {"Floor": "floors_interior_tilesandwood_01_040"})
    ceramica = E("floors", {"Floor": "rsb_pisos_casa_01_003"})
    topo = E("roof_tops", {k: "rsb_lajes_01_000" for k in ("West1", "West2", "West3", "North1", "North2", "North3")})
    cap = E("roof_caps", {"CapRiseE1": "walls_exterior_roofs_01_096", "CapRiseE2": "walls_exterior_roofs_01_097",
                          "CapRiseE3": "walls_exterior_roofs_01_098", "CapFallE1": "walls_exterior_roofs_01_104",
                          "CapFallE2": "walls_exterior_roofs_01_105", "CapFallE3": "walls_exterior_roofs_01_106",
                          "CapRiseS1": "walls_exterior_roofs_01_109", "CapRiseS2": "walls_exterior_roofs_01_108",
                          "CapRiseS3": "walls_exterior_roofs_01_107", "CapFallS1": "walls_exterior_roofs_01_101",
                          "CapFallS2": "walls_exterior_roofs_01_100", "CapFallS3": "walls_exterior_roofs_01_099"})
    slope = E("roof_slopes", {"SlopeS1": "roofs_01_000", "SlopeS2": "roofs_01_001", "SlopeS3": "roofs_01_002",
                              "SlopeE1": "roofs_01_005", "SlopeE2": "roofs_01_004", "SlopeE3": "roofs_01_003"})
    forro = E("ceiling", {"Ceiling": "ceilings_01_000"})
    base.attrs = {"ExteriorWall": ext, "ExteriorWallTrim": trim, "Door": porta, "DoorFrame": moldura, "Window": janela,
               "Curtains": 0, "Shutters": 0, "Stairs": escada, "RoofCap": cap, "RoofSlope": slope, "RoofTop": topo,
               "GrimeWall": 0}
    M = {k: p.movel(k, v) for k, v in JOGO.items()}
    M.update({k: p.movel(k, v, "WallFurniture") for k, v in DE_PAREDE.items()})

    CORES = {"church": "220 200 120", "officechurch": "150 90 200", "hall": "37 228 228", "bathroom": "60 120 220",
             "storage": "110 110 110"}
    salas = {}          # nível -> [(nome, x, y, w, h)], para os interruptores

    def sala(nivel, nome, x, y, w, h, piso, parede=marmore, comodo=None):
        c = comodo or p.comodo(nome, CORES[nome], parede, piso, forro)
        p.sala(nivel, c, x, y, w, h)
        salas.setdefault(nivel, []).append((c, x, y, w, h))
        return c

    def interruptor(nivel, x, y, d):
        p.mob(nivel, M["interruptor"], x, y, d)

    # ================================================== térreo
    igreja = sala(0, "church", 0, 9, W, 10, losangos)                   # transepto e cruzeiro
    sala(0, "church", 3, 19, 20, 19, losangos, comodo=igreja)           # nave
    capela = sala(0, "church", 8, 0, 10, 9, xadrez)                      # capela-mor (outro piso: outro cômodo)
    p.parede(0, 8, 9, "N", 10, 0, 0)                                     # ... aberta para o cruzeiro
    sala(0, "officechurch", 0, 0, 8, 9, branco)                          # sacristia
    sala(0, "officechurch", 18, 0, 8, 5, branco)                         # escritório
    sala(0, "bathroom", 18, 5, 4, 4, ceramica)
    sala(0, "storage", 22, 5, 4, 4, branco)
    vestibulo = sala(0, "hall", 7, 38, 12, 6, vermelho)
    torre_o = sala(0, "hall", 0, 38, 7, 6, branco)
    torre_l = sala(0, "hall", 19, 38, 7, 6, branco)

    # portas: 3 de igreja na fachada (a do meio dupla), 3 do vestíbulo para a nave, 2 nos braços do transepto
    for x in (9, 12, 13, 16):
        p.porta(0, x, H, "N", porta_igreja, moldura)
        p.porta(0, x, 38, "N", porta_igreja, moldura)
    p.porta(0, 0, 13, "W", porta_igreja, moldura)
    p.porta(0, W, 14, "W", porta_igreja, moldura)
    p.porta(0, 7, 40, "W", porta, moldura)                              # vestíbulo -> torres
    p.porta(0, 19, 40, "W", porta, moldura)
    p.porta(0, 5, 9, "N", porta, moldura)                               # sacristia -> transepto
    p.porta(0, 8, 4, "W", porta, moldura)                               # sacristia -> capela-mor
    p.porta(0, 0, 3, "W", porta, moldura)                               # sacristia -> rua (oeste)
    p.porta(0, 18, 2, "W", porta, moldura)                              # escritório -> capela-mor
    p.porta(0, 18, 7, "W", porta, moldura)                              # banheiro -> capela-mor
    p.porta(0, 24, 9, "N", porta, moldura)                              # depósito -> transepto

    # janelas de igreja (em arco, abrem)
    def janelas(nivel):
        for y in (20, 23, 26, 29, 32, 35):
            p.janela(nivel, 3, y, "W", janela)
            p.janela(nivel, 23, y, "W", janela)
        for y in (11, 16):
            p.janela(nivel, 0, y, "W", janela)
            p.janela(nivel, W, y, "W", janela)
        for x in (1, 24):
            p.janela(nivel, x, 19, "N", janela)
    janelas(0)
    for x in (2, 5):
        p.janela(0, x, 0, "N", janela)
    p.janela(0, 0, 6, "W", janela)
    for x in (20, 23):
        p.janela(0, x, 0, "N", janela)
    for x in (10, 15):
        p.janela(0, x, 0, "N", janela)                                  # capela-mor, dos lados do retábulo

    # ---- capela-mor: altar-mor, glória dourada, cruz, estandartes, púlpito
    p.mob(0, M["gloria"], 12, 0, "N")
    p.mob(0, M["altar"], 12, 1, "N")
    for x, est in ((9, "estandarte"), (16, "estandarte2")):
        p.mob(0, M[est], x, 0, "N")
    p.mob(0, M["cruz_parede"], 8, 2, "W")
    p.mob(0, M["pulpito"], 9, 8, "N")
    p.mob(0, M["lustre_cuba"], 12, 4, "W")
    interruptor(0, 8, 6, "W")
    p.mob(0, M["arandela"], 8, 1, "W")
    # ---- transepto: altares laterais, lustres; cruzeiro com o lustre grande
    p.mob(0, M["altar"], 1, 9, "N")
    p.mob(0, M["altar"], 20, 9, "N")
    p.mob(0, M["cruz_parede"], 2, 9, "N")
    p.mob(0, M["cruz_parede"], 21, 9, "N")
    p.mob(0, M["lustre_cuba"], 12, 13, "W")      # cascata (03_2): o pacote 3D do Viewpoint o põe no chão (K83)
    p.mob(0, M["lustre_cuba"], 3, 13, "W")
    p.mob(0, M["lustre_cuba"], 21, 13, "W")
    for x, y in ((8, 9), (17, 9), (8, 18), (17, 18)):                     # pilares do cruzeiro
        p.mob(0, M["coluna"], x, y, "N")
    interruptor(0, 0, 10, "W")
    for y in (12, 17):
        p.mob(0, M["arandela"], 0, y, "W")
    # ---- nave: colunas, bancos de frente para o altar (costas ao sul), lustres, arandelas
    for y in (20, 23, 26, 29, 32, 35):
        p.mob(0, M["coluna"], 7, y, "N")
        p.mob(0, M["coluna"], 18, y, "N")
    for y in range(21, 37, 2):
        for x in (9, 14, 4, 19):
            p.mob(0, M["banco"], x, y, "S")
    for y in (23, 29, 34):
        p.mob(0, M["lustre_cuba"], 12, y, "W")
    for y in (22, 28, 34):
        p.mob(0, M["arandela"], 3, y, "W")
    p.mob(0, M["pulpito"], 8, 19, "S")
    # ---- vestíbulo
    interruptor(0, 7, 42, "W")
    p.mob(0, M["lustre_cuba"], 12, 40, "W")
    # ---- sacristia (paramentos: mesa comprida, estantes), escritório, banheiro, depósito
    p.mob(0, M["mesa_igreja"], 3, 3, "N")
    p.mob(0, M["banqueta"], 3, 2, "N"); p.mob(0, M["banqueta"], 5, 2, "N")
    for x in (1, 3, 6, 7):
        p.mob(0, M["estante"], x, 0, "N")
    p.mob(0, M["cruz_parede"], 4, 0, "N")
    interruptor(0, 0, 7, "W")
    p.mob(0, M["mesa"], 21, 2, "N"); p.mob(0, M["cadeira_escritorio"], 21, 3, "S")
    for x in (19, 24):
        p.mob(0, M["estante"], x, 0, "N")
    interruptor(0, 22, 0, "N")
    p.mob(0, M["vaso"], 20, 5, "N"); p.mob(0, M["pia_banheiro"], 21, 8, "S")
    interruptor(0, 18, 5, "W")
    for y in (5, 6, 7, 8):
        p.mob(0, M["prateleira"], 25, y, "E")
    interruptor(0, 22, 5, "W")

    # ================================================== torres (4 andares) e coro alto
    def torre(nivel, tx, sobe_em):
        x0, y0, w, h = tx
        c = sala(nivel, "hall" if nivel < 2 else "storage", x0, y0, w, h, branco if nivel == 0 else madeira)
        lado_rua = x0 if x0 == 0 else x0 + w
        for nv_y in (40,):
            p.janela(nivel, lado_rua, nv_y, "W", janela)
        p.janela(nivel, x0 + 3, H, "N", janela)
        if sobe_em is not None:
            p.escada(nivel, sobe_em, y0 + 1, "N", escada)     # degrau de cima; chegada em y0 (K79)
        return c

    for nivel in range(0, 4):
        # escadas alternadas (x = 1 e 3 no oeste, 24 e 22 no leste): o buraco de uma não pega a outra
        so = (1 if nivel % 2 == 0 else 3) if nivel < 3 else None
        sl = (24 if nivel % 2 == 0 else 22) if nivel < 3 else None
        if nivel > 0:
            torre(nivel, TORRES[0], so)
            torre(nivel, TORRES[1], sl)
        else:
            p.escada(0, so, 39, "N", escada); p.escada(0, sl, 39, "N", escada)     # degrau de cima (K79)
            for tx in TORRES:
                p.janela(0, tx[0] + 3, H, "N", janela)
                p.janela(0, tx[0] if tx[0] == 0 else tx[0] + tx[2], 40, "W", janela)
        # interruptor e arandela em cada andar da torre (parede norte, longe da escada)
        interruptor(nivel, 5, 38, "N")
        interruptor(nivel, 20, 38, "N")
    p.mob(0, M["arandela"], 0, 42, "W")
    # coro alto (1º andar), sobre o vestíbulo: órgão encostado na fachada, janelas para a nave
    sala(1, "church", 7, 38, 12, 6, madeira)
    p.mob(1, M["orgao"], 11, 43, "S")
    p.mob(1, M["banqueta"], 12, 42, "N")
    for x in (8, 15):
        for y in (40, 41):
            p.mob(1, M["banco"], x, y, "S")
    for x in (9, 12, 13, 16):
        p.janela(1, x, 38, "N", janela)                                 # para dentro da nave
        p.janela(1, x, H, "N", janela)                                  # fachada
    p.porta(1, 7, 40, "W", porta, moldura)
    p.porta(1, 19, 40, "W", porta, moldura)
    interruptor(1, 7, 42, "W")
    p.mob(1, M["lustre_cuba"], 12, 40, "W")

    # ================================================== paredes altas (sem piso) e lajes
    corpo = set()                                                       # nave, transepto e capela-mor
    for x0, y0, w, h in ((8, 0, 10, 9), (0, 9, W, 10), (3, 19, 20, 19)):
        corpo |= {(x, y) for x in range(x0, x0 + w) for y in range(y0, y0 + h)}
    frente = {(x, y) for x in range(7, 19) for y in range(38, 44)}      # alto do vestíbulo (2º andar)

    def paredes_altas(nivel, area, tile):
        ocupado = {(x, y) for _c, x0, y0, w, h in salas.get(nivel, [])
                   for x in range(x0, x0 + w) for y in range(y0, y0 + h)}
        for x in range(W + 1):
            for y in range(H + 1):
                for borda, viz in (("N", (x, y - 1)), ("W", (x - 1, y))):
                    a, b = (x, y) in area, viz in area
                    if a == b or (x, y) in ocupado or viz in ocupado:
                        continue
                    p.parede(nivel, x, y, borda, 1, tile, cantaria_int)
    paredes_altas(1, corpo, ext)
    paredes_altas(2, corpo | frente, ext_topo)
    for nivel in (1, 2):
        for y in (20, 26, 32):
            p.janela(nivel, 3, y, "W", janela)
            p.janela(nivel, 23, y, "W", janela)
        for y in (11, 16):
            p.janela(nivel, 0, y, "W", janela)
            p.janela(nivel, W, y, "W", janela)
    for x in (9, 12, 13, 16):
        p.janela(2, x, H, "N", janela)
    p.laje(0, 0, 0, 8, 9, topo, cap, slope)                             # sacristia
    p.laje(0, 18, 0, 8, 9, topo, cap, slope)                            # escritório, banheiro, depósito
    for x0, y0, w, h in ((8, 0, 10, 9), (0, 9, W, 10), (3, 19, 20, 19), (7, 38, 12, 6)):
        p.laje(2, x0, y0, w, h, topo, cap, slope)
    for x0, y0, w, h in TORRES:
        p.laje(3, x0, y0, w, h, topo, cap, slope)

    # ================================================== cúpula e alto das torres (peças 3D)
    if pecas_cupula:
        # o modelo já vem girado com a igreja (candelaria_cupula.py, "giro" da planta): só o centro muda
        cx, cy = CENTRO_CUPULA if frente == "S" else (CENTRO_CUPULA[1], W - CENTRO_CUPULA[0])
        for d in pecas_cupula:
            # tile i do modelo = tile cx + i do prédio (o centro da cúpula é a quina (cx, cy))
            x, y, nivel = cx + d["i"], cy + d["j"], NIVEL_CUPULA + d["k"]
            if 0 <= x <= base.w and 0 <= y <= base.h:
                base.pintar(nivel, x, y, f"{CUPULA}_{d['n']:03d}", "Furniture")
    molduras(base)
    return base


def molduras(base: Predio) -> int:
    """Peça de moldura no quadrado de cada janela (borda oeste = peça 0, norte = peça 1), em camadas
    próprias, para uma quina com duas janelas ter as duas. A janela continua sendo a do jogo."""
    n = 0
    for nivel, nv in enumerate(base.niveis):
        for tipo, attrs in nv["obj"]:
            if tipo != "window":
                continue
            x, y, d = re.search(r' x="(\d+)" y="(\d+)" dir="(\w)"', attrs).groups()
            base.pintar(nivel, int(x), int(y), f"{MOLDURAS}_{'WN'.index(d):03d}", "Furniture2" if d == "W" else "Furniture3")
            n += 1
    return n


def planta(frente: str = "S") -> dict:
    """Posições das torres em relação ao centro da cúpula (planta com a fachada ao sul), para o
    candelaria_cupula.py; "giro" 1 = o modelo é girado do sul para o leste, junto com a igreja."""
    cx, cy = CENTRO_CUPULA
    return {"torres_caixa": [[x0 + w / 2 - cx, y0 + h / 2 - cy, w, h] for x0, y0, w, h in TORRES],
            "torre_dz": (NIVEL_TORRES - NIVEL_CUPULA) * math.sqrt(6), "tambor_r": 4.2,
            "giro": 0 if frente == "S" else 1}


# ---------------------------------------------------------------- prévia, com as peças que o compilador do KnoxMap põe
def previa(texto: str, tiles2x: Path, destino: Path, so_terreo: bool = False) -> None:
    from PIL import Image
    sys.path.insert(0, str(RAIZ / "ferramentas" / "knoxmap-1.8.7.2"))
    from knoxbuild.buildtiles import level_tiles, parse_tbx
    b = parse_tbx(texto)
    kit = RAIZ / "kits" / "tiles"
    folhas, cache = {}, {}

    def peca(nome):
        if nome not in cache:
            folha, i = nome.rsplit("_", 1)
            if folha not in folhas:
                arq = kit / f"{folha}.png" if folha.startswith("rsb_") else tiles2x / f"{folha}.png"
                folhas[folha] = Image.open(arq).convert("RGBA") if arq.exists() else None
            im, i = folhas[folha], int(i)
            cache[nome] = None if im is None else im.crop(((i % 8) * 128, (i // 8) * 256, (i % 8) * 128 + 128,
                                                           (i // 8) * 256 + 256))
        return cache[nome]
    niveis = 1 if so_terreo else len(b.floors)
    img = Image.new("RGBA", ((W + H) * 64 + 256, (W + H) * 32 + niveis * 192 + 400), (96, 112, 92, 255))
    ox, oy = b.height * 64 + 64, niveis * 192 + 100
    faltam = set()
    for z in range(niveis):
        t = level_tiles(b, z)
        for (x, y) in sorted(t, key=lambda q: (q[0] + q[1], q[0])):
            for nome in t[(x, y)]:
                im = peca(nome)
                if im is None:
                    faltam.add(nome.rsplit("_", 1)[0])
                    continue
                img.alpha_composite(im, (ox + (x - y) * 64, oy + (x + y) * 32 - z * 192))
    img.convert("RGB").save(destino)
    if faltam:
        print("folhas sem imagem na prévia:", sorted(faltam))


if __name__ == "__main__":
    args = sys.argv[1:]
    fr = "S"
    if "--frente" in args:
        i = args.index("--frente")
        fr = args[i + 1].upper()
        del args[i:i + 2]
    saida = Path(args[0])
    saida.parent.mkdir(parents=True, exist_ok=True)
    pecas = None
    if len(args) > 2:
        pecas = json.loads((Path(args[2]) / "pecas.json").read_text(encoding="utf-8"))["pecas"]
    p = montar(pecas, fr)
    txt = p.texto()
    saida.write_text(txt, encoding="utf-8")
    saida.with_suffix(".planta.json").write_text(json.dumps(planta(fr), indent=1), encoding="utf-8")
    print("gravado", saida, len(p.comodos), "cômodos,", len(p.niveis), "níveis")
    if len(args) > 1:
        previa(txt, Path(args[1]), saida.with_suffix(".png"))
        previa(txt, Path(args[1]), saida.with_name(saida.stem + "_terreo.png"), so_terreo=True)
        print("prévias", saida.with_suffix(".png"))
