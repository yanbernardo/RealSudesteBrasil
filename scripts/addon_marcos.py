"""Addon rsb-marcos do Viewpoint: marcos (o Cristo) com o modelo bom em qualquer distância (K87).

Pedido do usuário (05/12/2026): "Queria que ele ficasse bonito de qualquer distância". Perto, o
Viewpoint troca cada peça do marco pelo seu modelo (pacote rsb_marcos); longe dos chunks carregados
ele só tem o "mundo distante" (caixas), e o Cristo virava uma coluna clara (K61). O Viewpoint tem
uma API oficial de addons (viewpoint.api, versão 1.0.0) que deixa um addon desenhar malhas próprias
depois da parte opaca da cena (DrawPoint.AFTER_OPAQUE). Este addon desenha o Cristo inteiro (as
mesmas 429 peças do pacote, juntas no lugar delas) a qualquer distância.

O que este script faz:
- dados(): junta os .obj das peças (kits/viewpoint/rsb_marcos) com o deslocamento de cada peça
  (kits/tiles/<folha>.json) num arquivo de triângulos (<nome>.bin) e grava marcos.txt;
- compilar(): compila addons/rsb_marcos/src com o JDK 21 contra o Viewpoint.jar;
- instalar(media, marcos): grava <mod>/common/media/viewpoint/addons/rsb-marcos/ (addon.properties,
  rsb_marcos.jar, data/). O jogador liga o addon uma vez na página Addons do Viewpoint e aceita.

Formato do .bin (little-endian): int n_vértices, depois n × 8 floats: leste, sul, cima (quadrados,
a partir do centro do tile do centro do marco, chão do mirante = 0), normal (leste, sul, cima), u, v.
marcos.txt: "tri <arquivo.bin> <textura.png> <x do centro> <y do centro>" (x, y em quadrados do mundo).
"""
from __future__ import annotations

import json
import math
import shutil
import struct
import subprocess
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
FONTES = RAIZ / "addons" / "rsb_marcos" / "src"
SAIDA = RAIZ / "saida" / "addon_marcos"
VIEWPOINT = (Path(r"C:\Program Files (x86)\Steam\steamapps\workshop\content\108600\3809306528")
             / "mods" / "Viewpoint" / "42" / "media" / "java" / "client" / "Viewpoint.jar")
JAR = "rsb_marcos.jar"
ID = "rsb-marcos"
VERSAO = "1.0.0"
ANDAR = math.sqrt(6)


def jdk() -> Path:
    for base in (Path(r"C:\Program Files\Microsoft"), Path(r"C:\Program Files\Java"), Path(r"C:\Program Files\Eclipse Adoptium")):
        for d in sorted(base.glob("jdk-21*"), reverse=True) if base.exists() else []:
            if (d / "bin" / "javac.exe").exists():
                return d / "bin"
    raise SystemExit("JDK 21 não achado (javac)")


def _obj(arq: Path):
    v, vt, vn, tris = [], [], [], []
    for linha in arq.read_text(encoding="utf-8").splitlines():
        p = linha.split()
        if not p:
            continue
        if p[0] == "v":
            v.append(tuple(map(float, p[1:4])))
        elif p[0] == "vt":
            vt.append(tuple(map(float, p[1:3])))
        elif p[0] == "vn":
            vn.append(tuple(map(float, p[1:4])))
        elif p[0] == "f":
            idx = []
            for c in p[1:]:
                k = (c.split("/") + ["", ""])[:3]
                idx.append(tuple(int(x) - 1 if x else None for x in k))
            for i in range(1, len(idx) - 1):
                tris.append((idx[0], idx[i], idx[i + 1]))
    return v, vt, vn, tris


def malha_marco(folha: Path, pacote: Path) -> list[float]:
    """Triângulos do marco inteiro, no sistema do .bin (ver o topo)."""
    d = json.loads(folha.read_text(encoding="utf-8"))
    out: list[float] = []
    for p in d["pecas"]:
        if not p.get("deslocamento"):
            continue
        dx, dy, andar = p["deslocamento"]
        arq = pacote / f"{p['nome']}.obj"
        if not arq.exists():
            continue
        v, vt, vn, tris = _obj(arq)
        for tri in tris:
            pts = [v[i[0]] for i in tri]
            a, b, c = pts
            n = (
                (b[1] - a[1]) * (c[2] - a[2]) - (b[2] - a[2]) * (c[1] - a[1]),
                (b[2] - a[2]) * (c[0] - a[0]) - (b[0] - a[0]) * (c[2] - a[2]),
                (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]),
            )
            ln = math.sqrt(sum(x * x for x in n)) or 1.0
            n = tuple(x / ln for x in n)
            for i in tri:
                x, y, z = v[i[0]]
                nn = vn[i[2]] if i[2] is not None and i[2] < len(vn) else n
                u, w = vt[i[1]] if i[1] is not None and i[1] < len(vt) else (0.0, 0.0)
                out += [dx + x, dy + y, andar * ANDAR + z, *nn, u, w]
    return out


def dados(marcos: list[dict], pasta: Path) -> list[str]:
    """Grava os .bin e as texturas em pasta; devolve as linhas do marcos.txt."""
    linhas = []
    pasta.mkdir(parents=True, exist_ok=True)
    for m in marcos:
        folha = RAIZ / "kits" / "tiles" / f"{m.get('modelo')}.json"
        if not m.get("modelo") or "centro_tiles" not in m or not folha.exists():
            continue
        d = json.loads(folha.read_text(encoding="utf-8"))
        if d.get("longe") != "addon":
            continue
        pacote = RAIZ / "kits" / "viewpoint" / "rsb_marcos"
        f = malha_marco(folha, pacote)
        nome = d.get("marco") or m["modelo"]
        (pasta / f"{nome}.bin").write_bytes(struct.pack("<i", len(f) // 8) + struct.pack(f"<{len(f)}f", *f))
        tex = pacote / f"{nome}.png"
        shutil.copy2(tex, pasta / tex.name)
        cx, cy = m["centro_tiles"]
        linhas.append(f"tri {nome}.bin {tex.name} {cx + 0.5} {cy + 0.5}")
    return linhas


def compilar() -> Path:
    b = jdk()
    SAIDA.mkdir(parents=True, exist_ok=True)
    fontes = sorted(str(p) for p in FONTES.rglob("*.java"))
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([str(b / "javac"), "--release", "21", "-encoding", "UTF-8", "-XDstringConcat=inline", "-cp", str(VIEWPOINT),
                        "-d", tmp, *fontes], check=True)
        jar = SAIDA / JAR
        jar.unlink(missing_ok=True)
        subprocess.run([str(b / "jar"), "--create", "--file", str(jar), "-C", tmp, "."], check=True)
    return jar


def instalar(media: Path, marcos: list[dict]) -> int:
    """Grava o addon no mod do mapa. Devolve quantos marcos ele desenha (0 = nada instalado)."""
    destino = media / "viewpoint" / "addons" / ID
    if destino.exists():
        shutil.rmtree(destino)
    linhas = dados(marcos, destino / "data")
    if not linhas:
        shutil.rmtree(destino, ignore_errors=True)
        return 0
    (destino / "data" / "marcos.txt").write_text("\n".join(linhas) + "\n", encoding="utf-8")
    shutil.copy2(compilar(), destino / JAR)
    (destino / "addon.properties").write_text(
        "format=1\n"
        f"id={ID}\n"
        "name=Real Sudeste Brasil - marcos de longe\n"
        f"version={VERSAO}\n"
        "game.min=42.0\n"
        "api=1.0.0\n"
        f"jar={JAR}\n"
        "entry=rsbmarcos.Marcos\n"
        "side=client\n"
        "permissions=draw\n"
        "data=data\n"
        "draw.gpuMiB=48\n"
        "author=Real Sudeste Brasil\n"
        "description=Cristo Redentor com o modelo 3D bom em qualquer distancia.\n", encoding="utf-8")
    return len(linhas)


if __name__ == "__main__":
    import sys
    kit = json.loads((RAIZ / "kits" / "cidades" / "rio_piloto.json").read_text(encoding="utf-8"))
    if len(sys.argv) > 1:
        print("instalado:", instalar(Path(sys.argv[1]), kit.get("marcos") or []))
    else:
        print("compilado:", compilar())
        ls = dados(kit.get("marcos") or [], SAIDA / "data")
        print("\n".join(ls))
