"""Figuras dos pontos do grupo TESTE do teleporte, tiradas do mapa compilado (D-50).

Para cada ponto do grupo TESTE (`kits/marcos/teleporte.json`) que cai dentro do mapa,
desenha o lugar como o jogo desenha (`tools/render_lots.py` do KnoxMap) em duas
vistas lado a lado: com telhados (como se vê de fora) e só o térreo (para ver o
que há dentro dos prédios e no chão). Um círculo vermelho marca o tile exato do
teleporte. Antes de pedir um teste em jogo, o usuário vê aqui o que vai encontrar
(K22).

Saída em `saida/<nome>/conferencia/figuras/`: um PNG por ponto (`NN_nome.png`) e
`figuras.json` com a lista (nome, tile, arquivo). A página `relatorio.html` sai do
`pagina_conferencia.py`.

Uso (Python do .venv do KnoxMap, da pasta do projeto):
    python -I -X utf8 scripts/figuras_teste.py <pasta KnoxMap> <config.json> [--raio 28]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import unicodedata
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

RAIZ = Path(__file__).resolve().parent.parent
ESCALA = 0.5           # 1 = o jogo no zoom 1x; 0,5 dá umas 1.800 px por vista com raio 28


def _slug(txt: str) -> str:
    t = unicodedata.normalize("NFKD", txt).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "_", t.lower()).strip("_")[:50]


def pontos_teste(x0: int, y0: int, w: int, h: int, mapa: str = "rsb_rio_piloto") -> list[dict]:
    tel = json.loads((RAIZ / "kits" / "marcos" / "teleporte.json").read_text(encoding="utf-8"))
    out = []
    for g in tel.get("grupos", []):
        if not g["grupo"].startswith("TESTE") or g.get("mapa", "rsb_rio_piloto") != mapa:
            continue
        for p in g["pontos"]:
            if "tile" in p:
                x, y = p["tile"]
                if x0 <= x < x0 + w and y0 <= y < y0 + h:
                    out.append(p)
    return out


def _marcar(img: Image.Image, r: int, tw: int, level_px: int, top: int) -> Image.Image:
    """Círculo no tile do centro (dx = dy = r) da vista, no chão (z = 0)."""
    lado = 2 * r + 1
    half, quarter = tw // 2, tw // 4
    lift = (top + 1) * level_px
    cx = (r - r) * half + lado * half + half
    cy = (2 * r) * quarter + lift + tw // 4
    d = ImageDraw.Draw(img)
    for k, cor in ((max(10, tw // 2), (255, 40, 40)), (max(10, tw // 2) + 3, (255, 255, 255))):
        d.ellipse((cx - k, cy - k // 2, cx + k, cy + k // 2), outline=cor, width=3)
    return img


def desenhar(knox: Path, nome_mapa: str, x0: int, y0: int, p: dict, raio: int) -> Image.Image | None:
    import render_lots as RL
    x, y = p["tile"]
    X, Y, lado = x - x0 - raio, y - y0 - raio, 2 * raio + 1
    mapa = str(knox / "output" / nome_mapa)
    tw = max(4, round(64 * ESCALA))
    level_px = round(RL.LEVEL_PX * tw / 64)
    vistas = []
    for max_level, titulo in ((None, "com telhados"), (0, "só o térreo")):
        im = RL.render(mapa, X, Y, lado, lado, max_level=max_level, scale=ESCALA)
        if im is None:
            return None
        im = im.convert("RGB")
        # andar mais alto desenhado = (altura da figura - base) / level_px - 1
        base = 2 * lado * (tw // 4) + 2 * tw
        top = max(0, round((im.height - base) / level_px) - 1)
        _marcar(im, raio, tw, level_px, top)
        vistas.append((titulo, im))
    alt = max(v.height for _, v in vistas)
    larg = sum(v.width for _, v in vistas) + 20
    folha = Image.new("RGB", (larg, alt + 44), (24, 26, 28))
    d = ImageDraw.Draw(folha)
    try:
        fonte = ImageFont.truetype("arial.ttf", 22)
    except OSError:
        fonte = ImageFont.load_default()
    xa = 0
    for titulo, v in vistas:
        folha.paste(v, (xa, 44 + alt - v.height))
        d.text((xa + 12, 10), f"{p['nome']}  ({x}, {y}) - {titulo}", fill=(235, 235, 235), font=fonte)
        xa += v.width + 20
    return folha


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("knoxmap")
    ap.add_argument("config")
    ap.add_argument("--raio", type=int, default=28, help="tiles em volta do ponto (padrão 28)")
    a = ap.parse_args()
    knox, cfg_path = Path(a.knoxmap).resolve(), Path(a.config).resolve()
    sys.path[:0] = [str(knox / "tools"), str(knox)]
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    nome_mapa = cfg["mapName"]
    out = knox / "output" / nome_mapa
    info = json.loads((out / f"{nome_mapa}_info.json").read_text(encoding="utf-8"))
    pl = json.loads((out / "placement.json").read_text(encoding="utf-8")) if (out / "placement.json").exists() else {}
    x0, y0 = int(pl.get("cell_x") or 0) * 300, int(pl.get("cell_y") or 0) * 300
    w, h = int(info["width_tiles"]), int(info["height_tiles"])

    pasta = RAIZ / "saida" / cfg_path.stem / "conferencia" / "figuras"
    pasta.mkdir(parents=True, exist_ok=True)
    for velho in pasta.glob("*.png"):
        velho.unlink()
    lista = []
    pts = pontos_teste(x0, y0, w, h, nome_mapa)
    print(f"{len(pts)} pontos do grupo TESTE dentro de {nome_mapa}")
    for i, p in enumerate(pts, 1):
        t0 = time.time()
        fig = desenhar(knox, nome_mapa, x0, y0, p, a.raio)
        arq = f"{i:02d}_{_slug(p['nome'])}.png"
        if fig is None:
            print(f"  {arq}: nada compilado ali")
            lista.append({"nome": p["nome"], "tile": p["tile"], "arquivo": None})
            continue
        fig.save(pasta / arq, optimize=True)
        lista.append({"nome": p["nome"], "tile": p["tile"], "arquivo": arq})
        print(f"  {arq} ({time.time() - t0:.0f}s)", flush=True)
    (pasta / "figuras.json").write_text(json.dumps(lista, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
