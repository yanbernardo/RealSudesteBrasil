"""Gerador de cidade v1 (Etapa 2.1/2.2; D-02, D-03, D-21, D-38).

Monta um pedaço de cidade real na grade do jogo e grava o config do
`knoxmap_pipeline.py` (o KnoxMap monta, mobilia, compila e instala):

1. Chão: mar pela costa do OSM, lagoas, praias, parques; fora da mancha
   urbana do IBGE, mata (morros). Túneis viram rua comum atravessando a mata.
2. Esqueleto: as avenidas reais (OSM), da mais importante para a menor. Uma
   avenida que corre PARALELA e perto (< PARALELA tiles) de outra já aceita é
   descartada nesse trecho (a 1:15, Atlântica e N. S. de Copacabana ficam a
   ~17 tiles); onde só cruza, fica.
3. Preenchimento (D-03): ruas em grade alinhada ao grid do jogo, só dentro da
   mancha urbana, ligadas às avenidas com VÉRTICE EM COMUM. Cada cruzamento
   corta a avenida em trechos curtos, e o modo de ruas 2 do KnoxMap encaixa
   cada trecho nas curvas do jogo sem perder o traçado real (K15).
4. Quarteirões e lotes do tamanho dos prédios do jogo; tipo de lote pelo tipo
   de bairro (kit); lojas e serviços nos lugares reais (pontos do OSM).
5. Posição REAL na grade (D-02): a moldura do KnoxMap começa num múltiplo de
   300 tiles e cada ponto é convertido com o `Projector` do próprio KnoxMap.

Uso (Python do .venv do KnoxMap):
    python -I -X utf8 cidade.py <pasta KnoxMap> <pasta dados> <kit.json> <saida_config.json> <figura.png> [semente]
"""
from __future__ import annotations

import json
import math
import pathlib
import random
import re
import sys
import time

import numpy as np
import shapely
import shapely.affinity
from shapely.geometry import LineString, MultiLineString, Point, Polygon, box, mapping
from shapely.ops import linemerge, split, unary_union
from shapely.strtree import STRtree

AQUI = pathlib.Path(__file__).resolve().parent
sys.path += [str(AQUI.parent), str(AQUI.parent / "dados")]
import grade  # noqa: E402
from leitores import ler_overpass, ler_shapefile_zip  # noqa: E402

KNOX_CELULA = 300          # unidade de posição do KnoxMap (K16)
PARALELA = 30              # tiles: avenida paralela mais perto que isto some
ANGULO_PARALELO = 30       # graus
TRECHO_MIN = 18            # tiles: pedaço de rua menor que isto some
LIGAR = 14                 # tiles: ponta de rua até esta distância de outra se liga a ela
PASSO_X, PASSO_Y = 50, 44  # grade do preenchimento (quarteirão livre de ~38 x 32)
RECUO = 6                  # da linha central da rua até o lote
FAIXA_AVENIDA = 8          # da linha central da avenida até o lote
MIOLO = 22                 # tiles: quarteirão com o centro mais longe que isto da rua ganha rua no meio
MIOLO_ORLA = 16            # tiles: o mesmo, na faixa da orla (U19: ali todo espaço conta)
TOCO_BORDA = 8             # tiles: ponta de avenida mais perto que isto da borda do recorte não é toco
TOCO_RUA = 22              # tiles: pedaço de rua comum (da grade) depois do último cruzamento, menor que isto, é cortado
                           # (U30: 12 deixava espinhos de 13-20 tiles entrando no morro e cruzamentos em asterisco)
LIGAR_TOCO = 40            # tiles: ponta solta de avenida vai até a rua mais perto, se estiver a menos disto
AVENIDA_SOLTA = 60         # tiles: avenida sem cruzamento nenhum, mas longa, fica (caminho próprio)
PARALELA_GRADE = 30       # tiles: linha da grade paralela e mais perto que isto de uma rua some
CONTINUACAO_LADO = 2       # tiles: rua depois da ponta de outra, até isto de lado, é continuação dela (U30)

# highway do OSM -> (ordem, tipo no KnoxMap, largura em tiles). Sem "tertiary":
# a 1:15 as ruas reais ficam 15 vezes mais juntas e picotavam os quarteirões
# (1ª rodada: 83 avenidas, 69 prédios). Secundária só se for longa.
CLASSES = {"motorway": (0, "primary", 10), "trunk": (0, "primary", 10),
           "primary": (1, "primary", 10), "secondary": (2, "secondary", 8)}   # larguras pares: faixa no meio (U13)
SECUNDARIA_MIN = 60        # tiles

# Áreas do OSM -> tipo no KnoxMap (paleta do sketch)
def tipo_area(t):
    if t.get("natural") in ("beach", "sand"):
        return "sand"
    if t.get("leisure") in ("park", "garden") or t.get("landuse") == "grass":
        return "park"
    if t.get("natural") in ("wood", "scrub") or t.get("landuse") == "forest":
        return "forest"
    if t.get("natural") in ("bare_rock", "cliff"):
        return "scrub"
    if t.get("landuse") == "cemetery":
        return "cemetery"
    if t.get("leisure") == "pitch":
        return "pitch"
    return None

# Serviços especiais: (tipo no KnoxMap, largura, fundo, espaçamento mínimo em tiles)
ESPECIAIS = {"school": ("school", 16, 12, 130), "college": ("school", 16, 12, 130),
             "place_of_worship": ("church", 10, 13, 120), "police": ("police", 12, 10, 220),
             "hospital": ("hospital", 14, 12, 240), "clinic": ("hospital", 12, 10, 240),
             "fire_station": ("fire", 12, 10, 320), "fuel": ("fuel", 10, 8, 170)}
ESPECIAL_ENTRE = 50        # tiles entre dois serviços especiais quaisquer


def loja_de(t):
    """Etiquetas de uma loja real -> (tipo no KnoxMap, etiquetas)."""
    a, s = t.get("amenity"), t.get("shop")
    if a == "pharmacy" or s in ("chemist", "pharmacy"):
        # K17: chemist = loja; vira cópia da Pharmahug (D-38). O nome vai junto: é por
        # ele que o pipeline põe a farmácia como "Medical" na legenda do mapa (D-42)
        return "shop", {"shop": "chemist", "name": t.get("name") or "Farmácia"}
    if s in ("supermarket", "convenience", "greengrocer", "kiosk"):
        return "shop", {"shop": "convenience"}      # cópia do mercado 52_8 (D-38)
    if s in ("bakery", "pastry"):
        return "shop", {"shop": "bakery"}
    if s in ("clothes", "shoes", "fashion", "boutique"):
        return "shop", {"shop": "clothes"}
    if s in ("hardware", "doityourself", "paint"):
        return "shop", {"shop": "hardware"}
    if a in ("bar", "pub"):
        return "pub", None
    if a in ("restaurant", "fast_food"):
        return "restaurant", None
    if a == "cafe":
        return "cafe", None
    if a == "bank":
        return "bank", None
    if s:
        return "shop", {"shop": s}
    return None


# ---------------------------------------------------------------- grade
def _para_tile(c):
    e, n = grade._ida.transform(c[:, 0], c[:, 1])
    return np.column_stack(((np.asarray(e) - grade.E0) / grade.METROS_POR_TILE + grade.OFFSET_X,
                            (grade.N0 - np.asarray(n)) / grade.METROS_POR_TILE + grade.OFFSET_Y))


def tiles(g):
    """lon/lat -> tiles do mundo (com fração; y cresce para o sul)."""
    return shapely.transform(g, _para_tile)


def poligonos(g):
    return [p for p in getattr(g, "geoms", [g]) if p.geom_type == "Polygon" and not p.is_empty]


def sem_buracos(g, minimo=0.0):
    """Polígonos sem buraco: o desenho do KnoxMap leva só o contorno de fora, então a ilha do Fundão
    virava mar e a cidade no meio do morro virava mata. Buraco de até `minimo` tiles² some (clareira);
    por um maior passa um corte reto, até não sobrar nenhum."""
    fila, out = [Polygon(p.exterior, [b for b in p.interiors if Polygon(b).area > minimo]) for p in poligonos(g)], []
    while fila:
        p = fila.pop()
        if not p.interiors:
            out.append(p)
            continue
        x = max(p.interiors, key=lambda b: Polygon(b).area).centroid.x
        x0, y0, x1, y1 = p.bounds
        for lado in (box(x0 - 1, y0 - 1, x, y1 + 1), box(x, y0 - 1, x1 + 1, y1 + 1)):
            fila += [q for q in poligonos(p.intersection(lado)) if q.area > 1]
    return out


def linhas(g):
    out = []
    for p in getattr(g, "geoms", [g]):
        if p.geom_type == "LineString" and not p.is_empty:
            out.append(p)
        elif p.geom_type == "MultiLineString":
            out += list(p.geoms)
    return out


class Moldura:
    """Moldura do KnoxMap em múltiplos de 300 tiles e conversão exata tile -> lon/lat "falsos"."""

    def __init__(self, knox, x0, y0, x1, y1):
        sys.path.insert(0, str(knox))
        from generator.rendering.projection import Projector
        self.kx, self.ky = int(x0) // KNOX_CELULA, int(y0) // KNOX_CELULA
        self.X0, self.Y0 = self.kx * KNOX_CELULA, self.ky * KNOX_CELULA
        self.W = (int(x1) // KNOX_CELULA + 1) * KNOX_CELULA - self.X0
        self.H = (int(y1) // KNOX_CELULA + 1) * KNOX_CELULA - self.Y0
        # Lugar "falso" (1 m por tile; só o KnoxMap vê), no meridiano central da
        # zona UTM 23 (45 W): fora dele a UTM gira a caixa e a moldura cresce 300 tiles.
        lat0, lon0 = -22.95, -45.0
        dlon = (self.W / 2 - 3) / (111320 * math.cos(math.radians(lat0)))
        dlat = (self.H / 2 - 3) / 110540
        self.bbox = (lat0 - dlat, lon0 - dlon, lat0 + dlat, lon0 + dlon)   # sul, oeste, norte, leste
        self.pj = Projector.build(*self.bbox, 1.0)
        assert (self.pj.width, self.pj.height) == (self.W, self.H), (self.pj.width, self.W)

    def caixa(self):
        return box(self.X0, self.Y0, self.X0 + self.W, self.Y0 + self.H)

    def falso(self, x, y):
        lat, lon = self.pj.to_latlon(x - self.X0, y - self.Y0)
        return [round(lon, 9), round(lat, 9)]

    def feature(self, kind, geom, tags=None):
        if geom.geom_type == "LineString":
            gj = {"type": "LineString", "coordinates": [self.falso(x, y) for x, y in geom.coords]}
        elif geom.geom_type == "Polygon":
            gj = {"type": "Polygon", "coordinates": [[self.falso(x, y) for x, y in geom.exterior.coords]]}
        else:
            gj = {"type": "Point", "coordinates": self.falso(geom.x, geom.y)}
        props = {"kind": kind}
        if tags:
            props["tags"] = tags
        return {"type": "Feature", "properties": props, "geometry": gj}


# ---------------------------------------------------------------- chão
def chao(dados, kit, mold, recorte):
    caixa = mold.caixa()
    s, w, n, e = mold.bbox
    # lon/lat da moldura real (para filtrar os dados antes de projetar)
    cantos = [grade.tile_para_latlon(x, y) for x, y in ((mold.X0, mold.Y0), (mold.X0 + mold.W, mold.Y0 + mold.H))]
    (la_n, lo_w), (la_s, lo_e) = cantos
    filtro = box(lo_w - 0.05, la_s - 0.05, lo_e + 0.05, la_n + 0.05)
    costa = [tiles(g) for _, g in ler_overpass(dados / "osm_rj/costa.json") if g.intersects(filtro)]
    pecas = [caixa]
    juntas = linhas(linemerge(costa)) if costa else []
    ilhas = []
    for l in juntas:
        if l.is_ring:
            ilhas.append(Polygon(l.coords))
        else:
            pecas = [q for p in pecas for q in split(p, l).geoms]
    pontos_mar = [Point(tiles(Point(lo, la)).coords[0]) for lo, la in kit["mar"]]
    mar = unary_union([p for p in pecas if any(p.contains(m) for m in pontos_mar)])
    mar = mar.difference(unary_union(ilhas)) if ilhas else mar
    fontes = [dados / "osm_rj/lagoas.json", dados / kit["dados"] / "agua.json"]
    agua = [tiles(g.buffer(0)) for f in fontes if f.exists() for t, g in ler_overpass(f)
            if g.geom_type in ("Polygon", "MultiPolygon") and g.intersects(filtro)]
    lagoas = unary_union([g for g in agua if g.area > 200]).intersection(caixa)
    terra = caixa.difference(mar).difference(lagoas)
    return mar, lagoas, terra


def praias(kit, mar):
    """U18: praia em escala de jogo. A 1:15 a areia real (100–150 m) vira 7–8
    tiles e some debaixo da avenida da orla. Para cada praia do kit, a costa
    entre 'de' e 'ate' ganha uma faixa de areia de 'largura' tiles do lado do
    mar (o mar recua). Devolve [{nome, costa, faixa_mar, sinal_terra, largura}]."""
    if not kit.get("praias"):
        return []
    costas = linhas(linemerge(linhas(mar.boundary)))
    out = []
    for pr in kit["praias"]:
        a = Point(tiles(Point(*pr["de"])).coords[0])
        b = Point(tiles(Point(*pr["ate"])).coords[0])
        L = min(costas, key=lambda l: l.distance(a) + l.distance(b))
        da, db = sorted((L.project(a), L.project(b)))
        S = shapely.ops.substring(L, da, db)
        if L.is_ring and L.length - S.length < S.length:      # o outro arco é o mais curto
            S = linemerge([shapely.ops.substring(L, db, L.length), shapely.ops.substring(L, 0, da)])
        larg = float(pr.get("largura", 22))
        # A faixa afina nas duas pontas até zero (usuário, 08/11/2026: a ponta da
        # areia do Flamengo era um corte reto dando direto no mar): a largura sobe
        # de 0 à cheia em `afinar` tiles, em curva suave.
        afinar = min(float(pr.get("afinar", 40)), S.length * 0.22)
        n = max(8, int(S.length))
        ds = np.linspace(0, S.length, n + 1)
        pts = [S.interpolate(d) for d in ds]

        def faixa_afinada(sinal):
            fora = []
            for k, d in enumerate(ds):
                a_, b_ = pts[max(0, k - 1)], pts[min(n, k + 1)]
                tx, ty = b_.x - a_.x, b_.y - a_.y
                m = math.hypot(tx, ty) or 1.0
                t = min(d, S.length - d) / afinar if afinar > 0 else 1.0
                t = min(1.0, t)
                w = larg * t * t * (3 - 2 * t)                 # curva suave (smoothstep)
                fora.append((pts[k].x + sinal * (-ty / m) * w, pts[k].y + sinal * (tx / m) * w))
            anel = [(q.x, q.y) for q in pts] + fora[::-1]
            # colada na costa: o polígono por pontos deixava frestas onde a costa curva
            return unary_union([Polygon(anel).buffer(0), S.buffer(1.5)])

        f1, f2 = faixa_afinada(1), faixa_afinada(-1)
        if f1.intersection(mar).area >= f2.intersection(mar).area:
            faixa, sinal_terra = f1.intersection(mar), -1
        else:
            faixa, sinal_terra = f2.intersection(mar), 1
        out.append({"nome": pr["nome"], "costa": S, "faixa_mar": faixa, "sinal_terra": sinal_terra,
                    "largura": larg, "ruas_orla": pr.get("ruas_orla")})
    return out


def ruas_da_orla(praias_, urbano):
    """U19: faixa da cidade atrás de uma praia com `"ruas_orla"` no kit. Devolve
    ({"v"|"h": área onde essa família de ruas da grade some}, [áreas da orla]).
    A família que fica é a que atravessa a faixa (a mais perpendicular à costa):
    com uma família só, os quarteirões viram paralelogramos com dois lados retos,
    onde os prédios cabem inteiros, e o lado da praia em degraus."""
    sem, regs = {}, []
    for p in praias_:
        cfg = p.get("ruas_orla")
        if not cfg:
            continue
        S = p["costa"]
        prof = cfg.get("profundidade", 60)
        faixa = S.buffer(p["sinal_terra"] * prof, single_sided=True)
        reg = unary_union([g for g in poligonos(faixa.intersection(urbano)) if g.distance(S) < 25])
        if reg.is_empty:
            continue
        # Trecho a trecho da costa (a orla é curva: em Copacabana o Leme é quase
        # horizontal e o Posto 6 quase vertical): some a família paralela à costa ali.
        passo = cfg.get("trecho", 30)
        for d in np.arange(0, S.length, passo):
            t = shapely.ops.substring(S, d, min(S.length, d + passo))
            if t.length < 2:
                continue
            (ax, ay), (bx, by) = t.coords[0], t.coords[-1]
            fam = "v" if abs(by - ay) > abs(bx - ax) else "h"
            pedaco = reg.intersection(t.buffer(p["sinal_terra"] * (prof + 10), single_sided=True))
            if pedaco.is_empty:
                continue
            fica = "h" if fam == "v" else "v"
            if not cfg.get("so_medir"):                  # so_medir: só conta os lotes (comparação)
                sem[fam] = unary_union([sem.get(fam, Polygon()), pedaco])
                regs.append((pedaco, fica))
            else:
                regs.append((pedaco, None))
    return sem, regs


def quadras_de_praia(pr, zonas, passo=110):
    """Quadras de vôlei na areia (usuário, 08/11/2026): retângulo de 12 x 6 tiles
    (o lado comprido ao longo da costa) no meio da faixa nova de areia, entre as
    zonas de história de praia, com a rede no meio. Devolve as quadras e as redes
    ("W": rede na borda oeste dos quadrados x, de y0 a y1; "N": borda norte, de x0 a x1)."""
    S, faixa = pr["costa"], pr["faixa_mar"].buffer(-1.0)
    shapely.prepare(faixa)
    ocupado = unary_union([box(*z[1:3], z[1] + z[3], z[2] + z[4]) if isinstance(z, (list, tuple)) and len(z) == 5
                           else Polygon() for z in zonas])
    out = []
    for d in np.arange(47, S.length - 20, passo):
        p, q = S.interpolate(d - 3), S.interpolate(d + 3)
        tx, ty = q.x - p.x, q.y - p.y
        n = math.hypot(tx, ty) or 1.0
        c = S.interpolate(d)
        ao_longo_x = abs(tx) >= abs(ty)
        w, h = (12, 6) if ao_longo_x else (6, 12)
        for nx, ny in ((-ty / n, tx / n), (ty / n, -tx / n)):
            cx, cy = c.x + nx * 11, c.y + ny * 11
            x0, y0 = round(cx - w / 2), round(cy - h / 2)
            r = box(x0, y0, x0 + w, y0 + h)
            if faixa.contains(r) and not r.intersects(ocupado):
                out.append(quadra_em(x0, y0, ao_longo_x))
                break
    return out


def quadra_em(x0: int, y0: int, ao_longo_x: bool):
    """Quadra de vôlei 12 x 6 (ou 6 x 12) com o canto em x0, y0: (retângulo, rede)."""
    w, h = (12, 6) if ao_longo_x else (6, 12)
    if ao_longo_x:
        rede = {"tipo": "W", "x": x0 + w // 2, "y0": y0, "y1": y0 + h - 1}
    else:
        rede = {"tipo": "N", "y": y0 + h // 2, "x0": x0, "x1": x0 + w - 1}
    # contorno da quadra (linhas brancas no chão): rx0..rx1, ry0..ry1
    rede.update({"rx0": x0, "ry0": y0, "rx1": x0 + w - 1, "ry1": y0 + h - 1})
    return box(x0, y0, x0 + w, y0 + h), rede


def afastar_quadras(quadras, avenidas, areia, livre_de, folga=2):
    """D-45: quadra de vôlei longe do calçadão. `avenidas` = [(linha, distância
    mínima até a quadra)] (meia pista + largura do calçadão); a quadra anda para
    longe da avenida, no lado curto, até caber na areia sem pegar zona de praia."""
    out = []
    for r, rede in quadras:
        perto = [(l, dmin) for l, dmin in avenidas if r.distance(l) < dmin + folga]
        if not perto:
            out.append((r, rede))
            continue
        l, dmin = min(perto, key=lambda t: r.distance(t[0]))
        c = r.centroid
        p = l.interpolate(l.project(c))
        vx, vy = c.x - p.x, c.y - p.y                 # para longe da avenida
        nv = math.hypot(vx, vy) or 1.0
        tentativas = []
        # para longe da avenida (s) e, se não der, também ao longo da praia (u)
        for u in (0, 3, -3, 6, -6, 10, -10, 15, -15, 20, -20, 25, -25, 30, -30):
            for s in range(0, 15):
                ux, uy = -vy / nv * u, vx / nv * u
                for dx, dy in ((round(vx / nv * s + ux), round(vy / nv * s + uy)),
                               (int(math.copysign(s, vx) + round(ux)), round(uy)),
                               (round(ux), int(math.copysign(s, vy) + round(uy)))):
                    if (dx, dy) != (0, 0) and (dx, dy) not in tentativas:
                        tentativas.append((dx, dy))
        motivos = {"perto": 0, "fora_da_areia": 0, "zona_de_praia": 0}
        achou = None
        # primeiro do jeito que estava, depois girada (lado comprido no outro sentido)
        for ao_longo_x in (rede["tipo"] == "W", rede["tipo"] != "W"):
            w, h = (12, 6) if ao_longo_x else (6, 12)
            for dx, dy in [(0, 0)] + tentativas:
                r2, rede2 = quadra_em(round(c.x + dx - w / 2), round(c.y + dy - h / 2), ao_longo_x)
                if r2.distance(l) < dmin + folga:
                    motivos["perto"] += 1
                elif not areia.contains(r2):
                    motivos["fora_da_areia"] += 1
                elif r2.intersects(livre_de):
                    motivos["zona_de_praia"] += 1
                else:
                    achou = (r2, rede2)
                    break
            if achou:
                break
        if achou:
            out.append(achou)
        else:
            print(f"quadra de vôlei em {tuple(round(v) for v in r.bounds[:2])} saiu (sem lugar longe do "
                  f"calçadão: {motivos})", flush=True)
    return out


def zonas_de_praia(pr, tam=13, passo=55):
    """Retângulos 'Beach' (histórias de praia: churrasco, festa, pescaria) na
    faixa nova de areia, sem água dentro, de passo em passo ao longo da costa."""
    S, faixa = pr["costa"], pr["faixa_mar"].buffer(-1.0)
    shapely.prepare(faixa)
    out = []
    for d in np.arange(20, S.length - 20, passo):
        p, q = S.interpolate(d - 2), S.interpolate(d + 2)
        tx, ty = q.x - p.x, q.y - p.y
        n = math.hypot(tx, ty) or 1.0
        c = S.interpolate(d)
        for nx, ny in ((-ty / n, tx / n), (ty / n, -tx / n)):
            if not faixa.contains(Point(c.x + nx * 5, c.y + ny * 5)):
                continue                                # esse lado é a terra
            for k in (0, -2, 2, -4, 4):
                m = pr["largura"] / 2 + k
                x0, y0 = round(c.x + nx * m - tam / 2), round(c.y + ny * m - tam / 2)
                if faixa.contains(box(x0, y0, x0 + tam, y0 + tam)):
                    out.append(["Beach", int(x0), int(y0), tam, tam])
                    break
            break
    return out


def clareiras(mata, kit, rnd):
    """U23: a mata do KnoxMap já está no grau mais ralo (árvores esparsas em 100%
    do morro) e ainda não se vê à frente. Abre clareiras: campo aberto em
    `fracao` da mata, em manchas de `raio` tiles, mais as clareiras fixas do kit
    (ex.: o topo do Corcovado, onde fica o Cristo). Devolve a mata que sobra."""
    cfg = kit.get("clareiras")
    if not cfg or mata.is_empty:
        return mata
    r0, r1 = cfg.get("raio", [8, 18])
    alvo = cfg.get("fracao", 0.45) * mata.area
    x0, y0, x1, y1 = mata.bounds
    furos, area = [], 0.0
    for _ in range(20000):
        if area >= alvo:
            break
        p = Point(rnd.uniform(x0, x1), rnd.uniform(y0, y1))
        if not mata.contains(p):
            continue
        r = rnd.uniform(r0, r1)
        furos.append(p.buffer(r))
        area += math.pi * r * r * 0.7          # 0,7: as manchas se sobrepõem um pouco
    for x, y, r in cfg.get("fixas_tiles", []):
        furos.append(Point(x, y).buffer(r))
    return mata.difference(unary_union(furos).buffer(2).buffer(-2))


def areas_osm(dados, kit, terra):
    out = {}
    for t, g in ler_overpass(dados / kit["dados"] / "areas.json"):
        k = tipo_area(t)
        if k is None:
            continue
        if g.geom_type == "LineString":
            if not g.is_ring or len(g.coords) < 4:
                continue
            g = Polygon(g.coords)
        g = tiles(g.buffer(0)).intersection(terra)
        if g.area >= 30:
            out.setdefault(k, []).append(g)
    return {k: unary_union(v) for k, v in out.items()}


BORDA_AGUA = 4             # U48: tiles livres (sem lote) entre a água e qualquer lote


# Pontas de rua que acabam num marco (ex.: a Estrada do Corcovado no mirante do
# Cristo): são sem saída de propósito; nenhum passo de limpeza corta ou desvia.
PONTAS_FIXAS: list = []
PONTA_FIXA_RAIO = 6        # tiles


def fixa(c) -> bool:
    p = Point(c)
    return any(p.distance(q) <= PONTA_FIXA_RAIO for q in PONTAS_FIXAS)


def caixa_marco(m):
    """Retângulo (x0, y0, x1, y1), tiles do mundo, inclusivo, da plataforma do marco."""
    cx, cy = m["centro_tiles"]
    r = int(m.get("meio_lado", 7))
    return cx - r, cy - r, cx + r, cy + r


def entrada_marco(m):
    """Ponto (no meio da rua) logo fora da entrada da plataforma."""
    x0, y0, x1, y1 = caixa_marco(m)
    cx, cy = m["centro_tiles"]
    return {"W": (x0 - 2, cy + 0.5), "E": (x1 + 3, cy + 0.5),
            "N": (cx + 0.5, y0 - 2), "S": (cx + 0.5, y1 + 3)}[m.get("entrada", "W")]


def reservas_marcos(dados, kit, terra):
    """D-49 (usuário, 29/11/2026): fortes, museus e parques ambientais são marcos.
    Cada entrada de `"reservas"` no kit vira uma área sem lote nenhum (nem rua da
    grade), desenhada com o `tipo` dela até o marco ser construído: o círculo
    `centro_tiles` + `raio` (tiles do mundo; a 1:15 a área real é pequena demais) mais
    as áreas do OSM com nome em `osm_nomes` ou etiquetas em `osm_tags` ali perto."""
    lista = kit.get("reservas", [])
    if not lista:
        return []
    osm = list(ler_overpass(dados / kit["dados"] / "areas.json"))
    out = []
    for r in lista:
        c = Point(r["centro_tiles"])
        partes = [c.buffer(r["raio"])] + [box(*b) for b in r.get("caixas", [])]
        for t, g in osm:
            if t.get("name") in r.get("osm_nomes", []) or any(t.get(k) == v for k, v in r.get("osm_tags", [])):
                if g.geom_type == "LineString":
                    if not g.is_ring or len(g.coords) < 4:
                        continue
                    g = Polygon(g.coords)
                g = tiles(g.buffer(0))
                if g.distance(c) < r["raio"] * 2:
                    partes.append(g)
        area = unary_union(partes).intersection(terra)
        if not area.is_empty:
            out.append((r["nome"], r.get("tipo", "park"), area))
    return out


# ---------------------------------------------------------------- ruas
def direcao(linha, d):
    a = linha.interpolate(max(0.0, d - 1.5))
    b = linha.interpolate(min(linha.length, d + 1.5))
    return math.atan2(b.y - a.y, b.x - a.x)


def paralela(a1, a2):
    d = abs(a1 - a2) % math.pi
    return min(d, math.pi - d) < math.radians(ANGULO_PARALELO)


def continuacao(L, p):
    """`p` fica depois da ponta de L, na mesma linha (U30): é a continuação dela,
    não uma rua correndo ao lado. Sem isto, a Av. Delfim Moreira perdia os 30
    tiles junto da Vieira Souto (mesma linha, nome diferente) e a orla do Leblon
    ficava cortada no Jardim de Alah."""
    t = L.project(p)
    if 0.5 < t < L.length - 0.5:
        return False
    cs = L.coords
    fim, antes = (cs[0], cs[1]) if t <= 0.5 else (cs[-1], cs[-2])
    fx, fy = fim[0] - antes[0], fim[1] - antes[1]
    n = math.hypot(fx, fy)
    if n < 1e-6:
        return False
    vx, vy = p.x - fim[0], p.y - fim[1]
    frente = (vx * fx + vy * fy) / n
    lado = abs(vx * fy - vy * fx) / n
    return frente >= -0.5 and lado <= CONTINUACAO_LADO


def _dir_ponta(cs, idx):
    """Direção (unitária) para fora da ponta `idx` (0 ou -1), ignorando vértices repetidos."""
    seq = cs if idx == 0 else cs[::-1]
    a = seq[0]
    for b in seq[1:]:
        dx, dy = a[0] - b[0], a[1] - b[1]
        n = math.hypot(dx, dy)
        if n >= 1.0:
            return dx / n, dy / n
    return None


def ligacao(cs, idx, linhas_, candidatos, alcance, seca=None):
    """Ponto onde a ponta `idx` da rua `cs` deve encostar noutra rua (U30), ou None.
    1º a rua segue reto até a primeira rua à frente (até 1,5 x `alcance`): vira um
    "T" de verdade. 2º a rua mais perto, mas só se a ligação for para a frente
    (até 60 graus do rumo da rua): o "gancho" para trás fazia ruas em X e espinhos
    (Rua Santa Clara) e a Vieira Souto voltar para trás no Jardim de Alah."""
    p = Point(cs[idx])
    rumo = _dir_ponta(cs, idx)
    if rumo is None:
        return None
    raio = LineString([p, (p.x + rumo[0] * alcance * 1.5, p.y + rumo[1] * alcance * 1.5)])
    angulo_raio = math.atan2(rumo[1], rumo[0])
    melhor = None
    for j in candidatos:
        L = linhas_[j]
        d = L.distance(p)
        if d < 0.01:
            return None                                   # já encosta
        if d < 1.5 and (melhor is None or d < melhor[0]):
            melhor = (d, L.interpolate(L.project(p)))     # quase encosta: só fecha o vão
    if melhor is not None:
        return melhor[1]
    for j in candidatos:
        # a mesma rua continua mais à frente depois de um vão (a grade cortada por
        # um parque): emenda ponta com ponta
        L = linhas_[j]
        for e in (L.coords[0], L.coords[-1]):
            vx, vy = e[0] - p.x, e[1] - p.y
            frente = vx * rumo[0] + vy * rumo[1]
            if 0.01 < frente <= alcance * 1.5 and abs(vx * rumo[1] - vy * rumo[0]) <= CONTINUACAO_LADO                     and (melhor is None or frente < melhor[0]):
                melhor = (frente, Point(e))
    for j in candidatos:
        L = linhas_[j]
        inter = raio.intersection(L)
        for g in getattr(inter, "geoms", [inter]):
            if g.is_empty:
                continue
            q = g if g.geom_type == "Point" else Point(g.coords[0])
            if paralela(angulo_raio, direcao(L, L.project(q))):
                continue      # rua quase paralela ao rumo: a ligação correria em cima dela
            d = p.distance(q)
            if d > 0.01 and (melhor is None or d < melhor[0]):
                melhor = (d, q)
    if melhor is None:
        for j in candidatos:
            L = linhas_[j]
            d = L.distance(p)
            if not 0.01 < d < alcance:
                continue
            q = L.interpolate(L.project(p))
            if ((q.x - p.x) * rumo[0] + (q.y - p.y) * rumo[1]) / d < 0.5:
                continue                                  # para trás ou de lado demais
            if melhor is None or d < melhor[0]:
                melhor = (d, q)
    if melhor is None:
        return None
    q = melhor[1]
    if seca is not None and not seca.contains(LineString([p, q])):
        return None
    return q


def trechos_novos(cand, aceitas, arvore, limite=PARALELA):
    """Partes de `cand` que não correm paralelas e perto de uma rua aceita."""
    if not aceitas:
        return [cand]
    passo = 2.0
    n = max(2, int(cand.length / passo) + 1)
    ds = np.linspace(0, cand.length, n)
    ok = []
    for d in ds:
        p = cand.interpolate(d)
        perto = arvore.query(p.buffer(limite))
        bom = True
        for i in perto:
            L = aceitas[i]
            if L.distance(p) < limite and paralela(direcao(cand, d), direcao(L, L.project(p)))                     and not continuacao(L, p):
                bom = False
                break
        ok.append(bom)
    out, ini = [], None
    for k, bom in enumerate(ok + [False]):
        if bom and ini is None:
            ini = k
        elif not bom and ini is not None:
            a, b = ds[ini], ds[min(k, n - 1) if k < n else n - 1]
            if k < n:
                b = ds[k - 1]
            if b - a >= TRECHO_MIN:
                out.append(shapely.ops.substring(cand, a, b))
            ini = None
    return out


def ligar_pontas(linha, aceitas, arvore):
    """Estica as pontas soltas de `linha` até a rua aceita à frente (cruzamento)."""
    cs = list(linha.coords)
    if not aceitas:
        return linha
    for idx in (0, -1):
        p = Point(cs[idx])
        cand = [int(j) for j in arvore.query(p.buffer(LIGAR * 1.5))]
        q = ligacao(cs, idx, aceitas, cand, LIGAR)
        if q is None:
            continue
        if idx == 0:
            cs.insert(0, (q.x, q.y))
        else:
            cs.append((q.x, q.y))
    return LineString(cs)


# D-43: só avenidas, túneis e rodovias seguem o traçado real; rua interna é moldada.
TRACADO_REAL = re.compile(r"^(Avenida|Av\.|Túnel|Tunel|Rodovia|Estrada|Elevado|Viaduto|Autoestrada|Linha|"
                          r"Via |Ponte|Aterro|(BR|RJ|SP|MG|ES)-\d)", re.I)
DEGRAU = 26              # tiles: comprimento de cada degrau da escada (um quarteirão da grade)
QUASE_RETO = 22          # graus: trecho até isto de um eixo é só endireitado


def tracado_real(h, nome):
    return h in ("motorway", "trunk") or bool(TRACADO_REAL.match(nome or ""))


def moldar(l):
    """Rua interna real em trechos retos (D-43): o trecho quase reto é endireitado;
    o diagonal vira escada de degraus de ~DEGRAU tiles que acompanha o caminho real.
    Assim a rua tem calçada, meio-fio e faixa como as do Knox County."""
    cs = list(l.simplify(4.0).coords)
    out = [(round(cs[0][0]), round(cs[0][1]))]
    for a, b in zip(cs, cs[1:]):
        x, y = out[-1]
        dx, dy = b[0] - x, b[1] - y
        if abs(dx) < 1 and abs(dy) < 1:
            continue
        ang = math.degrees(math.atan2(abs(dy), abs(dx)))
        if ang <= QUASE_RETO:
            out.append((round(b[0]), y))
        elif ang >= 90 - QUASE_RETO:
            out.append((x, round(b[1])))
        else:
            n = max(1, round(min(abs(dx), abs(dy)) / DEGRAU))
            for k in range(1, n + 1):
                nx, ny = round(x + dx * k / n), round(y + dy * k / n)
                px, py = out[-1]
                out.append((nx, py) if abs(dx) >= abs(dy) else (px, ny))
                out.append((nx, ny))
    pts = [out[0]] + [q for p, q in zip(out, out[1:]) if q != p]
    return LineString(pts) if len(pts) >= 2 else l


def esqueleto(dados, kit, recorte, terra_urbana_ou_mata):
    vias = {}
    prontas = set(kit.get("vias_prontas", []))      # avenidas que o kit já desenha em "vias_extras" (pista dupla)
    for t, g in ler_overpass(dados / kit["dados"] / "vias.json"):
        h = t.get("highway", "")
        if h not in CLASSES or g.geom_type != "LineString":
            continue
        nome = t.get("name") or t.get("ref") or ""
        if nome in prontas:
            continue
        vias.setdefault((CLASSES[h][0], h, nome), []).append(tiles(g))
    # Vias que não entram pela classe, mas levam a um marco (kit "vias_extras"; ex.: a
    # subida do Corcovado, D-28). O arquivo sai do extrato local (dados/extrair_pbf.py).
    # Com "ate_marco", a via para na entrada da plataforma do marco.
    marcos = {m["nome"]: m for m in kit.get("marcos", [])}
    extras = []
    for ve in kit.get("vias_extras", []):
        if ve.get("pontos"):
            # Traçado feito à mão (tiles do mundo), já em retas e curvas de 45° (usuário,
            # 03/12/2026: o traçado real da subida do Corcovado, a 1:15, virava uma
            # "bolha" de asfalto com ilha no meio). A ponta final fica sem saída.
            l = LineString(ve["pontos"])
            if ve.get("ate_marco"):
                PONTAS_FIXAS.append(Point(l.coords[-1]))
            extras.append((l, (ve.get("kind", "residential"), int(ve.get("largura", 4)), ve.get("nome", ""))))
            continue
        nomes = set(ve["nomes"])
        ls = [tiles(g) for t, g in ler_overpass(dados / kit["dados"] / ve["arquivo"])
              if g.geom_type == "LineString" and t.get("name") in nomes]
        if not ls:
            continue
        m = marcos.get(ve.get("ate_marco", ""))
        if m:
            x0, y0, x1, y1 = caixa_marco(m)
            corte = box(x0 - 1, y0 - 1, x1 + 2, y1 + 2)
            ls = [p for l in ls for p in linhas(l.difference(corte))]
        junta = linemerge(ls)
        for l in linhas(junta):
            l = l.simplify(1.0)
            if m:
                ent = Point(entrada_marco(m))
                cs = list(l.coords)
                if Point(cs[0]).distance(ent) < Point(cs[-1]).distance(ent):
                    cs = cs[::-1]
                if Point(cs[-1]).distance(ent) < 25:      # a ponta perto do topo vai até a entrada
                    cs.append((ent.x, ent.y))
                    PONTAS_FIXAS.append(ent)
                l = LineString(cs)
            if l.length >= TRECHO_MIN:
                extras.append((l, (ve.get("kind", "residential"), int(ve.get("largura", 6)),
                                   ve.get("nome", ""))))
    cands = []
    lim = recorte.buffer(4)
    for (ordem, h, nome), ls in vias.items():
        for l in linhas(linemerge(ls)):
            for p in linhas(l.intersection(lim)):
                p = p.simplify(1.0)
                real = tracado_real(h, nome)
                if not real:
                    p = moldar(p)
                if p.length >= (SECUNDARIA_MIN if h == "secondary" else TRECHO_MIN):
                    cands.append((ordem, -p.length, h, nome, p, real))
    cands.sort(key=lambda c: (c[0], c[1]))
    aceitas, info, moldadas = [], [], set()
    for l, inf in extras:                   # entram primeiro: nada as descarta por paralelismo
        aceitas.append(l)
        info.append(inf)
    for ordem, _, h, nome, p, real in cands:
        arvore = STRtree(aceitas) if aceitas else None
        for q in trechos_novos(p, aceitas, arvore):
            q = ligar_pontas(q, aceitas, arvore) if aceitas else q
            if not real:
                moldadas.add(len(aceitas))
            aceitas.append(q)
            info.append((CLASSES[h][1], CLASSES[h][2], nome))
    return aceitas, info, moldadas


def preenchimento(urbano, aceitas, sem=None):
    """Ruas em grade alinhada ao grid, só na mancha urbana, ligadas às avenidas.
    `sem` = {"v": área, "h": área}: onde NÃO pôr as linhas verticais (ou
    horizontais). Numa orla inclinada (Copacabana), só a família que atravessa a
    faixa fica: a outra cortava a faixa em triângulos onde não cabe prédio (U19)."""
    x0, y0, x1, y1 = urbano.bounds
    gx = [math.floor(x0 / PASSO_X) * PASSO_X + PASSO_X * i for i in range(int((x1 - x0) / PASSO_X) + 3)]
    gy = [math.floor(y0 / PASSO_Y) * PASSO_Y + PASSO_Y * j for j in range(int((y1 - y0) / PASSO_Y) + 3)]
    sem = sem or {}
    area = {k: urbano.difference(sem[k]) if k in sem and not sem[k].is_empty else urbano for k in ("v", "h")}
    brutas = []
    for x in gx:   # com um vértice em cada cruzamento da grade
        brutas.append(("v", LineString([(x, y) for y in gy])))
    for y in gy:
        brutas.append(("h", LineString([(x, y) for x in gx])))
    novas = []
    todas = list(aceitas)
    for fam, L in brutas:
        for p in linhas(L.intersection(area[fam])):
            if p.length < TRECHO_MIN:
                continue
            arvore = STRtree(todas)
            for q in trechos_novos(p, todas, arvore, limite=PARALELA_GRADE):
                q = ligar_pontas(q, todas, arvore)
                novas.append(q)
    return novas, gx, gy


def ruas_no_miolo(area, ruas, n_avenidas, rodadas=3, orlas=()):
    """Quarteirão grande demais (o centro a mais de MIOLO tiles da rua, porque
    uma linha da grade caiu perto de uma avenida ou o quarteirão é torto) ganha
    uma rua reta no meio, ligada às ruas dos dois lados (cruzamento com vértice).
    Na orla (`orlas` = [(área, família que fica)]) o limite é MIOLO_ORLA e a rua
    nova é sempre da família que atravessa a faixa (U19: miolo vazio no Leme)."""
    novas = []
    for _ in range(rodadas):
        todas = ruas + novas
        corredor = unary_union([l.buffer(FAIXA_AVENIDA if i < n_avenidas else RECUO - 0.5)
                                for i, l in enumerate(todas)])
        arvore = STRtree(todas)
        achou = False
        for q in poligonos(area.difference(corredor)):
            na_orla = next((fam for reg, fam in orlas if reg.contains(q.representative_point())), None)
            if q.area < (500 if na_orla else 1200):
                continue
            circ = shapely.maximum_inscribed_circle(q, 1.0)
            if circ.length < (MIOLO_ORLA if na_orla else MIOLO):
                continue
            cx, cy = (round(v) for v in circ.coords[0])
            x0, y0, x1, y1 = q.bounds
            if na_orla:
                norte_sul = na_orla == "v"
            else:
                norte_sul = x1 - x0 >= y1 - y0      # largo: rua norte-sul
            if norte_sul:
                L = LineString([(cx, y0 - 20), (cx, y1 + 20)])
            else:                           # comprido: rua leste-oeste
                L = LineString([(x0 - 20, cy), (x1 + 20, cy)])
            pedacos = linhas(L.intersection(q.buffer(RECUO + 1.5)))
            if not pedacos:
                continue
            p = min(pedacos, key=lambda s: s.distance(Point(cx, cy)))
            if p.length < TRECHO_MIN:
                continue
            novas.append(ligar_pontas(p, todas, arvore))
            achou = True
        if not achou:
            break
    return novas


def ligar_tocos(aceitas, outras, terra):
    """Ponta solta de avenida (o resto dela caiu no filtro de paralelas) vai até
    a rua à frente, até LIGAR_TOCO tiles, sem atravessar água."""
    todas = aceitas + outras
    arvore = STRtree(todas)
    seca = terra.buffer(1.0)
    shapely.prepare(seca)
    out = []
    for i, l in enumerate(aceitas):
        cs = list(l.coords)
        for idx in (0, -1):
            p = Point(cs[idx])
            if fixa(cs[idx]):
                continue
            cand = [int(j) for j in arvore.query(p.buffer(LIGAR_TOCO * 1.5)) if j != i]
            q = ligacao(cs, idx, todas, cand, LIGAR_TOCO, seca)
            if q is None:
                continue
            if idx == 0:
                cs.insert(0, (q.x, q.y))
            else:
                cs.append((q.x, q.y))
        out.append(LineString(cs))
    return out


LIGAR_ILHA = 150           # tiles: ilha de ruas solta (ex.: túnel pela mata, U28) liga à rede até esta distância


def morros_proibidos(kit):
    """Círculos (tiles) dos picos do relevo (kit "relevo"."picos", raio_m): rua inventada pelo
    gerador (ligação de ilhas) não passa por eles (usuário, 03/12/2026: uma ligação reta entre a
    Urca e a Praia Vermelha subia o Morro da Urca, ao lado do Pão de Açúcar; carro ali é irreal)."""
    cs = []
    for pk in ((kit.get("relevo") or {}).get("picos") or []):
        x, y = grade.latlon_para_tile_real(pk["lat"], pk["lon"])
        cs.append(Point(x, y).buffer(pk["raio_m"] / grade.METROS_POR_TILE))
    return unary_union(cs) if cs else Polygon()


def ligar_ilhas(linhas, terra, recorte, relatorio, proibido=None):
    """Rede de ruas em pedaços soltos (U28: o túnel real passa por baixo do morro e o
    trecho que sobra na mata não encontra as outras ruas): cada pedaço pequeno ganha
    uma rua reta até o ponto mais perto da rede maior, sem cruzar água. Ponta na
    borda do recorte não conta (a rua continua fora do pedaço). Ligação provisória;
    o túnel de concreto de verdade fica para o acabamento final (plano, Etapa 5)."""
    n = len(linhas)
    arvore = STRtree(linhas)
    pai = list(range(n))

    def raiz(i):
        while pai[i] != i:
            pai[i] = pai[pai[i]]
            i = pai[i]
        return i

    for i, l in enumerate(linhas):
        for j in arvore.query(l.buffer(0.6)):
            if j != i and linhas[j].distance(l) < 0.6:
                pai[raiz(int(j))] = raiz(i)
    comps = {}
    for i in range(n):
        comps.setdefault(raiz(i), []).append(i)
    if len(comps) < 2:
        return []
    comp_len = {r: sum(linhas[i].length for i in m) for r, m in comps.items()}
    principal = max(comp_len, key=comp_len.get)
    seca = terra.buffer(1.0)
    shapely.prepare(seca)
    borda = recorte.exterior
    novas = []
    for r in sorted(comps, key=lambda r: -comp_len[r]):
        if r == principal:
            continue
        pontas = [Point(l.coords[k]) for i in comps[r] for l in [linhas[i]] for k in (0, -1)]
        pontas = [p for p in pontas if p.distance(borda) > TOCO_BORDA]
        if not pontas:
            relatorio.append(("na borda", round(comp_len[r])))
            continue
        melhor = None
        for p in pontas:
            for j in comps[principal]:
                d = linhas[j].distance(p)
                if d < LIGAR_ILHA and (melhor is None or d < melhor[0]):
                    q = linhas[j].interpolate(linhas[j].project(p))
                    seg = LineString([p, q])
                    if seca.contains(seg) and (proibido is None or not proibido.intersects(seg)):
                        melhor = (d, p, q)
        if melhor is None:
            relatorio.append(("sem ligacao", round(comp_len[r])))
            continue
        _d, p, q = melhor
        novas.append(LineString([(p.x, p.y), (q.x, q.y)]))
        relatorio.append(("ligada", round(comp_len[r]), round(_d), (round(p.x), round(p.y))))
        comps[principal] += comps[r]          # já faz parte da rede principal
    return novas


SOBREPOR = 3              # tiles: trecho de rua correndo paralelo a menos disto de outra é a mesma rua desenhada 2 vezes


def sem_sobrepor(linhas_, tipos):
    """Tira os trechos de rua desenhados em cima de outra (U30): as duas pistas da
    Rua Humaitá, ganchos de ligação correndo ao longo de uma avenida, a Rio 450 por
    cima da Rio Branco. A rua que vem antes na lista (avenida mais importante) fica;
    os pedaços que sobram da outra se ligam a ela."""
    out, tps = [], []
    for l, t in zip(linhas_, tipos):
        if not out:
            out.append(l)
            tps.append(t)
            continue
        arv = STRtree(out)
        for q in trechos_novos(l, out, arv, limite=SOBREPOR):
            out.append(ligar_pontas(q, out, arv))
            tps.append(t)
    return out, tps


COLADA = 13              # tiles: rua sem saída a menos disto de outra rua (ao longo) é a mesma rua em dobro
PROLONGAR = 55           # tiles: rua sem saída segue reto até achar outra rua (até 1,5 x isto), só por cidade
RUMO_PICO = 12           # tiles: rua comum sem saída com a ponta a até isto de um pico do relevo sai até o último cruzamento


def resolver_sem_saida(ruas, tipos, n_av, recorte, mata, relatorio, morros=None):
    """U38 (usuário, 08/11/2026: "em Copacabana não temos muitas ruas sem saída, a
    não ser que tenham morros na frente"). Para cada ponta solta de rua comum:
    (a) se o trecho solto corre colado a outra rua (até COLADA tiles quase todo o
    caminho), ele sai: era rua em dobro e tomava o lugar de um lote;
    (b) senão, a rua segue reto até a próxima rua, desde que o caminho não
    atravesse mata (morro); se atravessa, fica como está (rua que acaba no morro,
    a ser mostrada com o Terrain Relief do Viewpoint).
    (c) (7º teste do relevo, 04/12/2026) se o caminho até a próxima rua atravessa um pico do relevo
    (morros), o trecho solto sai até o último cruzamento: era a rua que subia o Morro da Urca para
    ligar à Praia Vermelha e, sem a ligação (K67), não levava a lugar nenhum.
    Avenidas não mudam."""
    from collections import Counter
    borda = recorte.exterior
    usos = Counter(c for l in ruas for c in l.coords)
    arv = STRtree(ruas)
    morro_ = mata.buffer(-1.0)          # a beirada da mata (1 tile) não conta como morro
    shapely.prepare(morro_)
    novas = [list(l.coords) for l in ruas]
    cortadas = prolongadas = morro = no_pico = 0
    for i in range(len(ruas)):
        # avenida, túnel e rodovia (traçado real, D-43) não mudam; rua real moldada sim
        if i < n_av and (tipos[i][0] == "primary" and not tipos[i][2] or TRACADO_REAL.match(tipos[i][2] or "")):
            continue
        for idx in (0, -1):
            cs = novas[i]
            if len(cs) < 2:
                break
            p = cs[idx]
            if usos[p] != 1 or Point(p).distance(borda) <= TOCO_BORDA:
                continue
            seq = cs if idx == 0 else cs[::-1]
            k = next((j for j in range(1, len(seq)) if usos[seq[j]] >= 2), None)
            if k is not None:
                toco = LineString(seq[:k + 1])
                cruz = Point(seq[k])
                outros = [int(j) for j in arv.query(toco.buffer(COLADA)) if j != i]
                amostra = [toco.interpolate(d) for d in np.arange(0, toco.length, 2.0)]
                amostra = [q for q in amostra if q.distance(cruz) > 6]
                if amostra and outros:
                    perto = sum(1 for q in amostra if min(ruas[j].distance(q) for j in outros) < COLADA)
                    if perto >= 0.8 * len(amostra):
                        resto = seq[k:]
                        novas[i] = resto if idx == 0 else resto[::-1]
                        cortadas += 1
                        continue
            cand = [int(j) for j in arv.query(Point(p).buffer(PROLONGAR * 1.5)) if j != i]
            q = ligacao(cs, idx, ruas, cand, PROLONGAR)
            if q is None:
                continue
            if LineString([p, (q.x, q.y)]).intersection(morro_).length > 2:
                if morros is not None and not morros.is_empty and k is not None                         and morros.intersects(LineString([p, (q.x, q.y)])):
                    resto = seq[k:]
                    novas[i] = resto if idx == 0 else resto[::-1]
                    no_pico += 1
                    continue
                morro += 1                        # havia rua à frente, mas o caminho atravessa o morro
                continue
            if idx == 0:
                cs.insert(0, (q.x, q.y))
            else:
                cs.append((q.x, q.y))
            prolongadas += 1
    relatorio.update({"cortadas_coladas": cortadas, "prolongadas": prolongadas, "ficaram_no_morro": morro,
                      "cortadas_no_pico": no_pico})
    out, tps = [], []
    for k, (cs, t) in enumerate(zip(novas, tipos)):
        if len(cs) >= 2 and (k < n_av or LineString(cs).length >= TRECHO_MIN):
            out.append(LineString(cs))
            tps.append(t)
        elif k < n_av:
            out.append(ruas[k])
            tps.append(t)
    return out, tps


def cortar_perto_dos_picos(ruas, tipos, n_av, recorte, morros):
    """7º teste do relevo (04/12/2026): rua comum (não avenida) sem saída com a ponta a até RUMO_PICO
    tiles de um pico do relevo (morros) volta até o último cruzamento; sem cruzamento, some. Era a
    rua da Urca que subia o morro para ligar à Praia Vermelha e, sem a ligação (K67), não levava a
    lugar nenhum. Devolve (ruas, tipos, quantas)."""
    from collections import Counter
    if morros is None or morros.is_empty:
        return ruas, tipos, 0
    borda = recorte.exterior
    usos = Counter(c for l in ruas for c in l.coords)
    out, tps, n = [], [], 0
    for i, (l, tp) in enumerate(zip(ruas, tipos)):
        cs = list(l.coords)
        if i >= n_av:
            for idx in (0, -1):
                if len(cs) < 2:
                    break
                p = cs[idx]
                if usos[p] != 1 or Point(p).distance(borda) <= TOCO_BORDA or morros.distance(Point(p)) > RUMO_PICO:
                    continue
                seq = cs if idx == 0 else cs[::-1]
                k = next((j for j in range(1, len(seq)) if usos[seq[j]] >= 2), None)
                resto = seq[k:] if k is not None else []
                cs = resto if idx == 0 else resto[::-1]
                n += 1
        if len(cs) >= 2 and (i < n_av or LineString(cs).length >= TRECHO_MIN):
            out.append(LineString(cs))
            tps.append(tp)
    return out, tps, n


def aparar_tocos(ruas, tipos, n_av, recorte):
    """Avenida com ponta solta no meio da cidade (sobra do filtro de paralelas:
    o resto dela foi descartado) volta até o último cruzamento; sem cruzamento,
    some. Ponta na borda do recorte fica (a avenida continua fora do pedaço).
    Devolve (ruas, tipos, nº de avenidas, nº de avenidas mexidas)."""
    borda = recorte.exterior
    usos = {}
    for l in ruas:
        for c in l.coords:
            usos[c] = usos.get(c, 0) + 1

    def solta(c):
        return usos[c] == 1 and Point(c).distance(borda) > TOCO_BORDA and not fixa(c)

    def toco_curto(cs, ponta):
        """Índice do último cruzamento antes da ponta solta, se o pedaço solto for
        menor que TOCO_RUA; senão None (rua sem saída de verdade fica)."""
        idx = range(1, len(cs)) if ponta == 0 else range(len(cs) - 2, -1, -1)
        anterior, comp = cs[ponta], 0.0
        for j in idx:
            comp += math.dist(anterior, cs[j])
            anterior = cs[j]
            if comp >= TOCO_RUA:
                return None
            if usos[cs[j]] >= 2:
                return j
        return None

    out, tps, n_novo, mexidas = [], [], 0, 0
    for k, (l, t) in enumerate(zip(ruas, tipos)):
        if k >= n_av:
            # Rua comum: a ponta que passa poucos tiles do último cruzamento é
            # cortada nele (a rua da grade atravessava a Av. Atlântica e "vazava"
            # 5-8 tiles para o lado da praia; usuário, 08/11/2026).
            cs = list(l.coords)
            a, b = 0, len(cs) - 1
            if solta(cs[0]):
                a = toco_curto(cs, 0) or 0
            if solta(cs[-1]):
                b = toco_curto(cs, len(cs) - 1) or b
            if (a, b) != (0, len(cs) - 1):
                mexidas += 1
                if b - a < 1 or LineString(cs[a:b + 1]).length < TRECHO_MIN:
                    continue
                l = LineString(cs[a:b + 1])
            out.append(l)
            tps.append(t)
            continue
        cs = list(l.coords)
        a, b = 0, len(cs) - 1
        if solta(cs[a]):
            a = next((j for j in range(1, len(cs)) if usos[cs[j]] >= 2), None)
        if a is not None and solta(cs[b]):
            b = next((j for j in range(len(cs) - 2, -1, -1) if usos[cs[j]] >= 2), None)
        if a is None or b is None or b - a < 1:
            if l.length >= AVENIDA_SOLTA:     # caminho próprio (ex.: túnel pela mata): fica inteira
                out.append(l)
                tps.append(t)
                n_novo += 1
            else:
                mexidas += 1
            continue
        nova = LineString(cs[a:b + 1])
        if (a, b) != (0, len(cs) - 1):
            mexidas += 1
            if nova.length < TRECHO_MIN:
                continue
        out.append(nova)
        tps.append(t)
        n_novo += 1
    # as avenidas continuam na frente da lista (o corredor delas é mais largo)
    return out, tps, n_novo, mexidas


def com_cruzamentos(ruas):
    """Põe o MESMO vértice nas duas ruas em cada cruzamento: o KnoxMap só vê
    cruzamento onde as linhas dividem um ponto (K15)."""
    coords = [list(l.coords) for l in ruas]
    arvore = STRtree(ruas)
    extra = [[] for _ in ruas]
    for i, a in enumerate(ruas):
        for j in arvore.query(a):
            if j <= i:
                continue
            inter = a.intersection(ruas[j])
            pts = [g for g in getattr(inter, "geoms", [inter]) if g.geom_type == "Point"]
            # pontas encostadas (ligar_pontas): a distância é ~0, mas a interseção pode falhar
            for ponta in (Point(coords[j][0]), Point(coords[j][-1])):
                if a.distance(ponta) < 1e-6:
                    pts.append(ponta)
            for ponta in (Point(coords[i][0]), Point(coords[i][-1])):
                if ruas[j].distance(ponta) < 1e-6:
                    pts.append(ponta)
            for p in pts:
                k = (round(p.x, 4), round(p.y, 4))
                extra[i].append(k)
                extra[j].append(k)
    out = []
    for l, cs, ex in zip(ruas, coords, extra):
        cs = [(round(x, 4), round(y, 4)) for x, y in cs]
        for k in set(ex):
            if k in cs:
                continue
            d = l.project(Point(k))
            acc = 0.0
            for s in range(len(cs) - 1):
                seg = math.dist(cs[s], cs[s + 1])
                if acc + seg >= d - 1e-6:
                    cs.insert(s + 1, k)
                    break
                acc += seg
            else:
                if math.dist(k, cs[0]) < math.dist(k, cs[-1]):
                    cs.insert(0, k)
                else:
                    cs.append(k)
        out.append(LineString(cs))
    return out


def pracas_marcos(ruas, tipos, n_av, kit, relatorio):
    """Prédio-marco no LUGAR REAL, numa praça com rua em volta (kit "predios_marco" com "praca"; ex.: a
    Candelária na Praça Pio X, pedido do usuário em 04/12/2026, D-51). A "caixa" é o prédio; tudo o que
    passa a menos de "afastamento" dela é cortado, e uma rua em volta liga as pontas cortadas. Com "oeste",
    essa avenida faz o lado oeste da praça (a Candelária tem as costas na Av. Rio Branco, onde a Presidente
    Vargas termina) e a rua em volta só tem os lados norte, leste e sul, das duas pontas na avenida."""
    for m in kit.get("predios_marco", []):
        pr = m.get("praca")
        if not pr:
            continue
        x0, y0, x1, y1 = pr["caixa"]
        if pr.get("desvio"):
            ruas, tipos, n_av = _desvio_marco(ruas, tipos, n_av, m, relatorio)
            continue
        d = pr.get("afastamento", 7)
        P = box(x0 - d, y0 - d, x1 + d, y1 + d)
        av = None
        if pr.get("oeste"):
            av = linemerge([l for l, t in zip(ruas, tipos) if t[2] == pr["oeste"]])
            if av.is_empty:
                raise ValueError(f"praça de {m['nome']}: a avenida {pr['oeste']} não está no mapa")

            def x_em(y):
                corte = av.intersection(LineString([(x0 - 80, y), (x0, y)]))
                pts = [g for g in getattr(corte, "geoms", [corte]) if g.geom_type == "Point"]
                if not pts:
                    raise ValueError(f"praça de {m['nome']}: a {pr['oeste']} não passa a oeste em y = {y}")
                return max(p.x for p in pts)
            nx, sx = x_em(y0 - d), x_em(y1 + d)
            trecho = linemerge(av.intersection(box(x0 - 80, y0 - d - 1e-6, x0, y1 + d + 1e-6)))
            folga = min(trecho.distance(box(x0, y0, x1, y1)), 99)
            if trecho.geom_type == "LineString":
                cs = list(trecho.coords)
                if cs[0][1] > cs[-1][1]:
                    cs.reverse()
            else:
                cs = [(nx, y0 - d), (sx, y1 + d)]
            # entre a avenida e o prédio também é praça (o lado oeste da volta é a própria avenida)
            P = P.union(Polygon(cs + [(x0, y1 + d), (x0, y0 - d)]).buffer(0))
            volta = LineString([(nx, y0 - d), (x1 + d, y0 - d), (x1 + d, y1 + d), (sx, y1 + d)])
        else:
            folga = None
            volta = LineString([(x0 - d, y0 - d), (x1 + d, y0 - d), (x1 + d, y1 + d), (x0 - d, y1 + d), (x0 - d, y0 - d)])
        novas_av, novas = [], []
        cortadas = []
        for i, (l, t) in enumerate(zip(ruas, tipos)):
            if av is not None and t[2] == pr["oeste"] or not l.intersects(P):
                (novas_av if i < n_av else novas).append((l, t))
                continue
            cortadas.append(t[2] or t[0])
            for q in linhas(l.difference(P)):
                if q.length < 2:
                    continue
                cs = list(q.coords)
                for k in (0, -1):           # ponta cortada: em cima da rua em volta (ou da avenida do oeste)
                    pt = Point(cs[k])
                    for alvo in (volta, av):
                        if alvo is not None and alvo.distance(pt) < 0.5:
                            cs[k] = tuple(alvo.interpolate(alvo.project(pt)).coords[0])
                            break
                (novas_av if i < n_av else novas).append((LineString(cs), t))
        novas.append((volta, ("residential", 6, pr.get("nome", ""))))
        ruas = [l for l, _t in novas_av] + [l for l, _t in novas]
        tipos = [t for _l, t in novas_av] + [t for _l, t in novas]
        n_av = len(novas_av)
        relatorio[m["nome"]] = {"cortadas": sorted(set(cortadas)), "folga_oeste": None if folga is None else round(folga, 1)}
    return com_cruzamentos(ruas), tipos, n_av


def linha_desvio(pr):
    """O trecho novo de uma avenida desviada em volta de um prédio-marco (kit: praca.desvio)."""
    dv = pr["desvio"]
    return LineString([tuple(dv["de"])] + [tuple(p) for p in dv["pontos"]] + [tuple(dv["ate"])])


def _vertices_do_desvio(ruas, tipos, n_av, dv, longe=14):
    """O desvio foi escrito com os vértices que a avenida tem no Rio piloto. Noutro recorte (o município
    inteiro) a mesma avenida sai cortada noutros pontos, ou com o nome da pista vizinha: aí a avenida que
    passa a até `longe` tiles dos dois pontos ganha os vértices "de" e "ate" no lugar mais perto deles."""
    de, ate = Point(dv["de"]), Point(dv["ate"])
    if any(t[2] == dv["rua"] and min(math.dist(c, dv["de"]) for c in l.coords) < 1.5
           and min(math.dist(c, dv["ate"]) for c in l.coords) < 1.5 for l, t in zip(ruas, tipos)):
        return ruas
    cand = [(max(l.distance(de), l.distance(ate)), i) for i, l in enumerate(ruas[:n_av])]
    d, i = min(cand)
    if d > longe:
        print("desvio: nenhuma avenida perto dos dois pontos; mais perto a", round(d, 1), tipos[i], flush=True)
        return ruas
    l = ruas[i]
    a, b = l.project(de), l.project(ate)
    p, q = (dv["de"], dv["ate"]) if a < b else (dv["ate"], dv["de"])
    a, b = min(a, b), max(a, b)
    cs = [(l.project(Point(c)), c) for c in l.coords]
    novo = [c for d_, c in cs if d_ < a - 1] + [tuple(p), tuple(q)] + [c for d_, c in cs if d_ > b + 1]
    print("desvio:", tipos[i][2], "a", round(d, 1), "tiles ganha os vértices do desvio", flush=True)
    ruas = list(ruas)
    ruas[i] = LineString(novo)
    tipos[i] = (tipos[i][0], tipos[i][1], dv["rua"])
    return ruas


def _desvio_marco(ruas, tipos, n_av, m, relatorio):
    """Usuário (04/12/2026): a praça quadrada com rua em volta ficou "muito quadrada"; a Candelária vai para
    o gramado entre a Av. Rio Branco, a Av. Nilo Peçanha e a avenida da beira da baía, e o espaço é ampliado
    afastando SÓ a avenida da baía (praca.desvio: o trecho entre os vértices "de" e "ate" vira os "pontos",
    contornando o prédio pelo norte e pelo leste com as quinas cortadas). As outras ruas ficam como estão;
    o que passar a menos de "folga_ruas" (6) do prédio é cortado."""
    pr, dv = m["praca"], m["praca"]["desvio"]
    x0, y0, x1, y1 = pr["caixa"]
    caixa = box(x0, y0, x1, y1)
    desvio = linha_desvio(pr)
    ruas = _vertices_do_desvio(ruas, tipos, n_av, dv)
    P = caixa.buffer(pr.get("folga_ruas", 6))     # 6: rua da grade a 4 tiles, paralela ao desvio, saía; quinas redondas: a ponta da Presidente Vargas (7,7 tiles da quina) fica
    novas_av, novas, cortadas = [], [], []
    feito = False
    for i, (l, t) in enumerate(zip(ruas, tipos)):
        destino = novas_av if i < n_av else novas
        cs = list(l.coords)
        if t[2] == dv["rua"] and not feito:
            ia = min(range(len(cs)), key=lambda k: math.dist(cs[k], dv["de"]))
            ib = min(range(len(cs)), key=lambda k: math.dist(cs[k], dv["ate"]))
            if math.dist(cs[ia], dv["de"]) < 1.5 and math.dist(cs[ib], dv["ate"]) < 1.5 and ia != ib:
                pts = [tuple(p) for p in dv["pontos"]]
                if ia > ib:
                    ia, ib, pts = ib, ia, pts[::-1]
                destino.append((LineString(cs[:ia + 1] + pts + cs[ib:]), t))
                feito = True
                continue
        if not l.intersects(P):
            destino.append((l, t))
            continue
        cortadas.append(t[2] or t[0])
        for q in linhas(l.difference(P)):
            cs = list(q.coords)
            soltas = 0
            for k in (0, -1):       # ponta cortada: liga na avenida desviada, se estiver perto
                pt = Point(cs[k])
                if P.exterior.distance(pt) > 0.01:
                    continue
                if desvio.distance(pt) < 4:
                    cs[k] = tuple(desvio.interpolate(desvio.project(pt)).coords[0])
                else:
                    soltas += 1
            # pedaço curto que ficou solto não leva a lugar nenhum (sobrava um toco de 3 tiles na beira da baía)
            if q.length >= 5 and not (soltas and q.length < 25):
                destino.append((LineString(cs), t))
    if not feito:
        raise ValueError(f"desvio de {m['nome']}: a {dv['rua']} não tem os vértices {dv['de']} e {dv['ate']}")
    ruas = [l for l, _t in novas_av] + [l for l, _t in novas]
    tipos = [t for _l, t in novas_av] + [t for _l, t in novas]
    folga = min(l.distance(caixa) for l in ruas)
    relatorio[m["nome"]] = {"desvio": dv["rua"], "cortadas": sorted(set(cortadas)), "rua_mais_perto": round(folga, 1)}
    return ruas, tipos, len(novas_av)


# ---------------------------------------------------------------- lotes
def pontos_reais(dados, kit, recorte):
    lojas, especiais = [], {}
    for t, g in ler_overpass(dados / kit["dados"] / "comercio.json"):
        if g.geom_type != "Point" or not g.within(recorte):
            continue
        p = Point(tiles(g).coords[0])
        a = t.get("amenity")
        if a in ESPECIAIS:
            especiais.setdefault(a, []).append(p)
        else:
            l = loja_de(t)
            if l:
                lojas.append((p, l))
    return lojas, especiais


def espalhar(pontos, minimo):
    escolhidos = []
    for p in pontos:
        if all(p.distance(q) >= minimo for q in escolhidos):
            escolhidos.append(p)
    return escolhidos


LADOS = {"N": (0, -1), "S": (0, 1), "W": (-1, 0), "E": (1, 0)}
# Lojas que viram cópia de uma loja original (D-38; kits/lojas/lojas.json):
# a cópia não gira, então só entram com a rua do lado da porta, num lote maior
# que o prédio (frente x fundo, em tiles). As outras lojas cabem em qualquer lado.
# U47 (29/11/2026): o KnoxMap só usa a planta se ela couber inteira no lote, sem girar
# (`knoxbuild/presets.py: fitting`), e encosta o prédio no canto noroeste. Antes o lote
# da loja era o comum (8 x 10 a 11 x 12) e só de vez em quando o lote maior: no Rio
# piloto saiu 0 cópia de loja. Agora as lojas com cópia ganham uma passada própria
# (como delegacia e quartel), num lote do TAMANHO EXATO da planta, com a frente
# inteira na rua. shop -> [(lado da rua, frente, fundo)], na ordem de preferência:
# Pharmahug 14 x 19 (rua a oeste), "RSB Farmacia" 8 x 12 (N/S, kits/lojas/plantas),
# mercado 52_8 11 x 14 (rua ao sul), loja de armas 13 x 13 (oeste) ou a nossa 8 x 12.
COPIAS_LOJA = {"chemist": [("W", 19, 14), ("S", 8, 12), ("N", 8, 12)],
               "convenience": [("S", 11, 14)],
               "weapons": [("W", 13, 13), ("S", 8, 12), ("N", 8, 12)]}
COPIA_LOJA_ENTRE = {"chemist": 110, "convenience": 110, "weapons": 220}   # tiles entre duas do mesmo tipo
# Serviços especiais com cópia do mapa original (U22): tipo -> (lado da rua, frente, fundo).
# Se a cópia não couber no quarteirão, o serviço sai no tamanho do ESPECIAIS (gerador do KnoxMap).
# O KnoxMap encosta a cópia no canto noroeste do lote: o lado da rua tem de ter
# exatamente o tamanho do prédio, senão a sobra fica entre o prédio e a rua (usuário,
# 08/11/2026: delegacia e quartel longe da calçada). Frente: lado da porta, conferido
# no render do Knox County (a delegacia 9_54 dá para leste; o quartel 23_20, para o sul).
# Lista: uma cópia por lado da rua (a cópia não gira), na ordem de preferência.
# Delegacias: a 9_54 com estacionamento (leste, a aprovada pelo usuário) e, para
# os outros lados, as do Knox County com a rua ao sul (46_26), ao norte (7_23) e
# a oeste (41_40), medidas pelo lado da rua no mapa original. 2 tiles de folga no
# comprimento (o KnoxMap apara o lote onde encosta em rua, K36).
COPIAS_ESP = {"police": [("E", 29, 14), ("S", 28, 23), ("N", 28, 21), ("W", 25, 36)],
              "fire": [("S", 26, 20)]}
# U41: saída do estacionamento das cópias, por (tipo, lado). "frente": 1º e último tile
# da frente que têm de dar direto para a rua (antes bastava a quina do lote encostar na
# rua, e saía uma casa entre o estacionamento e a rua). "rampa": linhas (ou colunas) onde
# o asfalto do estacionamento chega à borda do prédio, e "fundo": largura do prédio
# copiado; depois de compilar, `saidas.py` abre ali uma entrada de asfalto até a pista
# (usuário, 29/11/2026: a saída tem de dar na RUA, não na calçada). A delegacia 9_54 com
# entorno (13 x 29, rua a leste): estacionamento nas linhas 13 a 28, asfalto até a borda
# leste nas linhas 14 a 18 (conferido no .tbx).
SAIDA_COPIA = {("police", "E"): {"frente": (13, 28), "rampa": (14, 18), "fundo": 13}}
PRACA_MIN = 30              # tiles²: sobra da orla menor que isto fica de grama
PARQUE_MIN = 250           # tiles²: sobra maior que isto vira parque (menor: praça calçada)
VAO_COPIA = 3              # tiles livres em volta de uma cópia (a delegacia colada no vizinho virava um prédio só)


class Quarteirao:
    """Um quarteirão em tiles inteiros: onde cabe lote (M), quais tiles têm a
    rua logo ao lado em cada direção (F) e o que já está ocupado (occ)."""

    def __init__(self, q, corredor):
        x0, y0, x1, y1 = q.bounds
        self.x0, self.y0 = math.floor(x0), math.floor(y0)
        W, H = math.ceil(x1) - self.x0, math.ceil(y1) - self.y0
        xs, ys = np.meshgrid(np.arange(W) + self.x0 + 0.5, np.arange(H) + self.y0 + 0.5)
        self.M = shapely.contains_xy(q, xs, ys)
        self.F = {}
        for k, (dx, dy) in LADOS.items():
            perto = np.zeros_like(self.M)
            for passo in (1, 2):
                perto |= shapely.contains_xy(corredor, xs + dx * passo, ys + dy * passo)
            self.F[k] = self.M & perto
        self.occ = np.zeros_like(self.M)
        self._frentes = {}

    def retangulo(self, lado, r, c, frente, fundo, para_tras=False):
        """Lote com a frente no tile (r, c), virado para a rua do `lado`. A frente
        cresce para a direita (N/S) ou para baixo (W/E); com `para_tras`, para o
        outro lado: numa avenida diagonal em degraus, só um dos dois cabe (U19:
        sem isso, a orla de Copacabana, que desce para a esquerda, ficava vazia)."""
        if lado in ("N", "S"):
            r0 = r if lado == "N" else r - fundo + 1
            return r0, (c - frente + 1 if para_tras else c), fundo, frente
        c0 = c if lado == "W" else c - fundo + 1
        return (r - frente + 1 if para_tras else r), c0, frente, fundo

    def encaixe(self, lado, r, c, frente, fundo):
        """O retângulo que cabe com a frente no tile (r, c), ou None."""
        for tras in (False, True):
            ret = self.retangulo(lado, r, c, frente, fundo, tras)
            if self.cabe(lado, *ret):
                return ret
        return None

    def cabe(self, lado, r0, c0, h, w):
        if r0 < 0 or c0 < 0 or r0 + h > self.M.shape[0] or c0 + w > self.M.shape[1]:
            return False
        if not self.M[r0:r0 + h, c0:c0 + w].all() or self.occ[r0:r0 + h, c0:c0 + w].any():
            return False
        # a frente encosta na rua (numa avenida diagonal, só a quina do lote
        # encosta: os lotes ficam em degraus, sempre alinhados ao grid, U2)
        if lado == "N":
            linha = self.F["N"][r0, c0:c0 + w]
        elif lado == "S":
            linha = self.F["S"][r0 + h - 1, c0:c0 + w]
        elif lado == "W":
            linha = self.F["W"][r0:r0 + h, c0]
        else:
            linha = self.F["E"][r0:r0 + h, c0 + w - 1]
        return bool(linha.any())

    def frente_na_rua(self, lado, r0, c0, h, w, i0=0, i1=None):
        """Todos os tiles da frente, do i0 ao i1 (contados de norte ou oeste), dão
        para a rua? (cópias: a porta e a saída do estacionamento não podem dar para
        o vizinho; U41, U47)."""
        if lado in ("N", "S"):
            linha = self.F[lado][r0 if lado == "N" else r0 + h - 1, c0:c0 + w]
        else:
            linha = self.F[lado][r0:r0 + h, c0 if lado == "W" else c0 + w - 1]
        linha = linha[i0:(len(linha) if i1 is None else i1 + 1)]
        return bool(len(linha)) and bool(linha.all())

    def ocupar(self, r0, c0, h, w, vao=1):
        self.occ[max(0, r0 - vao):r0 + h + vao, max(0, c0 - vao):c0 + w + vao] = True

    def caixa(self, r0, c0, h, w):
        return box(self.x0 + c0, self.y0 + r0, self.x0 + c0 + w, self.y0 + r0 + h)

    def frentes(self, lado):
        """Tiles de frente para a rua do `lado`, na ordem em que os lotes se encaixam."""
        if lado in self._frentes:           # a conta não muda (só `occ` muda) e era refeita milhares de vezes
            return self._frentes[lado]
        rs, cs = np.nonzero(self.F[lado])
        if lado == "N":
            ordem = np.lexsort((cs, rs))
        elif lado == "S":
            ordem = np.lexsort((cs, -rs))
        elif lado == "W":
            ordem = np.lexsort((rs, cs))
        else:
            ordem = np.lexsort((rs, -cs))
        self._frentes[lado] = [(int(rs[i]), int(cs[i])) for i in ordem]
        return self._frentes[lado]


# D-55 (28/12/2026): lojas brasileiras desenhadas à mão (comercio_tbx.py). De que lado fica a rua
# de lado do prédio de esquina: "_d" = à direita de quem olha da rua para a loja, "_e" = à esquerda.
ESQUINA_BR = {"S": {"d": "E", "e": "W"}, "N": {"d": "W", "e": "E"},
              "E": {"d": "N", "e": "S"}, "W": {"d": "S", "e": "N"}}
IGUAIS_BR = 45             # tiles entre duas lojas com a mesma planta, se o kit não disser


class ComercioBR:
    """Escolhe a loja brasileira para uma vaga (kit "comercio_br"; D-55).

    "plantas": {chave do lojas.json: {"frente", "fundo", "tipos": [shop= ou tipo do KnoxMap],
                "esquina": usa as versões _d/_e, "entre": distância mínima entre duas iguais,
                "enche": true = serve também para a loja sem ponto real (cantos da orla)}}
    "perto_real": {tipo: distância mínima entre duas} = tipos com passada própria, antes das casas."""

    def __init__(self, kit):
        cfg = kit.get("comercio_br") or {}
        self.plantas = cfg.get("plantas") or {}
        self.perto_real = cfg.get("perto_real") or {}
        self.postas = {}            # chave -> centros

    @staticmethod
    def tipo(kind, tags):
        return (tags or {}).get("shop") or kind

    def serve(self, tipo):
        """Plantas do tipo (None = loja sem ponto real), da maior para a menor."""
        ps = [(ch, p) for ch, p in self.plantas.items() if (tipo in p["tipos"] if tipo else p.get("enche"))]
        return sorted(ps, key=lambda cp: -cp[1]["frente"] * cp[1]["fundo"])

    def achar(self, B, lado, r, c, tipo, sorte=None, exceto=()):
        """(chave com a versão de esquina, retângulo, chave do kit) que cabe com a frente em (r, c), ou None."""
        ps = [cp for cp in self.serve(tipo) if cp[0] not in exceto]
        if sorte:                   # plantas do mesmo tamanho: ordem sorteada
            ps.sort(key=lambda cp: (-cp[1]["frente"] * cp[1]["fundo"], sorte.random()))
        for ch, p in ps:
            for tras in (False, True):
                ret = B.retangulo(lado, r, c, p["frente"], p["fundo"], tras)
                # a cópia não gira e tem porta e vitrine na frente: a frente inteira na rua
                if not B.cabe(lado, *ret) or not B.frente_na_rua(lado, *ret):
                    continue
                centro = B.caixa(*ret).centroid
                if any(centro.distance(q) < p.get("entre", IGUAIS_BR) for q in self.postas.get(ch, [])):
                    continue
                if not p.get("esquina"):
                    return ch, ret, ch
                for v, outro in ESQUINA_BR[lado].items():
                    if B.frente_na_rua(outro, *ret):
                        return f"{ch}_{v}", ret, ch
        return None

    def por(self, B, achado, lado, kind, tags, registrar):
        chave, ret, ch = achado
        lote = B.caixa(*ret)
        self.postas.setdefault(ch, []).append(lote.centroid)
        B.ocupar(*ret, vao=2)       # cópia: não colar no vizinho (K35)
        registrar(kind, lote, {**(tags or {}), "rsb_copia": chave, "rsb_frente": lado},
                  self.plantas[ch].get("andares", 1), "lojas")


def lotes(livre, corredor, ruas, bairro_de, kit, lojas, especiais, rnd, orla=None, classe_de=None):
    """Lotes encostados nas ruas, contornando cada quarteirão (frente para a rua
    de cima, de baixo e dos lados), com 1 tile de vão entre eles; o miolo fica
    de quintal. Serviços especiais primeiro, perto do lugar real."""
    shapely.prepare(corredor)
    resumo ={"casas": 0, "predios": 0, "lojas": 0, "especiais": {}, "copias": {}}
    out = []
    usados = set()
    br_com = ComercioBR(kit) if kit.get("comercio_br") else None
    arv_lojas = STRtree([p for p, _ in lojas]) if lojas else None
    quarteiroes = [p for p in poligonos(livre) if p.area >= 60]
    Q = [Quarteirao(q, corredor) for q in quarteiroes]
    centros = STRtree([q.centroid for q in quarteiroes])
    # (U47: a "rua mais perto" do K32 saiu; a cópia leva `rsb_frente` e a frente
    # inteira do lote tem de dar para a rua desse lado)

    def registrar(kind, lote, tags, andares, chave):
        t = dict(tags or {})
        t["building:levels"] = str(andares)
        out.append((kind, lote, t))
        if chave == "posto":
            out.append(("fuel", lote.centroid, None))
        if chave in ("casas", "predios", "lojas"):
            resumo[chave] += 1
        else:
            resumo["especiais"][chave] = resumo["especiais"].get(chave, 0) + 1

    # 0) Prédios-marco desenhados (kit "predios_marco", ex.: o hotel inspirado no
    #    Copacabana Palace): no quarteirão mais perto do lugar real, com a rua do lado
    #    de uma das frentes que o prédio tem (a cópia não gira).
    resumo["marcos"] = {}
    marcos_feitos = []      # (tipo, centro): um marco-igreja conta como a igreja do bairro (sem genérica ao lado)
    for m in kit.get("predios_marco", []):
        if m.get("praca"):      # no lugar real, na praça aberta por pracas_marcos (sem procurar lote)
            x0, y0, x1, y1 = m["praca"]["caixa"]
            lado = next(iter(m["frentes"]))
            lote = box(x0, y0, x1, y1)
            for B in Q:
                if B.caixa(0, 0, *B.M.shape).intersects(lote):
                    r0, c0 = y0 - B.y0, x0 - B.x0
                    B.ocupar(max(r0, 0), max(c0, 0), y1 - y0 + min(r0, 0), x1 - x0 + min(c0, 0), vao=VAO_COPIA)
            registrar(m.get("tipo", "hotel"), lote,
                      {"rsb_copia": m["chave"], "rsb_frente": lado, "name": m["nome"],
                       **({"rsb_legenda": m["legenda"]} if m.get("legenda") else {})}, m["andares"], "marco")
            resumo["marcos"][m["nome"]] = [lado, [x0, y0, x1, y1]]
            marcos_feitos.append((m.get("legenda") or m.get("tipo", "hotel"), lote.centroid))
            continue
        p = Point(grade.latlon_para_tile(m["lat"], m["lon"]))
        cand = []
        for k in centros.query(p.buffer(m.get("raio", 60))):     # perto do lugar real, não no bairro vizinho
            B = Q[k]
            for lado in m["frentes"]:
                cand += [(math.dist((B.x0 + c, B.y0 + r), (p.x, p.y)), int(k), lado, r, c) for r, c in B.frentes(lado)]
        resumo["marcos"][m["nome"]] = None
        if m.get("sondar"):     # só para achar o maior prédio que cabe ali (ajuste do kit)
            caber = {}
            for lado in m["frentes"]:
                for fr in range(50, 15, -2):
                    for fu in (46, 42, 38, 34, 30, 26, 22, 18, 16, 14):
                        if any(Q[k].encaixe(lado, r, c, fr, fu) for _d, k, ld, r, c in cand if ld == lado):
                            caber.setdefault(lado, []).append((fr, fu))
                            break
            print("marco", m["nome"], "cabe (frente, fundo):", {l: v[:4] for l, v in caber.items()}, flush=True)
        for _d, k, lado, r, c in sorted(cand):
            fr, fu = m["frentes"][lado]
            ret = Q[k].encaixe(lado, r, c, fr, fu)
            if ret:
                Q[k].ocupar(*ret, vao=VAO_COPIA)
                registrar(m.get("tipo", "hotel"), Q[k].caixa(*ret),
                          {"rsb_copia": m["chave"], "rsb_frente": lado, "name": m["nome"],
                           **({"rsb_legenda": m["legenda"]} if m.get("legenda") else {})}, m["andares"], "marco")
                resumo["marcos"][m["nome"]] = [lado, [round(v) for v in Q[k].caixa(*ret).bounds]]
                marcos_feitos.append((m.get("legenda") or m.get("tipo", "hotel"), Q[k].caixa(*ret).centroid))
                break

    # 1) Serviços especiais, no quarteirão mais perto do ponto real. Mesmo tipo
    #    (escola e faculdade, hospital e clínica) conta junto, e dois serviços
    #    quaisquer ficam a ESPECIAL_ENTRE tiles: em Copacabana, hospital, delegacia
    #    e igreja caíam no mesmo quarteirão da orla e tiravam o lugar dos prédios (U19).
    por_tipo = {}
    for a, pts in especiais.items():
        por_tipo.setdefault(ESPECIAIS[a], []).extend(pts)
    postos_esp = []
    prioridade = ["police", "hospital", "fire", "fuel", "school", "church"]   # o mais raro e útil primeiro
    for (tipo, w, d, minimo), pts in sorted(por_tipo.items(), key=lambda kv: prioridade.index(kv[0][0])):
        for p in espalhar(pts, minimo):
            if any(p.distance(q) < ESPECIAL_ENTRE for q in postos_esp):
                continue
            if any(t == tipo and p.distance(q) < minimo for t, q in marcos_feitos):
                continue
            postos_esp.append(p)
            feito = False
            # U19: a faixa da orla é do paredão de prédios; o serviço vai para o
            # quarteirão mais perto fora dela (posto de gasolina também)
            perto = [k for k in centros.query(p.buffer(80))
                     if orla is None or orla.is_empty or not orla.contains(quarteiroes[k].representative_point())]
            # 1ª volta: a cópia do mapa original (só com a rua do lado da frente dela),
            # em QUALQUER quarteirão perto; só depois o tamanho comum do ESPECIAIS
            # (gerador do KnoxMap). Antes a genérica entrava no quarteirão mais perto
            # antes de a cópia ser tentada no 2º (U41: com a saída livre, 0 cópia).
            voltas = list(COPIAS_ESP.get(tipo, []))
            for copia in voltas + [None]:
                for k in sorted(perto, key=lambda k: quarteiroes[k].distance(p)):
                    B = Q[k]
                    cand = [(math.dist((B.x0 + c, B.y0 + r), (p.x, p.y)), lado, r, c)
                            for lado in LADOS for r, c in B.frentes(lado)]
                    for _d, lado, r, c in sorted(cand):
                        if copia:
                            if copia[0] != lado:
                                continue
                            ret = B.encaixe(lado, r, c, copia[1], copia[2])
                            saida = SAIDA_COPIA.get((tipo, lado))
                            if ret and saida and not B.frente_na_rua(lado, *ret, *saida["frente"]):
                                ret = None      # U41: a saída do estacionamento daria no vizinho
                            if ret and saida:
                                # U41: entrada de carro do estacionamento até a pista (saidas.py)
                                cx0, cy0, _cx1, _cy1 = B.caixa(*ret).bounds
                                resumo.setdefault("saidas", []).append(
                                    {"lado": lado, "x0": int(cx0), "y0": int(cy0),
                                     "rampa": list(saida["rampa"]), "fundo": saida["fundo"]})
                        else:
                            ret = B.encaixe(lado, r, c, w, d)
                        if ret:
                            B.ocupar(*ret, vao=VAO_COPIA if copia else (kit.get("folga_igreja", 1) if tipo == "church" else 1))
                            lote = B.caixa(*ret)
                            if tipo == "fuel":
                                registrar("shop", lote, {"name": "Posto"}, 1, "posto")
                            else:
                                registrar(tipo, lote, {"rsb_copia": tipo, "rsb_frente": lado} if copia else None, 1, tipo)
                            if copia:
                                chave = f"{tipo}_{lado}"
                                resumo["copias"][chave] = resumo["copias"].get(chave, 0) + 1
                            feito = True
                            break
                    if feito:
                        break
                if feito:
                    break

    # 1a) D-55: lojas brasileiras perto do ponto real, com a rua de qualquer lado. Roda dentro da 1b,
    #     depois das cópias que não têm brasileira (farmácia) e antes das que têm: a cópia do jogo do
    #     mesmo tipo só entra onde a brasileira não coube.
    lojas_q = {}                    # quarteirão -> lojas brasileiras já postas (descontam da cota)
    feitos_br = {}                  # tipo -> pontos reais atendidos

    def passada_br():
        for tipo, minimo in br_com.perto_real.items():
            feitos = feitos_br.setdefault(tipo, [])
            for i, (p, (kind, tags)) in enumerate(lojas):
                if br_com.tipo(kind, tags) != tipo or any(p.distance(q) < minimo for q in feitos):
                    continue
                cand = []
                for k in centros.query(p.buffer(60)):
                    if orla is not None and not orla.is_empty and orla.contains(quarteiroes[k].representative_point()):
                        continue            # a faixa da orla é do paredão de prédios (U19)
                    if bairro_de(quarteiroes[k].centroid) == "favela":
                        continue
                    for lado in LADOS:
                        for r, c in Q[k].frentes(lado):
                            d = math.dist((Q[k].x0 + c, Q[k].y0 + r), (p.x, p.y))
                            if d <= 60 and not Q[k].occ[r, c]:
                                cand.append((d, int(k), lado, r, c))
                for _d, k, lado, r, c in sorted(cand):
                    achado = br_com.achar(Q[k], lado, r, c, tipo)
                    if achado:
                        br_com.por(Q[k], achado, lado, kind, tags, registrar)
                        feitos.append(p)
                        usados.add(i)
                        lojas_q[k] = lojas_q.get(k, 0) + 1
                        break

    # 1b) U47: lojas com cópia (farmácia, mercado, armas), perto do ponto real, num lote
    #     do tamanho exato da planta, com a frente inteira dando para a rua do lado da
    #     porta dela. Fora da faixa da orla (é do paredão de prédios, U19).
    resumo["lojas_copia_sem_lugar"] = {}
    por_loja = {}
    for i, (p, (kind, tags)) in enumerate(lojas):
        shop = (tags or {}).get("shop")
        if shop in COPIAS_LOJA:
            por_loja.setdefault(shop, []).append((p, i, kind, tags))
    ordem_1b = list(por_loja.items())
    if br_com:
        ordem_1b = ([sp for sp in ordem_1b if sp[0] not in br_com.perto_real] + [(None, None)]
                    + [sp for sp in ordem_1b if sp[0] in br_com.perto_real])
    for shop, pts in ordem_1b:
        if shop is None:
            passada_br()
            continue
        feitos = list(feitos_br.get(shop, []))
        for p, i, kind, tags in pts:
            if any(p.distance(q) < COPIA_LOJA_ENTRE[shop] for q in feitos):
                continue
            perto = [k for k in centros.query(p.buffer(60))
                     if orla is None or orla.is_empty or not orla.contains(quarteiroes[k].representative_point())]
            achou = None
            for lado, fr, fu in COPIAS_LOJA[shop]:          # na ordem de preferência das plantas
                cand = sorted((math.dist((Q[k].x0 + c, Q[k].y0 + r), (p.x, p.y)), k, r, c)
                              for k in perto for r, c in Q[k].frentes(lado))
                for d, k, r, c in cand:
                    if d > 60:
                        break
                    ret = Q[k].encaixe(lado, r, c, fr, fu)
                    if ret and Q[k].frente_na_rua(lado, *ret):
                        achou = (k, lado, ret)
                        break
                if achou:
                    break
            if not achou:
                continue
            k, lado, ret = achou
            feitos.append(p)
            Q[k].ocupar(*ret, vao=VAO_COPIA)
            usados.add(i)
            registrar(kind, Q[k].caixa(*ret), {**(tags or {}), "rsb_frente": lado}, 1, "lojas")
            chave = f"{shop}_{lado}"
            resumo["copias"][chave] = resumo["copias"].get(chave, 0) + 1
        resumo["lojas_copia_sem_lugar"][shop] = len(espalhar([p for p, *_r in pts], COPIA_LOJA_ENTRE[shop])) - len(feitos)

    # 2) O resto, em duas passadas por quarteirão (U19): primeiro só lojas e
    #    prédios, pela mistura do bairro (o lote grande raramente cabe no primeiro
    #    tile tentado, e a casa pegava o lugar); depois as casas no que sobrou.
    base = rnd.getrandbits(32)
    for k, (q, B) in enumerate(zip(quarteiroes, Q)):
        # U26: sorteio próprio de cada quarteirão (semente pela posição dele), para uma
        # mudança de rua num canto do mapa não embaralhar os prédios do resto
        rnd = random.Random(f"{base}:{round(q.centroid.x / 4)}:{round(q.centroid.y / 4)}")
        mix = kit["mistura"].get(bairro_de(q.centroid), kit["mistura"]["misto"])
        pl, pp, _pc = mix["lote"]
        # Cota da 1ª passada: lotes que cabem no quarteirão (tiles de frente,
        # que vêm em 2 fileiras e contam a quina duas vezes) x mistura.
        n_est = sum(int(B.F[l].sum()) for l in LADOS) / 2 / 18   # calibrado no Rio piloto
        cota = {"loja": round(pl * n_est), "predio": round(pp * n_est)}
        if br_com:
            cota["loja"] = max(0, cota["loja"] - lojas_q.get(k, 0))
        for passada, lado in [(1, l) for l in ("N", "S", "W", "E")] + [(2, l) for l in ("N", "S", "W", "E")]:
            for r, c in B.frentes(lado):
                if B.occ[r, c]:
                    continue
                x = rnd.random() if passada == 1 else 1.0
                if passada == 1 and (x >= pl + pp or cota["loja" if x < pl else "predio"] <= 0):
                    continue                      # este tile fica para as casas
                tentativas = []
                if x < pl and arv_lojas is not None:
                    # a loja real mais perto que caiba deste lado da rua
                    p = Point(B.x0 + c, B.y0 + r)
                    if br_com:
                        # D-55: a loja real mais perto que tenha planta brasileira que caiba aqui
                        sorte = random.Random(f"{base}:lj:{k}:{lado}:{r}:{c}")
                        vistos, achado = set(), None
                        for idx in sorted(arv_lojas.query(p.buffer(40)), key=lambda i: lojas[i][0].distance(p)):
                            kind, tags = lojas[idx][1]
                            tipo = br_com.tipo(kind, tags)
                            if idx in usados or tipo in vistos:
                                continue
                            vistos.add(tipo)
                            achado = br_com.achar(B, lado, r, c, tipo, sorte)
                            if achado:
                                break
                        if achado:
                            br_com.por(B, achado, lado, kind, tags, registrar)
                            usados.add(int(idx))
                            cota["loja"] -= 1
                            continue
                    for idx in sorted(arv_lojas.query(p.buffer(40)), key=lambda i: lojas[i][0].distance(p)):
                        if idx in usados:
                            continue
                        kind, tags = lojas[idx][1]
                        if (tags or {}).get("shop") in COPIAS_LOJA:
                            continue      # U47: farmácia, mercado e armas só na passada 1b, como cópia
                        # tamanho flexível: encolhe antes de dar a vez a uma casa
                        for fr, fu in ((rnd.randint(8, 11), 12), (8, 10)):
                            tentativas.append(("loja", int(idx), kind, tags, fr, fu, 1))
                        break
                elif x < pl + pp:
                    andares = rnd.randint(*mix["andares"])
                    # tamanho do prédio por bairro (U19: na orla, prédios maiores
                    # fazem o "paredão"; o espaço não dá para muitos prédios a 1:15)
                    fr = rnd.randint(*mix.get("predio_frente", [10, 14]))
                    fu_max = mix.get("predio_fundo", 14)
                    # U4 (04/12/2026): parte dos prédios sai como o prédio brasileiro desenhado à mão
                    # (predio_br_tbx.py: portaria, apartamento de 1 quarto por andar), no lugar da
                    # torre pequena do KnoxMap, que só tinha quitinete sem cama. Sorteio à parte,
                    # para não mexer no resto do quarteirão.
                    br = kit.get("predio_br")
                    a_br = max([a for a in br["andares"] if a <= andares] or [min(br["andares"])]) if br else 0
                    apto_br = ("predio", None, "apartments",
                               {"rsb_copia": f"apto_br_{a_br}", "rsb_frente": lado}, 10, 11, a_br)
                    if br and random.Random(f"{base}:br:{k}:{lado}:{r}:{c}").random() < br.get("chance", 0.5):
                        tentativas.append(apto_br)
                    # U4 (06/12/2026): a torre do KnoxMap de 11 ou menos de largura (10 x 11, 10 x 14,
                    # 11 x 10) só tem quitinete, sem quarto nem cama, mesmo com loja embaixo; de 12 para
                    # cima (ou 11 x 14) já vem com quarto. Onde só caberia a pequena, sai o prédio
                    # brasileiro de 10 x 11, que tem quarto com cama.
                    for f, fu in ((fr, fu_max), (fr, 12), (min(fr, 14), 12), (10, 11)):
                        if br and not (f >= 12 or (f >= 11 and fu >= 14)):
                            if apto_br not in tentativas:
                                tentativas.append(apto_br)
                            continue
                        tentativas.append(("predio", None, "apartments", None, f, fu, andares))
                # casa (só na 2ª passada): se a sorteada não couber, a menor
                # casa (7 x 8) ainda tenta no mesmo lugar
                if passada == 2 and mix.get("favela"):
                    # quadra de favela (favela_tbx.py): da maior à menor que couber, variante sorteada
                    sorte = random.Random(f"{base}:fav:{k}:{lado}:{r}:{c}")
                    for fw, fh in ((12, 12), (10, 10), (8, 10), (6, 8)):
                        tentativas.append(("casa", None, "house",
                                           {"rsb_copia": f"favela_{fw}x{fh}_{sorte.randrange(6)}",
                                            "rsb_frente": lado, "rsb_favela": "1"}, fw, fh, 1))
                elif passada == 2 and mix.get("sem_casas"):
                    # Bairro sem casas (orla de Copacabana, Ipanema e Leblon; usuário,
                    # 08/11/2026: "não seria fidedigno"): o lote que sobra vira prédio
                    # baixo ou comércio de rua (lanchonete, loja), do pequeno ao mínimo.
                    fr, fu = rnd.randint(9, 12), rnd.randint(10, 12)
                    pequeno = [("predio", None, "apartments", None, fr, fu, rnd.randint(*mix.get("andares_pequeno", [4, 8]))),
                               ("loja", None, rnd.choice(("restaurant", "cafe", "shop")), None, rnd.randint(8, 10), 10, 1)]
                    br = kit.get("predio_br")
                    if br and fr < 12:
                        # U4 (06/12/2026): torre do KnoxMap estreita = quitinete sem cama; sai o prédio
                        # brasileiro de 10 x 11 (mesmos sorteios do rnd, para o resto não mudar)
                        a_br = max([a for a in br["andares"] if a <= pequeno[0][6]] or [min(br["andares"])])
                        pequeno[0] = ("predio", None, "apartments",
                                      {"rsb_copia": f"apto_br_{a_br}", "rsb_frente": lado}, 10, 11, a_br)
                    rnd.shuffle(pequeno)
                    tentativas += pequeno
                    a_pal = rnd.randint(3, 5)
                    pal = kit.get("palito_br")
                    if pal:
                        # U4/U37 (06/12/2026): o prédio estreito do KnoxMap (8 x 9) saía muitas vezes sem
                        # quarto nem cama; sai o palito brasileiro (palito_br_tbx.py), 1 quarto e sala por andar
                        a_p = max([a for a in pal["andares"] if a <= a_pal] or [min(pal["andares"])])
                        tentativas.append(("predio", None, "apartments",
                                           {"rsb_copia": f"palito_br_{a_p}", "rsb_frente": lado}, 8, 9, a_p))
                    else:
                        tentativas.append(("predio", None, "apartments", None, 8, 9, a_pal))
                    tentativas.append(("loja", None, "restaurant", None, 7, 8, 1))
                elif passada == 2:
                    andares_casa = rnd.choice((1, 1, 2))
                    # D-16 (04/12/2026): parte das casas sai como a casa brasileira desenhada à
                    # mão (casa_br_tbx.py: muro, portão, garagem descoberta, laje), no lugar da
                    # casa americana do KnoxMap. Sorteio à parte, como o do prédio.
                    cb = kit.get("casa_br")
                    sorte = random.Random(f"{base}:cb:{k}:{lado}:{r}:{c}")
                    # Classes do Rio (pedido do usuário, 04/12/2026): a classe do bairro escolhe a
                    # casa: sobrado com suíte e dependência de empregada no bairro rico, casa térrea
                    # com muro no médio, casa simples e casinhas coladas de autoconstrução no pobre.
                    cc = (kit.get("casas_classe") or {}).get(classe_de(q.centroid) if classe_de else "media")
                    if cc:
                        if sorte.random() < cc.get("chance", 0.6):
                            # casinhas coladas de favela só no morro (círculos de favela do kit), não
                            # nos bairros pobres planos (usuário, 05/12/2026: "só colocar favelas onde
                            # realmente tem relevo/morro"); ali sai a casa popular (casa_br p01..p08)
                            if sorte.random() < cc.get("favela", 0.0) and bairro_de(q.centroid) == "favela":
                                for fw, fh in ((10, 10), (8, 10)):
                                    tentativas.append(("casa", None, "house",
                                                       {"rsb_copia": f"favela_{fw}x{fh}_{sorte.randrange(6)}",
                                                        "rsb_frente": lado, "rsb_favela": "1"}, fw, fh, 1))
                            for nome_c, variantes, fw, fh, and_c in cc["tentativas"]:
                                tentativas.append(("casa", None, "house",
                                                   {"rsb_copia": f"{nome_c}_{sorte.choice(variantes)}",
                                                    "rsb_frente": lado}, fw, fh, and_c))
                    elif cb and sorte.random() < cb.get("chance", 0.5):
                        tentativas.append(("casa", None, "house",
                                           {"rsb_copia": f"casa_br_{sorte.choice(cb['variantes'])}",
                                            "rsb_frente": lado}, 8, 10, 1))
                    # K81 (05/12/2026): casa sem cama não pode. Onde a casa de 8 x 10 não cabe, a
                    # casinha popular de 7 x 8 (casa_br_tbx.montar_casinha) vem antes da casinha do
                    # KnoxMap, que nesse tamanho muitas vezes saía sem quarto nem cama.
                    if cc or cb:
                        tentativas.append(("casa", None, "house",
                                           {"rsb_copia": f"casinha_c{sorte.randrange(1, 9):02d}",
                                            "rsb_frente": lado}, 7, 8, 1))
                    tentativas.append(("casa", None, "house", None, rnd.randint(8, 9), rnd.randint(9, 10), andares_casa))
                for tipo, idx, kind, tags, fr, fu, andares in tentativas:
                    if br_com and tipo == "loja" and idx is None:
                        # D-55: loja sem ponto real (orla): a brasileira que couber aqui, antes da do KnoxMap
                        achado = br_com.achar(B, lado, r, c, None, random.Random(f"{base}:lj:{k}:{lado}:{r}:{c}"))
                        if achado:
                            br_com.por(B, achado, lado, br_com.plantas[achado[2]].get("kind", "shop"), None, registrar)
                            break
                    ret = B.encaixe(lado, r, c, fr, fu)
                    if not ret:
                        continue
                    lote = B.caixa(*ret)
                    # cópia: não colar no vizinho (K35); a favela é colada (vão de 1)
                    t_ = tags or {}
                    B.ocupar(*ret, vao=2 if t_.get("rsb_copia") and not t_.get("rsb_favela")
                             else (kit.get("vao_favela", 1) if t_.get("rsb_favela") else 1))
                    if tipo in cota:
                        cota[tipo] -= 1
                    if tipo == "loja":
                        usados.add(idx)
                    registrar(kind, lote, tags, andares, {"loja": "lojas", "predio": "predios", "casa": "casas"}[tipo])
                    break
        if mix.get("sem_casas"):
            # U37: 3ª passada da orla (usuário, 08/11/2026: "continuar preenchendo
            # com prédios"): nos cantos onde nada coube, prédio estreito ("palito",
            # comum em Copacabana) e, se nem ele couber, lojinha de rua. Nada que já
            # está no quarteirão sai.
            for lado in ("N", "S", "W", "E"):
                for r, c in B.frentes(lado):
                    if B.occ[r, c]:
                        continue
                    opcoes = [(7, 8, "predio", "apartments", rnd.randint(*mix["andares"])),
                              (6, 7, "predio", "apartments", rnd.randint(6, 10)),
                              (6, 6, "loja", rnd.choice(("cafe", "restaurant", "shop")), 1),
                              (5, 5, "loja", "cafe", 1)]
                    pal = kit.get("palito_br")
                    if pal:
                        # U4/U37 (06/12/2026): o palito brasileiro de 8 x 9 (com quarto e cama) antes do
                        # prédio estreito do KnoxMap; os sorteios do rnd ficam iguais
                        a_p = max([a for a in pal["andares"] if a <= opcoes[0][4]] or [min(pal["andares"])])
                        opcoes.insert(0, (8, 9, "palito", "apartments", a_p))
                    for fr, fu, tipo, kind, andares in opcoes:
                        if br_com and tipo == "loja":
                            achado = br_com.achar(B, lado, r, c, None, random.Random(f"{base}:lj:{k}:{lado}:{r}:{c}"))
                            if achado:
                                br_com.por(B, achado, lado, br_com.plantas[achado[2]].get("kind", "shop"), None, registrar)
                                resumo["orla_3a_passada"] = resumo.get("orla_3a_passada", 0) + 1
                                break
                        ret = B.encaixe(lado, r, c, fr, fu)
                        if ret:
                            tags = None
                            if tipo == "palito":
                                tags, tipo = {"rsb_copia": f"palito_br_{andares}", "rsb_frente": lado}, "predio"
                            B.ocupar(*ret, vao=2 if tags else 1)
                            registrar(kind, B.caixa(*ret), tags, andares,
                                      {"predio": "predios", "loja": "lojas"}[tipo])
                            resumo["orla_3a_passada"] = resumo.get("orla_3a_passada", 0) + 1
                            break
            # O que sobrar (cantos em triângulo entre a avenida diagonal e as ruas
            # retas) vira praça calçada; sobra grande vira parque.
            rs, cs = np.nonzero(B.M & ~B.occ)
            if len(rs):
                sobra = unary_union([box(B.x0 + c, B.y0 + r, B.x0 + c + 1, B.y0 + r + 1) for r, c in zip(rs, cs)])
                for g in poligonos(sobra.buffer(-0.5).buffer(0.5)):
                    if g.area >= PRACA_MIN:
                        out.append(("plaza" if g.area < PARQUE_MIN else "park", g, None))
                        resumo["pracas_orla"] = resumo.get("pracas_orla", 0) + 1
    if br_com:
        resumo["lojas_br"] = {ch: len(v) for ch, v in br_com.postas.items()}
    resumo["quarteiroes"] = len(quarteiroes)
    por_q = [0] * len(quarteiroes)
    for kind, g, _t in out:
        if g.geom_type == "Polygon":
            por_q[int(centros.nearest(g.centroid))] += 1
    resumo["quarteiroes_sem_lote"] = sum(1 for n in por_q if n == 0)
    resumo["ocupacao"] = round(sum(g.area for _k, g, _t in out if g.geom_type == "Polygon") / livre.area, 3)
    return out, resumo


# ---------------------------------------------------------------- traço do KnoxMap
def tracado_knoxmap(mold, ruas, tipos, n_av, lotes_):
    """Passa as ruas pelo roteador do KnoxMap (modo de ruas 2) ANTES de fechar os lotes. Sem isso ele
    redesenhava as ruas depois, andando até ~20 tiles, e os prédios iam atrás: uns sobre os outros, na
    água ou em cima de reserva, e perdiam a planta (28/12/2026, Zona Norte: 46 de 445). Com as ruas já
    no traço dele, a 2ª passada (a da geração) quase não mexe em nada."""
    from generator import sketch
    from generator.octilinear import apply_road_graph
    from generator.roadgraph.route import route
    sketch.EXTRA_TAGS.update(("width", "name"))
    feats = []
    for i, ((kind, largura, nome), l) in enumerate(zip(tipos, ruas)):
        feats.append(mold.feature(kind, l, {"width": str(largura), "name": f"rsb{i}"}))
    feats += [mold.feature(k, g, None) for k, g, _t in lotes_ if g.geom_type == "Polygon" and k not in ("plaza", "park")]
    fs = sketch.features({"type": "FeatureCollection", "features": feats})
    graph = route(fs, mold.pj, "graph", None, log=lambda *a: None)
    apply_road_graph(fs, graph, mold.pj)
    novas = {}
    for f in fs:
        n = (f.tags or {}).get("name", "")
        if n.startswith("rsb") and len(f.geometry) >= 2:
            pts = [mold.pj.to_px(la, lo) for la, lo in f.geometry]
            l = LineString([(round(x + mold.X0, 3), round(y + mold.Y0, 3)) for x, y in pts])
            if l.length > 1:
                novas[int(n[3:])] = l
    # Rodovia de pista dupla: o kit já a desenha no traço do jogo (eixos e 45 graus). Fica parada, senão as
    # duas pistas, roteadas uma sem saber da outra, se juntavam a cada rodada; as ruas é que encostam nela.
    fixas = {i: l for i, l in enumerate(ruas) if tipos[i][0] == "motorway"}
    novas.update(fixas)
    for i, l in list(novas.items()):
        if i in fixas or not fixas:
            continue
        for ponta in (0, -1):
            m = next((f for f in fixas.values() if f.distance(Point(ruas[i].coords[ponta])) < 0.01), None)
            if m is None:
                continue
            l = novas[i]
            perto = m.intersection(l)
            d_ponta = 0.0 if ponta == 0 else l.length
            corte = [d for g in getattr(perto, "geoms", [perto]) if not g.is_empty
                     for d in [l.project(g.representative_point())] if abs(d - d_ponta) < 20]
            if corte and l.length > 40:         # passou da rodovia: volta até ela
                d = corte[0]
                l = shapely.ops.substring(l, d, l.length) if ponta == 0 else shapely.ops.substring(l, 0, d)
            cs = list(l.coords)
            q = m.interpolate(m.project(Point(cs[ponta])))
            q = (round(q.x, 3), round(q.y, 3))
            if math.dist(q, cs[ponta]) > 0.01:  # não chega: estica até ela
                cs = [q] + cs if ponta == 0 else cs + [q]
            novas[i] = LineString(cs)
    moveu = [novas[i].hausdorff_distance(l) for i, l in enumerate(ruas) if i in novas]
    ficam = [i for i in range(len(ruas)) if i in novas]
    out = com_cruzamentos([novas[i] for i in ficam])
    return out, [tipos[i] for i in ficam], sum(1 for i in ficam if i < n_av), {
        "ruas": len(ruas), "sairam": len(ruas) - len(ficam), "mediana": round(float(np.median(moveu)), 1),
        "pior_decimo": round(float(np.quantile(moveu, 0.9)), 1), "maximo": round(max(moveu), 1)}


# ---------------------------------------------------------------- kit
def carregar_kit(caminho):
    """Lê o kit da cidade. Um kit pode herdar de outro (Rio completo, 28/12/2026):
    `"herda": "rio_piloto.json"` (na mesma pasta) traz tudo do outro; chave comum troca a
    do outro; chave com "+" na frente (ex.: "+praias") acrescenta à do outro (lista: põe no
    fim; dicionário: junta item a item, listas de dentro também no fim). Assim a Zona Sul
    fica escrita num lugar só."""
    kit = json.loads(pathlib.Path(caminho).read_text(encoding="utf-8"))
    if "herda" not in kit:
        return kit
    out = carregar_kit(pathlib.Path(caminho).parent / kit["herda"])
    for k, v in kit.items():
        if not k.startswith("+"):
            out[k] = v
            continue
        k = k[1:]
        if isinstance(v, list):
            out[k] = list(out.get(k, [])) + v
        else:
            d = dict(out.get(k, {}))
            for k2, v2 in v.items():
                d[k2] = list(d[k2]) + v2 if isinstance(v2, list) and isinstance(d.get(k2), list) else v2
            out[k] = d
    if out.get("recortes"):         # o pedaço em uso também em "recorte", para quem só lê essa chave
        out["recorte"] = out["recortes"][out["recorte_em_uso"]]
    return out


def so_no_recorte(kit, recorte, mold):
    """Kit com vários recortes (`"recortes"`: nome -> polígono; `"recorte_em_uso"`): tira o que é
    dos outros pedaços da cidade (marcos, praias, picos, vias desenhadas), que o resto do
    gerador e o pipeline tentariam pôr num lugar fora do mapa."""
    caixa = mold.caixa()
    perto = recorte.buffer(40)

    def pt(lo, la):
        return Point(tiles(Point(lo, la)).coords[0])

    def dentro(g):
        return caixa.contains(g) and perto.contains(g)
    antes = {k: len(kit.get(k) or []) for k in ("marcos", "predios_marco", "praias", "morros_visuais", "vias_extras")}
    kit["marcos"] = [m for m in kit.get("marcos", []) if dentro(Point(m["centro_tiles"]))]
    kit["predios_marco"] = [m for m in kit.get("predios_marco", []) if dentro(pt(m["lon"], m["lat"]))]
    kit["praias"] = [p for p in kit.get("praias", []) if dentro(pt(*p["de"])) and dentro(pt(*p["ate"]))]
    kit["morros_visuais"] = [m for m in kit.get("morros_visuais", []) if dentro(box(*m["caixa"]))]
    if kit.get("relevo"):
        kit["relevo"] = {**kit["relevo"], "picos": [p for p in kit["relevo"].get("picos", []) if dentro(pt(p["lon"], p["lat"]))]}
    kit["reservas"] = [r for r in kit.get("reservas", []) if recorte.distance(Point(r["centro_tiles"])) < r["raio"]]
    nomes = {m["nome"] for m in kit["marcos"]}
    vias = []
    for ve in kit.get("vias_extras", []):
        if ve.get("ate_marco"):
            if ve["ate_marco"] in nomes:
                vias.append(ve)
        elif ve.get("pontos"):          # avenida desenhada: só o pedaço que passa neste recorte
            for l in linhas(LineString(ve["pontos"]).intersection(recorte.buffer(4))):
                if l.length >= TRECHO_MIN:
                    vias.append({**ve, "pontos": [list(c) for c in l.coords]})
        else:
            vias.append(ve)
    kit["vias_extras"] = vias
    print("recorte em uso:", kit.get("recorte_em_uso"), {k: f"{len(kit[k])} de {n}" for k, n in antes.items()}, flush=True)


# ---------------------------------------------------------------- figura
def zonas_nav_diagonais(avenidas, tipos, mata, min_graus=4, comp_min=40):
    """Zonas de estrada (Nav) em linha nas avenidas diagonais.

    O `zonas_historias.py` só acha asfalto em retângulos retos; a avenida em
    diagonal (ex.: Atlântica) ficava sem histórias de estrada. Aqui sai uma
    polilinha por trecho seguido de segmentos a mais de `min_graus` dos eixos,
    com a largura da avenida (o jogo pede de 5 a 12), sem passar por mata."""
    out = []
    for lin, (_k, larg, _n) in zip(avenidas, tipos):
        pts = list(lin.coords)
        corrente = []

        def fechar():
            if len(corrente) >= 2:
                g = LineString(corrente)
                if g.length >= comp_min and not mata.contains(g.interpolate(0.5, normalized=True)):
                    out.append({"pontos": [[round(x, 1), round(y, 1)] for x, y in corrente],
                                "largura": int(min(12, max(5, round(larg)))), "sem_repetir": True})
            corrente.clear()

        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            ang = abs(math.degrees(math.atan2(y1 - y0, x1 - x0))) % 90
            if min(ang, 90 - ang) > min_graus:
                if not corrente:
                    corrente.append((x0, y0))
                corrente.append((x1, y1))
            else:
                fechar()
        fechar()
    return out


def figura(caminho, mold, camadas, ruas, lotes_):
    from PIL import Image, ImageDraw
    img = Image.new("RGB", (mold.W, mold.H), (70, 110, 60))
    d = ImageDraw.Draw(img)
    cor = {"mar": (90, 140, 200), "lagoa": (90, 140, 200), "urbano": (205, 195, 170), "forest": (40, 85, 40),
           "park": (110, 160, 80), "sand": (230, 215, 150), "scrub": (120, 120, 100), "cemetery": (150, 150, 130),
           "pitch": (120, 180, 90)}

    def px(cs):
        return [(x - mold.X0, y - mold.Y0) for x, y in cs]
    for nome, g in camadas:
        for p in poligonos(g):
            d.polygon(px(p.exterior.coords), fill=cor[nome])
            for b in p.interiors:
                d.polygon(px(b.coords), fill=(70, 110, 60))
    for kind, l in ruas:
        d.line(px(l.coords), fill=(60, 60, 60), width={"primary": 9, "secondary": 7}.get(kind, 5))
    cl = {"house": (200, 120, 90), "apartments": (150, 90, 160), "shop": (230, 160, 40),
          "restaurant": (230, 160, 40), "cafe": (230, 160, 40), "pub": (230, 160, 40),
          "plaza": (185, 185, 175), "park": (110, 160, 80)}
    for kind, g, _t in lotes_:
        if g.geom_type == "Polygon":
            # -1: o PIL pinta a última linha também, e o vão de 1 tile entre lotes sumia
            d.rectangle([g.bounds[0] - mold.X0, g.bounds[1] - mold.Y0, g.bounds[2] - mold.X0 - 1, g.bounds[3] - mold.Y0 - 1],
                        fill=cl.get(kind, (220, 40, 40)))
    img.save(caminho)


# ---------------------------------------------------------------- principal
def main() -> int:
    knox, dados, kit_path, saida, png = (pathlib.Path(a) for a in sys.argv[1:6])
    png.parent.mkdir(parents=True, exist_ok=True)   # K43: `saida/` fica fora do Git
    semente = int(sys.argv[6]) if len(sys.argv) > 6 else 1
    rnd = random.Random(semente)
    t_ini = time.time()

    def passo(nome):
        """Tempo de cada parte, para a cidade grande (vai para o stderr: o resumo é a última linha do stdout)."""
        print(f"  [{time.time() - t_ini:6.1f}s] {nome}", file=sys.stderr, flush=True)
    kit = carregar_kit(kit_path)
    if kit.get("recortes"):
        recorte = tiles(Polygon(kit["recorte"]))
        so_no_recorte(kit, recorte, Moldura(knox, *recorte.bounds))
    # Marcos com plataforma (Etapa 2.4; ex.: mirante do Cristo): a área vira reserva
    # D-49 (sem lote nem rua da grade) e a plataforma é carimbada depois de compilar
    # (scripts/gerador/marcos.py).
    for m in kit.get("marcos", []):
        if m.get("tipo") == "cenario":      # só peças por cima do que já existe (bondinho)
            continue
        est = m.get("estacionamento")
        # "reserva_tipo": no Corcovado é "forest" (um parque ganha trilhas do KnoxMap, e uma passava por baixo do mirante)
        kit.setdefault("reservas", []).append({"nome": m["nome"], "tipo": m.get("reserva_tipo", "park"),
                                               "centro_tiles": m["centro_tiles"],
                                               "raio": int(m.get("meio_lado", 7)) + 5,
                                               "caixas": ([[est[0] - 3, est[1] - 3, est[2] + 4, est[3] + 4]] if est else [])
                                               + ([list(LineString(m["trilha"]).buffer(4).bounds)] if m.get("trilha") else [])})
    recorte_ll = Polygon(kit["recorte"])
    recorte = tiles(recorte_ll)
    mold = Moldura(knox, *recorte.bounds)
    mar, lagoas, terra = chao(dados, kit, mold, recorte)
    praias_ = praias(kit, mar)
    faixas_mar = unary_union([p["faixa_mar"] for p in praias_]) if praias_ else Polygon()
    mar, terra = mar.difference(faixas_mar), terra.union(faixas_mar)       # o mar recua na praia
    areas = areas_osm(dados, kit, terra)
    if kit.get("recortes"):     # praça, praia e campo da cidade vizinha não entram; nada encostado na moldura
        perto_rec = recorte.buffer(20).intersection(mold.caixa().buffer(-4))
        areas = {k: g.intersection(perto_rec) for k, g in areas.items()}

    urb = []
    for a, g in ler_shapefile_zip(dados / "ibge/areas_urbanizadas/AreasUrbanizadas2019_Brasil.zip",
                                  bbox=recorte_ll.bounds):
        if a.get("Tipo") in ("Área urbanizada", "Outros equipamentos urbanos") and g.intersects(recorte_ll):
            urb.append(tiles(g.buffer(0)))
    urbano = unary_union(urb).intersection(recorte).intersection(terra).buffer(-1).buffer(1)
    # Praça de marco perto da água (a Candelária, em escala de jogo, chega à beira da baía): a praça
    # e uma margem viram terra urbana (o Centro ali é aterro de verdade); sem isso entrava mar nos
    # recortes da planta da igreja
    for m in kit.get("predios_marco", []):
        if m.get("praca"):
            x0, y0, x1, y1 = m["praca"]["caixa"]
            d = m["praca"].get("afastamento", 7) + m["praca"].get("aterro", 6)
            if m["praca"].get("desvio"):    # aterro do prédio e da avenida desviada (acompanha a avenida, não quadrado)
                d = m["praca"].get("afastamento", 7)
                aterro = box(x0 - d, y0 - d, x1 + d, y1 + d).union(
                    linha_desvio(m["praca"]).buffer(m["praca"].get("aterro", 10))).intersection(recorte)
            else:
                aterro = box(x0 - d, y0 - d, x1 + d, y1 + d).intersection(recorte)
            # em volta, canal de água mais estreito que 6 tiles também vira terra (ao norte da praça
            # sobrava um canal de 3-5 tiles entre um lote e o píer, e a parede ficava colada na água)
            zona = aterro.envelope.buffer(20)     # 20 tiles em volta do aterro
            perto = mar.intersection(zona).difference(aterro)
            largo = perto.buffer(-3).buffer(3).intersection(perto)
            aterro = aterro.union(perto.difference(largo)).intersection(recorte)
            # só o terreno do prédio conta como cidade; o resto do aterro (em volta da avenida desviada) fica de
            # mato: como cidade, o preenchimento abria uma rua da grade colada na avenida, a 4 tiles da igreja
            cidade = box(x0 - 7, y0 - 7, x1 + 7, y1 + 7) if m["praca"].get("desvio") else aterro
            mar, terra, urbano = mar.difference(aterro), terra.union(aterro), urbano.union(cidade)

    passo("chão e áreas prontos")
    aceitas, info, moldadas = esqueleto(dados, kit, recorte, terra)
    # Areia também do lado da terra, da costa até a avenida da orla (o resto
    # depois da avenida é cidade). A avenida e a calçada dela são desenhadas por cima.
    areia = [faixas_mar]
    for p in praias_:
        perto = p["costa"].buffer(p["sinal_terra"] * 12, single_sided=True).intersection(terra)
        orla = [l for l in aceitas if l.distance(p["costa"]) < 20]
        resto = perto.difference(unary_union([l.buffer(5) for l in orla])) if orla else perto
        areia += [g for g in poligonos(resto) if g.distance(p["costa"]) < 1.0]
    praia = unary_union(areia)
    zonas_praia = [z for p in praias_ for z in zonas_de_praia(p)]
    quadras = [qd for p in praias_ for qd in quadras_de_praia(p, zonas_praia)]
    # D-49: marcos reservados (a areia da praia continua areia)
    reservas = [(n, t, g.difference(praia).difference(areas.get("sand", Polygon())))
                for n, t, g in reservas_marcos(dados, kit, terra.intersection(recorte.buffer(20))
                                               if kit.get("recortes") else terra)]
    nao_construir = unary_union([areas.get(k, Polygon()) for k in ("sand", "park", "cemetery", "pitch")]
                                + [praia] + [g.buffer(2) for _n, _t, g in reservas])
    # ^ folga de 2 tiles: o lote encostava na borda da reserva e a parede caía no último
    #   tile, com o centro ainda dentro dela (Jardim Botânico, 04/12/2026; regra reservas_d49)
    mata = terra.difference(urbano).difference(areas.get("sand", Polygon())).difference(praia)
    mata = clareiras(mata, kit, random.Random(semente + 7))
    area_urb = urbano.difference(nao_construir)
    sem_familia, orla_regs = ruas_da_orla(praias_, urbano)
    # D-43 x U19: dentro da faixa da orla, a rua interna real moldada em escada
    # cortava a faixa em quarteirões tortos e o paredão de prédios sumia (de 18
    # para 8 prédios em Copacabana). Ali quem atravessa a faixa é a família de ruas
    # retas da orla; a rua real sai da faixa e empresta o nome à rua da orla mais perto.
    faixa_orla = unary_union([r for r, _f in orla_regs]) if orla_regs else Polygon()
    nomes_orla = []
    if not faixa_orla.is_empty:
        a2, i2 = [], []
        for k, (l, inf) in enumerate(zip(aceitas, info)):
            if k not in moldadas or not l.intersects(faixa_orla):
                a2.append(l)
                i2.append(inf)
                continue
            dentro = l.intersection(faixa_orla)
            if inf[2] and dentro.length > 0:
                nomes_orla.append((dentro, inf[2]))
            for q in linhas(l.difference(faixa_orla)):
                if q.length >= TRECHO_MIN:
                    a2.append(q)
                    i2.append(inf)
        aceitas, info = a2, i2
    passo("esqueleto pronto")
    infill, gx, gy = preenchimento(area_urb, aceitas, sem_familia)
    passo("grade pronta")
    miolo = ruas_no_miolo(area_urb.difference(lagoas), aceitas + infill, len(aceitas), orlas=orla_regs)
    infill += miolo
    passo("miolo pronto")
    aceitas = ligar_tocos(aceitas, infill, terra)
    relatorio_ilhas = []
    morros = morros_proibidos(kit)
    ilhas = ligar_ilhas(aceitas + infill, terra, recorte, relatorio_ilhas, morros)
    infill += ilhas
    print("ilhas de ruas:", relatorio_ilhas, flush=True)
    aceitas, info = sem_sobrepor(aceitas, info)

    def nome_na_orla(l):
        """Rua da grade na faixa da orla herda o nome da rua real que saiu dali (D-43)."""
        if not nomes_orla or not l.intersects(faixa_orla):
            return ""
        d, n = min(((g.distance(l), n) for g, n in nomes_orla), key=lambda t: t[0])
        return n if d < 20 else ""
    ruas, tipos = sem_sobrepor(aceitas + infill,
                               info + [("residential", 6, nome_na_orla(l)) for l in infill])
    passo("ilhas ligadas")
    ruas = com_cruzamentos(ruas)
    ruas, tipos, n_av, tocos = aparar_tocos(ruas, tipos, len(aceitas), recorte)
    for _ in range(3):      # cortar um toco pode deixar outro solto (o cruzamento sumiu junto)
        antes = len(ruas)
        ruas, tipos, n_av, mais = aparar_tocos(ruas, tipos, n_av, recorte)
        tocos += mais
        if len(ruas) == antes and not mais:
            break
    sem_saida = {}
    for _volta in range(2):     # cortar um toco pode deixar outra rua solta: segunda volta
        rel = {}
        ruas, tipos = resolver_sem_saida(ruas, tipos, n_av, recorte, mata, rel, morros)
        ruas = com_cruzamentos(ruas)
        ruas, tipos, n_av, mais = aparar_tocos(ruas, tipos, n_av, recorte)
        for k_, v_ in rel.items():
            sem_saida[k_] = sem_saida.get(k_, 0) + (v_ if k_ != "ficaram_no_morro" else 0)
        sem_saida["ficaram_no_morro"] = rel.get("ficaram_no_morro", 0)
    print("ruas sem saída:", sem_saida, flush=True)
    resto_ilhas = []
    pontes = ligar_ilhas(ruas, terra, recorte, resto_ilhas, morros)   # cortar tocos pode isolar um pedaço: liga de novo
    if pontes:
        ruas = com_cruzamentos(ruas + pontes)
        tipos = tipos + [("residential", 6, "")] * len(pontes)
    print("ilhas depois de aparar:", resto_ilhas, flush=True)
    ruas, tipos, n_pico = cortar_perto_dos_picos(ruas, tipos, n_av, recorte, morros)
    print("ruas sem saída cortadas perto dos picos do relevo:", n_pico, flush=True)
    sobra = []
    ligar_ilhas(ruas, terra, recorte, sobra, morros)
    print("ilhas no fim:", sobra, flush=True)
    rel_praca = {}
    ruas, tipos, n_av = pracas_marcos(ruas, tipos, n_av, kit, rel_praca)
    if rel_praca:
        print("praças de marcos:", rel_praca, flush=True)
    # conferência (fora do Git): cada rua com tipo, nome e coordenadas em tiles
    def gravar_debug(ruas, tipos, n_av):
        (png.parent / "ruas_debug.json").write_text(json.dumps(
            {"esqueleto": [{"nome": nm, "tipo": k, "coords": [[round(x, 1), round(y, 1)] for x, y in l.coords]}
                           for l, (k, _w, nm) in zip(aceitas, info)],
             "final": [{"i": i, "tipo": t[0], "nome": t[2], "avenida": i < n_av,
                        "coords": [[round(x, 1), round(y, 1)] for x, y in l.coords]}
                       for i, (l, t) in enumerate(zip(ruas, tipos))]}, ensure_ascii=False), encoding="utf-8")
    gravar_debug(ruas, tipos, n_av)

    passo("ruas prontas")
    def terreno_livre(ruas, n_av):
        corredor = unary_union([l.buffer(FAIXA_AVENIDA if i < n_av else RECUO - 0.5)
                                for i, l in enumerate(ruas)])
        # praça de marco: a ponta de uma avenida cortada na rua em volta não come o terreno do prédio
        for m in kit.get("predios_marco", []):
            if m.get("praca"):
                corredor = corredor.difference(box(*m["praca"]["caixa"]))
        livre = urbano.difference(nao_construir).difference(corredor).difference(lagoas)
        # U48: nenhum lote encostado na água sem nada no meio (no Arpoador, posto e prédio
        # saíam na beira do mar); fica uma faixa de chão livre de BORDA_AGUA tiles
        livre = livre.difference(unary_union([mar, lagoas]).buffer(BORDA_AGUA))
        return corredor, livre
    corredor, livre = terreno_livre(ruas, n_av)

    nomes = {}
    for t, g in ler_overpass(dados / "osm_rj/lugares.json"):
        if t.get("place") in ("suburb", "quarter", "neighbourhood") and g.within(recorte_ll.buffer(0.01)):
            nomes[t.get("name")] = Point(tiles(g).coords[0])
    tipo_de_nome = {n: tb for tb, ns in kit["bairros"].items() for n in ns}
    arv_b = STRtree(list(nomes.values()))
    nomes_l = list(nomes)

    # Bairro pelo contorno oficial (kit "bairros_contorno": arquivo da pasta de dados, feito pelo
    # extrair_cidade_pbf.py); fora de todos os contornos, o mais perto. Sem isso, o ponto do OSM mais perto.
    contornos, nomes_c = [], []
    if kit.get("bairros_contorno"):
        for t, g in ler_overpass(dados / kit["dados"] / kit["bairros_contorno"]):
            if t.get("name") and g.geom_type in ("Polygon", "MultiPolygon") and g.intersects(recorte_ll):
                contornos.append(tiles(g))
                nomes_c.append(t["name"])
    arv_c = STRtree(contornos) if contornos else None

    def nome_bairro(p):
        if arv_c is None:
            return nomes_l[int(arv_b.nearest(p))]
        dentro = arv_c.query(p, predicate="within")
        return nomes_c[int(dentro[0]) if len(dentro) else int(arv_c.nearest(p))]

    # favelas (pedido do usuário, 04/12/2026): área em volta do ponto real vira bairro "favela"
    favelas = [Point(f["centro_tiles"]).buffer(f["raio"]) for f in kit.get("favelas", [])]

    def bairro_de(p):
        if any(f.contains(p) for f in favelas):
            return "favela"
        return tipo_de_nome.get(nome_bairro(p), "misto")

    classe_de_nome = {n: cl for cl, ns in (kit.get("classes") or {}).items() for n in ns}

    def classe_de(p):
        """Classe do bairro (alta, media, baixa) pelo nome do OSM mais perto; favela = baixa."""
        if any(f.contains(p) for f in favelas):
            return "baixa"
        return classe_de_nome.get(nome_bairro(p), "media")

    lojas, especiais = pontos_reais(dados, kit, recorte_ll)
    passo("terreno livre pronto")
    # Ruas no traço que o KnoxMap vai desenhar (kit "ruas_knoxmap" = quantas rodadas): um ensaio dos
    # lotes, o roteador dele, e os lotes de novo em volta das ruas já no lugar final.
    for _volta in range(int(kit.get("ruas_knoxmap", 0))):
        ensaio, _r = lotes(livre, corredor, ruas, bairro_de, kit, lojas, especiais, random.Random(semente),
                           orla=faixa_orla, classe_de=classe_de)
        ruas, tipos, n_av, moveu = tracado_knoxmap(mold, ruas, tipos, n_av, ensaio)
        print("ruas no traço do KnoxMap (tiles que andaram):", moveu, flush=True)
        corredor, livre = terreno_livre(ruas, n_av)
        passo("ruas no traço do KnoxMap")
        gravar_debug(ruas, tipos, n_av)
    lotes_, resumo = lotes(livre, corredor, ruas, bairro_de, kit, lojas, especiais, rnd, orla=faixa_orla,
                          classe_de=classe_de)

    passo("lotes prontos")
    # Favelas no morro (04/12/2026): quase não há rua no OSM dentro delas, então quase não há
    # quarteirão. Dentro do círculo de cada favela, na terra livre (fora de rua, reserva, água e
    # lote já posto; a mata do morro entra), quadras de favela (favela_tbx.py) lado a lado, com 1
    # tile de beco entre elas; a mata sai de baixo.
    if favelas:
        ocupado = unary_union([g for _k, g, _t in lotes_ if g.geom_type == "Polygon"]).buffer(1)
        area_f = (unary_union(favelas).intersection(terra).intersection(recorte)
                  .difference(corredor.buffer(1)).difference(nao_construir)
                  .difference(unary_union([mar, lagoas]).buffer(BORDA_AGUA)).difference(ocupado))
        postos = []
        # Casa de chefe do morro (D-31): sorteada por regra nas favelas de porte médio/grande (raio), uma
        # a cada tantas, antes das quadras. Sorteio próprio: sem `casa_chefe` no kit, as favelas não mudam.
        # O nome da favela nunca vai para o mapa, a etiqueta nem o registro.
        cc = kit.get("casa_chefe")
        if cc:
            sorte_c = random.Random(f"casa_chefe:{kit.get('mapName', '')}")
            # Rocinha e Vidigal têm nome no mapa (D-54): a casa nunca vai para uma favela com nome (D-31)
            com_nome = ("rocinha", "vidigal")
            medias = [f for f in kit["favelas"] if f["raio"] >= cc["raio_min"]
                      and not any(n in f.get("nome", "").lower() for n in com_nome)]
            faltam = max(1, round(len(medias) / cc["uma_a_cada"])) if medias else 0
            sorte_c.shuffle(medias)
            fw, fh = cc["tamanho"]
            for f in medias:
                if not faltam:
                    break
                (cx, cy), raio = f["centro_tiles"], f["raio"]
                perto = Point(cx, cy).buffer(raio + 12)
                livre_f, ruas_f = area_f.intersection(perto), corredor.intersection(perto)
                shapely.prepare(livre_f)
                cands = []
                for lado in "SENW":
                    w_, h_ = (fw, fh) if lado in "SN" else (fh, fw)
                    for y in range(int(cy - raio), int(cy + raio - h_) + 1):
                        for x in range(int(cx - raio), int(cx + raio - w_) + 1):
                            b_ = box(x, y, x + w_, y + h_)
                            if not livre_f.contains(b_):
                                continue
                            frente = {"S": box(x, y + h_, x + w_, y + h_ + 6), "N": box(x, y - 6, x + w_, y),
                                      "E": box(x + w_, y, x + w_ + 6, y + h_), "W": box(x - 6, y, x, y + h_)}[lado]
                            # a garagem dá para a rua mais perto que couber; sem rua, para o beco mais perto dela
                            cands.append((-round(frente.intersection(ruas_f).area), round(frente.distance(ruas_f) if not ruas_f.is_empty else 99),
                                          sorte_c.random(), lado, b_))
                if not cands:
                    continue
                _a, _d, _s, lado, b_ = min(cands, key=lambda c: c[:3])
                postos.append(b_.buffer(1, join_style=2))
                lotes_.append(("house", b_, {"rsb_copia": sorte_c.choice(cc["copias"]), "rsb_frente": lado,
                                             "rsb_favela": "1", "building:levels": "1"}))
                area_f = area_f.difference(postos[-1])       # as quadras de favela ficam em volta dela
                faltam -= 1
            resumo["casas_chefe"] = len(postos)
        n_fav = 0
        # No município inteiro a caixa que junta todas as favelas tem milhões de quadrados: com
        # "favelas_separadas" cada morro (pedaço da área) é varrido sozinho, com sorteio próprio.
        if kit.get("favelas_separadas"):
            partes_f = [(p, f"favela_morro:{round(p.centroid.x / 4)}:{round(p.centroid.y / 4)}")
                        for p in poligonos(area_f) if p.area >= 48]
        else:
            partes_f = [(area_f, f"favela_morro:{kit.get('nome', '')}")]
        for parte, semente_f in partes_f:
            shapely.prepare(parte)
            sorte = random.Random(semente_f)
            aqui = []
            x0f, y0f, x1f, y1f = (int(v) for v in parte.bounds) if not parte.is_empty else (0, 0, -1, -1)
            chao_f = None
            if kit.get("favelas_separadas"):     # quadrado fora do morro nem tenta (o piloto tenta, para o sorteio não mudar)
                xs_f, ys_f = np.meshgrid(np.arange(x0f, x1f + 1) + 0.5, np.arange(y0f, y1f + 1) + 0.5)
                chao_f = shapely.contains_xy(parte, xs_f, ys_f)
            for y in range(y0f, y1f + 1):
                for x in range(x0f, x1f + 1):
                    if chao_f is not None and not chao_f[y - y0f, x - x0f]:
                        continue
                    for fw, fh in ((12, 12), (10, 10), (8, 10), (6, 8)):
                        lado = sorte.choice("SENW")
                        w_, h_ = (fw, fh) if lado in "SN" else (fh, fw)
                        b_ = box(x, y, x + w_, y + h_)
                        if not parte.contains(b_) or any(b_.intersects(q) for q in aqui):
                            continue
                        aqui.append(b_.buffer(kit.get("vao_favela", 1), join_style=2))
                        lotes_.append(("house", b_, {"rsb_copia": f"favela_{fw}x{fh}_{sorte.randrange(6)}",
                                                     "rsb_frente": lado, "rsb_favela": "1", "building:levels": "1"}))
                        n_fav += 1
                        break
            postos += aqui
        if postos:
            mata = mata.difference(unary_union(postos).buffer(1))
        resumo["favelas_morro"] = n_fav
        print("quadras de favela no morro:", n_fav, flush=True)

    passo("favelas prontas")
    feats = []

    def pecas(g, minimo=0.0):       # cidade grande: com ilhas e morros no meio (o piloto não tem, fica igual)
        if not kit.get("recortes"):
            return poligonos(g)
        # abre os gargalos de menos de 1 tile: na volta da projeção eles se cruzavam e o contorno ficava inválido
        return [q for p in sem_buracos(g, minimo)
                for q in poligonos(p.buffer(-0.4, join_style="mitre").buffer(0.4, join_style="mitre").simplify(0.2))]
    for p in pecas(mar.simplify(0.5)):
        feats.append(mold.feature("water", p))
    for p in pecas(lagoas.simplify(0.5)):
        feats.append(mold.feature("water", p))
    for p in pecas(mata.simplify(1.0), 1500):
        if p.area > 50:
            feats.append(mold.feature("forest", p))
    for k in ("sand", "park", "cemetery", "pitch", "scrub"):
        for p in pecas(areas.get(k, Polygon()).simplify(0.5)):
            feats.append(mold.feature(k, p))
    for nome, tipo, g in reservas:          # D-49: o marco ainda não existe; fica o parque/rocha
        if tipo == "nada":                  # só não construir (ex.: floresta, que já é mata com clareiras)
            continue
        for p in pecas(g.simplify(0.5)):
            if p.area > 20:
                feats.append(mold.feature(tipo, p, {"name": nome}))
    # (Etapa 2.4: o estacionamento do marco é desenhado pelo marcos.py depois de compilar; o do
    # KnoxMap saía pequeno e com os batentes na boca da vaga)
    for p in pecas(praia.simplify(0.5)):
        if p.area > 20:
            feats.append(mold.feature("sand", p))
    for p in pecas(urbano.difference(praia).simplify(1.0)):
        if p.area > 400:
            feats.append(mold.feature("houses_land", p))
    for (kind, largura, nome), l in zip(tipos, ruas):
        tags = {"width": str(largura)}
        if nome:
            tags["name"] = nome
        feats.append(mold.feature(kind, l, tags))
    for kind, g, t in lotes_:
        feats.append(mold.feature(kind, g, t))

    # D-45: calçadões (linha da avenida, em tiles do mundo) para o calcadao.py, depois de compilar
    calcadoes = []
    for c in kit.get("calcadoes", []):
        partes = linemerge([l for l, t in zip(ruas, tipos) if t[2] == c["avenida"]])
        for l in linhas(partes):
            if l.length >= 30:
                calcadoes.append({**{k: v for k, v in c.items() if k != "avenida"}, "nome": c["avenida"],
                                  "coords": [[round(x, 2), round(y, 2)] for x, y in l.coords]})
    print("calçadões:", [(c["nome"], len(c["coords"])) for c in calcadoes], flush=True)
    if calcadoes and quadras:
        larg_av = {t[2]: t[1] for t in tipos if t[2]}
        # meia pista + meio-fio + calçadão (o calcadao.py confere depois de compilar que
        # nenhuma peça da quadra caiu no calçadão; em Copacabana a quadra fica perto, como na real)
        # Quadras cortadas (usuário, 29/11/2026): o calcadao.py mede a pista do lado do
        # mar no mapa compilado (avenida em degraus: até ~3 tiles a mais que a meia
        # largura) e pinta até LARGURA além dela, por cima da quadra que estivesse ali.
        # Antes: meia pista + 1 + calçadão (12 tiles); uma quadra a 14,4 ficou meio coberta
        # (com + 4 ainda sobrou 1 peça no canto de uma quadra: + 5).
        avs = [(LineString(c["coords"]), larg_av.get(c["nome"], 12) / 2 + 5 + c.get("largura", 6))
               for c in calcadoes]
        areia = unary_union([p["faixa_mar"] for p in praias_]).buffer(-1.0)
        zonas_r = unary_union([box(z[1], z[2], z[1] + z[3], z[2] + z[4]) for z in zonas_praia])
        antes = len(quadras)
        quadras = afastar_quadras(quadras, avs, areia, zonas_r)
        print(f"quadras de vôlei longe do calçadão: {len(quadras)} de {antes}", flush=True)
    nav_diag = zonas_nav_diagonais(ruas[:n_av], tipos[:n_av], mata)
    print("zonas de estrada nas diagonais:", len(nav_diag), "trechos,",
          round(sum(LineString(p["pontos"]).length for p in nav_diag)), "tiles", flush=True)

    cfg = {
        "mapName": kit["mapName"], "title": kit["title"], "modId": kit["mapName"],
        "south": mold.bbox[0], "west": mold.bbox[1], "north": mold.bbox[2], "east": mold.bbox[3],
        "metersPerTile": 1.0, "drawnOnly": True, "standalone": True,
        "cell": [mold.kx, mold.ky],
        # spawn_density = teto de zumbis por pedaço do mapa (P19: o máximo do
        # centro de Louisville no jogo original; medido em 08/11/2026 = 7)
        # max_levels: o KnoxMap corta qualquer prédio em 6 andares se não disser (U19)
        # mata mais rala (U9: usuário achou densa de novo no Rio piloto; antes 0.5 / 0.7)
        # basement_share: porão em casas e prédios de apartamento (U14). O KnoxMap
        # põe 40% e enche o porão de apartamento de lavanderia de moedas; no
        # Brasil quase não existe. Escola, hospital, delegacia etc. seguem com porão.
        "settings": {"basement_share": float(kit.get("porao_casas", 0.0)),
                     "align_streets": 0, "straight_roads": 2, "forest_density": 0.3, "tree_density": 0.45,
                     "spawn_density": int(kit.get("teto_zumbis", 7)),
                     "max_levels": int(kit.get("andares_max", 6))},
        "extraTags": ["shop", "amenity", "lanes", "width", "name", "rsb_copia", "rsb_frente"],
        "kitLojas": "kits/lojas",
        "sketch": {"type": "FeatureCollection", "features": feats},
        # Praia: zonas "Beach" fixas na areia (U18); mata e lago, escolhidas pelo script
        # vagasRua: vagas de carro no meio-fio (K11: o KnoxMap só cria ~120 na cidade toda)
        "zonasHistorias": {"engarrafamento": False, "areasFixas": zonas_praia, "vagasRua": True,
                           "navPolilinhas": nav_diag,
                           "historias": [["Forest", 16, 16, 6], ["Lake", 14, 14, 1]]},
        "calcadao": calcadoes,          # D-45 (scripts/gerador/calcadao.py)
        "centrarFaixas": True,          # U13 (scripts/gerador/faixas.py)
        "semFaixasPedestre": True,      # U46 (faixas de pedestre do KnoxMap fora do lugar)
        "saidasEstacionamento": resumo.get("saidas", []),   # U41 (scripts/gerador/saidas.py)
        # D-49: áreas reservadas (tiles do mundo), para o conferidor (scripts/conferir_mapa.py)
        "reservasD49": [{"nome": n, "anel": [[round(x, 1), round(y, 1)] for x, y in p.exterior.coords]}
                        for n, _t, g in reservas for p in poligonos(g)],
        # Etapa 2.4: plataformas dos marcos, carimbadas depois de compilar (scripts/gerador/marcos.py)
        "marcos": [{k: m[k] for k in ("nome", "tipo", "centro_tiles", "meio_lado", "entrada", "largura_entrada",
                                     "meio_pedestal", "estacionamento", "trilha", "modelo") if k in m} for m in kit.get("marcos", [])],
        # Etapa 2.7 (D-26/D-27): relevo visual do Viewpoint, gravado na instalação (scripts/gerador/relevo.py)
        "relevo": kit.get("relevo"),
        # D-28 (04/12/2026): morros só visuais, sem subir (scripts/gerador/morro_visual.py)
        "morrosVisuais": kit.get("morros_visuais") or [],
        "limparOrla": True,            # U25 (scripts/gerador/limpar_orla.py)
        # Desligado (usuário, 08/11/2026): a borda do asfalto com meios-tiles em rua
        # diagonal ficou feia; avenida diagonal fica com a calçada em degraus até o
        # Kit Brasil. As ruas internas são retas (D-43). Script guardado em diagonais.py.
        "semCalcadaDiagonal": False,
        # quadras de vôlei na areia (scripts/gerador/praia_quadras.py), em pixels do desenho
        "quadrasPraia": [{k: (v if k == "tipo" else v - (mold.X0 if k in ("x", "x0", "x1", "rx0", "rx1") else mold.Y0))
                          for k, v in rede.items()} for _r, rede in quadras],
    }
    # Etapa 2.5 (28/12/2026): engarrafamentos (scripts/gerador/cenas.py); só as avenidas que este mapa tem
    if kit.get("cenas"):
        no_mapa = {t[2] for t in tipos if t[2]}
        cfg["cenas"] = [c for c in kit["cenas"] if not c.get("avenida") or c["avenida"] in no_mapa]
        cfg["tetoZumbis"] = int(kit.get("teto_zumbis", 7))
    saida.write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf-8")
    figura(png, mold, [("mar", mar), ("forest", mata), ("urbano", urbano)]
           + [(k, v) for k, v in areas.items() if k in ("sand", "park", "cemetery", "pitch", "scrub")]
           + [("sand", praia), ("lagoa", lagoas)],
           [(k, l) for (k, _w, _n), l in zip(tipos, ruas)], lotes_)
    resumo.update({"moldura_tiles": [mold.X0, mold.Y0, mold.W, mold.H], "cell_knoxmap": [mold.kx, mold.ky],
                   "avenidas": n_av, "tocos_aparados": tocos, "ruas_preenchimento": len(infill), "ruas_miolo": len(miolo),
                   "lojas_reais": len(lojas), "desenhos": len(feats),
                   "praias": [{"nome": p["nome"], "costa_tiles": round(p["costa"].length),
                               "areia_nova_tiles2": round(p["faixa_mar"].area)} for p in praias_],
                   "zonas_praia": len(zonas_praia),
                   "reservas_d49": {n: round(g.area) for n, _t, g in reservas},
                   "lotes_orla": {k: sum(1 for kind, g, _t in lotes_ if g.geom_type == "Polygon"
                                         and kind == k and any(r.contains(g.centroid) for r, _f in orla_regs))
                                  for k in ("apartments", "house", "shop")}})
    print(json.dumps(resumo, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
