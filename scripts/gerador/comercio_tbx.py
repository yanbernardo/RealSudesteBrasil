"""Comércio brasileiro de bairro, desenhado à mão para o BuildingEd (Kit Brasil, D-16, D-38; 28/12/2026).

Três prédios, cada um em 4 frentes (S, E, N, W; a cópia não gira no KnoxMap, K35):

1. **botequim** (11 x 11): botequim de esquina "Bar Ponto Certo" (nome fictício, kit_botequim.py),
   aberto para as duas ruas por portas de enrolar. A esquina fica à direita de quem olha da rua
   (`botequim_d_*`) ou à esquerda (`botequim_e_*`, planta espelhada).
   Salão com balcão de azulejo (estufa de salgados, chopeira, caixa), prateleira de bebidas e pia
   atrás do balcão, mesa de plástico amarela, sinuca; cozinha com fogão industrial, fritadeira
   e botijão, porta de serviço; depósito com engradados; 2 banheiros para os fregueses.
2. **padaria** (12 x 12): loja com balcão de vitrines, cestos de pão e café atrás do balcão, mesas,
   bebidas e sorvete; atrás, a produção (fornos, fogão, mesas de inox), depósito de farinha,
   banheiro dos funcionários (abre para o corredor de serviço, nunca para a produção) e porta de
   serviço no fundo do corredor.
3. **mercadinho** (11 x 12, 2 andares): sobrado comercial. Embaixo, loja com caixa, hortifrúti,
   gôndola, prateleiras, geladeiras, pão; depósito com porta de serviço, banheiro e copa dos
   funcionários. Em cima, a moradia do dono (sala, cozinha, área, banheiro, 2 quartos), com
   entrada própria pela rua (escada ao lado da loja).

Referências: guias do Sebrae e de layout de bar (salão + balcão + caixa perto da saída; cozinha,
depósito e banheiros ao fundo; produção da padaria separada da loja, estoque de matéria-prima e
sanitário sem porta para a produção) e sobrados comerciais brasileiros com "salão, cozinha, depósito
e banheiros" no térreo e moradia em cima com acesso independente.

Loot (nome do cômodo; Distributions.lua do jogo): `bar`, `barstorage`, `restaurantkitchen` (a
`barkitchen` do jogo só tem bebida; a cozinha do botequim faz prato feito), `bakery`,
`bakerykitchen` (também no depósito: "metal_shelves" ali cai na lista BakeryKitchenStorage, a farinha),
`grocery`, `grocerystorage`, `kitchen` (copa) e os cômodos de casa em cima.

Portas de enrolar: as do jogo (`walls_garage_02`, chapa cinza ondulada; abrem e fecham como portão de
garagem), pintadas ABERTAS, como em vários lugares do Knox County.

Uso: python -I -X utf8 comercio_tbx.py <pasta de saída> [botequim] [padaria] [mercadinho]
"""
from __future__ import annotations

import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
from tbx_mao import Predio  # noqa: E402
from predio_br_tbx import DE_PAREDE, DECOR, EM_CIMA, FRENTES, JOGO, PENDURADOS, SEM_GIRO_SOME, TAPETES, pecas8  # noqa: E402
from casa_br_tbx import CATALOGO, KIT, Casa  # noqa: E402

BOT = "rsb_botequim_01"
P_BOT = "rsb_paredes_botequim_01"      # bases de pecas8: 0 azulejo do salão, 4 verde-claro, 16 fachada amarela, 20 verde
P_CASA = "rsb_paredes_casa_01"         # 0 grafiato amarelo, 4 verde-claro, 16 pêssego, 20 branco, 36 cerâmica com filete
PISO_BOT = "rsb_pisos_botequim_01"     # 0 ladrilho hidráulico, 1 xadrez, 2 granilite, 3 lajota vermelha
PISO_CASA = "rsb_pisos_casa_01"        # 1 ardósia, 3 cerâmica branca 45, 4 cimentado
LAJE = "rsb_objetos_laje_01"
JAN = "rsb_janelas_casa_01"
ENROLAR = "walls_garage_02"


def _1(folha, w, n, e, s):
    """Peça de 1 quadrado nos 4 lados (lado = COSTAS)."""
    f = lambda i: {"0,0": f"{folha}_{i:03d}"}  # noqa: E731
    return {o: f(i) for o, i in (("W", w), ("N", n), ("E", e), ("S", s)) if i is not None}


def _2(folha, w, n, e, s):
    """Peça de 2 quadrados nos 4 lados: w/e = (peça de cima, de baixo), n/s = (da esquerda, da direita)."""
    out = {}
    for o, par, seg in (("W", w, "0,1"), ("E", e, "0,1"), ("N", n, "1,0"), ("S", s, "1,0")):
        if par:
            out[o] = {"0,0": f"{folha}_{par[0]:03d}", seg: f"{folha}_{par[1]:03d}"}
    return out


def _3(folha, w, n, e, s):
    out = {}
    for o, t, vert in (("W", w, True), ("E", e, True), ("N", n, False), ("S", s, False)):
        if t:
            out[o] = {(f"0,{i}" if vert else f"{i},0"): f"{folha}_{p:03d}" for i, p in enumerate(t)}
    return out


# Lados conferidos em vendor/PZMappingTools/config/BuildingFurniture.txt (orient = COSTAS, K91).
LOJA = {
    # ---- Kit Brasil (rsb_botequim_01; sem lista oficial). Balcão: "costas" = lado do FREGUÊS (azulejo),
    # a frente (portas e prateleiras) é do atendente, como o balcão de bar do jogo
    "balcao": {"S": {"0,0": f"{BOT}_0"}, "E": {"0,0": f"{BOT}_1"}, "N": {"0,0": f"{BOT}_2"}, "W": {"0,0": f"{BOT}_3"}},
    "balcao_estufa": {"S": {"0,0": f"{BOT}_4"}, "E": {"0,0": f"{BOT}_5"}, "N": {"0,0": f"{BOT}_6"}, "W": {"0,0": f"{BOT}_7"}},
    "freezer_sorvete": {"N": {"0,0": f"{BOT}_8"}, "W": {"0,0": f"{BOT}_9"}, "S": {"0,0": f"{BOT}_10"}, "E": {"0,0": f"{BOT}_11"}},
    # a cervejeira do kit só existe de frente (sul e leste): de costas entra a geladeira de porta de
    # vidro do jogo, da qual ela copia as propriedades
    "cervejeira": {"N": {"0,0": f"{BOT}_12"}, "W": {"0,0": f"{BOT}_13"},
                   "E": {"0,0": "appliances_refrigeration_01_037"}, "S": {"0,0": "appliances_refrigeration_01_036"}},
    "cad_amarela": {"N": {"0,0": f"{BOT}_14"}, "W": {"0,0": f"{BOT}_15"}, "S": {"0,0": f"{BOT}_16"}, "E": {"0,0": f"{BOT}_17"}},
    "cad_branca": {"N": {"0,0": f"{BOT}_18"}, "W": {"0,0": f"{BOT}_19"}, "S": {"0,0": f"{BOT}_20"}, "E": {"0,0": f"{BOT}_21"}},
    "mesa_amarela": {o: {"0,0": f"{BOT}_22"} for o in "NWSE"},
    "mesa_branca": {o: {"0,0": f"{BOT}_23"} for o in "NWSE"},
    "engradados": {o: {"0,0": f"{BOT}_24"} for o in "NWSE"},
    "pilha_cadeiras": {o: {"0,0": f"{BOT}_25"} for o in "NWSE"},
    # ---- jogo base
    "prateleira_bebida": _3("location_restaurant_bar_01", (39, 38, 37), (29, 30, 31), (117, 116, 115), (112, 113, 114)),
    "sinuca": _2("recreational_01", (7, 6), (2, 3), None, None),
    "fogao_ind": _1("appliances_cooking_01", 12, 13, 14, 15),
    "fritadeira": _1("appliances_cooking_01", 52, 53, 54, 55),
    "forno": _2("appliances_cooking_01", (41, 40), (42, 43), (49, 48), (50, 51)),
    "inox": _1("fixtures_counters_01", 35, 37, 39, 33),
    # lavatório de coluna: a pia de banheiro das casas (peças 0 a 3) é cuba de embutir e flutua sem balcão
    "pia_banheiro": _1("fixtures_sinks_01", 13, 12, 29, 28),
    "geladeira_ind": _1("appliances_refrigeration_01", 41, 40, 43, 42),
    "geladeira_vidro": _1("appliances_refrigeration_01", 23, 22, 37, 36),
    "freezer": _1("appliances_refrigeration_01", 49, 48, 51, 50),
    "estante_metal": _1("furniture_shelving_01", 29, 28, 30, 31),
    "mesa_inox": _2("furniture_tables_high_01", (49, 48), (50, 51), None, None),
    "vitrine": _2("location_shop_generic_01", (33, 32), (34, 35), (113, 112), (114, 115)),
    "gondola": {"W": {f"0,{i}": f"location_shop_greenes_01_{63 - i:03d}" for i in range(4)},
                "N": {f"{i},0": f"location_shop_greenes_01_{56 + i:03d}" for i in range(4)}},
    "prateleira": _2("location_shop_generic_01", (75, 74), (72, 73), (79, 78), (76, 77)),
    "revisteiro": _2("location_shop_generic_01", (27, 26), (25, 24), (105, 104), (106, 107)),
    "hortifruti": _1("location_shop_greenes_01", 25, 24, 26, 27),
    "cestao_pao": _1("location_shop_greenes_01", 29, 28, 30, 31),
    "caixote_feira": _1("location_shop_greenes_01", 37, 38, None, None),
    "papelao": _1("furniture_storage_02", 16, 17, 18, 19),
    "armario_func": _1("furniture_storage_02", 12, 13, 14, 15),
    "vaso_bar": _1("fixtures_bathroom_01", 5, 4, 6, 7),
    "lixo_grande": {o: {"0,0": "trashcontainers_01_17"} for o in "WNES"},
    "lixo_redondo": {o: {"0,0": "trashcontainers_01_20"} for o in "WNES"},
}
LOJA_EM_CIMA = {   # em cima do balcão ou da bancada. Camada Furniture, escrita DEPOIS do móvel de baixo: na
    # WallFurniture, o que tem costas N ou W é compilado antes dos móveis e some atrás deles
    "pia_inox": _1("fixtures_sinks_01", 16, 17, 18, 19),
    "pia_cozinha": _1("fixtures_sinks_01", 8, 9, 10, 11),
    "caixa_reg": _1("location_shop_accessories_01", 0, 1, 3, 2),
    "chopeira": _1("location_restaurant_bar_01", 34, 35, 32, 33),
    "espresso": _1("appliances_cooking_01", 60, 61, 63, 62),
}
LOJA_PAREDE = {
    "coifa": _1("appliances_cooking_01", 68, 69, 71, 70),
    "relogio_4": _1("walls_decoration_01", 104, 105, 107, 106),
    "espelho_wc": _1("walls_decoration_01", 11, 10, 25, 24),
    "lousa": {"N": {"0,0": f"{BOT}_28"}, "W": {"0,0": f"{BOT}_33"}},
    "quadro_barco": _1("walls_decoration_01", 40, 45, None, None),
    "secador": _1("fixtures_bathroom_01", 17, 16, 15, 14),
}
DE_EMBUTIR = {"pia_inox": "inox", "pia_cozinha": "bancada"}
SOME = SEM_GIRO_SOME | {"lousa", "quadro_barco", "caixote_feira"}   # sem a peça para o lado girado, saem
CORES = {"bar": "160 60 20", "barstorage": "120 90 40", "restaurantkitchen": "200 40 40", "bathroom": "15 66 251",
         "bakery": "240 180 90", "bakerykitchen": "220 120 60", "hall": "37 228 228", "grocery": "60 170 70",
         "grocerystorage": "40 110 50", "kitchen": "200 40 40", "livingroom": "233 112 19",
         "bedroom": "26 26 52", "laundry": "50 109 111"}


class Loja(Casa):
    """Casa (giro + espelho) com os móveis de loja, porta de enrolar, toldo e letreiro."""

    def __init__(self, w, h, andares, frente, espelho=False):
        k = FRENTES[frente]
        base = Predio(w, h, andares) if k % 2 == 0 else Predio(h, w, andares)
        super().__init__(base, k, w, h, espelho)
        self.base = base
        self.M = {n: base.movel(n, o) for n, o in {**JOGO, **KIT, **CATALOGO, **DECOR, **LOJA}.items()}
        self.M.update({n: base.movel(n, o, "WallFurniture") for n, o in {**DE_PAREDE, **PENDURADOS, **LOJA_PAREDE}.items()})
        self.M.update({n: base.movel(n, o) for n, o in {**EM_CIMA, **LOJA_EM_CIMA}.items()})
        self.M.update({n: base.movel(n, o, "FloorFurniture") for n, o in TAPETES.items()})
        E = base.entrada
        self.porta_t = {n: E("doors", {"West": f"fixtures_doors_01_{i:03d}", "North": f"fixtures_doors_01_{i + 1:03d}",
                                       "WestOpen": f"fixtures_doors_01_{i + 2:03d}", "NorthOpen": f"fixtures_doors_01_{i + 3:03d}"})
                        for n, i in (("madeira", 0), ("vidro", 40), ("aco", 52), ("vaivem", 60))}
        self.moldura = E("door_frames", {"West": "fixtures_doors_frames_01_000", "North": "fixtures_doors_frames_01_001"})
        self.jan = {n: E("windows", {"West": f"{JAN}_{i}", "North": f"{JAN}_{i + 1}"})
                    for n, i in (("aluminio", 0), ("branca", 8), ("quarto", 16))}
        self.escada_t = E("stairs", {"West1": "fixtures_stairs_01_000", "West2": "fixtures_stairs_01_001", "West3": "fixtures_stairs_01_002",
                                     "North1": "fixtures_stairs_01_008", "North2": "fixtures_stairs_01_009", "North3": "fixtures_stairs_01_010"})
        self.topo = E("roof_tops", {q: "rsb_lajes_01_000" for q in ("West1", "West2", "West3", "North1", "North2", "North3")})
        r = "walls_exterior_roofs_01"
        self.cap = E("roof_caps", {"CapRiseE1": f"{r}_096", "CapRiseE2": f"{r}_097", "CapRiseE3": f"{r}_098",
                                   "CapFallE1": f"{r}_104", "CapFallE2": f"{r}_105", "CapFallE3": f"{r}_106",
                                   "CapRiseS1": f"{r}_109", "CapRiseS2": f"{r}_108", "CapRiseS3": f"{r}_107",
                                   "CapFallS1": f"{r}_101", "CapFallS2": f"{r}_100", "CapFallS3": f"{r}_099"})
        self.slope = E("roof_slopes", {"SlopeS1": "roofs_01_000", "SlopeS2": "roofs_01_001", "SlopeS3": "roofs_01_002",
                                       "SlopeE1": "roofs_01_005", "SlopeE2": "roofs_01_004", "SlopeE3": "roofs_01_003"})
        self.forro = E("ceiling", {"Ceiling": "ceilings_01_000"})
        self.n_comodo = 0

    def fachada(self, folha, b):
        base = self.base
        base.attrs = {"ExteriorWall": base.entrada("exterior_walls", pecas8(folha, b)), "ExteriorWallTrim": 0,
                      "Door": self.porta_t["madeira"], "DoorFrame": self.moldura, "Window": self.jan["aluminio"],
                      "Curtains": 0, "Shutters": 0, "Stairs": self.escada_t, "RoofCap": self.cap,
                      "RoofSlope": self.slope, "RoofTop": self.topo, "GrimeWall": 0}

    def dentro(self, folha, b):
        return self.base.entrada("interior_walls", pecas8(folha, b))

    def piso(self, peca):
        return self.base.entrada("floors", {"Floor": peca})

    def comodo_novo(self, nivel, nome, retangulos, piso, parede):
        """Cômodo com id próprio (K81), feito de um ou mais retângulos (x, y, w, h)."""
        c = self.base.comodo(nome, CORES[nome], parede, piso, self.forro)
        for x, y, w, h in retangulos:
            self.sala(nivel, c, x, y, w, h)

    def m(self, nome, x, y, o, nivel=0):
        if nome in DE_EMBUTIR:                      # no jogo, toda cuba de embutir fica em cima de um balcão
            self.mob(nivel, self.M[DE_EMBUTIR[nome]], x, y, o)
        self.mob(nivel, self.M[nome], x, y, o)

    def mob(self, nivel, movel, x, y, orient):
        nome, _c, orients = self.p.moveis[movel]
        if nome in SOME:
            novo = {"E": "W", "W": "E"}.get(orient, orient) if self.espelho else orient
            for _ in range(self.k):
                novo = {"N": "W", "W": "S", "S": "E", "E": "N"}[novo]
            if novo not in orients:
                return
        super().mob(nivel, movel, x, y, orient)

    def banco(self, x, y, lado_balcao):
        """Banqueta de bar: a peça é igual de todo lado, mas o jogo só a lista de costas O e N. Fica com
        as costas do lado que deixa livre a frente (balcão a leste ou ao norte = N, senão O)."""
        lado = {"E": "W", "W": "E"}.get(lado_balcao, lado_balcao) if self.espelho else lado_balcao
        for _ in range(self.k):
            lado = {"N": "W", "W": "S", "S": "E", "E": "N"}[lado]
        a, b = self.t(x, y)
        self.p.mob(0, self.p.movel("banco", {o: {"0,0": "location_restaurant_bar_01_026"} for o in "WN"}), a, b,
                   "N" if lado in ("E", "N") else "W")

    def portas(self, nivel, lista):
        for x, y, d, tipo in lista:
            self.porta(nivel, x, y, d, self.porta_t[tipo], self.moldura)

    def janelas(self, nivel, lista, tipo="aluminio"):
        for x, y, d in lista:
            self.janela(nivel, x, y, d, self.jan[tipo])

    def porta_enrolar(self, nivel, bordas, aberta=True):
        """Porta de enrolar do jogo no lugar da parede em `bordas` [(x, y, d), ...] seguidas (2 ou mais).
        As partes se ligam ao longo de +x na parede N e de -y na parede O (IsoDoor), com a do meio repetida."""
        g = [self.borda(*b) for b in bordas]
        d = g[0][2]
        g.sort(key=lambda b: b[0] if d == "N" else -b[1])
        base = (3 if d == "N" else 0) + (8 if aberta else 0)
        for i, (x, y, _d) in enumerate(g):
            self.p.parede(nivel, x, y, d, 1, 0, 0)            # tira a parede automática desta borda
            parte = 0 if i == 0 else (2 if i == len(g) - 1 else 1)
            self.p.pintar(nivel, x, y, f"{ENROLAR}_{base + parte}", "Walls")

    def toldo(self, nivel, bordas, n, w):
        """Toldo pequeno do jogo (walls_decoration_01); só existe virado para sul e leste."""
        for x, y, d in bordas:
            self.borda_pintada(nivel, x, y, d, {"N": f"walls_decoration_01_{n}", "W": f"walls_decoration_01_{w}"},
                               "WallFurniture2", um_lado=True)

    def letreiro(self, nivel, b1, b2):
        """Letreiro do bar (2 peças) nas bordas vizinhas b1 e b2; lê-se da esquerda para a direita de
        quem olha da rua. Só há peças para fachada sul e leste."""
        g = [self.borda(*b) for b in (b1, b2)]
        if any(self.t(b[0], b[1]) != q[:2] for b, q in zip((b1, b2), g)):
            return
        d = g[0][2]
        g.sort(key=lambda b: b[0] if d == "N" else -b[1])
        for (x, y, _d), i in zip(g, (26, 27) if d == "N" else (31, 32)):
            self.p.pintar(nivel, x, y, f"{BOT}_{i}", "WallFurniture2")

    def cobertura(self, ultimo, caixa, antena=None):
        self.laje(ultimo, 0, 0, self.w0, self.h0, self.topo, self.cap, self.slope)
        self.pintar(ultimo + 1, *caixa, f"{LAJE}_0")                         # caixa d'água azul de 1000 L
        if antena:
            self.pintar(ultimo + 1, *antena, f"{LAJE}_{7 + (1 + self.k) % 4}")


# ================================================================ 1. botequim de esquina
def botequim(frente="S", espelho=False) -> Predio:
    W, H = 11, 11
    p = Loja(W, H, 1, frente, espelho)
    p.fachada(P_BOT, 16)
    salao, verde, branco = p.dentro(P_BOT, 0), p.dentro(P_BOT, 4), p.dentro(P_CASA, 20)
    ladrilho, lajota, granilite = (p.piso(f"{PISO_BOT}_{i:03d}") for i in (0, 3, 2))
    cimento = p.piso(f"{PISO_CASA}_004")
    p.comodo_novo(0, "restaurantkitchen", [(0, 0, 4, 4)], lajota, verde)
    p.comodo_novo(0, "barstorage", [(4, 0, 3, 4)], cimento, branco)
    p.comodo_novo(0, "bathroom", [(7, 0, 2, 3)], granilite, verde)
    p.comodo_novo(0, "bathroom", [(9, 0, 2, 3)], granilite, verde)
    p.comodo_novo(0, "bar", [(0, 4, W, 7), (7, 3, 4, 1)], ladrilho, salao)
    p.portas(0, [(3, 0, "N", "aco"), (1, 4, "N", "vaivem"), (4, 1, "W", "madeira"),
                 (8, 3, "N", "madeira"), (9, 3, "N", "madeira")])
    p.porta_enrolar(0, [(x, H, "N") for x in (5, 6, 7)])                     # rua da frente
    p.porta_enrolar(0, [(W, y, "W") for y in (6, 7, 8)])                     # rua do lado (esquina)
    p.janelas(0, [(2, H, "N"), (9, H, "N"), (W, 4, "W"), (0, 2, "W"), (5, 0, "N"), (7, 0, "N"), (10, 0, "N")])
    p.letreiro(0, (3, H, "N"), (4, H, "N"))
    p.letreiro(0, (W, 9, "W"), (W, 10, "W"))
    m = p.m
    # ---- atrás do balcão (x 0..2): pia, TV em cima da bancada, prateleira de bebidas, cervejeira
    m("lixo_redondo", 0, 4, "W")
    m("pia_inox", 0, 5, "W")
    m("inox", 0, 6, "W")
    m("tv_rack", 0, 6, "W")                                                  # TV do futebol, para o salão
    m("prateleira_bebida", 0, 7, "W")
    m("cervejeira", 0, 10, "W")
    # ---- balcão (x 3, y 5..10): o atendente passa por (3, 4)
    for y, nome in ((5, "balcao"), (6, "balcao_estufa"), (7, "balcao_estufa"), (8, "balcao"), (9, "balcao"), (10, "balcao")):
        m(nome, 3, y, "E")
    m("caixa_reg", 3, 5, "E")
    m("chopeira", 3, 8, "E")
    for y in (5, 7, 9):
        p.banco(4, y, "W")
    # ---- salão
    m("cervejeira", 5, 4, "N")
    m("mesa_amarela", 8, 5, "E")
    m("cad_amarela", 7, 5, "W")
    m("cad_amarela", 9, 5, "E")
    m("cad_amarela", 8, 6, "S")
    m("sinuca", 7, 8, "N")
    m("mesa_amarela", 9, 10, "N")
    m("cad_amarela", 8, 10, "W")
    m("cad_amarela", 10, 10, "E")
    m("freezer_sorvete", 7, 3, "W")
    m("planta", 10, 3, "E")
    m("relogio_4", 6, 4, "N")
    m("lousa", 3, 4, "N")
    m("interruptor", 0, 4, "N")
    # ---- cozinha
    m("botijao", 0, 0, "N")                                                  # no canto, ao lado do fogão
    m("fogao_ind", 1, 0, "N")
    m("coifa", 1, 0, "N")
    m("fritadeira", 2, 0, "N")
    m("pia_inox", 0, 2, "W")
    m("inox", 0, 3, "W")
    m("geladeira_ind", 3, 3, "E")
    m("lixo_redondo", 0, 1, "W")
    m("interruptor", 3, 2, "E")
    # ---- depósito
    m("estante_metal", 4, 0, "N")
    m("papelao", 5, 0, "N")                                                   # baixo, embaixo da janela
    m("estante_metal", 6, 0, "N")
    m("freezer", 6, 2, "E")
    m("engradados", 4, 3, "S")
    m("engradados", 5, 3, "S")
    m("pilha_cadeiras", 6, 3, "S")
    m("interruptor", 4, 2, "W")
    # ---- banheiros
    for x0, vx, px in ((7, 7, 8), (9, 10, 9)):
        m("vaso_bar", vx, 0, "N")
        m("pia_banheiro", px, 0, "N")
        m("espelho_wc", px, 0, "N")
        m("lixo_redondo", vx, 2, "S")
        m("interruptor", vx, 1, "W" if vx == x0 else "E")
    p.cobertura(0, (1, 1), (9, 1))
    return p.base


# ================================================================ 2. padaria
def padaria(frente="S") -> Predio:
    W, H = 12, 12
    p = Loja(W, H, 1, frente)
    p.fachada(P_CASA, 16)
    loja, azulejo, branco = p.dentro(P_CASA, 36), p.dentro(P_BOT, 4), p.dentro(P_CASA, 20)
    ceramica, granilite, cimento = p.piso(f"{PISO_CASA}_003"), p.piso(f"{PISO_BOT}_002"), p.piso(f"{PISO_CASA}_004")
    p.comodo_novo(0, "bakerykitchen", [(0, 0, 7, 6)], granilite, azulejo)       # produção
    p.comodo_novo(0, "hall", [(7, 0, 1, 6)], granilite, branco)                 # corredor de serviço
    p.comodo_novo(0, "bakerykitchen", [(8, 0, 4, 3)], cimento, branco)          # depósito de farinha
    p.comodo_novo(0, "bathroom", [(8, 3, 2, 3)], granilite, azulejo)            # funcionários
    p.comodo_novo(0, "bathroom", [(10, 3, 2, 3)], granilite, azulejo)           # fregueses
    p.comodo_novo(0, "bakery", [(0, 6, W, 6)], ceramica, loja)
    p.portas(0, [(7, 0, "N", "aco"), (3, 6, "N", "vaivem"), (7, 2, "W", "vaivem"), (8, 1, "W", "madeira"),
                 (8, 4, "W", "madeira"), (7, 6, "N", "madeira"), (10, 6, "N", "madeira"),
                 (4, H, "N", "vidro"), (5, H, "N", "vidro")])
    p.janelas(0, [(x, H, "N") for x in (1, 2, 7, 8, 9, 10)] + [(W, 7, "W"), (W, 10, "W"), (0, 10, "W")])
    p.janelas(0, [(0, 1, "W"), (0, 3, "W"), (8, 0, "N"), (W, 4, "W"), (5, 0, "N")], "branca")
    p.toldo(0, [(x, H, "N") for x in (0, 1, 2, 3, 6, 7, 8, 9, 10, 11)], 122, 123)
    m = p.m
    # ---- produção: fornos, fogão e pia no fundo; mesas de inox no meio, com volta livre
    m("forno", 0, 0, "N")
    m("forno", 2, 0, "N")
    m("fogao_ind", 4, 0, "N")
    m("coifa", 4, 0, "N")
    m("pia_inox", 5, 0, "N")
    m("inox", 6, 0, "N")
    m("inox", 0, 2, "W")
    m("inox", 0, 3, "W")
    m("geladeira_ind", 0, 4, "W")
    m("mesa_inox", 2, 3, "N")
    m("mesa_inox", 4, 3, "N")
    m("estante_metal", 5, 5, "S")
    m("estante_metal", 6, 5, "S")
    m("freezer", 1, 5, "S")
    m("lixo_grande", 2, 5, "S")
    m("interruptor", 4, 5, "S")
    m("relogio_4", 6, 0, "N")
    # ---- corredor de serviço
    m("lixo_redondo", 7, 3, "E")
    m("interruptor", 7, 5, "W")
    # ---- depósito de farinha
    for x in (9, 10):
        m("estante_metal", x, 0, "N")
    m("estante_metal", 11, 1, "E")
    m("papelao", 9, 2, "S")
    m("papelao", 10, 2, "S")
    m("interruptor", 8, 2, "W")
    # ---- banheiros
    m("vaso_bar", 9, 3, "N")
    m("pia_banheiro", 8, 3, "N")
    m("espelho_wc", 8, 3, "N")
    m("armario_func", 9, 5, "E")                                             # armário dos funcionários
    m("interruptor", 9, 4, "E")
    m("vaso_bar", 11, 3, "N")
    m("pia_banheiro", 10, 3, "N")
    m("espelho_wc", 10, 3, "N")
    m("lixo_redondo", 11, 5, "E")
    m("interruptor", 11, 4, "E")
    # ---- atrás do balcão (y 6..7): cestos de pão, café, pia
    m("cestao_pao", 0, 6, "N")
    m("cestao_pao", 1, 6, "N")
    m("cestao_pao", 2, 6, "N")
    m("inox", 4, 6, "N")
    m("espresso", 4, 6, "N")
    m("inox", 5, 6, "N")
    m("cafeteira", 5, 6, "N")
    m("pia_inox", 6, 6, "N")
    m("lousa", 5, 6, "N")
    m("interruptor", 8, 6, "N")
    # ---- balcão (y 8): vitrines de pão e doce, estufa de salgados, caixa; passagem em (7, 8)
    m("balcao", 0, 8, "S")
    m("vitrine", 1, 8, "N")
    m("vitrine", 3, 8, "N")
    m("balcao_estufa", 5, 8, "S")
    m("balcao", 6, 8, "S")
    m("caixa_reg", 6, 8, "S")
    # ---- loja: bebidas, sorvete, mesas
    m("geladeira_vidro", 9, 6, "N")
    m("planta", 11, 6, "E")
    m("freezer_sorvete", 11, 8, "E")
    for x in (1, 8):
        m("mesa_branca", x, 10, "N")
        m("cad_branca", x - 1, 10, "W")
        m("cad_branca", x + 1, 10, "E")
    m("planta", 11, 11, "E")
    m("relogio_4", 0, 9, "W")
    m("quadro_barco", 0, 11, "W")
    p.cobertura(0, (1, 1), (10, 1))
    return p.base


# ================================================================ 3. mercadinho com moradia em cima
def mercadinho(frente="S") -> Predio:
    W, H = 11, 12
    p = Loja(W, H, 2, frente)
    p.fachada(P_CASA, 4)
    branco, azulejo = p.dentro(P_CASA, 20), p.dentro(P_CASA, 36)
    ceramica, granilite, ardosia, cimento = (p.piso(f"{PISO_CASA}_003"), p.piso(f"{PISO_BOT}_002"),
                                             p.piso(f"{PISO_CASA}_001"), p.piso(f"{PISO_CASA}_004"))
    tacos = p.piso("floors_interior_tilesandwood_01_040")
    m = p.m
    # ---------------- térreo
    p.comodo_novo(0, "hall", [(0, 4, 2, 8)], ardosia, branco)                   # entrada da moradia
    p.comodo_novo(0, "grocerystorage", [(0, 0, 6, 4)], cimento, branco)
    p.comodo_novo(0, "bathroom", [(6, 0, 2, 4)], ceramica, azulejo)
    p.comodo_novo(0, "kitchen", [(8, 0, 3, 4)], ceramica, azulejo)              # copa dos funcionários
    p.comodo_novo(0, "grocery", [(2, 4, 9, 8)], granilite, branco)
    p.escada(0, 0, 6, p.escada_t)                                               # degraus (0, 6..8)
    p.portas(0, [(1, H, "N", "madeira"), (2, 0, "N", "aco"), (4, 4, "N", "vaivem"), (6, 2, "W", "madeira"),
                 (9, 4, "N", "madeira")])
    p.porta_enrolar(0, [(x, H, "N") for x in (6, 7, 8)])
    p.janelas(0, [(3, H, "N"), (10, H, "N"), (W, 1, "W"), (1, 0, "N"), (7, 0, "N"), (9, 0, "N"), (0, 10, "W")])
    p.toldo(0, [(x, H, "N") for x in (3, 4, 5, 9, 10)], 112, 113)
    # caixa: o atendente fica em x 2..3 e entra por (4, 7)
    for y in (8, 9, 10, 11):
        m("balcao", 4, y, "E")
    m("caixa_reg", 4, 9, "E")
    m("prateleira", 2, 8, "W")                                                  # cigarro, pilha: atrás do caixa
    m("prateleira", 2, 10, "W")
    m("interruptor", 2, 7, "W")
    m("relogio_4", 2, 6, "W")
    # hortifrúti (barracas), gôndola, prateleiras de parede, bebidas, pão
    m("cestao_pao", 2, 4, "N")
    m("cestao_pao", 3, 4, "N")
    m("geladeira_vidro", 5, 4, "N")
    m("geladeira_vidro", 6, 4, "N")
    m("geladeira_vidro", 7, 4, "N")
    for y in (6, 7, 8, 9):
        m("hortifruti", 6, y, "W")
    m("gondola", 8, 6, "W")
    for y in (5, 7, 9):
        m("prateleira", 10, y, "E")
    m("freezer_sorvete", 5, 11, "S")
    m("interruptor", 10, 4, "N")
    # depósito
    m("estante_metal", 0, 1, "W")
    m("estante_metal", 0, 2, "W")
    m("estante_metal", 3, 0, "N")
    m("estante_metal", 4, 0, "N")
    m("papelao", 5, 0, "N")
    m("papelao", 1, 3, "S")
    m("papelao", 2, 3, "S")
    m("engradados", 0, 3, "S")
    m("interruptor", 5, 3, "E")
    # banheiro e copa
    m("vaso_bar", 7, 0, "N")
    m("pia_banheiro", 6, 0, "N")
    m("espelho_wc", 6, 0, "N")
    m("armario_func", 7, 3, "E")
    m("lixo_redondo", 7, 2, "E")
    m("interruptor", 7, 1, "E")
    m("pia_cozinha", 9, 0, "N")
    m("bancada", 10, 0, "N")
    m("cafeteira", 10, 0, "N")
    m("geladeira", 8, 0, "N")
    m("mesinha", 10, 2, "E")
    m("cadeira", 10, 3, "S")
    m("lixeira", 8, 3, "W")
    m("interruptor", 8, 2, "W")
    # entrada da moradia
    m("capacho", 0, 11, "N")
    m("interruptor", 1, 10, "E")
    # ---------------- 1º andar: moradia
    p.comodo_novo(1, "hall", [(0, 4, 2, 8)], ardosia, branco)
    p.comodo_novo(1, "livingroom", [(2, 4, 5, 8), (7, 4, 4, 1)], tacos, branco)
    p.comodo_novo(1, "bedroom", [(0, 0, 4, 4)], tacos, branco)
    p.comodo_novo(1, "bedroom", [(4, 0, 4, 4)], tacos, branco)
    p.comodo_novo(1, "bathroom", [(8, 0, 3, 4)], ceramica, azulejo)
    p.comodo_novo(1, "laundry", [(7, 5, 4, 2)], ceramica, azulejo)
    p.comodo_novo(1, "kitchen", [(7, 7, 4, 5)], ceramica, azulejo)
    p.portas(1, [(2, 9, "W", "madeira"), (3, 4, "N", "madeira"), (6, 4, "N", "madeira"), (9, 4, "N", "madeira"),
                 (7, 9, "W", "madeira"), (9, 7, "N", "madeira")])
    p.janelas(1, [(1, H, "N"), (3, H, "N"), (4, H, "N"), (5, H, "N"), (8, H, "N"), (9, H, "N"), (W, 5, "W"),
                  (W, 4, "W"), (0, 10, "W"), (10, 0, "N")])
    p.janelas(1, [(0, 2, "W"), (2, 0, "N"), (5, 0, "N"), (6, 0, "N")], "quarto")
    i = 1
    # sala: TV no rack a oeste, sofá de frente a leste, jantar na janela da rua
    m("rack", 2, 6, "W", i)
    m("tv_rack", 2, 6, "W", i)
    m("sofa", 6, 6, "E", i)
    m("tapete", 4, 6, "W", i)
    m("criado_mudo", 6, 5, "E", i)
    m("abajur", 6, 5, "E", i)
    m("estante", 2, 5, "W", i)
    m("planta", 2, 7, "W", i)
    m("mesa_jantar", 3, 11, "W", i)
    m("cadeira", 3, 10, "N", i)
    m("cadeira", 4, 10, "N", i)
    m("planta", 6, 11, "E", i)
    m("quadro", 5, 4, "N", i)
    m("relogio_4", 6, 8, "E", i)
    m("interruptor", 2, 8, "W", i)
    m("capacho", 1, 9, "W", i)
    m("interruptor", 1, 11, "E", i)                                             # hall da escada
    m("planta", 10, 4, "E", i)
    # quarto do casal
    m("cama_casal", 0, 0, "N", i)
    m("tapete_cama", 0, 2, "N", i)
    m("criado_mudo", 2, 0, "N", i)
    m("abajur", 2, 0, "N", i)
    m("guarda_roupa", 3, 0, "E", i)
    m("comoda", 0, 3, "S", i)
    m("quadro", 1, 0, "N", i)
    m("interruptor", 2, 3, "S", i)
    # quarto dos filhos
    m("cama_solteiro", 4, 0, "N", i)
    m("cama_solteiro", 7, 0, "N", i)
    m("criado_mudo", 5, 0, "N", i)
    m("abajur", 5, 0, "N", i)
    m("guarda_roupa", 4, 2, "W", i)
    m("comoda", 7, 3, "E", i)
    m("interruptor", 5, 3, "S", i)
    # banheiro
    m("box_chuveiro", 8, 0, "N", i)
    m("pia_banheiro", 9, 0, "N", i)
    m("espelho_wc", 9, 0, "N", i)
    m("vaso", 10, 0, "N", i)
    m("tapete_banho", 8, 1, "N", i)
    m("lixeira", 10, 3, "E", i)
    m("interruptor", 10, 2, "E", i)
    # área de serviço
    m("tanque", 10, 5, "E", i)
    m("maquina_lavar", 10, 6, "E", i)
    m("estante", 7, 5, "W", i)
    m("interruptor", 8, 5, "N", i)
    # cozinha: botijão no canto, fogão, pia, bancada, geladeira na parede leste
    m("botijao", 10, 7, "E", i)
    m("fogao", 10, 8, "E", i)
    m("pia_cozinha", 10, 9, "E", i)
    m("armario_alto", 10, 9, "E", i)
    m("bancada", 10, 10, "E", i)
    m("cafeteira", 10, 10, "E", i)
    m("geladeira", 10, 11, "E", i)
    m("mesinha", 7, 11, "W", i)
    m("cadeira", 7, 10, "N", i)
    m("lixeira", 7, 7, "W", i)
    m("interruptor", 7, 8, "W", i)
    p.cobertura(1, (0, 7), (9, 1))
    return p.base


PLANTAS = {
    **{f"botequim_d_{f}": (botequim, (f, False)) for f in FRENTES},      # esquina à direita de quem olha da rua
    **{f"botequim_e_{f}": (botequim, (f, True)) for f in FRENTES},       # esquina à esquerda
    **{f"padaria_{f}": (padaria, (f,)) for f in FRENTES},
    **{f"mercadinho_{f}": (mercadinho, (f,)) for f in FRENTES},
}


def main() -> int:
    pasta = Path(sys.argv[1])
    so = tuple(sys.argv[2:])
    pasta.mkdir(parents=True, exist_ok=True)
    n = 0
    for nome, (f, args) in PLANTAS.items():
        if so and not nome.startswith(so):
            continue
        (pasta / f"{nome}.tbx").write_text(f(*args).texto(), encoding="utf-8")
        n += 1
    print(f"{n} plantas em {pasta}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
