"""Plataformas dos marcos (Etapa 2.4), carimbadas no mapa compilado.

Para cada marco do config (`"marcos"`, vindo do kit da cidade pelo `cidade.py`):
- tipo "mirante" (ex.: Cristo Redentor no Corcovado): piso de pedra clara em
  (2 * meio_lado + 1)² tiles, quadrado do pedestal no centro (calçamento cinza,
  onde a estátua entra depois, T5c), grade de metal em volta com uma abertura de
  `largura_entrada` tiles no lado `entrada` (por onde chega a estrada), postes nos
  quatro cantos e um anel de 2 tiles sem árvore em volta.
- com `estacionamento` (caixa x0, y0, x1, y1 no fim da rua): estacionamento feito aqui,
  como os do jogo: duas fileiras de vagas de 3 × 5 tiles (frente norte e sul) e um
  corredor no meio, ligado à rua pelo lado leste; linha de vaga na borda oeste de cada
  vaga, batente de pneu no FUNDO da vaga (o do KnoxMap ficava na boca, do lado do
  corredor; usuário, 03/12/2026) e postes. A largura da caixa é 3 × vagas.
- com `trilha` (pontos em tiles do mundo, retas e diagonais de 45°): trilha de terra
  de 2 tiles pela mata, do estacionamento até a entrada da plataforma, com 1 tile sem
  árvore de cada lado. O topo se alcança a pé, como no real (usuário, 03/12/2026).
- com `modelo` (folha em kits/tiles, feita por scripts/gerador/marco_folha.py a partir
  do modelo 3D repartido por scripts/blender/marco_pecas.py): cada peça da estátua no
  seu tile e no seu andar, em volta de centro_tiles. O Viewpoint troca cada peça pelo
  pedaço do modelo 3D (pacote kits/viewpoint/rsb_marcos, instalado pelo pipeline).
- tipo "cenario" (ex.: bondinho do Pão de Açúcar, scripts/gerador/bondinho.py): só as peças do
  `modelo`, por cima do que já existe, sem plataforma nem reserva; ninguém sobe (D-28).

Só peças do jogo original (escolhidas pela folha `saida/marcos/folha_*.png`). As
grades do jogo ficam na borda oeste (W) ou norte (N) de um tile: a borda leste da
plataforma é a borda oeste do tile seguinte, e assim por diante.

Uso pelo pipeline: `aplicar(<pasta lots>, cfg["marcos"])`, depois de compilar.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lots as _lots  # noqa: E402

PISO = "floors_exterior_tilesandstone_01_5"        # lajota de pedra clara
PISO_PEDESTAL = "floors_exterior_tilesandstone_01_7"  # calçamento cinza (base da estátua)
GRADE_W = "fixtures_railings_01_36"                # grade de metal na borda oeste
GRADE_N = "fixtures_railings_01_37"                # grade de metal na borda norte
GRADE_NW = "fixtures_railings_01_38"               # canto (oeste + norte)
POSTE_GRADE = "fixtures_railings_01_39"            # poste da quina sudeste
POSTE_LUZ = "lighting_outdoor_01_3"                # poste de luz clássico
ASFALTO = ["blends_street_01_80", "blends_street_01_85", "blends_street_01_86",
           "blends_street_01_87"]              # o asfalto dos estacionamentos do KnoxMap
LINHA_VAGA_W = "street_trafficlines_01_0"          # linha branca na borda oeste do tile
BATENTE_X = ["street_decoration_01_32", "street_decoration_01_33",
             "street_decoration_01_34"]            # batente de pneu deitado no eixo x (3 tiles)
POSTE_ESTAC = "lighting_outdoor_01_2"              # poste de luz moderno
VAGA_FUNDO = 5                                     # tiles de comprimento de cada vaga
TERRA = ["blends_natural_01_64", "blends_natural_01_69", "blends_natural_01_70",
         "blends_natural_01_71"]                   # "dirt" do Rules.txt do WorldEd
ANEL_SEM_ARVORE = 2


class Mapa:
    """Acesso a quadrados do mundo, abrindo as células compiladas sob demanda."""

    def __init__(self, lots: Path):
        self.lots = lots
        self.cel = {}

    def _c(self, x, y):
        k = (x // _lots.CELL, y // _lots.CELL)
        if k not in self.cel:
            if not (self.lots / f"{k[0]}_{k[1]}.lotheader").exists():
                self.cel[k] = None
            else:
                self.cel[k] = _lots.Celula(self.lots, *k)
        return self.cel[k]

    def pilha(self, x, y, z=0):
        c = self._c(x, y)
        return c.nomes_em(x, y, z) if c else []

    def por(self, x, y, nomes, z=0):
        c = self._c(x, y)
        return bool(c and c.trocar(x, y, nomes, z))

    def gravar(self):
        for c in self.cel.values():
            if c:
                c.gravar()


def _e_rua(pilha):
    return any(n.startswith(("blends_street", "street_", "floors_exterior_street")) for n in pilha)


def _so_chao(pilha):
    """O chão de baixo, sem árvore nem mato por cima (rua fica como está)."""
    if not pilha or _e_rua(pilha):
        return pilha
    return pilha[:1]


def caixa(m):
    cx, cy = m["centro_tiles"]
    r = int(m.get("meio_lado", 7))
    return cx - r, cy - r, cx + r, cy + r


def abertura(m):
    """Tiles da borda sem grade (a entrada), como conjunto de (x, y) do lado de dentro."""
    x0, y0, x1, y1 = caixa(m)
    cx, cy = m["centro_tiles"]
    w = int(m.get("largura_entrada", 4))
    meio = range(-(w // 2) + 1, w - w // 2 + 1) if w % 2 == 0 else range(-(w // 2), w // 2 + 1)
    lado = m.get("entrada", "W")
    if lado == "W":
        return {(x0, cy + d) for d in meio}
    if lado == "E":
        return {(x1, cy + d) for d in meio}
    if lado == "N":
        return {(cx + d, y0) for d in meio}
    return {(cx + d, y1) for d in meio}


def vagas(m):
    """Desenho do estacionamento: {(x, y): [peças por cima do asfalto]} e a caixa."""
    est = m.get("estacionamento")
    if not est:
        return {}, None
    x0, y0, x1, y1 = est
    n = (x1 - x0) // 3
    L = VAGA_FUNDO
    desenho = {(x, y): [] for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)}
    for fil, (ya, yb, fundo) in enumerate(((y0, y0 + L - 1, y0 + 1), (y1 - L + 1, y1, y1 - 1))):
        for k in range(n + 1):
            for y in range(ya, yb + 1):
                desenho[(x0 + 3 * k, y)].append(LINHA_VAGA_W)
        for k in range(n):
            for i in range(3):
                desenho[(x0 + 3 * k + i, fundo)].append(BATENTE_X[i])
        # postes na borda do fundo, a cada 3 vagas (fora da vaga: no tile da linha)
        yb_borda = y0 if fil == 0 else y1
        for k in range(0, n + 1, 3):
            desenho[(x0 + 3 * k, yb_borda)].append(POSTE_ESTAC)
    return desenho, est


def estacionamento(M: Mapa, m: dict) -> int:
    desenho, est = vagas(m)
    if not desenho:
        return 0
    for (x, y), extra in desenho.items():
        M.por(x, y, [ASFALTO[(x * 5 + y * 3) % len(ASFALTO)]] + extra)
    x0, y0, x1, y1 = est
    for x in range(x0 - 1, x1 + 2):               # 1 tile sem árvore em volta
        for y in (y0 - 1, y1 + 1):
            p = M.pilha(x, y)
            if not _e_rua(p) and _so_chao(p) != p:
                M.por(x, y, _so_chao(p))
    for y in range(y0, y1 + 1):
        p = M.pilha(x0 - 1, y)
        if not _e_rua(p) and _so_chao(p) != p:
            M.por(x0 - 1, y, _so_chao(p))
    return len(desenho)


def trilha(m):
    """Tiles (x, y) da trilha, em ordem, 2 tiles de largura (vazio sem `trilha`)."""
    pts = m.get("trilha") or []
    out, visto = [], set()
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        sx, sy = (bx > ax) - (bx < ax), (by > ay) - (by < ay)
        n = max(abs(bx - ax), abs(by - ay))
        for k in range(n + 1):
            x, y = ax + sx * k, ay + sy * k
            # a 2ª faixa fica ao lado: embaixo nas retas leste-oeste, à direita nas outras
            for q in ((x, y), (x, y + 1) if sy == 0 else (x + 1, y)):
                if q not in visto:
                    visto.add(q)
                    out.append(q)
    return out


def mirante(M: Mapa, m: dict) -> dict:
    x0, y0, x1, y1 = caixa(m)
    cx, cy = m["centro_tiles"]
    rp = int(m.get("meio_pedestal", 1))
    aberto = abertura(m)
    lado = m.get("entrada", "W")
    n = {"piso": 0, "grade": 0, "postes": 0, "sem_arvore": 0, "fora_do_mapa": 0}
    # anel sem árvore em volta
    for x in range(x0 - ANEL_SEM_ARVORE, x1 + ANEL_SEM_ARVORE + 1):
        for y in range(y0 - ANEL_SEM_ARVORE, y1 + ANEL_SEM_ARVORE + 1):
            if x0 <= x <= x1 and y0 <= y <= y1:
                continue
            p = M.pilha(x, y)
            q = _so_chao(p)
            if q != p:
                M.por(x, y, q)
                n["sem_arvore"] += 1
    cantos = {(x0 + 1, y0 + 1), (x1 - 1, y0 + 1), (x0 + 1, y1 - 1), (x1 - 1, y1 - 1)}
    for x in range(x0, x1 + 1):
        for y in range(y0, y1 + 1):
            pil = [PISO_PEDESTAL if abs(x - cx) <= rp and abs(y - cy) <= rp else PISO]
            w = x == x0 and not (lado == "W" and (x, y) in aberto)
            nn = y == y0 and not (lado == "N" and (x, y) in aberto)
            if w and nn:
                pil.append(GRADE_NW)
            elif w:
                pil.append(GRADE_W)
            elif nn:
                pil.append(GRADE_N)
            n["grade"] += int(w) + int(nn)
            if (x, y) in cantos:
                pil.append(POSTE_LUZ)
                n["postes"] += 1
            if M.por(x, y, pil):
                n["piso"] += 1
            else:
                n["fora_do_mapa"] += 1
    # bordas leste e sul: grade na borda oeste/norte do tile de fora
    for y in range(y0, y1 + 1):
        if not (lado == "E" and (x1, y) in aberto):
            M.por(x1 + 1, y, _so_chao(M.pilha(x1 + 1, y)) + [GRADE_W])
            n["grade"] += 1
    for x in range(x0, x1 + 1):
        if not (lado == "S" and (x, y1) in aberto):
            M.por(x, y1 + 1, _so_chao(M.pilha(x, y1 + 1)) + [GRADE_N])
            n["grade"] += 1
    M.por(x1 + 1, y1 + 1, _so_chao(M.pilha(x1 + 1, y1 + 1)) + [POSTE_GRADE])
    # trilha de terra até a entrada, com 1 tile sem árvore de cada lado
    tr = trilha(m)
    for x, y in tr:
        if x0 <= x <= x1 and y0 <= y <= y1:
            continue
        M.por(x, y, [TERRA[(x * 7 + y * 13) % len(TERRA)]])
    no = set(tr)
    for x, y in tr:
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                q = (x + dx, y + dy)
                if q in no or (x0 <= q[0] <= x1 and y0 <= q[1] <= y1):
                    continue
                p = M.pilha(*q)
                if not _e_rua(p) and _so_chao(p) != p:
                    M.por(*q, _so_chao(p))
    n["trilha"] = len(tr)
    return n


KIT_TILES = Path(__file__).resolve().parents[2] / "kits" / "tiles"


def pecas_modelo(m):
    """[(x, y, andar, sprite)] das peças do marco em 3D (`"modelo"` = folha em kits/tiles,
    feita pelo marco_folha.py), em volta de centro_tiles."""
    if not m.get("modelo"):
        return []
    import json
    man = json.loads((KIT_TILES / f"{m['modelo']}.json").read_text(encoding="utf-8"))
    cx, cy = m["centro_tiles"]
    return [(cx + p["deslocamento"][0], cy + p["deslocamento"][1], p["deslocamento"][2], p["peca"])
            for p in man["pecas"]]


def modelo(M: Mapa, m: dict) -> dict:
    """Põe as peças da estátua: no andar 0, por cima do piso; nos andares de cima, sozinhas
    (sem piso: ninguém sobe lá, e o jogo desenha a peça no ar, como os telhados)."""
    n = {"pecas": 0, "sem_andar": 0}
    for x, y, z, sprite in pecas_modelo(m):
        base = _so_chao(M.pilha(x, y, z)) if z == 0 else []
        if M.por(x, y, base + [sprite], z):
            n["pecas"] += 1
        else:
            n["sem_andar"] += 1
    return n


def _conferir_cenario(M: Mapa, m: dict) -> list[str]:
    """Cenário (bondinho): todas as peças no lugar e nada no andar 0 em cima de rua, prédio ou água."""
    pm = pecas_modelo(m)
    if not pm:
        return [f"{m['nome']}: sem peças (folha {m.get('modelo')} não achada)"]
    ruins = []
    falta = [(x, y, z) for x, y, z, s in pm if s not in M.pilha(x, y, z)]
    if falta:
        ruins.append(f"{m['nome']}: {len(falta)} de {len(pm)} peças fora do lugar (ex.: {falta[0]})")
    ruim = [(x, y) for x, y, z, _s in pm if z == 0 and (_e_rua(M.pilha(x, y)) or any(
        n.startswith(("walls_", "floors_interior", "roofs_", "blends_natural_02")) for n in M.pilha(x, y)))]
    if ruim:
        ruins.append(f"{m['nome']}: {len(ruim)} peças no chão em cima de rua, prédio ou água (ex.: {ruim[0]})")
    return ruins


def aplicar(lots: Path, marcos: list[dict]) -> dict:
    M = Mapa(Path(lots))
    res = {}
    for m in marcos:
        if m.get("tipo") == "mirante":
            res[m["nome"]] = mirante(M, m)
            res[m["nome"]]["estacionamento"] = estacionamento(M, m)
            res[m["nome"]]["modelo"] = modelo(M, m)
        elif m.get("tipo") == "cenario":
            res[m["nome"]] = {"modelo": modelo(M, m)}
    M.gravar()
    return res


def conferir(lots: Path, marcos: list[dict]) -> list[str]:
    """Problemas achados (lista vazia = certo): piso, pedestal, grade e entrada livre."""
    M = Mapa(Path(lots))
    ruins = []
    for m in marcos:
        if m.get("tipo") == "cenario":
            ruins += _conferir_cenario(M, m)
            continue
        if m.get("tipo") != "mirante":
            continue
        x0, y0, x1, y1 = caixa(m)
        cx, cy = m["centro_tiles"]
        if PISO_PEDESTAL not in M.pilha(cx, cy):
            ruins.append(f"{m['nome']}: sem o piso do pedestal no centro ({cx}, {cy})")
        sem_piso = sum(1 for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)
                       if not {PISO, PISO_PEDESTAL} & set(M.pilha(x, y)))
        if sem_piso:
            ruins.append(f"{m['nome']}: {sem_piso} tiles da plataforma sem piso")
        if any(n.startswith(("walls_", "e_", "vegetation_")) for x in range(x0, x1 + 1)
               for y in range(y0, y1 + 1) for n in M.pilha(x, y)):
            ruins.append(f"{m['nome']}: parede ou árvore em cima da plataforma")
        pm = pecas_modelo(m)
        if pm:
            falta = [(x, y, z) for x, y, z, s in pm if s not in M.pilha(x, y, z)]
            if falta:
                ruins.append(f"{m['nome']}: {len(falta)} de {len(pm)} peças da estátua fora do lugar (ex.: {falta[0]})")
            # o pé da estátua fica na plataforma; os braços (andares de cima) podem passar por cima
            # da mata, como no Cristo real (2x, 03/12/2026)
            fora = [(x, y) for x, y, z, _s in pm if z == 0 and not (x0 <= x <= x1 and y0 <= y <= y1)]
            if fora:
                ruins.append(f"{m['nome']}: o pé da estátua passa da plataforma (ex.: {fora[0]})")
        desenho, est = vagas(m)
        if desenho:
            falta = [q for q, extra in desenho.items()
                     if not set(ASFALTO) & set(M.pilha(*q)) or any(e not in M.pilha(*q) for e in extra)]
            if falta:
                ruins.append(f"{m['nome']}: {len(falta)} tiles do estacionamento fora do desenho (ex.: {falta[0]})")
            ex0, ey0, ex1, ey1 = est
            meio = range(ey0 + VAGA_FUNDO, ey1 - VAGA_FUNDO + 1)        # o corredor
            if not any(_e_rua(M.pilha(ex1 + dx, y)) and not set(ASFALTO) & set(M.pilha(ex1 + dx, y))
                       for dx in (1, 2) for y in meio):
                ruins.append(f"{m['nome']}: o corredor do estacionamento não dá na rua (leste)")
        tr = trilha(m)
        if tr:
            # trilha inteira de terra, começando no estacionamento e terminando na entrada
            falta = [(x, y) for x, y in tr if not (x0 <= x <= x1 and y0 <= y <= y1)
                     and not set(TERRA) & set(M.pilha(x, y))]
            if falta:
                ruins.append(f"{m['nome']}: {len(falta)} tiles da trilha sem terra (ex.: {falta[0]})")
            ini = tr[0]
            if not any(_e_rua(M.pilha(ini[0] + dx, ini[1] + dy)) for dx in (-2, -1, 0, 1, 2) for dy in (-2, -1, 0, 1, 2)):
                ruins.append(f"{m['nome']}: a trilha não começa no estacionamento/rua ({ini})")
            ab = abertura(m)
            if not any(abs(x - ax) + abs(y - ay) <= 1 for x, y in tr for ax, ay in ab):
                ruins.append(f"{m['nome']}: a trilha não chega à entrada do mirante")
            continue
        # a entrada precisa dar numa rua logo do lado de fora
        ab = abertura(m)
        lado = m.get("entrada", "W")
        dx, dy = {"W": (-1, 0), "E": (1, 0), "N": (0, -1), "S": (0, 1)}[lado]
        fora = [(x + dx * k, y + dy * k) for x, y in ab for k in (1, 2, 3)]
        if not any(_e_rua(M.pilha(x, y)) for x, y in fora):
            ruins.append(f"{m['nome']}: nenhuma rua chegando na entrada ({lado})")
    return ruins


if __name__ == "__main__":
    import json
    cfg = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
    print(conferir(Path(sys.argv[1]), cfg.get("marcos", [])))
