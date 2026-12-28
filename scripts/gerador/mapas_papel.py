"""Mapas de papel do saque: os do Kentucky passam a ser do Rio (D-57). Só Lua, textos e figuras, sem Java (D-06).

O jogo tem 14 itens de mapa (scripts/generated/items/map.txt), espalhados em centenas de listas de saque. Em vez de
mexer nas listas, o mod muda o que cada item É: o nome (Translate/*/ItemName.json, que vale mais que o do jogo) e o que
ele abre (`LootMaps.Init.<id>`). Assim banca, porta-luvas, bolso, lixo etc. já dão mapa do Rio, na mesma quantidade.
Ler o mapa revela a área dele no mapa do mundo: é o ISMap do jogo que faz, pelos limites que o Init define.

Mapas: um geral + um por região (no máximo 13). As regiões saem do kit da cidade: chave opcional
`"mapas_papel": [{"titulo": "Copacabana e Leme", "bairros": ["Copacabana", "Leme"]}, ...]`; sem ela, valem os grupos do
nascimento.py mais os bairros oficiais que sobrarem, juntados por vizinhança até caber. Os limites são medidos dos
prédios do mapa; nenhuma coordenada fica escrita aqui.

Grava no mod (`common/media`):
- lua/client/RSB/RSB_MapasPapel.lua
- lua/shared/Translate/<idioma>/ItemName.json (junta com o que já houver)
- textures/worldMap/RSB_papel_<n>.png (placa) e RSB_papel_<n>_legenda.png
- maps/<pasta do mapa>/papel/<n>/worldmap-annotations.lua e streets.xml (nomes e ruas só daquela área)

Rodar depois de nomes_mapa.gravar, que faz os nomes que este usa.

    python -I -X utf8 mapas_papel.py <KnoxMap> <mapa> <common/media do mod> <pasta do mapa> [--figuras pasta] [--so-conferir]
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import re
import shutil
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent.parent
for _p in (RAIZ / "scripts", RAIZ / "scripts" / "gerador"):
    sys.path.insert(0, str(_p))

LUA = Path("lua/client/RSB/RSB_MapasPapel.lua")
MARGEM, LADO_MIN, MIN_PREDIOS = 14, 240, 12
LETRA_REGIAO = 0.65             # no mapa de região (mais de perto) os nomes saem menores que no mapa do mundo
# cores do initDefaultStyleV1 do jogo e o nome de cada uma na legenda
PREDIOS = {"CommunityServices": ((139, 117, 235), "Serviços públicos"), "RetailAndCommercial": ((184, 205, 84), "Comércio"),
           "Industrial": ((56, 54, 53), "Industrial"), "Residential": ((210, 158, 105), "Residencial"),
           "RestaurantsAndEntertainment": ((245, 225, 60), "Restaurantes e lazer"),
           "Hospitality": ((127, 206, 225), "Hospedagem"), "Medical": ((229, 128, 151), "Serviços médicos"), "yes": ((210, 158, 105), None)}
VIAS = {"primary": (134, 125, 113), "secondary": (134, 125, 113), "tertiary": (171, 158, 143), "trail": (185, 122, 87)}
AGUA, MATA, PAPEL, BORDA = (59, 141, 149), (189, 197, 163), (219, 215, 192), (105, 80, 45)
CAMADAS_TEXTO = {"text-place": (255, 255, 255), "text-building": (255, 255, 255), "text-water-small": (4, 48, 125),
                 "text-water-medium": (4, 48, 125)}


# ------------------------------------------------------------------ jogo
def _media() -> Path:
    import knoxpaths
    return Path(knoxpaths.pz_media_dir())


def itens_do_jogo() -> dict[str, str]:
    """{item: id do mapa} de todos os itens de mapa com desenho do jogo instalado."""
    out = {}
    for t in (_media() / "scripts").rglob("*.txt"):
        s = t.read_text(encoding="utf-8", errors="replace")
        if "base:map" not in s:
            continue
        for nome, corpo in re.findall(r"^\s*item\s+(\w+)\s*\{(.*?)^\s*\}", s, re.S | re.M):
            m = re.search(r"^\s*Map\s*=\s*(\w+)", corpo, re.M)
            if m and re.search(r"ItemType\s*=\s*base:map\b", corpo):
                out[nome] = m.group(1)
    return out


def ordem_dos_itens(itens: dict[str, str]) -> list[str]:
    """Do mais comum ao mais raro no saque (soma dos pesos nas listas de lugares do jogo)."""
    txt = (_media() / "lua/server/Items/ProceduralDistributions.lua").read_text(encoding="utf-8", errors="replace")
    peso = {i: sum(float(v) for v in re.findall(rf'"(?:Base\.)?{i}",\s*([\d.]+)', txt)) for i in itens}
    return sorted(itens, key=lambda i: (-peso[i], i != "MuldraughMap", i))


# ------------------------------------------------------------------ regiões
def _juntar_nomes(ns: list[str]) -> str:
    return ns[0] if len(ns) == 1 else ", ".join(ns[:-1]) + " e " + ns[-1]


def regioes(knox: Path, nome: str, kit: dict, maximo: int) -> list[dict]:
    """[{titulo, bairros, predios: [(x0, y0, x1, y1)]}], a com mais prédios primeiro."""
    import grade
    import nascimento
    import nomes_mapa as nm
    x0, y0, x1, y1 = nm.area_do_mapa(knox, nome)
    spec = kit.get("mapas_papel") or [{"titulo": t.replace("Rio - ", ""), "bairros": bs}
                                      for t, bs, _d in nascimento.REGIOES.values()]
    dono = {b: i for i, r in enumerate(spec) for b in r["bairros"]}
    proib = nm.nomes_de_favela(kit)
    pontos = []
    for e in nm._elementos(RAIZ / "dados/osm_rj/lugares.json"):
        t = e.get("tags") or {}
        n = t.get("name")
        if not n or "lat" not in e or nm.eh_favela(n, proib):
            continue
        if n in dono or t.get("place") == "suburb":
            x, y = grade.latlon_para_tile_real(e["lat"], e["lon"])
            if x0 - 60 < x < x1 + 60 and y0 - 60 < y < y1 + 60:
                pontos.append((n, x, y))
    if not pontos:
        return []
    por_bairro: dict[str, list] = {}
    with (knox / "output" / nome / f"{nome}_placements.csv").open(encoding="utf-8") as fh:
        for l in csv.DictReader(fh):
            a, b = int(l["tile_x"]) + x0, int(l["tile_y"]) + y0
            w, h = int(l["width"]), int(l["height"])
            p = min(pontos, key=lambda p: math.hypot(p[1] - a - w / 2, p[2] - b - h / 2))
            por_bairro.setdefault(p[0], []).append((a, b, a + w, b + h))
    grupos: dict = {}
    for b, ps in por_bairro.items():
        g = grupos.setdefault(dono.get(b, b), {"cont": {}, "predios": [], "fixo": b in dono,
                                               "titulo": spec[dono[b]]["titulo"] if b in dono else None})
        g["cont"][b] = len(ps)
        g["predios"] += ps
    gs = list(grupos.values())

    def caixa(ps):
        return min(p[0] for p in ps), min(p[1] for p in ps), max(p[2] for p in ps), max(p[3] for p in ps)

    def custo(a, b):
        c = caixa(a["predios"] + b["predios"])
        return max(c[2] - c[0], c[3] - c[1])

    def une(a, b):
        gs.remove(a); gs.remove(b)
        gs.append({"cont": {**a["cont"], **b["cont"]}, "predios": a["predios"] + b["predios"],
                   "fixo": a["fixo"] or b["fixo"], "titulo": None})
    while len(gs) > 1:                                         # bairro solto e pequeno vai com o vizinho solto, se couber
        peq = [g for g in gs if not g["fixo"] and len(g["predios"]) < MIN_PREDIOS]
        if not peq:
            break
        a = min(peq, key=lambda g: len(g["predios"]))
        soltos = [g for g in gs if g is not a and not g["fixo"]] or [g for g in gs if g is not a]
        une(a, min(soltos, key=lambda b: custo(a, b)))
    while len(gs) > maximo:
        a, b = min(((a, b) for i, a in enumerate(gs) for b in gs[i + 1:]), key=lambda t: custo(*t))
        une(a, b)
    for g in gs:
        g["bairros"] = sorted(g["cont"], key=lambda b: -g["cont"][b])
        g["titulo"] = g["titulo"] or _juntar_nomes(g["bairros"][:3])
    return sorted(gs, key=lambda g: -len(g["predios"]))


def _limites(g: dict, nomes: list, fonte, area) -> tuple:
    import nomes_mapa as nm
    ps = g["predios"]

    def pct(v, q):
        v = sorted(v)
        return v[min(len(v) - 1, int(q * len(v)))]
    a = [pct([p[0] for p in ps], .02), pct([p[1] for p in ps], .02), pct([p[2] for p in ps], .98), pct([p[3] for p in ps], .98)]
    bs = {nm._norm(b) for b in g["bairros"]}
    for n in nomes:
        if n.camada == "text-place" and nm._norm(n.texto.replace("<br>", " ")) in bs:
            c = n.caixa(fonte).bounds
            a = [min(a[0], c[0]), min(a[1], c[1]), max(a[2], c[2]), max(a[3], c[3])]
    a = [a[0] - MARGEM, a[1] - MARGEM, a[2] + MARGEM, a[3] + MARGEM]
    for i in (0, 1):                                           # lado mínimo, sem ficar uma tira
        falta = max(LADO_MIN, 0.6 * (a[3 - i] - a[1 - i])) - (a[2 + i] - a[i])
        if falta > 0:
            a[i] -= falta / 2
            a[2 + i] += falta / 2
        if a[i] < area[i]:
            a[2 + i] += area[i] - a[i]
            a[i] = area[i]
        if a[2 + i] > area[2 + i]:
            a[i] = max(area[i], a[i] - (a[2 + i] - area[2 + i]))
            a[2 + i] = area[2 + i]
    return int(a[0]), int(a[1]), int(a[2]) - 1, int(a[3]) - 1


# ------------------------------------------------------------------ figuras
def _fonte(tam: int, negrito=True):
    from PIL import ImageFont
    for f in (("georgiab.ttf", "DejaVuSerif-Bold.ttf") if negrito else ("georgia.ttf", "DejaVuSerif.ttf")):
        try:
            return ImageFont.truetype(f, tam)
        except OSError:
            continue
    raise SystemExit("mapas_papel: fonte Georgia não achada para desenhar as placas")


def placa(titulo: str, sub: str):
    """Placa com o nome, no papel claro das placas do jogo, com a onda do calçadão embaixo."""
    from PIL import Image, ImageDraw
    d0 = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    linhas, tam = [titulo.upper()], 72
    if len(titulo) > 20:
        ps = titulo.upper().split(" ")
        k = min(range(1, len(ps)), key=lambda k: abs(len(" ".join(ps[:k])) - len(" ".join(ps[k:]))))
        linhas = [" ".join(ps[:k]), " ".join(ps[k:])]
    f, g = _fonte(tam), _fonte(38, False)
    w = int(max([d0.textlength(l, font=f) for l in linhas] + [d0.textlength(sub, font=g)])) + 90
    onda = 56
    h = 30 + 86 * len(linhas) + 58 + onda
    im = Image.new("RGBA", (w, h), (232, 239, 227, 255))
    d = ImageDraw.Draw(im)
    y = 22
    for l in linhas:
        d.text((w / 2, y), l, font=f, fill=(28, 20, 14), anchor="ma")
        y += 86
    d.text((w / 2, y - 4), sub, font=g, fill=(60, 45, 30), anchor="ma")
    topo = h - onda
    d.rectangle((0, topo, w, h), fill=(236, 233, 224, 255))
    for x in range(w):                                         # faixas pretas e brancas em onda
        for yy in range(topo, h):
            if ((x + 16 * math.sin((yy - topo) / onda * 2 * math.pi)) // 26) % 2:
                im.putpixel((x, yy), (38, 36, 34, 255))
    d.line((0, topo, w, topo), fill=BORDA, width=3)
    d.rectangle((0, 0, w - 1, h - 1), outline=BORDA, width=5)
    return im


def legenda(tipos: list[str]):
    from PIL import Image, ImageDraw
    f = _fonte(34, False)
    its = [PREDIOS[t] for t in PREDIOS if t in tipos and PREDIOS[t][1]]
    d0 = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    w = int(max(d0.textlength(n, font=f) for _c, n in its)) + 100
    im = Image.new("RGBA", (w, 24 + 50 * len(its)), (232, 239, 227, 255))
    d = ImageDraw.Draw(im)
    for i, (c, n) in enumerate(its):
        d.rectangle((22, 18 + 50 * i, 56, 52 + 50 * i), fill=c)
        d.text((72, 35 + 50 * i), n, font=f, fill=(40, 36, 30), anchor="lm")
    d.rectangle((0, 0, im.width - 1, im.height - 1), outline=BORDA, width=4)
    return im


def _desenhos(xml: Path) -> list:
    """[(classe, valor, polígono)] do worldmap.xml em tiles do mundo."""
    from shapely.geometry import Polygon
    import nomes_mapa as nm
    out = []
    for c in ET.parse(xml).getroot():
        ox, oy = int(c.get("x")) * nm.CEL_KNOX, int(c.get("y")) * nm.CEL_KNOX
        for f in c.iter("feature"):
            p = {q.get("name"): q.get("value") for q in f.iter("property")}
            k = next((k for k in ("natural", "water", "highway", "building") if k in p), None)
            if k:
                for co in f.iter("coordinates"):
                    pts = [(int(q.get("x")) + ox, int(q.get("y")) + oy) for q in co]
                    if len(pts) > 2:
                        out.append((k, p[k], Polygon(pts).buffer(0)))
    return out


def _encaixar(w, h, lim, ocupado, usado):
    """Canto ou beirada com menos coisa por baixo: (x, y) da ponta de cima."""
    from shapely.geometry import box
    x0, y0, x1, y1 = lim
    f = max(3, (x1 - x0) * 0.012)
    melhor = None
    for i in range(9):
        for j in range(9):
            if 0 < i < 8 and 0 < j < 8:
                continue                                       # só encostado nas beiradas
            x, y = x0 + f + (x1 - x0 - w - 2 * f) * i / 8, y0 + f + (y1 - y0 - h - 2 * f) * j / 8
            c = box(x, y, x + w, y + h)
            v = sum(p * g.intersection(c).area for p, g in ocupado) + (1e9 if any(c.intersects(u) for u in usado) else 0)
            v += 0.5 * c.area * ((i % 8 > 0) + (j % 8 > 0))
            if melhor is None or v < melhor[0]:
                melhor = (v, x, y, c)
    usado.append(melhor[3])
    return int(melhor[1]), int(melhor[2])


# ------------------------------------------------------------------ montar e gravar
MODELO = '''-- Mapas de papel do Rio no lugar dos do Kentucky (D-57). Feito por scripts/gerador/mapas_papel.py: nao mude aqui.
require "ISUI/Maps/ISMapDefinitions"

local PASTA = "%(pasta)s"
local DIR = "media/maps/" .. PASTA

-- numero = { x1, y1, x2, y2, placa = {x, y, escala}, legenda = {x, y, escala} }
local MAPAS = {
%(mapas)s
}

-- id do mapa no jogo = numero do nosso
local TROCA = {
%(troca)s
}

local TEXTOS = {
	{ "text-place", 255, 255, 255 },
	{ "text-building", 255, 255, 255 },
	{ "text-water-small", 4, 48, 125 },
	{ "text-water-medium", 4, 48, 125 },
}

local function mapaDoRio()
	local dirs = getLotDirectories()
	return dirs ~= nil and dirs:contains(PASTA)
end

local function figura(mapUI, nome, arq, p)
	local tex = getTexture(arq)
	if not tex or not p then return end
	local layer = mapUI.javaObject:getAPIv1():getStyleAPI():newTextureLayer(nome)
	layer:setMinZoom(0)
	layer:addFill(0, 255, 255, 255, 255)
	layer:addTexture(0, arq)
	layer:setBoundsInSquares(p[1], p[2], p[1] + tex:getWidth() * p[3], p[2] + tex:getHeight() * p[3])
end

-- os nomes ficam na memoria do item: so entram na primeira vez que ele e aberto
local function jaTemNomes(mapUI)
	local s = mapUI.javaObject:getAPIv3():getSymbolsAPIv2()
	for i = 0, s:getSymbolCount() - 1 do
		if not s:getSymbolByIndex(i):isUserDefined() then return true end
	end
	return false
end

local function abrir(mapUI, n)
	local m = MAPAS[n]
	MapUtils.initDirectoryMapData(mapUI, DIR)
	MapUtils.initDefaultStyleV3(mapUI)
	local estilo = mapUI.javaObject:getAPIv3():getStyleAPI()
	for _, t in ipairs(TEXTOS) do               -- no papel os nomes nao somem com o zoom
		local layer = estilo:getLayerByName(t[1])
		if layer then
			layer:removeAllFill()
			layer:addFill(0, t[2], t[3], t[4], 255)
		end
	end
	mapUI.javaObject:getAPIv1():setBoundsInSquares(m[1], m[2], m[3], m[4])
	local dir = DIR .. "/papel/" .. n
	MapUtils.initDirectoryStreetData(mapUI, dir)
	if not jaTemNomes(mapUI) then
		MapUtils.initDirectoryAnnotations(mapUI, dir)
	end
	figura(mapUI, "badge", "media/textures/worldMap/RSB_papel_" .. n .. ".png", m.placa)
	if not getCore():getOptionColorblindPatterns() then
		figura(mapUI, "legend", "media/textures/worldMap/RSB_papel_" .. n .. "_legenda.png", m.legenda)
	end
	MapUtils.overlayPaper(mapUI)
end

for id, n in pairs(TROCA) do
	local original = LootMaps.Init[id]
	LootMaps.Init[id] = function(mapUI)
		if original and not mapaDoRio() then return original(mapUI) end
		return abrir(mapUI, n)
	end
end
'''


def gravar(knox, nome: str, media, principal: str) -> dict:
    """`media` = common/media do mod; `principal` = nome da pasta do mapa em media/maps."""
    knox, media = Path(knox).resolve(), Path(media)
    sys.path.insert(0, str(knox))
    from shapely.geometry import LineString, box
    from shapely.ops import unary_union
    import knoxpaths
    import nomes_mapa as nm
    kit = nm.achar_kit(nome)
    pasta = media / "maps" / principal
    nomes = nm.ler_anotacoes(pasta / "worldmap-annotations.lua")
    ruas = nm.ler_ruas(pasta / "streets.xml")
    fonte = nm.Fonte(knoxpaths.pz_media_dir())
    area = nm.area_do_mapa(knox, nome)
    des = _desenhos(knox / "output" / nome / "worldmap.xml")
    itens = itens_do_jogo()
    ordem = ordem_dos_itens(itens)
    regs = regioes(knox, nome, kit, len(ordem) - 1)
    cidade = kit.get("cidade") or next((n for n, _a, _o in nm.CIDADES), "Rio de Janeiro").title().replace(" De ", " de ")
    mapas = [{"titulo": cidade, "sub": "Mapa da cidade", "lim": (area[0], area[1], area[2] - 1, area[3] - 1), "geral": True}]
    mapas += [{"titulo": g["titulo"], "sub": cidade, "lim": _limites(g, nomes, fonte, area), "geral": False} for g in regs]

    tex = media / "textures" / "worldMap"
    tex.mkdir(parents=True, exist_ok=True)
    for v in tex.glob("RSB_papel_*.png"):
        v.unlink()
    if (pasta / "papel").exists():
        shutil.rmtree(pasta / "papel")
    predios, vias = [g for k, _v, g in des if k == "building"], [g for k, _v, g in des if k == "highway"]
    linhas = []
    for n, m in enumerate(mapas, start=1):
        lim = m["lim"]
        c = box(*lim)
        nomes = nm.ler_anotacoes(pasta / "worldmap-annotations.lua")
        for t in nomes:
            t.tam *= 1 if m["geral"] else LETRA_REGIAO
        meus = [t for t in nomes if t.camada != "text-town" and (m["geral"] or t.camada != "text-note")
                and c.contains(t.caixa(fonte))]
        ocup = [(3, unary_union([p for p in predios if p.intersects(c)])), (1, unary_union([v for v in vias if v.intersects(c)])),
                (12, unary_union([t.caixa(fonte) for t in meus]))]
        usado: list = []
        p = placa(m["titulo"], m["sub"])
        p.save(tex / f"RSB_papel_{n}.png")
        larg, alt = lim[2] - lim[0], lim[3] - lim[1]
        e = min(0.40 * larg / p.width, 0.15 * alt / p.height)
        m["placa"] = (*_encaixar(p.width * e, p.height * e, lim, ocup, usado), round(e, 4))
        q = legenda([v for k, v, g in des if k == "building" and g.intersects(c)])
        q.save(tex / f"RSB_papel_{n}_legenda.png")
        e = min(0.26 * larg / q.width, 0.17 * alt / q.height)
        m["legenda"] = (*_encaixar(q.width * e, q.height * e, lim, ocup, usado), round(e, 4))
        # nome que a placa ou a legenda taparia sai
        meus = [t for t in meus if not any(t.caixa(fonte).intersects(u) for u in usado)]
        d = pasta / "papel" / str(n)
        d.mkdir(parents=True)
        (d / "worldmap-annotations.lua").write_text(nm.texto_lua(meus), encoding="ascii", newline="\n")
        dentro = []
        for r, w, pts in ruas:
            g = LineString(pts).intersection(c.buffer(-5))
            for l in getattr(g, "geoms", [g]):
                if l.geom_type == "LineString" and l.length > 25:
                    dentro.append((r, w, [(round(x, 1), round(y, 1)) for x, y in l.coords]))
        nm.gravar_ruas(dentro, d / "streets.xml")
        m.update(nomes=len(meus), ruas=len(dentro))
        linhas.append("\t{ %d, %d, %d, %d, placa = { %d, %d, %s }, legenda = { %d, %d, %s } }," % (*lim, *m["placa"], *m["legenda"]))

    # o item mais comum abre o mapa geral; os seguintes, as regiões; o que sobrar, o geral de novo
    abre = {it: (i + 1 if i < len(mapas) else 1) for i, it in enumerate(ordem)}
    lua = media / LUA
    lua.parent.mkdir(parents=True, exist_ok=True)
    lua.write_text(MODELO % {"pasta": principal, "mapas": "\n".join(linhas),
                             "troca": "\n".join(f"\t{itens[i]} = {n}," for i, n in abre.items())},
                   encoding="ascii", newline="\n")
    for idioma in sorted(p.name for p in (_media() / "lua/shared/Translate").iterdir() if p.is_dir()):
        j = media / "lua/shared/Translate" / idioma / "ItemName.json"
        tem = json.loads(j.read_text(encoding="utf-8")) if j.exists() else {}
        pre = "Map" if idioma == "EN" else "Mapa"
        tem.update({f"Base.{i}": f"{pre}: {mapas[n - 1]['titulo']}" for i, n in abre.items()})
        j.parent.mkdir(parents=True, exist_ok=True)
        j.write_text(json.dumps(tem, ensure_ascii=False, indent=4) + "\n", encoding="utf-8", newline="\n")
    return {"mapas": [{"n": n, "titulo": m["titulo"], "limites": m["lim"], "nomes": m["nomes"], "ruas": m["ruas"],
                       "itens": [i for i, k in abre.items() if k == n]} for n, m in enumerate(mapas, start=1)]}


# ------------------------------------------------------------------ conferir
def ler_lua(lua: Path) -> tuple[str, list, dict]:
    s = lua.read_text(encoding="ascii")
    num = r"(-?[\d.]+)"
    ms = [tuple(float(v) for v in t) for t in re.findall(
        rf"^\t\{{ {num}, {num}, {num}, {num}, placa = \{{ {num}, {num}, {num} \}}, legenda = \{{ {num}, {num}, {num} \}} \}},", s, re.M)]
    troca = {a: int(b) for a, b in re.findall(r"^\t(\w+) = (\d+),", s, re.M)}
    return re.search(r'PASTA = "(.*?)"', s).group(1), ms, troca


def conferir(knox, nome: str, media, principal: str) -> list[str]:
    """Regra `mapas_papel`: lista de erros (vazia = aprovado)."""
    from PIL import Image
    knox, media = Path(knox).resolve(), Path(media)
    sys.path.insert(0, str(knox))
    from shapely.geometry import box
    import nomes_mapa as nm
    kit = nm.achar_kit(nome)
    proib = nm.nomes_de_favela(kit)
    erros = []
    pasta, ms, troca = ler_lua(media / LUA)
    itens = itens_do_jogo()
    if pasta != principal:
        erros.append(f"o Lua aponta para a pasta {pasta}")
    if set(troca) != set(itens.values()):
        erros.append(f"mapa do jogo sem troca (ou a mais): {sorted(set(troca) ^ set(itens.values()))}")
    if set(troca.values()) != set(range(1, len(ms) + 1)):
        erros.append("mapa do Rio que nenhum item abre, ou item sem mapa")
    a = nm.area_do_mapa(knox, nome)
    predios = [g for k, _v, g in _desenhos(knox / "output" / nome / "worldmap.xml") if k == "building"]
    for n, m in enumerate(ms, start=1):
        c = box(*m[:4])
        if not (a[0] <= m[0] < m[2] < a[2] and a[1] <= m[1] < m[3] < a[3]):
            erros.append(f"mapa {n} passa da borda do mundo: {m[:4]}")
        if sum(c.contains(p) for p in predios) < 4:
            erros.append(f"mapa {n} quase sem prédio (área vazia)")
        for f, p in ((f"RSB_papel_{n}.png", m[4:7]), (f"RSB_papel_{n}_legenda.png", m[7:10])):
            arq = media / "textures/worldMap" / f
            if not arq.exists():
                erros.append(f"falta a figura {f}")
                continue
            w, h = Image.open(arq).size
            if not c.buffer(1).contains(box(p[0], p[1], p[0] + w * p[2], p[1] + h * p[2])):
                erros.append(f"{f} sai do papel")
        d = media / "maps" / principal / "papel" / str(n)
        for t in ([x.texto for x in nm.ler_anotacoes(d / "worldmap-annotations.lua")] + [r[0] for r in nm.ler_ruas(d / "streets.xml")]):
            if nm.eh_favela(t, proib):
                erros.append(f"mapa {n}: nome de favela (D-53): {t}")
    for idioma in ("EN", "PTBR"):
        t = json.loads((media / "lua/shared/Translate" / idioma / "ItemName.json").read_text(encoding="utf-8"))
        for i in itens:
            v = t.get(f"Base.{i}", "")
            if not v or any(b in v for b in ("Louisville", "Muldraugh", "West", "Ridge", "Rosewood", "Riverside")):
                erros.append(f"{i} com nome do Kentucky em {idioma}")
            elif any(nm.eh_favela(p, proib) for p in re.split(r", | e |: ", v)):
                erros.append(f"{i}: nome de favela (D-53): {v}")
    return sorted(set(erros))


def figuras(knox, nome: str, media, principal: str, destino) -> list[Path]:
    """Como cada mapa deve aparecer: cores do estilo do jogo, com nomes, ruas, placa e legenda."""
    from PIL import Image, ImageDraw, ImageFont
    import knoxpaths
    import nomes_mapa as nm
    knox, media, destino = Path(knox).resolve(), Path(media), Path(destino)
    destino.mkdir(parents=True, exist_ok=True)
    _p, ms, _t = ler_lua(media / LUA)
    des = _desenhos(knox / "output" / nome / "worldmap.xml")
    fonte = nm.Fonte(knoxpaths.pz_media_dir())
    ordem = {"natural": 0, "water": 1, "highway": 2, "building": 3}
    out = []
    for n, m in enumerate(ms, start=1):
        x0, y0, x1, y1 = m[:4]
        z = 900 / (y1 - y0)
        im = Image.new("RGB", (int((x1 - x0) * z), 900), PAPEL)
        d = ImageDraw.Draw(im)
        for k, v, g in sorted(des, key=lambda t: ordem[t[0]]):
            cor = {"natural": MATA, "water": AGUA}.get(k) or (VIAS.get(v, VIAS["tertiary"]) if k == "highway" else PREDIOS.get(v, PREDIOS["yes"])[0])
            for q in getattr(g, "geoms", [g]):
                if q.geom_type == "Polygon" and len(q.exterior.coords) > 2:
                    d.polygon([((x - x0) * z, (y - y0) * z) for x, y in q.exterior.coords], fill=cor)

        def texto(t, x, y, px, cor, giro, borda):
            f = ImageFont.truetype("arialbd.ttf", max(6, int(px)))
            w = max(d.textlength(l, font=f) for l in t.split("\n")) + 8
            q = Image.new("RGBA", (int(w), int(px * 1.25 * (t.count("\n") + 1) + 8)))
            ImageDraw.Draw(q).multiline_text((q.width / 2, q.height / 2), t, font=f, fill=cor, anchor="mm", align="center",
                                             stroke_width=borda, stroke_fill="black")
            q = q.rotate(giro, expand=True, resample=Image.BICUBIC)
            im.paste(q, (int((x - x0) * z - q.width / 2), int((y - y0) * z - q.height / 2)), q)
        pd = media / "maps" / principal / "papel" / str(n)
        for r, _w, pts in nm.ler_ruas(pd / "streets.xml"):
            i = max(range(len(pts) - 1), key=lambda i: math.dist(pts[i], pts[i + 1]))
            (ax, ay), (bx, by) = pts[i], pts[i + 1]
            g = -math.degrees(math.atan2(by - ay, bx - ax))
            g = g - 180 if g > 90 else g + 180 if g < -90 else g
            if math.dist(pts[i], pts[i + 1]) * z > len(r) * 7:
                texto(r, (ax + bx) / 2, (ay + by) / 2, 15, "white", g, 1)
        for t in nm.ler_anotacoes(pd / "worldmap-annotations.lua"):
            alt = nm.CAMADAS[t.camada][0] * t.tam * z if t.camada in nm.CAMADAS else 8
            agua = "water" in t.camada
            texto(t.texto.replace("<br>", "\n"), t.x, t.y, alt * 0.75, CAMADAS_TEXTO["text-water-small"] if agua else
                  "black" if t.camada == "text-note" else "white", t.giro, 0 if agua or t.camada == "text-note" else 2)
        for f, p in ((f"RSB_papel_{n}.png", m[4:7]), (f"RSB_papel_{n}_legenda.png", m[7:10])):
            q = Image.open(media / "textures/worldMap" / f)
            q = q.resize((max(1, int(q.width * p[2] * z)), max(1, int(q.height * p[2] * z))), Image.LANCZOS)
            im.paste(q, (int((p[0] - x0) * z), int((p[1] - y0) * z)), q)
        out.append(destino / f"papel_{n}.png")
        im.save(out[-1])
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    for a in ("knox", "mapa", "media", "principal"):
        ap.add_argument(a)
    ap.add_argument("--figuras"); ap.add_argument("--so-conferir", action="store_true")
    a = ap.parse_args()
    if not a.so_conferir:
        for m in gravar(a.knox, a.mapa, a.media, a.principal)["mapas"]:
            print(json.dumps(m, ensure_ascii=False))
    if a.figuras:
        sys.path.insert(0, str(Path(a.knox).resolve()))
        print(len(figuras(a.knox, a.mapa, a.media, a.principal, a.figuras)), "figuras em", a.figuras)
    erros = conferir(a.knox, a.mapa, a.media, a.principal)
    print("conferência:", "APROVADO" if not erros else "REPROVADO\n  " + "\n  ".join(erros))
    return bool(erros)


if __name__ == "__main__":
    raise SystemExit(main())
