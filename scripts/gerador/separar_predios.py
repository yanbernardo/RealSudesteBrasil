"""Casas coladas viram prédios separados no mapa compilado (K85).

O WorldEd junta num prédio só todos os cômodos que se encostam: uma quadra de favela inteira, ou
uma casa nossa colada na do lote vizinho, sai como um prédio. O Viewpoint pinta o lado de fora das
paredes de norte e de oeste com a parede mais comum das fachadas sul e leste do MESMO prédio; com
várias casas de cores diferentes juntas, sai reboco na frente e tijolo atrás. Aqui, depois de
compilar, só a lista de prédios do .lotheader muda (nomes, cômodos e .lotpack ficam iguais).

Partes de um prédio que continuam juntas:
- um cômodo em cima do outro (andares da mesma casa);
- cômodos ligados por porta, vão ou borda sem parede (janela não liga);
- fora da favela, partes encostadas com a mesma fachada (ex.: cômodo com entrada só pela rua);
- o que não é nosso (prédios do KnoxMap, cópias do jogo) nunca é repartido: num prédio misto, a
  nossa casa sai e o resto encostado continua junto.
Prédio com peça da Candelária ou do CIEP não é tocado.

Também troca, na favela, a parede da janela sul/leste e o canto SE. O KnoxMap usa neles a
ExteriorWall da planta (uma só, reboco cru: peças 28, 29 e 23), não a da casa; o formato .tbx não
aceita outra parede na janela, por isso o conserto fica aqui.

Um prédio na divisa de duas células fica inteiro no .lotheader de uma delas (retângulos passam de
256), mas as paredes ficam no .lotpack da vizinha: as peças são lidas por coordenada do mundo.

Uso: python -X utf8 separar_predios.py <pasta lots>      (rodar duas vezes não muda nada)
"""
from __future__ import annotations

import json
import re
import struct
import sys
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
sys.path.insert(0, str(AQUI))
import kit_tiles  # noqa: E402
from lots import CELL, CHUNK, CHUNKS, Cabecalho, Celula  # noqa: E402

JOGO = Path("C:/Program Files (x86)/Steam/steamapps/common/ProjectZomboid/media/tile_definitions/newtiledefinitions.tiles")
NOSSA = "rsb_paredes_"
INTOCAVEIS = ("rsb_paredes_candelaria", "rsb_paredes_ciep")
FAVELA = "rsb_paredes_favela_01_"
PADRAO = {28: 8, 29: 9, 23: 3}      # peças da parede padrão da planta (base 20): janela O, janela N, canto SE


@lru_cache(None)
def _props() -> dict[str, set]:
    d = {}
    for s in kit_tiles.ler_definicoes(JOGO):
        for i, p in enumerate(s["pecas"]):
            d[f"{s['nome']}_{i}"] = {k for k, _v in (p.items() if isinstance(p, dict) else p)}
    for f in (RAIZ / "kits" / "tiles").glob("*.json"):
        man = json.loads(f.read_text(encoding="utf-8"))
        if "folha" in man:
            for i, p in enumerate(man.get("pecas", [])):
                d[f"{man['folha']}_{i}"] = {x[0] for x in p.get("props", [])}
    return d


def _norma(nome: str) -> str:
    m = re.match(r"(.*)_0*(\d+)$", nome)
    return f"{m.group(1)}_{m.group(2)}" if m else nome


def _tipo(nome: str) -> dict:
    p = _props().get(nome, set())
    nossa = nome.startswith(NOSSA)
    return {"fn": bool(p & {"WallN", "WallNW", "WindowN"}), "fw": bool(p & {"WallW", "WallNW", "WindowW"}),
            "dn": bool(p & {"DoorWallN", "doorN"}), "dw": bool(p & {"DoorWallW", "doorW"}),
            "nossa": nossa and not nome.startswith(INTOCAVEIS), "intocavel": nome.startswith(INTOCAVEIS),
            "liso": nossa and bool(p & {"WallN", "WallW"}), "norte": bool(p & {"WallN", "WindowN", "DoorWallN"}),
            "quina": "WallNW" in p}


def comodos_e_predios(cab: Cabecalho) -> tuple[list, list, int, int]:
    """[(nome, nível, retângulos)], [[cômodos]] e a faixa de bytes da lista de prédios em cab.resto."""
    r, pos = cab.resto, 16

    def i():
        nonlocal pos
        (v,) = struct.unpack_from("<i", r, pos)
        pos += 4
        return v
    salas = []
    for _ in range(i()):
        fim = r.index(b"\n", pos)
        nome = r[pos:fim].decode("latin-1")
        pos = fim + 1
        z = i()
        rets = [tuple(i() for _ in range(4)) for _ in range(i())]
        nobj = i()
        pos += 12 * nobj
        salas.append((nome, z, rets))
    ini = pos
    pred = [[i() for _ in range(i())] for _ in range(i())]
    if len(r) - pos != 1024:
        raise ValueError(f"formato inesperado em {cab.path.name}: {len(r) - pos} bytes depois dos prédios")
    return salas, pred, ini, pos


class _Paredes:
    """O que interessa das paredes de uma célula, por quadrado do mundo (o resto é descartado)."""

    def __init__(self, lots: Path, k: tuple[int, int]):
        self.fn, self.fw = set(), set()        # borda norte/oeste fechada (parede ou janela, sem porta)
        self.nossas = {}                       # quadrado -> [(peça, posição na pilha)] de rsb_paredes_*
        if not (lots / f"{k[0]}_{k[1]}.lotheader").exists():
            return
        c = Celula(lots, *k)
        nomes = [_norma(n) for n in c.cab.nomes]
        t = [_tipo(n) for n in nomes]
        interessa = {i for i, d in enumerate(t) if any(d.values())}
        for i in range(c.pac.n):
            bx, by = k[0] * CELL + (i // CHUNKS) * CHUNK, k[1] * CELL + (i % CHUNKS) * CHUNK
            for j, s in enumerate(c.pac.pedaco(i) or []):
                if not s or not interessa.intersection(s[1]):
                    continue
                q = (bx + (j % 64) // 8, by + j % 8, c.cab.lo + j // 64)
                d = [t[a] for a in s[1]]
                if any(e["fn"] for e in d) and not any(e["dn"] for e in d):
                    self.fn.add(q)
                if any(e["fw"] for e in d) and not any(e["dw"] for e in d):
                    self.fw.add(q)
                n = [(nomes[a], pos) for pos, a in enumerate(s[1]) if nomes[a].startswith(NOSSA)]
                if n:
                    self.nossas[q] = n
            c.pac.pedacos.clear()


def _base(nome: str) -> str:
    """folha/base do estilo (4 peças de parede cheia e, 8 depois, as de vão)."""
    f, n = nome.rsplit("_", 1)
    b = int(n) % 16
    return f"{f}/{int(n) - b + (b % 8) // 4 * 4}"


def _repartir(salas, pred, ox, oy, par, trocas, conta):
    g = {}
    for i, (_n, z, rets) in enumerate(salas):
        for x, y, w, h in rets:
            for a in range(ox + x, ox + x + w):
                for b in range(oy + y, oy + y + h):
                    g[(a, b, z)] = i
    de = {r: b for b, l in enumerate(pred) for r in l}

    def nossas(q):
        return par(q).nossas.get(q, ())
    # 1. que prédios têm parede nossa, e de que cômodo é cada parede de fora
    com, nao = set(), set()
    sala_nossa, sala_fav = set(), set()
    fora = defaultdict(set)                     # cômodo -> quadrados de fora com a parede S/L dele
    for q, i in g.items():
        x, y, z = q
        for v in (q, (x, y + 1, z), (x + 1, y, z)):
            if v != q and v in g:
                continue
            for nome, _pos in nossas(v):
                t = _tipo_c(nome)
                if v != q and not t["quina"] and t["norte"] != (v[0] == x):
                    continue                    # parede da outra casa no mesmo quadrado de fora
                if t["intocavel"]:
                    nao.add(de[i])
                elif t["nossa"]:
                    com.add(de[i])
                    sala_nossa.add(i)
                    if nome.startswith("rsb_paredes_favela"):
                        sala_fav.add(i)
                    if v != q and t["liso"]:
                        fora[i].add(v)
    com -= nao
    if not com:
        return pred
    # 2. partes ligadas (andar de cima, porta, vão, borda aberta)
    pai = list(range(len(salas)))

    def raiz(i):
        while pai[i] != i:
            pai[i] = pai[pai[i]]
            i = pai[i]
        return i
    contato = Counter()
    for (x, y, z), i in g.items():
        if de[i] not in com:
            continue
        for v, borda in (((x, y + 1, z), "fn"), ((x + 1, y, z), "fw"), ((x, y, z + 1), None)):
            j = g.get(v)
            if j is None or j == i or de[j] != de[i]:
                continue
            if borda and v in getattr(par(v), borda):
                contato[(i, j)] += 1
            else:
                pai[raiz(j)] = raiz(i)
    partes = defaultdict(list)
    for i in range(len(salas)):
        if de.get(i) in com:
            partes[raiz(i)].append(i)
    # 3. estilo de cada parte (parede lisa S/L mais comum)
    estilo, nossa, fav = {}, {}, {}
    for p, l in partes.items():
        c = Counter()
        for i in l:
            for q in fora[i]:
                for nome, _pos in nossas(q):
                    t = _tipo_c(nome)
                    if t["liso"] and g.get((q[0], q[1] - 1, q[2]) if t["norte"] else (q[0] - 1, q[1], q[2])) in l:
                        c[_base(nome)] += 1
        estilo[p] = min(c, key=lambda k: (-c[k], k)) if c else None
        nossa[p] = any(i in sala_nossa for i in l)
        fav[p] = any(i in sala_fav for i in l) and (estilo[p] or "rsb_paredes_favela").startswith("rsb_paredes_favela")
    # 4. o que não é nosso continua junto; o nosso de fora da favela junta por fachada igual
    for (i, j), _n in sorted(contato.items(), key=lambda t: (-t[1], t[0])):
        a, b = raiz(i), raiz(j)
        if a == b:
            continue
        if not nossa[a] and not nossa[b]:
            pai[b] = a
        elif nossa[a] and nossa[b] and not fav[a] and not fav[b] and \
                (estilo[a] == estilo[b] or None in (estilo[a], estilo[b])):
            pai[b] = a
            estilo[a] = estilo[a] or estilo[b]
    final = defaultdict(list)
    for i in range(len(salas)):
        if de.get(i) in com:
            final[(de[i], raiz(i))].append(i)
    # 5. janelas S/L e canto SE da favela com a parede da casa
    for (_b, p), l in final.items():
        if not (estilo[p] or "").startswith(FAVELA[:-1] + "/") or estilo[p].endswith("/20"):
            continue
        base = int(estilo[p].rsplit("/", 1)[1])
        for i in l:
            for x, y, w, h in salas[i][2]:
                z = salas[i][1]
                x, y = x + ox, y + oy
                for q, k in [((a, y + h, z), 29) for a in range(x, x + w)] + \
                            [((x + w, b, z), 28) for b in range(y, y + h)] + [((x + w, y + h, z), 23)]:
                    if q in g:
                        continue
                    for nome, pos in nossas(q):
                        if nome == f"{FAVELA}{k}":
                            trocas[(q[0] // CELL, q[1] // CELL)][(q, pos)] = f"{FAVELA}{base + PADRAO[k]}"
    novos, extra = [], []
    for b, l in enumerate(pred):
        ps = [v for (d, _p), v in final.items() if d == b] if b in com else [l]
        if len(ps) > 1:
            conta["predios_repartidos"] += 1
            novos.append(ps[0])
            extra += ps[1:]
        else:
            novos.append(l)
    return novos + extra


@lru_cache(None)
def _tipo_c(nome: str) -> dict:
    return _tipo(nome)


def aplicar(lots: Path) -> dict:
    """Reparte os prédios e acerta as janelas da favela em todas as células; devolve as contagens."""
    lots = Path(lots)
    conta = Counter(predios_antes=0, predios_depois=0, predios_repartidos=0, pecas_trocadas=0, celulas_regravadas=0)
    cels = sorted(tuple(int(v) for v in f.stem.split("_")) for f in lots.glob("*.lotheader"))
    lidas: dict[tuple[int, int], _Paredes] = {}

    def par(q):
        k = (q[0] // CELL, q[1] // CELL)
        if k not in lidas:
            lidas[k] = _Paredes(lots, k)
        return lidas[k]
    trocas = defaultdict(dict)
    listas = {}
    for k in cels:                              # o prédio só passa da célula para leste e sul
        for v in [v for v in lidas if v[0] < k[0]]:
            del lidas[v]
        cab = Cabecalho(lots / f"{k[0]}_{k[1]}.lotheader")
        salas, pred, _ini, _fim = comodos_e_predios(cab)
        novos = _repartir(salas, pred, k[0] * CELL, k[1] * CELL, par, trocas, conta)
        conta["predios_antes"] += len(pred)
        conta["predios_depois"] += len(novos)
        if novos != pred:
            if sorted(sum(pred, [])) != sorted(sum(novos, [])):
                raise AssertionError(f"cômodo perdido ou repetido na célula {k}")
            listas[k] = novos
    for k in cels:                              # só depois de ler tudo: a vizinha usa as peças antigas
        if k not in listas and k not in trocas:
            continue
        c = Celula(lots, *k)
        for (q, pos), nome in trocas.get(k, {}).items():
            c.quadrado(*q)[1][pos] = c.cab.indice(nome)
            conta["pecas_trocadas"] += 1
        if k in listas:
            _s, _p, ini, fim = comodos_e_predios(c.cab)
            r, novos = c.cab.resto, listas[k]
            c.cab.resto = r[:ini] + struct.pack("<i", len(novos)) + b"".join(
                struct.pack(f"<{len(l) + 1}i", len(l), *l) for l in novos) + r[fim:]
        c.gravar()
        conta["celulas_regravadas"] += 1
    return dict(conta)


if __name__ == "__main__":
    print(json.dumps(aplicar(Path(sys.argv[1])), ensure_ascii=False))
