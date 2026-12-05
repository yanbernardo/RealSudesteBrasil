"""Kit Brasil, janelas de correr brasileiras (pedido do usuário, 04/12/2026: "nossas janelas
normalmente abrem para o lado").

Folha `rsb_janelas_casa_01` (janela), 8 peças por tipo, na mesma ordem da janela de madeira do jogo
(`fixtures_windows_01` 0-7), com as mesmas propriedades (abre, quebra, tira o vidro, cortina):
  +0 O fechada, +1 N fechada, +2 O aberta, +3 N aberta, +4 O quebrada, +5 N quebrada,
  +6 O sem vidro, +7 N sem vidro.
Tipos (linha da folha):
  0  janela de correr de alumínio natural, duas folhas de vidro (sala, cozinha);
  8  janela de correr de alumínio branco;
  16 janela de quarto com veneziana de correr branca (duas venezianas por fora, vidro por dentro);
  24 janela de correr de madeira com veneziana (casa antiga, subúrbio, favela).
Aberta = uma folha corre por trás da outra e metade do vão fica livre (não gira para dentro como a
americana). Cabe no vão da janela comum das paredes (Kit Brasil e jogo).

O modelo 3D do Viewpoint de cada peça sai pelo `kit_3d.py` (`janela_n`).

Uso: python -I -X utf8 kit_janelas_br.py <Tiles/2x> <newtiledefinitions.tiles> <kits/tiles>
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kit_ciep as kc  # noqa: E402
import kit_favela as kf  # noqa: E402
import kit_laje as kl  # noqa: E402
import kit_tiles  # noqa: E402

PX_M = kf.PX_M
NOME = "rsb_janelas_casa_01"
MOLDE = "fixtures_windows_01"           # janela de madeira do jogo: propriedades 0-7
TIPOS = {   # base: (nome, cor do caixilho, veneziana: cor ou None)
    0: ("correr aluminio", (176, 180, 186), None),
    8: ("correr aluminio branco", (238, 238, 234), None),
    16: ("quarto veneziana branca", (238, 238, 234), (232, 232, 226)),
    24: ("correr madeira veneziana", (118, 74, 42), (132, 84, 48)),
}
ESTADOS = ((0, "fechada"), (2, "aberta"), (4, "quebrada"), (6, "sem_vidro"))
K = 2.0                                  # a face voltada para a câmera recebe metade da luz: compensa


def desenho(face, base, estado, vao, seed=0, so_moldura=False):
    """Janela no vão comum (u0..u1 ao longo da parede, z0..z1 em px do molde)."""
    _nome, cor_cx, cor_ven = TIPOS[base]
    a, b, z0, z1 = vao
    za, zb = z0 / PX_M + 0.02, z1 / PX_M - 0.02
    m = (a + b) / 2
    c = kl.Cena()
    caix = np.array(cor_cx, float) * K

    def tex_vidro(A, B, _f):
        t = (B - za) / (zb - za)
        cor = np.array([128, 168, 190.0]) * (0.9 + 0.16 * t)[..., None]
        faixa = np.abs(((A * 1.6 + t * 0.8) % 0.9) - 0.3) < 0.06
        cor = np.where(faixa[..., None], np.array([210, 228, 236.0]), cor)
        return cor * K

    def cx(u0, u1, d0, d1, z0_, z1_, cor, brilho=0.5, tex=None):
        if u1 <= u0 or z1_ <= z0_:
            return
        if face == "N":
            c.caixa(u0, d0, z0_, u1, d1, z1_, cor, brilho=brilho, faces=("y1", "topo"), tex=tex)
        else:
            c.caixa(d0, u0, z0_, d1, u1, z1_, cor, brilho=brilho, faces=("x1", "topo"), tex=tex)

    def vidro(u0, u1, d, quebrado=False):
        if so_moldura:
            return
        if not quebrado:
            cx(u0, u1, d, d + 0.006, za, zb, None, 0.9, tex_vidro)
            return
        rnd = np.random.default_rng(seed)
        cu, cz = (u0 + u1) / 2, za + (zb - za) * (0.35 + 0.3 * rnd.random())
        passo = 0.025
        for uu in np.arange(u0, u1, passo):
            for zz in np.arange(za, zb, passo):
                ang = np.arctan2(zz - cz, (uu - cu) * 2.0)
                raio = 0.3 + 0.1 * np.sin(ang * 5 + seed) + 0.05 * np.sin(ang * 11)
                if np.hypot((uu - cu) * 2.2, (zz - cz) * 0.9) > raio:
                    cx(uu, min(uu + passo, u1), d, d + 0.006, zz, min(zz + passo, zb), None, 0.9, tex_vidro)

    def folha(u0, u1, d, com_vidro=True, quebrado=False):
        """Uma folha de correr: perfil em volta e vidro."""
        if com_vidro:
            vidro(u0 + 0.02, u1 - 0.02, d + 0.004, quebrado)
        for zz in (za, zb - 0.035):
            cx(u0, u1, d, d + 0.016, zz, zz + 0.035, caix)
        for uu in (u0, u1 - 0.025):
            cx(uu, uu + 0.025, d, d + 0.016, za, zb, caix)

    def veneziana(u0, u1, d):
        cv = np.array(cor_ven, float) * K
        sombra = cv * 0.72
        for uu in (u0, u1 - 0.03):
            cx(uu, uu + 0.03, d, d + 0.02, za, zb, cv)
        zz = za + 0.03
        while zz < zb - 0.03:
            cx(u0 + 0.03, u1 - 0.03, d, d + 0.012, zz, zz + 0.022, sombra)
            cx(u0 + 0.03, u1 - 0.03, d + 0.006, d + 0.02, zz + 0.022, zz + 0.04, cv)
            zz += 0.05
        cx(u0, u1, d, d + 0.02, za, za + 0.035, cv)
        cx(u0, u1, d, d + 0.02, zb - 0.035, zb, cv)

    # marco (batente) em volta do vão
    cx(a - 0.015, b + 0.015, 0.0, 0.045, za - 0.03, za + 0.01, caix)
    cx(a - 0.015, b + 0.015, 0.0, 0.045, zb - 0.01, zb + 0.03, caix)
    cx(a - 0.015, a + 0.01, 0.0, 0.045, za, zb, caix)
    cx(b - 0.01, b + 0.015, 0.0, 0.045, za, zb, caix)
    sv = estado == "sem_vidro"
    qb = estado == "quebrada"
    meio = 0.03                                         # as folhas se cruzam no meio
    if cor_ven is None:
        if estado == "aberta":                          # a folha da direita corre por trás da esquerda
            folha(a, m + meio, 0.006)
            folha(a + 0.01, m + meio + 0.01, 0.026)
        else:
            folha(a, m + meio, 0.006, not sv, qb)
            folha(m - meio, b, 0.026, not sv, qb)
    else:
        # vidro por dentro (fundo) e venezianas por fora (frente, lado da câmera: maior profundidade)
        if estado == "fechada":
            folha(a, m + meio, 0.0)
            folha(m - meio, b, 0.012)
            veneziana(a, m + meio, 0.03)
            veneziana(m - meio, b, 0.05)
        else:                                           # aberta, quebrada e sem vidro: metade direita livre
            folha(a, m + meio, 0.0, not sv, False)
            if qb:                                      # a outra folha de vidro ficou no vão, quebrada
                folha(m - meio, b, 0.012, True, True)
            elif not sv:
                folha(a + 0.01, m + meio + 0.01, 0.012)
            veneziana(a, m + meio, 0.03)
            veneziana(a + 0.01, m + meio + 0.01, 0.05)
    return c.render(sombra=0)


def janelas(defs: dict, vao, saida: Path) -> dict:
    linhas = len(TIPOS)
    img = Image.new("RGBA", (1024, linhas * 256), (0, 0, 0, 0))
    pecas = [{"peca": f"{NOME}_{i}", "props": []} for i in range(linhas * 8)]
    for base, (nome_t, _c, _v) in TIPOS.items():
        for desloc, estado in ESTADOS:
            for j, face in enumerate(("W", "N")):
                i = base + desloc + j
                d = kc.vidro_translucido(desenho(face, base, estado, vao, seed=i),
                                      desenho(face, base, estado, vao, seed=i, so_moldura=True))
                img.alpha_composite(d, ((i % 8) * 128, (i // 8) * 256))
                props = [[k, v] for k, v in (defs[MOLDE]["pecas"][desloc + j] or []) if k != "SnowTile"]
                props = [[k, "Correr" if k == "GroupName" else v] for k, v in props]
                pecas[i] = {"peca": f"{NOME}_{i}", "nome": f"janela {nome_t} {estado} {face}",
                            "descricao": f"janela brasileira ({nome_t}), {estado}, parede {face}", "props": props}
    return kf._gravar(img, NOME, "janela", pecas, saida, {})


if __name__ == "__main__":
    tiles2x, tdefs, saida = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    defs = {d["nome"]: d for d in kit_tiles.ler_definicoes(tdefs)}
    print(json.dumps(janelas(defs, kc._vao_padrao(tiles2x), saida), ensure_ascii=False))
