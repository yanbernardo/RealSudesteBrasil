"""Casa de "chefe do morro" (D-31), desenhada à mão para o BuildingEd: a casa grande e rara da favela.

Casa de três níveis, toda construída no lote, com cara de quem quer aparecer: fachada de cerâmica de
filete ou de grafiato com barra de miracema, garagem para dois carros, sala com TV grande, caixas de
som, jukebox e sinuca, bar com chopeira e fliperama, suíte com closet e banheira, escritório com
varanda e, em cima, a laje com piscina, churrasqueira, freezer, som, antena e caixa d'água.
Só móveis do jogo base (D-16, D-20) e objetos do Kit Brasil que já existem. Nada de peça que
represente droga (D-32) e nenhum nome de comunidade.

Riqueza e armas (D-19): nenhuma lista de itens própria. O quartinho trancado atrás do escritório é um
cômodo `druglab` com 2 armários de aço, como nos cinco do mapa original (o jogo sorteia ali armas e
maços de dinheiro); o bar é `bar`, a garagem é `garagestorage`, o resto é cômodo comum de casa.

Planta (frente para o SUL, 12 x 14 tiles; x de oeste para leste, y de norte para sul):
- térreo: bar (x 0..5, y 0..3), cozinha (x 6..11, y 0..3), hall com a escada (x 3..5, y 4..8), lavabo
  (x 0..2, y 4..5), área de serviço (x 0..2, y 6..8), sala (x 6..11, y 4..10), garagem (x 0..5,
  y 9..13), jardim da frente com muro e portão (x 6..11, y 11..13);
- 1º andar: suíte (x 6..11, y 0..4), closet (x 6..8, y 5..7), banheiro da suíte (x 9..11, y 5..7),
  quarto (x 6..11, y 8..10), quarto dos filhos (x 0..5, y 0..3), banheiro (x 0..2, y 4..5), quartinho
  trancado (x 0..2, y 6..8), escritório (x 0..5, y 9..11), varanda sobre a garagem (y 12..13);
- laje: casinha da escada (x 3..4, y 4..8), churrasco a oeste, piscina a leste.
A escada do térreo fica na coluna x = 5 e a do 1º andar em x = 4; a coluna x = 3 liga as duas pontas.
A cópia não gira no KnoxMap (K35): 4 versões (rua ao S, E, N, W), giradas aqui.

Uso: python -I -X utf8 chefe_tbx.py <pasta de saída>
Grava chefe_<variante>_<frente>.tbx (a = garagem à esquerda de quem olha da rua; b = espelhada).
"""
from __future__ import annotations

import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
from casa_br_tbx import LAJE, MUROS, OBJ, PAREDES, PISOS, PORTOES, _moveis  # noqa: E402
from favela_tbx import Modulo  # noqa: E402
from predio_br_tbx import EM_CIMA as EM_CIMA_BR, FRENTES, GIRO, pecas8  # noqa: E402
from tbx_mao import Predio  # noqa: E402

W, H = 12, 14
JAN = "rsb_janelas_casa_01"
LAJES = "rsb_lajes_01"
MURETA = "rsb_muretas_favela_01"        # reboco branco de meia altura: O 28, N 29, poste SE 31
AGUA = "blends_natural_02_0"
BORDA_PISCINA = "location_community_park_01"

# fachada da rua e paredes dos lados (pecas8), piso da laje, muro da frente, portão social, portão de garagem do jogo
# (walls_garage_01: com verga até em cima, porque há andar sobre a garagem), janelas
VARIANTES = {
    "a": {"espelho": False, "fachada": 36, "lados": 0, "laje": 10, "muro": 12, "social": 4, "garagem": 0, "janela": 8},
    "b": {"espelho": True, "fachada": 32, "lados": 20, "laje": 8, "muro": 12, "social": 0, "garagem": 48, "janela": 8},
}


def _4(folha, w, n, e, s):
    return {o: {"0,0": f"{folha}_{i:03d}"} for o, i in zip("WNES", (w, n, e, s))}


def _linha(folha, w, n, e, s):
    """Móvel de duas peças lado a lado, encostado na parede; cada par = (0,0), (a seguinte)."""
    return {o: {"0,0": f"{folha}_{p[0]:03d}", ("0,1" if o in "WE" else "1,0"): f"{folha}_{p[1]:03d}"}
            for o, p in zip("WNES", (w, n, e, s))}


def _fundo(folha, w, n, e, s):
    """Móvel de duas peças que sai da parede (cama de solteiro, banheira, espreguiçadeira)."""
    return {o: {"0,0": f"{folha}_{p[0]:03d}", ("1,0" if o in "WE" else "0,1"): f"{folha}_{p[1]:03d}"}
            for o, p in zip("WNES", (w, n, e, s))}


# lados (= costas) da lista oficial do BuildingEd (BuildingFurniture.txt, K91)
SOF2, SOF3 = "furniture_seating_indoor_02", "furniture_seating_indoor_03"
ARM1, ARM2 = "furniture_storage_01", "furniture_storage_02"
DEC = "walls_decoration_01"
BAR, REC, GEL = "location_restaurant_bar_01", "recreational_01", "appliances_refrigeration_01"
MOVEIS = {
    "sofa_branco": _linha(SOF2, (27, 26), (24, 25), (29, 28), (30, 31)),
    "poltrona_branca": _4(SOF2, 21, 20, 22, 23),
    "sofa_couro": _linha(SOF3, (113, 112), (114, 115), (119, 118), (116, 117)),
    "poltrona_preta": _4(SOF3, 40, 41, 42, 43),
    "cama_luxo": {"W": {"0,0": "furniture_bedding_01_014", "0,1": "furniture_bedding_01_012", "1,0": "furniture_bedding_01_015", "1,1": "furniture_bedding_01_013"},
                  "N": {"0,0": "furniture_bedding_01_005", "0,1": "furniture_bedding_01_004", "1,0": "furniture_bedding_01_007", "1,1": "furniture_bedding_01_006"},
                  "E": {"0,0": "furniture_bedding_01_082", "0,1": "furniture_bedding_01_080", "1,0": "furniture_bedding_01_083", "1,1": "furniture_bedding_01_081"},
                  "S": {"0,0": "furniture_bedding_01_073", "0,1": "furniture_bedding_01_072", "1,0": "furniture_bedding_01_075", "1,1": "furniture_bedding_01_074"}},
    "cama_azul": _fundo("furniture_bedding_01", (10, 11), (9, 8), (78, 79), (77, 76)),
    "armario_preto": _linha(ARM1, (25, 24), (26, 27), (31, 30), (28, 29)),
    "comoda_preta": _4(ARM1, 32, 33, 34, 35),
    "penteadeira": _4(ARM1, 66, 67, 64, 65),
    "cristaleira": _linha(ARM2, (33, 32), (34, 35), (37, 36), (38, 39)),
    "armario_aco": _4(ARM2, 1, 0, 3, 2),
    "mesa_vidro": {"W": {"0,0": "furniture_tables_low_01_011", "0,1": "furniture_tables_low_01_010"},
                   "N": {"0,0": "furniture_tables_low_01_008", "1,0": "furniture_tables_low_01_009"}},
    "som": _4(REC, 78, 76, 79, 77),
    "sinuca": {"W": {"0,0": f"{REC}_007", "0,1": f"{REC}_006"}, "N": {"0,0": f"{REC}_002", "1,0": f"{REC}_003"}},
    "jukebox": {"W": {"0,0": f"{REC}_000"}, "N": {"0,0": f"{REC}_001"}},
    "fliper": _4(REC, 21, 20, 22, 23),
    "fliper2": _4(REC, 17, 16, 18, 19),
    "balcao": _4(BAR, 19, 21, 23, 17),
    "prateleira_bar": {"W": {"0,0": f"{BAR}_074", "0,1": f"{BAR}_073", "0,2": f"{BAR}_072"},
                       "N": {"0,0": f"{BAR}_064", "1,0": f"{BAR}_065", "2,0": f"{BAR}_066"},
                       "E": {"0,0": f"{BAR}_125", "0,1": f"{BAR}_124", "0,2": f"{BAR}_123"},
                       "S": {"0,0": f"{BAR}_120", "1,0": f"{BAR}_121", "2,0": f"{BAR}_122"}},
    # cada banqueta do jogo tem uma peça só; na lista oficial cada modelo ficou com um lado
    "banqueta": {"W": {"0,0": f"{BAR}_025"}, "N": {"0,0": f"{BAR}_026"},
                 "E": {"0,0": "location_restaurant_diner_01_042"}, "S": {"0,0": "location_community_medical_01_010"}},
    "geladeira_bebida": _4(GEL, 23, 22, 37, 36),
    "geladeira_inox": _4(GEL, 9, 8, 11, 10),
    "frigobar": _4(GEL, 24, 25, 27, 26),
    "freezer": _4(GEL, 49, 48, 51, 50),
    "fogao_inox": _4("appliances_cooking_01", 4, 5, 6, 7),
    "lavatorio": _4("fixtures_sinks_01", 13, 12, 29, 28),       # de coluna: as cubas 000..011 são de embutir
    "banheira": _fundo("fixtures_bathroom_01", (26, 27), (25, 24), (54, 55), (53, 52)),
    "espreguicadeira": _fundo("furniture_seating_outdoor_01", (26, 27), (25, 24), (30, 31), (29, 28)),
    "mesa_plastica": {"W": {"0,0": "furniture_tables_high_01_044", "1,0": "furniture_tables_high_01_045"},
                      "N": {"0,0": "furniture_tables_high_01_047", "0,1": "furniture_tables_high_01_046"}},
    "mesa_baixa": {"W": {"0,0": "furniture_tables_low_01_021"}, "N": {"0,0": "furniture_tables_low_01_020"}},
}
# Em cima de outro móvel: camada Furniture, escrito DEPOIS do móvel de baixo. Na WallFurniture, o que
# tem costas N ou W é compilado antes dos móveis e some atrás deles.
EM_CIMA = {
    **{n: EM_CIMA_BR[n] for n in ("tv_rack", "abajur", "cafeteira", "telefone")},
    "chopeira": _4(BAR, 34, 35, 32, 33),
    "microondas": _4("appliances_cooking_01", 24, 25, 26, 27),
    "computador": _4("appliances_com_01", 73, 72, 75, 74),
    "radio": _4("appliances_radio_01", 9, 8, 11, 10),
    "lampada_sinuca": {"W": {"0,0": f"{REC}_087", "0,1": f"{REC}_086"}, "N": {"0,0": f"{REC}_084", "1,0": f"{REC}_085"}},
}
PAREDE = {   # penduradas (camada WallFurniture)
    "mar": {"W": {"0,0": f"{DEC}_041", "0,1": f"{DEC}_040"}, "N": {"0,0": f"{DEC}_044", "1,0": f"{DEC}_045"}},
    "mata": {"W": {"0,0": f"{DEC}_055", "0,1": f"{DEC}_054"}, "N": {"0,0": f"{DEC}_052", "1,0": f"{DEC}_053"}},
    "farol": {"W": {"0,0": f"{DEC}_043"}, "N": {"0,0": f"{DEC}_042"}},
    "retrato": {"W": {"0,0": f"{DEC}_056"}, "N": {"0,0": f"{DEC}_057"}},
    "espelho_ouro": _4(DEC, 37, 36, 39, 38),
    "cartaz1": {"W": {"0,0": "walls_decoration_03_044"}, "N": {"0,0": "walls_decoration_03_036"}},
    "cartaz2": {"W": {"0,0": "walls_decoration_03_012"}, "N": {"0,0": "walls_decoration_03_004"}},
    "tacos": {"W": {"0,0": f"{REC}_004"}, "N": {"0,0": f"{REC}_005"}},
}


# sem peça para as costas a leste/sul
SO_OESTE_NORTE = {"quadro", "mar", "mata", "farol", "retrato", "cartaz1", "cartaz2", "espelho_peq", "relogio",
                  "tacos", "jukebox"}
ESPELHO = {"W": "E", "E": "W"}


class Chefe(Modulo):
    def lado(self, orient):
        """Lado de verdade (depois do espelho e do giro) de um lado da planta."""
        o = ESPELHO.get(orient, orient) if self.espelho else orient
        for _ in range(self.k):
            o = GIRO[o]
        return o

    def mob(self, nivel, movel, x, y, orient):
        """Peça que só existe virada para o sul ou o leste sai quando o giro a poria de cara para a
        parede; as outras seguem a regra do Casa/Girado."""
        if self.p.moveis[movel][0] in SO_OESTE_NORTE and self.lado(orient) not in "WN":
            return
        super().mob(nivel, movel, x, y, orient)

    def contorno(self, nivel, bordas, w, n, se=None):
        """Mureta ou muro em volta de uma área: `bordas` = {(x, y, "N"|"W")} na planta. As peças N vão
        na camada Walls e as O na Walls2, porque depois de girar as duas podem cair no mesmo tile (um
        dicionário por camada: a segunda apagava a primeira). `se` = poste do canto de fora."""
        g = {self.borda(*b) for b in bordas}
        for x, y, d in g:
            self.p.pintar(nivel, x, y, n if d == "N" else w, "Walls" if d == "N" else "Walls2")
        if se:
            for x, y, d in g:
                if d == "W" and (x - 1, y + 1, "N") in g and not {(x, y + 1, "N"), (x, y + 1, "W")} & g:
                    self.p.pintar(nivel, x, y + 1, se, "Walls")


def _volta(tiles):
    """Bordas de fora de um conjunto de tiles."""
    b = set()
    for x, y in tiles:
        b |= {(x, y, "N")} if (x, y - 1) not in tiles else set()
        b |= {(x, y, "W")} if (x - 1, y) not in tiles else set()
        b |= {(x, y + 1, "N")} if (x, y + 1) not in tiles else set()
        b |= {(x + 1, y, "W")} if (x + 1, y) not in tiles else set()
    return b


def montar(variante: str, frente: str = "S") -> Predio:
    v = VARIANTES[variante]
    k = FRENTES[frente]
    base = Predio(W, H, 3) if k % 2 == 0 else Predio(H, W, 3)
    p = Chefe(base, k, W, H, espelho=v["espelho"])
    E = p.entrada
    ext = E("exterior_walls", pecas8(PAREDES, v["lados"]))
    rua = E("exterior_walls", pecas8(PAREDES, v["fachada"]))     # revestimento só na frente, como se faz aqui
    branco = E("interior_walls", pecas8(PAREDES, 20))
    azulejo = E("interior_walls", pecas8(PAREDES, 36))
    vinho = E("interior_walls", pecas8("walls_interior_house_01", 32))
    ameixa = E("interior_walls", pecas8("walls_interior_house_03", 4))
    madeira = E("interior_walls", pecas8("walls_interior_house_02", 20))
    azul = E("interior_walls", pecas8("walls_interior_house_02", 4))

    def folha_porta(b):
        n = [f"fixtures_doors_01_{b + i:03d}" for i in range(4)]
        return E("doors", {"West": n[0], "North": n[1], "WestOpen": n[2], "NorthOpen": n[3]})

    porta, porta_nobre, porta_vidro, porta_aco = (folha_porta(b) for b in (0, 12, 40, 52))
    moldura = E("door_frames", {"West": "fixtures_doors_frames_01_000", "North": "fixtures_doors_frames_01_001"})
    janela = E("windows", {"West": f"{JAN}_{v['janela']}", "North": f"{JAN}_{v['janela'] + 1}"})
    veneziana = E("windows", {"West": f"{JAN}_16", "North": f"{JAN}_17"})
    escada = E("stairs", {"West1": "fixtures_stairs_01_000", "West2": "fixtures_stairs_01_001", "West3": "fixtures_stairs_01_002",
                          "North1": "fixtures_stairs_01_008", "North2": "fixtures_stairs_01_009", "North3": "fixtures_stairs_01_010"})
    piso = lambda n: E("floors", {"Floor": n})  # noqa: E731
    porcelanato, tacos = piso(f"{PISOS}_003"), piso("floors_interior_tilesandwood_01_040")
    granito = piso("floors_interior_tilesandwood_01_020")        # preto lustroso do bar
    cimento = piso(f"{PISOS}_002")
    topo = E("roof_tops", {q: f"{LAJES}_000" for q in ("West1", "West2", "West3", "North1", "North2", "North3")})
    cap = E("roof_caps", {"CapRiseE1": "walls_exterior_roofs_01_096", "CapRiseE2": "walls_exterior_roofs_01_097",
                          "CapRiseE3": "walls_exterior_roofs_01_098", "CapFallE1": "walls_exterior_roofs_01_104",
                          "CapFallE2": "walls_exterior_roofs_01_105", "CapFallE3": "walls_exterior_roofs_01_106",
                          "CapRiseS1": "walls_exterior_roofs_01_109", "CapRiseS2": "walls_exterior_roofs_01_108",
                          "CapRiseS3": "walls_exterior_roofs_01_107", "CapFallS1": "walls_exterior_roofs_01_101",
                          "CapFallS2": "walls_exterior_roofs_01_100", "CapFallS3": "walls_exterior_roofs_01_099"})
    slope = E("roof_slopes", {"SlopeS1": "roofs_01_000", "SlopeS2": "roofs_01_001", "SlopeS3": "roofs_01_002",
                              "SlopeE1": "roofs_01_005", "SlopeE2": "roofs_01_004", "SlopeE3": "roofs_01_003"})
    forro = E("ceiling", {"Ceiling": "ceilings_01_000"})
    base.attrs = {"ExteriorWall": ext, "ExteriorWallTrim": 0, "Door": porta, "DoorFrame": moldura, "Window": janela,
                  "Curtains": 0, "Shutters": 0, "Stairs": escada, "RoofCap": cap, "RoofSlope": slope, "RoofTop": topo,
                  "GrimeWall": 0}
    M = _moveis(p)
    M.update({n: p.movel(n, o) for n, o in MOVEIS.items()})
    M.update({n: p.movel(f"{n}_em_cima", o) for n, o in EM_CIMA.items()})
    M.update({n: p.movel(n, o, "WallFurniture") for n, o in PAREDE.items()})
    CORES = {"hall": "37 228 228", "livingroom": "233 112 19", "bedroom": "26 26 52", "bathroom": "15 66 251",
             "kitchen": "200 40 40", "laundry": "50 109 111", "bar": "120 60 20", "garagestorage": "90 90 90",
             "closet": "140 100 60", "office": "60 140 60", "druglab": "110 20 110"}

    def sala(nv, nome, x, y, w, h, pis, parede):
        p.sala(nv, p.comodo(nome, CORES[nome], parede, pis, forro), x, y, w, h)

    def m(nome, x, y, o, nv=0):
        p.mob(nv, M[nome], x, y, o)

    # ================= térreo
    sala(0, "bar", 0, 0, 6, 4, granito, vinho)
    sala(0, "kitchen", 6, 0, 6, 4, porcelanato, azulejo)
    sala(0, "hall", 3, 4, 3, 5, porcelanato, branco)
    sala(0, "bathroom", 0, 4, 3, 2, porcelanato, azulejo)          # lavabo
    sala(0, "laundry", 0, 6, 3, 3, porcelanato, azulejo)
    sala(0, "livingroom", 6, 4, 6, 7, porcelanato, branco)
    sala(0, "garagestorage", 0, 9, 6, 5, cimento, branco)
    p.escada(0, 5, 5, escada)

    p.porta(0, 7, 11, "N", porta_nobre, moldura)
    for x, y, d in ((6, 8, "W"), (10, 4, "N"), (3, 4, "N"), (3, 4, "W"), (3, 7, "W"), (4, 9, "N")):
        p.porta(0, x, y, d, porta, moldura)
    for nv, x, y, d, n in ((0, 6, 11, "N", 6), (0, 6, 11, "W", 3), (1, 6, 11, "N", 6), (1, 0, 12, "N", 6), (1, 6, 11, "W", 1),
                           (2, 3, 9, "N", 2)):
        p.parede(nv, x, y, d, n, rua, branco)
    janela_na_rua = E("exterior_walls", {"West": f"{PAREDES}_{v['fachada'] + 8:03d}", "North": f"{PAREDES}_{v['fachada'] + 9:03d}"})

    def janela_rua(nv, x, y, peca):
        """Janela na fachada. O KnoxMap faz a parede em volta da janela sempre com a parede externa do
        prédio, mesmo numa parede posta à mão (aparecia um quadrado da cor dos lados); por isso, quando
        a fachada é vista por fora (rua ao S ou E), vai a peça de parede já com o vão e a janela pintada."""
        if k in (0, 1):
            p.parede(nv, x, y, "N", 1, janela_na_rua, branco)
            p.borda_pintada(nv, x, y, "N", {"N": f"{JAN}_{peca + 1}", "W": f"{JAN}_{peca}"}, "Windows")
        else:
            p.janela(nv, x, y, "N", veneziana if peca == 16 else janela)
    for x in (9, 10):
        janela_rua(0, x, 11, v["janela"])
    for x, y, d in ((W, 5, "W"), (W, 9, "W"), (8, 0, "N"), (4, 0, "N"), (0, 4, "W"), (0, 7, "W")):
        p.janela(0, x, y, d, janela)

    # sala: TV grande entre as caixas de som, tapete com mesa de vidro, sofá de frente; sinuca na frente
    m("rack", 6, 5, "W")
    m("tv", 6, 5, "W")
    m("som", 6, 4, "W")
    m("som", 6, 6, "W")
    m("sofa_branco", 11, 5, "E")
    m("tapete_largo", 8, 5, "N")
    m("mesa_vidro", 9, 5, "W")
    m("poltrona_branca", 9, 7, "S")
    for y in (4, 7):
        m("criado_mudo", 11, y, "E")
        m("abajur", 11, y, "E")
    m("planta", 6, 7, "W")
    m("sinuca", 9, 9, "N")
    m("lampada_sinuca", 9, 9, "N")
    m("tacos", 6, 9, "W")
    m("jukebox" if p.lado("W") in "WN" else "planta", 6, 10, "W")
    m("capacho", 7, 10, "N")
    m("mar", 7, 4, "N")
    m("planta", 11, 10, "S")
    m("interruptor", 8, 10, "S")
    # bar: estante de bebidas, corredor de quem serve, balcão com chopeira, banquetas; fliperama
    m("prateleira_bar", 0, 0, "W")
    m("geladeira_bebida", 0, 3, "W")
    for y in range(3):
        m("balcao", 2, y, "E")
        m("banqueta", 3, y, "W")
    m("chopeira", 2, 1, "E")
    m("fliper", 5, 0, "E")
    m("fliper2", 5, 2, "E")
    m("cartaz1", 1, 0, "N")
    m("cartaz2", 2, 0, "N")
    m("relogio", 3, 0, "N")
    m("interruptor", 5, 3, "S")
    # cozinha
    m("geladeira_inox", 6, 0, "N")
    m("fogao_inox", 7, 0, "N")
    m("bancada", 8, 0, "N")
    m("pia_cozinha", 8, 0, "N")                 # cuba de embutir: precisa da bancada embaixo
    m("bancada", 9, 0, "N")
    m("bancada", 10, 0, "N")
    m("microondas", 9, 0, "N")
    m("cafeteira", 10, 0, "N")
    m("armario_alto", 9, 0, "N")
    m("armario_alto", 10, 0, "N")
    m("lixeira", 11, 3, "E")
    m("cristaleira", 11, 1, "E")
    m("mesa_jantar", 7, 2, "W")
    m("cadeira", 6, 2, "W")
    m("cadeira", 9, 2, "E")
    m("cadeira", 7, 3, "S")
    m("planta", 6, 3, "S")
    m("relogio", 6, 1, "W")
    m("interruptor", 11, 3, "S")
    # hall
    m("planta", 3, 8, "S")
    m("espelho_ouro", 3, 5, "W")
    m("interruptor", 3, 6, "W")
    # lavabo
    m("vaso", 0, 4, "W")
    m("lavatorio", 0, 5, "W")
    m("espelho_peq", 0, 5, "W")
    m("tapete_banho", 1, 4, "W")
    m("planta", 2, 5, "S")
    m("interruptor", 1, 5, "S")
    # área de serviço
    m("tanque", 0, 6, "N")
    m("maquina_lavar", 1, 6, "N")
    m("estante", 0, 8, "W")
    m("interruptor", 1, 8, "S")
    # garagem: portões de 3 tiles na rua, armários de aço no fundo
    m("armario_aco", 0, 9, "W")
    m("armario_aco", 0, 10, "W")
    m("caixa", 0, 12, "W")
    m("interruptor", 2, 9, "N")
    p.parede(0, 0, H, "N", 6, 0)
    for x0 in (0, 3):                       # como o KnoxMap: 3 portas ligadas, em +x na parede N e em -y na O
        bordas = [p.borda(x0 + i, H, "N") for i in range(3)]
        bordas.sort(key=lambda b: b[0] if b[2] == "N" else -b[1])
        for i, b in enumerate(bordas):
            n = [f"walls_garage_01_{v['garagem'] + j + i:03d}" for j in (0, 3, 8, 11)]
            base.porta(0, *b, E("doors", {"West": n[0], "North": n[1], "WestOpen": n[2], "NorthOpen": n[3]}))

    # jardim da frente
    for y in range(11, H):
        for x in range(6, W):
            p.peca_chao(0, x, y, f"{PISOS}_00{0 if x in (7, 8) else 1}")
    p.pintar(0, 10, 12, "location_entertainment_gallery_02_52")   # estátua branca no meio do canteiro
    for x, y in ((9, 13), (11, 13), (11, 11), (9, 11)):
        m("espada", x, y, "N")
    muro = {(W, y, "W") for y in range(11, H)} | {(x, H, "N") for x in range(6, W) if x != 7}
    p.contorno(0, muro, f"{MUROS}_{v['muro'] + 1}", f"{MUROS}_{v['muro']}")
    p.contorno(0, {(7, H, "N")}, f"{PORTOES}_{v['social']}", f"{PORTOES}_{v['social'] + 1}")
    p.borda_pintada(0, 8, H, "N", {"N": f"{OBJ}_19", "W": f"{OBJ}_23"}, "WallFurniture", um_lado=True)

    # ================= 1º andar
    sala(1, "bedroom", 6, 0, 6, 5, tacos, ameixa)                  # suíte
    sala(1, "closet", 6, 5, 3, 3, tacos, branco)
    sala(1, "bathroom", 9, 5, 3, 3, porcelanato, azulejo)
    sala(1, "bedroom", 6, 8, 6, 3, tacos, branco)
    sala(1, "bedroom", 0, 0, 6, 4, tacos, azul)                  # filhos
    sala(1, "bathroom", 0, 4, 3, 2, porcelanato, azulejo)
    sala(1, "druglab", 0, 6, 3, 3, porcelanato, branco)            # quartinho trancado (2 armários de aço)
    sala(1, "office", 0, 9, 6, 3, tacos, madeira)
    sala(1, "hall", 3, 4, 3, 5, tacos, branco)
    p.escada(1, 4, 5, escada)

    for x, y, d in ((7, 5, "N"), (10, 5, "N"), (6, 8, "W"), (3, 4, "N"), (3, 4, "W")):
        p.porta(1, x, y, d, porta, moldura)
    p.porta(1, 6, 4, "W", porta_nobre, moldura)
    p.porta(1, 4, 9, "N", porta_nobre, moldura)
    p.porta(1, 4, 12, "N", porta_vidro, moldura)
    p.porta(1, 1, 9, "N", porta_aco, moldura)
    for x, y, d in ((7, 0, "N"), (10, 0, "N"), (W, 3, "W"),
                    (1, 0, "N"), (4, 0, "N"), (0, 2, "W")):
        p.janela(1, x, y, d, veneziana)
    for x, y, peca in ((8, 11, 16), (10, 11, 16), (1, 12, v["janela"]), (2, 12, v["janela"])):
        janela_rua(1, x, y, peca)
    for x, y, d in ((W, 5, "W"), (0, 5, "W")):
        p.janela(1, x, y, d, janela)

    # suíte
    m("cama_luxo", 8, 0, "N", 1)
    for x in (7, 10):
        m("criado_mudo", x, 0, "N", 1)
        m("abajur", x, 0, "N", 1)
    m("tapete_largo", 8, 2, "N", 1)
    m("rack", 8, 4, "S", 1)
    m("tv", 8, 4, "S", 1)
    m("som", 9, 4, "S", 1)
    m("frigobar", 6, 2, "W", 1)
    m("comoda_preta", 6, 1, "W", 1)
    m("telefone", 6, 1, "W", 1)
    m("penteadeira", 11, 2, "E", 1)
    m("poltrona_branca", 11, 4, "E", 1)
    m("planta", 11, 0, "N", 1)
    m("espelho_ouro", 6, 1, "W", 1)
    m("mar", 8, 0, "N", 1)
    m("interruptor", 11, 1, "E", 1)
    # closet
    m("armario_preto", 6, 5, "W", 1)
    m("armario_preto", 8, 6, "E", 1)
    m("comoda_preta", 7, 7, "S", 1)
    m("tapete_cama", 7, 5, "W", 1)
    m("interruptor", 6, 7, "S", 1)
    # banheiro da suíte
    m("banheira", 11, 6, "S", 1)
    m("vaso", 9, 6, "W", 1)
    m("lavatorio", 9, 7, "W", 1)
    m("espelho_peq", 9, 7, "W", 1)
    m("tapete_banho", 10, 6, "W", 1)
    m("interruptor", 10, 7, "S", 1)
    # quarto
    m("cama_casal", 8, 8, "N", 1)
    m("criado_mudo", 10, 8, "N", 1)
    m("abajur", 10, 8, "N", 1)
    m("armario_preto", 11, 9, "E", 1)
    m("comoda", 6, 10, "W", 1)
    m("retrato", 6, 9, "W", 1)
    m("farol", 8, 8, "N", 1)
    m("tapete_cama", 8, 10, "N", 1)
    m("interruptor", 7, 10, "S", 1)
    # quarto dos filhos
    m("cama_azul", 0, 0, "N", 1)
    m("cama_azul", 2, 0, "N", 1)
    m("criado_mudo", 1, 0, "N", 1)
    m("abajur", 1, 0, "N", 1)
    m("rack", 5, 1, "E", 1)
    m("tv_rack", 5, 1, "E", 1)
    m("fliper", 5, 3, "E", 1)
    m("guarda_roupa", 0, 3, "S", 1)
    m("tapete", 3, 1, "W", 1)
    m("cartaz2", 3, 0, "N", 1)
    m("cartaz1", 0, 1, "W", 1)
    m("interruptor", 2, 3, "S", 1)
    # banheiro
    m("box_chuveiro", 0, 4, "W", 1)
    m("vaso", 1, 5, "S", 1)
    m("lavatorio", 2, 5, "S", 1)
    m("tapete_banho", 1, 4, "W", 1)
    m("interruptor", 1, 4, "N", 1)
    # quartinho trancado: 2 armários de aço, como nos druglab do jogo; rádio na mesinha
    m("armario_aco", 0, 6, "N", 1)
    m("armario_aco", 1, 6, "N", 1)
    m("mesinha", 2, 7, "E", 1)
    m("radio", 2, 7, "E", 1)
    m("cadeira", 2, 8, "S", 1)
    m("interruptor", 0, 7, "W", 1)
    # escritório: a mesa de frente para quem entra
    m("mesa_porteiro", 2, 10, "E", 1)
    # o KnoxMap compila o 2º quadrado de um móvel comprido depois do que está em cima dele: o
    # computador vai no quadrado que ficar em primeiro depois do giro
    pc = min(((2, 10), (2, 11)), key=lambda q: p.t(*q))
    m("computador", *pc, "E", 1)
    m("cadeira_escritorio", 1, 21 - pc[1], "W", 1)       # no outro lugar da mesa: a frente do computador livre (K90)
    m("sofa_couro", 5, 10, "E", 1)
    m("estante", 3, 11, "S", 1)
    m("planta", 5, 9, "N", 1)
    m("mata", 0, 10, "W", 1)
    m("retrato", 2, 9, "N", 1)
    m("tapete", 3, 10, "W", 1)
    m("interruptor", 3, 11, "S", 1)
    # hall
    m("mata", 3, 5, "W", 1)
    m("interruptor", 3, 7, "W", 1)

    # varanda sobre a garagem
    varanda = {(x, y) for x in range(6) for y in range(12, H)}
    for x, y in varanda:
        p.peca_chao(1, x, y, f"{LAJES}_0{v['laje']:02d}")
    p.contorno(1, {b for b in _volta(varanda) if not (b[2] == "N" and b[1] == 12)},
               f"{MURETA}_28", f"{MURETA}_29", f"{MURETA}_31")
    m("cadeira_fio", 0, 13, "W", 1)
    m("mesa_baixa", 1, 13, "W", 1)
    m("cadeira_fio_verde", 2, 13, "E", 1)
    m("espada", 5, 13, "S", 1)
    m("espada", 5, 12, "S", 1)

    # ================= laje
    sala(2, "hall", 3, 4, 2, 5, porcelanato, branco)               # casinha da escada
    p.porta(2, 3, 9, "N", porta_vidro, moldura)
    p.janela(2, 3, 6, "W", janela)
    p.laje(2, 3, 4, 2, 5, topo, cap, slope)
    m("interruptor", 3, 4, "N", 2)
    laje = {(x, y) for x in range(W) for y in range(11)} | {(x, 11) for x in range(6)}
    agua = {(x, y) for x in range(8, 11) for y in range(1, 6)}
    casinha = {(x, y) for x in (3, 4) for y in range(4, 9)}
    for x, y in laje - casinha:
        beira = 7 <= x <= 11 and 0 <= y <= 6
        p.peca_chao(2, x, y, AGUA if (x, y) in agua else f"{PISOS}_000" if beira else f"{LAJES}_0{v['laje']:02d}")
    p.contorno(2, _volta(laje), f"{MURETA}_28", f"{MURETA}_29", f"{MURETA}_31")
    # borda da piscina como no jogo: em cima do piso ao norte e a oeste, em cima da água ao sul e a leste
    g = {p.t(*q) for q in agua}
    x0, x1, y0, y1 = min(a for a, _ in g), max(a for a, _ in g), min(b for _, b in g), max(b for _, b in g)
    for x in range(x0, x1 + 1):
        base.pintar(2, x, y0 - 1, f"{BORDA_PISCINA}_36", "FloorGrime")
        base.pintar(2, x, y1, f"{BORDA_PISCINA}_{32 if x == x1 else 36}", "FloorGrime")
    for y in range(y0, y1 + 1):
        base.pintar(2, x0 - 1, y, f"{BORDA_PISCINA}_{34 if y == y1 else 37}", "FloorGrime")
        if y != y1:
            base.pintar(2, x1, y, f"{BORDA_PISCINA}_37", "FloorGrime")
    base.pintar(2, x0 - 1, y0 - 1, f"{BORDA_PISCINA}_33", "FloorGrime")
    base.pintar(2, x1, y0 - 1, f"{BORDA_PISCINA}_35", "FloorGrime")
    # beira da piscina
    for x in (8, 10):
        m("espreguicadeira", x, 7, "S", 2)
    m("mesa_baixa", 9, 8, "N", 2)
    m("espada", 11, 0, "N", 2)
    m("espada", 11, 6, "N", 2)
    # churrasco
    p.pintar(2, 1, 0, f"{LAJE}_{4 if k % 2 else 3}")
    m("freezer", 2, 5, "E", 2)                                      # encostado na casinha
    m("som", 2, 0, "N", 2)
    m("som", 0, 0, "N", 2)
    m("mesa_plastica", 0, 3, "W", 2)
    m("cadeira_fio", 0, 2, "N", 2)
    m("cadeira_fio_azul", 1, 4, "S", 2)
    m("cadeira_fio_verde", 2, 3, "E", 2)
    m("lixeira", 0, 6, "W", 2)
    m("cadeira_fio_azul", 5, 9, "W", 2)
    m("mesa_baixa", 5, 10, "W", 2)
    m("cadeira_fio", 6, 10, "E", 2)
    p.pintar(2, 1, 10, f"{LAJE}_{11 if k % 2 == 0 else 12}")       # varal
    p.pintar_girado(2, 10, 10, {"S": f"{LAJE}_10", "E": f"{LAJE}_9", "N": f"{LAJE}_8", "W": f"{LAJE}_7"})
    p.pintar(3, 3, 5, f"{LAJE}_0")                                 # caixas d'água em cima da casinha
    p.pintar(3, 4, 7, f"{LAJE}_1")
    return base


def main() -> int:
    pasta = Path(sys.argv[1])
    pasta.mkdir(parents=True, exist_ok=True)
    for var in VARIANTES:
        for f in FRENTES:
            (pasta / f"chefe_{var}_{f}.tbx").write_text(montar(var, f).texto(), encoding="utf-8")
    print(f"{len(VARIANTES) * 4} plantas em {pasta}: variantes {list(VARIANTES)}, frentes {list(FRENTES)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
