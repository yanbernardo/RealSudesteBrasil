"""Desenha a planta de um .tbx vista de cima: cômodos, paredes, portas, janelas e o quadrado que cada
móvel ocupa; em vermelho, os móveis que o `conferir_tbx.py` acusou (ex.: K90, sem quadrado livre para
usar). Serve para conferir à mão a arrumação de uma planta antes de pôr no mapa.

Uso: python -X utf8 scripts/planta_png.py <planta.tbx> <saída.png> [andar ...]
"""
from __future__ import annotations

import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import conferir_tbx as CT  # noqa: E402

COR = {"lobby": (200, 225, 235), "hall": (215, 235, 240), "livingroom": (250, 215, 170), "bedroom": (200, 195, 240),
       "kidsbedroom": (215, 200, 245), "bathroom": (180, 210, 250), "kitchen": (250, 190, 190),
       "storage": (240, 235, 180), "laundry": (190, 235, 215), "garage": (220, 220, 220)}
CURTO = [("bedding", "cama"), ("seating_indoor_01_00", "sofá"), ("seating_indoor_01_01", "poltrona"),
         ("seating_indoor_02", "cadeira"), ("seating_indoor_01_04", "cad.escr"), ("seating_indoor_01_05", "cad.escr"),
         ("television", "TV"), ("tables_low_01_01", "rack"), ("tables_low", "mesinha"), ("tables_high", "mesa"),
         ("refrigeration", "geladeira"), ("cooking", "fogão"), ("sinks", "pia"), ("counters", "bancada"),
         ("bathroom_01_03", "box"), ("fixtures_bathroom", "vaso"), ("storage_01_04", "criado"), ("storage_01_05", "criado"),
         ("storage_01_00", "guarda-r"), ("storage_01_01", "cômoda"), ("shelving", "estante"), ("laundry", "máquina"),
         ("vegetation", "planta"), ("trashcontainers_01_20", "lixo"), ("trashcontainers", "caixa"),
         ("rsb_objetos_casa_01_0", "tanque"), ("rsb_objetos_casa_01_1", "tanque"), ("rsb_objetos_casa_01_2", "tanque"),
         ("rsb_objetos_casa_01_3", "tanque"), ("rsb_objetos_casa_01_4", "botijão"), ("rsb_objetos_casa_01_5", "espada"),
         ("office_generic_01", "balcão"), ("office_generic_02", "telefone")]


EXATO = {"furniture_storage_01_008": "cômoda", "furniture_storage_01_009": "cômoda",
         **{f"rsb_objetos_casa_01_{i}": "cad.fio" for i in range(6, 18)}}


def curto(nm: str) -> str:
    if nm in EXATO:
        return EXATO[nm]
    for k, v in CURTO:
        if k in nm:
            return v
    return nm.rsplit("_", 2)[0][-8:]


def desenhar(arq: Path, saida: Path, andares=None) -> None:
    raiz = ET.parse(arq).getroot()
    W, H = int(raiz.get("width")), int(raiz.get("height"))
    furn, rooms = raiz.findall("furniture"), raiz.findall("room")
    nomes = {}
    for i, fu in enumerate(furn):
        for en in fu.findall("entry"):
            nomes[(i, en.get("orient"))] = [(int(t.get("x")), int(t.get("y")), t.get("name") or "") for t in en.findall("tile")]
    camada = {i: fu.get("layer") or "Furniture" for i, fu in enumerate(furn)}
    ruins = CT.conferir(arq)
    marcados = set()
    for linha in ruins:
        m = re.match(r"andar (\d+): (\S+) em \((\d+),(\d+)\)", linha)
        if m:
            marcados.add((int(m.group(1)), int(m.group(3)), int(m.group(4))))
    floors = raiz.findall("floor")
    andares = andares if andares is not None else list(range(len(floors)))
    C = 56
    try:
        f, fb = ImageFont.truetype("arial.ttf", 11), ImageFont.truetype("arialbd.ttf", 16)
    except OSError:
        f = fb = ImageFont.load_default()
    img = Image.new("RGB", (len(andares) * (W * C + 40) + 20, H * C + 90), "white")
    d = ImageDraw.Draw(img)
    for k, nv in enumerate(andares):
        fl = floors[nv]
        ox, oy = 20 + k * (W * C + 40), 40
        d.text((ox, 10), f"{arq.stem} - andar {nv}", fill="black", font=fb)
        g = CT._grade(fl, W)
        for (x, y), v in g.items():
            if v:
                nome = rooms[v - 1].get("Name")
                d.rectangle([ox + x * C, oy + y * C, ox + x * C + C, oy + y * C + C], fill=COR.get(nome, (230, 230, 230)),
                            outline=(235, 235, 235))
        for (x, y), v in g.items():
            for dx, dy in ((1, 0), (0, 1), (-1, 0), (0, -1)):
                if g.get((x + dx, y + dy), 0) != v and (v or g.get((x + dx, y + dy), 0)):
                    x0, y0 = ox + x * C + (C if dx == 1 else 0), oy + y * C + (C if dy == 1 else 0)
                    d.line([x0, y0, x0 + (C if dy else 0), y0 + (C if dx else 0)], fill="black", width=3)
        for o in fl.findall("object"):
            t = o.get("type")
            x, y = int(o.get("x")), int(o.get("y"))
            if t in ("door", "window"):
                cor = (150, 90, 30) if t == "door" else (60, 160, 230)
                if o.get("dir") == "N":
                    d.line([ox + x * C + 10, oy + y * C, ox + x * C + C - 10, oy + y * C], fill=cor, width=8)
                else:
                    d.line([ox + x * C, oy + y * C + 10, ox + x * C, oy + y * C + C - 10], fill=cor, width=8)
            elif t == "furniture":
                i, ori = int(o.get("FurnitureTiles")), o.get("orient")
                ts = nomes.get((i, ori), [])
                if not ts or camada[i] in ("WallFurniture", "WallOverlay", "Wall"):
                    continue
                if ts[0][2].startswith("floors_rugs"):
                    for ax, ay, _n in ts:
                        d.rectangle([ox + (x + ax) * C + 4, oy + (y + ay) * C + 4, ox + (x + ax) * C + C - 4,
                                     oy + (y + ay) * C + C - 4], outline=(150, 120, 160), width=2)
                    continue
                ruim = (nv, x, y) in marcados
                xs, ys = [x + a for a, _b, _n in ts], [y + b for _a, b, _n in ts]
                d.rectangle([ox + min(xs) * C + 6, oy + min(ys) * C + 6, ox + (max(xs) + 1) * C - 6, oy + (max(ys) + 1) * C - 6],
                            fill=(255, 120, 120) if ruim else (255, 255, 255), outline=(60, 60, 60), width=2)
                # costas do móvel (orient): risco grosso do lado da parede
                bx0, by0, bx1, by1 = ox + min(xs) * C + 6, oy + min(ys) * C + 6, ox + (max(xs) + 1) * C - 6, oy + (max(ys) + 1) * C - 6
                lado = {"N": [bx0, by0, bx1, by0], "S": [bx0, by1, bx1, by1], "W": [bx0, by0, bx0, by1], "E": [bx1, by0, bx1, by1]}.get(ori)
                if lado:
                    d.line(lado, fill=(40, 40, 40), width=5)
                d.text((ox + min(xs) * C + 9, oy + min(ys) * C + 9), curto(ts[0][2]), fill="black", font=f)
            elif t == "stairs":
                # o BuildingEd põe os 3 degraus a partir do quadrado seguinte ao do objeto (K79)
                for i in range(1, 4):
                    sx, sy = (x, y + i) if o.get("dir") == "N" else (x + i, y)
                    d.rectangle([ox + sx * C + 3, oy + sy * C + 3, ox + sx * C + C - 3, oy + sy * C + C - 3],
                                fill=(200, 200, 200), outline=(120, 120, 120))
                    d.text((ox + sx * C + 6, oy + sy * C + 6), f"degrau {i}", fill=(70, 70, 70), font=f)
    d.text((20, H * C + 55), "risco grosso = costas do móvel; vermelho = sem quadrado livre para usar (K90); "
                             "marrom = porta, azul = janela", fill="black", font=f)
    img.save(saida)


if __name__ == "__main__":
    andares = [int(a) for a in sys.argv[3:]] or None
    desenhar(Path(sys.argv[1]), Path(sys.argv[2]), andares)
