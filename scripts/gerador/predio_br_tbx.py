"""Prédio de apartamento brasileiro pequeno, desenhado à mão para o BuildingEd (U4, 04/12/2026).

Pedido do usuário: as torres pequenas do KnoxMap (10 x 11) só tinham quitinete sem cama; os cômodos
certos vêm de plantas brasileiras, e "os apartamentos devem se parecer com o que temos aqui pelo
Brasil" (a ambientação é parte central do projeto). Só móveis do jogo base (D-16).

Planta (frente para o SUL, 10 x 11 tiles; x de oeste para leste, y de norte para sul):
- x 0..2: circulação (hall) do térreo ao último andar, com a escada; as escadas alternam entre as
  colunas x = 0 e x = 1 (o buraco de uma não pega a outra), e a coluna x = 2 liga as duas pontas;
- térreo: portaria na frente (mesa do porteiro, sofá de espera), zeladoria/depósito e banheiro de
  serviço no fundo, lixeira com porta de serviço na lateral;
- andares: um apartamento de quarto e sala por andar ("apartamento de 1 quarto"):
  sala na frente (sofá, TV, mesa de jantar), corredorzinho, quarto (cama de casal, guarda-roupa,
  cômoda), banheiro com box e chuveiro (não banheira), cozinha com azulejo (fogão, geladeira, pia,
  bancada, armário, mesinha) e área de serviço (máquina de lavar e tanque de cimento do Kit Brasil);
- laje plana no alto, com a caixa d'água azul em cima da escada.
Fachada de grafiato do Kit Brasil (cor por número de andares), paredes brancas por dentro, cerâmica
na cozinha, no banheiro e na área.

A cópia não gira no KnoxMap (K35): cada prédio sai em 4 versões (rua ao S, E, N, W), giradas aqui.
As escadas do BuildingEd só sobem para o norte ou para o oeste: na versão girada a escada sai com a
ponta de cima trocada, e a circulação de 3 tiles serve às duas pontas.

Uso: python -I -X utf8 predio_br_tbx.py <pasta de saída> [andares ...]
Grava predio_br_<andares>_<frente>.tbx.
"""
from __future__ import annotations

import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
from tbx_mao import Predio  # noqa: E402

W, H = 10, 11
PAREDES = "rsb_paredes_casa_01"
PISOS = "rsb_pisos_casa_01"
CORES_FACHADA = [0, 16, 4, 20]          # grafiato amarelo, pêssego, verde claro, branco (pecas8)
GIRO = {"N": "W", "W": "S", "S": "E", "E": "N"}   # um quarto de volta, de sul para leste
SIMETRICO = {"E": "W", "S": "N"}         # mesa e afins: a peça W/N serve para E/S (mesma forma)


def pecas8(folha, b):
    n = lambda i: f"{folha}_{i:03d}"
    return {"West": n(b), "North": n(b + 1), "NorthWest": n(b + 2), "SouthEast": n(b + 3),
            "WestWindow": n(b + 8), "NorthWindow": n(b + 9), "WestDoor": n(b + 10), "NorthDoor": n(b + 11)}


JOGO = {   # orient = lado das COSTAS (peças do catálogo do KnoxMap, knoxbuild/catalog.py)
    "cama_casal": {"W": {"0,0": "furniture_bedding_01_030", "0,1": "furniture_bedding_01_028", "1,0": "furniture_bedding_01_031", "1,1": "furniture_bedding_01_029"},
                   "N": {"0,0": "furniture_bedding_01_025", "0,1": "furniture_bedding_01_024", "1,0": "furniture_bedding_01_027", "1,1": "furniture_bedding_01_026"}},
    "guarda_roupa": {"W": {"0,0": "furniture_storage_01_001", "0,1": "furniture_storage_01_000"}, "N": {"0,0": "furniture_storage_01_002", "1,0": "furniture_storage_01_003"},
                     "E": {"0,0": "furniture_storage_01_005", "0,1": "furniture_storage_01_004"}, "S": {"0,0": "furniture_storage_01_006", "1,0": "furniture_storage_01_007"}},
    "comoda": {"W": {"0,0": "furniture_storage_01_008"}, "N": {"0,0": "furniture_storage_01_009"}, "E": {"0,0": "furniture_storage_01_010"}, "S": {"0,0": "furniture_storage_01_011"}},
    "sofa": {"W": {"0,0": "furniture_seating_indoor_01_003", "0,1": "furniture_seating_indoor_01_002"}, "N": {"0,0": "furniture_seating_indoor_01_000", "1,0": "furniture_seating_indoor_01_001"},
             "E": {"0,0": "furniture_seating_indoor_01_005", "0,1": "furniture_seating_indoor_01_004"}, "S": {"0,0": "furniture_seating_indoor_01_006", "1,0": "furniture_seating_indoor_01_007"}},
    "poltrona": {"W": {"0,0": "furniture_seating_indoor_01_013"}, "N": {"0,0": "furniture_seating_indoor_01_012"}, "E": {"0,0": "furniture_seating_indoor_01_014"}, "S": {"0,0": "furniture_seating_indoor_01_015"}},
    "tv": {"W": {"0,0": "appliances_television_01_000"}, "N": {"0,0": "appliances_television_01_001"}, "E": {"0,0": "appliances_television_01_002"}, "S": {"0,0": "appliances_television_01_003"}},
    "mesa_centro": {"W": {"0,0": "furniture_tables_low_01_001", "0,1": "furniture_tables_low_01_000"}, "N": {"0,0": "furniture_tables_low_01_014", "1,0": "furniture_tables_low_01_015"}},
    "mesa_jantar": {"W": {"0,0": "furniture_tables_high_01_000", "1,0": "furniture_tables_high_01_001"}, "N": {"0,0": "furniture_tables_high_01_003", "0,1": "furniture_tables_high_01_002"}},
    "mesinha": {"W": {"0,0": "furniture_tables_high_01_023"}, "N": {"0,0": "furniture_tables_high_01_006"}, "E": {"0,0": "furniture_tables_high_01_014"}, "S": {"0,0": "furniture_tables_high_01_007"}},
    "cadeira": {"W": {"0,0": "furniture_seating_indoor_02_004"}, "N": {"0,0": "furniture_seating_indoor_02_005"}, "E": {"0,0": "furniture_seating_indoor_02_006"}, "S": {"0,0": "furniture_seating_indoor_02_007"}},
    "geladeira": {"W": {"0,0": "appliances_refrigeration_01_001"}, "N": {"0,0": "appliances_refrigeration_01_000"}, "E": {"0,0": "appliances_refrigeration_01_003"}, "S": {"0,0": "appliances_refrigeration_01_002"}},
    "fogao": {"W": {"0,0": "appliances_cooking_01_000"}, "N": {"0,0": "appliances_cooking_01_001"}, "E": {"0,0": "appliances_cooking_01_002"}, "S": {"0,0": "appliances_cooking_01_003"}},
    "pia_cozinha": {"W": {"0,0": "fixtures_sinks_01_008"}, "N": {"0,0": "fixtures_sinks_01_009"}, "E": {"0,0": "fixtures_sinks_01_010"}, "S": {"0,0": "fixtures_sinks_01_011"}},
    "bancada": {"W": {"0,0": "fixtures_counters_01_003"}, "N": {"0,0": "fixtures_counters_01_005"}, "E": {"0,0": "fixtures_counters_01_007"}, "S": {"0,0": "fixtures_counters_01_001"}},
    "maquina_lavar": {"W": {"0,0": "appliances_laundry_01_001"}, "N": {"0,0": "appliances_laundry_01_000"}, "E": {"0,0": "appliances_laundry_01_003"}, "S": {"0,0": "appliances_laundry_01_002"}},
    # tanque de cimento do Kit Brasil (rsb_objetos_casa_01: frente S, L, N, O; com água, como a pia do
    # jogo; modelo 3D em scripts/gerador/kit_3d.py)
    "tanque": {"N": {"0,0": "rsb_objetos_casa_01_0"}, "W": {"0,0": "rsb_objetos_casa_01_1"},
               "S": {"0,0": "rsb_objetos_casa_01_2"}, "E": {"0,0": "rsb_objetos_casa_01_3"}},
    "vaso": {"W": {"0,0": "fixtures_bathroom_01_001"}, "N": {"0,0": "fixtures_bathroom_01_000"}, "E": {"0,0": "fixtures_bathroom_01_002"}, "S": {"0,0": "fixtures_bathroom_01_003"}},
    # lavatório de coluna (as peças 000 a 003 são cuba de embutir: sem balcão, flutuam; K96)
    "pia_banheiro": {"W": {"0,0": "fixtures_sinks_01_013"}, "N": {"0,0": "fixtures_sinks_01_012"}, "E": {"0,0": "fixtures_sinks_01_029"}, "S": {"0,0": "fixtures_sinks_01_028"}},
    "box_chuveiro": {"W": {"0,0": "fixtures_bathroom_01_035"}, "N": {"0,0": "fixtures_bathroom_01_034"}, "E": {"0,0": "fixtures_bathroom_01_035"}, "S": {"0,0": "fixtures_bathroom_01_034"}},
    "mesa_porteiro": {"W": {"0,0": "location_business_office_generic_01_001", "0,1": "location_business_office_generic_01_000"},
                      "N": {"0,0": "location_business_office_generic_01_005", "1,0": "location_business_office_generic_01_006"},
                      "E": {"0,0": "location_business_office_generic_01_014", "0,1": "location_business_office_generic_01_013"},
                      "S": {"0,0": "location_business_office_generic_01_008", "1,0": "location_business_office_generic_01_010"}},   # 009 não existe no jogo
    "cadeira_escritorio": {"N": {"0,0": "furniture_seating_indoor_01_050"}, "S": {"0,0": "furniture_seating_indoor_01_051"},
                           "E": {"0,0": "furniture_seating_indoor_01_048"}, "W": {"0,0": "furniture_seating_indoor_01_049"}},
    "estante": {"W": {"0,0": "furniture_shelving_01_002"}, "N": {"0,0": "furniture_shelving_01_001"}, "E": {"0,0": "furniture_shelving_01_003"}, "S": {"0,0": "furniture_shelving_01_004"}},
    "planta": {"W": {"0,0": "vegetation_indoor_01_012"}, "N": {"0,0": "vegetation_indoor_01_010"}, "E": {"0,0": "vegetation_indoor_01_009"}, "S": {"0,0": "vegetation_indoor_01_011"}},
    "lixeira": {"W": {"0,0": "trashcontainers_01_20"}, "N": {"0,0": "trashcontainers_01_20"}, "E": {"0,0": "trashcontainers_01_20"}, "S": {"0,0": "trashcontainers_01_20"}},
}
DE_PAREDE = {
    "interruptor": {"W": {"0,0": "lighting_indoor_01_001"}, "N": {"0,0": "lighting_indoor_01_000"},
                    "E": {"0,0": "lighting_indoor_01_002"}, "S": {"0,0": "lighting_indoor_01_003"}},
    "armario_alto": {"W": {"0,0": "fixtures_counters_01_027"}, "N": {"0,0": "fixtures_counters_01_026"},
                     "E": {"0,0": "fixtures_counters_01_024"}, "S": {"0,0": "fixtures_counters_01_025"}},
    "quadro": {"W": {"0,0": "walls_decoration_01_034"}, "N": {"0,0": "walls_decoration_01_035"}},
    "espelho": {"W": {"0,0": "walls_decoration_01_003", "0,1": "walls_decoration_01_002"},
                "N": {"0,0": "walls_decoration_01_000", "1,0": "walls_decoration_01_001"}},
}
SEM_GIRO_SOME = {"quadro", "espelho"}    # só existem para parede oeste/norte: na parede leste/sul saem

# Decoração como nos apartamentos do jogo base (comparados em 06/12/2026: tapete, quadro, relógio,
# abajur no criado-mudo, TV em cima do rack, cafeteira na bancada, lixeira na cozinha). Peças do
# catálogo do KnoxMap (knoxbuild/catalog.py) e do mapa original; orient = lado das COSTAS.
TAPETES = {   # camada FloorFurniture: fica embaixo dos móveis
    "tapete": {"N": {"0,0": "floors_rugs_01_014", "0,1": "floors_rugs_01_008", "1,0": "floors_rugs_01_015", "1,1": "floors_rugs_01_009"},
               "W": {"0,0": "floors_rugs_01_006", "0,1": "floors_rugs_01_000", "1,0": "floors_rugs_01_007", "1,1": "floors_rugs_01_001"}},
    "tapete_largo": {"W": {"0,0": "floors_rugs_01_119", "0,1": "floors_rugs_01_118", "1,0": "floors_rugs_01_127", "1,1": "floors_rugs_01_126", "2,0": "floors_rugs_01_135", "2,1": "floors_rugs_01_134"},
                     "N": {"0,0": "floors_rugs_01_027", "0,1": "floors_rugs_01_026", "1,0": "floors_rugs_01_035", "1,1": "floors_rugs_01_034", "2,0": "floors_rugs_01_043", "2,1": "floors_rugs_01_042"}},
    "capacho": {"W": {"0,0": "floors_rugs_01_059", "0,1": "floors_rugs_01_058"}, "N": {"0,0": "floors_rugs_01_056", "1,0": "floors_rugs_01_057"}},
    "tapete_banho": {"W": {"0,0": "floors_rugs_01_051", "0,1": "floors_rugs_01_050"}, "N": {"0,0": "floors_rugs_01_048", "1,0": "floors_rugs_01_049"}},
    "tapete_cama": {"W": {"0,0": "floors_rugs_01_051", "0,1": "floors_rugs_01_050"}, "N": {"0,0": "floors_rugs_01_048", "1,0": "floors_rugs_01_049"}},
}
DECOR = {
    "criado_mudo": {"N": {"0,0": "furniture_storage_01_048"}, "W": {"0,0": "furniture_storage_01_049"},
                    "E": {"0,0": "furniture_storage_01_050"}, "S": {"0,0": "furniture_storage_01_051"}},
    # rack de TV: simétrico, o jogo só tem 2 peças (012 para O e L, 013 para N e S; BuildingFurniture.txt
    # lista só O e N). 014/015 são as metades da mesa de centro comprida
    "rack": {"W": {"0,0": "furniture_tables_low_01_012"}, "N": {"0,0": "furniture_tables_low_01_013"},
             "E": {"0,0": "furniture_tables_low_01_012"}, "S": {"0,0": "furniture_tables_low_01_013"}},
    "caixa": {"N": {"0,0": "trashcontainers_01_024"}, "W": {"0,0": "trashcontainers_01_025"}},
    "caixa_velha": {"N": {"0,0": "trashcontainers_01_026"}, "W": {"0,0": "trashcontainers_01_027"}},
}
SEM_GIRO_SOME.update({"relogio", "espelho_peq"})   # só existem para parede oeste/norte
# cuba de embutir -> móvel que o Girado.mob põe embaixo dela, se o quadrado ainda não tiver balcão (K96)
DE_EMBUTIR = {"pia_cozinha": "bancada"}
PENDURADOS = {   # na parede (camada WallFurniture)
    "relogio": {"W": {"0,0": "walls_decoration_01_104"}, "N": {"0,0": "walls_decoration_01_105"}},
    "espelho_peq": {"N": {"0,0": "walls_decoration_01_010"}, "W": {"0,0": "walls_decoration_01_011"}},
}
EM_CIMA = {   # em cima de outro móvel no mesmo quadrado. Camada Furniture, posto DEPOIS do móvel de baixo: na
    # WallFurniture, a peça de costas N ou W é compilada antes do móvel e sai atrás dele (K96)
    # orientações da lista oficial do BuildingEd (vendor/PZMappingTools/config/BuildingFurniture.txt);
    # a 1ª versão tinha a TV pequena trocada aos pares e virava a tela para longe do sofá (K91)
    "tv_rack": {"N": {"0,0": "appliances_television_01_004"}, "W": {"0,0": "appliances_television_01_005"},
                "S": {"0,0": "appliances_television_01_006"}, "E": {"0,0": "appliances_television_01_007"}},
    "abajur": {"S": {"0,0": "lighting_indoor_02_016"}, "E": {"0,0": "lighting_indoor_02_017"},
               "W": {"0,0": "lighting_indoor_02_018"}, "N": {"0,0": "lighting_indoor_02_019"}},
    "cafeteira": {"N": {"0,0": "appliances_cooking_01_056"}, "W": {"0,0": "appliances_cooking_01_057"},
                  "E": {"0,0": "appliances_cooking_01_058"}, "S": {"0,0": "appliances_cooking_01_059"}},
    "telefone": {"W": {"0,0": "location_business_office_generic_02_000"}, "N": {"0,0": "location_business_office_generic_02_001"},
                 "E": {"0,0": "location_business_office_generic_02_002"}, "S": {"0,0": "location_business_office_generic_02_003"}},
}


def todos_moveis(p) -> dict:
    """Todos os móveis e enfeites acima, já registrados na planta `p` (Girado), com a camada certa."""
    M = {n: p.movel(n, v) for n, v in JOGO.items()}
    M.update({n: p.movel(n, v, "WallFurniture") for n, v in DE_PAREDE.items()})
    M.update({n: p.movel(n, v, "FloorFurniture") for n, v in TAPETES.items()})
    M.update({n: p.movel(n, v) for n, v in DECOR.items()})
    M.update({n: p.movel(n, v, "WallFurniture") for n, v in PENDURADOS.items()})
    M.update({n: p.movel(n, v) for n, v in EM_CIMA.items()})
    return M


class Girado:
    """Tudo nas coordenadas da planta com a frente ao sul (W x H), gravado girado k quartos de volta
    (sul -> leste -> norte -> oeste). Um quarto de volta com largura atual L: tile (x, y) -> (y, L-1-x);
    borda N de (x, y) -> borda W de (y, L-1-x); borda W de (x, y) -> borda N de (y, L-x)."""

    def __init__(self, base: Predio, k: int, w: int = W, h: int = H):
        self.p, self.k, self.w0, self.h0 = base, k % 4, w, h
        self._balcoes = set()          # (andar, x, y) com balcão, para a cuba de embutir (K96)

    def __getattr__(self, nome):
        return getattr(self.p, nome)

    def _passos(self):
        larg = self.w0
        for i in range(self.k):
            yield larg
            larg = self.h0 if i % 2 == 0 else self.w0

    def t(self, x, y):
        for L in self._passos():
            x, y = y, L - 1 - x
        return x, y

    def primeiro(self, *quadrados):
        """x do quadrado que vira o PRIMEIRO de um móvel de 2 quadrados depois do giro (o canto noroeste).
        O que vai em cima do móvel tem de ficar nele: o 2º quadrado é compilado depois e cobriria (K96)."""
        return min(quadrados, key=lambda q: self.t(*q))[0]

    def borda(self, x, y, d):
        for L in self._passos():
            x, y, d = (y, L - 1 - x, "W") if d == "N" else (y, L - x, "N")
        return x, y, d

    def sala(self, nivel, c, x, y, w, h):
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                self.p.sala(nivel, c, *self.t(xx, yy), 1, 1)

    def porta(self, nivel, x, y, d, tile, moldura=0):
        self.p.porta(nivel, *self.borda(x, y, d), tile, moldura)

    def janela(self, nivel, x, y, d, tile, cortina=0):
        self.p.janela(nivel, *self.borda(x, y, d), tile, cortina)

    def escada(self, nivel, x, y, tile):
        """Escada da planta: coluna x, tiles y..y+2, subindo para o norte. Girada, sai em N ou W
        conforme a linha dos 3 tiles (a ponta de cima pode trocar de lado; a circulação serve às duas)."""
        pts = [self.t(x, y + i) for i in range(3)]
        xs, ys = {a for a, _b in pts}, {b for _a, b in pts}
        if len(xs) == 1:
            self.p.escada(nivel, xs.pop(), min(ys), "N", tile)
        else:
            self.p.escada(nivel, min(xs), ys.pop(), "W", tile)

    def pintar(self, nivel, x, y, peca, camada="Furniture"):
        self.p.pintar(nivel, *self.t(x, y), peca, camada)

    def laje(self, nivel, x, y, w, h, topo, cap, slope):
        a, b = self.t(x, y)
        c, d = self.t(x + w - 1, y + h - 1)
        self.p.laje(nivel, min(a, c), min(b, d), abs(a - c) + 1, abs(b - d) + 1, topo, cap, slope)

    def telhado(self, nivel, x, y, w, h, cap, slope, topo, profundidade="Three", tipo=None):
        """Duas águas com a cumeeira ao longo de x na planta (oitões a oeste e a leste); girado um
        quarto de volta, a cumeeira passa a correr em y."""
        a, b = self.t(x, y)
        c, d = self.t(x + w - 1, y + h - 1)
        if tipo:                                   # ex.: "Peak30Quad" (quatro águas): não depende do giro
            tampas = ()
        else:
            tipo, tampas = ("PeakWE", ("W", "E")) if self.k % 2 == 0 else ("PeakNS", ("N", "S"))
        self.p.telhado(nivel, min(a, c), min(b, d), abs(a - c) + 1, abs(b - d) + 1, tipo, profundidade,
                       cap, slope, topo, tampas)

    def mob(self, nivel, movel, x, y, orient):
        nome, _camada, orients = self.p.moveis[movel]
        pes = [tuple(map(int, k.split(","))) for k in orients[orient]]
        novo = orient
        for _ in range(self.k):
            novo = GIRO[novo]
        if novo not in orients:
            if nome in SEM_GIRO_SOME:
                return
            novo = SIMETRICO[novo]
        girados = [self.t(x + dx, y + dy) for dx, dy in pes]
        a, b = min(a for a, _b in girados), min(b for _a, b in girados)
        if nome in DE_EMBUTIR and (nivel, a, b) not in self._balcoes:
            baixo = DE_EMBUTIR[nome]
            self.p.mob(nivel, self.p.movel(baixo, JOGO[baixo]), a, b, novo)
            self._balcoes.add((nivel, a, b))
        if _camada == "Furniture" and any(n.startswith("fixtures_counters") for n in orients[novo].values()):
            self._balcoes.update((nivel, *g) for g in girados)
        self.p.mob(nivel, movel, a, b, novo)


FRENTES = {"S": 0, "E": 1, "N": 2, "W": 3}


def montar(andares: int, frente: str = "S") -> Predio:
    k = FRENTES[frente]
    base = Predio(W, H, andares) if k % 2 == 0 else Predio(H, W, andares)
    p = Girado(base, k)
    E = p.entrada
    cor = CORES_FACHADA[(andares // 3) % len(CORES_FACHADA)]
    ext = E("exterior_walls", pecas8(PAREDES, cor))
    branco = E("interior_walls", pecas8(PAREDES, 20))
    azulejo = E("interior_walls", pecas8(PAREDES, 36))        # cerâmica com filete (cozinha, banheiro, área)
    porta = E("doors", {"West": "fixtures_doors_01_000", "North": "fixtures_doors_01_001",
                        "WestOpen": "fixtures_doors_01_002", "NorthOpen": "fixtures_doors_01_003"})
    moldura = E("door_frames", {"West": "fixtures_doors_frames_01_000", "North": "fixtures_doors_frames_01_001"})
    # janelas de correr brasileiras do Kit Brasil (kit_janelas_br.py): alumínio na sala, cozinha e
    # área; veneziana branca de correr no quarto
    JAN = "rsb_janelas_casa_01"
    janela = E("windows", {"West": f"{JAN}_0", "North": f"{JAN}_1"})
    janela_quarto = E("windows", {"West": f"{JAN}_16", "North": f"{JAN}_17"})
    escada = E("stairs", {"West1": "fixtures_stairs_01_000", "West2": "fixtures_stairs_01_001", "West3": "fixtures_stairs_01_002",
                          "North1": "fixtures_stairs_01_008", "North2": "fixtures_stairs_01_009", "North3": "fixtures_stairs_01_010"})
    tacos = E("floors", {"Floor": "floors_interior_tilesandwood_01_040"})
    ceramica = E("floors", {"Floor": f"{PISOS}_003"})          # cerâmica branca 45
    ardosia = E("floors", {"Floor": f"{PISOS}_001"})           # hall e portaria
    cimentado = E("floors", {"Floor": f"{PISOS}_004"})         # lixeira e depósito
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
                  "Curtains": 0, "Shutters": 0, "Stairs": escada, "RoofCap": cap, "RoofSlope": slope, "RoofTop": topo,
                  "GrimeWall": 0}
    M = todos_moveis(p)
    CORES = {"hall": "37 228 228", "lobby": "120 200 220", "livingroom": "233 112 19", "bedroom": "26 26 52",
             "bathroom": "15 66 251", "kitchen": "200 40 40", "laundry": "50 109 111", "storage": "254 236 60"}
    ids = {}

    def comodo(nome, piso, parede, qual=0):
        # cômodos diferentes com o mesmo nome NÃO podem dividir o id: o BuildingEd os juntava numa sala
        # só, sem parede entre eles (depósito + lixeira, porta solta no saguão; K81)
        chave = (nome, piso, parede, qual)
        if chave not in ids:
            ids[chave] = p.comodo(nome, CORES[nome], parede, piso, forro)
        return ids[chave]

    def sala(nivel, nome, x, y, w, h, piso, parede, qual=0):
        p.sala(nivel, comodo(nome, piso, parede, qual), x, y, w, h)

    def m(nivel, nome, x, y, o):
        p.mob(nivel, M[nome], x, y, o)

    for nv in range(andares):
        # ---- circulação (x 0..2): escada alternada entre x = 0 e x = 1, y 1..3
        sala(nv, "lobby" if nv == 0 else "hall", 0, 0, 3, H, ardosia, branco)
        if nv < andares - 1:
            p.escada(nv, nv % 2, 1, escada)
        for y in (2, 6, 9):                                     # janelas do hall da escada (fachada lateral)
            p.janela(nv, 0, y, "W", janela)
        m(nv, "interruptor", 2, 6, "E")
        if nv == 0:
            p.porta(0, 1, H, "N", porta, moldura)               # entrada do prédio, na rua
            # ---- portaria na frente
            sala(0, "lobby", 3, 6, 7, 5, ardosia, branco)     # mesmo cômodo da circulação: saguão aberto
            for x in (4, 6, 8):
                p.janela(0, x, H, "N", janela)
            m(0, "capacho", 1, 10, "N")                         # na porta da rua
            m(0, "mesa_porteiro", 5, 9, "S")
            m(0, "telefone", p.primeiro((5, 9), (6, 9)), 9, "S")
            m(0, "cadeira_escritorio", 5, 8, "N")
            m(0, "sofa", 9, 7, "E")                              # sofá de espera, de frente para a portaria
            m(0, "tapete", 7, 7, "W")
            m(0, "planta", 3, 10, "S")
            m(0, "planta", 9, 10, "S")
            m(0, "planta", 9, 6, "N")
            m(0, "interruptor", 3, 6, "N")
            m(0, "quadro", 3, 7, "W")
            m(0, "relogio", 4, 6, "N")
            # ---- zeladoria (depósito), banheiro de serviço, lixeira
            sala(0, "storage", 3, 0, 4, 6, cimentado, branco)
            p.porta(0, 3, 2, "W", porta, moldura)
            for y in (0, 1):
                m(0, "estante", 6, y, "E")
            m(0, "estante", 4, 0, "N")
            m(0, "interruptor", 3, 4, "W")
            sala(0, "bathroom", 7, 3, 3, 3, ceramica, azulejo)
            p.porta(0, 8, 6, "N", porta, moldura)
            m(0, "vaso", 9, 3, "N")
            m(0, "pia_banheiro", 7, 3, "N")
            m(0, "espelho_peq", 7, 3, "N")
            m(0, "interruptor", 9, 4, "E")
            sala(0, "storage", 7, 0, 3, 3, cimentado, branco, qual=1)   # lixeira: cômodo à parte da zeladoria
            p.porta(0, W, 1, "W", porta, moldura)               # porta de serviço (lixo), na lateral
            m(0, "lixeira", 7, 0, "N")                          # lixeira do prédio: latão e caixas
            m(0, "caixa_velha", 8, 0, "N")
            m(0, "interruptor", 9, 2, "E")
            continue
        # ---- apartamento (x 3..9): sala na frente
        sala(nv, "livingroom", 3, 6, 7, 5, tacos, branco)
        p.porta(nv, 3, 8, "W", porta, moldura)                  # porta do apartamento, no hall
        for x in (4, 6, 8):
            p.janela(nv, x, H, "N", janela)
        p.janela(nv, W, 8, "W", janela)
        # estar: sofá de costas para o quarto, tapete livre na frente, TV no rack junto da janela;
        # poltrona de lado; nada colado na frente de móvel que se usa (K90)
        m(nv, "capacho", 2, 8, "W")                              # na porta do apartamento, no hall
        m(nv, "sofa", 6, 6, "N")
        m(nv, "tapete", 6, 7, "N")
        m(nv, "rack", 7, 10, "S")
        m(nv, "tv_rack", 7, 10, "S")
        m(nv, "poltrona", 9, 8, "E")
        m(nv, "criado_mudo", 9, 7, "E")                          # mesinha de canto com abajur
        m(nv, "abajur", 9, 7, "E")
        m(nv, "planta", 9, 10, "S")
        m(nv, "estante", 3, 6, "N")
        # jantar perto da cozinha não dá (porta): mesa na janela da frente, a oeste
        m(nv, "mesa_jantar", 4, 10, "W")          # W = deitada em x (4..5)
        m(nv, "cadeira", 4, 9, "N")
        m(nv, "cadeira", 5, 9, "N")
        m(nv, "interruptor", 3, 7, "W")
        m(nv, "quadro", 3, 9, "W")
        m(nv, "relogio", 7, 6, "N")
        # corredorzinho (x 5, y 3..5)
        sala(nv, "hall", 5, 3, 1, 3, tacos, branco)
        p.porta(nv, 5, 6, "N", porta, moldura)
        # quarto (x 3..6, y 0..2): cama de casal, guarda-roupa, cômoda
        sala(nv, "bedroom", 3, 0, 4, 3, tacos, branco)
        p.porta(nv, 5, 3, "N", porta, moldura)
        for x in (4, 5):                                        # janela larga do quarto (fundo)
            p.janela(nv, x, 0, "N", janela_quarto)
        m(nv, "cama_casal", 3, 0, "N")
        m(nv, "tapete_cama", 3, 2, "N")
        m(nv, "criado_mudo", 5, 0, "N")
        m(nv, "abajur", 5, 0, "N")
        m(nv, "guarda_roupa", 6, 0, "E")                         # porta para o oeste, livre em (5, 1)
        m(nv, "comoda", 6, 2, "E")
        m(nv, "quadro", 3, 1, "W")
        m(nv, "interruptor", 3, 2, "W")
        # banheiro (x 3..4, y 3..5): box com chuveiro, vaso, pia
        sala(nv, "bathroom", 3, 3, 2, 3, ceramica, azulejo)
        p.porta(nv, 5, 4, "W", porta, moldura)
        m(nv, "box_chuveiro", 3, 3, "N")
        m(nv, "pia_banheiro", 4, 3, "N")
        m(nv, "espelho_peq", 4, 3, "N")
        m(nv, "vaso", 3, 5, "S")
        m(nv, "tapete_banho", 3, 4, "N")
        m(nv, "interruptor", 3, 4, "W")
        # cozinha (x 6..9, y 3..5)
        sala(nv, "kitchen", 6, 3, 4, 3, ceramica, azulejo)
        p.porta(nv, 8, 6, "N", porta, moldura)
        p.janela(nv, W, 4, "W", janela)
        # geladeira, pia (embaixo da janela) e fogão encostados na parede leste; bancadas a oeste;
        # o meio (x 7..8) fica livre para usar tudo e passar da sala para a área (K81, K90)
        m(nv, "geladeira", 9, 3, "E")
        m(nv, "pia_cozinha", 9, 4, "E")
        m(nv, "armario_alto", 9, 4, "E")
        m(nv, "fogao", 9, 5, "E")
        m(nv, "bancada", 6, 3, "W")
        m(nv, "cafeteira", 6, 3, "W")
        m(nv, "bancada", 6, 4, "W")
        m(nv, "armario_alto", 6, 4, "W")
        m(nv, "lixeira", 6, 5, "W")
        m(nv, "interruptor", 7, 5, "S")
        # área de serviço (x 7..9, y 0..2): máquina de lavar e tanque
        sala(nv, "laundry", 7, 0, 3, 3, ceramica, azulejo)
        p.porta(nv, 8, 3, "N", porta, moldura)
        p.janela(nv, W, 1, "W", janela)
        p.janela(nv, 8, 0, "N", janela)                          # basculante da área, no fundo
        m(nv, "maquina_lavar", 9, 0, "N")
        m(nv, "tanque", 8, 0, "N")
        m(nv, "estante", 7, 0, "N")
        m(nv, "interruptor", 7, 1, "W")
    p.laje(andares - 1, 0, 0, W, H, topo, cap, slope)
    # caixa d'água azul de 1000 L na laje, em cima da escada (como nos prédios daqui); modelo 3D no kit_3d.py
    p.pintar(andares, 1, 2, "rsb_objetos_laje_01_0")
    return base


def main() -> int:
    pasta = Path(sys.argv[1])
    andares = [int(a) for a in sys.argv[2:]] or [5, 8, 11, 14]
    pasta.mkdir(parents=True, exist_ok=True)
    for a in andares:
        for f in FRENTES:
            (pasta / f"predio_br_{a}_{f}.tbx").write_text(montar(a, f).texto(), encoding="utf-8")
    print(f"{len(andares) * 4} plantas em {pasta}: andares {andares}, frentes {list(FRENTES)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
