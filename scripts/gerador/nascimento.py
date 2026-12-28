"""Pontos de nascimento por bairro e por profissão, no formato do jogo (só dados, sem Java).

Lê o mapa COMPILADO (output/<mapa>/lots), com as propriedades das peças do jogo e do Kit Brasil, e só aceita
quadrado de quarto ou sala com chão, sem móvel que bloqueia, dentro de moradia com cama, cozinha e banheiro, de
onde se chega andando (portas e escadas) até a rua. Casa dentro dos círculos de favela do kit fica de fora (D-53).

No mod (como o jogo faz com Riverside, Rosewood...):
- <pasta principal>/spawnpoints.lua: a cidade toda;
- uma pasta por região, "RSB Nascer - <região>", com map.info (`lots=<pasta principal>`) e spawnpoints.lua: cada
  uma vira uma linha na tela de escolha.
- spawnSelectImagePyramid.zip da pasta principal passa a começar em 0,0: a tela do jogo (MapSpawnSelect.lua) mede a
  figura de 0 até a largura, e com a origem do nosso mapa (69300, 65400) ela sairia vazia. Os zoomX/zoomY do
  map.info ficam contados a partir do canto do mapa pelo mesmo motivo.

    python -I -X utf8 nascimento.py <KnoxMap> <mapa> <pasta media/maps> <pasta principal> [--figura x.png] [--fundo sat.png]
    python -I -X utf8 nascimento.py <KnoxMap> <mapa> <pasta media/maps> <pasta principal> --so-conferir
"""
from __future__ import annotations

import argparse
import json
import math
import re
import shutil
import sys
import zipfile
from collections import deque
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent.parent
for _p in (RAIZ / "scripts", RAIZ / "scripts" / "gerador"):
    sys.path.insert(0, str(_p))

PREFIXO = "RSB Nascer - "
# região: (título na tela, bairros do OSM, descrição). A ordem da tela é a do jogo (alfabética pelo título).
REGIOES = {
    "Centro": ("Rio - Centro e Lapa", ["Centro", "Castelo", "Saara", "Lapa", "Bairro de Fátima", "Saúde", "Gamboa",
                                      "Santo Cristo", "Cidade Nova"],
               "Prédios altos, comércio e a Igreja da Candelária. Muita loja por perto."),
    "Santa Teresa": ("Rio - Santa Teresa e Catumbi", ["Santa Teresa", "Catumbi", "Estácio", "Rio Comprido", "Silvestre"],
                     "Casas simples nas ladeiras, entre o Centro e a mata."),
    "Flamengo": ("Rio - Flamengo, Catete e Glória", ["Flamengo", "Catete", "Glória"],
                 "Prédios de apartamento perto do Aterro e da praia, na Baía de Guanabara."),
    "Laranjeiras": ("Rio - Laranjeiras e Cosme Velho", ["Laranjeiras", "Cosme Velho"],
                    "Ruas de casas ao pé do Corcovado, com o Cristo Redentor lá em cima."),
    "Botafogo": ("Rio - Botafogo e Humaitá", ["Botafogo", "Humaitá"],
                 "Bairro de prédios e casas no meio do caminho entre o Centro e as praias."),
    "Urca": ("Rio - Urca", ["Urca"], "Bairro pequeno e isolado, ao lado do Pão de Açúcar."),
    "Copacabana": ("Rio - Copacabana e Leme", ["Copacabana", "Leme", "Bairro Peixoto"],
                   "Prédios altos colados uns nos outros, o calçadão e a praia."),
    "Ipanema": ("Rio - Ipanema e Arpoador", ["Ipanema", "Arpoador"], "Prédios e sobrados entre a praia e a Lagoa."),
    "Leblon": ("Rio - Leblon", ["Leblon"], "O fim da praia, ao lado do Morro Dois Irmãos. Casas e prédios ricos."),
    "Lagoa": ("Rio - Lagoa, Jardim Botânico e Gávea", ["Lagoa", "Jardim Botânico", "Gávea", "Horto"],
              "Casas boas em volta da Lagoa Rodrigo de Freitas, com a mata atrás."),
}
CIDADE = ("Rio de Janeiro - qualquer bairro", "Começa numa casa ou apartamento de qualquer bairro do Centro e da Zona Sul.")
MAX_REGIAO, MIN_REGIAO = 14, 3
SALAS = ("bedroom", "livingroom", "kidsbedroom")
# profissões do spawnpoints.lua do jogo; `unemployed` é obrigatória (o jogo cai nela quando falta uma)
POBRE, MEDIO, RICO = "baixa", "media", "alta"
PROFISSOES = {
    "unemployed": (POBRE, MEDIO, RICO), "chef": (MEDIO, RICO), "constructionworker": (POBRE,), "doctor": (MEDIO, RICO),
    "fireofficer": (POBRE, MEDIO), "nurse": (POBRE, MEDIO), "parkranger": (POBRE, MEDIO), "policeofficer": (POBRE, MEDIO),
    "repairman": (POBRE, MEDIO), "securityguard": (POBRE,), "burglar": (POBRE, MEDIO, RICO), "burgerflipper": (POBRE, MEDIO),
    "carpenter": (POBRE, MEDIO), "electrician": (POBRE, MEDIO), "engineer": (MEDIO, RICO), "farmer": (POBRE, MEDIO),
    "fisherman": (POBRE, MEDIO), "fitnessInstructor": (MEDIO, RICO), "lumberjack": (POBRE,), "mechanics": (POBRE, MEDIO),
    "metalworker": (POBRE,), "rancher": (POBRE, MEDIO), "smither": (POBRE, MEDIO), "tailor": (POBRE, MEDIO),
    "veteran": (POBRE, MEDIO, RICO),
}
# quem trabalha num lugar do mapa nasce de preferência nas casas mais perto dele (cômodos do compilado)
TRABALHO = {"policeofficer": ("policeoffice", "policestorage", "policegunstorage"), "fireofficer": ("firegarage", "firestorage"),
            "doctor": ("clinic", "medical", "hospitalroom"), "nurse": ("clinic", "medical", "hospitalroom")}
PERTO_TRABALHO = 200            # tiles


# ------------------------------------------------------------------ peças
def propriedades() -> dict[str, set]:
    import kit_tiles
    import knoxpaths
    P = {}
    for f in ("newtiledefinitions.tiles", "tiledefinitions_overlays.tiles", "tiledefinitions_erosion.tiles",
              "tiledefinitions_b42chunkcaching.tiles", "tiledefinitions_noiseworks.patch.tiles"):
        p = Path(knoxpaths.pz_media_dir()) / "tile_definitions" / f
        if not p.exists():
            continue
        for s in kit_tiles.ler_definicoes(p):
            for i, q in enumerate(s["pecas"]):
                P.setdefault(f"{s['nome']}_{i}", set()).update(a for a, _v in q)
    for _png, man in kit_tiles.folhas(RAIZ / "kits" / "tiles"):
        for i, q in enumerate(man["pecas"]):
            pr = (q or {}).get("props")
            P[f"{man['folha']}_{i}"] = {a for a, _v in (kit_tiles.PISO if pr is None else pr)}
    return P


ESCADA = {"stairsBN", "stairsMN", "stairsTN", "stairsBW", "stairsMW", "stairsTW"}
SOLIDO = {"solid", "solidtrans", "tree", "water"}
LADO = {"N": ({"WallN", "WallNW", "WallNTrans", "WallNWTrans", "WindowN", "windowN", "collideN", "HoppableN", "TallHoppableN"}, "doorN"),
        "W": ({"WallW", "WallNW", "WallWTrans", "WallNWTrans", "WindowW", "windowW", "collideW", "HoppableW", "TallHoppableW"}, "doorW")}


class Mapa:
    """O compilado inteiro em memória: por quadrado, se dá para pisar e por onde se passa."""

    def __init__(self, knox: Path, nome: str):
        from lots import CELL, CHUNK, CHUNKS, Celula
        from tools.building_stats import read_header
        self.P = propriedades()
        self.q = {}                                      # (x, y, z): (pisa, paredeN, paredeW, escada, tem_cama, móvel)
        self.sala = {}                                   # (x, y, z): nome do cômodo
        self.predio = {}                                 # (x, y, z): nº do prédio
        self.predios = []
        self.sem_prop = set()
        cache = {}
        lots = knox / "output" / nome / "lots"
        for cab in sorted(lots.glob("*.lotheader")):
            cx, cy = (int(v) for v in cab.stem.split("_"))
            ox, oy = cx * CELL, cy * CELL
            _n, _lo, _hi, comodos, predios = read_header(str(cab))
            for ids in predios:
                nb = len(self.predios)
                self.predios.append({comodos[i][0] for i in ids if 0 <= i < len(comodos)})
                for i in ids:
                    if 0 <= i < len(comodos):
                        s, z, rects = comodos[i]
                        for x, y, w, h in rects:
                            for a in range(x, x + w):
                                for b in range(y, y + h):
                                    self.sala[(ox + a, oy + b, z)] = s
                                    self.predio[(ox + a, oy + b, z)] = nb
            c = Celula(lots, cx, cy)
            lo = c.cab.lo
            for i in range(c.pac.n):
                ped = c.pac.pedaco(i)
                if ped is None:
                    continue
                bx, by = ox + (i // CHUNKS) * CHUNK, oy + (i % CHUNKS) * CHUNK
                for k, sq in enumerate(ped):
                    z = lo + k // 64
                    if sq is None or z < 0:
                        continue
                    nomes = tuple(c.cab.nomes[j] for j in sq[1])
                    r = cache.get(nomes)
                    if r is None:
                        r = cache[nomes] = self._ler(nomes)
                    self.q[(bx + (k % 64) // 8, by + k % 8, z)] = r
            c.pac.pedacos.clear()
        self._alcancar()

    def _ler(self, nomes):
        ps = set()
        cama = False
        for n in nomes:
            p = self.P.get(n)
            if p is None:
                self.sem_prop.add(n)
                continue
            ps |= p
            cama = cama or ("bed" in p and n.startswith(("furniture_bedding", "location_community_medical")))
        esc = next(iter(ps & ESCADA), None)
        pisa = bool(ps & {"solidfloor", "FloorMaterial"}) and not ps & SOLIDO and esc is None
        movel = bool(ps & {"BlocksPlacement", "bed", "IsTable"})
        n = bool(ps & LADO["N"][0]) and "doorN" not in ps and "DoorWallN" not in ps
        w = bool(ps & LADO["W"][0]) and "doorW" not in ps and "DoorWallW" not in ps
        return pisa, n, w, esc, cama, movel

    def passa(self, a, b) -> bool:
        """Dois quadrados vizinhos do mesmo andar, sem parede no meio."""
        (x, y, z), (u, v, _z) = a, b
        if v != y:
            s = self.q.get(a if v < y else b)
            return not (s and s[1])
        s = self.q.get(a if u < x else b)
        return not (s and s[2])

    def vizinhos(self, p):
        x, y, z = p
        eu = self.q[p]
        for d in ((x - 1, y, z), (x + 1, y, z), (x, y - 1, z), (x, y + 1, z)):
            s = self.q.get(d)
            if s and (s[0] or s[3]) and self.passa(p, d):
                # na escada só se anda no sentido dela
                if (eu[3] or s[3]) and ((eu[3] or s[3])[-1] == "N") != (d[0] == x):
                    continue
                if s[3] and not eu[3] and s[3][6] != "B":
                    continue                                   # entra-se pelo pé
                if eu[3] and not s[3] and eu[3][6] != "B":
                    continue
                yield d
        if eu[3] and eu[3][6] == "T":                           # sai no alto, um andar acima
            d = (x, y - 1, z + 1) if eu[3][-1] == "N" else (x - 1, y, z + 1)
            if d in self.q and self.q[d][0]:
                yield d

    def _alcancar(self):
        """Tudo onde se chega andando a partir da maior área livre da rua (térreo, fora de prédio)."""
        fora = [p for p, s in self.q.items() if p[2] == 0 and s[0] and p not in self.sala]
        visto, melhor = set(), set()
        for ini in fora:
            if ini in visto:
                continue
            grupo, fila = {ini}, deque([ini])
            while fila:
                p = fila.popleft()
                for d in self.vizinhos(p):
                    if d not in grupo:
                        grupo.add(d)
                        fila.append(d)
            visto |= grupo
            if len(grupo) > len(melhor):
                melhor = grupo
        self.rua = melhor

    def moradia(self, ini, passos=30) -> tuple[bool, set]:
        """Andando do ponto sem sair do prédio: há cama, cozinha e banheiro por perto?"""
        nb, dist, fila = self.predio.get(ini), {ini: 0}, deque([ini])
        salas, cama = set(), False
        while fila:
            p = fila.popleft()
            salas.add(self.sala.get(p, ""))
            x, y, z = p
            for d in ((x - 1, y, z), (x + 1, y, z), (x, y - 1, z), (x, y + 1, z)):
                s = self.q.get(d)
                cama = cama or bool(s and s[4] and self.passa(p, d))
            if dist[p] < passos:
                for d in self.vizinhos(p):
                    if d not in dist and self.predio.get(d) == nb:
                        dist[d] = dist[p] + 1
                        fila.append(d)
        return cama and "bathroom" in salas and "kitchen" in salas, salas

    def ponto_ok(self, p) -> str:
        """'' se o jogador pode nascer ali; senão o motivo."""
        s = self.q.get(p)
        if not s:
            return "sem chão"
        if self.sala.get(p) not in SALAS:
            return f"fora de quarto ou sala ({self.sala.get(p)})"
        if not s[0] or s[5]:
            return "quadrado ocupado"
        if p not in self.rua:
            return "não se chega à rua"
        if not self.moradia(p)[0]:
            return "moradia sem cama, cozinha ou banheiro por perto"
        return ""


# ------------------------------------------------------------------ escolha
def bairros(kit: dict) -> list:
    """[(nome, x, y)] de todos os bairros do OSM."""
    import grade
    out = []
    for e in json.loads((RAIZ / "dados/osm_rj/lugares.json").read_text(encoding="utf-8"))["elements"]:
        t = e.get("tags") or {}
        c = e if "lat" in e else e.get("center") or {}
        if t.get("place") in ("suburb", "quarter", "neighbourhood") and t.get("name") and "lat" in c:
            x, y = grade.latlon_para_tile_real(c["lat"], c["lon"])
            out.append((t["name"], x, y))
    return out


def escolher(m: Mapa, kit: dict) -> tuple[dict, dict]:
    """({região: [ponto]}, contagem). Ponto = dict com x, y, z, classe, bairro."""
    import nomes_mapa
    areas = nomes_mapa.area_do_mapa(m.knox, m.nome)
    bs = [b for b in bairros(kit) if areas[0] - 60 < b[1] < areas[2] + 60 and areas[1] - 60 < b[2] < areas[3] + 60]
    classe = {n: c for c, ns in (kit.get("classes") or {}).items() for n in ns}
    regiao = {b: r for r, (_t, ns, _d) in REGIOES.items() for b in ns}
    fav = [(*f["centro_tiles"], f["raio"]) for f in kit.get("favelas", [])]
    proib = nomes_mapa.nomes_de_favela(kit)
    cand = {}
    for p, s in m.sala.items():
        q = m.q.get(p)
        if s in SALAS and q and q[0] and not q[5] and p in m.rua:
            cand.setdefault((m.predio[p], p[2]), []).append(p)
    cont = {"predios_com_moradia": len({k[0] for k in cand}), "favela": 0, "sem_cama_cozinha_banheiro": 0}
    casas, ruins, fora = {}, set(), set()
    for (nb, z), ps in sorted(cand.items()):
        x, y = sum(p[0] for p in ps) / len(ps), sum(p[1] for p in ps) / len(ps)
        if any(math.hypot(x - a, y - b) <= r + 6 for a, b, r in fav):
            fora.add(nb)
            continue
        b = min(bs, key=lambda b: math.hypot(b[1] - x, b[2] - y))
        if b[0] not in regiao:                                  # o nome mais perto é comunidade: fica de fora
            if classe.get(b[0]) == POBRE or nomes_mapa.eh_favela(b[0], proib):
                fora.add(nb)
                continue
            b = min((c for c in bs if c[0] in regiao), key=lambda b: math.hypot(b[1] - x, b[2] - y))
        if casas.get(nb, {}).get("z", 99) < z:
            continue                                            # um ponto por prédio, no andar mais baixo
        # sala antes de quarto; no meio do cômodo (mais vizinhos livres)
        def nota(p):
            viz = sum(1 for a in (-1, 0, 1) for b in (-1, 0, 1) if (m.q.get((p[0] + a, p[1] + b, z)) or (0,))[0]
                      and m.sala.get((p[0] + a, p[1] + b, z)) == m.sala[p])
            return -viz, m.sala[p] != "livingroom", p
        for p in sorted(ps, key=nota)[:12]:
            if m.moradia(p)[0]:
                casas[nb] = {"x": p[0], "y": p[1], "z": z, "bairro": b[0], "regiao": regiao[b[0]],
                             "classe": classe.get(b[0], MEDIO)}
                break
        else:
            ruins.add(nb)
    cont["favela"], cont["sem_cama_cozinha_banheiro"] = len(fora), len(ruins - set(casas))
    cont["moradias_boas"] = len(casas)
    por = {r: [] for r in REGIOES}
    for c in casas.values():
        por[c["regiao"]].append(c)
    for r, cs in por.items():                                   # espalhados: o mais longe dos já escolhidos
        if len(cs) > MAX_REGIAO:
            mx, my = sum(c["x"] for c in cs) / len(cs), sum(c["y"] for c in cs) / len(cs)
            esc = [min(cs, key=lambda c: math.hypot(c["x"] - mx, c["y"] - my))]
            while len(esc) < MAX_REGIAO:
                esc.append(max((c for c in cs if c not in esc),
                               key=lambda c: min(math.hypot(c["x"] - e["x"], c["y"] - e["y"]) for e in esc)))
            por[r] = esc
        por[r].sort(key=lambda c: (c["y"], c["x"]))
    return {r: cs for r, cs in por.items() if len(cs) >= MIN_REGIAO}, cont


def por_profissao(m: Mapa, pontos: list) -> dict[str, list]:
    trab = {}
    for prof, salas in TRABALHO.items():
        trab[prof] = [p for p, s in m.sala.items() if s in salas and p[2] == 0]
    out = {}
    for prof, classes in PROFISSOES.items():
        ls = [c for c in pontos if c["classe"] in classes]
        if trab.get(prof):
            d = {id(c): min(math.hypot(c["x"] - a, c["y"] - b) for a, b, _z in trab[prof]) for c in pontos}
            perto = sorted((c for c in pontos if d[id(c)] <= PERTO_TRABALHO), key=lambda c: d[id(c)])[:5]
            ls = perto if len(perto) >= 3 else ls
        out[prof] = ls if len(ls) >= MIN_REGIAO else pontos
    return out


# ------------------------------------------------------------------ gravar
def texto_lua(prof: dict[str, list]) -> str:
    l = ["function SpawnPoints()", "\treturn {"]
    for p in sorted(prof):
        l.append(f"\t\t{p} = {{")
        l += [f"\t\t\t{{ posX = {c['x']}, posY = {c['y']}, posZ = {c['z']} }}," for c in prof[p]]
        l.append("\t\t},")
    return "\n".join(l + ["\t}", "end", ""])


def _zoom(x0, y0, x1, y1) -> float:
    """Zoom em que o retângulo (com folga) cabe na altura da janela do mapa."""
    e = max(x1 - x0, y1 - y0, 220) * 1.25
    return round(min(16.5, math.log2(40075016.7 / e)) * 2) / 2


def _desc(titulo, texto) -> str:
    return f"<CENTRE> <SIZE:medium> {titulo.replace('Rio - ', '').upper()} <LINE> <LINE><LEFT> <SIZE:small> {texto}"


def _figura_na_origem(zp: Path) -> bool:
    """Regrava o zip da figura da tela de escolha com `bounds` começando em 0,0."""
    with zipfile.ZipFile(zp) as z:
        itens = [(i.filename, z.read(i)) for i in z.infolist()]
    txt = dict(itens)["pyramid.txt"].decode()
    x0, y0, x1, y1 = (int(v) for v in re.search(r"bounds=(\d+) (\d+) (\d+) (\d+)", txt).groups())
    if (x0, y0) == (0, 0):
        return False
    novo = re.sub(r"bounds=.*", f"bounds=0 0 {x1 - x0} {y1 - y0}", txt)
    tmp = zp.with_suffix(".tmp")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_STORED) as z:
        for n, d in itens:
            z.writestr(n, novo if n == "pyramid.txt" else d)
    tmp.replace(zp)
    return True


def _map_info(p: Path, muda: dict) -> None:
    linhas = p.read_text(encoding="utf-8").splitlines() if p.exists() else []
    linhas = [l for l in linhas if l.split("=", 1)[0].strip() not in muda and l.strip()]
    p.write_text("\n".join([f"{k}={v}" for k, v in muda.items()] + linhas) + "\n", encoding="utf-8", newline="\n")


def gravar(knox, nome: str, maps, principal: str) -> dict:
    """`maps` = media/maps do mod; `principal` = nome da pasta com os .lotheader."""
    import nomes_mapa
    knox, maps = Path(knox), Path(maps)
    sys.path.insert(0, str(knox))
    kit = nomes_mapa.achar_kit(nome)
    m = Mapa(knox, nome)
    m.knox, m.nome = knox, nome
    regs, cont = escolher(m, kit)
    if not regs:
        raise SystemExit("nascimento: nenhuma região com pontos; os pontos do KnoxMap ficam como estavam")
    x0, y0, x1, y1 = nomes_mapa.area_do_mapa(knox, nome)
    for velha in maps.glob(PREFIXO + "*"):                      # só as pastas que este script cria
        if velha.is_dir() and not list(velha.glob("*.lotheader")):
            shutil.rmtree(velha)
    todos = [c for cs in regs.values() for c in cs]
    pr = maps / principal
    pr.mkdir(parents=True, exist_ok=True)
    (pr / "spawnpoints.lua").write_text(texto_lua(por_profissao(m, todos)), encoding="utf-8", newline="\n")
    _map_info(pr / "map.info", {"title": CIDADE[0], "zoomX": (x1 - x0) // 2, "zoomY": (y1 - y0) // 2,
                                "zoomS": _zoom(x0, y0, x1, y1)})
    fig = pr / "spawnSelectImagePyramid.zip"
    if fig.exists():
        _figura_na_origem(fig)
    for r, cs in regs.items():
        t, _b, d = REGIOES[r]
        p = maps / (PREFIXO + r)
        p.mkdir()
        (p / "spawnpoints.lua").write_text(texto_lua(por_profissao(m, cs)), encoding="utf-8", newline="\n")
        a, b = [c["x"] for c in cs], [c["y"] for c in cs]
        _map_info(p / "map.info", {
            "title": t, "lots": principal, "fixed2x": "true", "description": _desc(t, d),
            "zoomX": (min(a) + max(a)) // 2 - x0, "zoomY": (min(b) + max(b)) // 2 - y0,
            "zoomS": _zoom(min(a), min(b), max(a), max(b))})
    return {**cont, "regioes": {r: len(cs) for r, cs in regs.items()}, "pontos": len(todos),
            "acima_do_terreo": sum(c["z"] > 0 for c in todos), "classes": {k: sum(c["classe"] == k for c in todos)
                                                                          for k in (POBRE, MEDIO, RICO)},
            "regioes_sem_ponto": [r for r in REGIOES if r not in regs], "pecas_sem_propriedade": len(m.sem_prop)}


def ler_pontos(lua: Path) -> dict[str, list]:
    out = {}
    for prof, corpo in re.findall(r"^\t\t(\w+) = \{\n(.*?)^\t\t\},", lua.read_text(encoding="utf-8"), re.S | re.M):
        out[prof] = [tuple(int(v) for v in t) for t in
                     re.findall(r"posX = (\d+), posY = (\d+), posZ = (\d+)", corpo)]
    return out


def conferir(knox, nome: str, maps, principal: str) -> list[str]:
    """Regra `nascimento` do conferidor: lista de erros (vazia = aprovado)."""
    import nomes_mapa
    knox, maps = Path(knox), Path(maps)
    sys.path.insert(0, str(knox))
    kit = nomes_mapa.achar_kit(nome)
    proib = nomes_mapa.nomes_de_favela(kit)
    fav = [(*f["centro_tiles"], f["raio"]) for f in kit.get("favelas", [])]
    m = Mapa(knox, nome)
    x0, y0, x1, y1 = nomes_mapa.area_do_mapa(knox, nome)
    erros, vistos = [], {}
    pastas = [maps / principal] + sorted(p for p in maps.glob(PREFIXO + "*") if p.is_dir())
    if len(pastas) < 2:
        erros.append("nenhuma região de nascimento")
    for p in pastas:
        info = dict(l.split("=", 1) for l in (p / "map.info").read_text(encoding="utf-8").splitlines() if "=" in l)
        if p.name != principal and info.get("lots") != principal:
            erros.append(f"{p.name}: lots= não aponta para a pasta principal")
        if not 0 < float(info.get("zoomX", 0)) < x1 - x0 or not 0 < float(info.get("zoomY", 0)) < y1 - y0:
            erros.append(f"{p.name}: zoomX/zoomY fora da figura da tela de escolha")
        if nomes_mapa.eh_favela(p.name.replace(PREFIXO, ""), proib) or any(
                re.search(rf"\b{re.escape(f)}\b", nomes_mapa._norm(info.get("title", ""))) for f in proib):
            erros.append(f"{p.name}: nome de favela (D-53)")
        prof = ler_pontos(p / "spawnpoints.lua")
        if set(prof) != set(PROFISSOES):
            erros.append(f"{p.name}: profissões faltando ou a mais: {sorted(set(prof) ^ set(PROFISSOES))}")
        for k, ps in prof.items():
            if len(ps) < MIN_REGIAO:
                erros.append(f"{p.name}: {k} com só {len(ps)} pontos")
            for q in ps:
                if q not in vistos:
                    vistos[q] = m.ponto_ok(q) or ("dentro de favela" if any(
                        math.hypot(q[0] - a, q[1] - b) <= r for a, b, r in fav) else "")
                if vistos[q]:
                    erros.append(f"{p.name}: {k} em {q}: {vistos[q]}")
    z = maps / principal / "spawnSelectImagePyramid.zip"
    if z.exists() and b"bounds=0 0 " not in zipfile.ZipFile(z).read("pyramid.txt"):
        erros.append("figura da tela de escolha não começa em 0,0 (sairia vazia)")
    return sorted(set(erros))


def figura(knox, nome: str, maps, png, fundo) -> None:
    from PIL import Image, ImageDraw, ImageFont
    import nomes_mapa
    x0, y0, _a, _b = nomes_mapa.area_do_mapa(Path(knox), nome)
    im = Image.open(fundo).convert("RGB")
    im = im.resize((im.width * 2, im.height * 2), Image.LANCZOS)
    d = ImageDraw.Draw(im)
    f = ImageFont.truetype("arialbd.ttf", 22)
    cores = ["#ff4040", "#ffd000", "#40e0ff", "#ff80ff", "#80ff60", "#ffffff", "#ff9020", "#9090ff", "#00ffb0", "#ffb0b0"]
    for i, p in enumerate(sorted(q for q in Path(maps).glob(PREFIXO + "*") if q.is_dir())):
        ps = ler_pontos(p / "spawnpoints.lua")["unemployed"]
        c = cores[i % len(cores)]
        for x, y, z in ps:
            u, v = (x - x0) * 2, (y - y0) * 2
            d.ellipse((u - 7, v - 7, u + 7, v + 7), fill=c, outline="black", width=2)
            if z:
                d.text((u + 8, v - 12), str(z), fill=c, font=f, stroke_width=2, stroke_fill="black")
        mx, my = min(q[0] for q in ps), min(q[1] for q in ps)
        d.text(((mx - x0) * 2, (my - y0) * 2 - 32), f"{p.name.replace(PREFIXO, '')} ({len(ps)})", fill=c, font=f,
               stroke_width=3, stroke_fill="black")
    im.save(png)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("knox"); ap.add_argument("mapa"); ap.add_argument("maps"); ap.add_argument("principal")
    ap.add_argument("--figura"); ap.add_argument("--fundo"); ap.add_argument("--so-conferir", action="store_true")
    a = ap.parse_args()
    knox = Path(a.knox).resolve()
    sys.path.insert(0, str(knox))
    if not a.so_conferir:
        print(json.dumps(gravar(knox, a.mapa, a.maps, a.principal), ensure_ascii=False, indent=1))
    if a.figura:
        figura(knox, a.mapa, a.maps, a.figura, a.fundo)
    erros = conferir(knox, a.mapa, a.maps, a.principal)
    print("conferência:", "APROVADO" if not erros else "REPROVADO\n  " + "\n  ".join(erros))
    return bool(erros)


if __name__ == "__main__":
    raise SystemExit(main())
