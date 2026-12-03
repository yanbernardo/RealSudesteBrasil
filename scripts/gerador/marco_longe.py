"""Marcos vistos de longe no Viewpoint (K61).

Longe do jogador, o Viewpoint troca cada peça do mapa por uma "caixa" colorida (o mundo distante,
montado a partir dos arquivos do mapa) e, um pouco mais perto, pela peça isométrica em relevo. A cor
da caixa vem de uma tabela que só tem as peças do jogo original; peça nova fica com a cor do chão
(no Corcovado, verde da mata) e o Cristo some.

Este script grava media/relevo/rsb_longe.txt no mod do mapa, lido pelo addon rsb_relevo (Longe.java):
uma linha por peça de marco (folhas kits/tiles/*.json com "marco"), com:
  nome  coluna  altura  r g b
- coluna 1: a peça vira caixa (a coluna do mundo distante vai do chão até ela), só se há peças do
  marco em todos os andares abaixo (pedestal e corpo); braços e outras partes no ar ficam 0, para
  não virarem uma parede até o chão;
- altura: quanto do andar a caixa ocupa (1 = o andar inteiro);
- r g b: cor de longe ("cor_longe" no json da folha; padrão pedra clara).
O addon também faz toda peça listada ser desenhada em relevo em todas as distâncias do mundo distante.
"""
from __future__ import annotations

import json
from pathlib import Path

COR_PADRAO = (210, 206, 196)  # pedra-sabão clara, como o Cristo visto de longe


def linhas(pasta_tiles: Path) -> list[str]:
    saida: list[str] = []
    for arq in sorted(pasta_tiles.glob("*.json")):
        d = json.loads(arq.read_text(encoding="utf-8"))
        if not d.get("marco") or not d.get("pecas"):
            continue
        cor = tuple(int(c) for c in (d.get("cor_longe") or COR_PADRAO))
        ocupado = {tuple(p["deslocamento"]) for p in d["pecas"] if p.get("deslocamento")}
        for p in d["pecas"]:
            if not p.get("deslocamento"):
                continue
            x, y, z = p["deslocamento"]
            coluna = all((x, y, k) in ocupado for k in range(z))
            saida.append(f"{p['peca']} {1 if coluna else 0} 1.0 {cor[0]} {cor[1]} {cor[2]}")
    return saida


def gravar(pasta_tiles: Path, destino: Path) -> int:
    ls = linhas(pasta_tiles)
    if not ls:
        return 0
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text("# Real Sudeste Brasil: marcos vistos de longe (scripts/gerador/marco_longe.py)\n"
                       "# nome coluna altura r g b\n" + "\n".join(ls) + "\n", encoding="utf-8")
    return len(ls)


if __name__ == "__main__":
    raiz = Path(__file__).resolve().parents[2]
    ls = linhas(raiz / "kits" / "tiles")
    print(len(ls), "peças;", sum(1 for l in ls if l.split()[1] == "1"), "em coluna")
