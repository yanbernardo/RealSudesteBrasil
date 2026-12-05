"""Confere plantas .tbx desenhadas à mão (favela, casa, prédio) antes de ir para o mapa.

Acha, andar por andar:
- parede, porta ou janela solta: nenhum dos dois tiles dos lados tem cômodo;
(As paredes em volta dos cômodos o BuildingEd põe sozinho.)
- telhado plano com peça de laje que tem detalhe único (poça, rachadura, entulho, remendo, ralo; K76);
- telhado de quatro águas (Peak30Quad) sem as peças de quina e de cumeeira (K77);
- escada sem o quadrado livre na frente do 1º degrau (fora da casa, atrás de parede ou com móvel)
  ou sem chão na chegada de cima (K79). O BuildingEd põe os 3 degraus a partir do quadrado SEGUINTE
  ao do objeto: "N" em (x, y) = degraus em y+1..y+3, pé em y+4, chegada em (x, y) no andar de cima.
- ambiente sem sentido (K81, regra do usuário): móvel na frente de porta (dos dois lados); móvel de
  encostar (pia, bancada, fogão, geladeira, prateleira, armário, botijão...) solto no meio do
  cômodo; quarto sem cama; casa (casa_, favela_, predio_) sem nenhuma cama;
- peça do jogo sem imagem (vira "?" vermelho; K82) e peça do jogo proibida (K83: lustre cascata
  lighting_indoor_03_2, que o pacote 3D do Viewpoint põe no chão).

Uso: python -X utf8 scripts/conferir_tbx.py <pasta ou arquivo .tbx> [...]
Sai com 1 se alguma planta tiver problema.
"""
from __future__ import annotations

import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent / "gerador"))
from tbx_mao import vizinhos_interruptor  # noqa: E402


LAJES_COM_DETALHE = {f"rsb_lajes_01_{i:03d}" for i in (1, 2, 3, 6, 7)}
ENCOSTA = ("sink", "counter", "appliances_cooking", "refrigeration", "shelving", "fixtures_bathroom",
           "storage_01", "wardrobe", "dresser", "bookcase", "rsb_objetos_casa_01_4")
PROIBIDAS = {"lighting_indoor_03_2": "lustre cascata: o pacote 3D do Viewpoint o põe no chão (K83)"}
_JOGO = None


def _nome(t: str) -> str:
    """"floors_x_01_009" -> "floors_x_01_9" (o .tbx grava o número com 3 algarismos)."""
    base, _, n = t.rpartition("_")
    return f"{base}_{int(n)}" if n.isdigit() else t


def conferir(arq: Path) -> list[str]:
    raiz = ET.parse(arq).getroot()
    W, H = int(raiz.get("width")), int(raiz.get("height"))
    probs = []
    # K76: telhado plano com peça de detalhe único repete o detalhe em cada quadrado
    for te in raiz.findall("tile_entry"):
        if te.get("category") == "roof_tops":
            for t in te.findall("tile"):
                if t.get("tile") in LAJES_COM_DETALHE:
                    probs.append(f"telhado plano com {t.get('tile')} (detalhe repetido em cada quadrado, K76)")
                    break
    # K77: quatro águas sem quinas (OuterSlope30) nem cumeeira (Peak30NS/WE/Quad) deixa os cantos vazios
    entradas = raiz.findall("tile_entry")
    for o in raiz.iter("object"):
        if o.get("type") == "roof" and o.get("RoofType") == "Peak30Quad":
            i = int(o.get("SlopeTiles", raiz.get("RoofSlope", 0)))
            nomes = {t.get("enum") for t in entradas[i - 1].findall("tile")} if 0 < i <= len(entradas) else set()  # contado a partir de 1
            faltam = [e for e in ("OuterSlope30NW1", "OuterSlope30SE1", "Peak30NS1", "Peak30WE1", "Peak30Quad1")
                      if e not in nomes]
            if faltam:
                probs.append(f"telhado de quatro águas sem {', '.join(faltam)} (cantos vazios, K77)")
                break
    probs += _escadas(raiz, W)
    probs += _sentido(arq, raiz, W)
    probs += _pecas(raiz)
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


def _grade(fl, W):
    txt = (fl.findtext("rooms") or "").replace("\n", "")
    vals = [int(v) for v in re.split(r"\s*,\s*", txt.strip()) if v != ""]
    return {(i % W, i // W): v for i, v in enumerate(vals)}


def _escadas(raiz, W) -> list[str]:
    """K79: pé e chegada de cada escada."""
    fls = raiz.findall("floor")
    gs = [_grade(fl, W) for fl in fls]
    furn = raiz.findall("furniture")
    de_parede = {i for i, fu in enumerate(furn) if fu.get("layer") in ("WallFurniture", "WallOverlay", "Wall")}
    pegada = {(i, en.get("orient")): [(int(t.get("x")), int(t.get("y"))) for t in en.findall("tile")]
              for i, fu in enumerate(furn) for en in fu.findall("entry")}
    bordas = []                       # ("N", x, y) = borda norte do tile; ("O", x, y) = borda oeste
    for fl in fls:
        b = set()
        for o in fl.findall("object"):
            t = o.get("type")
            if t in ("wall", "window"):
                x, y, d = int(o.get("x")), int(o.get("y")), o.get("dir")
                n = int(o.get("length", 1)) if t == "wall" else 1
                for i in range(n):
                    if t == "wall":
                        b.add(("O", x, y + i) if d == "N" else ("N", x + i, y))
                    else:
                        b.add(("O", x, y) if d == "W" else ("N", x, y))
        bordas.append(b)
    probs = []
    for nv, fl in enumerate(fls):
        moveis = set()
        for o in fl.findall("object"):
            if o.get("type") == "furniture" and int(o.get("FurnitureTiles")) not in de_parede:
                fx, fy = int(o.get("x")), int(o.get("y"))
                for ax, ay in pegada.get((int(o.get("FurnitureTiles")), o.get("orient")), [(0, 0)]):
                    moveis.add((fx + ax, fy + ay))
        for o in fl.findall("object"):
            if o.get("type") != "stairs":
                continue
            x, y, d = int(o.get("x")), int(o.get("y")), o.get("dir")
            if d == "N":
                fundo, pe, chegada = (x, y + 3), (x, y + 4), (x, y)
                borda_pe, borda_topo = ("N", x, y + 4), ("N", x, y + 1)
            else:
                fundo, pe, chegada = (x + 3, y), (x + 4, y), (x, y)
                borda_pe, borda_topo = ("O", x + 4, y), ("O", x + 1, y)
            g = gs[nv]
            if not g.get(pe, 0):
                probs.append(f"andar {nv}: escada {d} ({x},{y}): pé {pe} fora da casa (K79)")
            elif g.get(pe) != g.get(fundo) or borda_pe in bordas[nv]:
                probs.append(f"andar {nv}: escada {d} ({x},{y}): parede entre o 1º degrau e o pé {pe} (K79)")
            if pe in moveis:
                probs.append(f"andar {nv}: escada {d} ({x},{y}): móvel no pé {pe} (K79)")
            if nv + 1 < len(fls) and (not gs[nv + 1].get(chegada, 0) or borda_topo in bordas[nv + 1]):
                probs.append(f"andar {nv}: escada {d} ({x},{y}): sem chegada livre em cima {chegada} (K79)")
    return probs


def _pecas(raiz) -> list[str]:
    """K82/K83: peças do jogo sem imagem ou proibidas."""
    global _JOGO
    if _JOGO is None:
        import conferir_imagens as CI
        _JOGO = CI.imagens_jogo()
    usadas = {_nome(t.get("name")) for t in raiz.iter("tile") if t.get("name")}
    usadas |= {_nome(t.get("tile")) for t in raiz.iter("tile") if t.get("tile")}
    probs = []
    for n in sorted(usadas):
        if not n or n.startswith("rsb_"):
            continue
        if n in PROIBIDAS:
            probs.append(f"peça {n}: {PROIBIDAS[n]}")
        elif n not in _JOGO:
            probs.append(f"peça do jogo sem imagem {n} (vira \"?\" vermelho, K82)")
    return probs


def _sentido(arq: Path, raiz, W) -> list[str]:
    """K81: porta bloqueada, móvel de encostar solto, quarto e casa sem cama."""
    furn, rooms = raiz.findall("furniture"), raiz.findall("room")
    nomes = {}
    for i, fu in enumerate(furn):
        for en in fu.findall("entry"):
            nomes[(i, en.get("orient"))] = [(int(t.get("x")), int(t.get("y")), t.get("name") or "")
                                            for t in en.findall("tile")]
    de_parede = {i for i, fu in enumerate(furn) if fu.get("layer") in ("WallFurniture", "WallOverlay", "Wall")}
    probs, tem_cama, tem_quarto = [], False, False
    for nv, fl in enumerate(raiz.findall("floor")):
        g = _grade(fl, W)
        bordas, portas = set(), []
        for o in fl.findall("object"):
            t = o.get("type")
            if t not in ("wall", "window", "door"):
                continue
            x, y, d = int(o.get("x")), int(o.get("y")), o.get("dir")
            n = int(o.get("length", 1)) if t == "wall" else 1
            for i in range(n):
                if t == "wall":
                    bordas.add(("O", x, y + i) if d == "N" else ("N", x + i, y))
                else:
                    bordas.add(("O", x, y) if d == "W" else ("N", x, y))
            if t == "door":
                portas.append((x, y, d))
        ocup, camas, objs = {}, {}, []
        for o in fl.findall("object"):
            if o.get("type") != "furniture":
                continue
            k = int(o.get("FurnitureTiles"))
            if k in de_parede:
                continue
            fx, fy, ori = int(o.get("x")), int(o.get("y")), o.get("orient")
            ts = [(ax, ay, nm) for ax, ay, nm in nomes.get((k, ori), []) if not nm.startswith("floors_rugs")]
            for ax, ay, nm in ts:
                ocup[(fx + ax, fy + ay)] = nm
                if "bed" in nm and "bedside" not in nm:
                    sala = g.get((fx + ax, fy + ay), 0)
                    camas[sala] = camas.get(sala, 0) + 1
                    tem_cama = True
            objs.append((fx, fy, ori, ts))
        for x, y, d in portas:
            for p in ((x, y), (x, y - 1) if d == "N" else (x - 1, y)):
                if p in ocup:
                    probs.append(f"andar {nv}: {ocup[p]} na frente da porta ({x},{y},{d}) (K81)")
                    break
        for fx, fy, ori, ts in objs:
            for ax, ay, nm in ts:
                if not any(e in nm for e in ENCOSTA):
                    continue
                x, y = fx + ax, fy + ay
                b = {"N": ("N", x, y), "S": ("N", x, y + 1), "W": ("O", x, y), "E": ("O", x + 1, y)}.get(ori)
                viz = {"N": (x, y - 1), "S": (x, y + 1), "W": (x - 1, y), "E": (x + 1, y)}.get(ori)
                outro_comodo = viz is not None and g.get(viz, 0) != g.get((x, y), 0)   # parede automática
                if b and b not in bordas and not outro_comodo and viz not in ocup:
                    probs.append(f"andar {nv}: {nm} solto no meio do cômodo em ({x},{y}) (K81)")
        for ri in set(g.values()) - {0}:
            rm = rooms[ri - 1] if ri - 1 < len(rooms) else None
            if rm is not None and rm.get("Name") == "bedroom":
                tem_quarto = True
                if not camas.get(ri):
                    probs.append(f"andar {nv}: quarto (cômodo {ri}) sem cama (K81)")
        # K86: interruptor na ponta da parede que encosta numa porta/janela vizinha (cai no batente)
        # ou na mesma borda de uma porta/janela
        vaos = {("N" if o.get("dir") == "N" else "W", int(o.get("x")), int(o.get("y")))
                for o in fl.findall("object") if o.get("type") in ("door", "window")}
        for o in fl.findall("object"):
            if o.get("type") != "furniture":
                continue
            k, ori = int(o.get("FurnitureTiles")), o.get("orient")
            x, y = int(o.get("x")), int(o.get("y"))
            for _ax, _ay, nm in nomes.get((k, ori), []):
                if not nm.startswith("lighting_indoor_01_00"):
                    continue
                n = int(nm.rsplit("_", 1)[1])
                lado = {0: "N", 4: "N", 1: "W", 5: "W", 2: "E", 7: "E", 3: "S", 6: "S"}.get(n)
                if lado is None:
                    continue
                padrao, outra = vizinhos_interruptor(x, y, lado)
                perto = padrao if n < 4 else outra
                borda = {"N": ("N", x, y), "W": ("W", x, y), "E": ("W", x + 1, y), "S": ("N", x, y + 1)}[lado]
                if borda in vaos:
                    probs.append(f"andar {nv}: interruptor em ({x},{y},{lado}) na mesma parede de uma porta/janela (K86)")
                elif perto in vaos:
                    probs.append(f"andar {nv}: interruptor em ({x},{y},{lado}) na ponta do batente da porta/janela vizinha (K86)")
    if (arq.name.startswith(("casa", "favela", "predio")) or tem_quarto) and not tem_cama and len(rooms) > 1:
        probs.append("moradia sem nenhuma cama (K81)")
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
