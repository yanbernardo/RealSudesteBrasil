"""Marcos vistos de longe no Viewpoint (K61).

Longe do jogador, o Viewpoint troca cada peça do mapa por uma "caixa" colorida (o mundo distante,
montado a partir dos arquivos do mapa) e, um pouco mais perto, pela peça isométrica em relevo. A cor
da caixa vem de uma tabela que só tem as peças do jogo original; peça nova fica com a cor do chão
(no Corcovado, verde da mata) e o Cristo some.

Este script grava media/relevo/rsb_longe.txt no mod do mapa, lido pelo addon rsb_relevo (Longe.java):
uma linha por peça de marco (folhas kits/tiles/*.json com "marco"), com:
  nome  coluna  altura  r g b
- coluna 1: a peça vira caixa no mundo distante (só as peças do andar 0, ver linhas());
- altura: altura da caixa em andares, a partir do andar da peça;
- r g b: cor de longe ("cor_longe" no json da folha; padrão pedra clara).
O addon também faz toda peça listada ser desenhada em relevo em todas as distâncias do mundo distante.

Braços (K61, 9ª rodada): toda caixa do mundo distante desce até o chão (é uma altura por quadrado).
Com "bracos_longe": [andar_de_baixo, andar_de_cima] no json da folha, os quadrados fora das fileiras
do núcleo que têm peça nesses andares viram caixa até o andar de cima, e a linha "@braco" diz ao
addon onde cortar a parte de baixo dessas caixas (o far.frag descarta a parede entre o pedestal, ou
o chão, e o andar de baixo do braço). Os braços ficam ao longo do eixo y (norte-sul), como no Cristo.
"""
from __future__ import annotations

import json
from pathlib import Path

COR_PADRAO = (210, 206, 196)  # pedra-sabão clara, como o Cristo visto de longe


NUCLEO = 3   # quadrados do centro (raio): de longe o marco vira uma coluna de (2 * NUCLEO + 1)² quadrados


def _bracos(d: dict, nucleo: int) -> tuple[dict, int, int] | None:
    """Quadrados (dx, dy) de braço: fora das fileiras do núcleo (|dy| > nucleo), com peça entre os
    andares de "bracos_longe". Devolve {quadrado: andar mais baixo com peça ali}, andar de baixo, topo."""
    faixa = d.get("bracos_longe")
    if not faixa:
        return None
    base, topo = int(faixa[0]), int(faixa[1])
    quad: dict = {}
    for p in d["pecas"]:
        if not p.get("deslocamento"):
            continue
        x, y, z = p["deslocamento"]
        if abs(y) <= nucleo:
            continue
        if base <= z < topo:
            quad.setdefault((x, y), None)
    if not quad:
        return None
    for p in d["pecas"]:
        if not p.get("deslocamento"):
            continue
        x, y, z = p["deslocamento"]
        if (x, y) in quad and (quad[(x, y)] is None or z < quad[(x, y)]):
            quad[(x, y)] = z
    return quad, base, topo


def linhas(pasta_tiles: Path, elevar: dict | None = None) -> list[str]:
    """Uma linha por peça. A forma de longe sai das peças do andar 0 (o pé do marco), cada uma
    com a altura da coluna toda: no miolo (raio 1) a altura do marco, no resto do núcleo 82% dela
    (ombros e braços), fora do núcleo o que há empilhado ali sem buraco (pedestal). As peças dos
    andares de cima não fazem caixa (só a figura em relevo).

    K61 (4º teste): o Viewpoint junta, de longe, blocos de 2, 4 e 8 quadrados e só deixa o bloco
    alto se ao menos 1/4 dele for alto (FarMesher.mesh); o corpo de 3 x 3 sumia. Com o núcleo de
    7 x 7, a coluna resiste até os blocos de 8.
    K61 (5º teste): 'elevar' (de relevo.longe_elevar, por folha) soma andares às colunas, porque as
    caixas de longe sobem por um relevo grosso, mais baixo que o topo do morro."""
    saida: list[str] = []
    for arq in sorted(pasta_tiles.glob("*.json")):
        d = json.loads(arq.read_text(encoding="utf-8"))
        if not d.get("marco") or not d.get("pecas") or d.get("longe") is False:
            continue
        if d.get("longe") == "addon":
            # o addon rsb-marcos do Viewpoint desenha o modelo inteiro de longe: aqui as peças só
            # saem do mundo distante (coluna 2 = sem caixa e sem a figura em relevo)
            saida += [f"{p['peca']} 2 1.0 0 0 0" for p in d["pecas"] if p.get("deslocamento")]
            continue
        cor = tuple(int(c) for c in (d.get("cor_longe") or COR_PADRAO))
        nucleo = int(d.get("nucleo_longe", NUCLEO))
        extra = (elevar or {}).get(arq.stem) or {}
        ocupado = {tuple(p["deslocamento"]) for p in d["pecas"] if p.get("deslocamento")}
        altura = max(z for _x, _y, z in ocupado) + 1
        br = _bracos(d, nucleo)
        for p in d["pecas"]:
            if not p.get("deslocamento"):
                continue
            x, y, z = p["deslocamento"]
            alt = 0.0
            if br and (x, y) in br[0]:
                # braço: a peça mais baixa do quadrado vira caixa até o topo do braço
                if z == br[0][(x, y)]:
                    alt = float(br[2] - z)
            elif z == 0:
                r = max(abs(x), abs(y))
                if r <= 1:
                    alt = float(altura)
                elif r <= nucleo:
                    alt = round(altura * 0.82, 2)
                else:
                    k = 0
                    while (x, y, k) in ocupado:
                        k += 1
                    alt = float(k)
            if alt > 0:
                alt = round(alt + float(extra.get(f"{x},{y}", 0.0)), 2)
            saida.append(f"{p['peca']} {1 if alt > 0 else 0} {alt if alt > 0 else 1.0} {cor[0]} {cor[1]} {cor[2]}")
    return saida


def area(pasta_tiles: Path, marcos: list[dict] | None) -> list[int] | None:
    """K61 (7º teste): retângulo (tiles do mundo, fim exclusivo) das colunas de longe do primeiro marco
    com modelo: o addon deixa o Viewpoint desenhar as caixas dali mesmo onde há "shell" distante."""
    for m in marcos or []:
        arq = pasta_tiles / f"{m.get('modelo')}.json"
        if not m.get("modelo") or "centro_tiles" not in m or not arq.exists():
            continue
        d = json.loads(arq.read_text(encoding="utf-8"))
        if d.get("longe") in (False, "addon"):
            continue
        pe = [p["deslocamento"] for p in d.get("pecas", []) if p.get("deslocamento") and p["deslocamento"][2] == 0]
        if not pe:
            continue
        cx, cy = m["centro_tiles"]
        return [cx + min(p[0] for p in pe), cy + min(p[1] for p in pe),
                cx + max(p[0] for p in pe) + 1, cy + max(p[1] for p in pe) + 1]
    return None


def braco(pasta_tiles: Path, marcos: list[dict] | None) -> list[float] | None:
    """Linha "@braco" do primeiro marco com "bracos_longe": retângulo dos braços (x0 y0 x1 y1, tiles do
    mundo, fim exclusivo), fileiras do núcleo (m0 m1), fileiras do pé (p0 p1), altura do pedestal e do
    andar de baixo do braço acima do chão (em andares; +0,5 como em relevo.longe_elevar)."""
    for m in marcos or []:
        arq = pasta_tiles / f"{m.get('modelo')}.json"
        if not m.get("modelo") or "centro_tiles" not in m or not arq.exists():
            continue
        d = json.loads(arq.read_text(encoding="utf-8"))
        if d.get("longe") in (False, "addon"):
            continue
        nucleo = int(d.get("nucleo_longe", NUCLEO))
        br = _bracos(d, nucleo)
        if not br:
            continue
        cx, cy = m["centro_tiles"]
        q = list(br[0])
        ocupado = {tuple(p["deslocamento"]) for p in d["pecas"] if p.get("deslocamento")}
        pe = [(x, y) for x, y, z in ocupado if z == 0]
        k = 0   # pedestal: andares empilhados sem buraco no pé, fora do núcleo
        while all((x, y, k) in ocupado for x, y in pe if max(abs(x), abs(y)) > nucleo):
            k += 1
        return [cx + min(x for x, _ in q), cy + min(y for _, y in q), cx + max(x for x, _ in q) + 1,
                cy + max(y for _, y in q) + 1, cy - nucleo, cy + nucleo + 1,
                cy + min(y for _, y in pe), cy + max(y for _, y in pe) + 1, k + 0.5, br[1] + 0.5]
    return None


def gravar(pasta_tiles: Path, destino: Path, elevar: dict | None = None, marcos: list[dict] | None = None) -> int:
    ls = linhas(pasta_tiles, elevar)
    if not ls:
        return 0
    a = area(pasta_tiles, marcos)
    b = braco(pasta_tiles, marcos)
    if b:
        ls = ["@braco " + " ".join(f"{v:g}" for v in b)] + ls
        if a:   # a área liberada no shell distante passa a cobrir os braços
            a = [min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3])]
    if a:
        ls = [f"@area {a[0]} {a[1]} {a[2]} {a[3]}"] + ls
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text("# Real Sudeste Brasil: marcos vistos de longe (scripts/gerador/marco_longe.py)\n"
                       "# nome coluna altura r g b\n" + "\n".join(ls) + "\n", encoding="utf-8")
    return len(ls)


if __name__ == "__main__":
    raiz = Path(__file__).resolve().parents[2]
    ls = linhas(raiz / "kits" / "tiles")
    print(len(ls), "peças;", sum(1 for l in ls if l.split()[1] == "1"), "em coluna")
