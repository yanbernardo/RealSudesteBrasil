"""Morros só visuais (D-28; decisão do usuário em 04/12/2026 para o Pão de Açúcar): bonitos vistos
de baixo e sem o jogador conseguir subir. Carimbado no mapa compilado, depois dos marcos.

O relevo do Viewpoint (relevo.py, D-26) já dá a forma do morro. Aqui, para cada morro do config
(`"morrosVisuais"`, vindo do kit da cidade, `"morros_visuais"`):
1. Rocha: onde a encosta no jogo (relevo final, em quadrados de altura por tile) passa de
   `incl_rocha` (um número, ou um por pico: o pico mais perto de cada tile decide), o chão vira cascalho cinza do jogo (granito à mostra, como as paredes do Pão de
   Açúcar) e saem árvores e mato. Onde é menos íngreme (topo e pé do morro), a mata fica.
2. Base fechada: a parte do morro acima de `altura_bloqueio` quadrados, ligada aos picos, ganha
   na borda com o chão baixo (não na água) uma faixa de `largura_bloqueio` tiles de pedras grandes
   do jogo (`boulders_0` a `_7`, "solidtrans": não se passa). O jogador anda até o pé do morro e não
   sobe; no isométrico é só mata e pedra no chão plano.

Só peças do jogo original. Nada muda no relevo (ele não lê pedra nem cascalho).

Uso pelo pipeline: `aplicar(<pasta lots>, cfg)`; conferência: `conferir(<pasta lots>, cfg)`.
"""
from __future__ import annotations

import sys
from collections import deque
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
sys.path.insert(0, str(AQUI))
sys.path.insert(0, str(AQUI.parent))
import grade  # noqa: E402
import marcos as MK  # noqa: E402

# granito à mostra (cinza liso, cinza-bege e um pouco de pedra solta) e, na passagem para a mata,
# pedra com musgo
# _12, _13 e _14 estão na lista do jogo mas sem imagem (viram "?" vermelho; K82)
GRANITO = ["floors_exterior_natural_01_10"] * 3 + ["floors_exterior_natural_01_11"] * 2 + ["floors_exterior_natural_01_9"]
MUSGO = ["floors_exterior_natural_01_9", "floors_exterior_natural_01_11"]
ROCHA = GRANITO + MUSGO
PEDRAS = [f"boulders_{i}" for i in range(8)]          # pedras grandes, solidtrans
AGUA = "blends_natural_02"
TRANS = 0.35      # quadrados por tile: meia largura da passagem de mata para rocha


def _agua(p):
    return bool(p) and p[0].startswith(AGUA)


def _construido(p):
    return MK._e_rua(p) or any(n.startswith(("walls_", "floors_interior", "roofs_")) for n in p)


def alturas(lots: Path, cfg: dict, caixa) -> np.ndarray:
    """Altura no jogo (quadrados) de cada tile da caixa, a mesma do arquivo do relevo que o pipeline
    grava na instalação (mesmo kit: relevo, marcos e túneis)."""
    import json
    import relevo
    tuneis = []
    debug = RAIZ / "saida" / cfg.get("mapName", "").removeprefix("rsb_") / "ruas_debug.json"
    if debug.exists():
        esq = json.loads(debug.read_text(encoding="utf-8")).get("esqueleto") or []
        tuneis = [e for e in esq if (e.get("nome") or "").startswith(("Túnel", "Tunel"))]
    kit = {"relevo": cfg["relevo"], "marcos": cfg.get("marcos") or [], "tuneis": tuneis}
    real, x0, y0, _i, _m = relevo.calcular(lots, RAIZ / cfg["relevo"]["dem"], kit)
    q = real / relevo.ESCALA
    a, b, c, d = caixa
    xs = (np.arange(a, c + 1) + 0.5 - x0) / relevo.PASSO
    ys = (np.arange(b, d + 1) + 0.5 - y0) / relevo.PASSO
    gx, gy = np.meshgrid(xs, ys)
    h, w = q.shape
    i0 = np.clip(np.floor(gx).astype(int), 0, w - 2)
    j0 = np.clip(np.floor(gy).astype(int), 0, h - 2)
    fx, fy = np.clip(gx - i0, 0, 1), np.clip(gy - j0, 0, 1)
    return ((q[j0, i0] * (1 - fx) + q[j0, i0 + 1] * fx) * (1 - fy)
            + (q[j0 + 1, i0] * (1 - fx) + q[j0 + 1, i0 + 1] * fx) * fy)


def _picos(cfg: dict, nomes: list[str]) -> list[tuple[int, int]]:
    out = []
    for p in (cfg.get("relevo") or {}).get("picos") or []:
        if p["nome"] in nomes:
            out.append(tuple(int(round(v)) for v in grade.latlon_para_tile(p["lat"], p["lon"])))
    return out


def plano(M: MK.Mapa, cfg: dict, mv: dict, H: np.ndarray | None = None) -> dict:
    """O que fazer em cada tile: {"rocha": set, "pedras": set, "alto": set, "travados": [...]}."""
    a, b, c, d = mv["caixa"]
    if H is None:
        H = alturas(M.lots, cfg, mv["caixa"])
    W, Hh = c - a + 1, d - b + 1
    pil = {(x, y): M.pilha(x, y) for y in range(b, d + 1) for x in range(a, c + 1)}
    gy, gx = np.gradient(H)
    incl = np.hypot(gx, gy)
    hb = float(mv.get("altura_bloqueio", 3.0))
    # parte alta ligada aos picos (4 vizinhos, só terra)
    alto = set()
    fila = deque(q for q in _picos(cfg, mv["picos"]) if a <= q[0] <= c and b <= q[1] <= d)
    for q in fila:
        alto.add(q)
    while fila:
        x, y = fila.popleft()
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            n = (x + dx, y + dy)
            if n in alto or not (a <= n[0] <= c and b <= n[1] <= d):
                continue
            if _agua(pil[n]) or H[n[1] - b, n[0] - a] < hb:
                continue
            alto.add(n)
            fila.append(n)
    vaza = [q for q in alto if q[0] in (a, c) or q[1] in (b, d)]
    # borda: tiles altos com vizinho baixo em terra; depois a faixa cresce para dentro
    borda = {q for q in alto for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))
             if (n := (q[0] + dx, q[1] + dy)) in pil and n not in alto and not _agua(pil[n])}
    faixa = set(borda)
    for _ in range(int(mv.get("largura_bloqueio", 2)) - 1):
        faixa |= {(q[0] + dx, q[1] + dy) for q in faixa for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))
                  if (q[0] + dx, q[1] + dy) in alto}
    travados = sorted(q for q in faixa if _construido(pil[q]))
    # limite de rocha por pico (o mais perto de cada tile): "incl_rocha" = {"Pão de Açúcar": 1.5, ...}
    # ou um número para todos. No real, o Pão de Açúcar é granito à mostra dos lados, com mata no
    # topo; o Morro da Urca é quase todo mata, com paredão só onde é muito íngreme.
    ir = mv.get("incl_rocha", 1.2)
    pk = [(nm, t) for nm in mv["picos"] for t in _picos(cfg, [nm])]

    def limite(x, y):
        if not isinstance(ir, dict):
            return float(ir)
        nm = min(pk, key=lambda e: (e[1][0] - x) ** 2 + (e[1][1] - y) ** 2)[0]
        return float(ir.get(nm, 99))
    # borda irregular: entre limite - TRANS e limite + TRANS a chance de rocha sobe aos poucos
    # (sorteio fixo por tile), para a mata entrar na pedra como no real, sem linha reta
    def sorte(x, y):
        return ((x * 73856093) ^ (y * 19349663) ^ 0x5bd1e995) % 1000 / 1000.0
    rocha = {(x, y) for (x, y) in alto if not _construido(pil[(x, y)])
             and (incl[y - b, x - a] - limite(x, y) + TRANS) / (2 * TRANS) > sorte(x, y)}
    # perto do limite: pedra com musgo; mais íngreme: granito
    musgo = {(x, y) for (x, y) in rocha if incl[y - b, x - a] < limite(x, y) + TRANS}
    return {"alto": alto, "rocha": rocha, "musgo": musgo, "pedras": faixa - set(travados), "travados": travados,
            "vaza": vaza, "H": H}


def _chao_rocha(x, y, P) -> str:
    # manchas de 3 x 3 tiles com a mesma pedra (e 1 em 5 tiles solto), para não virar tabuleiro
    lista = MUSGO if (x, y) in P["musgo"] else GRANITO
    if ((x * 31) ^ (y * 17)) % 5:
        x, y = x // 3, y // 3
    return lista[((x * 7919) ^ (y * 104729)) % len(lista)]


def _marco(pilha) -> list[str]:
    """Peças de marco já carimbadas (marcos.py roda antes; ex.: estações e cabo do bondinho) ficam."""
    return [n for n in pilha if n.startswith("rsb_")]


def aplicar(lots: Path, cfg: dict) -> dict:
    M = MK.Mapa(Path(lots))
    res = {}
    for mv in cfg.get("morrosVisuais") or []:
        P = plano(M, cfg, mv)
        n = {"alto": len(P["alto"]), "rocha": 0, "pedras": 0, "travados": len(P["travados"]),
             "vaza": len(P["vaza"])}
        for x, y in P["rocha"]:
            if (x, y) in P["pedras"]:
                continue
            M.por(x, y, [_chao_rocha(x, y, P)] + _marco(M.pilha(x, y)))
            n["rocha"] += 1
        for x, y in P["pedras"]:
            chao = _chao_rocha(x, y, P) if (x, y) in P["rocha"] else MK._so_chao(M.pilha(x, y))[0]
            M.por(x, y, [chao, PEDRAS[(x * 5 + y * 11) % len(PEDRAS)]] + _marco(M.pilha(x, y)))
            n["pedras"] += 1
        res[mv["nome"]] = n
    M.gravar()
    return res


def conferir(lots: Path, cfg: dict) -> list[str]:
    """Problemas (lista vazia = certo): base fechada (toda borda com pedra), rocha no lugar, nada
    vazando da caixa."""
    M = MK.Mapa(Path(lots))
    ruins = []
    for mv in cfg.get("morrosVisuais") or []:
        P = plano(M, cfg, mv)
        nome = mv["nome"]
        if not P["alto"]:
            ruins.append(f"{nome}: nenhum pico dentro da caixa")
            continue
        if P["vaza"]:
            ruins.append(f"{nome}: a parte alta encosta na borda da caixa ({len(P['vaza'])} tiles, ex.: {P['vaza'][0]})")
        if P["travados"]:
            ruins.append(f"{nome}: {len(P['travados'])} tiles da base com rua ou prédio (sem pedra; ex.: {P['travados'][0]})")
        sem = [q for q in P["pedras"] if not set(PEDRAS) & set(M.pilha(*q))]
        if sem:
            ruins.append(f"{nome}: {len(sem)} tiles da base sem pedra (ex.: {sem[0]})")
        # ninguém entra: da borda de fora, andando por terra sem pedra, não se chega a um pico
        livre = {q for q in P["alto"] if not set(PEDRAS) & set(M.pilha(*q))}
        fora = {n for q in P["alto"] for dx in (-1, 0, 1) for dy in (-1, 0, 1)
                if (n := (q[0] + dx, q[1] + dy)) not in P["alto"] and not _agua(M.pilha(*n))}
        visto, fila = set(), deque(fora)
        picos = set(_picos(cfg, mv["picos"]))
        while fila:
            x, y = fila.popleft()
            for dx in (-1, 0, 1):          # 8 vizinhos: pior caso, passando pela quina
                for dy in (-1, 0, 1):
                    n = (x + dx, y + dy)
                    if n in livre and n not in visto:
                        visto.add(n)
                        fila.append(n)
        if visto & picos:
            ruins.append(f"{nome}: dá para chegar ao topo andando (a base não fecha)")
    return ruins


if __name__ == "__main__":
    import json
    cfg = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
    print(conferir(Path(sys.argv[1]), cfg))
