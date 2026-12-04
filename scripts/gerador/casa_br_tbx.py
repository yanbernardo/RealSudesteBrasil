"""Casa térrea brasileira com muro e portão, desenhada à mão para o BuildingEd (D-16, 04/12/2026).

Pedido do usuário: cômodos e camas certos vêm de plantas brasileiras, e a ambientação brasileira é
parte central do projeto. As casas do KnoxMap são americanas (gramado aberto na frente, sem muro).
Aqui: casa de 2 quartos com laje, garagem descoberta e quintal na frente, muro em volta, portão de
garagem e portão social de grade, interfone e relógio de luz no muro, grades nas janelas da frente,
caixa d'água, antena e varal na laje. Só móveis do jogo base (D-16), mais objetos do Kit Brasil
(tanque, botijão, cadeiras de fio, espada-de-são-jorge), todos com modelo 3D (kit_3d.py) e com a
função da peça do jogo (o tanque tem água como a pia).

Planta (frente para o SUL, 8 x 10 tiles; x de oeste para leste, y de norte para sul):
- y 0..2: quarto de casal (x 0..2), banheiro com box (x 3..4, y 0..1), corredor (x 3..4, y 2),
  quarto das crianças com duas camas de solteiro (x 5..7);
- y 3..5: sala (x 0..3), cozinha (x 4..6), área de serviço com tanque e máquina (x 7);
- y 6..9: garagem descoberta de bloquete (x 0..3) e quintal com cadeiras de fio e plantas (x 4..7);
- muro nas laterais do quintal e na frente (borda y = 10), com portão de garagem de 3 tiles
  (x 0..2) e portão social (x 5).
A cópia não gira no KnoxMap (K35): 4 versões (rua ao S, E, N, W), giradas aqui. Peças de parede de
um lado só (grade, interfone, relógio) só existem viradas para sul/leste (N/O do Kit): nas versões
em que o lado de fora delas vira norte/oeste, elas saem (como o quadro no prédio).

Uso: python -I -X utf8 casa_br_tbx.py <pasta de saída>
Grava casa_br_<variante>_<frente>.tbx.
"""
from __future__ import annotations

import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
from tbx_mao import Predio  # noqa: E402
from predio_br_tbx import DE_PAREDE, FRENTES, JOGO, Girado, pecas8  # noqa: E402

W, H = 8, 10
PAREDES = "rsb_paredes_casa_01"
PISOS = "rsb_pisos_casa_01"
OBJ = "rsb_objetos_casa_01"
LAJE = "rsb_objetos_laje_01"
MUROS = "rsb_muros_casa_01"
PORTOES = "rsb_portoes_casa_01"

# variante: fachada (pecas8 das paredes da casa), muro (base na folha de muros), portão social
# (base: grade preta 0, chapa branca 4, grade verde 8), portão de garagem (base fechado N: branco 19,
# marrom 35), grade das janelas (Kit: reta 20/24, losango 21/25), piso da sala e dos quartos
VARIANTES = {
    "a": {"fachada": 0, "janela": 8, "janela_quarto": 16, "muro": 12, "social": 0, "garagem": 19, "grade": (20, 24), "piso": "tacos"},
    "b": {"fachada": 4, "janela": 0, "janela_quarto": 16, "muro": 16, "social": 8, "garagem": 35, "grade": (21, 25), "piso": "ceramica"},
    "c": {"fachada": 16, "janela": 8, "janela_quarto": 16, "muro": 8, "social": 4, "garagem": 19, "grade": (21, 25), "piso": "tacos"},
    "d": {"fachada": 20, "janela": 24, "janela_quarto": 24, "muro": 0, "social": 0, "garagem": 35, "grade": (20, 24), "piso": "ceramica"},
}

KIT = {   # objetos do Kit Brasil no formato dos móveis (orient = lado das COSTAS)
    "cadeira_fio": {"N": {"0,0": f"{OBJ}_6"}, "W": {"0,0": f"{OBJ}_7"}, "S": {"0,0": f"{OBJ}_8"}, "E": {"0,0": f"{OBJ}_9"}},
    "cadeira_fio_azul": {"N": {"0,0": f"{OBJ}_10"}, "W": {"0,0": f"{OBJ}_11"}, "S": {"0,0": f"{OBJ}_12"}, "E": {"0,0": f"{OBJ}_13"}},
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


class Casa(Girado):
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


def montar(variante: str, frente: str = "S") -> Predio:
    v = VARIANTES[variante]
    k = FRENTES[frente]
    base = Predio(W, H, 1) if k % 2 == 0 else Predio(H, W, 1)
    p = Casa(base, k, W, H)
    E = p.entrada
    ext = E("exterior_walls", pecas8(PAREDES, v["fachada"]))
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
    topo = E("roof_tops", {k2: "rsb_lajes_01_000" for k2 in ("West1", "West2", "West3", "North1", "North2", "North3")})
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
                  "Curtains": 0, "Shutters": 0, "Stairs": 0, "RoofCap": cap, "RoofSlope": slope, "RoofTop": topo,
                  "GrimeWall": 0}
    M = {n: p.movel(n, o) for n, o in {**JOGO, **KIT, **CATALOGO}.items()}
    M.update({n: p.movel(n, o, "WallFurniture") for n, o in DE_PAREDE.items()})
    CORES = {"hall": "37 228 228", "livingroom": "233 112 19", "bedroom": "26 26 52",
             "bathroom": "15 66 251", "kitchen": "200 40 40", "laundry": "50 109 111"}

    def sala(nome, x, y, w, h, piso, parede):
        p.sala(0, p.comodo(nome, CORES[nome], parede, piso, forro), x, y, w, h)

    def m(nome, x, y, o, nivel=0):
        p.mob(nivel, M[nome], x, y, o)

    # ---- cômodos
    sala("bedroom", 0, 0, 3, 3, piso_quarto, branco)       # quarto de casal
    sala("bathroom", 3, 0, 2, 2, ceramica, azulejo)
    sala("hall", 3, 2, 2, 1, piso_quarto, branco)
    sala("bedroom", 5, 0, 3, 3, piso_quarto, branco)       # quarto das crianças
    sala("livingroom", 0, 3, 4, 3, piso_quarto, branco)
    sala("kitchen", 4, 3, 3, 3, ceramica, azulejo)
    sala("laundry", 7, 3, 1, 3, ceramica, azulejo)

    # ---- portas e janelas
    for x, y, d in ((2, 6, "N"), (5, 6, "N"), (3, 3, "N"), (4, 2, "N"), (3, 2, "W"), (5, 2, "W"),
                    (4, 5, "W"), (7, 4, "W")):
        p.porta(0, x, y, d, porta, moldura)
    frente_janelas = [(0, 6, "N"), (1, 6, "N"), (4, 6, "N"), (6, 6, "N")]
    leste_janelas = [(W, 1, "W"), (W, 4, "W")]
    for x, y, d in [(1, 0, "N"), (0, 1, "W"), (6, 0, "N"), (W, 1, "W")]:          # quartos: veneziana
        p.janela(0, x, y, d, janela_quarto)
    for x, y, d in [(3, 0, "N"), (0, 4, "W"), (W, 4, "W")] + frente_janelas:
        p.janela(0, x, y, d, janela)
    gN, gW = v["grade"]
    for x, y, d in frente_janelas + leste_janelas:            # grade por fora (só as que dão para fora do lote)
        p.borda_pintada(0, x, y, d, {"N": f"{OBJ}_{gN}", "W": f"{OBJ}_{gW}"}, "WallFurniture", um_lado=True)

    # ---- móveis
    # quarto de casal
    m("cama_casal", 0, 0, "N")
    m("guarda_roupa", 2, 0, "E")
    m("comoda", 0, 2, "W")
    m("interruptor", 1, 2, "S")
    # quarto das crianças: duas camas de solteiro e criado-mudo no meio
    m("cama_solteiro", 5, 0, "N")
    m("cama_solteiro", 7, 0, "N")
    m("criado_mudo", 6, 0, "N")
    m("guarda_roupa", 6, 2, "S")
    m("interruptor", 5, 2, "S")
    # banheiro: box com chuveiro, pia, vaso
    m("box_chuveiro", 3, 0, "N")
    m("pia_banheiro", 4, 0, "N")
    m("vaso", 3, 1, "W")
    m("interruptor", 4, 1, "E")
    # sala
    m("sofa", 0, 3, "W")
    m("mesa_centro", 1, 3, "W")
    m("tv", 3, 4, "E")
    m("poltrona", 0, 5, "S")
    m("quadro", 0, 3, "W")
    m("interruptor", 2, 5, "S")
    # cozinha: fogão com botijão do lado, pia, bancada com armário em cima, geladeira
    m("fogao", 4, 3, "N")
    m("botijao", 4, 4, "N")
    m("pia_cozinha", 5, 3, "N")
    m("bancada", 6, 3, "N")
    m("armario_alto", 5, 3, "N")
    m("armario_alto", 6, 3, "N")
    m("geladeira", 6, 5, "E")
    m("interruptor", 4, 5, "S")
    # área de serviço: tanque de cimento (com água) e máquina de lavar
    m("tanque", 7, 3, "N")
    m("maquina_lavar", 7, 5, "S")

    # ---- quintal e garagem (sem cômodo): piso pintado
    for y in range(6, 10):
        for x in range(4):
            p.peca_chao(0, x, y, f"{PISOS}_005")                # bloquete
        for x in range(4, 8):
            if not (x >= 6 and y >= 8):                          # canteiro no canto (terra do lote)
                p.peca_chao(0, x, y, f"{PISOS}_000")             # pedra miracema
    m("cadeira_fio", 6, 7, "N")
    m("cadeira_fio_azul", 7, 7, "N")
    m("espada", 7, 8, "N")
    m("espada", 6, 9, "N")
    m("espada", 4, 6, "N")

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

    # ---- laje com caixa d'água, antena e varal
    p.laje(0, 0, 0, W, 6, topo, cap, slope)
    p.pintar(1, 6, 1, f"{LAJE}_0")                               # caixa d'água de 1000 L
    p.pintar(1, 0, 0, f"{LAJE}_{7 + (1 + k) % 4}")               # antena (gira com a casa)
    p.pintar(1, 2, 3, f"{LAJE}_{11 if k % 2 == 0 else 12}")      # varal (x ou y, conforme o giro)
    p.pintar(1, 3, 3, f"{LAJE}_{11 if k % 2 == 0 else 12}")
    return base


def main() -> int:
    pasta = Path(sys.argv[1])
    pasta.mkdir(parents=True, exist_ok=True)
    for var in VARIANTES:
        for f in FRENTES:
            (pasta / f"casa_br_{var}_{f}.tbx").write_text(montar(var, f).texto(), encoding="utf-8")
    print(f"{len(VARIANTES) * 4} plantas em {pasta}: variantes {list(VARIANTES)}, frentes {list(FRENTES)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
