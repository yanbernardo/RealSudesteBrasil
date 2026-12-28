"""Casa brasileira de bairro médio e popular, com muro e portão, desenhada à mão para o BuildingEd
(D-16, D-53; 04/12/2026).

Pedido do usuário: cômodos e camas certos vêm de plantas brasileiras, e a ambientação brasileira é
parte central do projeto; depois, "as casas de classe média ficaram meio repetitivas": cada casa
agora sai de uma combinação sorteada (fixa entre gerações) de:
- planta: **térrea** (2 quartos, laje) ou **sobrado** (sala e cozinha embaixo, 3 quartos em cima);
- **espelho**: garagem à esquerda ou à direita de quem olha da rua;
- cobertura: **laje** (caixa d'água, antena, varal em cima) ou **telhado de telha** de quatro águas,
  em 3 cores do jogo (avermelhada, marrom-clara, marrom-escura);
- fachada (grafiato amarelo, verde-claro, pêssego, branco, barra de miracema, cerâmica de filete;
  nas casas populares, tijolo aparente, bloco e reboco cru da folha da favela), muro (tijolo,
  chapiscado, amarelo, branco, mureta com grade), portão social, portão de garagem, grade das
  janelas, janelas (alumínio, alumínio branco, madeira), piso dos quartos e da garagem;
- quintal: cadeiras de fio, mesa com cadeiras, churrasqueira, varal ou só plantas.
Só móveis do jogo base (D-16) e objetos do Kit Brasil (tanque, botijão, cadeiras de fio,
espada-de-são-jorge, churrasqueira, varal), todos com modelo 3D (kit_3d.py) e com a função da peça
do jogo (o tanque tem água como a pia).

Planta térrea (frente para o SUL, 8 x 10; x de oeste para leste, y de norte para sul):
- y 0..2: quarto de casal (x 0..2), banheiro (x 3..4, y 0..1), corredor (x 3..4, y 2), quarto das
  crianças (x 5..7); y 3..5: sala (x 0..3), cozinha (x 4..6), área de serviço (x 7).
Sobrado (8 x 10): térreo com sala e escada (x 0..4, y 0..5), cozinha (x 5..7, y 0..3) e área de
serviço com porta para o quintal (x 5..7, y 4..5); em cima, quarto de casal, banheiro e 2 quartos.
Nas duas: y 6..9 garagem (x 0..3) e quintal (x 4..7); muro dos lados e na frente (borda y = 10),
portão de garagem de 3 tiles e portão social.
A cópia não gira no KnoxMap (K35): 4 versões (rua ao S, E, N, W), giradas aqui. Peças de parede de
um lado só (grade, interfone, relógio) só existem viradas para sul/leste: nas versões em que o lado
de fora delas vira norte/oeste, elas saem.

Uso: python -I -X utf8 casa_br_tbx.py <pasta de saída>
Grava casa_br_<variante>_<frente>.tbx: a..d (as 4 primeiras, térreas), m01..m24 (bairro médio) e
p01..p08 (bairro popular).
"""
from __future__ import annotations

import random
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
from tbx_mao import Predio, pecas_telhado30  # noqa: E402
from predio_br_tbx import DE_PAREDE, DECOR, EM_CIMA, FRENTES, JOGO, PENDURADOS, TAPETES, Girado, pecas8  # noqa: E402

W, H = 8, 10
PAREDES = "rsb_paredes_casa_01"
PAREDES_FAVELA = "rsb_paredes_favela_01"
PISOS = "rsb_pisos_casa_01"
OBJ = "rsb_objetos_casa_01"
LAJE = "rsb_objetos_laje_01"
MUROS = "rsb_muros_casa_01"
PORTOES = "rsb_portoes_casa_01"
TELHAS_30 = {"roofs_04": "roofs_30_09", "roofs_03": "roofs_30_07", "roofs_02": "roofs_30_02"}

# As 4 primeiras (térreas, de laje): fachada = (folha, base de pecas8), muro (base na folha de muros),
# portão social (grade preta 0, chapa branca 4, grade verde 8), portão de garagem (base fechado N:
# branco 19, marrom 35), grade das janelas (Kit: reta 20/24, losango 21/25), piso dos quartos.
_BASE = {"planta": "terrea", "espelho": False, "telhado": None, "quintal": "cadeiras", "chao_garagem": 5}
VARIANTES = {
    "a": {**_BASE, "fachada": (PAREDES, 0), "janela": 8, "janela_quarto": 16, "muro": 12, "social": 0, "garagem": 19, "grade": (20, 24), "piso": "tacos"},
    "b": {**_BASE, "fachada": (PAREDES, 4), "janela": 0, "janela_quarto": 16, "muro": 16, "social": 8, "garagem": 35, "grade": (21, 25), "piso": "ceramica"},
    "c": {**_BASE, "fachada": (PAREDES, 16), "janela": 8, "janela_quarto": 16, "muro": 8, "social": 4, "garagem": 19, "grade": (21, 25), "piso": "tacos"},
    "d": {**_BASE, "fachada": (PAREDES, 20), "janela": 24, "janela_quarto": 24, "muro": 0, "social": 0, "garagem": 35, "grade": (20, 24), "piso": "ceramica"},
}
QUINTAIS = ("cadeiras", "mesa", "churrasqueira", "varal", "plantas")


class _Baralho:
    """Sorteio sem viciar: cada opção sai uma vez antes de qualquer uma repetir (com rnd.choice
    puro, 24 casas saíram com 10 verdes e 8 de cerâmica, nenhuma branca)."""

    def __init__(self, rnd: random.Random, opcoes):
        self.rnd, self.opcoes, self.monte = rnd, list(opcoes), []

    def tirar(self):
        if not self.monte:
            self.monte = self.opcoes[:]
            self.rnd.shuffle(self.monte)
        return self.monte.pop()


def _sortear(prefixo: str, n: int, popular: bool) -> dict:
    """n combinações fixas (mesma semente, mesmas casas), sem repetir a mesma combinação.
    Cor da fachada, planta, telhado, muro e quintal saem de "baralhos", para ficarem por igual."""
    rnd = random.Random(f"casa_br:{prefixo}")
    out, vistas = {}, set()
    if popular:
        b = {"planta": _Baralho(rnd, ("terrea", "terrea", "terrea", "sobrado")),
             "fachada": _Baralho(rnd, [(PAREDES_FAVELA, 0), (PAREDES_FAVELA, 16), (PAREDES_FAVELA, 20),
                                       (PAREDES, 0), (PAREDES, 16), (PAREDES, 20)]),
             "muro": _Baralho(rnd, (0, 0, 4, 8)),
             "telhado": _Baralho(rnd, (None, None, "roofs_02")),
             "quintal": _Baralho(rnd, ("varal", "varal", "cadeiras", "plantas"))}
    else:
        b = {"planta": _Baralho(rnd, ("terrea", "sobrado")),
             "fachada": _Baralho(rnd, [(PAREDES, c) for c in (0, 4, 16, 20, 32, 36)]),
             "muro": _Baralho(rnd, (0, 4, 8, 12, 16)),
             "telhado": _Baralho(rnd, (None, "roofs_04", "roofs_04", "roofs_03", "roofs_02")),  # telha vermelha é a mais comum
             "quintal": _Baralho(rnd, QUINTAIS)}
    while len(out) < n:
        v = {k: bar.tirar() for k, bar in b.items()}
        if popular:
            v.update({"social": rnd.choice((0, 8)), "garagem": rnd.choice((19, 35)),
                      "grade": rnd.choice(((20, 24), (21, 25))), "janela": 24, "janela_quarto": 24,
                      "piso": "ceramica", "chao_garagem": rnd.choice((4, 4, 5))})
        else:
            v.update({"social": rnd.choice((0, 4, 8)),
                      "garagem": rnd.choice((19, 35)), "grade": rnd.choice(((20, 24), (21, 25), None)),
                      "janela": rnd.choice((0, 8)), "janela_quarto": rnd.choice((16, 16, 8)),
                      "piso": rnd.choice(("tacos", "ceramica")), "chao_garagem": rnd.choice((5, 5, 4, 2))})
        v["espelho"] = len(out) % 2 == 1                 # metade com a garagem do outro lado
        chave = tuple(sorted((k, str(x)) for k, x in v.items()))
        if chave in vistas:
            continue
        vistas.add(chave)
        out[f"{prefixo}{len(out) + 1:02d}"] = v
    return out


VARIANTES.update(_sortear("m", 24, popular=False))
VARIANTES.update(_sortear("p", 8, popular=True))

KIT = {   # objetos do Kit Brasil no formato dos móveis (orient = lado das COSTAS)
    "cadeira_fio": {"N": {"0,0": f"{OBJ}_6"}, "W": {"0,0": f"{OBJ}_7"}, "S": {"0,0": f"{OBJ}_8"}, "E": {"0,0": f"{OBJ}_9"}},
    "cadeira_fio_azul": {"N": {"0,0": f"{OBJ}_10"}, "W": {"0,0": f"{OBJ}_11"}, "S": {"0,0": f"{OBJ}_12"}, "E": {"0,0": f"{OBJ}_13"}},
    "cadeira_fio_verde": {"N": {"0,0": f"{OBJ}_14"}, "W": {"0,0": f"{OBJ}_15"}, "S": {"0,0": f"{OBJ}_16"}, "E": {"0,0": f"{OBJ}_17"}},
    "botijao": {o: {"0,0": f"{OBJ}_4"} for o in "NWSE"},
    "espada": {o: {"0,0": f"{OBJ}_5"} for o in "NWSE"},
}
CATALOGO = {   # do catálogo do KnoxMap (knoxbuild/catalog.py)
    "cama_solteiro": {"W": {"0,0": "furniture_bedding_01_002", "1,0": "furniture_bedding_01_003"},
                      "N": {"0,0": "furniture_bedding_01_001", "0,1": "furniture_bedding_01_000"},
                      "E": {"0,0": "furniture_bedding_01_070", "1,0": "furniture_bedding_01_071"},
                      "S": {"0,0": "furniture_bedding_01_069", "0,1": "furniture_bedding_01_068"}},
    "criado_mudo": {"N": {"0,0": "furniture_storage_01_048"}, "W": {"0,0": "furniture_storage_01_049"},
                    "E": {"0,0": "furniture_storage_01_050"}, "S": {"0,0": "furniture_storage_01_051"}},
}
_ESPELHO = {"E": "W", "W": "E"}
_SIMETRICO = {"E": "W", "W": "E", "S": "N", "N": "S"}


def _moveis(p) -> dict:
    """Móveis do jogo, do Kit Brasil e os enfeites (tapete, abajur, TV no rack...; predio_br_tbx)."""
    M = {n: p.movel(n, o) for n, o in {**JOGO, **KIT, **CATALOGO, **DECOR}.items()}
    M.update({n: p.movel(n, o, "WallFurniture") for n, o in {**DE_PAREDE, **PENDURADOS}.items()})
    M.update({n: p.movel(n, o) for n, o in EM_CIMA.items()})          # depois do móvel de baixo (K96)
    M.update({n: p.movel(n, o, "FloorFurniture") for n, o in TAPETES.items()})
    return M


class Casa(Girado):
    """Girado com espelho opcional (x -> largura - 1 - x antes de girar)."""

    def __init__(self, base, k, w, h, espelho=False):
        super().__init__(base, k, w, h)
        self.espelho = espelho

    def t(self, x, y):
        if self.espelho:
            x = self.w0 - 1 - x
        return super().t(x, y)

    def borda(self, x, y, d):
        if self.espelho:
            x = self.w0 - 1 - x if d == "N" else self.w0 - x
        return super().borda(x, y, d)

    def mob(self, nivel, movel, x, y, orient):
        if self.espelho:
            orients = self.p.moveis[movel][2]
            novo = _ESPELHO.get(orient, orient)
            # peça sem a versão espelhada (ex.: mesa de centro só tem O e N): a de forma igual
            orient = novo if novo in orients else (orient if orient in orients else _SIMETRICO[novo])
        super().mob(nivel, movel, x, y, orient)

    def peca_chao(self, nivel, x, y, peca):
        self.p.peca_chao(nivel, *self.t(x, y), peca)

    def borda_pintada(self, nivel, x, y, d, pecas, camada="Walls", um_lado=False):
        """Peça de borda pintada (muro, portão, grade, interfone). pecas = {"N": peça, "W": peça}.
        um_lado: a peça tem frente para o tile (x, y); se o giro a puser virada para o outro tile
        (só há peças viradas para sul/leste), ela sai."""
        x2, y2, d2 = self.borda(x, y, d)
        if um_lado and self.t(x, y) != (x2, y2):
            return
        self.p.pintar(nivel, x2, y2, pecas[d2], camada)

    def portao_garagem(self, nivel, x0, y, base_n):
        """Portão de garagem de 3 tiles na borda N de (x0..x0+2, y). As 3 partes se ligam ao longo de
        +x na parede N e de -y na parede O (como o IsoDoor; knoxbuild/tbx.py)."""
        bordas = [self.borda(x0 + i, y, "N") for i in range(3)]
        d2 = bordas[0][2]
        bordas.sort(key=lambda b: b[0] if d2 == "N" else -b[1])
        base = base_n if d2 == "N" else base_n - 3       # parte 1 O = base N - 3 (folha: O 1..3, N 1..3)
        for i, (xx, yy, _d) in enumerate(bordas):
            self.p.pintar(nivel, xx, yy, f"{PORTOES}_{base + i}", "Walls")

    def pintar_girado(self, nivel, x, y, pecas_por_lado):
        """Objeto pintado com versões por lado ({"S": peça, "E": peça}): escolhe a do lado para onde a
        frente (sul na planta) foi parar depois do giro; sem a versão, a mais parecida."""
        lado = "S"
        for _ in range(self.k):
            lado = {"S": "E", "E": "N", "N": "W", "W": "S"}[lado]
        peca = pecas_por_lado.get(lado) or pecas_por_lado.get(_SIMETRICO[lado]) or next(iter(pecas_por_lado.values()))
        self.pintar(nivel, x, y, peca)


def _telhado(E, telha):
    """Entradas do telhado de telha (quatro águas a 30 graus, cumeeira de laje atrás)."""
    t = lambda i: f"{telha}_{i:03d}"  # noqa: E731
    t30 = lambda i: f"{TELHAS_30[telha]}_{i:03d}"  # noqa: E731
    inclinadas = {"SlopeS1": t(0), "SlopeS2": t(1), "SlopeS3": t(2), "SlopeE1": t(5), "SlopeE2": t(4), "SlopeE3": t(3)}
    inclinadas.update(pecas_telhado30(t30(0)[:-4]))       # águas, quinas e cumeeira (K77)
    topo = E("roof_tops", {k2: t(22) for k2 in ("West1", "West2", "West3", "North1", "North2", "North3")})
    return topo, E("roof_slopes", inclinadas)


def montar(variante: str, frente: str = "S") -> Predio:
    v = VARIANTES[variante]
    k = FRENTES[frente]
    sobrado = v["planta"] == "sobrado"
    ultimo = 1 if sobrado else 0                              # último andar com cômodos
    niveis = ultimo + 1 + (1 if v["telhado"] else 0)          # + o andar do telhado
    base = Predio(W, H, niveis) if k % 2 == 0 else Predio(H, W, niveis)
    p = Casa(base, k, W, H, v["espelho"])
    E = p.entrada
    ext = E("exterior_walls", pecas8(*v["fachada"]))
    branco = E("interior_walls", pecas8(PAREDES, 20))
    azulejo = E("interior_walls", pecas8(PAREDES, 36))
    porta = E("doors", {"West": "fixtures_doors_01_000", "North": "fixtures_doors_01_001",
                        "WestOpen": "fixtures_doors_01_002", "NorthOpen": "fixtures_doors_01_003"})
    moldura = E("door_frames", {"West": "fixtures_doors_frames_01_000", "North": "fixtures_doors_frames_01_001"})
    JAN = "rsb_janelas_casa_01"     # janelas de correr do Kit Brasil (kit_janelas_br.py)
    janela = E("windows", {"West": f"{JAN}_{v['janela']}", "North": f"{JAN}_{v['janela'] + 1}"})
    janela_quarto = E("windows", {"West": f"{JAN}_{v['janela_quarto']}", "North": f"{JAN}_{v['janela_quarto'] + 1}"})
    tacos = E("floors", {"Floor": "floors_interior_tilesandwood_01_040"})
    ceramica = E("floors", {"Floor": f"{PISOS}_003"})
    piso_quarto = tacos if v["piso"] == "tacos" else ceramica
    laje_topo = E("roof_tops", {k2: "rsb_lajes_01_000" for k2 in ("West1", "West2", "West3", "North1", "North2", "North3")})
    cap = E("roof_caps", {"CapRiseE1": "walls_exterior_roofs_01_096", "CapRiseE2": "walls_exterior_roofs_01_097",
                          "CapRiseE3": "walls_exterior_roofs_01_098", "CapFallE1": "walls_exterior_roofs_01_104",
                          "CapFallE2": "walls_exterior_roofs_01_105", "CapFallE3": "walls_exterior_roofs_01_106",
                          "CapRiseS1": "walls_exterior_roofs_01_109", "CapRiseS2": "walls_exterior_roofs_01_108",
                          "CapRiseS3": "walls_exterior_roofs_01_107", "CapFallS1": "walls_exterior_roofs_01_101",
                          "CapFallS2": "walls_exterior_roofs_01_100", "CapFallS3": "walls_exterior_roofs_01_099"})
    slope = E("roof_slopes", {"SlopeS1": "roofs_01_000", "SlopeS2": "roofs_01_001", "SlopeS3": "roofs_01_002",
                              "SlopeE1": "roofs_01_005", "SlopeE2": "roofs_01_004", "SlopeE3": "roofs_01_003"})
    if v["telhado"]:
        telha_topo, telha_slope = _telhado(E, v["telhado"])
    forro = E("ceiling", {"Ceiling": "ceilings_01_000"})
    escada = E("stairs", {"West1": "fixtures_stairs_01_000", "West2": "fixtures_stairs_01_001", "West3": "fixtures_stairs_01_002",
                          "North1": "fixtures_stairs_01_008", "North2": "fixtures_stairs_01_009", "North3": "fixtures_stairs_01_010"}) if sobrado else 0
    base.attrs = {"ExteriorWall": ext, "ExteriorWallTrim": 0, "Door": porta, "DoorFrame": moldura, "Window": janela,
                  "Curtains": 0, "Shutters": 0, "Stairs": escada, "RoofCap": cap, "RoofSlope": slope, "RoofTop": laje_topo,
                  "GrimeWall": 0}
    M = _moveis(p)
    CORES = {"hall": "37 228 228", "livingroom": "233 112 19", "bedroom": "26 26 52",
             "bathroom": "15 66 251", "kitchen": "200 40 40", "laundry": "50 109 111"}
    ids = {}

    def sala(nome, x, y, w, h, piso, parede, nivel=0, chave=None):
        c = ids.get(chave) if chave else None
        if c is None:
            c = p.comodo(nome, CORES[nome], parede, piso, forro)
            if chave:
                ids[chave] = c
        p.sala(nivel, c, x, y, w, h)

    def m(nome, x, y, o, nivel=0):
        p.mob(nivel, M[nome], x, y, o)

    if sobrado:
        frente_janelas = _sobrado(p, sala, m, porta, moldura, janela, janela_quarto, piso_quarto, ceramica,
                                  branco, azulejo, escada)
        porta_quintal = (6, 6)
    else:
        frente_janelas = _terrea(p, sala, m, porta, moldura, janela, janela_quarto, piso_quarto, ceramica,
                                 branco, azulejo)
        porta_quintal = (5, 6)
    if v["grade"]:
        gN, gW = v["grade"]
        for x, y, d in frente_janelas:          # grade por fora (só as que dão para fora do lote)
            p.borda_pintada(0, x, y, d, {"N": f"{OBJ}_{gN}", "W": f"{OBJ}_{gW}"}, "WallFurniture", um_lado=True)

    # ---- garagem e quintal (sem cômodo): piso pintado
    for y in range(6, 10):
        for x in range(4):
            p.peca_chao(0, x, y, f"{PISOS}_{v['chao_garagem']:03d}")   # bloquete, cimentado ou cerâmica
        for x in range(4, 8):
            if not (x >= 6 and y >= 8):                          # canteiro no canto (terra do lote)
                p.peca_chao(0, x, y, f"{PISOS}_000")             # pedra miracema
    _quintal(p, m, v["quintal"], porta_quintal)

    # ---- muro: laterais do quintal e frente, com os portões
    muro = {"N": f"{MUROS}_{v['muro']}", "W": f"{MUROS}_{v['muro'] + 1}"}
    for y in range(6, 10):
        p.borda_pintada(0, 0, y, "W", muro)
        p.borda_pintada(0, W, y, "W", muro)
    for x in (3, 4, 6, 7):
        p.borda_pintada(0, x, H, "N", muro)
    p.portao_garagem(0, 0, H, v["garagem"])
    so = v["social"]
    p.borda_pintada(0, 5, H, "N", {"N": f"{PORTOES}_{so + 1}", "W": f"{PORTOES}_{so}"})
    # interfone com número e caixa de correio, relógio de luz: no muro, virados para a rua
    p.borda_pintada(0, 4, H, "N", {"N": f"{OBJ}_19", "W": f"{OBJ}_23"}, "WallFurniture", um_lado=True)
    p.borda_pintada(0, 3, H, "N", {"N": f"{OBJ}_18", "W": f"{OBJ}_22"}, "WallFurniture", um_lado=True)

    # ---- cobertura
    if v["telhado"]:
        # quatro águas a 30 graus (precisa de largura ímpar: cobre 5 das 6 fileiras; a de trás é
        # laje, com a caixa d'água em cima, como se vê muito por aqui)
        p.laje(ultimo, 0, 0, W, 1, telha_topo, cap, telha_slope)
        p.telhado(ultimo + 1, 0, 1, W, 5, cap, telha_slope, telha_topo, profundidade="Zero", tipo="Peak30Quad")
        p.pintar(ultimo + 1, 6, 0, f"{LAJE}_1")                    # caixa d'água de 500 L
    else:
        p.laje(ultimo, 0, 0, W, 6, laje_topo, cap, slope)
        p.pintar(ultimo + 1, 6, 1, f"{LAJE}_0")                    # caixa d'água de 1000 L
        p.pintar(ultimo + 1, 0, 0, f"{LAJE}_{7 + (1 + k) % 4}")    # antena (gira com a casa)
        if not sobrado:
            p.pintar(ultimo + 1, 2, 3, f"{LAJE}_{11 if k % 2 == 0 else 12}")   # varal
            p.pintar(ultimo + 1, 3, 3, f"{LAJE}_{11 if k % 2 == 0 else 12}")
    return base


def _terrea(p, sala, m, porta, moldura, janela, janela_quarto, piso_quarto, ceramica, branco, azulejo):
    """Casa térrea de 2 quartos (a planta das casas a..d). Devolve as janelas da frente.
    Banheiro de 3 x 2: no de 2 x 2 o box, a pia e o vaso não cabiam com um quadrado livre na frente
    de cada um (K90); o quarto do filho ficou com 2 x 3."""
    sala("bedroom", 0, 0, 3, 3, piso_quarto, branco)       # quarto de casal
    sala("bathroom", 3, 0, 3, 2, ceramica, azulejo)
    sala("hall", 3, 2, 3, 1, piso_quarto, branco)
    sala("bedroom", 6, 0, 2, 3, piso_quarto, branco)       # quarto do filho
    sala("livingroom", 0, 3, 4, 3, piso_quarto, branco)
    sala("kitchen", 4, 3, 3, 3, ceramica, azulejo)
    sala("laundry", 7, 3, 1, 3, ceramica, azulejo)
    for x, y, d in ((2, 6, "N"), (5, 6, "N"), (3, 3, "N"), (4, 2, "N"), (3, 2, "W"), (6, 2, "W"),
                    (4, 5, "W"), (7, 4, "W")):
        p.porta(0, x, y, d, porta, moldura)
    frente_janelas = [(0, 6, "N"), (1, 6, "N"), (4, 6, "N"), (6, 6, "N")]
    for x, y, d in [(1, 0, "N"), (0, 0, "W"), (7, 0, "N"), (W, 1, "W")]:          # quartos: veneziana
        p.janela(0, x, y, d, janela_quarto)
    for x, y, d in [(4, 0, "N"), (0, 4, "W"), (W, 4, "W")] + frente_janelas:
        p.janela(0, x, y, d, janela)
    # quarto de casal (porta em (2, 2) pelo leste): guarda-roupa abrindo para o quadrado livre (1, 2)
    m("cama_casal", 1, 0, "N")
    m("guarda_roupa", 0, 1, "W")
    m("tapete_cama", 1, 2, "N")
    m("interruptor", 2, 2, "S")
    # quarto do filho (porta em (6, 2) pelo oeste)
    m("cama_solteiro", 7, 0, "N")
    m("criado_mudo", 6, 0, "N")
    m("abajur", 6, 0, "N")
    m("comoda", 7, 2, "E")
    m("interruptor", 6, 1, "W")
    # banheiro: box com chuveiro, pia com espelho, vaso; livre na frente de cada um
    m("box_chuveiro", 3, 0, "N")
    m("pia_banheiro", 4, 0, "N")
    m("espelho_peq", 4, 0, "N")
    m("vaso", 5, 0, "N")
    m("tapete_banho", 4, 1, "N")
    m("interruptor", 3, 1, "W")
    # sala: sofá de frente para a TV no rack, tapete livre no meio, poltrona de lado
    m("sofa", 0, 3, "W")
    m("tapete", 1, 3, "W")
    m("rack", 3, 4, "E")
    m("tv_rack", 3, 4, "E")
    m("poltrona", 0, 5, "W")
    m("quadro", 0, 3, "W")
    m("relogio", 1, 3, "N")
    m("interruptor", 2, 3, "N")
    # cozinha: fogão com botijão do lado, pia, bancada com cafeteira, geladeira; meio livre
    m("botijao", 4, 3, "N")                       # no canto, do lado do fogão (nunca na frente)
    m("fogao", 5, 3, "N")
    m("pia_cozinha", 6, 3, "N")
    m("armario_alto", 6, 3, "N")
    m("bancada", 4, 4, "W")
    m("cafeteira", 4, 4, "W")
    m("geladeira", 6, 5, "E")
    m("interruptor", 4, 3, "W")
    # área de serviço: tanque de cimento (com água) e máquina de lavar
    m("tanque", 7, 3, "N")
    m("maquina_lavar", 7, 5, "S")
    return frente_janelas


def _sobrado(p, sala, m, porta, moldura, janela, janela_quarto, piso_quarto, ceramica, branco, azulejo, escada):
    """Sobrado: sala com a escada, cozinha e serviço embaixo; casal, banheiro e 2 quartos em cima."""
    # ---- térreo
    sala("livingroom", 0, 0, 5, 6, piso_quarto, branco)
    sala("kitchen", 5, 0, 3, 4, ceramica, azulejo)
    sala("laundry", 5, 4, 3, 2, ceramica, azulejo)
    p.escada(0, 0, 1, escada)                     # coluna x 0, y 1..3, sobe para o norte; chega em (0, 0)
    for x, y, d in ((2, 6, "N"), (5, 2, "W"), (6, 4, "N"), (6, 6, "N")):
        p.porta(0, x, y, d, porta, moldura)
    frente_janelas = [(1, 6, "N"), (3, 6, "N"), (7, 6, "N")]
    for x, y, d in frente_janelas + [(0, 5, "W"), (3, 0, "N"), (6, 0, "N"), (W, 2, "W")]:
        p.janela(0, x, y, d, janela)
    # estar: TV no rack embaixo da janela do fundo, sofá de frente (longe da porta da rua, K81),
    # tapete livre no meio; jantar ao lado da escada (pé da escada em (0, 4) livre)
    m("rack", 3, 0, "N")
    m("tv_rack", 3, 0, "N")
    m("sofa", 3, 5, "S")
    m("tapete", 3, 3, "N")
    m("mesa_jantar", 1, 1, "N")                   # N = em pé em y (1..2)
    m("cadeira", 2, 1, "E")
    m("cadeira", 2, 2, "E")
    m("planta", 4, 0, "N")
    m("quadro", 1, 0, "N")
    m("relogio", 2, 0, "N")
    m("interruptor", 4, 5, "E")
    m("botijao", 5, 0, "N")                       # no canto, do lado do fogão (nunca na frente)
    m("fogao", 6, 0, "N")
    m("pia_cozinha", 7, 0, "N")
    m("armario_alto", 7, 0, "N")
    m("bancada", 7, 2, "E")
    m("cafeteira", 7, 2, "E")
    m("geladeira", 7, 3, "E")
    m("lixeira", 5, 3, "W")
    m("interruptor", 5, 3, "W")
    m("tanque", 7, 4, "E")
    m("maquina_lavar", 7, 5, "E")
    # ---- 1º andar: hall em L (coluna da escada e corredor no meio)
    sala("hall", 0, 0, 2, 3, piso_quarto, branco, 1, "hall1")
    sala("hall", 0, 3, 8, 1, piso_quarto, branco, 1, "hall1")
    sala("bedroom", 2, 0, 4, 3, piso_quarto, branco, 1)        # casal
    sala("bathroom", 6, 0, 2, 3, ceramica, azulejo, 1)
    sala("bedroom", 0, 4, 4, 2, piso_quarto, branco, 1)
    sala("bedroom", 4, 4, 4, 2, piso_quarto, branco, 1)
    for x, y, d in ((2, 1, "W"), (6, 3, "N"), (2, 4, "N"), (5, 4, "N")):
        p.porta(1, x, y, d, porta, moldura)
    for x, y, d in ((3, 0, "N"), (1, 6, "N"), (6, 6, "N"), (0, 5, "W"), (W, 5, "W")):
        p.janela(1, x, y, d, janela_quarto)
    for x, y, d in ((7, 0, "N"), (W, 1, "W")):
        p.janela(1, x, y, d, janela)
    # casal (porta em (2, 1) pelo oeste): fileira y 2 livre para chegar à cômoda
    m("cama_casal", 3, 0, "N", 1)
    m("criado_mudo", 2, 0, "N", 1)
    m("abajur", 2, 0, "N", 1)
    m("comoda", 5, 0, "N", 1)
    m("tapete_cama", 3, 2, "N", 1)
    m("vaso", 6, 0, "N", 1)
    m("box_chuveiro", 7, 0, "N", 1)
    m("pia_banheiro", 7, 2, "E", 1)
    m("tapete_banho", 6, 1, "W", 1)
    m("cama_solteiro", 0, 4, "W", 1)
    m("criado_mudo", 0, 5, "W", 1)
    m("guarda_roupa", 3, 4, "E", 1)
    m("cama_solteiro", 6, 4, "E", 1)
    m("guarda_roupa", 4, 4, "W", 1)
    m("criado_mudo", 7, 5, "E", 1)
    m("abajur", 7, 5, "E", 1)
    return frente_janelas


def _quintal(p, m, tipo, porta_quintal):
    """O que fica no quintal da frente (x 4..7, y 6..9), sem tapar a porta nem o portão social (5, 9)."""
    livre = {porta_quintal, (5, 9), (5, 8)}

    def pode(x, y):
        return (x, y) not in livre

    if tipo == "cadeiras":
        m("cadeira_fio", 6, 7, "N")
        m("cadeira_fio_azul", 7, 7, "N")
    elif tipo == "mesa":
        m("mesinha", 7, 7, "N")
        m("cadeira_fio_verde", 7, 8, "S")
        m("cadeira_fio", 6, 7, "W")
    elif tipo == "churrasqueira":
        p.pintar_girado(0, 7, 6, {"S": f"{LAJE}_3", "E": f"{LAJE}_4"})
        m("cadeira_fio", 6, 8, "S")
        m("cadeira_fio_azul", 7, 8, "S")
    elif tipo == "varal":
        for x in (6, 7):
            if pode(x, 7):
                p.pintar_girado(0, x, 7, {"S": f"{LAJE}_11", "E": f"{LAJE}_12"})
        m("cadeira_fio_verde", 4, 9, "S")
    for x, y in ((7, 9), (6, 9), (4, 6)) if tipo == "plantas" else ((7, 9), (4, 6)):
        if pode(x, y):
            m("espada", x, y, "N")


# ---------------------------------------------------------------- casinha popular 7 x 8
# Pedido do usuário (05/12/2026, K81): casa sem cama não pode. Nos lotes onde a casa de 8 x 10 não
# cabe, o KnoxMap punha uma casinha americana (5 a 8 de largura), muitas sem quarto nem cama. No
# lugar dela sai esta: a casa térrea popular sem a garagem e sem a área de serviço (o tanque vai
# para o quintal, como se vê muito por aqui), com 2 quartos, banheiro, sala e cozinha, e um
# quintalzinho na frente com muro e portão.
W7, H8 = 7, 8
def _casinhas(n: int) -> dict:
    """n casinhas diferentes NO QUE A CASINHA USA (fachada, muro, portão, grade, chão, espelho,
    quintal): casinhas iguais com nomes diferentes contavam dobrado na conferência."""
    out, vistas = {}, set()
    for v in _sortear("c", 64, popular=True).values():
        chave = (v["fachada"], v["muro"], v["social"], v["grade"], v["chao_garagem"], v["espelho"], v["quintal"] == "varal")
        if chave not in vistas:
            vistas.add(chave)
            out[f"c{len(out) + 1:02d}"] = v
        if len(out) == n:
            break
    return out


CASINHAS = _casinhas(8)


def montar_casinha(variante: str, frente: str = "S") -> Predio:
    """Frente para o SUL, 7 x 8: y 0..2 quarto de casal (x 0..2) e quarto de solteiro (x 3..4), os
    dois abrindo para a sala, e banheiro de 2 x 3 (x 5..6) abrindo para a cozinha, como em muita casa
    popular daqui (no de 2 x 2 não cabia box, pia e vaso com lugar livre na frente, K90); y 3..5 sala
    (x 0..3) e cozinha (x 4..6); y 6..7 quintal; muro na borda y = 8 com o portão social em x = 2."""
    v = CASINHAS[variante]
    k = FRENTES[frente]
    base = Predio(W7, H8, 2) if k % 2 == 0 else Predio(H8, W7, 2)
    p = Casa(base, k, W7, H8, v["espelho"])
    E = p.entrada
    ext = E("exterior_walls", pecas8(*v["fachada"]))
    branco = E("interior_walls", pecas8(PAREDES, 20))
    azulejo = E("interior_walls", pecas8(PAREDES, 36))
    porta = E("doors", {"West": "fixtures_doors_01_000", "North": "fixtures_doors_01_001",
                        "WestOpen": "fixtures_doors_01_002", "NorthOpen": "fixtures_doors_01_003"})
    moldura = E("door_frames", {"West": "fixtures_doors_frames_01_000", "North": "fixtures_doors_frames_01_001"})
    JAN = "rsb_janelas_casa_01"
    janela = E("windows", {"West": f"{JAN}_{v['janela']}", "North": f"{JAN}_{v['janela'] + 1}"})
    ceramica = E("floors", {"Floor": f"{PISOS}_003"})
    laje_topo = E("roof_tops", {k2: "rsb_lajes_01_000" for k2 in ("West1", "West2", "West3", "North1", "North2", "North3")})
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
                  "Curtains": 0, "Shutters": 0, "Stairs": 0, "RoofCap": cap, "RoofSlope": slope, "RoofTop": laje_topo,
                  "GrimeWall": 0}
    M = _moveis(p)
    CORES = {"hall": "37 228 228", "livingroom": "233 112 19", "bedroom": "26 26 52",
             "bathroom": "15 66 251", "kitchen": "200 40 40"}

    def sala(nome, x, y, w, h, parede):
        p.sala(0, p.comodo(nome, CORES[nome], parede, ceramica, forro), x, y, w, h)

    def m(nome, x, y, o):
        p.mob(0, M[nome], x, y, o)

    sala("bedroom", 0, 0, 3, 3, branco)
    sala("bedroom", 3, 0, 2, 3, branco)
    sala("bathroom", 5, 0, 2, 3, azulejo)
    sala("livingroom", 0, 3, 4, 3, branco)
    sala("kitchen", 4, 3, 3, 3, azulejo)
    for x, y, d in ((2, 6, "N"), (5, 6, "N"), (1, 3, "N"), (3, 3, "N"), (5, 3, "N"), (4, 5, "W")):
        p.porta(0, x, y, d, porta, moldura)
    frente_janelas = [(0, 6, "N"), (4, 6, "N")]
    for x, y, d in [(2, 0, "N"), (0, 0, "W"), (6, 0, "N"), (W7, 1, "W"), (3, 0, "N"), (0, 4, "W"), (W7, 4, "W")] + frente_janelas:
        p.janela(0, x, y, d, janela)
    # quarto de casal (porta em (1, 2) pelo sul): guarda-roupa abrindo para o quadrado livre (1, 2)
    m("cama_casal", 1, 0, "N")
    m("guarda_roupa", 0, 1, "W")
    m("comoda", 2, 2, "E")
    m("abajur", 2, 2, "E")
    m("interruptor", 0, 2, "S")
    # quarto de solteiro (porta em (3, 2) pelo sul)
    m("cama_solteiro", 4, 0, "N")
    m("criado_mudo", 3, 0, "N")
    m("comoda", 4, 2, "E")
    m("interruptor", 4, 2, "S")
    # banheiro (porta em (5, 2) pelo sul, da cozinha)
    m("pia_banheiro", 5, 0, "N")
    m("espelho_peq", 5, 0, "N")
    m("box_chuveiro", 6, 0, "N")
    m("vaso", 6, 2, "E")
    m("tapete_banho", 5, 1, "W")
    m("interruptor", 6, 1, "E")
    # sala (porta da rua em (2, 5) pelo sul): sofá de frente para a TV no rack, tapete livre
    m("sofa", 0, 4, "W")
    m("tapete", 1, 4, "W")
    m("rack", 3, 4, "E")
    m("tv_rack", 3, 4, "E")
    m("quadro", 0, 5, "W")
    m("interruptor", 0, 3, "N")
    # cozinha: geladeira e bancada na parede da sala; botijão no canto, do lado do fogão (K81);
    # pia embaixo da janela; o meio (5, 4) livre liga as três portas
    m("geladeira", 4, 3, "W")
    m("bancada", 4, 4, "W")
    m("cafeteira", 4, 4, "W")
    m("botijao", 6, 3, "N")
    m("fogao", 6, 4, "E")
    m("pia_cozinha", 6, 5, "E")
    m("armario_alto", 6, 5, "E")
    m("interruptor", 6, 3, "E")
    if v["grade"]:
        gN, gW = v["grade"]
        for x, y, d in frente_janelas:
            p.borda_pintada(0, x, y, d, {"N": f"{OBJ}_{gN}", "W": f"{OBJ}_{gW}"}, "WallFurniture", um_lado=True)
    # quintal: chão, tanque de lavar encostado na casa, varal ou cadeiras
    for y in range(6, H8):
        for x in range(W7):
            p.peca_chao(0, x, y, f"{PISOS}_{v['chao_garagem']:03d}" if x < 4 else f"{PISOS}_000")
    p.pintar_girado(0, 6, 6, {"S": f"{OBJ}_0", "E": f"{OBJ}_1", "N": f"{OBJ}_2", "W": f"{OBJ}_3"})
    if v["quintal"] == "varal":
        p.pintar_girado(0, 5, 7, {"S": f"{LAJE}_11", "E": f"{LAJE}_12"})
        p.pintar_girado(0, 6, 7, {"S": f"{LAJE}_11", "E": f"{LAJE}_12"})
    else:
        m("cadeira_fio", 0, 6, "W")
        m("cadeira_fio_azul", 0, 7, "W")
    m("espada", 4, 7, "N")
    # muro: lados do quintal e frente, portão social na frente da porta
    muro = {"N": f"{MUROS}_{v['muro']}", "W": f"{MUROS}_{v['muro'] + 1}"}
    for y in range(6, H8):
        p.borda_pintada(0, 0, y, "W", muro)
        p.borda_pintada(0, W7, y, "W", muro)
    for x in (0, 1, 3, 4, 5, 6):
        p.borda_pintada(0, x, H8, "N", muro)
    so = v["social"]
    p.borda_pintada(0, 2, H8, "N", {"N": f"{PORTOES}_{so + 1}", "W": f"{PORTOES}_{so}"})
    p.borda_pintada(0, 3, H8, "N", {"N": f"{OBJ}_19", "W": f"{OBJ}_23"}, "WallFurniture", um_lado=True)
    p.borda_pintada(0, 1, H8, "N", {"N": f"{OBJ}_18", "W": f"{OBJ}_22"}, "WallFurniture", um_lado=True)
    # laje com caixa d'água e antena
    p.laje(0, 0, 0, W7, 6, laje_topo, cap, slope)
    p.pintar(1, 6, 1, f"{LAJE}_1")
    p.pintar(1, 0, 0, f"{LAJE}_{7 + (1 + k) % 4}")
    return base


def main() -> int:
    pasta = Path(sys.argv[1])
    pasta.mkdir(parents=True, exist_ok=True)
    for var in VARIANTES:
        for f in FRENTES:
            (pasta / f"casa_br_{var}_{f}.tbx").write_text(montar(var, f).texto(), encoding="utf-8")
    for var in CASINHAS:
        for f in FRENTES:
            (pasta / f"casinha_{var}_{f}.tbx").write_text(montar_casinha(var, f).texto(), encoding="utf-8")
    print(f"{len(VARIANTES) * 4} plantas em {pasta}: {len(VARIANTES)} variantes, frentes {list(FRENTES)}; "
          f"{len(CASINHAS) * 4} casinhas 7 x 8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
