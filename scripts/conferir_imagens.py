"""Acha peças usadas no mapa compilado que o jogo não consegue desenhar (K82).

Algumas peças estão na lista do jogo (newtiledefinitions.tiles) mas não têm imagem nos pacotes
(ex.: floors_exterior_natural_01_12..14, location_business_office_generic_01_9). No jogo elas
aparecem como um "?" vermelho. Aqui cada nome guardado nos .lotheader do mapa precisa ter imagem:
- peça do jogo: dentro de um pacote de media/texturepacks do jogo;
- peça nossa (rsb_...): dentro dos pacotes do Kit Brasil (rsb_kitbrasil*.pack) ou, para as folhas
  só de 3D (cúpula da Candelária, Cristo), com modelo no pacote do Viewpoint.

Uso: python -X utf8 scripts/conferir_imagens.py <pasta lots> [pasta com os .pack do kit]
"""
from __future__ import annotations

import json
import struct
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
JOGO = Path("C:/Program Files (x86)/Steam/steamapps/common/ProjectZomboid/media/texturepacks")
CACHE = RAIZ / "saida" / "cache_imagens_jogo.json"


def nomes_pacote(pack: Path) -> set[str]:
    """Nomes das imagens de um .pack (formato PZPK do jogo), sem ler os PNG."""
    d = pack.read_bytes()
    pos = 0
    if d[:4] == b"PZPK":
        pos = 8
    (npag,) = struct.unpack_from("<i", d, pos); pos += 4
    nomes = set()
    for _ in range(npag):
        (n,) = struct.unpack_from("<i", d, pos); pos += 4 + n          # nome da página
        cnt, _mask = struct.unpack_from("<2i", d, pos); pos += 8
        for _ in range(cnt):
            (n,) = struct.unpack_from("<i", d, pos); pos += 4
            nomes.add(d[pos:pos + n].decode("latin-1")); pos += n + 32
        (tam,) = struct.unpack_from("<i", d, pos); pos += 4
        if tam == -1:                                              # PNG sem tamanho: vai até o IEND
            fim = d.index(b"IEND", pos) + 8
            pos = fim + 4 if d[fim:fim + 4] == b"\xef\xbe\xad\xde" else fim
        else:
            pos += tam
    return nomes


def imagens_jogo() -> set[str]:
    packs = sorted(JOGO.glob("*.pack"))
    chave = {p.name: p.stat().st_mtime for p in packs}
    if CACHE.exists():
        c = json.loads(CACHE.read_text(encoding="utf-8"))
        if c.get("chave") == chave:
            return set(c["nomes"])
    nomes = set()
    for p in packs:
        nomes |= nomes_pacote(p)
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    CACHE.write_text(json.dumps({"chave": chave, "nomes": sorted(nomes)}), encoding="utf-8")
    return nomes


def imagens_kit() -> set[str]:
    nomes = set()
    for p in (RAIZ / "kits" / "tiles").glob("*.json"):
        man = json.loads(p.read_text(encoding="utf-8"))
        if "folha" not in man or not p.with_suffix(".png").exists():
            continue
        from PIL import Image
        im = Image.open(p.with_suffix(".png")).convert("RGBA").getchannel("A")
        for n in range(len(man.get("pecas", []))):
            cel = im.crop(((n % 8) * 128, (n // 8) * 256, (n % 8) * 128 + 128, (n // 8) * 256 + 256))
            if cel.getbbox():
                nomes.add(f"{man['folha']}_{n}")
    # folhas só de 3D: a peça não tem arte no isométrico de propósito, o modelo está no pacote
    return nomes | _binds_kit()


def nomes_mapa(lots: Path) -> set[str]:
    nomes = set()
    for f in lots.glob("*.lotheader"):
        d = f.read_bytes()
        pos = 4 if d[:4] == b"LOTH" else 0
        pos += 4
        (n,) = struct.unpack_from("<i", d, pos); pos += 4
        for _ in range(n):
            fim = d.index(b"\n", pos)
            nomes.add(d[pos:fim].decode("latin-1")); pos = fim + 1
    return nomes


def sem_imagem(lots: Path) -> list[str]:
    usadas = nomes_mapa(lots)
    jogo, kit = imagens_jogo(), imagens_kit()
    return sorted(n for n in usadas if n not in (kit if n.startswith("rsb_") else jogo))


def _binds_kit() -> set[str]:
    nomes = set()
    for pac in (RAIZ / "kits" / "viewpoint").glob("*/pack.properties"):
        for linha in pac.read_text(encoding="utf-8", errors="replace").splitlines():
            k = linha.split("=", 1)[0].strip().removeprefix("bind.")
            if k.startswith("rsb_"):
                nomes.add(k)
    return nomes


def acabamento_sem_3d(lots: Path) -> list[str]:
    """Peças nossas usadas no mapa que aparecem no isométrico e somem no Viewpoint.

    Acabamento de parede (attachedW/attachedN) sem WallOverlay vira um objeto solto no quadrado; como
    as nossas folhas não estão no tileGeometry.txt do jogo, o Viewpoint não acha forma nenhuma e não
    desenha. Com WallOverlay o jogo gruda a peça na parede e o Viewpoint a pinta junto.
    Janelas (windowW/windowN) ficam de fora: o Viewpoint as monta sozinho.
    """
    usadas, binds = nomes_mapa(lots), _binds_kit()
    ruins = []
    for p in (RAIZ / "kits" / "tiles").glob("*.json"):
        man = json.loads(p.read_text(encoding="utf-8"))
        if "folha" not in man:
            continue
        for n, peca in enumerate(man.get("pecas", [])):
            nome = f"{man['folha']}_{n}"
            props = {x[0] for x in peca.get("props", [])}
            if nome not in usadas or nome in binds or not props & {"attachedW", "attachedN"}:
                continue
            if not props & {"WallOverlay", "windowW", "windowN", "WallW", "WallN", "WallNW", "WallSE", "WindowW",
                            "WindowN", "DoorWallW", "DoorWallN"}:
                ruins.append(nome)
    return sorted(ruins)


def main() -> int:
    ruins = sem_imagem(Path(sys.argv[1]))
    for n in ruins[:50]:
        print("sem imagem:", n)
    print(f"{len(ruins)} peças sem imagem")
    for n in acabamento_sem_3d(Path(sys.argv[1])):
        print("aviso, some no Viewpoint (attached sem WallOverlay):", n)
    return 1 if ruins else 0


if __name__ == "__main__":
    raise SystemExit(main())
