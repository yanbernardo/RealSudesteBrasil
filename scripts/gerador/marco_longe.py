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
"""
from __future__ import annotations

import json
from pathlib import Path

COR_PADRAO = (210, 206, 196)  # pedra-sabão clara, como o Cristo visto de longe


NUCLEO = 3   # quadrados do centro (raio): de longe o marco vira uma coluna de (2 * NUCLEO + 1)² quadrados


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
        if not d.get("marco") or not d.get("pecas"):
            continue
        cor = tuple(int(c) for c in (d.get("cor_longe") or COR_PADRAO))
        nucleo = int(d.get("nucleo_longe", NUCLEO))
        extra = (elevar or {}).get(arq.stem) or {}
        ocupado = {tuple(p["deslocamento"]) for p in d["pecas"] if p.get("deslocamento")}
        altura = max(z for _x, _y, z in ocupado) + 1
        for p in d["pecas"]:
            if not p.get("deslocamento"):
                continue
            x, y, z = p["deslocamento"]
            alt = 0.0
            if z == 0:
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
        pe = [p["deslocamento"] for p in d.get("pecas", []) if p.get("deslocamento") and p["deslocamento"][2] == 0]
        if not pe:
            continue
        cx, cy = m["centro_tiles"]
        return [cx + min(p[0] for p in pe), cy + min(p[1] for p in pe),
                cx + max(p[0] for p in pe) + 1, cy + max(p[1] for p in pe) + 1]
    return None


def gravar(pasta_tiles: Path, destino: Path, elevar: dict | None = None, marcos: list[dict] | None = None) -> int:
    ls = linhas(pasta_tiles, elevar)
    if not ls:
        return 0
    a = area(pasta_tiles, marcos)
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
