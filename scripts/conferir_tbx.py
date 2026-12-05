"""Confere plantas .tbx desenhadas à mão (favela, casa, prédio) antes de ir para o mapa.

Acha, andar por andar:
- parede, porta ou janela solta: nenhum dos dois tiles dos lados tem cômodo;
(As paredes em volta dos cômodos o BuildingEd põe sozinho.)

Uso: python -X utf8 scripts/conferir_tbx.py <pasta ou arquivo .tbx> [...]
Sai com 1 se alguma planta tiver problema.
"""
from __future__ import annotations

import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


def conferir(arq: Path) -> list[str]:
    raiz = ET.parse(arq).getroot()
    W, H = int(raiz.get("width")), int(raiz.get("height"))
    probs = []
    for nv, fl in enumerate(raiz.findall("floor")):
        txt = (fl.findtext("rooms") or "").replace("\n", "")
        vals = [int(v) for v in re.split(r"\s*,\s*", txt.strip()) if v != ""]
        grade = {(i % W, i // W): v for i, v in enumerate(vals)}

        def sala(x, y):
            return grade.get((x, y), 0)

        bordas = set()
        for o in fl.findall("object"):
            t = o.get("type")
            if t not in ("wall", "door", "window"):
                continue
            x, y, d = int(o.get("x")), int(o.get("y")), o.get("dir")
            n = int(o.get("length", 1)) if t == "wall" else 1
            for i in range(n):
                # parede: dir = sentido em que corre ("N" = borda oeste do tile); porta e janela:
                # dir = borda do tile ("N" = borda norte)
                oeste = (d == "N") if t == "wall" else (d == "W")
                xx, yy = (x, y + i) if oeste else (x + i, y)
                lados = ((xx - 1, yy), (xx, yy)) if oeste else ((xx, yy - 1), (xx, yy))
                bordas.add((xx, yy, d))
                if t == "wall" and o.get("Tile") == "0":
                    continue
                if not any(sala(*p) for p in lados):
                    probs.append(f"andar {nv}: {t} solta em ({xx},{yy},{d})")
    return probs


def main() -> int:
    arqs = []
    for a in sys.argv[1:]:
        p = Path(a)
        arqs += sorted(p.glob("*.tbx")) if p.is_dir() else [p]
    ruins = 0
    for f in arqs:
        pr = conferir(f)
        if pr:
            ruins += 1
            print(f"{f.name}: {len(pr)} problema(s)")
            for linha in pr[:6]:
                print("   ", linha)
    print(f"{len(arqs) - ruins} de {len(arqs)} plantas sem problema")
    return 1 if ruins else 0


if __name__ == "__main__":
    raise SystemExit(main())
