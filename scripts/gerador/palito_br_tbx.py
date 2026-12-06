"""Prédio "palito" brasileiro, 8 x 9, desenhado à mão para o BuildingEd (U4/U37, 06/12/2026).

Os lotes estreitos da orla (Copacabana, Ipanema, Leblon) recebiam o prédio estreito do KnoxMap
(8 x 9, 9 x 8), que muitas vezes saía sem quarto nem cama. No lugar dele sai este: o "palito" de
Copacabana, prédio alto e estreito com um apartamento de quarto e sala por andar. Só móveis do
jogo base (D-16) e peças do Kit Brasil que já existem.

Planta (frente para o SUL, 8 x 9 tiles; x de oeste para leste, y de norte para sul):
- x 0..2: circulação do térreo ao último andar, com a escada alternando entre as colunas x = 0 e
  x = 1 (como no predio_br_tbx.py: a coluna x = 2 liga as duas pontas);
- térreo: portaria na frente (mesa do porteiro), depósito do zelador e banheiro de serviço no
  fundo, lixeira com porta de serviço na lateral;
- andares: apartamento de 5 x 9 (x 3..7): sala na frente (sofá, TV, mesa de jantar), corredorzinho,
  banheiro com box e chuveiro, cozinha estreita (fogão, pia e geladeira encostados), quarto de
  casal no fundo;
- laje plana com a caixa d'água em cima da escada.

A cópia não gira no KnoxMap (K35): 4 versões (rua ao S, E, N, W), giradas pelo `Girado`.

Uso: python -I -X utf8 palito_br_tbx.py <pasta de saída> [andares ...]
Grava palito_br_<andares>_<frente>.tbx.
"""
from __future__ import annotations

import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
from predio_br_tbx import (CORES_FACHADA, DE_PAREDE, FRENTES, JOGO, PAREDES, PISOS,  # noqa: E402
                           SEM_GIRO_SOME, Girado, pecas8)
from tbx_mao import Predio  # noqa: E402

W, H = 8, 9
ANDARES = [4, 6, 8, 10]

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
    "rack": {"W": {"0,0": "furniture_tables_low_01_012"}, "N": {"0,0": "furniture_tables_low_01_013"},
             "E": {"0,0": "furniture_tables_low_01_014"}, "S": {"0,0": "furniture_tables_low_01_015"}},
    "caixa": {"N": {"0,0": "trashcontainers_01_024"}, "W": {"0,0": "trashcontainers_01_025"}},
    "caixa_velha": {"N": {"0,0": "trashcontainers_01_026"}, "W": {"0,0": "trashcontainers_01_027"}},
    "cesto_roupa": {"S": {"0,0": "appliances_laundry_01_024"}, "E": {"0,0": "appliances_laundry_01_025"},
                    "N": {"0,0": "appliances_laundry_01_024"}, "W": {"0,0": "appliances_laundry_01_025"}},
}
SEM_GIRO_SOME.update({"relogio", "espelho_peq"})   # só existem para parede oeste/norte
EM_CIMA = {   # em cima de outro móvel no mesmo quadrado (como o micro-ondas do catálogo)
    "tv_rack": {"W": {"0,0": "appliances_television_01_004"}, "N": {"0,0": "appliances_television_01_005"},
                "E": {"0,0": "appliances_television_01_006"}, "S": {"0,0": "appliances_television_01_007"}},
    "abajur": {"W": {"0,0": "lighting_indoor_02_016"}, "N": {"0,0": "lighting_indoor_02_017"},
               "E": {"0,0": "lighting_indoor_02_018"}, "S": {"0,0": "lighting_indoor_02_019"}},
    "cafeteira": {"N": {"0,0": "appliances_cooking_01_056"}, "W": {"0,0": "appliances_cooking_01_057"},
                  "E": {"0,0": "appliances_cooking_01_058"}, "S": {"0,0": "appliances_cooking_01_059"}},
    "telefone": {"W": {"0,0": "location_business_office_generic_02_000"}, "N": {"0,0": "location_business_office_generic_02_001"},
                 "E": {"0,0": "location_business_office_generic_02_002"}, "S": {"0,0": "location_business_office_generic_02_003"}},
    "relogio": {"W": {"0,0": "walls_decoration_01_104"}, "N": {"0,0": "walls_decoration_01_105"}},
    "espelho_peq": {"N": {"0,0": "walls_decoration_01_010"}, "W": {"0,0": "walls_decoration_01_011"}},
}


def montar(andares: int, frente: str = "S") -> Predio:
    k = FRENTES[frente]
    base = Predio(W, H, andares) if k % 2 == 0 else Predio(H, W, andares)
    p = Girado(base, k, W, H)
    E = p.entrada
    # cor diferente do predio_br de mesma altura, para a rua não repetir
    cor = CORES_FACHADA[(andares // 2 + 1) % len(CORES_FACHADA)]
    ext = E("exterior_walls", pecas8(PAREDES, cor))
    branco = E("interior_walls", pecas8(PAREDES, 20))
    azulejo = E("interior_walls", pecas8(PAREDES, 36))
    porta = E("doors", {"West": "fixtures_doors_01_000", "North": "fixtures_doors_01_001",
                        "WestOpen": "fixtures_doors_01_002", "NorthOpen": "fixtures_doors_01_003"})
    moldura = E("door_frames", {"West": "fixtures_doors_frames_01_000", "North": "fixtures_doors_frames_01_001"})
    JAN = "rsb_janelas_casa_01"
    janela = E("windows", {"West": f"{JAN}_0", "North": f"{JAN}_1"})
    janela_quarto = E("windows", {"West": f"{JAN}_16", "North": f"{JAN}_17"})
    escada = E("stairs", {"West1": "fixtures_stairs_01_000", "West2": "fixtures_stairs_01_001", "West3": "fixtures_stairs_01_002",
                          "North1": "fixtures_stairs_01_008", "North2": "fixtures_stairs_01_009", "North3": "fixtures_stairs_01_010"})
    tacos = E("floors", {"Floor": "floors_interior_tilesandwood_01_040"})
    ceramica = E("floors", {"Floor": f"{PISOS}_003"})
    ardosia = E("floors", {"Floor": f"{PISOS}_001"})
    cimentado = E("floors", {"Floor": f"{PISOS}_004"})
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
    M = {n: p.movel(n, v) for n, v in JOGO.items()}
    M.update({n: p.movel(n, v, "WallFurniture") for n, v in DE_PAREDE.items()})
    M.update({n: p.movel(n, v, "FloorFurniture") for n, v in TAPETES.items()})
    M.update({n: p.movel(n, v) for n, v in DECOR.items()})
    M.update({n: p.movel(n, v, "WallFurniture") for n, v in EM_CIMA.items()})
    CORES = {"hall": "37 228 228", "lobby": "120 200 220", "livingroom": "233 112 19", "bedroom": "26 26 52",
             "bathroom": "15 66 251", "kitchen": "200 40 40", "storage": "254 236 60"}
    ids = {}

    def comodo(nome, piso, parede, qual=0):
        chave = (nome, piso, parede, qual)       # cômodo com id próprio (K81)
        if chave not in ids:
            ids[chave] = p.comodo(nome, CORES[nome], parede, piso, forro)
        return ids[chave]

    def sala(nivel, nome, x, y, w, h, piso, parede, qual=0):
        p.sala(nivel, comodo(nome, piso, parede, qual), x, y, w, h)

    def m(nivel, nome, x, y, o):
        p.mob(nivel, M[nome], x, y, o)

    for nv in range(andares):
        # ---- circulação (x 0..2), escada alternada entre x = 0 e x = 1, y 1..3
        sala(nv, "lobby" if nv == 0 else "hall", 0, 0, 3, H, ardosia, branco)
        if nv < andares - 1:
            p.escada(nv, nv % 2, 1, escada)
        for y in (2, 6):
            p.janela(nv, 0, y, "W", janela)
        m(nv, "interruptor", 2, 4, "E")
        if nv == 0:
            p.porta(0, 1, H, "N", porta, moldura)                # entrada do prédio, na rua
            m(0, "capacho", 0, 8, "N")                           # capacho na entrada, por dentro
            # ---- portaria na frente (mesmo cômodo da circulação: saguão aberto)
            sala(0, "lobby", 3, 5, 5, 4, ardosia, branco)
            for x in (4, 6):
                p.janela(0, x, H, "N", janela)
            m(0, "mesa_porteiro", 4, 7, "S")                      # balcão de frente para a entrada
            m(0, "cadeira_escritorio", 4, 6, "N")
            m(0, "telefone", 5, 7, "S")                           # interfone/telefone em cima do balcão
            m(0, "sofa", 7, 6, "E")                               # sofá de espera, encostado na parede leste
            m(0, "planta", 3, 8, "S")
            m(0, "planta", 7, 8, "S")
            m(0, "relogio", 3, 5, "N")
            m(0, "interruptor", 5, 5, "N")
            # ---- depósito do zelador (x 3..5, y 0..4 e x 6..7, y 0..1), com a entrada de serviço
            sala(0, "storage", 3, 0, 3, 5, cimentado, branco)
            sala(0, "storage", 6, 0, 2, 2, cimentado, branco)
            p.porta(0, 3, 2, "W", porta, moldura)
            p.porta(0, W, 1, "W", porta, moldura)                 # entrada de serviço, na lateral
            m(0, "estante", 4, 0, "N")
            m(0, "estante", 5, 0, "N")
            m(0, "estante", 6, 0, "N")
            m(0, "caixa", 3, 0, "N")
            m(0, "caixa_velha", 5, 4, "N")
            m(0, "interruptor", 3, 3, "W")
            # ---- banheiro de serviço (x 6..7, y 2..4), porta para a portaria
            sala(0, "bathroom", 6, 2, 2, 3, ceramica, azulejo)
            p.porta(0, 6, 5, "N", porta, moldura)
            m(0, "pia_banheiro", 6, 2, "N")
            m(0, "espelho_peq", 6, 2, "N")
            m(0, "vaso", 7, 2, "N")
            m(0, "interruptor", 7, 4, "E")
            continue
        # ---- apartamento (x 3..7): quarto no fundo, banheiro e cozinha no meio, sala na frente
        # sala (x 3..7, y 6..8)
        sala(nv, "livingroom", 3, 6, 5, 3, tacos, branco)
        p.porta(nv, 3, 7, "W", porta, moldura)                  # porta do apartamento, no hall
        m(nv, "capacho", 2, 7, "W")                              # capacho na frente da porta, no hall
        for x in (4, 6):
            p.janela(nv, x, H, "N", janela)
        p.janela(nv, W, 7, "W", janela)
        m(nv, "sofa", 6, 6, "N")                                 # sofá encostado na parede da cozinha
        m(nv, "quadro", 6, 6, "N")                               # quadro em cima do sofá
        m(nv, "tapete", 6, 7, "N")                               # tapete na frente do sofá
        m(nv, "mesa_centro", 6, 7, "N")
        m(nv, "rack", 7, 8, "S")                                 # rack com a TV virada para o sofá
        m(nv, "tv_rack", 7, 8, "S")
        m(nv, "planta", 6, 8, "S")
        m(nv, "mesinha", 4, 8, "N")                              # mesa de 2 lugares na janela da frente
        m(nv, "cadeira", 3, 8, "W")
        m(nv, "cadeira", 5, 8, "E")
        m(nv, "relogio", 4, 6, "N")
        m(nv, "planta", 3, 6, "N")
        m(nv, "interruptor", 3, 6, "W")
        # corredorzinho (x 5, y 3..5): sala -> quarto, banheiro e cozinha
        sala(nv, "hall", 5, 3, 1, 3, tacos, branco, qual=1)
        p.porta(nv, 5, 6, "N", porta, moldura)
        # banheiro (x 3..4, y 3..5)
        sala(nv, "bathroom", 3, 3, 2, 3, ceramica, azulejo)
        p.porta(nv, 5, 4, "W", porta, moldura)
        m(nv, "box_chuveiro", 3, 3, "N")
        m(nv, "pia_banheiro", 4, 3, "N")
        m(nv, "espelho_peq", 4, 3, "N")
        m(nv, "vaso", 3, 5, "W")
        m(nv, "tapete_banho", 3, 4, "N")                         # tapete na saída do box
        m(nv, "interruptor", 3, 4, "W")
        # cozinha (x 6..7, y 3..5): fogão, pia e bancada em linha, geladeira, lixeira
        sala(nv, "kitchen", 6, 3, 2, 3, ceramica, azulejo)
        p.porta(nv, 6, 4, "W", porta, moldura)
        p.janela(nv, W, 4, "W", janela)
        m(nv, "fogao", 6, 3, "N")
        m(nv, "pia_cozinha", 7, 3, "N")
        m(nv, "armario_alto", 7, 3, "N")
        m(nv, "bancada", 7, 4, "E")
        m(nv, "cafeteira", 7, 4, "E")
        m(nv, "geladeira", 7, 5, "E")
        m(nv, "lixeira", 6, 5, "S")
        m(nv, "interruptor", 6, 5, "S")
        # quarto de casal (x 3..7, y 0..2)
        sala(nv, "bedroom", 3, 0, 5, 3, tacos, branco)
        p.porta(nv, 5, 3, "N", porta, moldura)
        p.janela(nv, 4, 0, "N", janela_quarto)
        p.janela(nv, W, 1, "W", janela_quarto)
        m(nv, "cama_casal", 3, 0, "N")
        m(nv, "criado_mudo", 5, 0, "N")                          # criado-mudo com abajur, ao lado da cama
        m(nv, "abajur", 5, 0, "N")
        m(nv, "tapete_cama", 3, 2, "N")                          # tapete no pé da cama
        m(nv, "guarda_roupa", 6, 0, "N")
        m(nv, "comoda", 7, 2, "E")
        m(nv, "quadro", 3, 1, "W")
        m(nv, "interruptor", 4, 2, "S")
    p.laje(andares - 1, 0, 0, W, H, topo, cap, slope)
    p.pintar(andares, 1, 2, "rsb_objetos_laje_01_0")            # caixa d'água em cima da escada
    return base


def main() -> int:
    pasta = Path(sys.argv[1])
    andares = [int(a) for a in sys.argv[2:]] or ANDARES
    pasta.mkdir(parents=True, exist_ok=True)
    for a in andares:
        for f in FRENTES:
            (pasta / f"palito_br_{a}_{f}.tbx").write_text(montar(a, f).texto(), encoding="utf-8")
    print(f"{len(andares) * 4} palitos em {pasta}: andares {andares}, frentes {list(FRENTES)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
