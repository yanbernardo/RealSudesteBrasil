"""Folha de peças e pacote do Viewpoint de um marco repartido (Etapa 2.4, D-07, D-46, D-51).

Usa o que scripts/blender/marco_pecas.py gravou (cor.png, id.png, pecas.json, modelos/).

1. Desvira as imagens (o Blender é destro, o jogo é canhoto) e reduz a de cor ao tamanho do jogo.
2. Passa o filtro de estilo do jogo (D-46) no marco inteiro: o contorno escuro fica só na
   silhueta, nunca nas emendas das peças.
3. Cada pixel vai para uma peça só (a da frente, pelo id.png). Juntas no jogo, as peças
   remontam a imagem inteira, sem emenda nem sobreposição, em qualquer ordem de desenho.
4. Grava a folha kits/tiles/<folha>.png (8 colunas de 128 x 256) e o .json (empacotado
   pelo kit_tiles.py no rsb_kitbrasil). Peças do andar 0 são sólidas (o pedestal).
   Cada peça leva "deslocamento" [dx, dy, andar] a partir do tile do centro do marco
   (é o que o marcos.py carimba).
5. Grava o pacote do Viewpoint em kits/viewpoint/<pacote>/: pack.properties
   (model.<peça>=<obj>, bind.<sprite>=<modelo>,0,0,0,0,1), os .obj, o .mtl e a textura.

Uso: python -I -X utf8 marco_folha.py <pasta do marco_pecas> <textura do Viewpoint .png> <folha> [pacote]
     ex.: saida/marcos/cristo/pecas kits/viewpoint/rsb_marcos/rsb_cristo.png rsb_cristo_01 rsb_marcos
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import estilo_pz  # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]
COLS = 8
SOLIDO = [["solid", ""], ["BlocksPlacement", ""]]


def _donos(idimg: np.ndarray, alfa_cor: np.ndarray, niveis: int = 8) -> np.ndarray:
    """Número da peça de cada pixel (-1 = vazio). Bordas alisadas sem dono no id.png
    ficam com a peça vizinha."""
    nivel = np.rint(idimg[..., :3].astype(float) * (niveis - 1) / 255).astype(int)
    dono = np.where(idimg[..., 3] > 127, nivel[..., 0] + niveis * nivel[..., 1] + niveis ** 2 * nivel[..., 2], -1)
    falta = (alfa_cor > 0) & (dono < 0)
    for _ in range(6):
        if not falta.any():
            break
        viz = dono.copy()
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (-1, -1), (1, -1), (-1, 1)):
            s = np.roll(np.roll(dono, dy, 0), dx, 1)
            viz = np.where((viz < 0) & (s >= 0), s, viz)
        dono = np.where(falta, viz, dono)
        falta = (alfa_cor > 0) & (dono < 0)
    return dono


def montar(pasta: Path, textura_vp: Path, folha: str, pacote: str = "rsb_marcos") -> dict:
    info = json.loads((pasta / "pecas.json").read_text(encoding="utf-8"))
    nome, W, H, ox, oy = info["nome"], info["W"], info["H"], info["ox"], info["oy"]
    cor = Image.open(pasta / "cor.png").convert("RGBA")
    idi = Image.open(pasta / "id.png").convert("RGBA")
    if info.get("espelhada"):
        cor = cor.transpose(Image.FLIP_LEFT_RIGHT)
        idi = idi.transpose(Image.FLIP_LEFT_RIGHT)
    cor = cor.resize((W, H), Image.LANCZOS)
    cor = estilo_pz.filtrar_peca(np.array(cor), "objeto")
    dono = _donos(np.array(idi), cor[..., 3], int(info.get("niveis", 8)))

    pecas = sorted(info["pecas"], key=lambda p: p["n"])
    # "solidos" (pecas.json): só estes tiles do andar 0 bloqueiam a passagem (bondinho: as estações)
    solidos = {tuple(s) for s in info["solidos"]} if "solidos" in info else None
    linhas = (len(pecas) + COLS - 1) // COLS
    out = np.zeros((linhas * 256, COLS * 128, 4), np.uint8)
    man_pecas, vazias, fora = [], [], 0
    for p in pecas:
        n = p["n"]
        px = ox + (p["i"] - p["j"]) * 64
        py = oy + (p["i"] + p["j"]) * 32 - p["k"] * 192
        x0, y0 = px - 64, py - 224
        cel = np.where((dono[y0:y0 + 256, x0:x0 + 128] == n)[..., None], cor[y0:y0 + 256, x0:x0 + 128], 0)
        fora += int(((dono == n).sum()) - (dono[y0:y0 + 256, x0:x0 + 128] == n).sum())
        if not cel[..., 3].any():
            # peça escondida atrás das outras: um pixel quase invisível, para a peça existir
            # no pacote (o Viewpoint precisa do sprite para pôr o modelo)
            cel[224, 64] = (128, 128, 128, 1)
            vazias.append(n)
        cx, cy = (n % COLS) * 128, (n // COLS) * 256
        out[cy:cy + 256, cx:cx + 128] = cel
        man_pecas.append({"peca": f"{folha}_{n}", "nome": f"{nome}_{n}",
                          "descricao": f"{nome}: tile {p['i']:+d},{p['j']:+d} do centro, andar {p['k']}",
                          "deslocamento": [p["i"], p["j"], p["k"]],
                          "props": SOLIDO if p["k"] == 0 and (solidos is None or (p["i"], p["j"]) in solidos) else []})
    kit = RAIZ / "kits" / "tiles"
    Image.fromarray(out, "RGBA").save(kit / f"{folha}.png")
    man = {"folha": folha, "tipo": "objeto", "estilo": estilo_pz.ESTILO, "marco": nome,
           "frente": info["frente"], "andares": info["andares"], "pecas": man_pecas, "moveis": []}
    if "longe" in info:   # False = sem coluna de longe; "addon" = o addon rsb-marcos desenha (K87)
        man["longe"] = info["longe"]
    antigo = kit / f"{folha}.json"
    if antigo.exists():   # ajustes de longe (marco_longe.py) feitos à mão ficam
        velho = json.loads(antigo.read_text(encoding="utf-8"))
        for k in ("cor_longe", "nucleo_longe", "bracos_longe", "longe"):
            if k in velho and k not in man:
                man[k] = velho[k]
    (kit / f"{folha}.json").write_text(json.dumps(man, ensure_ascii=False, indent=1), encoding="utf-8")

    # pacote do Viewpoint
    vp = RAIZ / "kits" / "viewpoint" / pacote
    vp.mkdir(parents=True, exist_ok=True)
    for velho in vp.glob(f"{nome}_*.obj"):
        velho.unlink()
    for p in pecas:
        shutil.copy2(pasta / "modelos" / f"{nome}_{p['n']}.obj", vp / f"{nome}_{p['n']}.obj")
    if textura_vp.resolve() != (vp / f"{nome}.png").resolve():
        shutil.copy2(textura_vp, vp / f"{nome}.png")
    (vp / f"{nome}.mtl").write_text(
        f"newmtl {nome}\nKd 1 1 1\nKa .25 .25 .25\nKs 0 0 0\nd 1\nillum 1\nmap_Kd {nome}.png\n", encoding="utf-8")
    escrever_manifesto(vp, pacote)
    return {"folha": folha, "pecas": len(pecas), "linhas": linhas, "escondidas": vazias,
            "pixels_fora_da_peca": fora, "pacote": str(vp)}


def escrever_manifesto(vp: Path, pacote: str) -> int:
    """pack.properties com todas as folhas de marcos que têm .obj no pacote."""
    linhas = [f"id={pacote.replace('_', '-')}", "name=Real Sudeste Brasil - marcos"]
    n = 0
    for js in sorted((RAIZ / "kits" / "tiles").glob("rsb_*.json")):
        man = json.loads(js.read_text(encoding="utf-8"))
        if not man.get("marco"):
            continue
        for p in man["pecas"]:
            if (vp / f"{p['nome']}.obj").exists():
                linhas.append(f"model.{p['nome']}={p['nome']}.obj")
                linhas.append(f"bind.{p['peca']}={p['nome']},0,0,0,0,1")
                n += 1
    (vp / "pack.properties").write_text("\n".join(linhas) + "\n", encoding="utf-8")
    return n


if __name__ == "__main__":
    a = sys.argv[1:]
    print(json.dumps(montar(Path(a[0]), Path(a[1]), a[2], *(a[3:4] or [])), ensure_ascii=False, indent=1))
