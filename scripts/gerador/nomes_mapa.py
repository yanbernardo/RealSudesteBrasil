"""Nomes no mapa do jogo (tecla M), Etapa 2.6 / U12: bairros, praias, mar, lagoa, marcos e ruas.

Como o jogo escreve nomes (lido do Lua e do Java da versão instalada):
  worldmap-annotations.lua  na pasta do mapa; MapUtils.initDefaultAnnotations chama a função que o
                            arquivo devolve. Cada nome = texto, camada de estilo, x, y (tiles do mundo),
                            tamanho (setScale) e giro (graus, positivo = sentido anti-horário).
                            A cor 0,0,0,0 quer dizer "use a cor da camada".
  streets.xml               ruas com nome; o jogo escreve o nome ao longo da linha sozinho.
Camadas do jogo (ISMapDefinitions.lua, initDefaultTextLayersV3) e zoom em que aparecem:
  text-town          preto, zoom até 13 (some em 13,5)       -> nome da cidade
  text-place         branco com contorno, de 13,5 a 16,5      -> bairros e praias
  text-building      igual                                     -> marcos
  text-water-nofade  azul, sempre                              -> mar, baía, lagoa
O min/max de zoom por nome (setMinZoom) não vale para texto (o Java calcula e não usa): quem manda é a
camada. Altura da linha, em tiles = altura da camada (48, ou 32 na água) x tamanho. Acento só como
escape decimal (\\195\\161): o leitor de Lua do jogo guarda 1 byte por letra e lê o texto como UTF-8.

Nenhum nome de favela entra (D-53): nem os do kit, nem lugar do OSM dentro do círculo delas.

Uso (Python do .venv do KnoxMap, da pasta do projeto):
  python -I -X utf8 scripts/gerador/nomes_mapa.py <KnoxMap> <mapa> <pasta de saída> [--figura x.png]
No pipeline (depois de instalar): nomes_mapa.gravar(knox, nome, pasta_do_mapa_no_mod)
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
import unicodedata
import xml.etree.ElementTree as ET
from pathlib import Path
from xml.sax.saxutils import quoteattr

RAIZ = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))

CEL_KNOX = 300
# camada: (altura da linha, fonte, grupo de zoom); nomes do mesmo grupo não podem se encostar
CAMADAS = {"text-town": (48, "sdfBold", "longe"), "text-place": (48, "sdfBoldItalic", "perto"),
           "text-building": (48, "sdfBoldItalic", "perto"), "text-water-nofade": (32, "sdfBold", "sempre"),
           "text-note": (40, "handwritten", "sempre")}
# tamanho por tipo (hierarquia): cidade > mar > bairro > bairro pequeno > marco > praia
TAMANHO = {"cidade": 1.6, "mar": 1.3, "lagoa": 0.42, "enseada": 0.42, "bairro": 0.46, "sub": 0.34,
           "marco": 0.36, "praia": 0.31}
# águas que os dados baixados não trazem com nome: (nome no mapa, tipo, lat, lon, giro)
AGUAS = [("OCEANO ATLÂNTICO", "mar", -23.0085, -43.1950, 0), ("BAÍA DE<br>GUANABARA", "mar", -22.9180, -43.1430, 0),
         ("ENSEADA DE<br>BOTAFOGO", "enseada", -22.9455, -43.1735, 0)]
# áreas grandes sem ponto nos dados: (nome, tipo, lat, lon)
AREAS = [("PARQUE NACIONAL<br>DA TIJUCA", "sub", -22.9480, -43.2330), ("NITERÓI", "bairro", -22.9080, -43.1310)]
CIDADES = [("RIO DE JANEIRO", -22.9470, -43.1950)]
# nomes de comunidades que nunca saem, mesmo que o kit não as liste
FAVELA_RE = re.compile(r"^(morro|favela|comunidade|complexo|parque uniao|vila do|vila rica|conjunto)\b")
FAVELAS = {"rocinha", "vidigal", "mangueira", "santa marta", "dona marta", "cantagalo", "pavao-pavaozinho",
           "chapeu mangueira", "babilonia", "mare", "alemao", "cidade de deus", "jacarezinho", "manguinhos",
           "providencia", "tabajaras", "cabritos", "prazeres", "fallet", "fogueteiro", "coroa", "turano",
           "borel", "salgueiro", "formiga", "tavares bastos", "pereira da silva", "azevedo lima", "sao carlos"}
# estes barram também dentro de um nome maior ("Praia do Vidigal")
DENTRO_RE = re.compile(r"\b(rocinha|vidigal|dona marta|cantagalo|pavao-pavaozinho|chapeu mangueira|cidade de deus|jacarezinho)\b")
MORROS_OK = {"morro da urca", "morro dois irmaos"}       # morros de pedra famosos, não são comunidade

# D-54 (28/12/2026): estes dois são bairros oficiais e saem no mapa; só o nome exato, as outras seguem barradas (D-53)
LIBERADOS = {"rocinha", "vidigal", "praia do vidigal"}


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", re.sub(r"\(.*?\)", " ", s)).strip()


def nomes_de_favela(kit: dict) -> set[str]:
    ns = set(FAVELAS)
    for f in kit.get("favelas", []):
        ns.update(p for p in re.split(r" e ", _norm(f["nome"])) if p)
        ns.add(_norm(f["nome"]))
    return ns


def eh_favela(nome: str, proibidos: set[str]) -> bool:
    n = _norm(nome.replace("<br>", " "))
    return n not in MORROS_OK and n not in LIBERADOS and (n in proibidos or bool(FAVELA_RE.match(n) or DENTRO_RE.search(n)))


def achar_kit(nome: str) -> dict:
    for p in sorted((RAIZ / "kits" / "cidades").glob("*.json")):
        k = json.loads(p.read_text(encoding="utf-8"))
        if k.get("mapName") == nome:
            if "herda" in k:                        # kit que acrescenta a outro (Rio completo)
                sys.path.insert(0, str(RAIZ / "scripts" / "gerador"))
                from cidade import carregar_kit
                k = carregar_kit(p)
            return k
    raise SystemExit(f"nenhum kit de cidade com mapName {nome}")


class Fonte:
    """Largura real do texto, do .fnt do jogo (xadvance), em frações da altura da linha."""
    def __init__(self, media: Path | None):
        self.tab = {}
        for f in ("sdfBold", "sdfBoldItalic"):
            p = media / "fonts" / f"{f}.fnt" if media else None
            if p and p.exists():
                t = p.read_text(encoding="utf-8", errors="replace")
                alt = int(re.search(r"lineHeight=(\d+)", t).group(1))
                self.tab[f] = {int(a): int(b) / alt for a, b in
                               re.findall(r"char id=(\d+)\s.*?xadvance=(-?\d+)", t)}

    def largura(self, texto: str, fonte: str) -> float:
        t = self.tab.get(fonte) or {}
        return max(sum(t.get(ord(c), 0.45) for c in linha) for linha in re.split(r"<br>", texto, flags=re.I))


class Nome:
    def __init__(self, texto, camada, tam, x, y, giro=0.0, tipo=""):
        self.texto, self.camada, self.tam, self.x, self.y, self.giro, self.tipo = texto, camada, tam, x, y, giro, tipo

    def caixa(self, fonte: Fonte, folga=0.0):
        from shapely import affinity
        from shapely.geometry import box
        alt, f, _g = CAMADAS[self.camada]
        w = fonte.largura(self.texto, f) * alt * self.tam / 2 + folga
        # a letra ocupa ~3/4 da altura da linha
        h = (len(re.split(r"<br>", self.texto, flags=re.I)) - 0.25) * alt * self.tam / 2 + folga
        return affinity.rotate(box(self.x - w, self.y - h, self.x + w, self.y + h), -self.giro, origin=(self.x, self.y))


def conflita(a: Nome, b: Nome) -> bool:
    ga, gb = CAMADAS[a.camada][2], CAMADAS[b.camada][2]
    return ga == gb or "sempre" in (ga, gb)


def duas_linhas(t: str, maximo=11) -> str:
    """Quebra o nome em linhas parecidas (<br>, como 'Cardinal<br>Plaza' do jogo)."""
    p = t.split(" ")
    if len(t) <= maximo or len(p) < 2:
        return t
    return "<br>".join(min(((" ".join(p[:i]), " ".join(p[i:])) for i in range(1, len(p))),
                           key=lambda s: (max(len(s[0]), len(s[1])), len(s[0]))))


# ---------------------------------------------------------------- leitura do mapa pronto
def ler_worldmap(xml: Path):
    """(água, prédios) do worldmap.xml em tiles do mundo."""
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    agua, pred = [], []
    for c in ET.parse(xml).getroot():
        ox, oy = int(c.get("x")) * CEL_KNOX, int(c.get("y")) * CEL_KNOX
        for f in c.iter("feature"):
            chaves = {p.get("name") for p in f.iter("property")}
            alvo = agua if "water" in chaves else pred if "building" in chaves else None
            if alvo is None:
                continue
            for co in f.iter("coordinates"):
                pts = [(int(q.get("x")) + ox, int(q.get("y")) + oy) for q in co]
                if len(pts) > 2:
                    alvo.append(Polygon(pts).buffer(0))
    return unary_union([a.buffer(0.7) for a in agua]).buffer(-0.7), pred


def ler_ruas(xml: Path) -> list[tuple[str, int, list]]:
    return [(s.get("name"), int(s.get("width")), [(float(p.get("x")), float(p.get("y"))) for p in s.iter("point")])
            for s in ET.parse(xml).getroot()]


def area_do_mapa(knox: Path, nome: str):
    out = knox / "output" / nome
    info = json.loads((out / f"{nome}_info.json").read_text(encoding="utf-8"))
    pl = json.loads((out / "placement.json").read_text(encoding="utf-8"))
    x0, y0 = int(pl.get("cell_x") or 0) * CEL_KNOX, int(pl.get("cell_y") or 0) * CEL_KNOX
    return x0, y0, x0 + int(info["width_tiles"]), y0 + int(info["height_tiles"])


def _elementos(p: Path) -> list:
    if not p.exists():
        return []
    d = json.loads(p.read_text(encoding="utf-8"))
    return d.get("elements", d) if isinstance(d, dict) else d


def _projetor(knox: Path, nome: str):
    sys.path.insert(0, str(knox))
    from generator.rendering.projection import Projector
    info = json.loads((knox / "output" / nome / f"{nome}_info.json").read_text(encoding="utf-8"))
    b = info["bbox"]
    return info, Projector.build(b["south"], b["west"], b["north"], b["east"], info["meters_per_tile"],
                                 info.get("rotation", 0.0))


def areias(knox: Path, nome: str) -> list:
    """Polígonos de areia do nosso desenho, em tiles do mundo."""
    from shapely.geometry import Polygon
    _i, pj = _projetor(knox, nome)
    x0, y0, _a, _b = area_do_mapa(knox, nome)
    d = json.loads((knox / "output" / nome / f"{nome}_sketch.geojson").read_text(encoding="utf-8"))
    return [Polygon([(x + x0, y + y0) for x, y in (pj.to_px(la, lo) for lo, la in f["geometry"]["coordinates"][0])]).buffer(0)
            for f in d["features"] if f["properties"].get("kind") == "sand"]


# ---------------------------------------------------------------- ruas
def ruas_sem_nome(knox: Path, nome: str) -> list:
    """Linhas (tiles do mundo) das ruas desenhadas sem nome, onde o KnoxMap as pôs de verdade."""
    sys.path.insert(0, str(knox))
    from generator import osm
    from generator.octilinear import replay
    from generator.renderer import classify
    from knoxbuild import worldmap as wm
    from shapely.geometry import LineString
    from shapely.ops import linemerge, unary_union
    out = knox / "output" / nome
    info, pj = _projetor(knox, nome)
    feats = osm.load_cache(str(out / info["osm_cache"]), tuple(info["osm_bbox"]), filters=None) or []
    if info.get("straight_roads"):
        replay(feats, pj, classify, wm._is_polygon, info, str(out), nome)
    x0, y0, _x1, _y1 = area_do_mapa(knox, nome)
    ls = []
    for f in feats:
        t = f.tags or {}
        if f.kind == "node" or "highway" not in t or t.get("name") or wm._is_polygon(f):
            continue
        l = wm._line(f, pj)
        if l is not None and l.length >= 1:
            ls.append(LineString([(x + x0, y + y0) for x, y in l.coords]))
    if not ls:
        return []
    m = linemerge(unary_union(ls))
    return [g for g in getattr(m, "geoms", [m]) if g.length >= 25]


def _dir(l, d):
    a, b = l.interpolate(max(0, d - 4)), l.interpolate(min(l.length, d + 4))
    return math.degrees(math.atan2(b.y - a.y, b.x - a.x)) % 180


def batizar(linhas: list, usados: set[str], dados: Path, proibidos: set[str], raio=22.0, ang=35.0,
            teto=20.0, locais=None):
    """Dá a cada rua sem nome o da rua real mais parecida (perto e paralela), sem repetir. A rua de jogo
    é moldada (D-43), então vale a mais próxima dentro de `raio` tiles (15 m cada)."""
    import grade
    from shapely.geometry import LineString
    from shapely.ops import unary_union
    from shapely.strtree import STRtree
    peso = {"primary": 0, "secondary": 1, "tertiary": 3, "residential": 6}
    trechos, nomes = [], []
    for arq in (dados / "vias.json", locais or dados / "ruas_locais.json"):
        for e in _elementos(arq):
            t = e.get("tags") or {}
            if t.get("highway") not in peso or not t.get("name") or len(e.get("geometry") or []) < 2:
                continue
            if len(t["name"].split()[-1]) < 2 or eh_favela(t["name"], proibidos) or _norm(t["name"]).startswith(("tunel", "viaduto", "elevado", "ponte",
                                                                             "acesso", "alca", "passagem", "mergulhao")):
                continue
            trechos.append(LineString([grade.latlon_para_tile_real(p["lat"], p["lon"]) for p in e["geometry"]]))
            nomes.append((t["name"], peso[t["highway"]]))
    arv = STRtree(trechos)
    ja = {_norm(u) for u in usados}
    pares = []
    for i, l in enumerate(linhas):
        n = max(3, int(l.length // 8))
        nota = {}
        for k in range(n):
            d = l.length * (k + 0.5) / n
            p = l.interpolate(d)
            a = _dir(l, d)
            melhor = {}
            for j in arv.query(p.buffer(raio)):
                tr = trechos[j]
                q = tr.distance(p)
                da = abs(_dir(tr, tr.project(p)) - a)
                if q <= raio and min(da, 180 - da) <= ang:
                    nm = nomes[j]
                    melhor[nm[0]] = min(melhor.get(nm[0], 99), q + nm[1])
            for nm, v in melhor.items():
                nota.setdefault(nm, []).append(v)
        for nm, vs in nota.items():
            if len(vs) >= 0.5 * n and _norm(nm) not in ja:      # acompanha pelo menos metade da rua
                pares.append((sum(vs) / len(vs) + 12 * (1 - len(vs) / n), i, nm))
    feito, res = {}, []
    for v, i, nm in sorted(pares):
        if v > teto or i in feito or _norm(nm) in ja:
            continue
        feito[i] = nm
        ja.add(_norm(nm))
        res.append((nm, linhas[i], round(v, 1)))
    return res


def limpar_repetidas(ruas: list) -> tuple[list, int]:
    """Tira o trecho que corre por cima de outro com o mesmo nome (o nome saía escrito duas vezes)."""
    from shapely.geometry import LineString
    fica, fora = [], 0
    for r in sorted(ruas, key=lambda r: -LineString(r[2]).length):
        l = LineString(r[2])
        if any(o[0] == r[0] and l.intersection(LineString(o[2]).buffer(5)).length > 0.8 * l.length for o in fica):
            fora += 1
            continue
        fica.append(r)
    return sorted(fica, key=lambda r: r[0]), fora


def gravar_ruas(ruas: list, destino: Path) -> None:
    ls = ['<streets version="1">']
    for n, larg, pts in ruas:
        for i in range(0, max(1, len(pts) - 1), 31):          # até 32 pontos por trecho (limite do jogo, ver KnoxMap)
            ls += [f'    <street name={quoteattr(n)} width="{larg}">', "        <points>"]
            ls += [f'            <point x="{x:.1f}" y="{y:.1f}"/>' for x, y in pts[i:i + 32]]
            ls += ["        </points>", "    </street>"]
    destino.write_text("\n".join(ls + ["</streets>"]) + "\n", encoding="utf-8", newline="\n")


# ---------------------------------------------------------------- nomes
def _colocar(n: Nome, postos: list[Nome], fonte: Fonte, area, custo, raio=48, passo=4, folga=3.0) -> bool:
    """Procura, em volta do lugar real, a posição mais barata que não encosta em nenhum nome."""
    x0, y0 = n.x, n.y
    outros = [o.caixa(fonte) for o in postos if conflita(n, o)]
    melhor = None
    for dx in range(-raio, raio + 1, passo):
        for dy in range(-raio, raio + 1, passo):
            if dx * dx + dy * dy > raio * raio:
                continue
            n.x, n.y = x0 + dx, y0 + dy
            c = n.caixa(fonte, folga)
            if not area.contains(c) or any(c.intersects(o) for o in outros):
                continue
            v = math.hypot(dx, dy) + custo(c)
            if melhor is None or v < melhor[0]:
                melhor = (v, n.x, n.y)
    if melhor is None:
        n.x, n.y = x0, y0
        return False
    n.x, n.y = round(melhor[1]), round(melhor[2])
    return True


def montar(knox: Path, nome: str, kit: dict | None = None):
    """(nomes, avisos, contexto)"""
    import grade
    import knoxpaths
    from shapely.geometry import LineString, Point, Polygon, box
    from shapely.ops import unary_union
    kit = kit or achar_kit(nome)
    out = knox / "output" / nome
    dados = RAIZ / "dados" / kit.get("dados", "")
    x0, y0, x1, y1 = area_do_mapa(knox, nome)
    fonte = Fonte(knoxpaths.pz_media_dir())
    agua, _p = ler_worldmap(out / "worldmap.xml")
    area = box(x0 + 2, y0 + 2, x1 - 2, y1 - 2)
    recorte = Polygon([grade.latlon_para_tile_real(la, lo) for lo, la in kit["recorte"]]).buffer(25)
    proibidos = nomes_de_favela(kit)
    circulos = [Point(f["centro_tiles"]).buffer(f["raio"]) for f in kit.get("favelas", [])]
    baixa = {_norm(n) for n in (kit.get("classes") or {}).get("baixa", [])}
    postos, avisos = [], []

    # nome de lugar evita cobrir as ruas com nome (o jogo escreve o nome delas por cima)
    vias = unary_union([LineString(r[2]).buffer(6) for r in ler_ruas(out / "streets.xml")])

    def tile(la, lo):
        return grade.latlon_para_tile_real(la, lo)

    def na_agua(c):                     # nome de terra: evita cair na água
        return 60 * c.intersection(agua).area / c.area + 40 * c.intersection(vias).area / c.area

    def fora_da_agua(c):
        return 3000 * (1 - c.intersection(agua).area / c.area)

    def por(n, custo, **k):
        if eh_favela(n.texto, proibidos):
            avisos.append(f"nome de favela barrado: {n.texto}")
        elif _colocar(n, postos, fonte, area, custo, **k):
            postos.append(n)
        else:
            avisos.append(f"sem lugar para o nome: {n.texto}")

    # notas de autoria do KnoxMap e do OpenStreetMap: ficam como estão (licença)
    notas = ler_anotacoes(out / "worldmap-annotations.lua")
    notas = [n for n in notas if n.camada == "text-note"]
    postos += notas

    for t, la, lo in CIDADES:
        x, y = tile(la, lo)
        if area.contains(Point(x, y)):
            por(Nome(t, "text-town", TAMANHO["cidade"], x, y, 0, "cidade"), na_agua, raio=80, passo=8)
    for t, tipo, la, lo, g in AGUAS:
        x, y = tile(la, lo)
        if area.contains(Point(x, y)):
            por(Nome(t, "text-water-nofade", TAMANHO[tipo], x, y, g, tipo), fora_da_agua, raio=100, passo=5)
    for e in _elementos(dados / "agua.json"):
        t = e.get("tags") or {}
        b = e.get("bounds")
        if b and _norm(t.get("name", "")).startswith("lagoa"):
            x, y = tile((b["minlat"] + b["maxlat"]) / 2, (b["minlon"] + b["maxlon"]) / 2)
            if area.contains(Point(x, y)):
                p = t["name"].upper().split(" ")
                txt = "<br>".join([p[0], " ".join(p[1:-1]), p[-1]]) if len(p) >= 4 else "<br>".join(p)
                por(Nome(txt, "text-water-nofade", TAMANHO["lagoa"], x, y, 0, "lagoa"), fora_da_agua, raio=60)

    # praias: ao longo da costa, do lado do mar
    praias_kit = [LineString([tile(p["de"][1], p["de"][0]), tile(p["ate"][1], p["ate"][0])]).buffer(75)
                  for p in kit.get("praias", [])]
    areia = areias(knox, nome)
    vistas = {}
    for e in _elementos(dados / "areas.json"):
        t = e.get("tags") or {}
        nm = t.get("name", "")
        if t.get("natural") != "beach" or not nm.startswith("Praia "):
            continue
        g, b = e.get("geometry"), e.get("bounds")
        if g:
            pts = [tile(p["lat"], p["lon"]) for p in g]
        elif b:                                         # relação sem desenho: o meio da caixa
            pts = [tile((b["minlat"] + b["maxlat"]) / 2, (b["minlon"] + b["maxlon"]) / 2)]
        else:
            continue
        x, y = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
        # só praia que tem areia no nosso mapa
        if any(k.contains(Point(x, y)) for k in praias_kit) and any(a.distance(Point(x, y)) < 6 for a in areia):
            vistas.setdefault(nm, (x, y))
    for nm, (x, y) in sorted(vistas.items()):
        costa = agua.boundary.intersection(area.buffer(-3))
        p = costa.interpolate(costa.project(Point(x, y))) if costa.geom_type == "LineString" else \
            min(costa.geoms, key=lambda g: g.distance(Point(x, y)))
        if costa.geom_type != "LineString":
            p = p.interpolate(p.project(Point(x, y)))
        viz = costa.intersection(p.buffer(45))
        ps = [c for g in getattr(viz, "geoms", [viz]) for c in LineString(g).segmentize(4).coords]
        mx, my = sum(a for a, _ in ps) / len(ps), sum(b for _, b in ps) / len(ps)
        sxx, syy = sum((a - mx) ** 2 for a, _ in ps), sum((b - my) ** 2 for _, b in ps)
        sxy = sum((a - mx) * (b - my) for a, b in ps)
        ang = math.degrees(0.5 * math.atan2(2 * sxy, sxx - syy))       # na tela, y para baixo
        giro = round((-ang + 90) % 180 - 90, 1)                        # leitura sempre da esquerda para a direita
        nx, ny = -math.sin(math.radians(ang)), math.cos(math.radians(ang))
        if not agua.contains(Point(p.x + nx * 12, p.y + ny * 12)):
            nx, ny = -nx, -ny
        n = Nome(nm, "text-place", TAMANHO["praia"], p.x + nx * 14, p.y + ny * 14, giro, "praia")
        por(n, fora_da_agua, raio=36)

    for t, tipo, la, lo in AREAS:
        x, y = tile(la, lo)
        if area.contains(Point(x, y)):
            por(Nome(t, "text-place", TAMANHO[tipo], x, y, 0, tipo), na_agua, raio=60)

    # bairros
    classe = {}
    for e in _elementos(RAIZ / "dados" / "osm_rj" / "lugares.json"):
        t = e.get("tags") or {}
        nm, pl = t.get("name"), t.get("place")
        if pl not in ("suburb", "quarter", "neighbourhood") or not nm or "lat" not in e:
            continue
        x, y = tile(e["lat"], e["lon"])
        pt = Point(x, y)
        if _norm(nm) in LIBERADOS:
            if not area.buffer(-12).contains(pt):               # o ponto do OSM caiu fora: o pedaço que há no mapa
                pt = next((c.centroid for f, c in zip(kit.get("favelas", []), circulos)
                           if _norm(f["nome"]) == _norm(nm) and area.contains(c.centroid)), None)
            if pt:
                classe[nm] = (0, pt.x, pt.y)
            continue
        if not (area.contains(pt) and recorte.contains(pt)) or eh_favela(nm, proibidos):
            continue
        if any(c.contains(pt) for c in circulos) or (pl != "suburb" and _norm(nm) in baixa and pl == "neighbourhood"):
            continue
        classe.setdefault(nm, (0 if pl == "suburb" else 1, x, y))
    for nm, (o, x, y) in sorted(classe.items(), key=lambda kv: (kv[1][0], kv[0])):
        tipo = "sub" if o else "bairro"
        por(Nome(duas_linhas(nm.upper()), "text-place", TAMANHO[tipo], x, y, 0, tipo), na_agua)

    # marcos: os do kit (com "nome_mapa" para trocar o nome, ou false para não escrever) e os picos
    itens = []
    for m in kit.get("marcos", []) + kit.get("predios_marco", []) + kit.get("reservas", []):
        nm = m.get("nome_mapa", re.sub(r"\s*\(.*?\)", "", m["nome"]).split(" e Parque")[0])
        if not nm or nm.startswith("Ponta entre") or m.get("tipo") == "cenario":
            continue
        itens.append((nm, *(m.get("centro_tiles") or tile(m["lat"], m["lon"]))))
    for p in (kit.get("relevo") or {}).get("picos", []):
        if p["nome"] != "Corcovado":                # o Cristo já marca o Corcovado
            itens.append((p["nome"], *tile(p["lat"], p["lon"])))
    ja = {_norm(n.texto.replace("<br>", " ")) for n in postos}
    for nm, x, y in itens:
        if _norm(nm) not in ja and area.contains(Point(x, y)):
            por(Nome(duas_linhas(nm, 13), "text-building", TAMANHO["marco"], x, y, 0, "marco"),
                lambda c: 40 * c.intersection(vias).area / c.area, raio=52)
    return postos, avisos, {"fonte": fonte, "agua": agua, "area": (x0, y0, x1, y1), "proibidos": proibidos,
                            "dados": dados, "kit": kit}


def ler_anotacoes(lua: Path) -> list[Nome]:
    """Os nomes de um worldmap-annotations.lua (do jogo, do KnoxMap ou nosso)."""
    from knoxbuild.worldmap import lua_text
    t = lua.read_text(encoding="utf-8")
    res = []
    for b in re.split(r"(?=symbol = symbolsAPI:addUntranslatedText)", t)[1:]:
        m = re.match(r'symbol = symbolsAPI:addUntranslatedText\(("(?:[^"\\]|\\.)*"), "([^"]+)", (-?[\d.]+), (-?[\d.]+)\)', b)
        s, r = re.search(r"setScale\(([\d.]+)\)", b), re.search(r"setRotation\((-?[\d.]+)\)", b)
        if m:
            res.append(Nome(lua_text(m[1]), m[2], float(s[1]), float(m[3]), float(m[4]), float(r[1]) if r else 0.0))
    return res


def texto_lua(nomes: list[Nome]) -> str:
    from knoxbuild.worldmap import lua_string
    ls = ["return function(mapUI)", "\tlocal mapAPI = mapUI.javaObject:getAPIv3()",
          "\tlocal symbolsAPI = mapAPI:getSymbolsAPIv2()", "\tlocal symbol"]
    for n in nomes:
        ls += [f'\tsymbol = symbolsAPI:addUntranslatedText({lua_string(n.texto)}, "{n.camada}", {round(n.x)}, {round(n.y)})',
               "\tsymbol:setRGBA(0.000, 0.000, 0.000, 0.000)", f"\tsymbol:setScale({n.tam:.3f})",
               "\tsymbol:setAnchor(0.50, 0.50)", f"\tsymbol:setRotation({n.giro % 360:.1f})",
               "\tsymbol:setMatchPerspective(true)", "\tsymbol:setApplyZoom(true)", "\tsymbol:setMinZoom(0.00)",
               "\tsymbol:setMaxZoom(24.00)", "\tsymbol:setUserDefined(false)", ""]
    return "\n".join(ls + ["end"]) + "\n"


def gravar(knox, nome: str, destino, locais=None) -> dict:
    """Grava worldmap-annotations.lua e streets.xml na pasta do mapa (destino). Parte sempre dos arquivos
    originais de output/<nome>, então pode rodar de novo quantas vezes quiser."""
    knox, destino = Path(knox), Path(destino)
    sys.path.insert(0, str(knox))
    postos, avisos, ctx = montar(knox, nome)
    destino.mkdir(parents=True, exist_ok=True)
    (destino / "worldmap-annotations.lua").write_text(texto_lua(postos), encoding="ascii", newline="\n")
    ruas, fora = limpar_repetidas(ler_ruas(knox / "output" / nome / "streets.xml"))
    linhas = ruas_sem_nome(knox, nome)
    novas = batizar(linhas, {r[0] for r in ruas}, ctx["dados"], ctx["proibidos"], locais=locais)
    ruas += [(n, 6, [(x, y) for x, y in l.coords]) for n, l, _v in novas]
    gravar_ruas(sorted(ruas, key=lambda r: r[0]), destino / "streets.xml")
    tipos = {}
    for n in postos:
        tipos[n.tipo or "nota"] = tipos.get(n.tipo or "nota", 0) + 1
    return {"nomes": tipos, "ruas_com_nome": len({r[0] for r in ruas}), "ruas_batizadas": len(novas),
            "ruas_ainda_sem_nome": len(linhas) - len(novas), "trechos_repetidos_tirados": fora, "avisos": avisos,
            "batizadas": [f"{n} ({v})" for n, _l, v in novas]}


def conferir(knox, nome: str, pasta, kit: dict | None = None) -> list[str]:
    """Regra `nomes_mapa` do conferidor: lista de erros (vazia = aprovado)."""
    knox, pasta = Path(knox), Path(pasta)
    sys.path.insert(0, str(knox))
    import knoxpaths
    from shapely.geometry import LineString, box
    kit = kit or achar_kit(nome)
    erros = []
    bruto = (pasta / "worldmap-annotations.lua").read_bytes()
    if any(b > 126 for b in bruto):
        erros.append("worldmap-annotations.lua com letra fora do ASCII (o jogo não lê)")
    nomes = ler_anotacoes(pasta / "worldmap-annotations.lua")
    if len(nomes) != bruto.count(b"addUntranslatedText"):
        erros.append("anotação que o leitor não entendeu")
    x0, y0, x1, y1 = area_do_mapa(knox, nome)
    fonte = Fonte(knoxpaths.pz_media_dir())
    proib = nomes_de_favela(kit)
    ruas = ler_ruas(pasta / "streets.xml")
    for t in [n.texto for n in nomes] + [r[0] for r in ruas]:
        if eh_favela(t, proib):
            erros.append(f"nome de favela no mapa (D-53): {t}")
    meus = [n for n in nomes if n.camada != "text-note"]
    if not any("OpenStreetMap" in n.texto for n in nomes) or not any("KnoxMap" in n.texto for n in nomes):
        erros.append("faltam os créditos do OpenStreetMap ou do KnoxMap")
    if len(meus) < 15:
        erros.append(f"só {len(meus)} nomes (mínimo 15)")
    m = box(x0, y0, x1, y1)
    for i, a in enumerate(meus):
        if a.camada not in CAMADAS:
            erros.append(f"camada que o jogo não tem: {a.camada}")
            continue
        ca = a.caixa(fonte)
        if not m.contains(ca):
            erros.append(f"nome passa da borda: {a.texto}")
        erros += [f"nomes encostados: {a.texto} x {b.texto}" for b in meus[i + 1:]
                  if b.camada in CAMADAS and conflita(a, b) and ca.intersects(b.caixa(fonte))]
    for n, _l, pts in ruas:
        if not 2 <= len(pts) <= 32 or not m.buffer(2).contains(LineString(pts)):
            erros.append(f"rua fora do mapa ou com pontos demais: {n}")
    return erros


# ---------------------------------------------------------------- figura
def figura(knox, nome: str, pasta, png, zoom=2, grupo="perto", fundo=None) -> None:
    """Nomes por cima da visão de satélite, com a fonte do jogo e no tamanho que o jogo usa."""
    from PIL import Image, ImageDraw
    import knoxpaths
    knox, pasta = Path(knox), Path(pasta)
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    x0, y0, x1, y1 = area_do_mapa(knox, nome)
    if fundo and Path(fundo).exists():
        img = Image.open(fundo)
    else:
        import satelite
        img = satelite.montar(str(knox), str((knox / "output" / nome / "lots").resolve()), x0, y0, x1 - x0, y1 - y0)
        if fundo:
            img.save(fundo)
    img = img.convert("RGB").resize(((x1 - x0) * zoom, (y1 - y0) * zoom), Image.NEAREST)
    media = knoxpaths.pz_media_dir() / "fonts"
    cache = {}

    def fonte(f):
        if f not in cache:
            t = (media / f"{f}.fnt").read_text(encoding="utf-8", errors="replace")
            pg = {int(a): Image.open(media / b).convert("RGBA").getchannel("A")
                  for a, b in re.findall(r'page id=(\d+) file="([^"]+)"', t)}
            ch = {}
            for l in t.splitlines():
                if l.startswith("char id="):
                    d = dict(re.findall(r"(\w+)=(-?\d+)", l))
                    ch[int(d["id"])] = {k: int(v) for k, v in d.items()}
            cache[f] = (int(re.search(r"lineHeight=(\d+)", t)[1]), pg, ch)
        return cache[f]

    def texto(txt, f, alt_px, cor, contorno):
        lh, pg, ch = fonte(f)
        ls = re.split(r"<br>", txt, flags=re.I)
        larg = [sum(ch.get(ord(c), {"xadvance": 20})["xadvance"] for c in l) for l in ls]
        d = Image.new("L", (max(larg) + 24, lh * len(ls) + 24), 0)
        for i, l in enumerate(ls):
            x = 12 + (max(larg) - larg[i]) // 2
            for c in l:
                k = ch.get(ord(c))
                if not k:
                    continue
                g = pg[k["page"]].crop((k["x"], k["y"], k["x"] + k["width"], k["y"] + k["height"]))
                pos = (x + k["xoffset"], 12 + i * lh + k["yoffset"])
                a = Image.new("L", d.size, 0)
                a.paste(g, pos)
                from PIL import ImageChops
                d = ImageChops.lighter(d, a)
                x += k["xadvance"]
        e = alt_px / lh
        d = d.resize((max(1, round(d.width * e)), max(1, round(d.height * e))), Image.LANCZOS)
        r = Image.new("RGBA", d.size, (0, 0, 0, 0))
        if contorno:
            r.paste((0, 0, 0, 255), (0, 0), d.point(lambda v: max(0, min(255, (v - 105) * 12))))
        r.paste((*cor, 255), (0, 0), d.point(lambda v: max(0, min(255, (v - 118) * 14))))
        return r

    if grupo == "perto":
        from shapely.geometry import LineString
        for n, _l, pts in ler_ruas(pasta / "streets.xml"):        # o jogo repete e curva o nome; aqui, um no meio
            l = LineString(pts)
            t = texto(n, "sdfBold", 9.5 * zoom, (255, 255, 255), True)
            if t.width > l.length * zoom:
                continue
            a = l.interpolate(0.4, normalized=True)
            b = l.interpolate(0.6, normalized=True)
            g = (-math.degrees(math.atan2(b.y - a.y, b.x - a.x)) + 90) % 180 - 90
            t = t.rotate(g, expand=True, resample=Image.BICUBIC)
            p = l.interpolate(0.5, normalized=True)
            img.paste(t, (round((p.x - x0) * zoom - t.width / 2), round((p.y - y0) * zoom - t.height / 2)), t)
    for n in ler_anotacoes(pasta / "worldmap-annotations.lua"):
        alt, f, g = CAMADAS[n.camada]
        if g not in (grupo, "sempre"):
            continue
        cor = {"text-town": (0, 0, 0), "text-water-nofade": (4, 48, 125), "text-note": (0, 0, 0)}.get(n.camada, (255, 255, 255))
        t = texto(n.texto, "sdfBold" if f == "handwritten" else f, alt * n.tam * zoom, cor, cor == (255, 255, 255))
        t = t.rotate(n.giro, expand=True, resample=Image.BICUBIC)
        img.paste(t, (round((n.x - x0) * zoom - t.width / 2), round((n.y - y0) * zoom - t.height / 2)), t)
    img.save(png)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("knox")
    ap.add_argument("mapa")
    ap.add_argument("destino")
    ap.add_argument("--figura", default="")
    ap.add_argument("--fundo", default="")
    ap.add_argument("--so-conferir", action="store_true")
    ap.add_argument("--ruas-locais", default="", help="ruas residenciais (extrair_pbf.py); padrão dados/<kit>/ruas_locais.json")
    a = ap.parse_args()
    knox, dest = Path(a.knox).resolve(), Path(a.destino).resolve()
    sys.path.insert(0, str(knox))
    if not a.so_conferir:
        print(json.dumps(gravar(knox, a.mapa, dest, Path(a.ruas_locais).resolve() if a.ruas_locais else None), ensure_ascii=False, indent=1))
    erros = conferir(knox, a.mapa, dest)
    print("conferência:", "APROVADO" if not erros else "\n  ".join(["REPROVADO"] + erros))
    if a.figura:
        fig = Path(a.figura).resolve()
        fundo = Path(a.fundo).resolve() if a.fundo else None
        figura(knox, a.mapa, dest, fig, 2, "perto", fundo)
        figura(knox, a.mapa, dest, fig.with_stem(fig.stem + "_longe"), 1, "longe", fundo)
        print("figura:", fig)
    return 1 if erros else 0


if __name__ == "__main__":
    sys.exit(main())
