"""Mobiliário urbano e de praia no mapa compilado (PLANO, seção 6.1; peças do kit_rua.py).

Escolhe, de forma rala, onde pôr:
- ponto de ônibus: só nas ruas largas, na beira da calçada, de frente para a pista;
- banca de jornal: calçada larga, costas para a pista, frente para quem passa;
- orelhão e papeleira: 1 quadrado na beira da calçada, de frente para a calçada;
- mesa e cadeiras de plástico: na calçada em frente a bar, café e restaurante (mesa do Kit Brasil, cadeiras do jogo);
- guarda-sol com a cadeira de praia do jogo virada para o mar, e quiosque na beira da areia.

O que nunca acontece (conferido de novo por `conferir`): peça em cima de asfalto, rampa, prédio ou de
outra peça; peça a menos de DIST_PORTA quadrados de porta ou portão; calçada cortada (depois de pôr,
todo quadrado de passagem em volta continua ligado aos outros); peça perto de esquina ou de entrada de
carro (só entra em meio-fio reto, com folga nas pontas); peça em vaga de carro; guarda-sol em quadra de vôlei ou em zona de
história de praia. Nas avenidas diagonais (meio-fio em degraus) não entra nada na calçada.

O sorteio sai da posição no mundo (mesma escolha a cada geração, U26), não de uma ordem.

Chamado pelo `knoxmap_pipeline.py` depois do calçadão, dos marcos e das saídas de estacionamento:
    mobiliario_rua.aplicar(<pasta lots>, cfg)
Rodar de novo no mesmo mapa não põe nada em dobro (tira antes o que é dele, menos a mobília do jogo,
que é reconhecida pela lista gravada em <pasta lots>/../rsb_mobiliario_rua.json).
"""
from __future__ import annotations

import json
import math
import struct
import sys
import xml.etree.ElementTree as ET
import zlib
from collections import Counter, deque
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import zonas_historias as zh  # noqa: E402
from calcadao import e_asfalto  # noqa: E402
from marcos import Mapa  # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]
FOLHAS = ("rsb_rua_01", "rsb_rua_praia_01")
PASSO = {"S": (0, 1), "L": (1, 0), "N": (0, -1), "O": (-1, 0)}
OPOSTO = {"S": "N", "N": "S", "L": "O", "O": "L"}
DIST_PORTA = 4
PADRAO = {"ponto_onibus": 75, "banca_jornal": 85, "orelhao": 60, "papeleira": 38,      # distância mínima entre iguais
          "quiosque": 55, "guarda_sol": 8, "mesas_por_bar": 2, "entre_mesas": 5, "largura_onibus": 8}
CHAO_SOLTO = ("street_curbs", "blends_natural", "blends_grassoverlays", "blends_street", "rsb_calcadao", "d_trash", "trash_")
PORTAS = ("fixtures_doors_01", "fixtures_doors_02", "fixtures_doors_fences", "rsb_portoes", "walls_garage")
BARES = ("bar", "cafe", "restaurant", "diner", "pizza", "botequim", "lanchonete", "bakery", "pub")
CADEIRA = {"S": "furniture_seating_outdoor_01_17", "L": "furniture_seating_outdoor_01_16",
           "N": "furniture_seating_outdoor_01_18", "O": "furniture_seating_outdoor_01_19"}
MESA = "rsb_botequim_01_23"                 # mesa de plástico branca do Kit Brasil (kit_botequim.py)
# cadeira de praia do jogo (2 quadrados), virada para cada lado: {deslocamento: peça}
PRAIA = {"S": {(0, 0): 25, (0, 1): 24}, "L": {(0, 0): 26, (1, 0): 27}, "N": {(0, 0): 29, (0, 1): 28},
         "O": {(0, 0): 30, (1, 0): 31}}


def sorte(x: int, y: int, sal: str = "") -> float:
    return zlib.crc32(f"{x},{y},{sal}".encode()) / 2 ** 32


def conjuntos(tiles: Path) -> dict:
    out = {}
    for f in FOLHAS:
        for c in json.loads((tiles / f"{f}.json").read_text(encoding="utf-8"))["conjuntos"]:
            out[(c["nome"], c["lado"])] = {tuple(int(v) for v in q.split(",")): f"{f}_{n}" for q, n in c["pecas"].items()}
    return out


def ler_comodos(cab: Path, ox: int, oy: int) -> list[tuple[str, list]]:
    """[(nome, [(x, y, w, h) no mundo])] dos cômodos do térreo."""
    d = cab.read_bytes()
    pos = 8 if d[:4] == b"LOTH" else 4
    (n,) = struct.unpack_from("<i", d, pos); pos += 4
    for _ in range(n):
        pos = d.index(b"\n", pos) + 1
    pos += 16
    (nr,) = struct.unpack_from("<i", d, pos); pos += 4
    out = []
    for _ in range(nr):
        fim = d.index(b"\n", pos)
        nome = d[pos:fim].decode("latin-1"); pos = fim + 1
        nivel, k = struct.unpack_from("<2i", d, pos); pos += 8
        ret = [struct.unpack_from("<4i", d, pos + 16 * i) for i in range(k)]; pos += 16 * k
        (no,) = struct.unpack_from("<i", d, pos); pos += 4 + 12 * no
        if nivel == 0:
            out.append((nome.lower(), [(ox + x, oy + y, w, h) for x, y, w, h in ret]))
    return out


def vagas(lots: Path, chao: dict, cfg: dict) -> list[tuple[int, int, int, int]]:
    """Vagas de carro: as de rua (mesma conta do zonas_historias.py, que roda depois; a vaga de 3 pode avançar
    um quadrado sobre a calçada) e as dos estacionamentos do KnoxMap (no .pzw ao lado da pasta lots)."""
    zcfg = {**zh.PADRAO, **(cfg.get("zonasHistorias") or {})}
    rua = {k for k, p in chao.items() if zh.e_rua(p)}
    out = zh.vagas_de_rua(rua, zcfg) if zcfg.get("vagasRua") else []
    ox, oy = cfg.get("cell", (0, 0))
    for pzw in lots.parent.glob("*.pzw"):
        for cel in ET.parse(pzw).getroot().iter("cell"):
            x0, y0 = (int(cel.get("x")) + ox) * 300, (int(cel.get("y")) + oy) * 300
            out += [(x0 + int(o.get("x")), y0 + int(o.get("y")), int(o.get("width")), int(o.get("height")))
                    for o in cel.iter("object") if o.get("type") == "ParkingStall"]
    return out


class Cidade:
    def __init__(self, lots: Path, cfg: dict):
        self.chao, _o, _c = zh.ler_mapa(lots)
        self.comodos = []
        for cab in sorted(lots.glob("*.lotheader")):
            cx, cy = (int(v) for v in cab.stem.split("_"))
            self.comodos += ler_comodos(cab, cx * zh.CELL, cy * zh.CELL)
        self.dentro = {(x + i, y + j) for _n, rs in self.comodos for x, y, w, h in rs for i in range(w) for j in range(h)}
        self.asfalto, self.calcada, self.areia, self.grama, self.agua, self.portas = set(), set(), set(), set(), set(), set()
        self.reservado: set = set()              # rampas, quadras, zonas de história
        self.vazio = set()                       # só chão (sem poste, muro, planta, móvel)
        for k, p in self.chao.items():
            if not p:
                continue
            f, i = p[0].rsplit("_", 1)
            if e_asfalto(p):
                self.asfalto.add(k)
            elif f in ("blends_street_01", "rsb_calcadao_01"):
                self.calcada.add(k)
            elif f == "blends_natural_01" and int(i) < 8:
                self.areia.add(k)
            elif f == "blends_natural_02":
                self.agua.add(k)
            elif f.startswith("blends_natural"):
                self.grama.add(k)
            if k not in self.dentro and all(n.startswith(CHAO_SOLTO) for n in p):
                self.vazio.add(k)
            if any(n.startswith(PORTAS) for n in p):
                self.portas.add(k)
        self.postas: dict = {}                   # quadrado -> nome da peça posta
        ox, oy = (int(v) * 300 for v in cfg.get("cell", (0, 0)))
        for q in cfg.get("quadrasPraia") or []:
            self._reservar(ox + q["rx0"], oy + q["ry0"], ox + q["rx1"], oy + q["ry1"], 2)
        for z in (cfg.get("zonasHistorias") or {}).get("areasFixas") or []:
            self._reservar(z[1], z[2], z[1] + z[3], z[2] + z[4], 0)
        for s in cfg.get("saidasEstacionamento") or []:
            self._reservar(s["x0"], s["y0"], s["x0"] + 20, s["y0"] + 20, 18)
        for x, y, w, h in vagas(lots, self.chao, cfg):
            self._reservar(x, y, x + w - 1, y + h - 1, 0)
        for m in cfg.get("marcos") or []:
            cx, cy = m["centro_tiles"]
            r = int(m.get("meio_lado", 7)) + 6
            self._reservar(cx - r, cy - r, cx + r, cy + r, 0)

    def _reservar(self, x0, y0, x1, y1, folga):
        self.reservado |= {(x, y) for x in range(x0 - folga, x1 + folga + 1) for y in range(y0 - folga, y1 + folga + 1)}

    def livre(self, k) -> bool:
        return k in self.vazio and k not in self.postas and k not in self.reservado

    def passa(self, k) -> bool:
        """Dá para andar: chão sem nada em cima (calçada, areia ou grama)."""
        return k in self.vazio and k not in self.postas and k not in self.agua

    def longe_de_porta(self, ks, d=DIST_PORTA) -> bool:
        return not any((x + i, y + j) in self.portas for x, y in ks for i in range(-d, d + 1) for j in range(-d, d + 1))

    def nao_corta(self, ks, r=3) -> bool:
        """Com a peça posta, os quadrados de calçada em volta continuam ligados entre si (sem ir pela pista)."""
        ks = set(ks)
        x0, x1 = min(x for x, _ in ks) - r, max(x for x, _ in ks) + r
        y0, y1 = min(y for _, y in ks) - r, max(y for _, y in ks) + r
        area = {(x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1) if self.passa((x, y))}

        def grupos(a):
            a, n, dono = set(a), 0, {}
            while a:
                fila = deque([a.pop()]); n += 1
                while fila:
                    q = fila.popleft(); dono[q] = n
                    for dx, dy in PASSO.values():
                        v = (q[0] + dx, q[1] + dy)
                        if v in a:
                            a.discard(v); fila.append(v)
            return dono
        antes, depois = grupos(area), grupos(area - ks)
        junto = {}
        for q, g in depois.items():
            if junto.setdefault(antes[q], g) != g:
                return False
        return True

    def por(self, pecas: dict, nome: str) -> None:
        for k, n in pecas.items():
            self.postas.setdefault(k, []).append((n, nome))


def meios_fios(c: Cidade) -> list:
    """Quadrados de calçada na beira da pista, em trecho reto: (x, y, lado da pista, folga até a ponta
    do trecho para cada lado, largura livre da calçada para dentro, largura da pista)."""
    out = []
    for lado, (dx, dy) in PASSO.items():
        tx, ty = abs(dy), abs(dx)
        beira = {k for k in c.calcada if (k[0] + dx, k[1] + dy) in c.asfalto}
        for k in beira:
            a = 0
            while a < 8 and (k[0] - tx * (a + 1), k[1] - ty * (a + 1)) in beira:
                a += 1
            b = 0
            while b < 8 and (k[0] + tx * (b + 1), k[1] + ty * (b + 1)) in beira:
                b += 1
            if a < 3 or b < 3:
                continue
            larg = 0
            while larg < 7 and c.passa((k[0] - dx * larg, k[1] - dy * larg)):
                larg += 1
            pista = 1
            while pista < 20 and (k[0] + dx * (pista + 1), k[1] + dy * (pista + 1)) in c.asfalto:
                pista += 1
            out.append((k[0], k[1], lado, a, b, larg, pista))
    return out


def _longe(p, outros, d) -> bool:
    return all((p[0] - x) ** 2 + (p[1] - y) ** 2 >= d * d for x, y in outros)


def _cabe(c: Cidade, pecas, chao) -> bool:
    return all(c.livre(k) and k in chao for k in pecas) and c.longe_de_porta(pecas) and c.nao_corta(pecas)


def _caixa(conj: dict) -> tuple[int, int]:
    return max(i for i, _ in conj) + 1, max(j for _, j in conj) + 1


def na_calcada(c: Cidade, cj: dict, d: dict) -> Counter:
    n = Counter()
    beira = sorted(meios_fios(c), key=lambda b: sorte(b[0], b[1], "beira"))
    feitos: dict = {"ponto_onibus": [], "banca_jornal": [], "orelhao": [], "papeleira": []}
    solo = c.calcada

    def tenta(nome, conj, x, y, lado, fundo, frente_livre):
        """Conjunto centrado em (x, y) ao longo do meio-fio, a `fundo` quadrados da pista."""
        dx, dy = PASSO[lado]
        w, h = _caixa(conj)
        # canto noroeste: encosta o lado da pista na fileira `fundo`
        if lado == "S":
            x0, y0 = x - w // 2, y - fundo - (h - 1)
        elif lado == "N":
            x0, y0 = x - w // 2, y + fundo
        elif lado == "L":
            x0, y0 = x - fundo - (w - 1), y - h // 2
        else:
            x0, y0 = x + fundo, y - h // 2
        pecas = {(x0 + i, y0 + j): p for (i, j), p in conj.items()}
        if frente_livre and not all(c.passa(k) for k in frente_livre(x0, y0, w, h)):
            return False
        if not _cabe(c, pecas, solo):
            return False
        c.por(pecas, nome)
        return True

    for x, y, lado, a, b, larg, pista in beira:                      # pontos de ônibus
        if min(a, b) < 6 or pista < d["largura_onibus"] or not _longe((x, y), feitos["ponto_onibus"], d["ponto_onibus"]):
            continue
        conj = cj[("ponto_onibus", lado)]
        prof = _caixa(conj)[1 if lado in "SN" else 0]
        if larg >= prof + 1 and tenta("ponto_onibus", conj, x, y, lado, 0, None):
            feitos["ponto_onibus"].append((x, y)); n["ponto_onibus"] += 1
    for x, y, lado, a, b, larg, pista in beira:                      # bancas: costas para a pista
        if min(a, b) < 5 or larg < 4 or not _longe((x, y), feitos["banca_jornal"], d["banca_jornal"]) \
                or not _longe((x, y), feitos["ponto_onibus"], 10):
            continue
        fr = OPOSTO[lado]
        fx, fy = PASSO[fr]

        def frente(x0, y0, w, h):
            if fx:
                xf = x0 + w if fx > 0 else x0 - 1
                return [(xf, y0 + j) for j in range(h)]
            yf = y0 + h if fy > 0 else y0 - 1
            return [(x0 + i, yf) for i in range(w)]
        if tenta("banca_jornal", cj[("banca_jornal", fr)], x, y, lado, 0, frente):
            feitos["banca_jornal"].append((x, y)); n["banca_jornal"] += 1
    for nome in ("orelhao", "papeleira"):
        for x, y, lado, a, b, larg, pista in beira:
            if larg < 2 or not _longe((x, y), feitos[nome], d[nome]) or \
                    any(not _longe((x, y), feitos[o], 4) for o in feitos if o != nome):
                continue
            cor = ("_azul" if sorte(x // 150, y // 150, "tel") < 0.7 else "_laranja") if nome == "orelhao" else ""
            fr = OPOSTO[lado]
            dentro = lambda x0, y0, w, h, f=PASSO[fr]: [(x0 + f[0], y0 + f[1])]
            if tenta(nome, cj[(nome + cor, fr)], x, y, lado, 0, dentro):
                feitos[nome].append((x, y)); n[nome] += 1
    return n


def nos_bares(c: Cidade, d: dict) -> Counter:
    """Mesa de plástico com duas cadeiras na calçada entre o bar e a rua: nunca nos fundos nem ao lado de lixeira."""
    n = Counter()
    postos: list = []
    for nome, rets in c.comodos:
        if not any(b in nome for b in BARES) or any(r in nome for r in ("kitchen", "storage", "bath", "barn", "barber")):
            continue
        sala = {(x + i, y + j) for x, y, w, h in rets for i in range(w) for j in range(h)}
        perto = {(x + i, y + j) for x, y, w, h in rets for i in range(-6, w + 6) for j in range(-6, h + 6)} & c.calcada
        neste = 0
        for x, y in sorted(perto, key=lambda k: sorte(*k, "bar")):
            if neste >= d["mesas_por_bar"]:
                break
            if not _longe((x, y), postos, d["entre_mesas"]) or not _frente_do_bar(c, sala, x, y):
                continue
            if any("trashcontainers" in p for i in range(-3, 4) for j in range(-3, 4) for p in c.chao.get((x + i, y + j), [])):
                continue
            deitado = sorte(x, y, "lado") < 0.5
            for eixo in ((True, False) if deitado else (False, True)):
                pecas = {(x - 1, y): CADEIRA["L"], (x, y): MESA, (x + 1, y): CADEIRA["O"]} if eixo else \
                    {(x, y - 1): CADEIRA["S"], (x, y): MESA, (x, y + 1): CADEIRA["N"]}
                volta = [(k[0] + i, k[1] + j) for k in pecas for i, j in PASSO.values()]
                if any(v in c.asfalto for v in volta) or not _cabe(c, pecas, c.calcada):
                    continue
                c.por(pecas, "mesa_de_bar"); postos.append((x, y)); n["mesa_de_bar"] += 1; neste += 1
                break
    return n


def _frente_do_bar(c: Cidade, sala: set, x: int, y: int) -> bool:
    """De um lado da mesa está o salão do bar, do lado oposto a rua, sem outro cômodo no meio."""
    for dx, dy in PASSO.values():
        bar = next((k for k in range(1, 7) if (x + dx * k, y + dy * k) in c.dentro), None)
        rua = next((k for k in range(1, 11) if (x - dx * k, y - dy * k) in c.asfalto), None)
        if bar and (x + dx * bar, y + dy * bar) in sala and rua and \
                not any((x - dx * k, y - dy * k) in c.dentro for k in range(1, rua)):
            return True
    return False


def _mar(c: Cidade, x, y, ate=30):
    """Lado do mar mais perto e a distância."""
    melhor = None
    for lado, (dx, dy) in PASSO.items():
        for k in range(1, ate + 1):
            q = (x + dx * k, y + dy * k)
            if q in c.agua:
                if melhor is None or k < melhor[1]:
                    melhor = (lado, k)
                break
            if q not in c.areia:
                break
    return melhor


def na_praia(c: Cidade, cj: dict, d: dict) -> Counter:
    n = Counter()
    solo = c.areia
    quiosques, sois = [], []
    ordem = sorted((k for k in solo if c.livre(k)), key=lambda k: sorte(*k, "areia"))
    quios = cj[("quiosque_sape", "S")]
    for x, y in ordem:                               # quiosque: na areia, a 1 ou 2 quadrados da calçada
        if not _longe((x, y), quiosques, d["quiosque"]):
            continue
        pecas = {(x + i, y + j): p for (i, j), p in quios.items()}
        volta = {(x + i, y + j) for i in range(-1, 4) for j in range(-1, 4)}
        perto = {(x + i, y + j) for i in range(-3, 6) for j in range(-3, 6)}
        if not all(c.passa(v) for v in volta) or not (perto & c.calcada) or perto & c.agua or not _cabe(c, pecas, solo):
            continue
        c.por(pecas, "quiosque"); quiosques.append((x, y)); n["quiosque"] += 1
    for x, y in ordem:
        # agrupados: uns trechos da praia cheios, outros quase vazios
        cheio = sorte(x // 24, y // 24, "trecho")
        if not _longe((x, y), sois, d["guarda_sol"] * (1.0 if cheio > 0.35 else 1.8)) or not _longe((x, y), quiosques, 6):
            continue
        volta = {(x + i, y + j) for i in range(-2, 5) for j in range(-2, 5)}
        if not all(v in solo and c.livre(v) for v in volta):
            continue
        mar = _mar(c, x, y)
        if mar is None or mar[1] < 5:
            continue
        cor = CORES_GS[int(sorte(x, y, "cor") * len(CORES_GS))]
        lado = mar[0]
        c0 = (1, 0) if lado in "SN" else (0, 1)          # do lado da haste, debaixo do pano
        cad = {(x + c0[0] + i, y + c0[1] + j): f"furniture_seating_outdoor_01_{p}" for (i, j), p in PRAIA[lado].items()}
        c.por(cad, "cadeira_praia")                       # antes do pano (o pano desenha por cima)
        if sorte(x, y, "plastico") < 0.4:
            c.por({((x + 3, y) if lado in "SN" else (x, y + 3)): CADEIRA[lado]}, "cadeira_plastico")
        c.por({(x + i, y + j): p for (i, j), p in cj[(f"guarda_sol_{cor}", "S")].items()}, "guarda_sol")
        sois.append((x, y)); n["guarda_sol"] += 1
    return n


CORES_GS = ("azul", "vermelho", "verde", "laranja")


def _registro(lots: Path) -> Path:
    return lots.parent / "rsb_mobiliario_rua.json"


def limpar(lots: Path) -> int:
    """Tira o que uma rodada anterior pôs neste mesmo mapa compilado."""
    reg = _registro(lots)
    if not reg.exists():
        return 0
    M, n = Mapa(lots), 0
    for x, y, peca, _t in json.loads(reg.read_text(encoding="utf-8"))["pecas"]:
        p = M.pilha(x, y)
        if peca in p[1:]:
            i = len(p) - 1 - p[::-1].index(peca)
            M.por(x, y, p[:i] + p[i + 1:]); n += 1
    M.gravar()
    reg.unlink()
    return n


def aplicar(lots: Path, cfg: dict, tiles: Path = RAIZ / "kits" / "tiles") -> dict:
    """Põe o mobiliário nas células compiladas. `cfg["mobiliarioRua"]` (opcional) muda as distâncias de PADRAO."""
    lots = Path(lots)
    d = {**PADRAO, **{k: v for k, v in (cfg.get("mobiliarioRua") or {}).items() if k in PADRAO}}
    tirados = limpar(lots)
    c, cj = Cidade(lots, cfg), conjuntos(Path(tiles))
    n = na_calcada(c, cj, d) + nos_bares(c, d) + na_praia(c, cj, d)
    M = Mapa(lots)
    lista, falhou = [], 0
    for (x, y), ps in sorted(c.postas.items()):
        if M.por(x, y, M.pilha(x, y) + [p for p, _t in ps]):
            lista += [[x, y, p, t] for p, t in ps]
        else:
            falhou += 1
    M.gravar()
    _registro(lots).write_text(json.dumps({"pecas": lista}), encoding="utf-8")
    erros = conferir(lots, cfg)
    return {"postos": dict(n), "quadrados": len(c.postas), "nao_gravados": falhou, "tirados_antes": tirados,
            "erros": len(erros), "exemplos_de_erro": erros[:5]}


def conferir(lots: Path, cfg: dict) -> list[str]:
    """Lê o mapa gravado e confere as regras (serve de regra para o conferir_mapa.py)."""
    reg = _registro(Path(lots))
    if not reg.exists():
        return []
    pecas = json.loads(reg.read_text(encoding="utf-8"))["pecas"]
    c = Cidade(Path(lots), cfg)
    out, minhas = [], {}
    for x, y, p, t in pecas:
        minhas.setdefault((x, y), []).append(p)
        if p not in c.chao.get((x, y), []):
            out.append(f"{t} {p} não está em {x},{y}")
    for k, ps in minhas.items():
        resto = [n for n in c.chao.get(k, []) if n not in ps]
        if k in c.asfalto:
            out.append(f"peça no asfalto em {k}")
        if k in c.dentro:
            out.append(f"peça dentro de prédio em {k}")
        if k in c.reservado:
            out.append(f"peça em área reservada em {k}")
        if any(not n.startswith(CHAO_SOLTO) for n in resto):
            out.append(f"peça em cima de outra coisa em {k}: {resto}")
        if not c.longe_de_porta([k], 3):
            out.append(f"peça a menos de {DIST_PORTA} de porta em {k}")
    # todo recipiente nosso com um quadrado livre e alcançável do lado
    man = {}
    for f in FOLHAS:
        for q in json.loads((RAIZ / "kits" / "tiles" / f"{f}.json").read_text(encoding="utf-8"))["pecas"] \
                if (RAIZ / "kits" / "tiles" / f"{f}.json").exists() else []:
            man[q["peca"]] = dict(q["props"])
    for (x, y), ps in minhas.items():
        if any("container" in man.get(p, {}) for p in ps) and \
                not any(c.passa((x + i, y + j)) for i, j in PASSO.values()):
            out.append(f"recipiente sem acesso em {(x, y)}")
    return out


if __name__ == "__main__":
    cfg_ = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
    print(json.dumps(aplicar(Path(sys.argv[1]), cfg_, *(Path(a) for a in sys.argv[3:4])), ensure_ascii=False, indent=1))
