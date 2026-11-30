"""U41: entrada de carro do estacionamento das cópias até a pista (depois de compilar).

A delegacia copiada (9_54 com entorno) traz o estacionamento, mas entre ele e o
asfalto da rua ficam a folga do lote (grama), a calçada de concreto, a grama do
meio-fio, postes, plantas e a linha branca da borda da pista. O usuário (29/11/2026):
"a saída do estacionamento deveria ser virada para a rua e não para a calçada".

Para cada saída gravada pelo `cidade.py` (`saidasEstacionamento` no config: lado da
rua, canto do lote, linhas da rampa e largura do prédio), em cada linha da rampa:
anda do fim do estacionamento para fora até o primeiro tile de pista e troca tudo no
caminho por asfalto da própria pista; no tile da pista tira a linha da borda e a grade.
O KnoxMap pode empurrar o prédio uns tiles (`footprint._clear_of`): a borda do
estacionamento é procurada perto de onde devia estar.

Chamado pelo `knoxmap_pipeline.py` depois de compilar (e do calçadão).
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lots as _lots  # noqa: E402
from calcadao import e_asfalto  # noqa: E402

PASSO = {"E": (1, 0), "W": (-1, 0), "S": (0, 1), "N": (0, -1)}
ALCANCE = 16          # tiles: do estacionamento até a pista, no máximo
PROCURA = 5           # tiles: quanto o KnoxMap pode ter empurrado o prédio
TIRAR_DA_PISTA = ("street_trafficlines_01_0", "street_trafficlines_01_1", "street_trafficlines_01_2",
                  "street_trafficlines_01_3", "street_decoration_01_13")


def _estacionamento(pilha) -> bool:
    """Asfalto/concreto do estacionamento da cópia: peça de rua por cima do chão."""
    return bool(pilha) and not e_asfalto(pilha) and any(n.startswith("blends_street_01_") for n in pilha[1:])


def linhas_da_rampa(s: dict, pilha) -> list[tuple[int, int]] | None:
    """Tiles da borda do estacionamento (um por linha da rampa), já com o empurrão do
    KnoxMap, ou None se o estacionamento não foi achado. `pilha(x, y)` -> nomes."""
    dx, dy = PASSO[s["lado"]]
    x0, y0, fundo = s["x0"], s["y0"], s["fundo"]
    if s["lado"] in ("E", "W"):
        borda = x0 + fundo - 1 if s["lado"] == "E" else x0
        linhas = [(borda, y0 + i) for i in range(s["rampa"][0], s["rampa"][1] + 1)]
    else:
        borda = y0 + fundo - 1 if s["lado"] == "S" else y0
        linhas = [(x0 + i, borda) for i in range(s["rampa"][0], s["rampa"][1] + 1)]
    mx, my = linhas[len(linhas) // 2]
    for k in range(PROCURA, -PROCURA - 1, -1):
        if _estacionamento(pilha(mx + dx * k, my + dy * k)):
            return [(bx + dx * k, by + dy * k) for bx, by in linhas]
    return None


def abrir(lots: Path, saidas: list[dict]) -> dict:
    celulas: dict = {}

    def cel(x, y):
        c = (x // _lots.CELL, y // _lots.CELL)
        if c not in celulas:
            celulas[c] = _lots.Celula(lots, *c) if (lots / f"{c[0]}_{c[1]}.lotheader").exists() else None
        return celulas[c]

    def pilha(x, y):
        c = cel(x, y)
        return c.nomes_em(x, y) if c else []

    rel = []
    for s in saidas:
        dx, dy = PASSO[s["lado"]]
        x0, y0 = s["x0"], s["y0"]
        # fim do estacionamento; o prédio pode ter sido empurrado (a borda é procurada)
        linhas = linhas_da_rampa(s, pilha)
        if linhas is None:
            rel.append({"lote": [x0, y0], "erro": "estacionamento não achado"})
            continue
        trocados, linhas_ok = 0, 0
        for bx, by in linhas:
            caminho, pista = [], None
            for k in range(1, ALCANCE + 1):
                x, y = bx + dx * k, by + dy * k
                p = pilha(x, y)
                if e_asfalto(p):
                    pista = (x, y, p)
                    break
                caminho.append((x, y))
            if pista is None:
                continue
            px, py, pp = pista
            for x, y in caminho:
                if cel(x, y).trocar(x, y, [pp[0]]):
                    trocados += 1
            # na borda da pista: sem a linha da borda, a grade e a franja de grama (blends_natural)
            limpa = [pp[0]] + [n for n in pp[1:] if n not in TIRAR_DA_PISTA and not n.startswith("blends_natural")]
            if limpa != pp:
                cel(px, py).trocar(px, py, limpa)
            linhas_ok += 1
        rel.append({"lote": [x0, y0], "lado": s["lado"], "borda": list(linhas[0]),
                    "linhas_ligadas": f"{linhas_ok} de {len(linhas)}", "tiles_trocados": trocados})
    for c in celulas.values():
        if c is not None:
            c.gravar()
    return {"saidas": rel}
