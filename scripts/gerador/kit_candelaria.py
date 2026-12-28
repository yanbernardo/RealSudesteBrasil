"""Kit Brasil, Igreja da Candelária (pedido do usuário, 04/12/2026: igreja entrável, como as do jogo).

Referências (pesquisa de 04/12/2026): fachada de cantaria clara (pedra aparelhada), duas torres e
cúpula de pedra cinza-clara; por dentro, paredes e colunas revestidas de mármores italianos de várias
cores (reforma neorrenascentista depois de 1878), piso de mármore e teto pintado.

O jogo já tem quase tudo para uma igreja (bancos, altar, púlpito, órgão, cruzes, estandartes, lustres
de cristal, arandelas, interruptores, janela de igreja em arco que abre, porta de igreja). Faltava:

Folhas em `kits/tiles/` (D-46 e D-47: filtro de estilo, paredes limpas):
- `rsb_paredes_candelaria_01` (parede, 8 peças por estilo, molde = parede da igreja do jogo,
  `location_community_church_small_01` 4-7 e 12-15: a janela tem o vão em arco onde cabe a janela de
  igreja do jogo que abre, `fixtures_windows_church` 18/19, e a porta tem o vão da porta de igreja,
  `location_community_church_small_01` 64/65):
  estilo 0 (peças 0-3, 8-11) = cantaria (blocos de pedra clara com juntas), parede externa;
  estilo 1 (4-7, 12-15) = mármore (barra de mármore vermelho até 1,1 m, filete dourado, mármore rosado
  com veios e faixa dourada no alto), parede interna;
  estilo 2 (16-19, 24-27) = cantaria com cornija no alto (último andar);
  estilo 3 (20-23, 28-31) = embasamento de pedra mais escura, só a faixa de baixo: acabamento
  ("exterior_wall_trim") que o BuildingEd põe por cima da parede externa só no térreo.
- `rsb_pisos_candelaria_01` (piso): mármore branco com losangos cinza (nave), mármore vermelho em
  placas (corredor central), mármore branco liso (sacristia e vestíbulo), xadrez diagonal preto e branco
  (capela-mor).

Uso: python -I -X utf8 kit_candelaria.py <pasta Tiles/2x> <kits/tiles>
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kit_botequim as kb  # noqa: E402
import kit_favela as kf  # noqa: E402
import texturas_favela as tf  # noqa: E402

PX_M = tf.PX_M
MOLDE = ("location_community_church_small_01", 4)     # parede lisa de igreja: 4-7 e 12-15


# ================================================================ paredes
def _veios(u, v, seed, escala=3, forca=2.2):
    """Veios de mármore: 0 longe, 1 em cima do veio (periódico em u)."""
    t = (u * escala + v * 1.7 + forca * tf.fbm(u, v, 3, 3, 5, seed)) * np.pi
    return np.clip(1 - np.abs(np.sin(t)) / 0.05, 0, 1)


def cantaria(seed=201, embasamento=True, cornija=True):
    """Blocos de pedra clara (2 por tile, fiadas de 45 cm, juntas desencontradas); com embasamento mais
    escuro embaixo e cornija no alto, ou só os blocos (andares de cima)."""
    U, Z = tf.grade_parede()
    m = Z / PX_M
    fiada = np.floor(m / 0.45).astype(np.int64)
    desloc = np.where(fiada % 2 == 1, 0.25, 0.0)
    gu = (U + desloc) * 2
    bloco = np.floor(gu).astype(np.int64) % 2
    tom = tf._h(bloco, fiada, seed)
    cor = np.array([214, 210, 199.0]) * (0.93 + 0.08 * tom)[..., None]
    cor = cor * (0.95 + 0.07 * tf.fbm(U, Z / 192, 4, 6, 4, seed + 1))[..., None]
    poro, _ = tf.pontos(U, Z / 192, 90, 260, 0.35, 0.3, seed + 2)
    cor = cor * (1 - 0.06 * poro)[..., None]
    h = 0.2 * poro
    fu = gu - np.floor(gu)
    fz = m / 0.45 - fiada
    jv = np.minimum(fu, 1 - fu) * 63 / 2 < 0.55
    jh = np.minimum(fz, 1 - fz) * 0.45 * PX_M < 0.6
    base = (m < 0.7) if embasamento else np.zeros_like(m, dtype=bool)
    junta = (jv | jh) & ~base
    cor = np.where(junta[..., None], np.array([150, 146, 138.0]), cor)
    h = np.where(junta, -0.9, h)
    # embasamento: pedra mais escura, sem juntas verticais, com chanfro no topo
    cor = np.where(base[..., None], np.array([172, 168, 160.0]) * (0.95 + 0.07 * tom)[..., None], cor)
    if embasamento:
        chanfro = np.abs(m - 0.7) < 0.03
        cor = np.where(chanfro[..., None], np.array([226, 222, 212.0]), cor)
        h = np.where(chanfro, 0.8, h)
    if cornija:                                 # cornija no alto (último andar)
        topo = m > 2.4
        cor = np.where(topo[..., None], np.array([226, 222, 212.0]) * (0.97 + 0.04 * tom)[..., None], cor)
        for z0 in (2.4, 2.62):
            h = np.where(np.abs(m - z0) < 0.025, 0.9, h)
            cor = np.where((np.abs(m - z0 + 0.03) < 0.02)[..., None], np.array([168, 164, 156.0]), cor)
    return cor, h


def marmore(seed=211):
    """Barra de mármore vermelho, filete dourado, mármore rosado com veios, faixa dourada no alto."""
    U, Z = tf.grade_parede()
    m = Z / PX_M
    v = Z / 192
    rosa = np.array([226, 206, 194.0]) * (0.95 + 0.06 * tf.fbm(U, v, 3, 4, 4, seed))[..., None]
    rosa = tf.mistura(rosa, np.array([176, 150, 140.0]), _veios(U, v, seed + 1) * 0.45)
    rosa = tf.mistura(rosa, np.array([240, 232, 224.0]), _veios(U, v, seed + 7, 2, 3.0) * 0.5)
    verm = np.array([138, 52, 46.0]) * (0.9 + 0.12 * tf.fbm(U, v, 4, 4, 4, seed + 2))[..., None]
    verm = tf.mistura(verm, np.array([214, 170, 150.0]), _veios(U, v, seed + 3, 4, 2.6) * 0.6)
    cor = np.where((m < 1.1)[..., None], verm, rosa)
    h = np.zeros_like(m)
    ouro = np.array([200, 162, 78.0])
    for z0, z1 in ((1.1, 1.16), (2.5, 2.6)):
        f = (m >= z0) & (m < z1)
        cor = np.where(f[..., None], ouro * (0.9 + 0.15 * tf.vn(U, v, 40, 80, seed + 4))[..., None], cor)
        h = np.where(f, 0.6, h)
    # rodapé escuro
    rod = m < 0.12
    cor = np.where(rod[..., None], np.array([70, 36, 34.0]), cor)
    h = np.where(rod, 0.4, h)
    return cor, h


# (chave, descrição, material, textura, tipo): "parede" ou "trim" (acabamento de parede externa do
# BuildingEd: só no térreo, por cima da parede; aqui o embasamento, recortado do resto)
ESTILOS = [("candelaria_cantaria", "Candelária: cantaria de pedra clara (fachada)", "Stone",
            lambda: cantaria(embasamento=False, cornija=False), "parede"),
           ("candelaria_marmore", "Candelária: mármore vermelho e rosado com filetes dourados (interior)", "Stone",
            marmore, "parede"),
           ("candelaria_cantaria_topo", "Candelária: cantaria com cornija (último andar)", "Stone",
            lambda: cantaria(embasamento=False, cornija=True), "parede"),
           ("candelaria_embasamento", "Candelária: embasamento de pedra (acabamento do térreo)", "Stone",
            lambda: cantaria(embasamento=True, cornija=False), "trim")]
ALTURA_TRIM = 0.72 * PX_M + 1          # px: até o chanfro do embasamento
# WallOverlay: o jogo gruda o acabamento na parede; sem ele o Viewpoint não o desenha (acabamento_sem_3d)
PROPS_TRIM = {"WallW": [["WallOverlay", ""], ["attachedW", ""]], "WallN": [["WallOverlay", ""], ["attachedN", ""]],
              "WallNW": [["WallOverlay", ""], ["attachedN", ""]],
              "WallSE": [["WallOverlay", ""], ["attachedSE", ""]], "WindowW": [["WallOverlay", ""], ["attachedW", ""]],
              "WindowN": [["WallOverlay", ""], ["attachedN", ""]], "DoorWallW": [["WallOverlay", ""], ["attachedW", ""]],
              "DoorWallN": [["WallOverlay", ""], ["attachedN", ""]]}


def _so_embaixo(peca: Image.Image, face: str) -> Image.Image:
    """Apaga o que fica acima do embasamento (mesma conta de altura do kit_favela.peca_parede_tex)."""
    a = np.array(peca)
    Y, X = np.mgrid[0:256, 0:128].astype(float) + 0.5
    zw = 192 + 32 * np.clip((65.5 - X) / 64, 0, 1) - Y
    zn = 192 + 32 * np.clip((X - 60.5) / 64, 0, 1) - Y
    oeste = np.full(X.shape, face == "W") if face in ("W", "N") else X < 63
    z = np.where(oeste, zw, zn)
    a[..., 3] = np.where(z < ALTURA_TRIM, a[..., 3], 0)
    return Image.fromarray(a, "RGBA")


def paredes(tiles2x: Path, saida: Path) -> dict:
    molde_im = Image.open(tiles2x / f"{MOLDE[0]}.png").convert("RGBA")
    base = MOLDE[1]
    w = kf._celula(molde_im, base)
    Lref = np.median(kf._lum(w)[w[..., 3] > 200])
    nome = "rsb_paredes_candelaria_01"
    linhas = ((len(ESTILOS) + 1) // 2) * 2
    folha = Image.new("RGBA", (1024, linhas * 256), (0, 0, 0, 0))
    pecas = [{"peca": f"{nome}_{i}", "props": []} for i in range(linhas * 8)]
    entradas = {}
    for k, (chave, desc, material, f, tipo) in enumerate(ESTILOS):
        texs = kb._iluminar(*f())
        b = (k // 2) * 16 + (k % 2) * 4          # 2 estilos por par de linhas (como o kit_botequim)
        papel = {}
        for off, face, prop in kf.PAPEIS:
            i = b + off
            im = kf.peca_parede_tex(kf._celula(molde_im, base + off), face, texs, Lref)
            if tipo == "trim":
                im = _so_embaixo(im, face)
            folha.alpha_composite(im, ((i % 8) * 128, (i // 8) * 256))
            papel[prop] = i
            if tipo == "trim":
                props = PROPS_TRIM[prop]
            elif prop.startswith("Wall"):
                props = [["MaterialType", material], [prop, ""], ["wall", ""]]
            else:
                props = [[prop, ""], ["wall", ""]]
            pecas[i] = {"peca": f"{nome}_{i}", "nome": f"{chave} {prop}", "descricao": desc, "props": props}
        nw = papel["WallNW"]
        if tipo != "trim":
            pecas[nw]["props"] = [["CornerNorthWall", f"{nome}_{papel['WallN']}"],
                                  ["CornerWestWall", f"{nome}_{papel['WallW']}"]] + pecas[nw]["props"]
        entradas[chave] = {"West": papel["WallW"], "North": papel["WallN"], "NorthWest": nw,
                           "SouthEast": papel["WallSE"], "WestWindow": papel["WindowW"],
                           "NorthWindow": papel["WindowN"], "WestDoor": papel["DoorWallW"],
                           "NorthDoor": papel["DoorWallN"]}
    return kf._gravar(folha, nome, "parede", pecas, saida,
                      {"exterior_walls": [entradas["candelaria_cantaria"], entradas["candelaria_cantaria_topo"]],
                       "interior_walls": [entradas["candelaria_marmore"], entradas["candelaria_cantaria"],
                                          entradas["candelaria_cantaria_topo"]],
                       "exterior_wall_trim": [entradas["candelaria_embasamento"]]})


# ================================================================ pisos
def _placas(n, S, T):
    gs, gt = S * n, T * n
    i, j = np.floor(gs), np.floor(gt)
    fs, ft = gs - i, gt - j
    borda = np.minimum(np.minimum(fs, 1 - fs), np.minimum(ft, 1 - ft)) * tf.PX_PISO / n
    return i, j, fs, ft, borda


def losangos(seed=221):
    """Mármore branco em placas de meio tile com losango cinza no meio."""
    S, T = tf.grade_piso()
    i, j, fs, ft, borda = _placas(2, S, T)
    branco = np.array([232, 229, 222.0]) * (0.96 + 0.05 * tf.fbm(S, T, 3, 3, 4, seed))[..., None]
    branco = tf.mistura(branco, np.array([190, 188, 186.0]), _veios(S, T, seed + 1, 2, 2.5) * 0.35)
    cinza = np.array([132, 134, 140.0]) * (0.92 + 0.1 * tf.fbm(S, T, 4, 4, 4, seed + 2))[..., None]
    d = np.maximum(np.abs(fs - 0.5), np.abs(ft - 0.5))   # quadrado na placa = losango na tela
    los = d < 0.24
    cor = np.where(los[..., None], cinza, branco)
    filete = np.abs(d - 0.24) < 0.018
    cor = np.where(filete[..., None], np.array([70, 70, 74.0]), cor)
    junta = borda < 0.45
    cor = np.where(junta[..., None], cor * 0.86, cor)
    return cor, np.where(junta, -0.5, 0.0)


def vermelho(seed=231):
    """Placas de mármore vermelho com veios claros (corredor central e altar)."""
    S, T = tf.grade_piso()
    i, j, fs, ft, borda = _placas(2, S, T)
    cor = np.array([142, 50, 44.0]) * (0.9 + 0.12 * tf.fbm(S, T, 3, 3, 4, seed))[..., None]
    cor = tf.mistura(cor, np.array([212, 170, 150.0]), _veios(S + 0.3 * j, T, seed + 1, 3, 2.4) * 0.55)
    junta = borda < 0.5
    cor = np.where(junta[..., None], np.array([214, 206, 196.0]), cor)
    return cor, np.where(junta, -0.4, 0.0)


def branco(seed=241):
    """Mármore branco liso em placas de meio tile."""
    S, T = tf.grade_piso()
    i, j, fs, ft, borda = _placas(2, S, T)
    cor = np.array([236, 233, 226.0]) * (0.95 + 0.05 * tf._h(i.astype(np.int64), j.astype(np.int64), seed))[..., None]
    cor = tf.mistura(cor, np.array([186, 184, 182.0]), _veios(S, T, seed + 1, 2, 2.8) * 0.3)
    junta = borda < 0.45
    cor = np.where(junta[..., None], cor * 0.85, cor)
    return cor, np.where(junta, -0.5, 0.0)


def xadrez_diagonal(seed=251):
    """Xadrez em diagonal de mármore preto e branco (capela-mor)."""
    S, T = tf.grade_piso()
    a, b = (S + T) * 2, (S - T) * 2
    preto = ((np.floor(a) + np.floor(b)) % 2) == 1
    cor = np.where(preto[..., None], np.array([46, 46, 50.0]), np.array([230, 228, 222.0]))
    cor = tf.mistura(cor, np.array([150, 150, 150.0]), _veios(S, T, seed, 2, 2.5) * 0.2)
    fa, fb = a - np.floor(a), b - np.floor(b)
    junta = np.minimum(np.minimum(fa, 1 - fa), np.minimum(fb, 1 - fb)) * tf.PX_PISO / 2.8 < 0.35
    cor = np.where(junta[..., None], np.array([120, 118, 114.0]), cor)
    return cor, np.where(junta, -0.4, 0.0)


PISOS = [("marmore_losangos", "Candelária: mármore branco com losangos cinza", losangos),
         ("marmore_vermelho", "Candelária: mármore vermelho em placas", vermelho),
         ("marmore_branco", "Candelária: mármore branco liso", branco),
         ("marmore_xadrez", "Candelária: xadrez diagonal de mármore preto e branco", xadrez_diagonal)]


def pisos(tiles2x: Path, saida: Path) -> dict:
    nome = "rsb_pisos_candelaria_01"
    folha = Image.new("RGBA", (1024, 256), (0, 0, 0, 0))
    pecas = []
    for n, (chave, desc, f) in enumerate(PISOS):
        folha.alpha_composite(kf.peca_piso(f(), tiles2x), ((n % 8) * 128, 0))
        pecas.append({"peca": f"{nome}_{n}", "nome": chave, "descricao": desc,
                      "props": [["MaterialType", "Stone"], ["diamondFloor", ""], ["solidfloor", ""]]})
    pecas += [{"peca": f"{nome}_{n}", "props": []} for n in range(len(PISOS), 8)]
    return kf._gravar(folha, nome, "piso", pecas, saida, {"floors": [{"Floor": i} for i in range(len(PISOS))]})


if __name__ == "__main__":
    tiles2x, saida = Path(sys.argv[1]), Path(sys.argv[2])
    print(json.dumps([paredes(tiles2x, saida), pisos(tiles2x, saida)], ensure_ascii=False))
