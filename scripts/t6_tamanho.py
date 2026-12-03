"""T6, parte 1 (tamanho): quanto pesa uma célula compilada e quanto pesaria o RJ e o Sudeste.

Como mede:
1. Lê o mapa compilado do Rio piloto (células de 256 tiles: .lotheader + .lotpack +
   chunkdata) e o peso de cada célula. Para o ajuste só valem as células inteiras
   dentro do mapa (as da borda têm parte vazia e pesam menos).
2. Lê as Áreas Urbanizadas 2019 do IBGE (manchas "Densa" e "Pouco densa"), dá a
   cada mancha o estado da localidade do IBGE mais próxima e passa tudo para a grade
   do jogo (D-02, `grade.py`). Para cada célula de 256 tiles, calcula a fração
   urbana (densa + metade da pouco densa).
3. Ajusta, nas células inteiras do Rio piloto: peso = chão + cidade * fração urbana.
   "Chão" é o que custa uma célula cheia de terreno sem prédio (mar, mata, grama);
   "cidade" é o que os prédios acrescentam numa célula toda urbana.
4. Duas contas para cada estado (o T4 diz que célula sem nada não se compila):
   - teto: toda célula que toca uma mancha urbana é compilada inteira
     (chão + cidade * fração);
   - piso: só a mancha urbana é preenchida, o resto da célula fica vazio
     ((chão + cidade) * fração). Depende de o jogo aceitar quadrados vazios dentro de
     uma célula compilada (a testar: T6b).
   Rodovias e vilas fora das manchas ficam de fora (ver o resumo).

Também mede, para comparação, o mapa do jogo base (Knox County).

Saída: `saida/t6/t6_tamanho.json` e um resumo na tela.

Uso (Python do .venv do KnoxMap, da pasta do projeto):
    python -I -X utf8 scripts/t6_tamanho.py <pasta KnoxMap> [--mapa rsb_rio_piloto] [--jogo "<pasta do jogo>"]
"""
from __future__ import annotations

import argparse
import collections
import json
import math
import sqlite3
import sys
from pathlib import Path

import numpy as np
import shapely
from shapely.geometry import Point, box
from shapely.strtree import STRtree

RAIZ = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(RAIZ / "scripts"), str(RAIZ / "scripts" / "dados")]
import grade                                    # noqa: E402
from leitores import ler_shapefile_zip          # noqa: E402

CEL = grade.TILES_POR_CELULA
BBOX_SUDESTE = (-53.2, -25.4, -39.6, -14.2)      # oeste, sul, leste, norte (com folga)
UFS = ("RJ", "SP", "MG", "ES")
PESO_POUCO_DENSA = 0.5                           # mancha pouco densa conta meia
JOGO_PADRAO = Path(r"C:\Program Files (x86)\Steam\steamapps\common\ProjectZomboid")


def pesos_celulas(lots: Path) -> dict[tuple[int, int], int]:
    p = collections.Counter()
    for f in lots.iterdir():
        s = f.stem.replace("world_", "").replace("chunkdata_", "")
        try:
            cx, cy = (int(v) for v in s.split("_"))
        except ValueError:
            continue
        p[(cx, cy)] += f.stat().st_size
    return dict(p)


def _para_tiles(g):
    def f(xy):
        e, n = grade._ida.transform(xy[:, 0], xy[:, 1])
        return np.column_stack(((e - grade.E0) / grade.METROS_POR_TILE, (grade.N0 - n) / grade.METROS_POR_TILE))
    return shapely.transform(g, f)


def uf_mais_proxima(dados: Path):
    con = sqlite3.connect(f"file:{dados / 'ibge/localidades/BR_localidades_2022.gpkg'}?mode=ro", uri=True)
    pts, ufs = [], []
    o, s, l, n = BBOX_SUDESTE
    for uf, lat, lon in con.execute('select SIGLA_UF, LAT_LOCALIDADE, LONG_LOCALIDADE from "BR_localidades_2022"'):
        if lat is None or not (s - 1 <= lat <= n + 1 and o - 1 <= lon <= l + 1):
            continue
        pts.append(Point(lon, lat))
        ufs.append(uf)
    arv = STRtree(pts)
    return lambda g: ufs[arv.nearest(g.representative_point())]


def fracoes(dados: Path) -> tuple[dict, dict]:
    """{uf: {(cx, cy): fração urbana}} e áreas (km²) [densa, pouco densa] por uf."""
    au = ler_shapefile_zip(dados / "ibge/areas_urbanizadas/AreasUrbanizadas2019_Brasil.zip", bbox=BBOX_SUDESTE)
    uf_de = uf_mais_proxima(dados)
    por_uf = {u: collections.defaultdict(float) for u in UFS}
    areas = {u: [0.0, 0.0] for u in UFS}
    area_cel = CEL * CEL
    for a, g in au:
        if a.get("Tipo") != "Área urbanizada" or g.is_empty:
            continue
        uf = uf_de(g)
        if uf not in por_uf:
            continue
        densa = a.get("Densidade") == "Densa"
        peso = 1.0 if densa else PESO_POUCO_DENSA
        t = _para_tiles(g)
        if not t.is_valid:
            t = t.buffer(0)
        areas[uf][0 if densa else 1] += t.area * grade.METROS_POR_TILE ** 2 / 1e6
        x0, y0, x1, y1 = t.bounds
        for cx in range(math.floor(x0 / CEL), math.floor(x1 / CEL) + 1):
            for cy in range(math.floor(y0 / CEL), math.floor(y1 / CEL) + 1):
                ar = t.intersection(box(cx * CEL, cy * CEL, (cx + 1) * CEL, (cy + 1) * CEL)).area
                if ar > 0:
                    por_uf[uf][(cx, cy)] += peso * ar / area_cel
    return por_uf, areas


def celulas_inteiras(out: Path, nome: str) -> set[tuple[int, int]]:
    info = json.loads((out / f"{nome}_info.json").read_text(encoding="utf-8"))
    pl = json.loads((out / "placement.json").read_text(encoding="utf-8")) if (out / "placement.json").exists() else {}
    x0, y0 = int(pl.get("cell_x") or 0) * 300, int(pl.get("cell_y") or 0) * 300
    x1, y1 = x0 + int(info["width_tiles"]), y0 + int(info["height_tiles"])
    return {(cx, cy) for cx in range(math.ceil(x0 / CEL), x1 // CEL) for cy in range(math.ceil(y0 / CEL), y1 // CEL)}


def main() -> int:
    ap = argparse.ArgumentParser(description="T6 (tamanho)")
    ap.add_argument("knoxmap")
    ap.add_argument("--mapa", default="rsb_rio_piloto")
    ap.add_argument("--jogo", default=str(JOGO_PADRAO))
    a = ap.parse_args()
    knox = Path(a.knoxmap).resolve()
    out = knox / "output" / a.mapa
    pesos = pesos_celulas(out / "lots")
    inteiras = sorted(celulas_inteiras(out, a.mapa) & set(pesos))

    print("Lendo as manchas urbanas do IBGE (uns 2 minutos)...", flush=True)
    por_uf, areas = fracoes(RAIZ / "dados")
    frac_rj = por_uf["RJ"]
    x = np.array([min(1.0, frac_rj.get(c, 0.0)) for c in inteiras])
    y = np.array([pesos[c] for c in inteiras], dtype=float)
    cidade, chao = np.polyfit(x, y, 1)
    chao, cidade = max(chao, 0.0), max(cidade, 0.0)
    err = float(np.mean(np.abs(chao + cidade * x - y)) / np.mean(y))

    res = {"mapa_medido": a.mapa, "celulas_compiladas": len(pesos), "mb_compilados": round(sum(pesos.values()) / 1e6, 1),
           "copacabana_na_grade": grade.latlon_para_tile(-22.9711, -43.1863),
           "celulas_inteiras": {f"{c[0]}_{c[1]}": {"kb": round(pesos[c] / 1e3), "urbana": round(frac_rj.get(c, 0.0), 2)}
                                for c in inteiras},
           "ajuste": {"chao_kb": round(chao / 1e3), "cidade_cheia_kb": round((chao + cidade) / 1e3),
                      "erro_medio": round(err, 2), "maior_celula_kb": round(y.max() / 1e3)},
           "estados": {}}
    teto_tot = piso_tot = 0.0
    for uf in UFS:
        fr = [min(1.0, f) for f in por_uf[uf].values()]
        teto = sum(chao + cidade * f for f in fr) / 1e6
        piso = sum((chao + cidade) * f for f in fr) / 1e6
        res["estados"][uf] = {"celulas_com_cidade": len(fr), "celulas_mais_da_metade_cidade": sum(f > 0.5 for f in fr),
                              "area_densa_km2": round(areas[uf][0]), "area_pouco_densa_km2": round(areas[uf][1]),
                              "mb_teto": round(teto), "mb_piso": round(piso)}
        teto_tot += teto
        piso_tot += piso
    res["sudeste"] = {"mb_teto": round(teto_tot), "mb_piso": round(piso_tot)}

    jogo = Path(a.jogo) / "media" / "maps" / "Muldraugh, KY"
    if jogo.exists():
        pj = pesos_celulas(jogo)
        res["jogo_base"] = {"celulas": len(pj), "mb": round(sum(pj.values()) / 1e6),
                            "kb_por_celula_mediana": round(float(np.median(list(pj.values()))) / 1e3),
                            "kb_por_celula_maior": round(max(pj.values()) / 1e3)}

    pasta = RAIZ / "saida" / "t6"
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / "t6_tamanho.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
