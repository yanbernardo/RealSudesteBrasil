"""Plataformas dos marcos (Etapa 2.4), carimbadas no mapa compilado.

Para cada marco do config (`"marcos"`, vindo do kit da cidade pelo `cidade.py`):
- tipo "mirante" (ex.: Cristo Redentor no Corcovado): piso de pedra clara em
  (2 * meio_lado + 1)² tiles, quadrado do pedestal no centro (calçamento cinza,
  onde a estátua entra depois, T5c), grade de metal em volta com uma abertura de
  `largura_entrada` tiles no lado `entrada` (por onde chega a estrada), postes nos
  quatro cantos e um anel de 2 tiles sem árvore em volta.

Só peças do jogo original (escolhidas pela folha `saida/marcos/folha_*.png`). As
grades do jogo ficam na borda oeste (W) ou norte (N) de um tile: a borda leste da
plataforma é a borda oeste do tile seguinte, e assim por diante.

Uso pelo pipeline: `aplicar(<pasta lots>, cfg["marcos"])`, depois de compilar.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lots as _lots  # noqa: E402

PISO = "floors_exterior_tilesandstone_01_5"        # lajota de pedra clara
PISO_PEDESTAL = "floors_exterior_tilesandstone_01_7"  # calçamento cinza (base da estátua)
GRADE_W = "fixtures_railings_01_36"                # grade de metal na borda oeste
GRADE_N = "fixtures_railings_01_37"                # grade de metal na borda norte
GRADE_NW = "fixtures_railings_01_38"               # canto (oeste + norte)
POSTE_GRADE = "fixtures_railings_01_39"            # poste da quina sudeste
POSTE_LUZ = "lighting_outdoor_01_3"                # poste de luz clássico
ANEL_SEM_ARVORE = 2


class Mapa:
    """Acesso a quadrados do mundo, abrindo as células compiladas sob demanda."""

    def __init__(self, lots: Path):
        self.lots = lots
        self.cel = {}

    def _c(self, x, y):
        k = (x // _lots.CELL, y // _lots.CELL)
        if k not in self.cel:
            if not (self.lots / f"{k[0]}_{k[1]}.lotheader").exists():
                self.cel[k] = None
            else:
                self.cel[k] = _lots.Celula(self.lots, *k)
        return self.cel[k]

    def pilha(self, x, y):
        c = self._c(x, y)
        return c.nomes_em(x, y) if c else []

    def por(self, x, y, nomes):
        c = self._c(x, y)
        return bool(c and c.trocar(x, y, nomes))

    def gravar(self):
        for c in self.cel.values():
            if c:
                c.gravar()


def _e_rua(pilha):
    return any(n.startswith(("blends_street", "street_", "floors_exterior_street")) for n in pilha)


def _so_chao(pilha):
    """O chão de baixo, sem árvore nem mato por cima (rua fica como está)."""
    if not pilha or _e_rua(pilha):
        return pilha
    return pilha[:1]


def caixa(m):
    cx, cy = m["centro_tiles"]
    r = int(m.get("meio_lado", 7))
    return cx - r, cy - r, cx + r, cy + r


def abertura(m):
    """Tiles da borda sem grade (a entrada), como conjunto de (x, y) do lado de dentro."""
    x0, y0, x1, y1 = caixa(m)
    cx, cy = m["centro_tiles"]
    w = int(m.get("largura_entrada", 4))
    meio = range(-(w // 2) + 1, w - w // 2 + 1) if w % 2 == 0 else range(-(w // 2), w // 2 + 1)
    lado = m.get("entrada", "W")
    if lado == "W":
        return {(x0, cy + d) for d in meio}
    if lado == "E":
        return {(x1, cy + d) for d in meio}
    if lado == "N":
        return {(cx + d, y0) for d in meio}
    return {(cx + d, y1) for d in meio}


def mirante(M: Mapa, m: dict) -> dict:
    x0, y0, x1, y1 = caixa(m)
    cx, cy = m["centro_tiles"]
    rp = int(m.get("meio_pedestal", 1))
    aberto = abertura(m)
    lado = m.get("entrada", "W")
    n = {"piso": 0, "grade": 0, "postes": 0, "sem_arvore": 0, "fora_do_mapa": 0}
    # anel sem árvore em volta
    for x in range(x0 - ANEL_SEM_ARVORE, x1 + ANEL_SEM_ARVORE + 1):
        for y in range(y0 - ANEL_SEM_ARVORE, y1 + ANEL_SEM_ARVORE + 1):
            if x0 <= x <= x1 and y0 <= y <= y1:
                continue
            p = M.pilha(x, y)
            q = _so_chao(p)
            if q != p:
                M.por(x, y, q)
                n["sem_arvore"] += 1
    cantos = {(x0 + 1, y0 + 1), (x1 - 1, y0 + 1), (x0 + 1, y1 - 1), (x1 - 1, y1 - 1)}
    for x in range(x0, x1 + 1):
        for y in range(y0, y1 + 1):
            pil = [PISO_PEDESTAL if abs(x - cx) <= rp and abs(y - cy) <= rp else PISO]
            w = x == x0 and not (lado == "W" and (x, y) in aberto)
            nn = y == y0 and not (lado == "N" and (x, y) in aberto)
            if w and nn:
                pil.append(GRADE_NW)
            elif w:
                pil.append(GRADE_W)
            elif nn:
                pil.append(GRADE_N)
            n["grade"] += int(w) + int(nn)
            if (x, y) in cantos:
                pil.append(POSTE_LUZ)
                n["postes"] += 1
            if M.por(x, y, pil):
                n["piso"] += 1
            else:
                n["fora_do_mapa"] += 1
    # bordas leste e sul: grade na borda oeste/norte do tile de fora
    for y in range(y0, y1 + 1):
        if not (lado == "E" and (x1, y) in aberto):
            M.por(x1 + 1, y, _so_chao(M.pilha(x1 + 1, y)) + [GRADE_W])
            n["grade"] += 1
    for x in range(x0, x1 + 1):
        if not (lado == "S" and (x, y1) in aberto):
            M.por(x, y1 + 1, _so_chao(M.pilha(x, y1 + 1)) + [GRADE_N])
            n["grade"] += 1
    M.por(x1 + 1, y1 + 1, _so_chao(M.pilha(x1 + 1, y1 + 1)) + [POSTE_GRADE])
    return n


def aplicar(lots: Path, marcos: list[dict]) -> dict:
    M = Mapa(Path(lots))
    res = {}
    for m in marcos:
        if m.get("tipo") == "mirante":
            res[m["nome"]] = mirante(M, m)
    M.gravar()
    return res


def conferir(lots: Path, marcos: list[dict]) -> list[str]:
    """Problemas achados (lista vazia = certo): piso, pedestal, grade e entrada livre."""
    M = Mapa(Path(lots))
    ruins = []
    for m in marcos:
        if m.get("tipo") != "mirante":
            continue
        x0, y0, x1, y1 = caixa(m)
        cx, cy = m["centro_tiles"]
        if PISO_PEDESTAL not in M.pilha(cx, cy):
            ruins.append(f"{m['nome']}: sem o piso do pedestal no centro ({cx}, {cy})")
        sem_piso = sum(1 for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)
                       if not {PISO, PISO_PEDESTAL} & set(M.pilha(x, y)))
        if sem_piso:
            ruins.append(f"{m['nome']}: {sem_piso} tiles da plataforma sem piso")
        if any(n.startswith(("walls_", "e_", "vegetation_")) for x in range(x0, x1 + 1)
               for y in range(y0, y1 + 1) for n in M.pilha(x, y)):
            ruins.append(f"{m['nome']}: parede ou árvore em cima da plataforma")
        # a entrada precisa dar numa rua logo do lado de fora
        ab = abertura(m)
        lado = m.get("entrada", "W")
        dx, dy = {"W": (-1, 0), "E": (1, 0), "N": (0, -1), "S": (0, 1)}[lado]
        fora = [(x + dx * k, y + dy * k) for x, y in ab for k in (1, 2, 3)]
        if not any(_e_rua(M.pilha(x, y)) for x, y in fora):
            ruins.append(f"{m['nome']}: nenhuma rua chegando na entrada ({lado})")
    return ruins


if __name__ == "__main__":
    import json
    cfg = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
    print(conferir(Path(sys.argv[1]), cfg.get("marcos", [])))
