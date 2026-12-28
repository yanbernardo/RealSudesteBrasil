"""Tira do extrato local do OpenStreetMap (.osm.pbf da Geofabrik) TODAS as camadas que o
gerador de cidade (`scripts/gerador/cidade.py`) usa, no mesmo formato JSON da Overpass que o
`baixar_osm_cidade.py` grava (e que o `leitores.ler_overpass` lê). Serve para cidade grande:
a Overpass recusa ou demora num município inteiro, e o extrato já está no disco.

Camadas (um JSON cada na pasta de saída):
- vias:      motorway/trunk/primary/secondary/tertiary (+ _link), com o desenho;
- comercio:  lojas e serviços (ponto, ou centro do contorno);
- areas:     praia, mata, rocha, parque, gramado, cemitério, campo, estádio, área militar, aeroporto;
- agua:      lagoas e rios largos com o contorno (natural=water);
- bairros:   contorno dos bairros oficiais (boundary=administrative, admin_level=10);
- favelas:   áreas marcadas como favela no OSM, SEM o nome (R15: favela nunca leva nome no mapa).

Uso (Python do .venv do KnoxMap, que tem o pyosmium):
    python -I -X utf8 scripts/dados/extrair_cidade_pbf.py <arquivo.pbf> <pasta de saída> SUL OESTE NORTE LESTE

Ex.: o município do Rio
    ... dados/geofabrik/sudeste-latest.osm.pbf dados/osm_rio -23.10 -43.82 -22.73 -43.08
"""
from __future__ import annotations

import argparse
import collections
import json
import pathlib
import re
import sys
import time

import osmium

AMENIDADES = set("pharmacy bar pub restaurant cafe fast_food fuel police fire_station hospital clinic doctors "
                 "school college university place_of_worship bank marketplace library townhall".split())
VIAS = re.compile(r"^(motorway|trunk|primary|secondary|tertiary)(_link)?$")
AREAS = {"natural": {"beach", "wood", "bare_rock", "cliff", "scrub", "sand"},
         "leisure": {"park", "pitch", "garden", "stadium", "nature_reserve"},
         "landuse": {"forest", "grass", "cemetery", "military"},
         "aeroway": {"aerodrome"}}


def camadas_de(t) -> list[str]:
    out = []
    if VIAS.match(t.get("highway", "")):
        out.append("vias")
    if "shop" in t or t.get("amenity") in AMENIDADES:
        out.append("comercio")
    if any(t.get(k) in v for k, v in AREAS.items()):
        out.append("areas")
    if t.get("natural") == "water":
        out.append("agua")
    if t.get("boundary") == "administrative" and t.get("admin_level") == "10":
        out.append("bairros")
    if t.get("residential") == "favela" or t.get("informal") == "yes" and t.get("landuse") == "residential":
        out.append("favelas")
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("pbf")
    ap.add_argument("saida", type=pathlib.Path)
    for n in ("sul", "oeste", "norte", "leste"):
        ap.add_argument(n, type=float)
    a = ap.parse_args()
    t0 = time.time()
    CHAVES = ("highway", "shop", "amenity", "natural", "leisure", "landuse", "aeroway", "boundary", "residential", "informal")

    def dentro(lat, lon):
        return a.sul <= lat <= a.norte and a.oeste <= lon <= a.leste

    # 1) relações: quais membros (vias) precisam do desenho
    relacoes, membros = [], set()
    for r in (osmium.FileProcessor(a.pbf, osmium.osm.RELATION)
              .with_filter(osmium.filter.KeyFilter(*CHAVES))):
        t = dict(r.tags)
        cs = [c for c in camadas_de(t) if c != "vias"]
        if not cs:
            continue
        ms = [(m.ref, m.role) for m in r.members if m.type == "w"]
        relacoes.append((r.id, t, cs, ms))
        membros.update(ref for ref, _ in ms)
    print(f"{len(relacoes)} relações de interesse, {time.time() - t0:.0f}s", flush=True)

    # 2) pontos e vias (com a posição dos nós)
    camadas = collections.defaultdict(list)
    desenho = {}
    # Dois passes com o filtro feito dentro do pyosmium (em C++): sem ele, o Python via os
    # ~100 milhões de nós um a um e não acabava em 5 minutos.
    def geo_de(o):
        try:
            geo = [{"lat": n.lat, "lon": n.lon} for n in o.nodes]
        except osmium.InvalidLocationError:
            return None
        return geo if any(dentro(p["lat"], p["lon"]) for p in geo) else None

    tudo = osmium.osm.NODE | osmium.osm.WAY
    for o in osmium.FileProcessor(a.pbf, tudo).with_locations().with_filter(osmium.filter.KeyFilter(*CHAVES)):
        t = dict(o.tags)
        cs = camadas_de(t)
        if not cs:
            continue
        if o.is_node():
            if "comercio" in cs and dentro(o.lat, o.lon):
                camadas["comercio"].append({"type": "node", "id": o.id, "lat": o.lat, "lon": o.lon, "tags": t})
            continue
        geo = geo_de(o)
        if geo is None:
            continue
        for c in cs:
            if c == "comercio":
                la, lo = [p["lat"] for p in geo], [p["lon"] for p in geo]
                camadas[c].append({"type": "way", "id": o.id, "tags": t,
                                   "center": {"lat": (min(la) + max(la)) / 2, "lon": (min(lo) + max(lo)) / 2}})
            else:
                camadas[c].append({"type": "way", "id": o.id, "tags": t, "geometry": geo})
    print(f"1º passe (com etiquetas), {time.time() - t0:.0f}s", flush=True)
    for o in (osmium.FileProcessor(a.pbf, tudo).with_locations()
              .with_filter(osmium.filter.EntityFilter(osmium.osm.WAY)).with_filter(osmium.filter.IdFilter(membros))):
        geo = geo_de(o)
        if geo is not None:
            desenho[o.id] = geo
    print(f"vias e pontos lidos, {time.time() - t0:.0f}s", flush=True)

    # 3) relações com o desenho dos membros
    for rid, t, cs, ms in relacoes:
        com = [(ref, role) for ref, role in ms if ref in desenho]
        if not com:
            continue
        for c in cs:
            if c == "comercio":
                pts = [p for ref, _ in com for p in desenho[ref]]
                la, lo = [p["lat"] for p in pts], [p["lon"] for p in pts]
                camadas[c].append({"type": "relation", "id": rid, "tags": t,
                                   "center": {"lat": (min(la) + max(la)) / 2, "lon": (min(lo) + max(lo)) / 2}})
            else:
                camadas[c].append({"type": "relation", "id": rid, "tags": t,
                                   "members": [{"type": "way", "ref": ref, "role": role or "outer", "geometry": desenho[ref]}
                                               for ref, role in com]})

    for e in camadas["favelas"]:                      # R15: só a área, nunca o nome
        e["tags"] = {"residential": "favela"}
    a.saida.mkdir(parents=True, exist_ok=True)
    for c in ("vias", "comercio", "areas", "agua", "bairros", "favelas"):
        with open(a.saida / f"{c}.json", "w", encoding="utf-8") as f:
            json.dump({"elements": camadas[c]}, f, ensure_ascii=False)
        print(f"{c}: {len(camadas[c])}", flush=True)
    print(f"fim em {time.time() - t0:.0f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
