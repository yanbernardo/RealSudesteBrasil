"""Tira do extrato local do OpenStreetMap (.osm.pbf da Geofabrik) as vias de uma área,
no mesmo formato JSON da Overpass ('out geom'), que o `leitores.ler_overpass` já lê.

Serve quando a Overpass está fora do ar ou lenta: o extrato do Sudeste fica em
`dados/geofabrik/sudeste-latest.osm.pbf` no PC potente.

Uso (Python do .venv do KnoxMap, que tem o pyosmium):
    python -I -X utf8 scripts/dados/extrair_pbf.py <arquivo.pbf> <saida.json> SUL OESTE NORTE LESTE
        [--nome "regex do nome"] [--highway "classe1,classe2"]

Ex.: as estradas do Corcovado
    ... dados/geofabrik/sudeste-latest.osm.pbf dados/osm_rio_piloto/corcovado.json
        -22.975 -43.245 -22.935 -43.19 --nome "Corcovado|Paineiras|Redentor"
"""
from __future__ import annotations

import argparse
import json
import re
import sys

import osmium


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("pbf")
    ap.add_argument("saida")
    ap.add_argument("sul", type=float)
    ap.add_argument("oeste", type=float)
    ap.add_argument("norte", type=float)
    ap.add_argument("leste", type=float)
    ap.add_argument("--nome", default="")
    ap.add_argument("--highway", default="")
    a = ap.parse_args()
    nome = re.compile(a.nome) if a.nome else None
    classes = set(filter(None, a.highway.split(",")))

    def dentro(lat, lon):
        return a.sul <= lat <= a.norte and a.oeste <= lon <= a.leste

    elems = []
    # os nós precisam ser lidos para a posição dos pontos (cache de posições)
    fp = (osmium.FileProcessor(a.pbf, osmium.osm.NODE | osmium.osm.WAY).with_locations()
          .with_filter(osmium.filter.EntityFilter(osmium.osm.WAY))
          .with_filter(osmium.filter.KeyFilter("highway")))
    for w in fp:
        h = w.tags.get("highway")
        if classes and h not in classes:
            continue
        n = w.tags.get("name", "")
        if nome and not nome.search(n):
            continue
        try:
            geo = [{"lat": nd.lat, "lon": nd.lon} for nd in w.nodes]
        except osmium.InvalidLocationError:
            continue
        if not any(dentro(p["lat"], p["lon"]) for p in geo):
            continue
        elems.append({"type": "way", "id": w.id, "tags": dict(w.tags), "geometry": geo})
    with open(a.saida, "w", encoding="utf-8") as f:
        json.dump({"elements": elems}, f, ensure_ascii=False)
    print(f"{len(elems)} vias gravadas em {a.saida}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
