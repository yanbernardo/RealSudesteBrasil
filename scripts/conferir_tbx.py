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
- móvel sem lugar para usar (K90): todo móvel que se usa precisa de um quadrado livre e alcançável
  (pelas portas, sem atravessar parede nem móvel) na frente dele, ou em volta (cama, mesa, cadeira,
  lixeira, box, tanque);
- peça do jogo sem imagem (vira "?" vermelho; K82) e peça do jogo proibida (K83: lustre cascata
  lighting_indoor_03_2, que o pacote 3D do Viewpoint põe no chão);
- objeto de cima de móvel (TV pequena, abajur, telefone, cafeteira, caixa registradora...) que sai
  desenhado ATRÁS do móvel, ou sem móvel nenhum embaixo (K96);
- cuba de embutir (pia sem pé nem gabinete) sem balcão embaixo: flutua (K96).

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


# K91: lado de cada peça do jogo como o próprio BuildingEd define (orient = lado das COSTAS). A TV
# pequena estava trocada aos pares e virava a tela para longe do sofá. Planta e lixo têm uma peça só
# para qualquer lado; peça simétrica (o rack de TV) serve também para o lado oposto.
_OFICIAL: dict[str, set[str]] | None = None
_ORIENT_LIVRE = ("vegetation_indoor", "trashcontainers")
_SIMETRICAS = {"furniture_tables_low_01_012", "furniture_tables_low_01_013"}
_OPOSTO = {"N": "S", "S": "N", "W": "E", "E": "W"}


def _oficial() -> dict[str, set[str]]:
    global _OFICIAL
    if _OFICIAL is None:
        _OFICIAL = {}
        arq = (Path(__file__).resolve().parent.parent / "ferramentas" / "knoxmap-1.8.7.2" / "vendor" / "PZMappingTools"
               / "config" / "BuildingFurniture.txt")
        if arq.exists():
            txt = arq.read_text(encoding="utf-8", errors="replace")
            for ent in re.finditer(r"entry\s*\{([^}]*)\}", txt):
                o = re.search(r"orient\s*=\s*(\w+)", ent.group(1))
                if o:
                    for n in re.findall(r"-?\d+,-?\d+\s*=\s*(\S+)", ent.group(1)):
                        _OFICIAL.setdefault(n, set()).add(o.group(1))
    return _OFICIAL


def _orientacoes(raiz) -> list[str]:
    of, probs = _oficial(), []
    for fu in raiz.findall("furniture"):
        for en in fu.findall("entry"):
            o = en.get("orient")
            for t in en.findall("tile"):
                n = t.get("name") or ""
                lados = of.get(n, set()) | ({_OPOSTO[x] for x in of.get(n, ())} if n in _SIMETRICAS else set())
                if n in of and o not in lados and not n.startswith(_ORIENT_LIVRE):
                    probs.append(f"{n} de costas {o}, mas no jogo é de costas {'/'.join(sorted(of[n]))} (K91)")
    return sorted(set(probs))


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
    probs += _orientacoes(raiz)
    probs += _em_cima(raiz)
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


# K96/K96: o jogo marca com IsTableTop tudo o que se apoia em outro móvel (TV pequena, abajur, telefone,
# cafeteira, micro-ondas, cuba de embutir...) e com Surface o tampo que serve de apoio. No mapa original,
# em 4 células, só estes ficam no chão: manequim, bauzinho e cesta de feira.
_PROPS: dict[str, dict] | None = None
NO_CHAO = ("Mannequin", "Chest", "Basket", "Hay")
TILES_JOGO = Path("C:/Program Files (x86)/Steam/steamapps/common/ProjectZomboid/media/tile_definitions/newtiledefinitions.tiles")


def _props(nome: str) -> dict:
    global _PROPS
    if _PROPS is None:
        import json

        import kit_tiles
        _PROPS = {f"{f['nome']}_{i}": dict(p) for f in kit_tiles.ler_definicoes(TILES_JOGO) for i, p in enumerate(f["pecas"])}
        for arq in (Path(__file__).resolve().parent.parent / "kits" / "tiles").glob("*.json"):
            for pc in json.loads(arq.read_text(encoding="utf-8")).get("pecas", []):
                _PROPS[pc["peca"]] = dict(pc.get("props") or [])
    return _PROPS.get(_nome(nome), {})


def _em_cima(raiz) -> list[str]:
    """K96/K96. A ordem das peças num quadrado é a do compilador (knoxbuild/buildtiles.py): tapete; móvel de
    parede com costas N ou W; móvel comum, na ordem do arquivo; continuação dos móveis de mais de um
    quadrado; móvel de parede com costas E ou S. Quem vem antes fica atrás."""
    furn = raiz.findall("furniture")
    tiles = {(i, en.get("orient")): [(int(t.get("x")), int(t.get("y")), t.get("name") or "") for t in en.findall("tile")]
             for i, fu in enumerate(furn) for en in fu.findall("entry")}
    probs = []
    for nv, fl in enumerate(raiz.findall("floor")):
        pilha = {}
        for n, o in enumerate(fl.findall("object")):
            if o.get("type") != "furniture":
                continue
            i, ori = int(o.get("FurnitureTiles")), o.get("orient")
            camada = furn[i].get("layer") or "Furniture"
            for k, (ax, ay, nm) in enumerate(tiles.get((i, ori), [])):
                if camada == "WallFurniture":
                    ordem = 0 if ori in ("N", "W") else 2
                else:
                    ordem = {"FloorFurniture": -1, "Roof": 3}.get(camada, 1.5 if k else 1)
                pilha.setdefault((int(o.get("x")) + ax, int(o.get("y")) + ay), []).append((ordem, n, nm))
        for (x, y), pecas in sorted(pilha.items()):
            pecas = [(nm, _props(nm)) for _o, _n, nm in sorted(pecas)]
            for k, (nm, pr) in enumerate(pecas):
                if "IsTableTop" not in pr or pr.get("CustomName") in NO_CHAO:
                    continue
                apoio = [j for j, (_nm, q) in enumerate(pecas) if "Surface" in q and "IsTableTop" not in q]
                cuba = pr.get("CustomName") == "Sink"
                if not apoio:
                    probs.append(f"andar {nv}: {nm} em ({x},{y}) " + ("é cuba de embutir sem balcão embaixo (K96)" if cuba
                                                                      else "sem móvel embaixo (K96)"))
                elif min(apoio) > k:
                    probs.append(f"andar {nv}: {nm} em ({x},{y}) sai atrás de {pecas[min(apoio)][0]} (K96)")
    return probs


def _sentido(arq: Path, raiz, W) -> list[str]:
    """K81: porta bloqueada, móvel de encostar solto, quarto e casa sem cama."""
    furn, rooms = raiz.findall("furniture"), raiz.findall("room")
    H = int(raiz.get("height"))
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
        ocup, camas, objs, vasos = {}, {}, [], set()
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
                if nm.startswith("fixtures_bathroom_01_00"):        # vaso sanitário (000..003)
                    vasos.add(g.get((fx + ax, fy + ay), 0))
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
            if rm is not None and rm.get("Name") == "bathroom" and ri not in vasos                     and arq.name.startswith(("casa", "favela", "predio", "palito", "chefe")):
                probs.append(f"andar {nv}: banheiro (cômodo {ri}) sem vaso (K93)")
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
        probs += _acesso(nv, fl, g, bordas, portas, ocup, objs, W, H)
        probs += _tv_de_frente(nv, fl, g, nomes)
    if (arq.name.startswith(("casa", "favela", "predio", "chefe")) or tem_quarto) and not tem_cama and len(rooms) > 1:
        probs.append("moradia sem nenhuma cama (K81)")
    return probs


# K90 (usuário, 06/12/2026): o jogador só usa um móvel (sentar no sofá, ligar a TV, abrir a geladeira)
# de um quadrado livre ao lado dele; móvel não é atravessável. Estes valem por qualquer lado; o resto
# precisa de um quadrado livre NA FRENTE (o lado oposto ao `orient`, que é o das costas).
QUALQUER_LADO = ("furniture_tables_high", "furniture_seating_indoor_02", "furniture_bedding",
                 "trashcontainers", "furniture_seating_indoor_01_04", "furniture_seating_indoor_01_05",
                 *(f"furniture_tables_low_01_{i:03d}" for i in (*range(12), 14, 15, *range(16, 24))),   # 012/013 = rack: frente
                 "location_community_church", "rsb_objetos_casa_01_0", "rsb_objetos_casa_01_1",
                 "rsb_objetos_casa_01_2", "rsb_objetos_casa_01_3", "rsb_objetos_laje", "rsb_kit_",
                 *(f"rsb_objetos_casa_01_{i}" for i in range(6, 10)),   # cadeiras de fio (10..17 já entram acima)
                 "rooftop_furniture",
                 "location_community_school", "fixtures_bathroom_01_03", "rsb_botijao", "rsb_ciep",
                 "furniture_seating_outdoor", "location_business_office_generic_02",
                 *(f"rsb_botequim_01_{i}" for i in range(14, 24)),      # cadeiras e mesas de plástico
                 "recreational_01_0")                                   # sinuca
FRENTE = {"N": (0, 1), "S": (0, -1), "W": (1, 0), "E": (-1, 0)}
# enfeite que ninguém usa ou que se atravessa (planta, botijão, espada-de-são-jorge do Kit Brasil)
SEM_USO = ("vegetation_indoor", "rsb_objetos_casa_01_4", "rsb_objetos_casa_01_5", "rsb_objetos_laje",
           "fixtures_railings",   # guarda-corpo é barreira, não se usa
           "rsb_botequim_01_24", "rsb_botequim_01_25")   # engradados e pilha de cadeiras


ASSENTO = ("furniture_seating_indoor", "furniture_seating_outdoor",
           *(f"rsb_botequim_01_{i}" for i in range(14, 22)))
CADEIRAS_FIO = {f"rsb_objetos_casa_01_{i}" for i in range(6, 18)}
CAMA = "furniture_bedding"


def _tv_de_frente(nv, fl, g, nomes) -> list[str]:
    """K93 (usuário, 06/12/2026, depois do K91): TV de frente para quem assiste. Na faixa de 3 de largura
    na frente da tela, no mesmo cômodo, precisa haver uma cama, ou um sofá/poltrona/cadeira virado para
    a TV (o assento também olha para a frente, o lado oposto ao `orient`)."""
    pecas = []
    for o in fl.findall("object"):
        if o.get("type") != "furniture":
            continue
        k, ori = int(o.get("FurnitureTiles")), o.get("orient")
        fx, fy = int(o.get("x")), int(o.get("y"))
        for ax, ay, nm in nomes.get((k, ori), []):
            pecas.append((fx + ax, fy + ay, ori, nm))
    probs = []
    for tx, ty, ori, nm in pecas:
        if not nm.startswith("appliances_television") or ori not in FRENTE:
            continue
        fx_, fy_ = FRENTE[ori]
        sala = g.get((tx, ty), 0)
        ok = False
        for sx, sy, so, sn in pecas:
            if g.get((sx, sy), 0) != sala or (sx, sy) == (tx, ty):
                continue
            dx, dy = sx - tx, sy - ty
            frente, lado = dx * fx_ + dy * fy_, abs(dx * fy_ - dy * fx_)
            if frente <= 0 or lado > 1:
                continue
            if sn.startswith(CAMA) and "bedside" not in sn:
                ok = True
            elif (sn.startswith(ASSENTO) or sn in CADEIRAS_FIO) and so in FRENTE:
                ok = ok or (FRENTE[so][0] * -dx + FRENTE[so][1] * -dy) > 0
            if ok:
                break
        if not ok:
            probs.append(f"andar {nv}: {nm} em ({tx},{ty}) sem sofá, poltrona ou cama na frente da tela (K93)")
    return probs


def _acesso(nv, fl, g, bordas, portas, ocup, objs, W, H) -> list[str]:
    fora = {(x, y) for x in range(W) for y in range(H)} - {p for p, r in g.items() if r}

    def passa(a, b):
        """Anda de a para b (vizinhos) sem atravessar parede, janela ou móvel; fora dos cômodos (quintal,
        área de laje) também se anda, mas só se entra num cômodo pela porta."""
        if b in ocup or not (g.get(b, 0) or b in fora):
            return False
        if a[0] != b[0]:
            borda = ("O", max(a[0], b[0]), a[1])
        else:
            borda = ("N", a[0], max(a[1], b[1]))
        porta = (borda[1], borda[2], "W" if borda[0] == "O" else "N") in set(portas)
        if porta:
            return True
        return g.get(a, 0) == g.get(b, 0) and borda not in bordas

    # de onde o jogador chega: os dois lados de cada porta e o chão de cada cômodo sem porta (escada)
    ini = set()
    for x, y, d in portas:
        for p in ((x, y), (x, y - 1) if d == "N" else (x - 1, y)):
            if (g.get(p, 0) or p in fora) and p not in ocup:
                ini.add(p)
    com_porta = {g.get(p, 0) for p in ini}
    ini |= {p for p, r in g.items() if r and r not in com_porta and p not in ocup}
    if not portas and not any(g.values()):
        ini = fora - set(ocup)            # laje sem cômodo: chega-se pela escada, anda-se em toda ela
    visto, fila = set(ini), list(ini)
    while fila:
        a = fila.pop()
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            b = (a[0] + dx, a[1] + dy)
            if b not in visto and passa(a, b):
                visto.add(b)
                fila.append(b)
    probs = []
    for fx, fy, ori, ts in objs:
        if not ts:
            continue
        pes = {(fx + ax, fy + ay) for ax, ay, _nm in ts}
        nm = ts[0][2]
        if nm.startswith(SEM_USO):
            continue
        lados = [(1, 0), (-1, 0), (0, 1), (0, -1)] if nm.startswith(QUALQUER_LADO) else [FRENTE.get(ori, (0, 1))]
        ok = any((x + dx, y + dy) in visto and (x + dx, y + dy) not in pes and passa((x, y), (x + dx, y + dy))
                 for x, y in pes for dx, dy in lados)
        if not ok:
            onde = "na frente" if len(lados) == 1 else "em volta"
            probs.append(f"andar {nv}: {nm} em ({fx},{fy}) sem quadrado livre {onde} para usar (K90)")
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
            for linha in pr:
                print("   ", linha)
    print(f"{len(arqs) - ruins} de {len(arqs)} plantas sem problema")
    return 1 if ruins else 0


if __name__ == "__main__":
    raise SystemExit(main())
