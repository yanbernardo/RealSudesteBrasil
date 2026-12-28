"""Kit de lojas (T8): plantas feitas por nós, escolhidas pelo tipo de loja.

Três partes, todas em `kits/lojas/` (dados, fáceis de trocar pelo Kit Brasil):
  plantas/*.json   desenho de cômodos de cada loja (retângulos com o tipo do cômodo)
  decoracao.json   papéis de móvel por tipo de cômodo (o catálogo do KnoxMap diz
                   qual tile é cada papel; o Kit Brasil acrescenta papéis/tiles novos)
  lojas.json       etiqueta shop= do OSM -> planta

Usado por scripts/knoxmap_pipeline.py (chave "kitLojas" no config). Rodar sempre
com o Python do .venv do KnoxMap.
"""
from __future__ import annotations

import json
from pathlib import Path


def _ler(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def aplicar_decoracao(kit: Path) -> list[str]:
    from knoxbuild import interiors as it
    from knoxbuild import layout as L
    dec = _ler(kit / "decoracao.json")
    from knoxbuild import catalog as C
    for nome, (piso, rotulo, papeis, cor_de) in dec.get("comodos", {}).items():
        L.ROOM_STYLE[nome] = (piso, rotulo, list(papeis))
        C.ROOM_COLORS[nome] = C.ROOM_COLORS[cor_de]
    for tipo, regras in dec.get("lojas", {}).items():
        it.STORES[tipo] = {**it.STORES.get(tipo, {}), **regras}
    return sorted(dec.get("comodos", {})) + sorted(dec.get("lojas", {}))


def _girar(d: dict) -> dict:
    """A mesma planta virada 180 graus (a porta passa do lado sul para o norte)."""
    g = dict(d)
    if d.get("moveis"):
        g["moveis"] = _girar_moveis(d["moveis"], d["width"], d["height"])
    g["rooms"] = [{**r, "x": d["width"] - r["x"] - r["w"], "y": d["height"] - r["y"] - r["h"]}
                  for r in d["rooms"]]
    return g


_LADO: list = [None]   # lado da porta só enquanto montamos as nossas plantas
_MOVEIS: list = [None]   # lista de móveis da planta em construção (ou None)
# O que o gerador põe sozinho e que mantemos (luz, balcão do caixa, caixa registradora).
_MANTER = {"switch", "register", "shop_counter", "shop_counter_red"}
_OPOSTO = {"N": "S", "S": "N", "E": "W", "W": "E"}


def _celulas(papel: str, x: int, y: int, lado: str) -> list[tuple[int, int]]:
    from knoxbuild import catalog as C
    pecas = C.FURNITURE.get(papel, {}).get(lado) or {}
    out = []
    for k in pecas:
        dx, dy = (int(v) for v in k.split(","))
        out.append((x + dx, y + dy))
    return out or [(x, y)]


def _girar_moveis(moveis: list, w: int, h: int) -> list:
    """A mesma lista de móveis virada 180 graus (ponto de ancoragem = canto de menor x,y)."""
    from knoxbuild import catalog as C
    out = []
    for papel, x, y, lado in moveis:
        cel = _celulas(papel, x, y, lado)
        novas = [(w - 1 - cx, h - 1 - cy) for cx, cy in cel]
        # Peças que só existem em alguns lados (ex.: corredor só W/N) ficam como estão.
        novo_lado = _OPOSTO[lado] if _OPOSTO[lado] in C.FURNITURE.get(papel, {}) else lado
        out.append([papel, min(c[0] for c in novas), min(c[1] for c in novas), novo_lado])
    return out


def _porta_no_lado_da_rua() -> None:
    """O desenhista do KnoxMap põe a porta sempre no lado sul (street=None).
    Aqui a porta passa a seguir `_LADO`, que mudamos a cada planta."""
    from knoxbuild import layout as L
    if getattr(L._exterior_door, "_rsb", False):
        return
    original = L._exterior_door

    def porta(plan, rng, avoid=None, street=None, entrances=None, **extra):
        # Só durante a montagem das NOSSAS plantas (_LADO[0] definido); nos outros
        # prédios vale o lado da rua que o KnoxMap achou (K33: antes isto valia para
        # todas as casas, e as com rua ao sul ficavam com a porta nos fundos).
        # K41 (KnoxMap 1.8.7.2): `layout` virou pacote; esta troca só alcança quem
        # chama `L._exterior_door` pelo pacote (o designer.py, que monta as nossas
        # plantas). `**extra` repassa parâmetros novos (ex.: approach_edges).
        lado = _LADO[0] if _LADO[0] is not None else street
        return original(plan, rng, avoid=avoid, street=lado, entrances=entrances, **extra)
    porta._rsb = True
    L._exterior_door = porta

    # Móveis desenhados à mão: entram por último, depois de todas as limpezas do
    # KnoxMap (que tiram e movem peças), só com a luz, o balcão e o caixa do
    # gerador junto. A planta é que garante que o caminho da porta fica livre.
    limpar = L._clear_the_way

    def por_ultimo(building):
        r = limpar(building)
        if _MOVEIS[0] is not None and building.storeys:
            piso = building.storeys[0]
            # A porta é o KnoxMap quem põe; nenhum móvel nosso pode ficar nos
            # dois quadrados de uma porta (dentro e fora), senão bloqueia a passagem.
            from knoxbuild import catalog as C
            livres = set()
            for x, y, lado in piso.doors:
                # dois quadrados de cada lado da porta, para dar para passar
                livres |= ({(x, y + k) for k in (-2, -1, 0, 1)} if lado == "N"
                           else {(x + k, y) for k in (-2, -1, 0, 1)})
            meus = []
            for m in _MOVEIS[0]:
                parede = C.FURNITURE_LAYERS.get(m[0]) == "WallFurniture"
                if not parede and set(_celulas(*m)) & livres:
                    print(f"    móvel tirado da frente de uma porta: {m}", flush=True)
                    continue
                meus.append(tuple(m))
            piso.furniture = [f for f in piso.furniture if f[0] in _MANTER] + meus
        return r
    L._clear_the_way = por_ultimo


def instalar_plantas(kit: Path) -> dict[str, str]:
    """Grava as plantas como presets do KnoxMap, uma por lado da rua.

    O KnoxMap não gira prédios feitos à mão e põe a porta no lado sul; por isso
    cada planta vira duas: <nome> S (rua ao sul) e <nome> N (rua ao norte).
    Devolve "planta:lado" -> nome do preset.
    """
    import knoxpaths
    from knoxbuild import designer
    out = {}
    _porta_no_lado_da_rua()
    for arq in sorted((kit / "plantas").glob("*.json")):
        d = _ler(arq)
        for lado, plano in (("S", d), ("N", _girar(d))):
            _LADO[0] = lado
            # Itens de parede (cartaz, relógio) só existem virados a oeste/norte:
            # não giram com a planta; cada versão tem a sua lista ("parede": {"S": [...], "N": [...]}).
            _MOVEIS[0] = (plano.get("moveis") or []) + (d.get("parede", {}).get(lado) or [])
            nome = f"{d['name']} {lado}"
            designer.keep(knoxpaths.BASE_DIR, nome, {**plano, "name": nome})
            out[f"{arq.stem}:{lado}"] = nome
    _MOVEIS[0] = None
    _LADO[0] = None
    # Cópias de prédios do mapa original (scripts/gerador/copiar_predio_vanilla.py):
    # usadas como estão, só onde a rua fica do lado da frente delas.
    from knoxbuild import presets as P
    for shop, cfg in _ler(kit / "lojas.json").items():
        if shop.startswith("_") or "vanilla" not in cfg:
            continue
        # uma cópia ou uma lista delas, cada uma virada para um lado (prédio-marco)
        for v in (cfg["vanilla"] if isinstance(cfg["vanilla"], list) else [cfg["vanilla"]]):
            nome = "RSB Vanilla " + Path(v["arquivo"]).stem
            P.save(knoxpaths.BASE_DIR, nome, (kit / v["arquivo"]).read_text(encoding="utf-8"), kind="shop")
            out[f"vanilla:{shop}:{v['frente']}"] = nome
    return out


def _lado_da_rua(poly: list, ruas: list) -> str | None:
    """N ou S: de que lado da loja fica a rua mais próxima (None se for leste/oeste)."""
    cx = sum(p[0] for p in poly) / len(poly)
    cy = sum(p[1] for p in poly) / len(poly)
    melhor = None
    for linha in ruas:
        for (x0, y0), (x1, y1) in zip(linha, linha[1:]):
            dx, dy = x1 - x0, y1 - y0
            t = 0 if dx == dy == 0 else max(0, min(1, ((cx - x0) * dx + (cy - y0) * dy) / (dx * dx + dy * dy)))
            px, py = x0 + t * dx, y0 + t * dy
            # graus de longitude valem menos que os de latitude (cos 23 graus)
            ex, ey = (px - cx) * 0.92, py - cy
            d = ex * ex + ey * ey
            if melhor is None or d < melhor[0]:
                melhor = (d, ex, ey)
    if melhor is None:
        return None
    if abs(melhor[2]) >= abs(melhor[1]):
        return "N" if melhor[2] > 0 else "S"
    return "E" if melhor[1] > 0 else "W"


FOLGA_ZONA = 3     # tiles (o desenho usa 1 m por tile)


def _alargar(anel: list, tiles: float) -> list:
    """Retângulo do anel (lon, lat "falsos", 1 m por tile) crescido `tiles` para cada lado."""
    import math
    xs, ys = [p[0] for p in anel], [p[1] for p in anel]
    dy = tiles / 110540
    dx = tiles / (111320 * math.cos(math.radians(sum(ys) / len(ys))))
    x0, x1, y0, y1 = min(xs) - dx, max(xs) + dx, min(ys) - dy, max(ys) + dy
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]]


def zonas(sketch: dict, kit: Path, presets: dict[str, str]) -> list[dict]:
    """Uma zona por loja desenhada com etiqueta conhecida, nomeando a planta do lado da rua."""
    mapa = {k: v for k, v in _ler(kit / "lojas.json").items() if not k.startswith("_")}
    feats = sketch.get("features", [])
    ruas = [f["geometry"]["coordinates"] for f in feats
            if f["geometry"]["type"] == "LineString"
            and f["properties"].get("kind") in ("motorway", "primary", "secondary", "residential", "service")]
    zs = []
    for f in feats:
        p = f.get("properties", {})
        tags = p.get("tags") or {}
        shop = tags.get("rsb_copia") or tags.get("shop")   # D-55: a planta escolhida vale mais que o tipo; serviços especiais (polícia, bombeiros) usam rsb_copia
        if shop not in mapa or f["geometry"]["type"] != "Polygon":
            continue
        anel = f["geometry"]["coordinates"][0]
        lado = _lado_da_rua(anel, ruas)
        # U47: o KnoxMap empurra o prédio para longe do asfalto (`footprint._clear_of`) e
        # escolhe a planta pela zona no CENTRO do prédio já empurrado; no Rio piloto uma
        # farmácia andou 4 tiles, o centro saiu da zona e ela virou loja genérica. A zona
        # cresce FOLGA_ZONA tiles para cada lado (menos que o vão de 3 tiles até o
        # vizinho, cujo centro fica bem dentro do lote dele).
        zona = _alargar(anel, FOLGA_ZONA)
        if tags.get("rsb_frente"):
            lado = tags["rsb_frente"]       # o gerador já escolheu a versão pelo lado da rua
        elif tags.get("rsb_copia") and isinstance(mapa[shop].get("vanilla"), dict):
            # o gerador já escolheu o lote pela rua do lado da frente da cópia; o lote
            # fundo (25 tiles) faz a "rua mais perto do centro" mudar (quartel, U22)
            lado = mapa[shop]["vanilla"]["frente"]
        planta = (presets.get(f"vanilla:{shop}:{lado}")
                  or presets.get(f"{mapa[shop].get('planta')}:{lado}")) if lado else None
        print(f"  {tags.get('name', shop)}: rua ao {lado} -> {planta or 'gerador do KnoxMap'}", flush=True)
        if planta:
            zs.append({"name": tags.get("name", shop), "ring": zona, "settings": {}, "presets": [planta],
                       "_lote": anel})
    return _separar(zs)


def _separar(zs: list[dict]) -> list[dict]:
    """K73: a zona alargada (FOLGA_ZONA) de uma cópia não pode cobrir o lote vizinho. Com casas e
    prédios copiados lado a lado (vão de 2 tiles), as zonas alargadas se cruzavam e o KnoxMap dava
    ao prédio a planta da casa do lado. Cada zona perde o que fica a 1 tile ou menos de outro lote
    copiado (metade do vão: o vão se divide entre os dois)."""
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    lotes = [Polygon(z["_lote"]) for z in zs]
    perto = [Polygon(_alargar(z["_lote"], 1)) for z in zs]
    for i, z in enumerate(zs):
        outros = [perto[j] for j in range(len(zs)) if j != i and perto[j].intersects(Polygon(z["ring"]))]
        if outros:
            g = Polygon(z["ring"]).difference(unary_union(outros))
            if g.geom_type != "Polygon":
                partes = [p for p in getattr(g, "geoms", []) if p.geom_type == "Polygon"]
                g = max(partes, key=lambda p: p.intersection(lotes[i]).area) if partes else lotes[i]
            if not g.is_empty:
                z["ring"] = [list(c) for c in g.exterior.coords]
        z.pop("_lote")
    return zs
