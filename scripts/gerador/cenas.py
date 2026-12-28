"""Cenas de estrada: engarrafamento com carros do jogo base e zumbis (Etapa 2.5; D-17, D-18, D-20).

A partir de uma avenida (nome, ou linha em lon/lat) e de um mapa JÁ COMPILADO, cria as zonas de
engarrafamento do próprio jogo (ParkingStall "trafficjam...") em cima do asfalto que saiu de verdade.
Feito para a Av. Brasil, a Linha Vermelha e a Ponte Rio-Niterói, mas serve para qualquer via.

EXEMPLO DE KIT (chave "cenas" em kits/cidades/<mapa>.json; o cidade.py só repassa a lista ao config):

    "cenas": [
      {"nome": "Engarrafamento da Av. Brasil", "tipo": "engarrafamento", "avenida": "Avenida Brasil"},
      {"nome": "Linha Vermelha", "tipo": "engarrafamento", "avenida": "Linha Vermelha", "sentido": "ida",
       "de": [-43.225, -22.895], "ate": [-43.245, -22.845], "bloco": 90, "respiro": 60},
      {"nome": "Ponte Rio-Niteroi", "tipo": "engarrafamento", "sentido": "ida", "livre": 3,
       "linha": [[-43.208, -22.872], [-43.160, -22.870], [-43.123, -22.880]]}
    ]

    avenida   nome como no streets.xml do mapa (sem ligar para acento e maiúscula)
    linha     em vez do nome: pontos [lon, lat] (scripts/grade.py). Se uma rua do mapa acompanha a
              linha, vale o traçado da rua (o KnoxMap molda a rua; D-43)
    de, ate   [lon, lat]: usa só o pedaço da avenida entre esses dois pontos (opcional)
    mao       "auto" (padrão): duas pistas com canteiro = mão única em cada uma; uma pista = mão dupla.
              "unica": uma pista só, no sentido da linha. Sempre direita, como no Brasil
    sentido   "ambos" (padrão), "ida" (sentido da linha) ou "volta"
    filas     máximo de filas de carro por sentido (padrão 2)
    livre     tiles sem carro que sobram na pista (padrão 4 = passa um carro). Pista de 5 ou 6: use
              3 com "sentido": "ida"; aí o caminho de carro é a outra pista
    bloco, respiro   tiles de fila e, depois, tiles de pista vazia (120 e 40)
    desordem  a cada quantos trechos vem um de batida, com carros mais tortos (4; 0 = nenhum)
    zumbis    densidade alvo nos pedaços de 8 x 8 da fila (5; nunca passa do "teto_zumbis" = 7, P19)

COMO O JOGO TRABALHA (lido do Java 42.22, IsoChunk.AddVehicles_TrafficJam_*, e do Lua):
- Zona retangular trafficjamn/s/e/w: a letra é para onde a frente dos carros aponta. Um carro a cada
  6 tiles (o 1º a 3 da ponta) e a cada 3 de largura; 81% de chance em cada vaga, sem depender da
  opção "quantidade de carros" (só de "Engarrafamentos", ligada por padrão).
- O carro fica torto conforme a distância d até a ponta de trás: ângulo sorteado entre -14 graus e
  d/20 rad - 14 graus (K31). Com trechos de 12 tiles (2 carros) nunca passa de ~14 graus.
- Zona em linha ("trafficjam", geometry = "polyline"): serve às avenidas diagonais. Os carros seguem a
  linha do 1º ao último ponto, mas entortam até 90 graus x (posição / comprimento total), e pedaço com
  menos de 6 tiles não recebe carro. Por isso cada linha aqui tem 12 tiles com carro e uma "cauda" de
  pedacinhos de 5 tiles no mesmo rumo: não cria carro e segura o ângulo.
- 80% dos carros de engarrafamento são carcaças queimadas (VehicleZoneDefinition.lua), como no jogo base.
- Zona que repete exatamente a caixa de outra é descartada pelo jogo.
- A zona não cria zumbi: quem cria é a densidade por pedaço de 8 x 8 (os últimos 1024 bytes do
  .lotheader, índice x * 32 + y). No mapa original os engarrafamentos têm de 0 a 4.

ORDEM NO PIPELINE: `zumbis()` mexe nos .lotheader, então roda depois de compilar e ANTES de instalar;
`aplicar()` escreve no objects.lua, então roda DEPOIS do zonas_historias.py. Os dois podem repetir.

Uso à mão (Python do .venv do KnoxMap):
    python -X utf8 cenas.py <pasta output/<mapa>> <objects.lua> <kit ou config .json> <pasta das figuras>
"""
from __future__ import annotations

import json
import math
import re
import statistics
import sys
import unicodedata
import xml.etree.ElementTree as ET
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path[:0] = [str(AQUI), str(AQUI.parent)]
import zonas_historias as zh  # noqa: E402
from calcadao import e_asfalto  # noqa: E402

INICIO = "  -- RSB: cenas de estrada (inicio)"
FIM = "  -- RSB: cenas de estrada (fim)"
TIROU = "  --tirou:"               # vaga de meio-fio que estava no caminho (volta se a cena sair)

PADRAO = {"tipo": "engarrafamento", "mao": "auto", "sentido": "ambos", "filas": 2, "livre": 4,
          "bloco": 120, "respiro": 40, "desordem": 4, "zumbis": 5}
TETO_ZUMBIS = 7                   # P19
FILA = 3                          # largura de uma fila (regra do jogo)
PASSO = 6                         # um carro a cada 6 tiles (regra do jogo)
TRECHO, TRECHO_BATIDA = 12, 18    # 2 ou 3 carros por zona (K31: curto = arrumado)
VAO, VAO_CADA = 3, 3              # vão para atravessar a pé: 3 tiles a cada 3 trechos
LONGE_CRUZ = 3                    # tiles entre a fila e o cruzamento
ALCANCE = 34                      # procura asfalto até 34 tiles de cada lado (pista + canteiro + outra pista)
CANTEIRO_MAX = 8                  # canteiro entre as duas pistas
PISTA_MIN, PISTA_MAX = 5, 18      # largura de uma pista
CARRO = (4.85, 1.7)               # maior carro comum do jogo (perua): extents x scale dos scripts
PASSA_MIN = 1.9                   # folga no pior caso (carros tortos dos dois lados); um carro tem 1,7
ANG_LINHA = 15                    # graus: torto máximo nas zonas em linha
# o que pode estar em cima do asfalto sem atrapalhar um carro
CHAO_OK = ("street_trafficlines", "blends_natural", "blends_street", "d_streetcracks", "street_decoration",
           "blends_grassoverlays", "overlay_")


# ------------------------------------------------------------------ leitura
def _norm(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn").lower().strip()


def ruas_do_mapa(streets: Path) -> list[tuple[str, list]]:
    """[(nome, [(x, y), ...])] em tiles do mundo, do streets.xml que o KnoxMap grava."""
    out = []
    for st in ET.parse(streets).getroot().iter("street"):
        pts = [(float(p.get("x")), float(p.get("y"))) for p in st.iter("point")]
        if len(pts) > 1:
            out.append((st.get("name") or "", pts))
    return out


def _tiles(lonlat):
    from grade import latlon_para_tile_real
    return [latlon_para_tile_real(la, lo) for lo, la in lonlat]


def linhas_da_cena(cena: dict, ruas) -> list[list]:
    """Linhas da avenida em tiles: pelo nome, ou pela linha lon/lat (de preferência na rua do mapa)."""
    from shapely.geometry import LineString, Point
    from shapely.ops import substring
    if cena.get("avenida"):
        alvo = _norm(cena["avenida"])
        linhas = [LineString(p) for n, p in ruas if _norm(n) == alvo]
    elif cena.get("linha") or cena.get("linha_tiles"):
        g = LineString(cena["linha_tiles"] if cena.get("linha_tiles") else _tiles(cena["linha"]))
        faixa, cobre = g.buffer(16), {}
        for n, p in ruas:
            cobre.setdefault(n, []).append(LineString(p))
        melhor = max(cobre.items(), key=lambda kv: sum(l.intersection(faixa).length for l in kv[1]), default=None)
        linhas = [g]
        if melhor and sum(l.intersection(faixa).length for l in melhor[1]) >= 0.5 * g.length:
            linhas = []
            for l in melhor[1]:
                d = l.intersection(faixa)
                linhas += [q for q in getattr(d, "geoms", [d]) if q.geom_type == "LineString" and q.length > 30]
    else:
        raise ValueError(f"cena {cena.get('nome')!r}: falta \"avenida\" ou \"linha\"")
    if cena.get("de") and cena.get("ate"):
        a, b = (Point(p) for p in _tiles([cena["de"], cena["ate"]]))
        cortadas = []
        for l in linhas:
            s0, s1 = sorted((l.project(a), l.project(b)))
            if s1 - s0 > TRECHO:
                cortadas.append(substring(l, s0, s1))
        linhas = cortadas
    # o traçado mais comprido manda no sentido "ida"
    linhas.sort(key=lambda l: -l.length)
    if linhas and cena.get("mao", "auto") != "unica":   # pista dupla desenhada em duas linhas opostas
        g = linhas[0]
        linhas = [g] + [LineString(list(l.coords)[::-1]) if _contra(l, g) else l for l in linhas[1:]]
    return [list(l.simplify(0.6).coords) for l in linhas]


def _contra(l, g) -> bool:
    """A linha l corre no sentido contrário ao da linha principal g?"""
    a, b = l.coords[0], l.coords[-1]
    from shapely.geometry import Point
    d = g.project(Point(b)) - g.project(Point(a))
    if abs(d) < 5:
        p, q = g.coords[0], g.coords[-1]
        d = (b[0] - a[0]) * (q[0] - p[0]) + (b[1] - a[1]) * (q[1] - p[1])
    return d < 0


# ------------------------------------------------------------ pista por estação
class Reta:
    """Um pedaço reto da avenida; s = ao longo, t = para a DIREITA de quem vai no sentido da linha."""

    def __init__(self, p, q, s_ini):
        dx, dy = q[0] - p[0], q[1] - p[1]
        self.comp, self.s_ini = math.hypot(dx, dy), s_ini
        self.eixo = min(abs(dx), abs(dy)) <= 1.0 and self.comp > 4
        if self.eixo:               # reta no eixo: tudo em tiles inteiros
            horiz = abs(dx) >= abs(dy)
            self.u = (math.copysign(1, dx), 0.0) if horiz else (0.0, math.copysign(1, dy))
            self.p = (round(p[0]), round((p[1] + q[1]) / 2)) if horiz else (round((p[0] + q[0]) / 2), round(p[1]))
        else:
            self.u, self.p = (dx / self.comp, dy / self.comp), p
        self.n = (-self.u[1], self.u[0])
        self.est = []               # por estação s + 0,5: lista de pistas (t0, t1)

    def xy(self, s, t):
        return (self.p[0] + self.u[0] * s + self.n[0] * t, self.p[1] + self.u[1] * s + self.n[1] * t)

    def medir(self, piso):
        passo = 1.0 if self.eixo else 0.5
        ts = [-ALCANCE + passo * (i + 0.5) for i in range(int(2 * ALCANCE / passo))]
        for s in range(int(self.comp)):
            runs, ini = [], None
            for t in ts + [None]:
                ok = False
                if t is not None:
                    x, y = self.xy(s + 0.5, t)
                    ok = (math.floor(x), math.floor(y)) in piso
                if ok and ini is None:
                    ini = t - passo / 2
                elif not ok and ini is not None:
                    fim = (t - passo / 2) if t is not None else ALCANCE
                    if fim - ini >= PISTA_MIN - 0.6:
                        runs.append((ini, fim))
                    ini = None
            self.est.append(runs)


def _dist0(r):
    return 0 if r[0] <= 0 <= r[1] else min(abs(r[0]), abs(r[1]))


def retas_da_linha(pts, piso) -> list[Reta]:
    out, s = [], 0.0
    for p, q in zip(pts, pts[1:]):
        r = Reta(p, q, s)
        s += r.comp
        if r.comp >= TRECHO:
            r.medir(piso)
            out.append(r)
    return out


def tipo_de_pista(retas, mao: str):
    """("dupla-pista" | "mao-dupla" | "unica", largura típica de uma pista)."""
    larg, com_irma, total = [], 0, 0
    for r in retas:
        for runs in r.est:
            if not runs:
                continue
            m = min(runs, key=_dist0)
            if m[1] - m[0] <= PISTA_MAX and _dist0(m) <= CANTEIRO_MAX:
                larg.append(m[1] - m[0])
                total += 1
                com_irma += _irma(m, runs) is not None
    if not larg:
        return None, 0
    ref = statistics.median(larg)
    if mao == "unica":
        return "unica", ref
    return ("dupla-pista" if com_irma >= 0.5 * total else "mao-dupla"), ref


def _irma(m, runs):
    """A outra pista: do outro lado de um canteiro estreito e com largura parecida."""
    boas = [r for r in runs if r is not m and abs((r[1] - r[0]) - (m[1] - m[0])) <= 2.5
            and 0 < max(r[0] - m[1], m[0] - r[1]) <= CANTEIRO_MAX]
    return min(boas, key=lambda r: max(r[0] - m[1], m[0] - r[1]), default=None)


def pistas_livres(r: Reta, tipo: str, ref: float):
    """[(lado, s0, s1, t0, t1)]: trechos contínuos fora de cruzamento, com as bordas da pista.

    Cruzamento, esquina ou entrada de garagem = a pista fica mais larga que o normal. lado: "dir" e
    "esq" (pista dupla) ou "so" (uma pista)."""
    serie = {}
    for i, runs in enumerate(r.est):
        if not runs:
            continue
        m = min(runs, key=_dist0)
        if tipo == "dupla-pista":
            par = _irma(m, runs)
            if par is None:
                continue
            a, b = sorted((m, par))
            serie.setdefault("esq", {})[i] = a
            serie.setdefault("dir", {})[i] = b
        elif _dist0(m) <= 4:
            serie.setdefault("so", {})[i] = m
    out = []
    for lado, d in serie.items():
        bons = {i: v for i, v in d.items() if abs((v[1] - v[0]) - ref) <= (1.1 if r.eixo else 1.7)}
        ini = None
        for i in range(len(r.est) + 1):
            if i in bons and (ini is None or abs(bons[i][0] - bons[i - 1][0]) <= 1.6):
                ini = i if ini is None else ini
                continue
            if ini is not None:
                trecho = [bons[k] for k in range(ini, i)]
                s0, s1 = ini + LONGE_CRUZ, i - LONGE_CRUZ
                if s1 - s0 >= TRECHO:
                    # reta no eixo: bordas do pior ponto; diagonal: a borda é uma escada, vale a do meio
                    a, b = [v[0] for v in trecho], [v[1] for v in trecho]
                    out.append((lado, s0, s1, max(a), min(b)) if r.eixo else
                               (lado, s0, s1, statistics.median(a), statistics.median(b)))
                ini = i if i in bons else None
    return out


# ------------------------------------------------------------------- zonas
def _meia_largura(ang: float) -> float:
    """Meia largura que um carro torto ocupa de lado (tiles)."""
    return CARRO[0] / 2 * math.sin(ang) + CARRO[1] / 2 * math.cos(ang)


def avanco(comp: int, linha: bool) -> float:
    """Quanto um carro da fila pode passar da faixa de 3 tiles, no pior sorteio."""
    if linha:
        return max(0.0, 1.0 + _meia_largura(math.radians(ANG_LINHA)) - FILA / 2)
    d = 3 + PASSO * ((comp - 4) // PASSO)
    return max(0.0, 0.5 + _meia_largura(max(0.25, d / 20 - 0.25)) - FILA / 2)


def _inteiro_no_rumo(p, u):
    """Ponto inteiro a ~12 tiles de p no rumo u, com o menor desvio de ângulo."""
    melhor = None
    for i in range(-14, 15):
        for j in range(-14, 15):
            c = math.hypot(i, j)
            if 11.6 <= c <= 13.2:
                erro = 1 - (i * u[0] + j * u[1]) / c
                if melhor is None or erro < melhor[0]:
                    melhor = (erro, (p[0] + i, p[1] + j))
    return melhor[1]


def _zona_reta(r: Reta, s0, s1, t0, frente):
    (xa, ya), (xb, yb) = r.xy(s0, t0), r.xy(s1, t0 + FILA)
    x, y, x1, y1 = round(min(xa, xb)), round(min(ya, yb)), round(max(xa, xb)), round(max(ya, yb))
    letra = {(1, 0): "e", (-1, 0): "w", (0, 1): "s", (0, -1): "n"}[(round(frente[0]), round(frente[1]))]
    return {"nome": "trafficjam" + letra, "x": x, "y": y, "w": x1 - x, "h": y1 - y, "frente": frente}


def _zona_linha(r: Reta, s0, t_meio, frente, ida):
    ini = r.xy(s0 if ida else s0 + TRECHO, t_meio)
    p = (round(ini[0]), round(ini[1]))
    q = _inteiro_no_rumo(p, frente)
    comp = math.hypot(q[0] - p[0], q[1] - p[1])
    total = 90 * (comp - 3) / ANG_LINHA
    v = ((q[0] - p[0]) / comp, (q[1] - p[1]) / comp)
    pts, d = [p, q], 5.0
    while comp + d < total + 5:
        c = (round(q[0] + v[0] * d), round(q[1] + v[1] * d))
        if math.hypot(c[0] - pts[-1][0], c[1] - pts[-1][1]) >= 5.95:   # nunca chega a 6: não cria carro
            d -= 0.5
            continue
        pts.append(c)
        d += 5.0
    return {"nome": "trafficjam", "pontos": pts, "frente": v}


def vagas(z: dict) -> list[tuple[float, float]]:
    """Centro médio de cada carro que o jogo tenta pôr na zona (mesma conta do Java)."""
    if "pontos" in z:
        (x0, y0), (x1, y1) = z["pontos"][:2]
        c = math.hypot(x1 - x0, y1 - y0)
        return [(x0 + (x1 - x0) * s / c, y0 + (y1 - y0) * s / c) for s in (3.0, 9.0) if s <= c - 2.5]
    horiz = z["nome"][-1] in "ew"
    pa, pb = (PASSO, FILA) if horiz else (FILA, PASSO)
    ia, ib = (3, 1) if horiz else (1, 3)
    return [(x + 0.5, y + 0.5) for y in range(z["y"] + ib, z["y"] + z["h"], pb)
            for x in range(z["x"] + ia, z["x"] + z["w"], pa)]


def tiles_do_carro(c, frente) -> set:
    """Tiles debaixo de um carro reto na vaga."""
    out = set()
    for i in range(11):
        for j in range(5):
            a, b = (i / 10 - 0.5) * CARRO[0], (j / 4 - 0.5) * CARRO[1]
            out.add((math.floor(c[0] + frente[0] * a - frente[1] * b), math.floor(c[1] + frente[1] * a + frente[0] * b)))
    return out


def _filas_por_lado(tipo, lado, larg, cena):
    """[(sentido, posições t0 relativas a partir de qual borda)]: quantas filas cabem e onde.

    Pista de mão única: filas a partir da borda esquerda, livre o acostamento (direita). Mão dupla:
    cada sentido encosta no seu meio-fio da direita e o meio fica livre."""
    cabem = max(0, int((larg - cena["livre"] + 0.01) // FILA))
    quer = {"ambos": ("ida", "volta"), "ida": ("ida",), "volta": ("volta",)}[cena["sentido"]]
    if tipo == "mao-dupla":
        metade = max(1, int(larg / 2 // FILA))
        n = {s: 0 for s in quer}
        while sum(n.values()) < cabem:
            s = min(n, key=n.get)
            if n[s] >= min(metade, cena["filas"]):
                break
            n[s] += 1
        return [(s, "direita", k) for s, k in n.items() if k]
    s = {"so": "ida", "dir": "ida", "esq": "volta"}[lado]
    return [(s, "esquerda", min(cabem, cena["filas"]))] if s in quer and cabem else []


def planejar(chao: dict, ruas, cenas: list[dict]) -> dict:
    """Todas as zonas das cenas, sem gravar nada. chao = zonas_historias.ler_mapa(lots)[0]."""
    piso = {k for k, p in chao.items() if e_asfalto(p)}
    limpo = {k for k in piso if all(n.startswith(CHAO_OK) for n in chao[k][1:])}
    zonas, livre, usados, resumo = [], set(), set(), []
    for bruta in cenas:
        cena = {**PADRAO, **bruta}
        if cena["tipo"] != "engarrafamento":
            raise ValueError(f"cena {cena.get('nome')!r}: tipo {cena['tipo']!r} não existe")
        info = {"nome": cena.get("nome", cena.get("avenida", "cena")), "avisos": [], "pista": None,
                "filas": 0, "trechos": 0, "vagas": 0, "passagem_min": None, "descartadas": 0}
        antes = len(zonas)
        linhas = linhas_da_cena(cena, ruas)
        if not linhas:
            info["avisos"].append("avenida não achada no streets.xml do mapa")
        feitas = set()              # meio das pistas já tratadas (pista dupla tem duas linhas no mapa)
        for pts in linhas:
            retas = retas_da_linha(pts, piso)
            tipo, ref = tipo_de_pista(retas, cena["mao"])
            if tipo is None:
                continue
            info["pista"] = f"{tipo}, {ref:g} de largura"
            comp = sum(math.dist(p, q) for p, q in zip(pts, pts[1:]))
            respiro = cena["respiro"] if comp > 3 * cena["bloco"] else 0   # avenida curta: fila só
            for r in retas:
                for lado, s0, s1, t0, t1 in pistas_livres(r, tipo, ref):
                    meio = {(math.floor(x), math.floor(y)) for x, y in
                            (r.xy(s + 0.5, (t0 + t1) / 2 + d) for s in range(s0, s1) for d in (-1, 0, 1))}
                    if len(meio & feitas) > 0.3 * len(meio):
                        continue
                    feitas |= meio
                    grupos = _filas_por_lado(tipo, lado, t1 - t0, cena)
                    if not grupos:
                        continue
                    info["trechos"] += 1
                    _encher(r, s0, s1, t0, t1, grupos, {**cena, "respiro": respiro}, zonas, livre, usados, limpo, info)
        for z in zonas[antes:]:
            z["cena"] = info["nome"]
            z["zumbis"] = cena["zumbis"]
        info["zonas"] = len(zonas) - antes
        info["vagas"] = sum(len(vagas(z)) for z in zonas[antes:])
        info["carros_esperados"] = round(info["vagas"] * 0.81)
        if not info["zonas"]:
            info["avisos"].append(f"nenhuma fila coube (pista {info['pista']}, \"livre\" {cena['livre']})")
        resumo.append(info)
    return {"zonas": zonas, "livre": livre, "resumo": resumo}


def _encher(r, s0, s1, t0, t1, grupos, cena, zonas, livre, usados, limpo, info):
    """Põe as filas de um trecho reto entre dois cruzamentos."""
    linha = not r.eixo
    # borda da fila -> meio da fila; nas diagonais o sorteio do jogo é mais largo (1 para cada lado)
    pos = []                                        # (sentido, t0 da fila)
    for sentido, borda, n in grupos:
        a_direita = (borda == "direita") == (sentido == "ida")
        for k in range(n):
            pos.append((sentido, t1 - FILA * (k + 1) if a_direita else t0 + FILA * k))
    ocup = sorted(t for _s, t in pos)
    # maior vão sem fila: é por onde se passa
    bordas = [t0] + [v for t in ocup for v in (t, t + FILA)] + [t1]
    vaos = [(bordas[i + 1] - bordas[i], bordas[i], bordas[i + 1]) for i in range(0, len(bordas), 2)]
    larg, va, vb = max(vaos)
    lados = (va > t0 + 0.01) + (vb < t1 - 0.01)     # quantas filas encostam no vão
    normal = larg - lados * avanco(TRECHO, linha)
    com_batida = not linha and normal - (avanco(TRECHO_BATIDA, False) - avanco(TRECHO, False)) >= PASSA_MIN
    if normal < min(PASSA_MIN, cena["livre"] - 2):
        info["descartadas"] += len(pos)
        return
    novas = []
    for i, (sentido, t) in enumerate(pos):
        ida = sentido == "ida"
        frente = r.u if ida else (-r.u[0], -r.u[1])
        s, n = s0 + (PASSO // 2) * (i % 2), 2 * (i % 2)     # filas vizinhas desencontradas
        while s + TRECHO <= s1:
            onde = (r.s_ini + s) % (cena["bloco"] + cena["respiro"])
            if onde >= cena["bloco"]:
                s += 1
                continue
            batida = com_batida and i == 0 and cena["desordem"] and n % cena["desordem"] == cena["desordem"] - 1
            comp = TRECHO_BATIDA if batida and s + TRECHO_BATIDA <= s1 else TRECHO
            z = _zona_linha(r, s, t + FILA / 2, frente, ida) if linha else _zona_reta(r, s, s + comp, t, frente)
            pes = set().union(*(tiles_do_carro(c, z["frente"]) for c in vagas(z)))
            z["mao"], z["largura"] = info["pista"].split(",")[0], t1 - t0
            if pes <= limpo and not pes & usados and not pes & livre:
                novas.append((z, pes))
                info["passagem_min"] = min(info["passagem_min"] or 99, round(normal, 1))
            else:
                info["descartadas"] += 1
            n += 1
            s += comp + (VAO if n % VAO_CADA == 0 else 0)
    if not novas:
        return
    info["filas"] = max(info["filas"], len(pos))
    for z, pes in novas:
        zonas.append(z)
        usados |= pes
    for s in range(int(s0), int(s1)):
        for k in range(int(larg * 2)):
            x, y = r.xy(s + 0.5, va + 0.25 + k / 2)
            livre.add((math.floor(x), math.floor(y)))
    livre -= usados


# ---------------------------------------------------------------- objects.lua
def linhas_lua(zonas) -> list[str]:
    out = []
    for z in zonas:
        if "pontos" in z:
            out.append(zh.linha_lua_poli(z["nome"], "ParkingStall", z["pontos"], FILA))
        else:
            out.append(zh.linha_lua(z["nome"], "ParkingStall", z["x"], z["y"], z["w"], z["h"]))
    return out


VAGA = re.compile(r'^\s*\{ name = "", type = "ParkingStall", x = (\d+), y = (\d+), z = 0, '
                  r'width = (\d+), height = (\d+)')


def gravar(objects: Path, plano: dict) -> dict:
    """Acrescenta as zonas entre marcas (pode repetir) e tira as vagas de meio-fio que caem na fila ou no
    caminho livre. Não toca em nenhuma outra zona; as vagas tiradas ficam anotadas e voltam se preciso."""
    txt = objects.read_text(encoding="utf-8")
    if INICIO in txt:
        a, b = txt.index(INICIO), txt.index(FIM) + len(FIM) + 1
        voltam = [l[len(TIROU):] for l in txt[a:b].splitlines() if l.startswith(TIROU)]
        txt = txt[:a] + txt[b:]
        presentes = set(txt.splitlines())
        voltam = [l for l in voltam if l not in presentes]
        if voltam and zh.FIM in txt:
            txt = txt.replace(zh.FIM, "\n".join(voltam) + "\n" + zh.FIM, 1)
    tomado = set(plano["livre"])
    for z in plano["zonas"]:
        for c in vagas(z):
            tomado |= tiles_do_carro(c, z["frente"])
    ficam, tiradas = [], []
    for l in txt.splitlines():
        m = VAGA.match(l)
        if m:
            x, y, w, h = (int(v) for v in m.groups())
            if any((i, j) in tomado for i in range(x, x + w) for j in range(y, y + h)):
                tiradas.append(l)
                continue
        ficam.append(l)
    txt = "\n".join(ficam) + "\n"
    if plano["zonas"]:
        fim = txt.rstrip().rfind("}")
        antes = txt[:fim].rstrip()
        ultima = antes.splitlines()[-1].strip()
        if not ultima.startswith("--") and not antes.endswith((",", "{")):
            antes += ","                             # K30
        bloco = [INICIO] + linhas_lua(plano["zonas"]) + [TIROU + l for l in tiradas] + [FIM]
        txt = antes + "\n" + "\n".join(bloco) + "\n" + txt[fim:]
    zh.validar_lua(txt)
    objects.write_text(txt, encoding="utf-8")
    return {"zonas_gravadas": len(plano["zonas"]), "vagas_meio_fio_tiradas": len(tiradas)}


# -------------------------------------------------------------------- zumbis
def _pedacos(plano) -> dict:
    """{(cx, cy): alvo} dos pedaços de 8 x 8 que têm vaga de carro."""
    out = {}
    for z in plano["zonas"]:
        for x, y in vagas(z):
            k = (int(x) // 8, int(y) // 8)
            out[k] = max(out.get(k, 0), z["zumbis"])
    return out


def zumbis(lots: Path, plano: dict, teto: int = TETO_ZUMBIS) -> dict:
    """Sobe a densidade nos pedaços da fila (alvo -1, 0 ou +1, sempre igual no mesmo lugar), sem passar do
    teto e sem baixar quem já tem mais. Anota o valor antigo ao lado, para poder repetir."""
    nota = lots.parent / "rsb_cenas_zumbis.json"
    velhos = json.loads(nota.read_text(encoding="utf-8")) if nota.exists() else {}
    alvos, cels, antes, depois, anot = _pedacos(plano), {}, [], [], {}

    def celula(cx, cy):
        k = (cx // 32, cy // 32)
        if k not in cels:
            f = lots / f"{k[0]}_{k[1]}.lotheader"
            cels[k] = bytearray(f.read_bytes()) if f.exists() else None
        d = cels[k]
        return d, (len(d) - 1024 + (cx % 32) * 32 + cy % 32) if d is not None else 0

    for k, (orig, posto) in velhos.items():          # desfaz a rodada anterior, se o mapa ainda é o mesmo
        d, i = celula(*(int(v) for v in k.split(",")))
        if d is not None and d[i] == posto:
            d[i] = orig
    for (cx, cy), alvo in sorted(alvos.items()):
        d, i = celula(cx, cy)
        if d is None:
            continue
        novo = max(d[i], min(teto, max(1, alvo + (cx * 7 + cy * 13) % 3 - 1)))
        antes.append(d[i])
        depois.append(novo)
        if novo != d[i]:
            anot[f"{cx},{cy}"] = [d[i], novo]
        d[i] = novo
    for (a, b), d in cels.items():
        f = lots / f"{a}_{b}.lotheader"
        if d is not None and f.read_bytes() != bytes(d):
            f.write_bytes(bytes(d))
    nota.write_text(json.dumps(anot), encoding="utf-8")
    media = lambda v: round(sum(v) / len(v), 2) if v else 0
    return {"pedacos": len(depois), "media_antes": media(antes), "media_depois": media(depois),
            "max_depois": max(depois, default=0), "mudados": len(anot)}


# --------------------------------------------------------------- conferência
def conferir(chao: dict, plano: dict, lots: Path | None = None, teto: int = TETO_ZUMBIS) -> dict:
    """Confere vaga por vaga no asfalto compilado, medindo de novo (não usa as contas do planejamento)."""
    piso = {k for k, p in chao.items() if e_asfalto(p)}
    todas = [(z, v, tiles_do_carro(v, z["frente"])) for z in plano["zonas"] for v in vagas(z)]
    from shapely.geometry import Point, Polygon
    from shapely.strtree import STRtree

    def corpo(v, f):
        a, b = CARRO[0] / 2, CARRO[1] / 2
        return Polygon([(v[0] + f[0] * i - f[1] * j, v[1] + f[1] * i + f[0] * j) for i, j in ((-a, -b), (a, -b), (a, b), (-a, b))])

    corpos = [corpo(v, z["frente"]) for z, v, _p in todas]
    arvore = STRtree(corpos)
    cont = dict.fromkeys(("fora_do_asfalto", "no_cruzamento", "contramao", "sem_passagem", "em_cima_de_outra"), 0)
    ruins = []

    def corte(v, f, s):
        """Asfalto contínuo na largura da rua, na altura s do carro: (à esquerda, à direita, maior vão livre)."""
        lado, lados = (-f[1], f[0]), []
        for sinal in (-1, 1):
            k = 0.0
            while k < 40:
                q = (math.floor(v[0] + f[0] * s + lado[0] * sinal * k), math.floor(v[1] + f[1] * s + lado[1] * sinal * k))
                if q not in piso:
                    break
                k += 0.25
            lados.append(k)
        maior = atual = 0.0
        k = -lados[0]
        while k < lados[1]:
            q = Point(v[0] + f[0] * s + lado[0] * k, v[1] + f[1] * s + lado[1] * k)
            atual = 0.0 if len(arvore.query(q, predicate="intersects")) else atual + 0.25
            maior = max(maior, atual)
            k += 0.25
        return lados[0], lados[1], maior

    def canteiro(v, f, lado_sinal, ini):
        """Há outra pista logo depois de um canteiro, para este lado?"""
        lado = (-f[1] * lado_sinal, f[0] * lado_sinal)
        for g in range(1, CANTEIRO_MAX + 1):
            if all((math.floor(v[0] + lado[0] * (ini + g + w)), math.floor(v[1] + lado[1] * (ini + g + w))) in piso
                   for w in range(1, PISTA_MIN)):
                return True
        return False

    for i, (z, v, pe) in enumerate(todas):
        culpa = []
        if not pe <= piso:
            culpa.append("fora_do_asfalto")
        if any(corpos[j].intersects(corpos[i]) for j in arvore.query(corpos[i]) if j != i):
            culpa.append("em_cima_de_outra")
        cortes = [corte(v, z["frente"], s) for s in (-2.4, 0, 2.4)]
        if max(a + b for a, b, _m in cortes) > z["largura"] + 2.5:
            culpa.append("no_cruzamento")
        if min(m for _a, _b, m in cortes) < 2.5:
            culpa.append("sem_passagem")
        esq, dir_, _m = cortes[1]
        if z["mao"] == "mao-dupla" and dir_ >= esq:
            culpa.append("contramao")
        if z["mao"] == "dupla-pista" and not canteiro(v, z["frente"], -1, esq):
            culpa.append("contramao")          # a outra pista tem de ficar à esquerda do motorista
        for q in culpa:
            cont[q] += 1
        if culpa:
            ruins.append({"vaga": [round(v[0], 1), round(v[1], 1)], "zona": z["nome"], "problemas": culpa})
    caixas = [_caixa(z) for z in plano["zonas"]]
    res = {"zonas": len(plano["zonas"]), "vagas": len(todas), **cont, "caixas_repetidas": len(caixas) - len(set(caixas))}
    if lots is not None:
        cabs, dens = {}, []
        for cx, cy in _pedacos(plano):
            f = lots / f"{cx // 32}_{cy // 32}.lotheader"
            if f not in cabs:
                cabs[f] = f.read_bytes()[-1024:]
            dens.append(cabs[f][(cx % 32) * 32 + cy % 32])
        res.update({"zumbis_max": max(dens, default=0), "zumbis_media": round(sum(dens) / max(1, len(dens)), 2),
                    "acima_do_teto": sum(d > teto for d in dens), "fila_sem_zumbi": sum(d == 0 for d in dens)})
    res["erros"] = sum(cont.values()) + res["caixas_repetidas"] + res.get("acima_do_teto", 0) + res.get("fila_sem_zumbi", 0)
    res["exemplos"] = ruins[:8]
    return res


def _caixa(z):
    if "pontos" in z:
        xs, ys = zip(*z["pontos"])
        return min(xs), min(ys), max(xs), max(ys)
    return z["x"], z["y"], z["x"] + z["w"], z["y"] + z["h"]


# ------------------------------------------------------------------- figura
CORES = {"n": (70, 150, 255), "s": (255, 150, 40), "e": (255, 80, 80), "w": (180, 110, 255), "m": (240, 220, 60)}


def desenhar(png: Path, chao, plano, caixa, esc=8) -> None:
    """Asfalto, zonas, carros (com a frente marcada) e o caminho livre em verde, no pedaço `caixa`."""
    from PIL import Image, ImageDraw
    x0, y0, x1, y1 = caixa
    img = Image.new("RGB", ((x1 - x0) * esc, (y1 - y0) * esc), (35, 35, 38))
    d = ImageDraw.Draw(img)
    for y in range(y0, y1):
        for x in range(x0, x1):
            p = chao.get((x, y))
            if not p:
                continue
            if e_asfalto(p):
                cor = (70, 125, 80) if (x, y) in plano["livre"] else (92, 92, 98)
            elif p[0].startswith("blends_street"):
                cor = (165, 165, 160)
            elif p[0].startswith("blends_natural"):
                cor = (78, 104, 66)
            else:
                cor = (140, 105, 82)
            d.rectangle([(x - x0) * esc, (y - y0) * esc, (x - x0 + 1) * esc - 1, (y - y0 + 1) * esc - 1], fill=cor)
    P = lambda a, b: ((a - x0) * esc, (b - y0) * esc)
    for z in plano["zonas"]:
        cor = CORES[z["nome"][-1]]
        if "pontos" in z:
            d.line([P(*q) for q in z["pontos"][:2]], fill=cor, width=max(1, esc // 4))
        else:
            d.rectangle([P(z["x"], z["y"]), P(z["x"] + z["w"], z["y"] + z["h"])], outline=cor, width=max(1, esc // 5))
        f = z["frente"]
        for cx, cy in vagas(z):
            q = lambda a, b: P(cx + f[0] * a - f[1] * b, cy + f[1] * a + f[0] * b)
            a, b = CARRO[0] / 2, CARRO[1] / 2
            d.polygon([q(-a, -b), q(a, -b), q(a, b), q(-a, b)], fill=cor, outline=(20, 20, 20))
            d.polygon([q(a, 0), q(a - 1.3, -b), q(a - 1.3, b)], fill=(255, 255, 255))   # triângulo = frente
    img.save(png)


# --------------------------------------------------------------- entradas do pipeline
def _guardar(out: Path, plano: dict) -> None:
    (out / "rsb_cenas.json").write_text(json.dumps(
        {"zonas": plano["zonas"], "livre": sorted(plano["livre"]), "resumo": plano["resumo"]},
        ensure_ascii=False), encoding="utf-8")


def ler_plano(out: Path) -> dict:
    p = json.loads((out / "rsb_cenas.json").read_text(encoding="utf-8"))
    p["livre"] = {tuple(k) for k in p["livre"]}
    return p


def preparar(out: Path, cenas: list[dict], figuras: Path | None = None, teto: int = TETO_ZUMBIS, chao=None) -> dict:
    """Depois de compilar e antes de instalar: planeja, sobe os zumbis nos .lotheader e confere.
    out = output/<mapa>. Grava output/<mapa>/rsb_cenas.json, que o `aplicar` usa."""
    chao = chao or zh.ler_mapa(out / "lots")[0]
    plano = planejar(chao, ruas_do_mapa(out / "streets.xml"), cenas)
    res = {"cenas": plano["resumo"], "zumbis": zumbis(out / "lots", plano, teto)}
    res["conferencia"] = conferir(chao, plano, out / "lots", teto)
    _guardar(out, plano)
    if figuras and plano["zonas"]:
        figuras.mkdir(parents=True, exist_ok=True)
        for i, info in enumerate(plano["resumo"], 1):
            zs = [z for z in plano["zonas"] if z["cena"] == info["nome"]]
            if not zs:
                continue
            cs = [_caixa(z) for z in zs]
            x0, y0 = min(c[0] for c in cs) - 12, min(c[1] for c in cs) - 12
            x1, y1 = max(c[2] for c in cs) + 12, max(c[3] for c in cs) + 12
            desenhar(figuras / f"cena_{i}_geral.png", chao, plano, (x0, y0, x1, y1),
                     max(1, min(8, 3600 // max(x1 - x0, y1 - y0))))
            mx, my = vagas(zs[len(zs) // 2])[0]
            desenhar(figuras / f"cena_{i}_perto.png", chao, plano,
                     (int(mx) - 45, int(my) - 35, int(mx) + 45, int(my) + 35), 14)
    return res


def aplicar(out: Path, objects: Path) -> dict:
    """Depois de instalar e do zonas_historias.py: escreve as zonas no objects.lua do mod."""
    return gravar(objects, ler_plano(out))


if __name__ == "__main__":
    a = [Path(v) for v in sys.argv[1:]]
    if len(a) < 4:
        raise SystemExit(__doc__)
    kit = json.loads(a[2].read_text(encoding="utf-8"))
    r = preparar(a[0], kit["cenas"], a[3], int(kit.get("teto_zumbis", TETO_ZUMBIS)))
    r["objects"] = aplicar(a[0], a[1])
    print(json.dumps(r, ensure_ascii=False, indent=1))
