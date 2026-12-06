"""Sobrado de classe alta, desenhado à mão para o BuildingEd (pedido do usuário, 04/12/2026: o mapa
mostra as classes do Rio; casas de bairro rico na Gávea, Jardim Botânico, Urca, Lagoa).

Casa de dois andares como as de bairro nobre daqui: muro com portão de garagem largo (2 carros),
portão social, jardim com churrasqueira e mesa, sala de estar e de jantar, lavabo, cozinha, área de
serviço com tanque, **quarto e banheiro de empregada** (dependência de empregada, típica do Brasil),
sala de TV; em cima, suíte com banheiro, mais 3 quartos e banheiro social; telhado de quatro águas
de telha cerâmica. Só móveis do jogo base (D-16) e objetos do Kit Brasil (tanque, churrasqueira,
cadeiras de fio, espada-de-são-jorge), todos com modelo 3D e com a função da peça do jogo.

Planta (frente para o SUL, 12 x 14 tiles; x de oeste para leste, y de norte para sul):
- térreo, corpo y 0..7: jantar (x 0..4, y 0..3), estar (x 0..4, y 4..7), hall com a escada (x 5..6),
  cozinha (x 7..9, y 0..3), serviço (x 10..11, y 0..1), quarto de empregada (x 10..11, y 2..3),
  lavabo (x 7..8, y 4..5), banheiro de serviço (x 9..11, y 4..5), sala de TV (x 7..11, y 6..7);
- 1º andar: suíte (x 0..4, y 0..4) com banheiro (x 0..1, y 5..7), quarto (x 2..4, y 5..7), hall
  (x 5..6 e x 7..8, y 6..7), quarto (x 7..11, y 0..3), banheiro social (x 7..8, y 4..5),
  quarto de duas camas (x 9..11, y 4..7);
- frente y 8..13: garagem de bloquete (x 0..5), caminho de pedra (x 6), jardim com churrasqueira
  (x 7..11); muro na frente (borda y = 14) e dos lados.
A cópia não gira no KnoxMap (K35): 4 versões (rua ao S, E, N, W), giradas aqui.

Uso: python -I -X utf8 casa_alta_tbx.py <pasta de saída>
Grava casa_alta_<variante>_<frente>.tbx (12 x 14) e casa_alta_<variante>12_<frente>.tbx (12 x 12).
"""
from __future__ import annotations

import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
from casa_br_tbx import LAJE, MUROS, OBJ, PAREDES, PISOS, Casa, _moveis  # noqa: E402
from predio_br_tbx import FRENTES, pecas8  # noqa: E402
from tbx_mao import Predio, pecas_telhado30  # noqa: E402

W, H = 12, 14
JAN = "rsb_janelas_casa_01"
TELHA = "roofs_04"                      # telha cerâmica avermelhada do jogo (estilo "render" do KnoxMap)

# fachada (pecas8 das paredes da casa), muro, portão social, portão de garagem (base N fechado),
# janela da sala e dos quartos (rsb_janelas_casa_01)
VARIANTES = {
    "a": {"fachada": 20, "muro": 12, "social": 4, "garagem": 19, "janela": 8, "janela_quarto": 16},
    "b": {"fachada": 16, "muro": 16, "social": 0, "garagem": 35, "janela": 0, "janela_quarto": 16},
}


def montar(variante: str, frente: str = "S", H: int = H) -> Predio:
    """H = fundo do lote: 14 (jardim de 6) ou 12 (jardim de 4, para quarteirão mais raso)."""
    v = VARIANTES[variante]
    k = FRENTES[frente]
    base = Predio(W, H, 3) if k % 2 == 0 else Predio(H, W, 3)   # 2 andares + o do telhado
    p = Casa(base, k, W, H)
    E = p.entrada
    ext = E("exterior_walls", pecas8(PAREDES, v["fachada"]))
    branco = E("interior_walls", pecas8(PAREDES, 20))
    azulejo = E("interior_walls", pecas8(PAREDES, 36))
    porta = E("doors", {"West": "fixtures_doors_01_000", "North": "fixtures_doors_01_001",
                        "WestOpen": "fixtures_doors_01_002", "NorthOpen": "fixtures_doors_01_003"})
    moldura = E("door_frames", {"West": "fixtures_doors_frames_01_000", "North": "fixtures_doors_frames_01_001"})
    janela = E("windows", {"West": f"{JAN}_{v['janela']}", "North": f"{JAN}_{v['janela'] + 1}"})
    janela_quarto = E("windows", {"West": f"{JAN}_{v['janela_quarto']}", "North": f"{JAN}_{v['janela_quarto'] + 1}"})
    tacos = E("floors", {"Floor": "floors_interior_tilesandwood_01_040"})
    porcelanato = E("floors", {"Floor": f"{PISOS}_003"})
    t = lambda i: f"{TELHA}_{i:03d}"  # noqa: E731
    topo = E("roof_tops", {k2: t(22) for k2 in ("West1", "West2", "West3", "North1", "North2", "North3")})
    cap = E("roof_caps", {"CapRiseE1": "walls_exterior_roofs_09_080", "CapRiseE2": "walls_exterior_roofs_09_081",
                          "CapRiseE3": "walls_exterior_roofs_09_082", "CapFallE1": "walls_exterior_roofs_09_088",
                          "CapFallE2": "walls_exterior_roofs_09_089", "CapFallE3": "walls_exterior_roofs_09_090",
                          "CapRiseS1": "walls_exterior_roofs_09_093", "CapRiseS2": "walls_exterior_roofs_09_092",
                          "CapRiseS3": "walls_exterior_roofs_09_091", "CapFallS1": "walls_exterior_roofs_09_085",
                          "CapFallS2": "walls_exterior_roofs_09_084", "CapFallS3": "walls_exterior_roofs_09_083",
                          "PeakPt5S": "walls_exterior_roofs_09_087", "PeakPt5E": "walls_exterior_roofs_09_095",
                          "PeakOnePt5S": "walls_exterior_roofs_09_086", "PeakOnePt5E": "walls_exterior_roofs_09_094",
                          "PeakTwoPt5S": "walls_exterior_roofs_09_097", "PeakTwoPt5E": "walls_exterior_roofs_09_096"})
    t30 = lambda i: f"roofs_30_09_{i:03d}"  # noqa: E731  (telha a 30 graus da mesma cor)
    inclinadas = {"SlopeS1": t(0), "SlopeS2": t(1), "SlopeS3": t(2), "SlopeE1": t(5), "SlopeE2": t(4),
                  "SlopeE3": t(3), "SlopePt5S": t(15), "SlopePt5E": t(14), "SlopeOnePt5S": t(15),
                  "SlopeOnePt5E": t(14), "SlopeTwoPt5S": t(15), "SlopeTwoPt5E": t(14)}
    inclinadas.update(pecas_telhado30(t30(0)[:-4]))       # águas, quinas e cumeeira (K77)
    slope = E("roof_slopes", inclinadas)
    forro = E("ceiling", {"Ceiling": "ceilings_01_000"})
    escada = E("stairs", {"West1": "fixtures_stairs_01_000", "West2": "fixtures_stairs_01_001", "West3": "fixtures_stairs_01_002",
                          "North1": "fixtures_stairs_01_008", "North2": "fixtures_stairs_01_009", "North3": "fixtures_stairs_01_010"})
    base.attrs = {"ExteriorWall": ext, "ExteriorWallTrim": 0, "Door": porta, "DoorFrame": moldura, "Window": janela,
                  "Curtains": 0, "Shutters": 0, "Stairs": escada, "RoofCap": cap, "RoofSlope": slope, "RoofTop": topo,
                  "GrimeWall": 0}
    M = _moveis(p)
    CORES = {"hall": "37 228 228", "livingroom": "233 112 19", "diningroom": "201 145 72", "bedroom": "26 26 52",
             "bathroom": "15 66 251", "kitchen": "200 40 40", "laundry": "50 109 111"}
    ids = {}

    def sala(nv, nome, x, y, w, h, piso, parede, chave=None):
        c = ids.get(chave) if chave else None
        if c is None:
            c = p.comodo(nome, CORES[nome], parede, piso, forro)
            if chave:
                ids[chave] = c
        p.sala(nv, c, x, y, w, h)

    def m(nome, x, y, o, nv=0):
        p.mob(nv, M[nome], x, y, o)

    # ================= térreo
    sala(0, "diningroom", 0, 0, 5, 4, porcelanato, branco)
    sala(0, "livingroom", 0, 4, 5, 4, porcelanato, branco)
    sala(0, "hall", 5, 0, 2, 8, porcelanato, branco)
    sala(0, "kitchen", 7, 0, 3, 4, porcelanato, azulejo)
    sala(0, "laundry", 10, 0, 2, 2, porcelanato, azulejo)
    sala(0, "bedroom", 10, 2, 2, 2, porcelanato, branco)           # quarto de empregada
    sala(0, "bathroom", 7, 4, 2, 2, porcelanato, azulejo)          # lavabo
    sala(0, "bathroom", 9, 4, 3, 2, porcelanato, azulejo)          # banheiro de serviço
    sala(0, "livingroom", 7, 6, 5, 2, tacos, branco)               # sala de TV
    p.escada(0, 5, 2, escada)                                      # sobe para o norte; chega em (5, 1)

    for x, y, d in ((6, 8, "N"), (2, 4, "N"), (5, 1, "W"), (5, 6, "W"), (7, 1, "W"), (10, 1, "W"),   # serviço longe da bancada (K81)
                    (10, 2, "N"), (10, 4, "N"), (7, 4, "W"), (7, 6, "W")):
        p.porta(0, x, y, d, porta, moldura)
    for x, y, d in ((1, 8, "N"), (3, 8, "N"), (8, 8, "N"), (10, 8, "N"), (0, 1, "W"), (0, 5, "W"),
                    (2, 0, "N"), (8, 0, "N"), (W, 3, "W"), (W, 5, "W"), (W, 0, "W")):
        p.janela(0, x, y, d, janela)

    # jantar
    m("mesa_jantar", 1, 1, "W")
    for x in (1, 2):
        m("cadeira", x, 0, "N")
        m("cadeira", x, 2, "S")
    m("estante", 4, 0, "N")
    m("planta", 4, 3, "S")
    m("quadro", 0, 2, "W")
    m("relogio", 3, 0, "N")
    m("interruptor", 4, 3, "E")
    # estar: sofá de frente para a TV no rack, tapete livre no meio (K90), poltrona e abajur
    m("sofa", 0, 5, "W")
    m("tapete", 1, 5, "W")
    m("rack", 4, 5, "E")                        # longe da porta do hall (5, 6) (K81)
    m("tv_rack", 4, 5, "E")
    m("poltrona", 2, 7, "S")
    m("criado_mudo", 0, 7, "W")
    m("abajur", 0, 7, "W")
    m("planta", 4, 7, "S")
    m("quadro", 0, 4, "W")
    m("interruptor", 0, 7, "W")
    # hall
    m("planta", 6, 0, "N")
    m("capacho", 6, 6, "W")                     # na porta da rua (6, 8)
    m("interruptor", 6, 7, "E")
    # cozinha: fogão, pia e bancada com armários em cima; geladeira; mesinha com cadeira; lixeira
    m("fogao", 7, 0, "N")
    m("pia_cozinha", 8, 0, "N")
    m("bancada", 9, 0, "N")
    m("cafeteira", 9, 0, "N")
    m("armario_alto", 8, 0, "N")
    m("armario_alto", 9, 0, "N")
    m("geladeira", 9, 3, "E")
    m("mesinha", 7, 3, "N")                     # mesinha de canto; o meio (8, 1..3) livre até a geladeira
    m("cadeira", 7, 2, "N")
    m("lixeira", 9, 2, "E")
    m("interruptor", 7, 3, "W")
    # serviço: tanque de cimento (com água) e máquina de lavar
    m("tanque", 11, 0, "N")
    m("maquina_lavar", 11, 1, "E")
    # quarto e banheiro de empregada
    m("cama_solteiro", 11, 2, "N")
    m("box_chuveiro", 11, 5, "E")
    m("pia_banheiro", 11, 4, "E")
    m("vaso", 9, 4, "W")
    # lavabo (2 x 2, porta em (7, 4)): vaso e pia na parede leste, os dois com a frente livre
    m("vaso", 8, 4, "E")
    m("pia_banheiro", 8, 5, "E")
    # sala de TV (5 x 2): sofá na parede leste, TV no rack na oeste, tapete no meio
    m("sofa", 11, 6, "E")
    m("tapete", 9, 6, "W")
    m("rack", 7, 7, "W")
    m("tv_rack", 7, 7, "W")

    # ================= 1º andar
    sala(1, "bedroom", 0, 0, 5, 5, tacos, branco)                  # suíte
    sala(1, "bathroom", 0, 5, 2, 3, porcelanato, azulejo)          # banheiro da suíte
    sala(1, "bedroom", 2, 5, 3, 3, tacos, branco)
    sala(1, "hall", 5, 0, 2, 8, tacos, branco, chave="hall1")
    sala(1, "hall", 7, 7, 2, 1, tacos, branco, chave="hall1")
    sala(1, "bedroom", 7, 0, 5, 4, tacos, branco)
    sala(1, "bathroom", 7, 4, 2, 3, porcelanato, azulejo)          # banheiro social (2 x 3, K90)
    sala(1, "bedroom", 9, 4, 3, 4, tacos, branco)                  # quarto de duas camas

    for x, y, d in ((5, 0, "W"), (1, 5, "N"), (5, 6, "W"), (7, 1, "W"), (7, 4, "W"), (9, 7, "W")):
        p.porta(1, x, y, d, porta, moldura)
    for x, y, d in ((2, 0, "N"), (0, 2, "W"), (9, 0, "N"), (W, 1, "W"), (W, 5, "W"), (3, 8, "N"), (10, 8, "N")):
        p.janela(1, x, y, d, janela_quarto)
    for x, y, d in ((0, 6, "W"), (8, 8, "N"), (6, 0, "N")):
        p.janela(1, x, y, d, janela)

    # suíte
    m("cama_casal", 1, 0, "N", 1)
    m("criado_mudo", 0, 0, "N", 1)
    m("criado_mudo", 3, 0, "N", 1)
    m("guarda_roupa", 4, 2, "E", 1)
    m("abajur", 0, 0, "N", 1)
    m("abajur", 3, 0, "N", 1)
    m("tapete_cama", 1, 2, "N", 1)
    m("comoda", 0, 4, "W", 1)
    m("poltrona", 3, 4, "S", 1)
    m("quadro", 0, 3, "W", 1)
    m("interruptor", 4, 1, "E", 1)
    # banheiro da suíte
    m("pia_banheiro", 0, 5, "W", 1)
    m("box_chuveiro", 0, 7, "W", 1)
    m("vaso", 1, 7, "S", 1)
    m("tapete_banho", 0, 6, "N", 1)
    # quarto (frente)
    m("cama_solteiro", 2, 5, "W", 1)
    m("criado_mudo", 2, 6, "W", 1)
    m("abajur", 2, 6, "W", 1)
    m("guarda_roupa", 2, 7, "S", 1)
    m("comoda", 4, 7, "S", 1)
    # quarto dos fundos (porta em (7, 1)): guarda-roupa embaixo, o canto (11, 1) livre para o criado
    m("cama_casal", 9, 0, "N", 1)
    m("criado_mudo", 8, 0, "N", 1)
    m("criado_mudo", 11, 0, "N", 1)
    m("abajur", 8, 0, "N", 1)
    m("tapete_cama", 9, 2, "N", 1)
    m("guarda_roupa", 10, 3, "S", 1)
    m("comoda", 8, 3, "S", 1)
    # banheiro social (2 x 3, porta em (7, 4) pelo oeste)
    m("pia_banheiro", 8, 4, "E", 1)
    m("vaso", 7, 6, "S", 1)
    m("box_chuveiro", 8, 6, "E", 1)
    # quarto de duas camas (porta em (9, 7) pelo oeste)
    m("cama_solteiro", 9, 4, "N", 1)
    m("cama_solteiro", 11, 4, "N", 1)
    m("criado_mudo", 10, 4, "N", 1)
    m("abajur", 10, 4, "N", 1)
    m("guarda_roupa", 10, 7, "S", 1)
    # hall de cima
    m("planta", 6, 7, "S", 1)

    # telhado de quatro águas de telha cerâmica, a 30 graus (como as casas do KnoxMap: o de 30 graus
    # precisa de largura ímpar, então cobre 7 das 8 fileiras e a de trás fica com laje)
    p.telhado(2, 0, 1, W, 7, cap, slope, topo, profundidade="Zero", tipo="Peak30Quad")   # andar do telhado
    p.laje(1, 0, 0, W, 1, topo, cap, slope)

    # ================= frente: garagem, caminho, jardim com churrasqueira
    for y in range(8, H):
        for x in range(6):
            p.peca_chao(0, x, y, f"{PISOS}_005")                    # bloquete
        p.peca_chao(0, 6, y, f"{PISOS}_000")                        # caminho de pedra miracema
    for y in range(8, 12):
        for x in range(8, 12):
            p.peca_chao(0, x, y, f"{PISOS}_001")                    # ardósia da churrasqueira
    p.pintar(0, 10, 8, f"{LAJE}_{4 if k % 2 else 3}")                # churrasqueira de tijolo
    m("mesa_jantar", 9, 10, "W")
    m("cadeira_fio", 9, 11, "S")
    m("cadeira_fio_azul", 11, 10, "E")
    m("cadeira_fio", 9, 9, "N")
    # no jardim raso (H 12) a espada do meio fechava a volta da mesa (K90)
    for x, y in ((7, H - 1), (11, H - 1), (7, 9)) + (((8, H - 2),) if H > 12 else ()):
        m("espada", x, y, "N")

    muro = {"N": f"{MUROS}_{v['muro']}", "W": f"{MUROS}_{v['muro'] + 1}"}
    for y in range(8, H):
        p.borda_pintada(0, 0, y, "W", muro)
        p.borda_pintada(0, W, y, "W", muro)
    for x in range(7, 12):
        p.borda_pintada(0, x, H, "N", muro)
    p.portao_garagem(0, 0, H, v["garagem"])
    p.portao_garagem(0, 3, H, v["garagem"])
    so = v["social"]
    p.borda_pintada(0, 6, H, "N", {"N": f"{PORTOES}_{so + 1}", "W": f"{PORTOES}_{so}"})
    p.borda_pintada(0, 7, H, "N", {"N": f"{OBJ}_19", "W": f"{OBJ}_23"}, "WallFurniture", um_lado=True)
    p.borda_pintada(0, 8, H, "N", {"N": f"{OBJ}_18", "W": f"{OBJ}_22"}, "WallFurniture", um_lado=True)
    return base


PORTOES = "rsb_portoes_casa_01"


def main() -> int:
    pasta = Path(sys.argv[1])
    pasta.mkdir(parents=True, exist_ok=True)
    for var in VARIANTES:
        for f in FRENTES:
            (pasta / f"casa_alta_{var}_{f}.tbx").write_text(montar(var, f).texto(), encoding="utf-8")
            (pasta / f"casa_alta_{var}12_{f}.tbx").write_text(montar(var, f, 12).texto(), encoding="utf-8")
    print(f"{len(VARIANTES) * 8} plantas em {pasta}: variantes {list(VARIANTES)}, frentes {list(FRENTES)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
