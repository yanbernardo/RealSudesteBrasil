"""Relevo visual do Viewpoint para um mapa RSB (Etapa 2.7, D-26, D-27, D-28).

Grava o arquivo de alturas que o addon "Real Sudeste Brasil - Relevo" (Java, ZombieBuddy,
ferramentas em addons/rsb_relevo/) entrega ao Viewpoint. Só visual: o jogo continua plano.

Como o Viewpoint guarda o relevo (Viewpoint 0.1.7, lido do Viewpoint.jar):
- uma grade de alturas em metros, um ponto a cada 4 quadrados, a partir do quadrado (0, 0) do
  mundo; o addon desloca a leitura para a origem do nosso arquivo (x0, y0), porque o nosso
  mapa fica longe do (0, 0) (perto de 69000, 65000);
- altura na tela, em quadrados = metros × "Height" (opção do Viewpoint, padrão 0,5) × 0,82;
- o chão sob a câmera é sempre a referência (altura 0): do mirante, a cidade fica lá embaixo.

Escala (D-27): 1:6,7 (decisão do usuário no 2º teste em jogo, 03/12/2026: o Height 0,75 com
a grade de 1:10). Um quadrado do jogo vale 1 m na vertical, então o Corcovado (~705 m) fica com
~106 quadrados. Com o "Height" no padrão (0,5), gravamos metros = altura real / 6,67 / (0,5 × 0,82).

Passos:
1. Lê o bloco do Copernicus DEM (GLO-30, 30 m por ponto) e amostra cada ponto da grade
   (tile -> lat/lon pela scripts/grade.py, D-02).
2. O DEM é de superfície (prédios e árvores entram na altura). Nas partes baixas da cidade
   (abaixo de `BAIXO` m), fica o menor valor da vizinhança de 3 × 3 pontos do DEM (~90 m):
   tira os prédios sem baixar os morros.
   Picos do kit ganham a altura real (o radar os achata).
3. Cidade (K58, 1º teste em jogo: ruas tortas e prédios inclinados nas subidas):
   a. suavização leve do chão onde há rua ou prédio (some aos poucos para dentro da mata);
   b. ruas (chão pavimentado no andar 0) com a altura média das ruas em volta: sem calombos e
      sem tombar de lado;
   c. fundações: cada prédio (cômodos do .lotheader) plano na altura mediana do seu chão;
      prédios encostados com desnível pequeno viram um patamar só;
   d. água do mapa baixa (K59): na altura da margem mais baixa, ou zero no mar aberto.
4. Marcos com plataforma (mirante do Cristo) ficam planos na altura do topo.
5. Bordas da grade descem até o nível do mar (fora do mapa não há nada para ficar de pé).
6. Favelas (K94): por último, só em volta das casas de favela (achadas pelas peças), quadras em
   patamares que sobem o morro e encosta em rampa atrás das casas; ruas e cidade não mudam.

Formato do arquivo (little-endian): b"RSBR", int32 versão (1), int32 x0, int32 y0 (quadrados,
múltiplos de 256), int32 largura, int32 altura (em pontos), float32 espaçamento (4),
int32 n + n bytes UTF-8 com o nome da pasta do mapa (map.info), e largura × altura float32
(metros, linha a linha, de norte para sul).

Uso: python -I -X utf8 relevo.py <pasta lots> <DEM .tif> <saída .bin> "<nome da pasta do mapa>"
     [--kit kits/cidades/rio_piloto.json] [--figura saida/relevo/rio.png]
"""
from __future__ import annotations

import argparse
import json
import struct
import sys
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
sys.path.insert(0, str(AQUI.parent))
import grade  # noqa: E402
from lots import CELL, CHUNK, CHUNKS, Celula  # noqa: E402

PASSO = 4                     # quadrados entre pontos (RELIEF_SPACING do Viewpoint)
QUADRADOS_POR_METRO = 0.82    # Tuning.reliefSquaresPerMetre (Viewpoint 0.1.7)
HEIGHT_PADRAO = 0.5           # ReliefRules.DEFAULTS.height
ESCALA = 10 / 1.5            # D-27 (03/12/2026, 2º teste): 1:6,7, o Height 0,75 de antes com o padrão 0,5
METROS_POR_TILE = 15         # D-01: escala do mapa (1 tile = 15 m)
BAIXO = 40.0                  # m reais: abaixo disto, prédios do DEM saem (passo 2)
PATAMAR_MAX = float("inf")   # m reais: prédios encostados sempre num patamar só (usuário, 03/12/2026:
                              # níveis diferentes tudo bem, casa torta não; com limite, o ponto dividido entortava)
BORDA = 16                    # pontos (64 quadrados): rampa até o mar nas bordas da grade


def metros_viewpoint(real_m: np.ndarray) -> np.ndarray:
    return real_m / ESCALA / (HEIGHT_PADRAO * QUADRADOS_POR_METRO)


# Teste "cidade na altura real" (pedido do usuário, 03/12/2026, só como teste separado; D-27 continua):
# a parte baixa (cidade) fica a 1:15, como o resto do mapa; os morros seguem a 1:6,7. A troca é pela
# altura (não pelo lugar), para não abrir valas: uma curva que só achata as alturas baixas e, para os
# topos não perderem altura, sobe um pouco mais rápido nas encostas.
CIDADE_REAL_NOS = (0.0, 30.0, 250.0, 400.0, 550.0)   # m reais (6º teste: subida no pé do morro mais gradual)


def cidade_real(z: np.ndarray) -> np.ndarray:
    """Achata a cidade (alturas baixas) para 1:15 e mantém os topos (acima de 550 m) iguais. A derivada
    da curva (nós em CIDADE_REAL_NOS) é k = 6,7/15 até 30 m, sobe devagar até 1 + e em 250 m, fica
    assim até 400 m e volta a 1 em 550 m; e é tal que a curva devolve 550 em 550 (tudo acima fica
    igual). Monotônica: o que era plano
    continua plano e nenhum ponto troca de lugar com outro na ordem das alturas."""
    k = ESCALA / METROS_POR_TILE
    a, b, c, d, f = CIDADE_REAL_NOS
    # integral da derivada até f = f  ->  e
    base = k * b + (c - b) * (k + 1) / 2 + (d - c) + (f - d)
    e = (f - base) / ((c - b) / 2 + (d - c) + (f - d) / 2)
    zs = np.linspace(0.0, f, 4001)
    der = np.interp(zs, [a, b, c, d, f], [k, k, 1 + e, 1 + e, 1.0])
    g = np.concatenate([[0.0], np.cumsum((der[1:] + der[:-1]) / 2 * np.diff(zs))])
    return np.where(z <= 0, z * k, np.where(z >= f, z, np.interp(z, zs, g))).astype(z.dtype)


def limites(lots: Path) -> tuple[int, int, int, int]:
    cel = [tuple(int(v) for v in p.stem.split("_")) for p in lots.glob("*.lotheader")]
    xs, ys = [c[0] for c in cel], [c[1] for c in cel]
    return min(xs) * CELL, min(ys) * CELL, (max(xs) + 1) * CELL, (max(ys) + 1) * CELL


BAIXADA = 70.0   # K63: m reais; abaixo disto o chão é achatado (o DEM mede o topo dos prédios)


def baixada(z: np.ndarray) -> np.ndarray:
    """K63 (4º teste: a Av. Atlântica ficava ~23 m reais acima da areia, uma rampa grande): o DEM é de
    superfície e, na orla e nas baixadas, mede o alto dos prédios (Copacabana ~25 m em vez de ~3 m).
    Abaixo de BAIXADA o chão é achatado com uma curva suave (3t³ - 2t⁴, t = altura / BAIXADA): 25 m
    viram ~7 m, 10 m viram ~1 m; em BAIXADA a curva encosta na reta (mesma altura e inclinação) e os
    morros acima ficam como estão."""
    t = np.clip(z / BAIXADA, 0, 1)
    return np.where(z < BAIXADA, BAIXADA * (3 * t ** 3 - 2 * t ** 4), z).astype(z.dtype)


ORLA_BASE = 1.5      # K63: m reais do chão na beira da água grande (mar, baía, lagoa)
ORLA_INCL = 0.03     # K63: subida máxima da planície a partir da água (m por m andado)
ORLA_ANCORA = 0.2    # K63: na planície da orla a rua fica presa ao chão (já liso)


def orla_baixa(z: np.ndarray, agua: np.ndarray, livre: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """K63: na planície da beira-mar (Copacabana, Botafogo, Flamengo, Lagoa) o chão não passa de
    ORLA_BASE + ORLA_INCL x distância até a água grande ou o chão no nível do mar (areia). A regra vale inteira até metade de BAIXADA
    e some aos poucos até BAIXADA, então o pé dos morros e os morros ficam como estão; os picos do
    kit (livre) também. Devolve também os pontos baixados (a rua ali segue o chão, já liso)."""
    rot, tam = _grupos(agua)
    grande = agua & (tam[rot] >= AGUA_GRANDE)
    # a praia em escala de jogo (D-40) fica onde o DEM ainda é mar (0 m): conta como beira
    beira = grande | (z <= 0.5)
    dist = np.full(z.shape, np.inf)
    dist[beira] = 0.0
    frente = beira.copy()
    passo = PASSO * grade.METROS_POR_TILE
    for k in range(1, 60):
        novo = _dilatar(frente, 1) & ~np.isfinite(dist)
        if not novo.any():
            break
        dist[novo] = k * passo
        frente = frente | novo
    teto = ORLA_BASE + ORLA_INCL * dist
    s = np.clip((BAIXADA - z) / (BAIXADA / 2), 0, 1)
    peso = s * s * (3 - 2 * s)
    novo_z = z - np.maximum(z - teto, 0) * peso
    orla = ~(grande | livre) & (peso > 0.5) & (z > teto)
    return np.where(grande | livre, z, novo_z).astype(z.dtype), orla


def blocos_dem(dem: Path, sul: float, norte: float, oeste: float, leste: float) -> tuple[dict, list[str]]:
    """Blocos do Copernicus GLO-30 (1° x 1°, nome pelo canto sudoeste) que cobrem a área: {(lat, lon):
    arquivo} dos que estão na pasta do 'dem' e a lista dos que faltam (bloco só de mar não existe no
    Copernicus: faltar não é erro, a altura fica 0)."""
    tem, falta = {}, []
    for la in range(int(np.floor(sul)), int(np.floor(norte)) + 1):
        for lo in range(int(np.floor(oeste)), int(np.floor(leste)) + 1):
            nome = (f"Copernicus_DSM_COG_10_{'N' if la >= 0 else 'S'}{abs(la):02d}_00_"
                    f"{'E' if lo >= 0 else 'W'}{abs(lo):03d}_00_DEM.tif")
            if (dem.parent / nome).exists():
                tem[la, lo] = dem.parent / nome
            else:
                falta.append(nome)
    return tem, falta


def amostrar_dem(dem: Path, x0: int, y0: int, w: int, h: int) -> np.ndarray:
    """Altura real (m) em cada ponto da grade; 0 fora dos blocos do DEM. Os blocos vizinhos que
    estiverem na mesma pasta do 'dem' entram sozinhos (o município do Rio passa de -23°)."""
    import rasterio
    xs = x0 + np.arange(w) * PASSO
    ys = y0 + np.arange(h) * PASSO
    gx, gy = np.meshgrid(xs, ys)
    e = gx.ravel() * grade.METROS_POR_TILE + grade.E0
    n = grade.N0 - gy.ravel() * grade.METROS_POR_TILE
    lon, lat = grade._volta.transform(e, n)
    lon, lat = np.asarray(lon), np.asarray(lat)
    from rasterio.windows import Window
    with rasterio.open(dem) as ds:
        tr = ds.transform
    col, lin = ~tr * (lon, lat)
    # janela na grade de pixels do bloco principal, que continua nos vizinhos (mesmo passo)
    c0, c1 = int(np.floor(col.min())) - 2, int(np.ceil(col.max())) + 3
    l0, l1 = int(np.floor(lin.min())) - 2, int(np.ceil(lin.max())) + 3
    z = np.full((l1 - l0, c1 - c0), np.nan, np.float32)     # nan = sem bloco
    tem, falta = blocos_dem(dem, float(lat.min()), float(lat.max()), float(lon.min()), float(lon.max()))
    if falta:
        print("relevo: blocos do DEM que não estão na pasta (mar ou altura 0):", falta, flush=True)
    for arq in {dem, *tem.values()}:
        with rasterio.open(arq) as ds:
            dc = round((ds.transform.c - tr.c) / tr.a)
            dl = round((ds.transform.f - tr.f) / tr.e)
            a0, a1 = max(c0, dc), min(c1, dc + ds.width)
            b0, b1 = max(l0, dl), min(l1, dl + ds.height)
            if a0 >= a1 or b0 >= b1:
                continue
            v = ds.read(1, window=Window(a0 - dc, b0 - dl, a1 - a0, b1 - b0)).astype(np.float32)
            if ds.nodata is not None:
                v[v == ds.nodata] = 0
            z[b0 - l0:b1 - l0, a0 - c0:a1 - c0] = v
    com = np.isfinite(z)
    z = np.where(com, np.maximum(z, 0), np.inf)
    # passo 2: prédios do DEM de superfície saem nas partes baixas (só pontos com dado contam)
    pad = np.pad(z, 1, mode="edge")
    viz = np.lib.stride_tricks.sliding_window_view(pad, (3, 3)).min(axis=(2, 3))
    z = np.where(viz < BAIXO, viz, z)
    z = baixada(np.where(com, z, 0).astype(np.float32))
    # bilinear (centro do pixel em +0,5); ponto sem os 4 vizinhos com dado fica em 0
    cx, cy = col - c0 - 0.5, lin - l0 - 0.5
    i, j = np.floor(cx).astype(int), np.floor(cy).astype(int)
    fx, fy = cx - i, cy - j
    v = (z[j, i] * (1 - fx) * (1 - fy) + z[j, i + 1] * fx * (1 - fy)
         + z[j + 1, i] * (1 - fx) * fy + z[j + 1, i + 1] * fx * fy)
    dentro = com[j, i] & com[j, i + 1] & com[j + 1, i] & com[j + 1, i + 1]
    return np.where(dentro, v, 0).reshape(h, w).astype(np.float32)


PREDIO = ("walls_", "floors_interior")
# chão pavimentado (asfalto, faixas, meio-fio, calçada, calçadão): o que conta como rua (K58)
RUA = ("blends_street_01", "floors_exterior_street_01", "street_trafficlines_01", "street_curbs_01",
       "d_streetcracks_1", "rsb_calcadao_01")
RUA_MIN = 4          # quadrados de rua (de 16) para o ponto contar como rua
AGUA = "blends_natural_02"   # chão de água (o primeiro nome do quadrado)
SIGMA_CIDADE = 2.0   # pontos: suavização leve do chão na cidade (passo 2b)
SIGMA_RUA = 2.5      # pontos: suavização ao longo das ruas (passo 3)


def _ler_predios(cab: Path) -> list[list[tuple[int, int, int, int]]]:
    """Retângulos (x, y, largura, altura; em quadrados da célula) de cada prédio do .lotheader:
    lista de cômodos com retângulos e, no fim, os prédios como listas de cômodos (formato B42)."""
    d = cab.read_bytes()
    pos = 8 if d[:4] == b"LOTH" else 4
    (n,) = struct.unpack_from("<i", d, pos)
    pos += 4
    for _ in range(n):
        pos = d.index(b"\n", pos) + 1
    pos += 16                                   # largura e altura do chunk, andar mínimo e máximo
    (nsalas,) = struct.unpack_from("<i", d, pos)
    pos += 4
    salas = []
    for _ in range(nsalas):
        pos = d.index(b"\n", pos) + 1
        _nivel, nret = struct.unpack_from("<2i", d, pos)
        pos += 8
        salas.append([struct.unpack_from("<4i", d, pos + 16 * r) for r in range(nret)])
        pos += 16 * nret
        (nobj,) = struct.unpack_from("<i", d, pos)
        pos += 4 + 12 * nobj
    (np_,) = struct.unpack_from("<i", d, pos)
    pos += 4
    saida = []
    for _ in range(np_):
        (nr,) = struct.unpack_from("<i", d, pos)
        ids = struct.unpack_from(f"<{nr}i", d, pos + 4)
        pos += 4 + 4 * nr
        saida.append([r for i in ids if 0 <= i < len(salas) for r in salas[i]])
    return saida


def predios(lots: Path, x0: int, y0: int, w: int, h: int) -> tuple[np.ndarray, list[np.ndarray]]:
    """Pontos de cada prédio: os quadrados dos cômodos (todos os andares) levados ao ponto mais
    perto e alargados em 1 ponto. Assim todo quadrado do prédio fica entre 4 pontos do mesmo prédio,
    e a fundação sai plana (a altura entre pontos é interpolada). Devolve a máscara e os prédios."""
    m = np.zeros((h, w), bool)
    lista = []
    for cab in lots.glob("*.lotheader"):
        cx, cy = (int(v) for v in cab.stem.split("_"))
        for rets in _ler_predios(cab):
            pts = set()
            for rx, ry, rw, rh in rets:
                for sx in range(cx * CELL + rx, cx * CELL + rx + rw):
                    for sy in range(cy * CELL + ry, cy * CELL + ry + rh):
                        pts.add(((sy - y0 + PASSO // 2) // PASSO, (sx - x0 + PASSO // 2) // PASSO))
            if not pts:
                continue
            a = np.array(sorted(pts))
            j0, i0 = a.min(0) - 1
            j1, i1 = a.max(0) + 2
            bloco = np.zeros((j1 - j0, i1 - i0), bool)
            bloco[a[:, 0] - j0, a[:, 1] - i0] = True
            pad = np.pad(bloco, 1)
            viz = np.lib.stride_tricks.sliding_window_view(pad, (3, 3)).any(axis=(2, 3))
            js, is_ = np.nonzero(viz)
            js, is_ = js + j0, is_ + i0
            ok = (js >= 0) & (js < h) & (is_ >= 0) & (is_ < w)
            if ok.any():
                p = np.stack([js[ok], is_[ok]], 1)
                lista.append(p)
                m[p[:, 0], p[:, 1]] = True
    return m, lista


def ruas(lots: Path, x0: int, y0: int, w: int, h: int) -> tuple[np.ndarray, np.ndarray]:
    """Pontos da grade com rua (ao menos RUA_MIN dos 16 quadrados do ponto com chão pavimentado
    no andar 0) e com água (metade ou mais dos quadrados com chão de água, como no calcadao.py)."""
    conta = np.zeros((h, w), np.int16)
    molhado = np.zeros((h, w), np.int16)
    for cab in lots.glob("*.lotheader"):
        cx, cy = (int(v) for v in cab.stem.split("_"))
        c = Celula(lots, cx, cy)
        if not c.cab.lo <= 0 <= c.cab.hi:
            continue
        eh = [n.startswith(RUA) for n in c.cab.nomes]
        ag = [n.startswith(AGUA) for n in c.cab.nomes]
        base = (0 - c.cab.lo) * CHUNK * CHUNK
        for i in range(c.pac.n):
            q = c.pac.pedaco(i)
            if q is None:
                continue
            gx0, gy0 = cx * CELL + (i // CHUNKS) * CHUNK, cy * CELL + (i % CHUNKS) * CHUNK
            for k in range(CHUNK * CHUNK):
                s = q[base + k]
                if s is None:
                    continue
                e_rua = any(eh[t] for t in s[1])
                e_agua = bool(s[1]) and ag[s[1][0]]
                if e_rua or e_agua:
                    px = (gx0 + k // CHUNK - x0 + PASSO // 2) // PASSO
                    py = (gy0 + k % CHUNK - y0 + PASSO // 2) // PASSO
                    if 0 <= px < w and 0 <= py < h:
                        conta[py, px] += e_rua
                        molhado[py, px] += e_agua
    return conta >= RUA_MIN, molhado >= PASSO * PASSO // 2


def _grupos(m: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Grupos ligados (4 vizinhos) de uma máscara: rótulo por ponto (0 = fora) e tamanho de cada um."""
    h, w = m.shape
    rot = np.zeros((h, w), np.int32)
    tam = [0]
    for j0, i0 in zip(*np.nonzero(m)):
        if rot[j0, i0]:
            continue
        n = len(tam)
        rot[j0, i0] = n
        pilha, c = [(j0, i0)], 0
        while pilha:
            j, i = pilha.pop()
            c += 1
            for jj, ii in ((j + 1, i), (j - 1, i), (j, i + 1), (j, i - 1)):
                if 0 <= jj < h and 0 <= ii < w and m[jj, ii] and not rot[jj, ii]:
                    rot[jj, ii] = n
                    pilha.append((jj, ii))
        tam.append(c)
    return rot, np.array(tam)


def areia_rampa(z: np.ndarray, agua: np.ndarray, fixo: np.ndarray, voltas: int = 400) -> np.ndarray:
    """K63 (4º teste: "da areia pro asfalto o relevo sobe bastante"): a praia em escala de jogo (D-40)
    fica onde o DEM ainda é mar (0 m) e a orla logo atrás fica 1 a 2 andares acima; o Viewpoint fazia
    a subida inteira num ponto só. A areia (chão em até 0,5 m que não é água, rua nem prédio) vira uma
    rampa lisa da água (0) até a orla: cada ponto de areia fica na média dos vizinhos, com a água e o
    resto presos (uma membrana esticada entre os dois)."""
    rot, tam = _grupos(agua)
    grande = agua & (tam[rot] >= AGUA_GRANDE)
    areia = ~agua & ~fixo & (z <= 0.5)
    if not areia.any():
        return z
    zz = np.where(grande, 0.0, z).astype(np.float64)
    for _ in range(voltas):
        p = np.pad(zz, 1, mode="edge")
        media = (p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:]) / 4
        zz = np.where(areia, media, zz)
    return np.where(areia, zz, z).astype(z.dtype)


AGUA_GRANDE = 200   # pontos: grupo de água maior que isto é mar, baía ou lagoa (fica em zero)


def agua_baixa(z: np.ndarray, agua: np.ndarray, raio: int = 3) -> np.ndarray:
    """K59: o DEM tem ilhas e pedras que o mapa não tem (ex.: a ilha ao sul da Praia Vermelha) e,
    na beira, o morro "vaza" para o mar; o Viewpoint levanta a água junto com o chão. Onde o mapa
    tem água: mar, baía e lagoas grandes ficam em zero (mesmo encostados num paredão); água pequena
    (lago, rio no alto, no futuro) fica na altura da margem mais baixa a até 'raio' pontos."""
    rot, tam = _grupos(agua)
    grande = agua & (tam[rot] >= AGUA_GRANDE)
    terra = np.where(agua, np.inf, z)
    p = np.pad(terra, raio, mode="constant", constant_values=np.inf)
    margem = np.lib.stride_tricks.sliding_window_view(p, (2 * raio + 1,) * 2).min(axis=(2, 3))
    margem = np.where(np.isfinite(margem), margem, 0.0)
    z = np.where(agua, np.minimum(z, margem), z)
    return np.where(grande, 0.0, z)


def _gauss(z: np.ndarray, sigma: float) -> np.ndarray:
    """Desfoque gaussiano separável (bordas repetidas)."""
    r = int(np.ceil(3 * sigma))
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    k /= k.sum()
    p = np.pad(z, r, mode="edge")
    p = np.apply_along_axis(lambda v: np.convolve(v, k, "valid"), 0, p)
    return np.apply_along_axis(lambda v: np.convolve(v, k, "valid"), 1, p)


def _dilatar(m: np.ndarray, n: int) -> np.ndarray:
    for _ in range(n):
        p = np.pad(m, 1)
        m = np.lib.stride_tricks.sliding_window_view(p, (3, 3)).any(axis=(2, 3))
    return m


def cidade_suave(z: np.ndarray, cidade: np.ndarray) -> np.ndarray:
    """Passo 2b (K58): o DEM de superfície deixa calombos (árvores, telhados) que, a 1:10, entortam
    ruas e prédios. Na cidade (ruas e prédios, mais 2 pontos), o chão é suavizado de leve; a
    suavização some aos poucos em 3 pontos para fora, e o morro de mata fica como está.
    K62: a média usa só pontos da cidade (antes, o morro ao lado entrava na média e levantava a
    rua da orla uns 40 m reais acima do mar, um paredão na praia)."""
    perto = cidade.astype(np.float32)
    peso = np.maximum(perto, _gauss(perto, 1.5) * 1.5).clip(0, 1)
    den = _gauss(perto, SIGMA_CIDADE)
    media = np.where(den > 1e-3, _gauss(z * perto, SIGMA_CIDADE) / np.maximum(den, 1e-3), z)
    return z + peso * (media - z)


INCL_CIDADE = 0.05    # K60: subida máxima do chão da cidade no jogo (quadrados por quadrado andado)
SIGMA_BASE = 8.0      # pontos: forma larga do terreno que a cidade acompanha
FAIXA = 4             # pontos: transição da cidade para a mata
LIVRE_RAIO = 100      # quadrados em volta de um marco com estacionamento: fora do limite (subida)


def zona_livre(shape: tuple[int, int], kit: dict, x0: int, y0: int, raio_marco: float = LIVRE_RAIO,
               parte_pico: float = 1.0) -> np.ndarray:
    """Pontos perto de um marco com estacionamento (Cristo: a Estrada das Paineiras e o
    estacionamento ficam no alto do morro de propósito) e dos picos do kit (raio_m: o mapa tem
    ruas no alto do Morro da Urca): a cidade ali não é aplainada e o morro fica inteiro."""
    h, w = shape
    gy, gx = np.mgrid[0:h, 0:w]
    livre = np.zeros(shape, bool)
    for m in kit.get("marcos") or []:
        if "centro_tiles" in m and m.get("estacionamento"):
            cx, cy = m["centro_tiles"]
            livre |= np.hypot(x0 + gx * PASSO - cx, y0 + gy * PASSO - cy) <= raio_marco
    for p in (kit.get("relevo") or {}).get("picos") or []:
        tx, ty = grade.latlon_para_tile_real(p["lat"], p["lon"])
        livre |= np.hypot(x0 + gx * PASSO - tx, y0 + gy * PASSO - ty) * grade.METROS_POR_TILE <= p["raio_m"] * parte_pico
    return livre


def cidade_plana(z: np.ndarray, cidade: np.ndarray, livre: np.ndarray, vezes: int = 4000) -> np.ndarray:
    """K60 (2º teste em jogo: ainda há ruas e casas tortas): a 1:15 a cidade se espalha pelas
    faixas de morro do terreno real. Como o próprio Viewpoint faz no mapa original (inclinação da
    cidade de no máximo 3%), o chão da cidade (ruas e prédios, fora da zona livre) vira uma
    superfície que acompanha só a forma larga do terreno (média gaussiana dos pontos da cidade) e
    nunca sobe mais que INCL_CIDADE no jogo (pares vizinhos que passam do limite se aproximam).
    A mata fica como está, com uma faixa de FAIXA pontos em que a diferença some aos poucos."""
    t = cidade & ~livre
    if not t.any():
        return z
    tf = t.astype(np.float32)
    base = _gauss(z * tf, SIGMA_BASE) / np.maximum(_gauss(tf, SIGMA_BASE), 1e-6)
    base = np.where(t, base, z).astype(np.float64)
    lim = INCL_CIDADE * PASSO * ESCALA          # metros reais por ponto
    for _ in range(vezes):
        mudou = False
        for eixo in (0, 1):
            a = [slice(None)] * 2
            b = [slice(None)] * 2
            a[eixo], b[eixo] = slice(1, None), slice(None, -1)
            a, b = tuple(a), tuple(b)
            d = base[a] - base[b]
            ex = np.where(t[a] & t[b], np.maximum(np.abs(d) - lim, 0), 0) * np.sign(d) / 2
            if np.abs(ex).max(initial=0) > 0.01:
                mudou = True
                base[a] -= ex
                base[b] += ex
        if not mudou:
            break
    delta = np.where(t, base - z, 0.0)
    num, den = _gauss(delta, 1.5), _gauss(tf, 1.5)
    espalhado = np.where(den > 1e-4, num / np.maximum(den, 1e-4), 0.0)
    peso = np.zeros(z.shape)
    anel = t.copy()
    for k in range(1, FAIXA + 1):
        novo = _dilatar(anel, 1)
        peso[novo & ~anel] = 1 - k / (FAIXA + 1)
        anel = novo
    return np.where(t, base, z + peso * espalhado).astype(np.float32)


RUA_ANCORA = 0.03   # K62: quanto a rua segue o terreno (menor = rua mais lisa, mais longe do terreno)
RUA_VEZES = 600
TAU_RUA = 5 * ESCALA   # K62: m reais (5 quadrados no jogo) de diferença que já separa duas ruas
FUNDACAO_VOLTAS = 4  # K62: voltas rua <-> fundação
FRENTE_PESO = 20.0    # K62: força com que a rua em frente fica na altura da fundação


def ruas_niveladas(z: np.ndarray, rua: np.ndarray, ancora: float = RUA_ANCORA, vezes: int = RUA_VEZES,
                   alvo: np.ndarray | None = None, peso_alvo: np.ndarray | None = None) -> np.ndarray:
    """Passo 3 (K58, K62): as ruas viram uma superfície lisa que segue o terreno de longe. Cada ponto
    de rua fica, aos poucos, com a média dos pontos de rua vizinhos (8 em volta), presa de leve à
    altura do terreno (peso 'ancora'). Como a média só corre pela rua, a rua sobe e desce o morro,
    mas os 1-3 pontos da largura ficam quase na mesma altura (sem tombar de lado) e sem calombos.
    Comprimento de alisamento ~ 1/raiz(ancora) pontos (0,03: ~6 pontos = 23 quadrados).
    Com 'alvo' e 'peso_alvo' (K62): a âncora de cada ponto passa a ser 'alvo' com esse peso (a rua
    em frente a um prédio presa à altura da fundação dele)."""
    r = rua.astype(np.float64)
    z0 = z.astype(np.float64)
    zz = z0.copy()
    ta = z0 if alvo is None else alvo.astype(np.float64)
    wa = np.full(z.shape, ancora) if peso_alvo is None else peso_alvo.astype(np.float64)
    viz = [(-1, -1, .5), (-1, 0, 1.), (-1, 1, .5), (0, -1, 1.), (0, 1, 1.), (1, -1, .5), (1, 0, 1.), (1, 1, .5)]
    H, W = z.shape

    def vizinho(a, dj, di, fora=0.0):
        p = np.pad(a, 1, constant_values=fora)
        return p[1 + dj:H + 1 + dj, 1 + di:W + 1 + di]
    # K62: dois pontos de rua com muita diferença no terreno (rua no alto do penhasco ao lado da
    # rua da praia) não se misturam: a ligação enfraquece com a diferença (TAU_RUA)
    lig = [w * vizinho(r, dj, di) * np.exp(-((vizinho(z0, dj, di, np.nan) - z0) / TAU_RUA) ** 2)
           for dj, di, w in viz]
    lig = [np.nan_to_num(l) for l in lig]
    peso = sum(lig)
    for _ in range(vezes):
        soma = sum(l * vizinho(zz, dj, di) for l, (dj, di, _w) in zip(lig, viz))
        zz = np.where(rua, (wa * ta + soma) / (wa + peso), z0)
    return zz.astype(z.dtype)


def fundacoes(z: np.ndarray, lista: list[np.ndarray], rua: np.ndarray | None = None,
              frente: np.ndarray | None = None) -> tuple[np.ndarray, int, int]:
    """Passo 4 (K58, K60, K62; como as "pads" do Viewpoint): cada prédio fica plano. Prédios que se
    tocam formam um grupo, sempre num patamar só (usuário, 03/12/2026: níveis diferentes pode, casa
    torta não). K62: os pontos de rua nunca entram na fundação (a casa puxava metade da rua para a
    altura dela e a rua tombava ou quebrava); o grupo que dá para uma rua fica na altura média da rua
    em frente (os pontos de rua que ele toca), e o grupo sem rua, na mediana do seu chão."""
    z = z.copy()
    if rua is None:
        rua = np.zeros(z.shape, bool)
    pads = [p[~rua[p[:, 0], p[:, 1]]] for p in lista]
    frentes = [p[rua[p[:, 0], p[:, 1]]] for p in lista]
    dono = {}
    pai = list(range(len(lista)))

    def raiz(a):
        while pai[a] != a:
            pai[a] = pai[pai[a]]
            a = pai[a]
        return a
    for n, p in enumerate(pads):
        for j, i in map(tuple, p):
            o = dono.setdefault((j, i), n)
            if o != n:
                pai[raiz(o)] = raiz(n)
    grupos: dict[int, list[int]] = {}
    for n in range(len(lista)):
        grupos.setdefault(raiz(n), []).append(n)
    planos = 0
    frente_soma = np.zeros(z.shape)
    frente_conta = np.zeros(z.shape)
    for membros in grupos.values():
        fr = {tuple(q) for n in membros for q in frentes[n]}
        chao = np.concatenate([pads[n] for n in membros])
        if not len(chao):
            continue
        if fr:
            f = np.array(sorted(fr))
            alvo = float(np.mean(z[f[:, 0], f[:, 1]]))
        else:
            alvo = float(np.median(z[chao[:, 0], chao[:, 1]]))
        z[chao[:, 0], chao[:, 1]] = alvo
        planos += 1
        if fr:
            frente_soma[f[:, 0], f[:, 1]] += alvo
            frente_conta[f[:, 0], f[:, 1]] += 1
    if frente is not None:
        frente[:] = np.where(frente_conta > 0, frente_soma / np.maximum(frente_conta, 1), np.nan)
    return z, len(grupos), planos


FAVELA_PECAS = ("rsb_pisos_favela_01", "rsb_paredes_favela_01")   # K94: prédio com estas peças = favela
FAVELA_BECO = 0.5      # K94: subida máxima (quadrado por quadrado) dos becos entre duas quadras (escadaria)
FAVELA_ENCOSTA = 1.5   # K94: subida máxima do morro cortado em volta da favela (56°, como a encosta natural)
FAVELA_VOLTA = 10      # K94: pontos (40 quadrados) em volta das casas em que o morro pode ser cortado
FAVELA_MARCO = 48      # K94: quadrados em volta de um marco (mirante, trilha) em que o morro não é cortado
FAVELA_PICO = 0.5      # K94: idem nos picos do kit (parte do raio_m)
FAVELA_PERTO = 6       # K94: pontos; até aqui duas quadras são vizinhas (vale FAVELA_BECO)


def apoios(lots: Path, x0: int, y0: int, w: int, h: int) -> tuple[list[np.ndarray], list[bool]]:
    """K94: apoio exato de cada prédio (os 4 cantos de toda célula da grade que os cômodos tocam: com
    esses pontos na mesma altura o prédio fica reto) e se é de favela (piso ou parede da favela no andar
    0). Na mesma ordem de predios()."""
    pontos, favela = [], []
    for cab in lots.glob("*.lotheader"):
        cx, cy = (int(v) for v in cab.stem.split("_"))
        lista = [r for r in _ler_predios(cab) if r]
        if not lista:
            continue
        c = Celula(lots, cx, cy)
        fav = {n for n, nome in enumerate(c.cab.nomes) if nome.startswith(FAVELA_PECAS)}
        base = (0 - c.cab.lo) * CHUNK * CHUNK
        for rets in lista:
            pts: set[tuple[int, int]] = set()
            eh = False
            for rx, ry, rw, rh in rets:
                a, b = cx * CELL + rx - x0, cy * CELL + ry - y0
                for i in range(a // PASSO, (a + rw - 1) // PASSO + 2):
                    for j in range(b // PASSO, (b + rh - 1) // PASSO + 2):
                        if 0 <= i < w and 0 <= j < h:
                            pts.add((j, i))
                if eh or not fav:
                    continue
                for sx in range(max(rx, 0), min(rx + rw, CELL)):
                    for sy in range(max(ry, 0), min(ry + rh, CELL)):
                        q = c.pac.pedaco((sx // CHUNK) * CHUNKS + sy // CHUNK)
                        s = q[base + (sx % CHUNK) * CHUNK + sy % CHUNK] if q is not None else None
                        eh = eh or bool(s and fav.intersection(s[1]))
            pontos.append(np.array(sorted(pts), dtype=int).reshape(-1, 2))
            favela.append(eh)
    return pontos, favela


def _custo(d: np.ndarray) -> np.ndarray:
    """Desnível máximo (quadrados) entre duas quadras a d pontos: beco até FAVELA_PERTO, encosta depois."""
    return PASSO * (FAVELA_BECO * np.minimum(d, FAVELA_PERTO) + FAVELA_ENCOSTA * np.maximum(d - FAVELA_PERTO, 0))


def favela_patamares(q: np.ndarray, terreno: np.ndarray, pontos: list[np.ndarray], favela: list[bool],
                     fixo: np.ndarray, protegido: np.ndarray,
                     so_cortar: np.ndarray) -> tuple[np.ndarray, dict]:
    """K94: a favela sobe o morro em patamares. O passo das fundações junta num patamar só todo prédio a
    menos de ~3 pontos de outro: a favela inteira virava uma chapa na altura da rua de baixo, com um
    paredão de até 31 quadrados num ponto (4 quadrados) atrás das casas.
    'q' = alturas finais (quadrados, já na versão escolhida); 'terreno' = o morro antes das fundações, na
    mesma escala; 'fixo' = o que já foi aprovado e não muda (ruas, prédios da cidade, água, marcos,
    fundo dos túneis); 'protegido' = outros pontos que também não mudam; 'so_cortar' = paredes dos
    cortes de túnel (podem baixar, nunca subir). Só mudam pontos soltos a até
    FAVELA_VOLTA das casas de favela:
    1. quadras cujo apoio exato se toca ficam num patamar só (duas alturas numa mesma célula de 4 x 4
       entortariam as casas); patamar que toca rua ou prédio da cidade fica na altura de hoje;
    2. os outros patamares vão para a altura do morro embaixo deles, sem passar de FAVELA_BECO de subida
       até a rua, o prédio ou o patamar vizinho;
    3. o chão solto volta a ser o morro, cortado (ou aterrado) em rampa a partir das casas."""
    h, w = q.shape
    casas = [p for p, f in zip(pontos, favela) if f and len(p)]
    if not casas:
        return q, {"quadras": 0}
    pai = list(range(len(casas)))

    def raiz(a):
        while pai[a] != a:
            pai[a] = pai[pai[a]]
            a = pai[a]
        return a
    dono: dict[tuple[int, int], int] = {}
    for n, p in enumerate(casas):
        for pt in map(tuple, p):
            o = dono.setdefault(pt, n)
            if o != n:
                pai[raiz(o)] = raiz(n)
    grupos: dict[int, set] = {}
    for n, p in enumerate(casas):
        grupos.setdefault(raiz(n), set()).update(map(tuple, p))
    gs = [np.array(sorted(g)) for g in grupos.values()]
    nao = fixo | protegido
    alcance = FAVELA_VOLTA + 2

    def janela(p):
        j0, i0 = np.maximum(p.min(0) - alcance, 0)
        j1, i1 = np.minimum(p.max(0) + alcance + 1, (h, w))
        return slice(j0, j1), slice(i0, i1)
    jan, dist = [], []
    for p in gs:
        jl = janela(p)
        m = np.zeros((jl[0].stop - jl[0].start, jl[1].stop - jl[1].start), bool)
        m[p[:, 0] - jl[0].start, p[:, 1] - jl[1].start] = True
        jan.append(jl)
        dist.append(_distancia(m, alcance))

    def ate(n, p):                      # distância (pontos) do patamar n ao conjunto p
        jl = jan[n]
        ok = (p[:, 0] >= jl[0].start) & (p[:, 0] < jl[0].stop) & (p[:, 1] >= jl[1].start) & (p[:, 1] < jl[1].stop)
        return dist[n][p[ok, 0] - jl[0].start, p[ok, 1] - jl[1].start].min() if ok.any() else np.inf
    # 1 e 2: alturas dos patamares
    preso = np.array([bool(fixo[p[:, 0], p[:, 1]].any()) for p in gs])
    nivel = np.zeros(len(gs))
    for n, p in enumerate(gs):
        if preso[n]:
            solto = ~fixo[p[:, 0], p[:, 1]]
            v = q[p[:, 0], p[:, 1]]
            nivel[n] = float(np.median(v[solto] if solto.any() else v))
            continue
        d = dist[n]
        perto = fixo[jan[n]] & np.isfinite(d)
        c = _custo(d[perto])
        v = q[jan[n]][perto]
        baixo, alto = (v - c).max(initial=-np.inf), (v + c).min(initial=np.inf)
        alvo = float(np.median(terreno[p[:, 0], p[:, 1]]))
        nivel[n] = (baixo + alto) / 2 if baixo > alto else min(max(alvo, baixo), alto)
    viz = [(n, k, float(_custo(np.array(ate(n, gs[k]))))) for n in range(len(gs)) for k in range(len(gs))
           if k != n and np.isfinite(ate(n, gs[k]))]
    for n, k, c in viz:                 # patamar solto nunca abaixo do que um vizinho preso deixa
        if preso[k] and not preso[n]:
            nivel[n] = max(nivel[n], nivel[k] - c)
    for _ in range(len(gs)):
        antes = nivel.copy()
        for n, k, c in viz:
            if not preso[n]:
                nivel[n] = min(nivel[n], nivel[k] + c)
        if np.array_equal(antes, nivel):
            break
    # 3: chão solto
    casa = np.zeros(q.shape, bool)
    for p in gs:
        casa[p[:, 0], p[:, 1]] = True
    velho = np.zeros(q.shape, bool)     # chão solto que a fundação antiga tinha aplainado
    velho[_dilatar(casa, 2)] = True
    velho &= (np.abs(q - terreno) > 1e-3) & ~nao
    base = np.where(velho, terreno, q).astype(np.float64)
    teto, piso = np.full(q.shape, np.inf), np.full(q.shape, -np.inf)
    for n, p in enumerate(gs):
        c = FAVELA_ENCOSTA * PASSO * dist[n]
        teto[jan[n]] = np.minimum(teto[jan[n]], nivel[n] + c)
        piso[jan[n]] = np.maximum(piso[jan[n]], np.where(np.isfinite(c), nivel[n] - c, -np.inf))
    # o chão que volta a ser morro também não faz paredão na beira da rua nem dos prédios da cidade
    for j, i in zip(*np.nonzero(velho)):
        a, b = slice(max(j - 6, 0), j + 7), slice(max(i - 6, 0), i + 7)
        f = nao[a, b]
        if f.any():
            jj, ii = np.nonzero(f)
            c = FAVELA_ENCOSTA * PASSO * np.hypot(jj + a.start - j, ii + b.start - i)
            v = q[a, b][f]
            teto[j, i] = min(teto[j, i], float((v + c).min()))
            piso[j, i] = max(piso[j, i], float((v - c).max()))
    teto = np.where(so_cortar, np.minimum(teto, q), teto)
    area = _dilatar(casa, FAVELA_VOLTA) & ~nao & ~casa
    piso = np.minimum(piso, teto)
    novo = np.where(area, np.clip(base, piso, teto), q)
    for n, p in enumerate(gs):
        s = p[~fixo[p[:, 0], p[:, 1]]]
        novo[s[:, 0], s[:, 1]] = nivel[n]
    # becos e beiras: o chão solto encostado nas casas é alisado (média dos vizinhos), dentro dos limites
    beco = _dilatar(casa, 1) & area
    for _ in range(60):
        p = np.pad(novo, 1, mode="edge")
        media = (p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:]) / 4
        novo = np.where(beco, np.clip(media, piso, teto), novo)
    saida = novo.astype(q.dtype)
    return saida, {"quadras": len(casas), "patamares": len(gs), "presos_na_rua": int(preso.sum()),
                   "niveis": sorted(round(float(v), 1) for v in nivel),
                   "pontos_mudados": int((np.abs(saida - q) > 1e-3).sum())}


def picos(z: np.ndarray, kit: dict, x0: int, y0: int) -> list[dict]:
    """O DEM de radar achata os morros íngremes (Corcovado 632 m em vez de ~704; Pão de Açúcar
    329 em vez de 396). Cada pico de "relevo.picos" no kit ganha uma lombada suave (gaussiana,
    sigma = raio_m / 2) somada no ponto do cume, que leva o cume à altura real. Sem "fixo", o
    cume vai para o ponto mais alto do DEM a até raio_m do lat/lon dado; com "fixo" (Corcovado:
    o Cristo), fica no lat/lon. Nada perto do pico passa da altura real."""
    feitos = []
    h, w = z.shape
    gy, gx = np.mgrid[0:h, 0:w]
    m_ponto = PASSO * grade.METROS_POR_TILE
    for p in (kit.get("relevo") or {}).get("picos") or []:
        tx, ty = grade.latlon_para_tile_real(p["lat"], p["lon"])
        px, py = (tx - x0) / PASSO, (ty - y0) / PASSO
        if not (0 <= px < w and 0 <= py < h):
            continue
        d = np.hypot(gx - px, gy - py) * m_ponto
        if not p.get("fixo"):
            perto = np.where(d <= p["raio_m"], z, -1)
            py, px = np.unravel_index(int(perto.argmax()), z.shape)
            d = np.hypot(gx - px, gy - py) * m_ponto
        antes = float(z[int(round(py)), int(round(px))])
        alt = float(p["altura_m"])
        if alt > antes:
            z += (alt - antes) * np.exp(-(d / (p["raio_m"] / 2)) ** 2)
            perto = d <= p["raio_m"] * 1.5
            z[perto] = np.minimum(z[perto], alt)
        topo = p.get("topo_raio_m")
        if topo:
            # 7º teste ("a ponta ainda está muito fina"): o topo vira uma cúpula de raio topo_raio_m, que
            # desce só 35% do raio na borda (o resto da encosta vem do encosta_max abaixo)
            cupula = alt - 0.35 * topo * (d / topo) ** 2
            perto = d <= 1.6 * topo
            z[perto] = np.maximum(z[perto], np.minimum(cupula[perto], alt))
        inc = p.get("encosta_max")
        if inc:
            # 6º teste ("o Pão de Açúcar está bem fino"): com a altura a 1:6,7 e o chão a 1:15, o morro
            # fica 2,25 vezes mais fino que o real. As encostas ficam no máximo 'encosta_max' (m de
            # queda por m andado): o cume continua na mesma altura e o corpo engrossa. Só perto do pico
            # (até 1,5 raio_m, sumindo aos poucos na última meia volta).
            dd = z.copy()
            for _ in range(int(p["raio_m"] * 1.5 / m_ponto) + 1):
                n = dd.copy()
                for dj, di, c in ((0, 1, 1.0), (0, -1, 1.0), (1, 0, 1.0), (-1, 0, 1.0),
                                  (1, 1, 1.4142), (1, -1, 1.4142), (-1, 1, 1.4142), (-1, -1, 1.4142)):
                    s = np.full(dd.shape, -np.inf, dtype=np.float64)
                    s[max(dj, 0):h + min(dj, 0), max(di, 0):w + min(di, 0)] =                         dd[max(-dj, 0):h + min(-dj, 0), max(-di, 0):w + min(-di, 0)]
                    n = np.maximum(n, s - inc * c * m_ponto)
                dd = n
            peso = np.clip((1.5 * p["raio_m"] - d) / (0.5 * p["raio_m"]), 0, 1)
            z += (peso * np.maximum(dd - z, 0)).astype(z.dtype)
        feitos.append({"pico": p["nome"], "dem_m": round(antes), "real_m": p["altura_m"],
                       "ponto": [int(x0 + px * PASSO), int(y0 + py * PASSO)]})
    return feitos


ENCOSTA = 1.0   # m de queda por m de distância em volta de um mirante (45° reais)


ANDAR_QUADRADOS = 6 ** 0.5   # altura de 1 andar em quadrados no Viewpoint (SQRT6)
SPLIT_LONGE = 32   # K61: o Viewpoint 0.1.7 apoia as caixas de longe num relevo lido a cada 32 quadrados
#                    (FarRelief.SPLIT, reliefCoarse em far.vert), alinhado ao quadrado (0, 0) do mundo


def longe_elevar(real: np.ndarray, kit: dict, x0: int, y0: int, raio: int = 12) -> dict:
    """K61 (5º teste: o Cristo não aparece de longe): as caixas do mundo distante sobem pelo relevo
    grosso (pontos a cada SPLIT_LONGE quadrados). No topo do Corcovado ele fica bem abaixo do relevo
    de verdade, e a coluna do Cristo ficava enterrada no morro. Devolve, por folha de marco
    ("modelo") e por quadrado ("dx,dy" a partir do centro), quantos andares somar à coluna para o
    topo dela passar do relevo de verdade (os 4 cantos do quadrado)."""
    q = real / ESCALA
    h, w = q.shape

    def no(xa: int, ya: int) -> float:
        i, j = (xa - x0) // PASSO, (ya - y0) // PASSO
        return float(q[min(max(j, 0), h - 1), min(max(i, 0), w - 1)])

    def grosso(x: float, y: float) -> float:
        gx, gy = x / SPLIT_LONGE, y / SPLIT_LONGE
        ix, iy = int(np.floor(gx)), int(np.floor(gy))
        fx, fy = gx - ix, gy - iy
        a = [no((ix + dx) * SPLIT_LONGE, (iy + dy) * SPLIT_LONGE) for dy in (0, 1) for dx in (0, 1)]
        return (a[0] * (1 - fx) + a[1] * fx) * (1 - fy) + (a[2] * (1 - fx) + a[3] * fx) * fy

    def fino(x: float, y: float) -> float:
        gx, gy = (x - x0) / PASSO, (y - y0) / PASSO
        ix, iy = int(np.floor(gx)), int(np.floor(gy))
        fx, fy = gx - ix, gy - iy
        a = [float(q[min(max(iy + dy, 0), h - 1), min(max(ix + dx, 0), w - 1)]) for dy in (0, 1) for dx in (0, 1)]
        return (a[0] * (1 - fx) + a[1] * fx) * (1 - fy) + (a[2] * (1 - fx) + a[3] * fx) * fy

    saida = {}
    for m in kit.get("marcos") or []:
        if not m.get("modelo") or "centro_tiles" not in m or m.get("tipo") == "cenario":
            continue
        cx, cy = m["centro_tiles"]
        por = {}
        for dy in range(-raio, raio + 1):
            for dx in range(-raio, raio + 1):
                falta = max(fino(cx + dx + a, cy + dy + b) - grosso(cx + dx + a, cy + dy + b)
                            for a in (0, 1) for b in (0, 1))
                # o relevo do Viewpoint sobe em andares: 1 andar = SQRT6 quadrados (FarRelief.Lift:
                # levels = Height * reliefSquaresPerMetre / 2,449); no 6º teste somava quadrados
                por[f"{dx},{dy}"] = round(max(falta, 0.0) / ANDAR_QUADRADOS + 0.5, 2)
        saida[m["modelo"]] = por
    return saida


TUNEL_LARGURA = 12   # K66: tiles do fundo do corte em volta do traçado (a pista do túnel tem 10)
TUNEL_BUSCA = 40     # K66: tiles do traçado em que a rua compilada ainda conta como a do túnel (6º teste: 24;
                     # 7º teste: 40, para pegar a rua sem nome que sai da boca do Zuzu Angel e subia o morro)
TUNEL_PAREDE = 1.0   # K66 (6º teste): m reais de subida por m reais andados nas paredes do corte (45°;
                     # 63° deixava a parede em serrote na grade de 4 tiles)


def _distancia(m: np.ndarray, passos: int) -> np.ndarray:
    """Distância (em pontos da grade, chanfro 8 vizinhos) até a máscara, até 'passos' pontos."""
    d = np.where(m, 0.0, np.inf)
    for _ in range(passos):
        n = d.copy()
        for dj, di, c in ((0, 1, 1.0), (0, -1, 1.0), (1, 0, 1.0), (-1, 0, 1.0),
                          (1, 1, 1.4142), (1, -1, 1.4142), (-1, 1, 1.4142), (-1, -1, 1.4142)):
            s = np.full(d.shape, np.inf)
            s[max(dj, 0):d.shape[0] + min(dj, 0), max(di, 0):d.shape[1] + min(di, 0)] =                 d[max(-dj, 0):d.shape[0] + min(-dj, 0), max(-di, 0):d.shape[1] + min(-di, 0)]
            n = np.minimum(n, s + c)
        if np.array_equal(n, d):
            break
        d = n
    return d


def _cadeias(tuneis: list[dict]) -> list[list[tuple[float, float]]]:
    """Junta os pedaços de um mesmo túnel (mesmo nome) que se tocam numa linha só."""
    por_nome: dict[str, list[list[tuple[float, float]]]] = {}
    for t in tuneis:
        por_nome.setdefault(t["nome"], []).append([tuple(c) for c in t["coords"]])
    saida = []
    for pecas in por_nome.values():
        pecas = [list(p) for p in pecas if len(p) >= 2]
        while pecas:
            c = pecas.pop()
            mudou = True
            while mudou:
                mudou = False
                for p in pecas:
                    for a, b in ((c[-1], p[0]), (c[-1], p[-1]), (c[0], p[-1]), (c[0], p[0])):
                        if np.hypot(a[0] - b[0], a[1] - b[1]) <= 3:
                            pecas.remove(p)
                            if a is c[-1]:
                                c = c + (p[1:] if b is p[0] else p[::-1][1:])
                            else:
                                c = (p[:-1] if b is p[-1] else p[::-1][:-1]) + c
                            mudou = True
                            break
                    if mudou:
                        break
            saida.append(c)
    return saida


def tuneis_corte(z: np.ndarray, rua: np.ndarray, tuneis: list[dict], livre: np.ndarray,
                 x0: int, y0: int) -> tuple[np.ndarray, int]:
    """K66 (5º teste: o Túnel Zuzu Angel virou uma parede): no mapa o túnel é uma rua na superfície
    (o jogo não tem túnel) e o relevo a fazia subir o morro inteiro. O relevo do Viewpoint é uma
    grade de alturas (sem nada por cima da rua), então o túnel vira um corte no morro: a rua vai em
    linha reta, na altura, de uma boca do túnel à outra (a altura das ruas logo depois de cada
    boca), e dos lados o morro desce em paredões (TUNEL_PAREDE) até o fundo do corte. Os picos e os
    marcos (livre) não são cortados."""
    h, w = z.shape
    gy, gx = np.mgrid[0:h, 0:w]
    px = x0 + gx * PASSO
    py = y0 + gy * PASSO
    z = z.copy()
    feitos = 0
    for c in _cadeias(tuneis):
        pts = np.array(c, dtype=np.float64)
        seg = np.diff(pts, axis=0)
        comp = np.hypot(seg[:, 0], seg[:, 1])
        if comp.sum() < 8:
            continue
        acum = np.concatenate([[0.0], np.cumsum(comp)])
        # distância de cada ponto da grade à linha e a posição ao longo dela
        dist = np.full(z.shape, np.inf)
        s = np.zeros(z.shape)
        for k in range(len(seg)):
            if comp[k] == 0:
                continue
            u = np.clip(((px - pts[k, 0]) * seg[k, 0] + (py - pts[k, 1]) * seg[k, 1]) / comp[k] ** 2, 0, 1)
            d = np.hypot(px - (pts[k, 0] + u * seg[k, 0]), py - (pts[k, 1] + u * seg[k, 1]))
            melhor = d < dist
            dist = np.where(melhor, d, dist)
            s = np.where(melhor, acum[k] + u * comp[k], s)
        # altura de cada boca: ruas a até 3 pontos da ponta, já fora do túnel
        # (sem rua depois da ponta, o túnel acaba sem saída no mapa: essa boca fica na altura da
        # outra, e o corte termina contra o morro, como a entrada de um túnel)
        bocas = []
        for ponta in (pts[0], pts[-1]):
            perto = np.hypot(px - ponta[0], py - ponta[1]) <= 3 * PASSO
            fora = perto & rua & (dist > TUNEL_LARGURA / 2 + PASSO)
            bocas.append(float(np.median(z[fora])) if fora.any() else None)
        if bocas[0] is None and bocas[1] is None:
            bocas = [0.0, 0.0]
        bocas = [b if b is not None else next(o for o in bocas if o is not None) for b in bocas]
        fundo = bocas[0] + (bocas[1] - bocas[0]) * np.clip(s / acum[-1], 0, 1)
        # 6º teste: a rua compilada não fica bem no traçado do esqueleto (desvia uns tiles); o fundo
        # do corte cobre o traçado e a rua de verdade em volta dele (só entre as bocas), mais 1 ponto
        meio = (s > PASSO) & (s < acum[-1] - PASSO)
        leito = (dist <= TUNEL_LARGURA / 2) | (rua & meio & (dist <= TUNEL_BUSCA))
        leito = _dilatar(leito, 1) & (dist <= TUNEL_BUSCA + PASSO) & ~livre
        z = np.where(leito, fundo, z)
        # paredes a 45° a partir da beira do fundo (distância de verdade, sem serrote)
        dl = _distancia(leito, 40) * PASSO * grade.METROS_POR_TILE
        parede = fundo + TUNEL_PAREDE * dl
        z = np.where(~livre & ~leito, np.minimum(z, parede), z)
        feitos += 1
    return z.astype(np.float32), feitos


def _pegada_modelo(modelo: str | None) -> list[tuple[int, int]]:
    """Tiles (dx, dy) a partir do centro ocupados pelas peças do modelo 3D (kits/tiles/<modelo>.json)."""
    if not modelo:
        return []
    arq = Path(__file__).resolve().parents[2] / "kits" / "tiles" / f"{modelo}.json"
    if not arq.exists():
        return []
    d = json.loads(arq.read_text(encoding="utf-8"))
    return sorted({(p["deslocamento"][0], p["deslocamento"][1]) for p in d.get("pecas", []) if p.get("deslocamento")})


def plataformas(z: np.ndarray, kit: dict, x0: int, y0: int, so_plano: bool = False) -> list[dict]:
    """Marcos com plataforma (mirante) ficam planos na altura mais alta da plataforma; em volta, o
    morro desce em cone (ENCOSTA), nunca abaixo do terreno, menos no anel logo depois do plano, que
    é cortado até o cone. (03/12/2026: aplainar um quadrado largo na altura do topo fez uma torre de
    lados retos.) Roda antes da cidade (o cone vira o terreno em que as fundações se apoiam: K58) e
    de novo no fim com so_plano, só para refazer o topo plano.
    K64 (6º teste): o plano cobre exatamente as células da grade de alturas (pontos a cada 4 tiles)
    que o piso e a grade tocam (a grade fica nas bordas do piso: x = cx - meio_lado e
    x = cx + meio_lado + 1; marcos.py); o centro do marco no kit é escolhido para essas linhas caírem
    nos pontos (sobra no máximo 1 tile). Plano menor que isso entorta o chão do mirante perto da
    grade (o piso descia e a grade ficava no ar). O plano também cobre o chão embaixo de toda peça
    do modelo 3D (os braços passam da grade): o Viewpoint levanta cada peça pelo relevo do seu
    tile, e as mãos afundavam. No corredor da entrada (a trilha) a descida é a antiga, suave.
    (Os degraus do Viewpoint, FarRelief.Field.walls, foram tentados no 6º teste e não funcionaram:
    o piso descia antes da grade.)"""
    feitos = []
    h, w = z.shape
    gy, gx = np.mgrid[0:h, 0:w]
    px = x0 + gx * PASSO
    py = y0 + gy * PASSO
    for m in kit.get("marcos") or []:
        if "centro_tiles" not in m or "meio_lado" not in m:
            continue
        cx, cy = m["centro_tiles"]
        mm = m["meio_lado"]
        dx = np.abs(px - cx)
        dy = np.abs(py - cy)
        miolo = np.maximum(dx, dy) <= mm
        if not miolo.any():
            continue
        topo = float(z[miolo].max())
        # pontos que cobrem o piso e a grade: do ponto em/antes de cx-mm ao ponto em/depois de cx+mm+1
        xa = x0 + PASSO * ((cx - mm - x0) // PASSO)
        xb = x0 + PASSO * -((x0 - (cx + mm + 1)) // PASSO)
        ya = y0 + PASSO * ((cy - mm - y0) // PASSO)
        yb = y0 + PASSO * -((y0 - (cy + mm + 1)) // PASSO)
        dentro = (px >= xa) & (px <= xb) & (py >= ya) & (py <= yb)
        # chão embaixo das peças do modelo 3D (braços e mãos)
        pegada = np.zeros(z.shape, bool)
        for ox, oy in _pegada_modelo(m.get("modelo")):
            tx, ty = cx + ox, cy + oy
            pegada |= (px >= tx - (tx - x0) % PASSO) & (px <= tx + 1 + (-(tx + 1 - x0)) % PASSO) &                       (py >= ty - (ty - y0) % PASSO) & (py <= ty + 1 + (-(ty + 1 - y0)) % PASSO)
        ddx = np.maximum(np.maximum(xa - px, px - xb), 0)
        ddy = np.maximum(np.maximum(ya - py, py - yb), 0)
        da_grade = np.hypot(ddx, ddy) * grade.METROS_POR_TILE
        cone = topo - ENCOSTA * da_grade
        plano = mm + 1 + PASSO
        fora = np.hypot(np.maximum(dx - plano, 0), np.maximum(dy - plano, 0)) * grade.METROS_POR_TILE
        corr = np.zeros(z.shape, bool)
        ent = m.get("entrada")
        larg = m.get("largura_entrada", 4) / 2 + PASSO
        if ent in ("N", "S", "E", "W"):
            lado = {"W": px < cx, "E": px > cx, "N": py < cy, "S": py > cy}[ent]
            corr = lado & ((dy if ent in ("W", "E") else dx) <= larg)
            cone = np.where(corr, topo - ENCOSTA * fora, cone)
        anel = ~dentro & ~corr & ~pegada & (da_grade <= 3 * PASSO * grade.METROS_POR_TILE)
        if not so_plano:
            np.maximum(z, cone, out=z)
        z[anel] = np.minimum(z[anel], cone[anel])
        z[dentro | pegada | (corr & (fora == 0))] = topo
        feitos.append({"marco": m.get("nome"), "altura_real_m": round(topo, 1),
                       "plano_tiles": [int(xa), int(ya), int(xb), int(yb)],
                       "sobra_tiles": [int((cx - mm) - xa), int(xb - (cx + mm + 1)),
                                       int((cy - mm) - ya), int(yb - (cy + mm + 1))],
                       "pontos_so_do_modelo": int((pegada & ~dentro).sum())})
    return feitos


def bordas(z: np.ndarray) -> np.ndarray:
    h, w = z.shape
    fx = np.clip(np.minimum(np.arange(w), w - 1 - np.arange(w)) / BORDA, 0, 1)
    fy = np.clip(np.minimum(np.arange(h), h - 1 - np.arange(h)) / BORDA, 0, 1)
    return z * np.minimum(fy[:, None], fx[None, :])


def gravar(saida: Path, x0: int, y0: int, metros: np.ndarray, mapa: str,
           paredes: np.ndarray | None = None) -> None:
    """Versão 1: cabeçalho + alturas. Versão 2 (K64): + um byte de degrau por ponto (w x h), lido
    pelo addon 0.3.2 em diante e entregue ao Viewpoint (FarRelief.Field.of com walls)."""
    h, w = metros.shape
    nome = mapa.encode("utf-8")
    versao = 1 if paredes is None else 2
    cab = b"RSBR" + struct.pack("<5if", versao, x0, y0, w, h, float(PASSO)) + struct.pack("<i", len(nome)) + nome
    corpo = metros.astype("<f4").tobytes()
    if paredes is not None:
        corpo += paredes.astype(np.uint8).tobytes()
    saida.parent.mkdir(parents=True, exist_ok=True)
    saida.write_bytes(cab + corpo)


def figura(destino: Path, real: np.ndarray, mascara: np.ndarray) -> None:
    """Relevo sombreado (luz do noroeste) com os prédios por cima, para conferir."""
    from PIL import Image
    gy, gx = np.gradient(real / ESCALA, PASSO)
    luz = np.clip(0.6 + (-gx + gy) * 0.9, 0, 1)
    alt = np.clip(real / 750.0, 0, 1)
    rgb = np.stack([0.25 + 0.6 * alt, 0.45 + 0.35 * alt, 0.25 + 0.4 * alt], -1) * luz[..., None]
    rgb[real <= 0.5] = (0.18, 0.32, 0.55)
    rgb[mascara] = rgb[mascara] * 0.55 + 0.45 * np.array([0.85, 0.85, 0.85])
    img = Image.fromarray((np.clip(rgb, 0, 1) * 255).astype(np.uint8), "RGB")
    img = img.resize((img.width * 2, img.height * 2), Image.NEAREST)
    destino.parent.mkdir(parents=True, exist_ok=True)
    img.save(destino)


def gerar(lots: Path, dem: Path, saida: Path, mapa: str, kit: dict | None = None,
          fig: Path | None = None, variante: str = "") -> dict:
    real, x0, y0, info, mascara = calcular(lots, dem, kit, variante)
    w, h = real.shape[1], real.shape[0]
    metros = metros_viewpoint(real)
    gravar(saida, x0, y0, metros, mapa)
    if fig:
        figura(fig, real, mascara)
    return {"arquivo": str(saida), "x0": x0, "y0": y0, "pontos": [w, h],
            "altura_real_max_m": round(float(real.max()), 1),
            "quadrados_max_no_jogo": round(float(real.max()) / ESCALA, 1), **info,
            "kb": round(saida.stat().st_size / 1024)}


def calcular(lots: Path, dem: Path, kit: dict | None = None, variante: str = ""):
    """As alturas finais (m reais, já na versão escolhida) sem gravar nada: (real, x0, y0, info,
    máscara dos prédios). Altura no jogo, em quadrados = real / ESCALA. Usado também pelo
    planejador de trilhas (trilha_relevo.py)."""
    x0, y0, x1, y1 = limites(lots)
    w, h = (x1 - x0) // PASSO + 1, (y1 - y0) // PASSO + 1
    real = amostrar_dem(dem, x0, y0, w, h)
    cumes = picos(real, kit or {}, x0, y0)
    mascara, lista = predios(lots, x0, y0, w, h)
    rua, agua = ruas(lots, x0, y0, w, h)
    plataformas(real, kit or {}, x0, y0)
    livre = zona_livre(real.shape, kit or {}, x0, y0)
    pico = zona_livre(real.shape, {"relevo": (kit or {}).get("relevo")}, x0, y0)   # só os picos
    real, orla = orla_baixa(real, agua, pico)
    ancora = np.where(_dilatar(orla, 1), ORLA_ANCORA, RUA_ANCORA)
    real = cidade_suave(real, (mascara | rua) & ~pico & ~agua)
    incl = ((kit or {}).get("relevo") or {}).get("incl_cidade")
    if incl:   # K60, desligado: o usuário prefere a cidade nos níveis do terreno (03/12/2026)
        globals()["INCL_CIDADE"] = float(incl)
        real = cidade_plana(real, _dilatar(mascara | rua, 1), livre)
    n_tuneis = 0
    corte = np.zeros(real.shape, bool)
    if (kit or {}).get("tuneis"):
        # protege só os marcos (Cristo: Paineiras e mirante); os picos não, porque o Zuzu Angel passa
        # pelo pé do Dois Irmãos e um pedaço sem corte virava um morro no meio da rua
        guarda = zona_livre(real.shape, {"marcos": (kit or {}).get("marcos")}, x0, y0)
        sem_corte = real
        real, n_tuneis = tuneis_corte(real, rua, kit["tuneis"], guarda, x0, y0)
        corte = np.abs(real - sem_corte) > 1e-3
    rr = rua & ~pico
    terreno = real.copy()
    real = ruas_niveladas(terreno, rr, peso_alvo=ancora)
    # K62: rua e prédios se acertam: a rua em frente a cada grupo de prédios fica presa à altura da
    # fundação dele (que é a média da rua em frente), algumas vezes, até as duas coisas baterem
    frente = np.full(real.shape, np.nan)
    for _ in range(FUNDACAO_VOLTAS):
        _z, _g, _p = fundacoes(real, lista, rr, frente)
        tem = np.isfinite(frente)
        real = ruas_niveladas(terreno, rr, alvo=np.where(tem, frente, terreno),
                              peso_alvo=np.where(tem, FRENTE_PESO, ancora))
    real, n_grupos, n_planos = fundacoes(real, lista, rr)
    real = areia_rampa(real, agua, mascara | rua)
    real = agua_baixa(real, agua)
    marcos = plataformas(real, kit or {}, x0, y0, so_plano=True)
    real = bordas(real)
    # D-27 (04/12/2026): cidade a 1:15 e morros a 1:6,7 é a versão principal ("cidade_real" no kit);
    # variante "normal" = 1:6,7 em tudo, "cidade" = a principal mesmo sem a chave no kit
    if variante == "cidade" or (variante != "normal" and ((kit or {}).get("relevo") or {}).get("cidade_real")):
        real = cidade_real(real)
        terreno = cidade_real(terreno)
    pontos, eh_favela = apoios(lots, x0, y0, w, h)
    favelas = {"quadras": 0}
    if any(eh_favela):   # K94: só mexe em volta das casas de favela; o resto do mapa sai igual
        cidade = np.zeros(real.shape, bool)
        for p, f in zip(lista, eh_favela):
            if not f:
                cidade[p[:, 0], p[:, 1]] = True
        perto_marco = zona_livre(real.shape, kit or {}, x0, y0, FAVELA_MARCO, FAVELA_PICO)
        novo_q, favelas = favela_patamares(real / ESCALA, bordas(terreno) / ESCALA, pontos, eh_favela,
                                           rua | cidade | agua, perto_marco | (corte & _dilatar(rua, 1)), corte)
        real = np.where(np.abs(novo_q - real / ESCALA) > 1e-3, novo_q * ESCALA, real).astype(real.dtype)
    elevar = longe_elevar(real, kit or {}, x0, y0)
    info = {"pontos_com_predio": int(mascara.sum()), "pontos_de_rua": int(rua.sum()), "pontos_de_agua": int(agua.sum()),
            "predios": len(lista), "grupos_de_predios": n_grupos, "grupos_planos": n_planos,
            "picos": cumes, "marcos": marcos, "longe_elevar": elevar, "tuneis_cortados": n_tuneis, "favelas": favelas}
    return real, x0, y0, info, mascara


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("lots", type=Path)
    ap.add_argument("dem", type=Path)
    ap.add_argument("saida", type=Path)
    ap.add_argument("mapa")
    ap.add_argument("--kit", type=Path)
    ap.add_argument("--figura", type=Path)
    a = ap.parse_args()
    kit = json.loads(a.kit.read_text(encoding="utf-8")) if a.kit else None
    print(json.dumps(gerar(a.lots, a.dem, a.saida, a.mapa, kit, a.figura), ensure_ascii=False, indent=1))
