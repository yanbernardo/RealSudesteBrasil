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
                           Girado, pecas8)
from tbx_mao import Predio  # noqa: E402

W, H = 8, 9
ANDARES = [4, 6, 8, 10]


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
            # ---- portaria na frente (mesmo cômodo da circulação: saguão aberto)
            sala(0, "lobby", 3, 5, 5, 4, ardosia, branco)
            for x in (4, 6):
                p.janela(0, x, H, "N", janela)
            m(0, "mesa_porteiro", 5, 7, "S")
            m(0, "cadeira_escritorio", 5, 6, "N")
            m(0, "planta", 3, 8, "S")
            m(0, "planta", 7, 8, "S")
            m(0, "quadro", 3, 6, "W")
            m(0, "interruptor", 4, 5, "N")
            # ---- depósito do zelador (x 3..5, y 0..4)
            sala(0, "storage", 3, 0, 3, 5, cimentado, branco)
            p.porta(0, 3, 2, "W", porta, moldura)
            m(0, "estante", 4, 0, "N")
            m(0, "estante", 5, 0, "N")
            m(0, "estante", 5, 1, "E")
            m(0, "interruptor", 3, 3, "W")
            # ---- banheiro de serviço (x 6..7, y 2..4), porta para a portaria
            sala(0, "bathroom", 6, 2, 2, 3, ceramica, azulejo)
            p.porta(0, 6, 5, "N", porta, moldura)
            m(0, "pia_banheiro", 6, 2, "N")
            m(0, "vaso", 7, 2, "N")
            m(0, "interruptor", 7, 4, "E")
            # ---- lixeira (x 6..7, y 0..1), porta de serviço na lateral
            sala(0, "storage", 6, 0, 2, 2, cimentado, branco, qual=1)
            p.porta(0, W, 1, "W", porta, moldura)
            m(0, "lixeira", 6, 0, "N")
            m(0, "lixeira", 7, 0, "N")
            m(0, "interruptor", 7, 1, "S")
            continue
        # ---- apartamento (x 3..7): sala na frente (y 5..8)
        sala(nv, "livingroom", 3, 5, 5, 4, tacos, branco)
        p.porta(nv, 3, 6, "W", porta, moldura)                  # porta do apartamento, no hall
        for x in (4, 6):
            p.janela(nv, x, H, "N", janela)
        p.janela(nv, W, 7, "W", janela)
        m(nv, "sofa", 6, 5, "N")                                 # encostado na parede da cozinha
        m(nv, "mesa_centro", 6, 6, "N")
        m(nv, "tv", 7, 8, "S")
        m(nv, "interruptor", 3, 7, "W")
        m(nv, "mesa_jantar", 3, 8, "W")                          # W = deitada em x (3..4)
        m(nv, "cadeira", 3, 7, "N")
        m(nv, "cadeira", 4, 7, "N")
        m(nv, "quadro", 3, 5, "W")
        # corredorzinho (x 5, y 3..4)
        sala(nv, "hall", 5, 3, 1, 2, tacos, branco, qual=1)
        p.porta(nv, 5, 5, "N", porta, moldura)
        # banheiro (x 3..4, y 3..4): box, pia, vaso
        sala(nv, "bathroom", 3, 3, 2, 2, ceramica, azulejo)
        p.porta(nv, 5, 4, "W", porta, moldura)
        m(nv, "box_chuveiro", 3, 3, "N")
        m(nv, "pia_banheiro", 4, 3, "N")
        m(nv, "vaso", 3, 4, "W")
        m(nv, "interruptor", 4, 4, "S")
        # cozinha (x 6..7, y 3..4): fogão, pia e geladeira encostados
        sala(nv, "kitchen", 6, 3, 2, 2, ceramica, azulejo)
        p.porta(nv, 6, 4, "W", porta, moldura)
        p.janela(nv, W, 3, "W", janela)
        m(nv, "fogao", 6, 3, "N")
        m(nv, "pia_cozinha", 7, 3, "N")
        m(nv, "armario_alto", 7, 3, "N")
        m(nv, "geladeira", 7, 4, "E")
        m(nv, "interruptor", 6, 4, "S")
        # quarto de casal (x 3..7, y 0..2)
        sala(nv, "bedroom", 3, 0, 5, 3, tacos, branco)
        p.porta(nv, 5, 3, "N", porta, moldura)
        for x in (4, 6):
            p.janela(nv, x, 0, "N", janela_quarto)
        p.janela(nv, W, 1, "W", janela_quarto)
        m(nv, "cama_casal", 3, 0, "N")
        m(nv, "comoda", 5, 0, "N")
        m(nv, "guarda_roupa", 6, 0, "N")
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
