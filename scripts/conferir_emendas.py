"""Confere a emenda entre duas peças de parede vizinhas (K78).

O jogo desenha a parede oeste seguinte 64 px à esquerda e 32 px abaixo (a norte, 64 px à
direita e 32 abaixo): a última coluna de uma peça encosta na primeira da outra. Se a textura
não fecha certinho de uma peça para a outra, aparece uma listra (fresta) em cada emenda.
Compara a diferença de cor na emenda com a diferença entre colunas vizinhas no meio da peça.

Uso: python -X utf8 scripts/conferir_emendas.py kits/tiles [folha ...]
Sai com 1 se alguma peça tiver emenda visível.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

LIMITE = 2.5     # emenda mais de 2,5 vezes mais forte que o meio da peça = listra
# junta de propósito na borda da peça (rejunte de azulejo, barra de cerâmica, pedra de cantaria) e
# manchas soltas das folhas de desgaste: não são fresta
DE_PROPOSITO = ("azulejo", "fachada_", "cantaria")
MINIMO = 6.0     # ... e com diferença de brilho de pelo menos 6 (0-255); menos que isso não se vê


def _cel(im: np.ndarray, i: int) -> np.ndarray:
    c = im.shape[1] // 128
    return im[(i // c) * 256:(i // c) * 256 + 256, (i % c) * 128:(i % c) * 128 + 128].astype(float)


def _lum(a):
    return 0.299 * a[..., 0] + 0.587 * a[..., 1] + 0.114 * a[..., 2]


def _dif(a, xa, b, xb, desloc):
    """Diferença média entre a coluna xa de `a` e a coluna xb de `b` deslocada `desloc` linhas."""
    la, lb = _lum(a), _lum(b)
    ys = [y for y in range(40, 220) if 0 <= y - desloc < 256
          and a[y, xa, 3] > 250 and b[y - desloc, xb, 3] > 250]
    if len(ys) < 40:
        return None
    return float(np.mean([abs(la[y, xa] - lb[y - desloc, xb]) for y in ys]))


def emenda(cel: np.ndarray, face: str) -> float | None:
    if face == "W":    # peça seguinte: coluna 65 dela encosta na coluna 2 desta, 32 linhas abaixo
        junta = _dif(cel, 2, cel, 65, 32)
        meio = np.mean([d for x in range(10, 56, 5) if (d := _dif(cel, x, cel, x + 1, 0)) is not None] or [0])
    else:              # norte: coluna 60 da seguinte encosta na 123 desta
        junta = _dif(cel, 123, cel, 60, 32)
        meio = np.mean([d for x in range(66, 118, 5) if (d := _dif(cel, x, cel, x + 1, 0)) is not None] or [0])
    if junta is None or junta < MINIMO:
        return None
    return junta / max(meio, 0.5)


def main() -> int:
    pasta = Path(sys.argv[1])
    so = set(sys.argv[2:])
    ruins = 0
    for js in sorted(pasta.glob("*.json")):
        man = json.loads(js.read_text(encoding="utf-8"))
        if man.get("tipo") != "parede" or (so and man["folha"] not in so):
            continue
        im = np.array(Image.open(js.with_suffix(".png")).convert("RGBA"))
        piores = []
        for i, pc in enumerate(man["pecas"]):
            nome = str(pc.get("nome", ""))
            face = "W" if nome.endswith(" WallW") else "N" if nome.endswith(" WallN") else None
            if not face or any(k in nome for k in DE_PROPOSITO) or "desgaste" in man["folha"]:
                continue
            r = emenda(_cel(im, i), face)
            if r is not None and r > LIMITE:
                piores.append(f"{nome} ({r:.1f}x)")
        if piores:
            ruins += 1
            print(f"{man['folha']}: emenda visível em {len(piores)} peça(s): {', '.join(piores[:4])}")
        else:
            print(f"{man['folha']}: ok")
    return 1 if ruins else 0


if __name__ == "__main__":
    raise SystemExit(main())
