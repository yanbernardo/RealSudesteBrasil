"""Robô fotógrafo: o teste automático dentro do jogo (D-50).

Gera um mod de teste separado, só Lua (`rsb_robo_fotos`), que percorre uma lista de lugares
num mundo de teste em modo debug, tira uma foto de cada um e anota o que fotografou. As fotos
são julgadas pelo subagente `juiz-em-jogo`. O mod NUNCA vai para a Workshop nem para dentro do
mod do mapa.

    montar <kit>      monta a lista (pontos do teleporte + interiores tirados do mapa compilado)
                      e grava o mod em saida/agentes/robo/mod/rsb_robo_fotos
    conferir          confere o mod gerado (lugares dentro do mapa, nomes, arquivos)
    instalar          copia o mod para Zomboid/mods (recusa com o jogo aberto)
    desinstalar       tira o mod de Zomboid/mods (idem)
    juntar            leva as fotos e a lista para saida/<kit>/fotos/<data>/ e faz a página

Uso (Python do .venv do KnoxMap, da pasta do projeto):
    python -X utf8 scripts/robo_fotos.py montar rio_piloto --prova
    python -X utf8 scripts/robo_fotos.py montar rio_piloto [--viewpoint] [--comparar-base]
    python -X utf8 scripts/robo_fotos.py instalar [--ativar]
    python -X utf8 scripts/robo_fotos.py juntar

Lido no jogo 42.23.0 (28/12/2026), com scripts/ler_classe_java.py e o Lua do jogo:
- `getCore():TakeFullScreenshot(nome)` grava a janela inteira em Zomboid/Screenshots/<nome>
  (o nome precisa trazer .png; subpasta não é criada). Lê o que já está na tela, por isso a
  interface tem de sair antes.
- Cada mod só escreve texto em Zomboid/mod_storage/<id do mod>/ (`getModStorage()`).
- Os cenários de debug do menu principal (DebugScenarios.lua) criam um mundo com um clique.
- O Viewpoint dá ao Lua `Viewpoint.View.next()` e `cycle()` (isométrico -> 1ª pessoa ->
  3ª pessoa). A 1ª pessoa começa olhando para onde o personagem está virado.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import html
import json
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
KNOX = RAIZ / "ferramentas" / "knoxmap-1.8.7.2"
PASTA = RAIZ / "saida" / "agentes" / "robo"
MOD_ID = "rsb_robo_fotos"
MOD = PASTA / "mod" / MOD_ID
ZOMBOID = Path(os.environ.get("USERPROFILE", str(Path.home()))) / "Zomboid"
JOGO = Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Steam/steamapps/common/ProjectZomboid"
CELL, CHUNKS, CHUNK = 256, 32, 8

# Esperas em milésimos de segundo; as mesmas vão para o Lua e para a conta do tempo.
TEMPOS = {
    "aviso": 6000,             # recado na tela antes de a interface sumir
    "carregar_min": 1500,      # depois do teleporte, antes de olhar se o chão chegou
    "carregar_estavel": 1500,  # o chão em volta precisa estar carregado por este tempo seguido
    "carregar_max": 30000,     # desiste de esperar e fotografa assim mesmo (anota)
    "assentar": 2500,          # luz, paredes cortadas e zoom, lugar novo
    "assentar_mesmo": 1200,    # só mudou o zoom ou a hora
    "assentar_vp": 8000,       # Viewpoint: monta as peças em 3D em volta
    "visao": 1500,             # entre uma troca de visão e outra
    "visao_max": 240000,       # a 1ª entrada no Viewpoint pode compilar shaders
    "gravar": 1500,            # o PNG é gravado na hora, pela linha de desenho
}

# Peças que não ocupam o quadrado (piso, parede, sujeira): o resto conta como móvel ou obstáculo.
LIVRE = ("floors_", "blends_", "walls_", "overlay_", "papernotices", "ceilings", "d_streetcracks", "street_curbs",
         "street_trafficlines", "fixtures_windows", "rsb_pisos", "rsb_paredes", "rsb_lajes", "rsb_calcadao",
         "rsb_janelas")
MORADIA = {"kitchen", "bedroom", "kidsbedroom", "livingroom", "bathroom", "hall", "closet", "laundry", "diningroom", "lobby"}
INTERNOS = {"empty", "emptyoutside", "elevator", "aesthetic"}   # cômodos que não interessam


def ascii_(s: str) -> str:
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()


def slug(s: str, n: int = 40) -> str:
    return re.sub(r"[^a-z0-9]+", "_", ascii_(s).lower()).strip("_")[:n].strip("_")


# ---------------------------------------------------------------- mapa compilado

class Mapa:
    """Cômodos e quadrados livres de um mapa compilado (lotheader + lotpack), em tiles do mundo."""

    def __init__(self, lots: Path, celulas=None):
        self.lots = lots
        self.celulas = {}
        for f in lots.glob("*.lotheader"):
            c = tuple(int(v) for v in f.stem.split("_"))
            if celulas is None or c in celulas:
                self.celulas[c] = self._cabecalho(f)
        if not self.celulas:
            raise SystemExit(f"nenhuma célula compilada em {lots}")
        self._quadrados = {}

    @staticmethod
    def _cabecalho(f: Path):
        d = f.read_bytes()
        p = 8 if d[:4] == b"LOTH" else 4

        def texto(p):
            e = d.index(b"\n", p)
            return d[p:e].decode("latin-1"), e + 1
        (n,) = struct.unpack_from("<i", d, p); p += 4
        nomes = []
        for _ in range(n):
            s, p = texto(p)
            nomes.append(s)
        _w, _h, lo, hi = struct.unpack_from("<4i", d, p); p += 16
        (n,) = struct.unpack_from("<i", d, p); p += 4
        cx, cy = (int(v) for v in f.stem.split("_"))
        comodos = []
        for _ in range(n):
            nome, p = texto(p)
            z, k = struct.unpack_from("<2i", d, p); p += 8
            rets = []
            for _ in range(k):
                x, y, w, h = struct.unpack_from("<4i", d, p); p += 16
                rets.append((cx * CELL + x, cy * CELL + y, w, h))
            (o,) = struct.unpack_from("<i", d, p); p += 4 + 12 * o
            comodos.append({"nome": nome, "z": z, "rets": rets})
        (n,) = struct.unpack_from("<i", d, p); p += 4
        predios = []
        for _ in range(n):
            (k,) = struct.unpack_from("<i", d, p); p += 4
            ids = struct.unpack_from(f"<{k}i", d, p); p += 4 * k
            predios.append([comodos[i] for i in ids if 0 <= i < len(comodos)])
        return {"nomes": nomes, "lo": lo, "hi": hi, "comodos": comodos, "predios": predios}

    def _celula(self, c):
        """{(x, y, z): [peças]} da célula inteira, lida uma vez só."""
        if c not in self._quadrados:
            cab, out = self.celulas.get(c), {}
            pack = self.lots / f"world_{c[0]}_{c[1]}.lotpack"
            if cab and pack.exists():
                d = pack.read_bytes()
                p = 8 if d[:4] == b"LOTP" else 4
                (n,) = struct.unpack_from("<i", d, p); p += 4
                offs = struct.unpack_from(f"<{n}q", d, p)
                nomes, ox, oy = cab["nomes"], c[0] * CELL, c[1] * CELL
                for kx in range(CHUNKS):
                    for ky in range(CHUNKS):
                        p = offs[kx * CHUNKS + ky]
                        if p < 0:
                            continue
                        pular = 0
                        for z in range(cab["lo"], cab["hi"] + 1):
                            for x in range(CHUNK):
                                for y in range(CHUNK):
                                    if pular > 0:
                                        pular -= 1
                                        continue
                                    (q,) = struct.unpack_from("<i", d, p); p += 4
                                    if q == -1:
                                        (pular,) = struct.unpack_from("<i", d, p); p += 4
                                        pular -= 1
                                        continue
                                    ids = struct.unpack_from(f"<{q - 1}i", d, p + 4); p += 4 * q
                                    out[(ox + kx * CHUNK + x, oy + ky * CHUNK + y, z)] = [nomes[i] for i in ids]
            self._quadrados[c] = out
        return self._quadrados[c]

    def pecas(self, x, y, z=0):
        return self._celula((x // CELL, y // CELL)).get((x, y, z), [])

    def tem(self, x, y):
        return (x // CELL, y // CELL) in self.celulas

    def livre(self, x, y, z=0):
        p = self.pecas(x, y, z)
        return bool(p) and any(s.startswith(("floors_", "blends_", "rsb_pisos", "rsb_lajes", "rsb_calcadao"))
                               for s in p) and all(s.startswith(LIVRE) for s in p) \
            and not any(s.startswith("blends_natural_02_") for s in p)      # água

    def comodo_em(self, x, y, z=0):
        for c in self.celulas.get((x // CELL, y // CELL), {"comodos": []})["comodos"]:
            if c["z"] == z and any(rx <= x < rx + w and ry <= y < ry + h for rx, ry, w, h in c["rets"]):
                return c
        return None

    def comodos_na_caixa(self, x0, y0, x1, y1):
        """Cômodos com o centro dentro da caixa; os cortados pela divisa de células são juntados."""
        out = []
        for c in self.celulas.values():
            for r in c["comodos"]:
                if r["nome"] in INTERNOS:
                    continue
                cx, cy = centro(r)
                if x0 <= cx < x1 and y0 <= cy < y1:
                    out.append(r)
        return out


def tiles(comodo):
    return {(x + i, y + j) for x, y, w, h in comodo["rets"] for i in range(w) for j in range(h)}


def centro(comodo):
    t = tiles(comodo)
    return sum(x for x, _ in t) / len(t) + 0.5, sum(y for _, y in t) / len(t) + 0.5


def angulo(x, y, cx, cy):
    """Graus do jogo: 0 = leste, 90 = sul (y cresce para o sul), 180 = oeste, 270 = norte."""
    return round(math.degrees(math.atan2(cy - (y + 0.5), cx - (x + 0.5))) % 360)


# ---------------------------------------------------------------- lista de fotos

def foto(lugar, x, y, z, zoom, visao="iso", ang=135, hora=13.0, **mais):
    return {"lugar": ascii_(lugar), "x": x, "y": y, "z": z, "zoom": zoom, "visao": visao, "ang": ang,
            "hora": hora, **mais}


def fotos_do_comodo(mapa: Mapa, r, lugar, viewpoint, mais):
    livres = [(x, y) for x, y in tiles(r) if mapa.livre(x, y, r["z"])]
    if not livres:
        return []
    cx, cy = centro(r)
    dist = lambda t: (t[0] + 0.5 - cx) ** 2 + (t[1] + 0.5 - cy) ** 2
    meio, canto = min(livres, key=lambda t: (dist(t), t)), max(livres, key=lambda t: (dist(t), t))
    xs, ys = [t[0] for t in tiles(r)], [t[1] for t in tiles(r)]
    lado = max(max(xs) - min(xs), max(ys) - min(ys)) + 1
    nome = f"{lugar} - {r['nome']} (andar {r['z']})"
    out = [foto(nome, *meio, r["z"], 0.5 if lado <= 12 else 1.0, ang=angulo(*meio, cx, cy), tipo="dentro",
                comodo=r["nome"], **mais)]
    if viewpoint:
        # 1ª pessoa: do canto mais longe, olhando para o meio do cômodo
        out.append(foto(nome, *canto, r["z"], 0.5, "vp1", angulo(*canto, cx, cy), tipo="dentro",
                        comodo=r["nome"], **mais))
    return out


def escolher_comodos(comodos, maximo):
    """Até dois cômodos de cada tipo, no térreo e em cima; andares iguais entram uma vez só."""
    vistos, out, quantos = set(), [], defaultdict(int)
    # os que mais dizem do prédio vêm primeiro; salão de loja, nave, cela etc. contam como sala
    ordem = {"kitchen": 1, "bedroom": 2, "bathroom": 3, "hall": 5, "laundry": 5, "storage": 6, "janitor": 6, "closet": 6}
    for r in sorted(comodos, key=lambda r: (ordem.get(r["nome"], 0), r["z"], -len(tiles(r)))):
        chave = (r["nome"], len(tiles(r)), r["z"] == 0)
        if chave in vistos or len(tiles(r)) < 4 or quantos[chave[0], chave[2]] >= 2:
            continue
        vistos.add(chave)
        quantos[chave[0], chave[2]] += 1
        out.append(r)
    return sorted(out[:maximo], key=lambda r: r["z"])


def ponto_de_fora(mapa: Mapa, x0, y0, x1, y1):
    """Quadrado livre a 2-6 tiles da frente sul ou leste (os lados que a câmera do jogo mostra)."""
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
    for d in range(2, 7):
        for x, y in ((cx, y1 + d), (x1 + d, cy), (x1 + d, y1 + d), (cx - 2, y1 + d), (cx + 2, y1 + d)):
            if mapa.livre(x, y) and not mapa.comodo_em(x, y):
                return x, y
    return None


def familia(planta: str) -> str:
    s = re.sub(r"^RSB (Vanilla )?", "", planta)
    s = re.sub(r"_[NSEWO]$| [NSEWO]$", "", s)
    return re.sub(r"(_\d+x\d+)?(_[a-z]?\d+)?$|_[a-d]$", "", s) or s


def predios_do_mapa(knox: Path, nome: str, cfg: dict):
    """[{caixa, planta, familia, tipo}] de cada prédio, com a planta do nosso kit que ele usou."""
    saida = knox / "output" / nome
    corpo = lambda f: re.sub(r"\s+", "", (t := f.read_text(encoding="utf-8", errors="replace"))[t.find("<room"):])
    kit = {}
    for f in sorted((knox / "presets" / "buildings").glob("RSB*.tbx")):
        kit.setdefault(corpo(f), f.stem)
    ox, oy = cfg["cell"][0] * 300, cfg["cell"][1] * 300        # origem do desenho (células de 300)
    out = []
    with open(saida / f"{nome}_placements.csv", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            f = saida / "buildings" / r["file"]
            planta = kit.get(corpo(f)) if f.exists() else None
            x, y = ox + int(r["tile_x"]), oy + int(r["tile_y"])
            out.append({"caixa": (x, y, x + int(r["width"]), y + int(r["height"])), "planta": planta,
                        "familia": familia(planta) if planta else None, "tipo": r["kind"], "nome": r["name"]})
    return out


def fotos_do_predio(mapa, p, viewpoint, max_comodos, mais):
    lugar = f"Interior {p['planta'] or p['tipo']}".replace("RSB Vanilla ", "").replace("RSB ", "")
    mais = {**mais, "planta": p["planta"] or ""}
    x0, y0, x1, y1 = p["caixa"]
    out = []
    fora = ponto_de_fora(mapa, x0, y0, x1, y1)
    if fora:
        ang = angulo(*fora, (x0 + x1) / 2, (y0 + y1) / 2)
        out.append(foto(f"{lugar} - fachada", *fora, 0, 1.0, ang=ang, tipo="fora", **mais))
        if viewpoint:
            out.append(foto(f"{lugar} - fachada", *fora, 0, 1.0, "vp1", ang, tipo="fora", **mais))
    for r in escolher_comodos(mapa.comodos_na_caixa(x0, y0, x1, y1), max_comodos):
        out += fotos_do_comodo(mapa, r, lugar, viewpoint, mais)
    return out


def secoes_do_checklist(grupo: str):
    """{número da parte: título} do TESTE_*.md ligado ao grupo do teleporte."""
    m = re.search(r"\((TESTE_\w+)\)", grupo)
    f = RAIZ / f"{m.group(1)}.md" if m else None
    if not f or not f.exists():
        return "", {}
    return f.name, {n: t.strip() for n, t in re.findall(r"^## (\d+)\. (.+)$", f.read_text(encoding="utf-8"), re.M)}


def pontos_teleporte(filtro: str):
    import sys as _s
    _s.path.insert(0, str(RAIZ / "scripts"))
    tel = json.loads((RAIZ / "kits/marcos/teleporte.json").read_text(encoding="utf-8"))
    out = []
    for g in tel["grupos"]:
        if not re.search(filtro, g["grupo"], re.I):
            continue
        arq, secoes = secoes_do_checklist(g["grupo"])
        for p in g["pontos"]:
            if "tile" in p:
                x, y = p["tile"]
            elif "lat" in p:
                import grade
                x, y = grade.latlon_para_tile(p["lat"], p["lon"])
            else:
                continue
            m = re.match(r"(\d+)", p["nome"])
            parte = m.group(1) if m else ""
            out.append({"nome": p["nome"], "x": int(x), "y": int(y), "grupo": g["grupo"], "parte": parte,
                        "checklist": arq, "esperado": secoes.get(parte, "")})
    return out


def lista_do_mapa(a, cfg, nome_kit):
    mapa = Mapa(KNOX / "output" / cfg["mapName"] / "lots")
    pontos = [p for p in pontos_teleporte(a.grupo) if mapa.tem(p["x"], p["y"])]
    fora = len(pontos_teleporte(a.grupo)) - len(pontos)
    if fora:
        print(f"AVISO: {fora} pontos do teleporte fora do mapa compilado, deixados de lado")
    predios = predios_do_mapa(KNOX, cfg["mapName"], cfg)
    marcos = [m["centro_tiles"] for m in cfg.get("marcos", []) if "centro_tiles" in m]
    if a.prova:
        # 1ª rodada: pouca coisa, para descobrir se a foto pega a interface, o interior e o Viewpoint
        pontos = [p for p in pontos if "Cristo" in p["nome"]][:1] + [p for p in pontos if "Rua de classe" in p["nome"]][:1]
        a.viewpoint = True
    fotos = []
    for p in pontos:
        x, y = p["x"], p["y"]
        mais = {k: p[k] for k in ("grupo", "parte", "checklist", "esperado")}
        r = mapa.comodo_em(x, y)
        alvo = min(marcos + [((b["caixa"][0] + b["caixa"][2]) / 2, (b["caixa"][1] + b["caixa"][3]) / 2) for b in predios],
                   key=lambda c: math.dist(c, (x, y)), default=None)
        perto = alvo and math.dist(alvo, (x, y)) <= 30
        ang = angulo(x, y, *alvo) if perto else 0
        for zoom in ((0.75,) if r else (2.0, 1.0)):
            fotos.append(foto(p["nome"], x, y, 0, zoom, ang=ang, tipo="dentro" if r else "fora", **mais))
        if a.viewpoint:
            for g in ([ang] if perto or r else (0, 90, 180, 270)):
                fotos.append(foto(p["nome"], x, y, 0, 1.0, "vp1", g, tipo="dentro" if r else "fora", **mais))
    # um prédio de cada família do nosso kit, o mais perto de um ponto do teleporte
    todos = pontos_teleporte(a.grupo) or [{"x": x, "y": y} for x, y in marcos]
    dist = lambda b: min(math.dist(((b["caixa"][0] + b["caixa"][2]) / 2, (b["caixa"][1] + b["caixa"][3]) / 2),
                                   (p["x"], p["y"])) for p in todos)
    grupos = defaultdict(list)
    for b in predios:
        if b["familia"]:
            grupos[b["familia"]].append(b)
    escolhidos = []
    for fam in sorted(grupos):
        escolhidos += sorted(grupos[fam], key=dist)[:a.interiores]
    for pred in a.predio or []:
        x, y = (int(v) for v in pred.split(","))
        dentro = [b for b in predios if b["caixa"][0] <= x < b["caixa"][2] and b["caixa"][1] <= y < b["caixa"][3]]
        if not dentro:
            print(f"AVISO: nenhum prédio em {pred}")
        escolhidos += [b for b in dentro if b not in escolhidos]
    if a.prova:
        escolhidos = [b for b in escolhidos if b["familia"] == "predio_br"][:1]
    for b in escolhidos:
        fotos += fotos_do_predio(mapa, b, a.viewpoint, 4 if a.prova else a.comodos,
                                 {"grupo": "Interiores", "parte": "", "checklist": "", "esperado": ""})
    return mapa, fotos, sorted(grupos)


BASE = [   # comparação: tipo de lugar, células do jogo base onde procurar, cômodos exigidos, andares
    ("casa pequena", [(41, y) for y in range(36, 42)] + [(42, y) for y in range(36, 42)],
     {"kitchen", "bedroom", "livingroom", "bathroom"}, (1, 1)),
    ("sobrado", [(41, y) for y in range(36, 42)] + [(42, y) for y in range(36, 42)],
     {"kitchen", "bedroom", "livingroom", "bathroom"}, (2, 2)),
    ("predio de apartamentos", [(x, y) for x in range(48, 53) for y in range(5, 12)],
     {"kitchen", "bedroom", "bathroom"}, (3, 12)),
    ("mercado", [(52, 8)], {"grocery"}, (1, 3)),
    ("igreja", [(41, y) for y in range(36, 42)] + [(x, y) for x in range(48, 53) for y in range(5, 12)],
     {"church"}, (1, 4)),
]


def lista_da_base(a):
    """Lugares do Muldraugh, KY para comparar. Não cabem no nosso mundo (D-36): são outro save."""
    pasta = JOGO / "media/maps/Muldraugh, KY"
    fotos = []
    for tipo, cels, exige, (amin, amax) in BASE:
        achado = None
        for c in cels:
            if not (pasta / f"{c[0]}_{c[1]}.lotheader").exists():
                continue
            m = Mapa(pasta, {c})
            for ids in m.celulas[c]["predios"]:
                uteis = [r for r in ids if r["nome"] not in INTERNOS and r["z"] >= 0]
                andares = {r["z"] for r in uteis}
                nomes = [r["nome"] for r in uteis]
                moradia = "bedroom" not in exige or sum(n in MORADIA for n in nomes) >= 0.97 * len(nomes)
                if exige <= set(nomes) and moradia and amin <= len(andares) <= amax:
                    t = set().union(*(tiles(r) for r in uteis))
                    caixa = (min(x for x, _ in t), min(y for _, y in t), max(x for x, _ in t) + 1, max(y for _, y in t) + 1)
                    if any(v % CELL in (0, 255) for v in caixa):
                        continue            # cortado pela divisa da célula
                    achado = (m, {"caixa": caixa, "planta": None, "tipo": f"jogo base {tipo}"})
                    break
            if achado:
                break
        if not achado:
            print(f"AVISO: não achei '{tipo}' no jogo base")
            continue
        fotos += fotos_do_predio(*achado, a.viewpoint, a.comodos,
                                 {"grupo": "Jogo base", "parte": "", "checklist": "", "esperado": f"comparacao: {tipo}"})
    return fotos


def tempo_estimado(fotos) -> float:
    """Segundos, só com as esperas programadas (carregamento contado com 2 s além do mínimo)."""
    t, ant = TEMPOS["aviso"] / 1000, None
    for f in fotos:
        lugar = (f["x"], f["y"], f["z"])
        novo = ant is None or lugar != (ant["x"], ant["y"], ant["z"])
        if novo:
            t += (TEMPOS["carregar_min"] + TEMPOS["carregar_estavel"] + 2000) / 1000
        trocas = 0
        if f["visao"] != "iso":
            trocas = 1 + (2 if ant and ant["visao"] != "iso" else 0)
        elif ant and ant["visao"] != "iso":
            trocas = 2
        t += trocas * TEMPOS["visao"] / 1000
        t += TEMPOS["assentar_vp" if f["visao"] != "iso" else "assentar" if novo else "assentar_mesmo"] / 1000
        t += TEMPOS["gravar"] / 1000
        ant = f
    return t


# ---------------------------------------------------------------- mod

LUA = r'''-- Real Sudeste Brasil: ROBO FOTOGRAFO (mod de TESTE; nunca vai para a Workshop).
-- Gerado por scripts/robo_fotos.py. Nao editar a mao.
-- So funciona em modo debug, sem multiplayer, num save cujo nome comeca com RSB_ROBO, e so
-- comeca por escolha do usuario: cenario "RSB ROBO" do menu principal, tecla F8 ou menu de debug.
require "DebugUIs/DebugScenarios"

RSB_RoboFotos = RSB_RoboFotos or {}
local R = RSB_RoboFotos
R.PREFIXO = "RSB_ROBO"
R.rodando = false

local function agora() return getTimestampMs() end
local function diga(t) print("[RSB Robo] " .. t) end

---------------------------------------------------------------- travas
function R.podeRodar()
    if not isDebugEnabled() then return false, "o jogo nao esta em modo debug" end
    if isClient() or isServer() then return false, "nao funciona no multiplayer" end
    local nome = getWorld():getWorld()
    if type(nome) ~= "string" or string.sub(nome, 1, #R.PREFIXO) ~= R.PREFIXO then
        return false, "este save nao e do robo (o nome precisa comecar com " .. R.PREFIXO .. ")"
    end
    return true
end

function R.listaDoMapa()
    local mapa = getWorld():getMap() or ""
    for _, l in ipairs(R.listas or {}) do
        if string.find(mapa, l.mapa, 1, true) then return l end
    end
    return nil
end

---------------------------------------------------------------- arquivo de anotacoes (uma linha JSON por foto)
local function json(v)
    if type(v) == "table" then
        local t = {}
        for _, par in ipairs(v) do t[#t + 1] = '"' .. par[1] .. '":' .. json(par[2]) end
        return "{" .. table.concat(t, ",") .. "}"
    elseif type(v) == "number" then
        if v ~= v or v == math.huge or v == -math.huge then return "null" end
        if v == math.floor(v) then return string.format("%d", v) end
        return string.format("%.3f", v)
    elseif type(v) == "boolean" then
        return v and "true" or "false"
    elseif v == nil then
        return "null"
    end
    local s = tostring(v)
    s = string.gsub(s, "\\", "/")
    s = string.gsub(s, '"', "'")
    s = string.gsub(s, "%c", " ")
    return '"' .. s .. '"'
end

local function anotar(linha)
    local nome = R.lista.id .. ".jsonl"
    local f = getModStorage and getModStorage():appender(nome) or getFileWriter(nome, true, true)
    if f then
        f:writeln(json(linha))
        f:close()
    end
end

---------------------------------------------------------------- Viewpoint (opcional)
local function temViewpoint()
    return Viewpoint ~= nil and Viewpoint.View ~= nil
end

local AGORA_E = { first = "iso", third = "vp1", isometric = "vp3" }   -- next() diz a PROXIMA visao
local function visaoAtual()
    if not temViewpoint() then return "iso" end
    return AGORA_E[Viewpoint.View.next()] or "iso"
end

---------------------------------------------------------------- preparo do lugar
local function acertarZoom(alvo)
    local c = getCore()
    for _ = 1, 20 do
        local atual = R.zoomAlvo or c:getZoom(0)
        local mais, menos = c:getNextZoom(0, 1), c:getNextZoom(0, -1)
        local dir, prox = 1, mais
        if math.abs(menos - alvo) < math.abs(mais - alvo) then dir, prox = -1, menos end
        if math.abs(prox - alvo) >= math.abs(atual - alvo) - 0.001 then return end
        c:doZoomScroll(0, dir)
        R.zoomAlvo = prox
    end
end

local CLIMA = { { 3, 0 }, { 5, 0 }, { 6, 0 }, { 8, 0 } }   -- chuva, neblina, vento, nuvens
local function horaEClima(hora)
    getGameTime():setTimeOfDay(hora)
    local cl = getClimateManager()
    if cl:getWeatherPeriod():isRunning() then cl:stopWeatherAndThunder() end
    for _, c in ipairs(CLIMA) do
        local v = cl:getClimateFloat(c[1])
        v:setEnableOverride(true)
        v:setOverride(c[2], 1)
    end
end

local function semZumbis()
    -- igual a DebugContextMenu.OnRemoveAllZombies
    local n, lista = 0, getCell():getObjectListForLua()
    for i = lista:size(), 1, -1 do
        local z = lista:get(i - 1)
        if instanceof(z, "IsoZombie") then
            z:removeFromWorld()
            z:removeFromSquare()
            n = n + 1
        end
    end
    R.zumbis = (R.zumbis or 0) + n
end

local function acenderLuzes(p)
    local sq = p:getCurrentSquare()
    local sala = sq and sq:getRoom()
    if not sala then return end
    local ls = sala:getLightSwitches()
    for i = 0, ls:size() - 1 do
        local s = ls:get(i)
        if not s:isActivated() then s:setActive(true) end
    end
end

local function protegido(p, liga)
    p:setGhostMode(liga)
    p:setGodMod(liga)
    p:setInvisible(liga)
    p:setZombiesDontAttack(liga)
    p:setNoClip(liga)
    p:setBlockMovement(liga)
    getCore():setDisplayPlayerModel(not liga)
end

local function interface(mostra)
    if mostra == not R.escondida then return end
    ISUIHandler.setVisibleAllUI(mostra)
    R.escondida = not mostra
end

local function carregado(f)
    local cell, r = getCell(), R.lista.raio
    for dx = -r, r, r do
        for dy = -r, r, r do
            local x, y = f.x + dx, f.y + dy
            local a = R.lista.area
            if x >= a[1] and x < a[3] and y >= a[2] and y < a[4] and not cell:getGridSquare(x, y, 0) then
                return false
            end
        end
    end
    return cell:getGridSquare(f.x, f.y, f.z) ~= nil
end

local function noLugar(p, f)
    return math.abs(p:getX() - f.x - 0.5) < 0.8 and math.abs(p:getY() - f.y - 0.5) < 0.8
        and math.abs(p:getZ() - f.z) < 0.3
end

---------------------------------------------------------------- a rodada, um passo de cada vez
local passos = {}

local function ir(passo)
    R.passo = passo
    R.desde = agora()
end

local function passou(ms) return agora() - R.desde >= ms end

local function T(nome) return R.tempos[nome] end

function passos.aviso()
    if passou(T("aviso")) then
        interface(false)
        ir("proxima")
    end
end

function passos.proxima()
    R.i = R.i + 1
    local f = R.lista.fotos[R.i]
    if not f then return R.terminar("fim") end
    R.f, R.inicio, R.zumbis, R.tentativas, R.obs = f, agora(), 0, 0, ""
    R.novo = not R.ultima or R.ultima.x ~= f.x or R.ultima.y ~= f.y or R.ultima.z ~= f.z
    if f.visao ~= "iso" and not temViewpoint() then
        anotar({ { "evento", "pulada" }, { "n", f.n }, { "arquivo", f.arq }, { "motivo", "Viewpoint nao esta ligado" } })
        return
    end
    -- mesmo lugar, mesma visao e mesmo angulo: nao precisa sair do Viewpoint
    if f.visao ~= "iso" and not R.novo and visaoAtual() == f.visao and R.ultima.ang == f.ang then
        return ir("preparar")
    end
    R.alvo, R.depois, R.trocaInicio, R.trocou = "iso", R.novo and "teleportar" or "virar", agora(), nil
    ir("visao")
end

-- troca a visao do Viewpoint ate chegar em R.alvo; o Viewpoint atende um pedido de cada vez
function passos.visao()
    if visaoAtual() == R.alvo then
        if not R.trocou or passou(T("visao")) then ir(R.depois) end
        return
    end
    if agora() - R.trocaInicio > T("visao_max") then
        R.obs = R.obs .. "a visao nao trocou para " .. R.alvo .. "; "
        return ir(R.depois)
    end
    if not R.trocou or passou(T("visao")) then
        Viewpoint.View.cycle()
        R.trocou = true
        R.desde = agora()
    end
end

function passos.teleportar()
    local p, f = getSpecificPlayer(0), R.f
    p:teleportTo(f.x + 0.5, f.y + 0.5, f.z)
    R.tentativas = R.tentativas + 1
    R.bomDesde = nil
    ir("carregar")
end

function passos.carregar()
    if not passou(T("carregar_min")) then return end
    if passou(T("carregar_max")) then
        R.obs = R.obs .. "o lugar nao terminou de carregar; "
        return ir("virar")
    end
    if not carregado(R.f) then
        R.bomDesde = nil
        return
    end
    R.bomDesde = R.bomDesde or agora()
    if agora() - R.bomDesde < T("carregar_estavel") then return end
    if not noLugar(getSpecificPlayer(0), R.f) then
        -- o andar de cima ainda nao existia na hora do teleporte: o personagem caiu; repete
        if R.tentativas < 4 then return ir("teleportar") end
        R.obs = R.obs .. "o personagem nao ficou no lugar pedido; "
    end
    ir("virar")
end

function passos.virar()
    getSpecificPlayer(0):setDirectionAngle(R.f.ang)
    if R.f.visao ~= "iso" then
        R.alvo, R.depois, R.trocaInicio, R.trocou = R.f.visao, "preparar", agora(), nil
        ir("visao")
    else
        ir("preparar")
    end
end

function passos.preparar()
    local p, f = getSpecificPlayer(0), R.f
    semZumbis()
    horaEClima(f.hora)
    acenderLuzes(p)
    if f.visao == "iso" then
        p:setDirectionAngle(f.ang)
        acertarZoom(f.zoom)
    end
    ir("assentar")
end

function passos.assentar()
    local nome = R.f.visao ~= "iso" and "assentar_vp" or (R.novo and "assentar" or "assentar_mesmo")
    if passou(T(nome)) then ir("fotografar") end
end

function passos.fotografar()
    semZumbis()
    getGameTime():setTimeOfDay(R.f.hora)
    R.fps = getAverageFPS()
    R.clique = agora()
    getCore():TakeFullScreenshot(R.f.arq)
    ir("gravar")
end

function passos.gravar()
    if not passou(T("gravar")) then return end
    local p, f = getSpecificPlayer(0), R.f
    local sala = p:getCurrentSquare() and p:getCurrentSquare():getRoom()
    anotar({ { "evento", "foto" }, { "n", f.n }, { "arquivo", f.arq }, { "lugar", f.lugar },
        { "x", f.x }, { "y", f.y }, { "z", f.z },
        { "real_x", p:getX() }, { "real_y", p:getY() }, { "real_z", p:getZ() },
        { "comodo_real", sala and sala:getName() or "" },
        { "hora", getGameTime():getTimeOfDay() }, { "zoom", getCore():getZoom(0) },
        { "visao", visaoAtual() }, { "angulo", p:getDirectionAngle() }, { "fps", R.fps },
        { "zumbis_tirados", R.zumbis }, { "erros_lua", getLuaDebuggerErrorCount() - R.erros0 },
        { "inicio_ms", R.inicio }, { "clique_ms", R.clique }, { "fim_ms", agora() }, { "obs", R.obs } })
    R.feitas = R.feitas + 1
    R.ultima = f
    diga(R.i .. "/" .. #R.lista.fotos .. " " .. f.lugar)
    ir("proxima")
end

function R.tick()
    if not R.rodando then return end
    local p = getSpecificPlayer(0)
    if not p or not R.podeRodar() then
        R.rodando = false
        return
    end
    if p:isDead() then return R.terminar("o personagem morreu") end
    local ok, erro = pcall(passos[R.passo])
    if not ok then
        diga("erro no passo " .. tostring(R.passo) .. ": " .. tostring(erro))
        R.terminar("erro no passo " .. tostring(R.passo) .. ": " .. tostring(erro))
    end
end

---------------------------------------------------------------- comecar e terminar
local function recado(texto)
    local w, h = 460, 200
    local m = ISModalDialog:new(getCore():getScreenWidth() / 2 - w / 2, getCore():getScreenHeight() / 2 - h / 2, w, h, texto, false)
    m:initialise()
    m:addToUIManager()
end

function R.comecar()
    if R.rodando then return end
    local pode, porque = R.podeRodar()
    if not pode then
        diga("nao comecei: " .. porque)
        return
    end
    local l = R.listaDoMapa()
    if not l then return recado("Robo de fotos: nao tenho lista para este mapa (" .. tostring(getWorld():getMap()) .. ").") end
    R.lista, R.i, R.feitas, R.ultima, R.zoomAlvo = l, 0, 0, nil, nil
    R.erros0 = getLuaDebuggerErrorCount()
    protegido(getSpecificPlayer(0), true)
    local c = getCore()
    anotar({ { "evento", "inicio" }, { "lista", l.id }, { "kit", l.kit }, { "mapa", l.mapa }, { "save", getWorld():getWorld() },
        { "versao", c:getVersion() }, { "largura", c:getScreenWidth() }, { "altura", c:getScreenHeight() },
        { "viewpoint", temViewpoint() }, { "fotos", #l.fotos }, { "ms", agora() } })
    local texto = "Robo de fotos: " .. #l.fotos .. " fotos, uns " .. l.minutos .. " min. Nao mexa no mouse. F8 ou ESC para."
    diga(texto)
    getSpecificPlayer(0):setHaloNote(texto, 120, 255, 120, 300)
    R.rodando = true
    ir("aviso")
end

function R.terminar(motivo)
    R.rodando = false
    interface(true)
    local p = getSpecificPlayer(0)
    if p then protegido(p, false) end
    if temViewpoint() and visaoAtual() ~= "iso" then R.voltarIso = true end
    local erros, lista = getLuaDebuggerErrorCount() - R.erros0, getLuaDebuggerErrors()
    for i = math.max(0, lista:size() - math.min(erros, 10)), lista:size() - 1 do
        anotar({ { "evento", "erro_lua" }, { "texto", string.sub(tostring(lista:get(i)), 1, 400) } })
    end
    anotar({ { "evento", "fim" }, { "motivo", motivo }, { "feitas", R.feitas }, { "erros_lua", erros }, { "ms", agora() } })
    diga("acabou (" .. motivo .. "): " .. R.feitas .. " fotos")
    getSoundManager():playUISound("UIActivatePlayButton")
    recado("Robo de fotos: " .. (motivo == "fim" and "ACABOU" or motivo) .. ". " .. R.feitas .. " de " .. #R.lista.fotos
        .. " fotos em Zomboid/Screenshots. Pode sair do jogo e avisar o Claude.")
end

function R.tecla(key)
    if R.rodando and (key == Keyboard.KEY_F8 or key == Keyboard.KEY_ESCAPE) then
        R.terminar("parado pelo usuario")
    elseif key == Keyboard.KEY_F8 and getSpecificPlayer(0) then
        R.comecar()
    end
end

function R.menu(player, context, worldobjects, test)
    if test or not R.podeRodar() then return end
    context:addDebugOption("RSB: robo de fotos (F8)", nil, R.comecar)
end

---------------------------------------------------------------- mundo de teste pelo menu principal
function R.caixaDeAreia()
    SandboxVars.Zombies = 6                       -- nenhum
    if SandboxVars.ZombieConfig then SandboxVars.ZombieConfig.PopulationMultiplier = 0.0 end
    SandboxVars.ClimateCycle = 2                  -- sem mau tempo
    SandboxVars.FogCycle = 2                      -- sem neblina
    SandboxVars.StartTime = 3                     -- meio-dia
    SandboxVars.ElecShut = 9                      -- luz e agua nunca acabam
    SandboxVars.WaterShut = 9
    SandboxVars.ElecShutModifier = 2147483647
    SandboxVars.WaterShutModifier = 2147483647
    SandboxVars.Helicopter = 1
    SandboxVars.Alarm = 1
end

-- igual a DebugScenarios:launchScenario, mas com nome de save, modo e mapa certos
function R.abrirMundo(l)
    if not isDebugEnabled() or isClient() then return end
    if not getMapInfo(l.mapa) then
        return recado("Robo de fotos: o mapa '" .. l.mapa .. "' nao esta ativo. Ligue o mod do mapa em Mods e volte aqui.")
    end
    local nome = R.PREFIXO .. "_" .. l.kit .. "_" .. os.date("%Y%m%d_%H%M%S")
    MainScreen.instance:setDefaultSandboxVars()
    R.caixaDeAreia()
    selectedDebugScenario = l.cenario
    R.pedido = nome
    getWorld():setGameMode(GameMode.SANDBOX)
    getWorld():setMap(l.mapa)
    getWorld():setWorld(nome)
    createWorld(nome)
    diga("abrindo o mundo de teste " .. nome)
    GameWindow.doRenderEvent(false)
    Events.OnNewGame.Add(DebugScenarios.ongamestart)
    forceChangeState(LoadingQueueState.new())
    if DebugScenarios.instance then DebugScenarios.instance:setVisible(false) end
end

function R.registrar()
    if R.registrado then return end
    R.registrado = true
    for _, l in ipairs(R.listas or {}) do
        local f = l.fotos[1]
        l.cenario = { name = "RSB ROBO: " .. l.titulo, world = l.mapa, startLoc = { x = f.x, y = f.y, z = 0 }, rsbRobo = l,
            onStart = function() end }
        debugScenarios["RSB_ROBO_" .. l.id] = l.cenario
    end
    local original = DebugScenarios.launchScenario
    DebugScenarios.launchScenario = function(self, cenario)
        if cenario and cenario.rsbRobo then return R.abrirMundo(cenario.rsbRobo) end
        return original(self, cenario)
    end
    local menu = doDebugScenarios
    doDebugScenarios = function()
        menu()
        R.semClique()
    end
end

-- so com "montar --sem-clique": abre o mundo de teste sozinho, UMA vez por lista
function R.semClique()
    local l = R.listas and R.listas[1]
    if not (R.sem_clique and l and isDebugEnabled() and getModStorage) then return end
    local marca = "aberto_" .. l.id .. ".txt"
    if getModStorage():exists(marca) then return end
    local f = getModStorage():writer(marca)
    f:writeln("aberto")
    f:close()
    R.abrirMundo(l)
end

function R.jogoComecou()
    -- sem isto, o proximo save aberto na mesma sessao nasceria no lugar do cenario
    if selectedDebugScenario and selectedDebugScenario.rsbRobo then selectedDebugScenario = nil end
    if R.pedido and R.pedido == getWorld():getWorld() then R.comecarEm = agora() + 10000 end
    R.pedido = nil
end

function R.espera()
    if R.comecarEm and agora() >= R.comecarEm then
        R.comecarEm = nil
        R.comecar()
    end
    if R.voltarIso and not R.rodando then
        if visaoAtual() == "iso" then
            R.voltarIso = nil
        elseif agora() - (R.voltei or 0) > 2000 then
            R.voltei = agora()
            Viewpoint.View.cycle()
        end
    end
end

Events.OnGameBoot.Add(R.registrar)
Events.OnGameStart.Add(R.jogoComecou)
Events.OnTick.Add(R.espera)
Events.OnTick.Add(R.tick)
Events.OnKeyPressed.Add(R.tecla)
Events.OnFillWorldObjectContextMenu.Add(R.menu)
'''


def lua_valor(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return repr(v)
    return '"' + ascii_(str(v)).replace("\\", "/").replace('"', "'") + '"'


def gravar_mod(listas, sem_clique):
    if MOD.exists():
        if f"id={MOD_ID}" not in (MOD / "42/mod.info").read_text(encoding="utf-8"):
            raise SystemExit(f"{MOD} não é do robô; não mexi")
        shutil.rmtree(MOD)
    (MOD / "42").mkdir(parents=True)
    lua = MOD / "common/media/lua/client/RSB_Robo"
    lua.mkdir(parents=True)
    (MOD / "42/mod.info").write_text(
        "name=RSB Robo de fotos (SO TESTE)\n" f"id={MOD_ID}\n"
        "description=Ferramenta de teste do Real Sudeste Brasil. So age em modo debug, num save chamado RSB_ROBO. "
        "Desligue depois do teste.\nversionMin=42.23\n", encoding="utf-8")
    (lua / "RSB_RoboFotos.lua").write_text(LUA, encoding="utf-8", newline="\n")
    campos = ("n", "arq", "lugar", "x", "y", "z", "zoom", "visao", "ang", "hora")
    s = ["-- Gerado por scripts/robo_fotos.py. Nao editar a mao.", "RSB_RoboFotos = RSB_RoboFotos or {}",
         f"RSB_RoboFotos.sem_clique = {lua_valor(sem_clique)}",
         "RSB_RoboFotos.tempos = { " + ", ".join(f"{k} = {v}" for k, v in TEMPOS.items()) + " }",
         "RSB_RoboFotos.listas = {"]
    for l in listas:
        s.append("  { " + ", ".join(f"{k} = {lua_valor(l[k])}" for k in ("id", "kit", "mapa", "titulo", "raio", "minutos"))
                 + ", area = { " + ", ".join(map(str, l["area"])) + " }, fotos = {")
        s += ["    { " + ", ".join(f"{k} = {lua_valor(f[k])}" for k in campos) + " }," for f in l["fotos"]]
        s.append("  } },")
    s.append("}")
    (lua / "RSB_RoboFotos_Lista.lua").write_text("\n".join(s) + "\n", encoding="utf-8", newline="\n")
    # a lista completa (com o que se espera ver) viaja com o mod, para o `juntar`
    for l in listas:
        (MOD / "common" / f"{l['id']}.json").write_text(json.dumps(l, ensure_ascii=False, indent=1), encoding="utf-8")


def nome_da_pasta_do_mapa(cfg) -> str:
    """Nome da pasta em media/maps (é ele que o jogo usa), do mapa instalado ou tirado do título."""
    for f in (ZOMBOID / "mods" / cfg["modId"] / "common/media/maps").glob("*/map.info"):
        if any(f.parent.glob("*.lotheader")):   # as pastas "RSB Nascer - ..." não são o mapa
            return f.parent.name
    return re.sub(r"\s+", " ", re.sub(r"[^\w \-]", "", cfg["title"])).strip()


def montar(a):
    cfg = json.loads((RAIZ / "scripts/testes" / f"{a.kit}.json").read_text(encoding="utf-8"))
    mapa, fotos, familias = lista_do_mapa(a, cfg, a.kit)
    if not fotos:
        raise SystemExit("nenhum lugar na lista")
    marca = dt.datetime.now().strftime("%Y%m%d_%H%M")
    pasta = nome_da_pasta_do_mapa(cfg)
    cels = list(mapa.celulas)
    area = [min(c[0] for c in cels) * CELL, min(c[1] for c in cels) * CELL,
            (max(c[0] for c in cels) + 1) * CELL, (max(c[1] for c in cels) + 1) * CELL]
    listas = [dict(id=f"{a.kit}_{marca}", kit=a.kit, mapa=pasta, titulo="fotos " + a.kit + (" (prova)" if a.prova else ""),
                   area=area, raio=24, fotos=fotos)]
    if a.comparar_base:
        listas.append(dict(id=f"jogo_base_{marca}", kit="jogo_base", mapa="Muldraugh, KY",
                           titulo="jogo base (comparacao)", area=[0, 0, 20000, 16000], raio=24, fotos=lista_da_base(a)))
    for l in listas:
        for n, f in enumerate(l["fotos"], 1):
            f["n"] = n
            f["arq"] = f"rsb_robo_{l['id']}_{n:03d}_{slug(f['lugar'])}_{f['visao']}.png"
        l["minutos"] = max(1, math.ceil(tempo_estimado(l["fotos"]) / 60))
    gravar_mod(listas, a.sem_clique)
    for l in listas:
        lug = len({(f["x"], f["y"], f["z"]) for f in l["fotos"]})
        vp = sum(f["visao"] != "iso" for f in l["fotos"])
        t = tempo_estimado(l["fotos"])
        print(f"{l['titulo']}: {len(l['fotos'])} fotos ({vp} no Viewpoint) em {lug} lugares; "
              f"uns {t / 60:.1f} min ({t / lug:.0f} s por lugar)")
    print("famílias de prédio do kit achadas no mapa:", ", ".join(familias))
    print("mod gerado em", MOD)
    return conferir(a)


def listas_do_mod(mod=MOD):
    return [json.loads(f.read_text(encoding="utf-8")) for f in sorted((mod / "common").glob("*.json"))]


def conferir(a) -> int:
    erros = []
    for l in listas_do_mod():
        nomes = [f["arq"] for f in l["fotos"]]
        if len(set(nomes)) != len(nomes):
            erros.append(f"{l['id']}: nomes de foto repetidos")
        if l["kit"] == "jogo_base":
            lots, cels = JOGO / "media/maps/Muldraugh, KY", {(f["x"] // CELL, f["y"] // CELL) for f in l["fotos"]}
        else:
            cfg = json.loads((RAIZ / "scripts/testes" / f"{l['kit']}.json").read_text(encoding="utf-8"))
            lots, cels = KNOX / "output" / cfg["mapName"] / "lots", None
            inst = ZOMBOID / "mods" / cfg["modId"] / "common/media/maps" / l["mapa"]
            if not inst.exists():
                print(f"AVISO: o mapa {l['kit']} não está instalado")
            elif any((inst / f.name).read_bytes() != f.read_bytes() for f in lots.glob("*.lotheader")
                     if (inst / f.name).exists()):
                print("AVISO: o mapa instalado é diferente do compilado: os interiores podem não bater")
        m = Mapa(lots, cels)
        for f in l["fotos"]:
            if not m.tem(f["x"], f["y"]):
                erros.append(f"{f['arq']}: fora do mapa")
            elif not m.pecas(f["x"], f["y"], f["z"]):
                erros.append(f"{f['arq']}: sem chão em {f['x']},{f['y']},{f['z']}")
            elif f["tipo"] == "dentro" and not m.comodo_em(f["x"], f["y"], f["z"]):
                erros.append(f"{f['arq']}: era para estar dentro de um cômodo")
    for f in MOD.rglob("*.lua"):
        if not f.read_bytes().isascii():
            erros.append(f"{f.name}: tem letra com acento")
    for e in erros:
        print("ERRO:", e)
    print("conferência:", "OK" if not erros else f"{len(erros)} erros")
    return 1 if erros else 0


# ---------------------------------------------------------------- instalar

def jogo_aberto() -> bool:
    r = subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True, text=True, errors="replace")
    if r.returncode != 0:
        raise SystemExit("não consegui ver se o jogo está aberto; não instalei nada")
    return "projectzomboid" in r.stdout.lower()


def _destino(zomboid: Path) -> Path:
    d = zomboid / "mods" / MOD_ID
    if d.exists() and f"id={MOD_ID}" not in (d / "42/mod.info").read_text(encoding="utf-8", errors="replace"):
        raise SystemExit(f"{d} existe e não é do robô; não mexi")
    return d


def _na_lista_de_mods(zomboid: Path, ligar: bool):
    """Liga ou desliga o robô na lista de mods do menu principal (mods/default.txt), com cópia antes."""
    f = zomboid / "mods" / "default.txt"
    if not f.exists():
        print("AVISO: não achei mods/default.txt; ligue o mod pelo menu Mods do jogo")
        return
    t = f.read_text(encoding="utf-8")
    novo = re.sub(rf"^[ \t]*mod = \\?{MOD_ID},[ \t]*\r?\n", "", t, flags=re.M)
    if ligar:
        novo, n = re.subn(r"(mods\s*\{\s*?\n)", rf"\g<1>    mod = {MOD_ID},\n", novo, count=1)
        if not n:
            print("AVISO: não entendi o mods/default.txt; ligue o mod pelo menu Mods do jogo")
            return
    if novo != t:
        shutil.copy2(f, zomboid / "mods" / "default.txt.antes_do_robo")
        f.write_text(novo, encoding="utf-8")
        print("lista de mods do menu:", "robô ligado" if ligar else "robô desligado")


def instalar(a) -> int:
    if jogo_aberto():
        print("NÃO INSTALADO: o Project Zomboid está aberto. Feche o jogo e rode de novo.")
        return 1
    if not MOD.exists():
        print("NÃO INSTALADO: gere o mod antes (montar).")
        return 1
    if conferir(a):
        return 1
    d = _destino(a.zomboid)
    if d.exists():
        shutil.rmtree(d)
    shutil.copytree(MOD, d)
    print("instalado em", d)
    if a.ativar:
        _na_lista_de_mods(a.zomboid, True)
    else:
        print("agora ligue 'RSB Robo de fotos (SO TESTE)' no menu Mods do jogo")
    return 0


def desinstalar(a) -> int:
    if jogo_aberto():
        print("NÃO DESINSTALADO: o Project Zomboid está aberto. Feche o jogo e rode de novo.")
        return 1
    d = _destino(a.zomboid)
    if d.exists():
        shutil.rmtree(d)
        print("tirado de", d)
    _na_lista_de_mods(a.zomboid, False)
    print("os mundos RSB_ROBO... em Saves/Sandbox podem ser apagados pelo menu do jogo")
    return 0


# ---------------------------------------------------------------- juntar

def ultima_rodada(zomboid: Path, lista: str | None):
    regs = sorted((zomboid / "mod_storage" / MOD_ID).glob("*.jsonl"), key=lambda f: f.stat().st_mtime)
    if lista:
        regs = [f for f in regs if f.stem == lista]
    if not regs:
        raise SystemExit(f"nenhuma rodada anotada em {zomboid / 'mod_storage' / MOD_ID}")
    linhas = []
    for s in regs[-1].read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            linhas.append(json.loads(s))
        except ValueError:
            print("AVISO: linha estragada na lista:", s[:80])
    ini = [i for i, l in enumerate(linhas) if l.get("evento") == "inicio"]
    if not ini:
        raise SystemExit(f"{regs[-1]} não tem início de rodada")
    return linhas[ini[-1]:]


def problemas_da_imagem(im, ant):
    """Defeitos que dá para medir: foto preta, lisa ou igual à anterior."""
    from PIL import ImageChops, ImageStat
    p = im.convert("L").resize((160, 90))
    st = ImageStat.Stat(p)
    out = []
    if st.mean[0] < 8:
        out.append("quase toda preta")
    elif st.stddev[0] < 4:
        out.append("lisa, sem desenho")
    if ant is not None and ImageStat.Stat(ImageChops.difference(p, ant)).mean[0] < 0.6:
        out.append("igual à foto anterior")
    return out, p


def juntar(a) -> int:
    from PIL import Image, ImageDraw, ImageFont
    linhas = ultima_rodada(a.zomboid, a.lista)
    inicio = linhas[0]
    completas = {l["id"]: l for m in (MOD, a.zomboid / "mods" / MOD_ID) if (m / "common").exists() for l in listas_do_mod(m)}
    lista = completas.get(inicio["lista"])
    if lista is None:
        print("AVISO: não achei a lista completa desta rodada; vai só o que o robô anotou")
    pedidas = {f["n"]: f for f in lista["fotos"]} if lista else {}
    quando = dt.datetime.fromtimestamp(inicio["ms"] / 1000)
    destino = (a.saida or RAIZ / "saida") / inicio["kit"] / "fotos" / quando.strftime("%Y-%m-%d_%H%M")
    destino.mkdir(parents=True, exist_ok=True)
    feitas = {l["n"]: l for l in linhas if l["evento"] == "foto"}
    puladas = {l["n"]: l["motivo"] for l in linhas if l["evento"] == "pulada"}
    # fotos da tecla F9 do Viewpoint (plano B): viewpoint-<milésimos>.png, casadas pelo horário
    f9 = []
    for f in (a.zomboid / "viewpoint-shots").glob("*.png"):
        m = re.search(r"(\d{13})", f.stem)
        if m:
            f9.append((int(m.group(1)), f))
    itens, originais, ant = [], [], None
    for n in sorted(set(pedidas) | set(feitas)):
        ped, fei = pedidas.get(n, {}), feitas.get(n)
        item = {"n": n, "lugar": ped.get("lugar") or fei["lugar"], "arquivo": None,
                **{k: ped.get(k, "") for k in ("tipo", "comodo", "planta", "grupo", "parte", "checklist", "esperado")},
                "pedido": {k: ped.get(k) for k in ("x", "y", "z", "zoom", "visao", "ang", "hora")}, "avisos": []}
        if fei is None:
            item["avisos"].append("sem foto: " + puladas.get(n, "a rodada parou antes"))
            itens.append(item)
            continue
        item["real"] = {k: fei.get(k) for k in ("real_x", "real_y", "real_z", "comodo_real", "zoom", "visao", "angulo", "hora",
                                                "fps", "zumbis_tirados", "erros_lua")}
        if fei.get("obs"):
            item["avisos"].append(fei["obs"].strip("; "))
        if ped and (abs(fei["real_x"] - ped["x"] - .5) > 1 or abs(fei["real_y"] - ped["y"] - .5) > 1
                    or abs(fei["real_z"] - ped["z"]) > .3):
            item["avisos"].append("o personagem não estava no lugar pedido")
        if ped and fei["visao"] != ped["visao"]:
            item["avisos"].append(f"visão {fei['visao']} em vez de {ped['visao']}")
        if fei.get("erros_lua"):
            item["avisos"].append(f"{fei['erros_lua']} erros de Lua até aqui")
        orig = a.zomboid / "Screenshots" / fei["arquivo"]
        extra = [f for ms, f in f9 if fei["inicio_ms"] <= ms <= fei["fim_ms"]]
        if orig.exists():
            im = Image.open(orig).convert("RGB")
            ruins, ant = problemas_da_imagem(im, ant)
            item["avisos"] += ruins
            item["arquivo"] = Path(fei["arquivo"]).stem + ".jpg"
            im.save(destino / item["arquivo"], quality=92)
            originais.append(orig)
        else:
            item["avisos"].append("o jogo não gravou a foto")
        if extra:
            item["arquivo_f9"] = Path(fei["arquivo"]).stem + "_f9.jpg"
            Image.open(extra[-1]).convert("RGB").save(destino / item["arquivo_f9"], quality=92)
        itens.append(item)
    fim = next((l for l in linhas if l["evento"] == "fim"), None)
    rodada = {"inicio": inicio, "fim": fim, "erros_lua": [l["texto"] for l in linhas if l["evento"] == "erro_lua"],
              "fotos": itens}
    (destino / "lista.json").write_text(json.dumps(rodada, ensure_ascii=False, indent=1), encoding="utf-8")
    _folhas(destino, itens, Image, ImageDraw, ImageFont)
    _pagina(destino, rodada)
    com = [i for i in itens if i["arquivo"]]
    print(f"{len(com)} de {len(itens)} fotos em {destino}")
    for i in itens:
        if i["avisos"]:
            print(f"  {i['n']:03d} {i['lugar']}: {'; '.join(i['avisos'])}")
    if fim is None:
        print("AVISO: a rodada não chegou ao fim (o jogo fechou no meio?)")
    print("abra:", destino / "pagina.html")
    if a.mover:
        for f in originais:
            f.unlink()
        print(f"{len(originais)} originais do robô apagados de Zomboid/Screenshots")
    return 0


def _folhas(destino, itens, Image, ImageDraw, ImageFont):
    com = [i for i in itens if i["arquivo"]]
    try:
        fonte = ImageFont.truetype("arial.ttf", 15)
    except OSError:
        fonte = ImageFont.load_default()
    W, H, COL = 480, 270, 4
    for k in range(0, len(com), 16):
        parte = com[k:k + 16]
        folha = Image.new("RGB", (COL * W, math.ceil(len(parte) / COL) * (H + 24)), (24, 26, 28))
        d = ImageDraw.Draw(folha)
        for j, i in enumerate(parte):
            x, y = j % COL * W, j // COL * (H + 24)
            im = Image.open(destino / i["arquivo"])
            im.thumbnail((W - 4, H))
            folha.paste(im, (x + 2, y + 24))
            d.text((x + 4, y + 3), f"{i['n']:03d} {i['lugar']} [{i['real']['visao']}]"[:62],
                   fill=(255, 190, 90) if i["avisos"] else (235, 235, 235), font=fonte)
        folha.save(destino / f"contato_{k // 16 + 1:02d}.jpg", quality=88)


def _pagina(destino, rodada):
    e, ini, fim = html.escape, rodada["inicio"], rodada["fim"]
    s = ["<!DOCTYPE html><html lang=pt-BR><meta charset=utf-8><meta name=viewport content='width=device-width'>"
         "<title>Fotos do robô</title><style>body{margin:0;font:16px/1.5 system-ui,sans-serif;background:#17191b;color:#e9e9e6}"
         "main{max-width:1500px;margin:auto;padding:20px}.g{display:grid;grid-template-columns:repeat(auto-fill,minmax(420px,1fr));gap:16px}"
         "figure{margin:0;background:#212427;border-radius:8px;overflow:hidden}img{width:100%;display:block}"
         "figcaption{padding:8px 12px;font-size:.9rem}small{color:#a3a8ad;display:block}.a{color:#f2c25b}</style><main>",
         f"<h1>Fotos do robô: {e(ini['kit'])}</h1><p>Jogo {e(str(ini['versao']))}, save {e(ini['save'])}, "
         f"{ini['largura']} × {ini['altura']}. " + (f"Terminou: {e(fim['motivo'])}, {fim['feitas']} fotos." if fim
                                                   else "<b class=a>A rodada não chegou ao fim.</b>") + "</p>"]
    if rodada["erros_lua"]:
        s.append("<h2>Erros de Lua</h2><ul>" + "".join(f"<li>{e(t)}</li>" for t in rodada["erros_lua"]) + "</ul>")
    s.append("<div class=g>")
    for i in rodada["fotos"]:
        s.append("<figure>")
        for arq in filter(None, (i["arquivo"], i.get("arquivo_f9"))):
            s.append(f"<a href='{e(arq)}'><img loading=lazy src='{e(arq)}' alt=''></a>")
        p, r = i["pedido"], i.get("real") or {}
        s.append(f"<figcaption><b>{i['n']:03d}</b> {e(i['lugar'])}<small>{p['x']}, {p['y']}, andar {p['z']}; visão "
                 f"{e(str(r.get('visao', p['visao'])))}; zoom {r.get('zoom', p['zoom'])}; FPS {r.get('fps', '?')}"
                 + (f"; parte {e(i['parte'])}: {e(i['esperado'])}" if i["parte"] else "") + "</small>"
                 + "".join(f"<div class=a>{e(t)}</div>" for t in i["avisos"]) + "</figcaption></figure>")
    s.append("</div></main></html>")
    (destino / "pagina.html").write_text("".join(s), encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("montar")
    m.add_argument("kit", help="nome em scripts/testes/<kit>.json, ex.: rio_piloto")
    m.add_argument("--grupo", default="^TESTE", help="grupos do teleporte.json (expressão regular; padrão: os TESTE)")
    m.add_argument("--interiores", type=int, default=1, help="prédios de cada família do kit (padrão 1; 0 = nenhum)")
    m.add_argument("--comodos", type=int, default=7, help="máximo de cômodos por prédio (padrão 7)")
    m.add_argument("--predio", action="append", metavar="X,Y", help="inclui o prédio que contém este tile (pode repetir)")
    m.add_argument("--viewpoint", action="store_true", help="tira também as fotos em 1ª pessoa do Viewpoint")
    m.add_argument("--comparar-base", action="store_true", help="2ª lista, com prédios do jogo base (outro save)")
    m.add_argument("--prova", action="store_true", help="lista curtinha para a 1ª rodada")
    m.add_argument("--sem-clique", action="store_true", help="abre o mundo de teste sozinho no menu, uma vez")
    sub.add_parser("conferir")
    for nome in ("instalar", "desinstalar", "juntar"):
        p = sub.add_parser(nome)
        p.add_argument("--zomboid", type=Path, default=ZOMBOID, help="pasta Zomboid do usuário")
        if nome == "instalar":
            p.add_argument("--ativar", action="store_true", help="liga o mod na lista do menu (mods/default.txt, com cópia)")
        if nome == "juntar":
            p.add_argument("--lista", help="id da lista (padrão: a última rodada)")
            p.add_argument("--saida", type=Path, help="outra pasta no lugar de saida/")
            p.add_argument("--mover", action="store_true", help="apaga os PNG do robô de Screenshots depois de copiar")
    a = ap.parse_args()
    return {"montar": montar, "conferir": conferir, "instalar": instalar, "desinstalar": desinstalar,
            "juntar": juntar}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
