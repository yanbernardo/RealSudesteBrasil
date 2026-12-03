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
BAIXO = 40.0                  # m reais: abaixo disto, prédios do DEM saem (passo 2)
PATAMAR_MAX = float("inf")   # m reais: prédios encostados sempre num patamar só (usuário, 03/12/2026:
                              # níveis diferentes tudo bem, casa torta não; com limite, o ponto dividido entortava)
BORDA = 16                    # pontos (64 quadrados): rampa até o mar nas bordas da grade


def metros_viewpoint(real_m: np.ndarray) -> np.ndarray:
    return real_m / ESCALA / (HEIGHT_PADRAO * QUADRADOS_POR_METRO)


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


def amostrar_dem(dem: Path, x0: int, y0: int, w: int, h: int) -> np.ndarray:
    """Altura real (m) em cada ponto da grade; 0 fora do bloco (mar ao sul de -23°)."""
    import rasterio
    xs = x0 + np.arange(w) * PASSO
    ys = y0 + np.arange(h) * PASSO
    gx, gy = np.meshgrid(xs, ys)
    e = gx.ravel() * grade.METROS_POR_TILE + grade.E0
    n = grade.N0 - gy.ravel() * grade.METROS_POR_TILE
    lon, lat = grade._volta.transform(e, n)
    lon, lat = np.asarray(lon), np.asarray(lat)
    with rasterio.open(dem) as ds:
        inv = ~ds.transform
        col, lin = inv * (lon, lat)
        c0, c1 = int(np.floor(col.min())) - 2, int(np.ceil(col.max())) + 3
        l0, l1 = int(np.floor(lin.min())) - 2, int(np.ceil(lin.max())) + 3
        c0, l0 = max(c0, 0), max(l0, 0)
        c1, l1 = min(c1, ds.width), min(l1, ds.height)
        from rasterio.windows import Window
        z = ds.read(1, window=Window(c0, l0, c1 - c0, l1 - l0)).astype(np.float32)
        nod = ds.nodata
    if nod is not None:
        z[z == nod] = 0
    z = np.maximum(z, 0)
    # passo 2: prédios do DEM de superfície saem nas partes baixas
    pad = np.pad(z, 1, mode="edge")
    viz = np.lib.stride_tricks.sliding_window_view(pad, (3, 3)).min(axis=(2, 3))
    z = np.where(viz < BAIXO, viz, z)
    z = baixada(z)
    # bilinear (centro do pixel em +0,5)
    cx, cy = col - c0 - 0.5, lin - l0 - 0.5
    dentro = (cx >= 0) & (cy >= 0) & (cx <= z.shape[1] - 1) & (cy <= z.shape[0] - 1)
    cx, cy = np.clip(cx, 0, z.shape[1] - 1.001), np.clip(cy, 0, z.shape[0] - 1.001)
    i, j = np.floor(cx).astype(int), np.floor(cy).astype(int)
    fx, fy = cx - i, cy - j
    v = (z[j, i] * (1 - fx) * (1 - fy) + z[j, i + 1] * fx * (1 - fy)
         + z[j + 1, i] * (1 - fx) * fy + z[j + 1, i + 1] * fx * fy)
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


def zona_livre(shape: tuple[int, int], kit: dict, x0: int, y0: int) -> np.ndarray:
    """Pontos perto de um marco com estacionamento (Cristo: a Estrada das Paineiras e o
    estacionamento ficam no alto do morro de propósito) e dos picos do kit (raio_m: o mapa tem
    ruas no alto do Morro da Urca): a cidade ali não é aplainada e o morro fica inteiro."""
    h, w = shape
    gy, gx = np.mgrid[0:h, 0:w]
    livre = np.zeros(shape, bool)
    for m in kit.get("marcos") or []:
        if "centro_tiles" in m and m.get("estacionamento"):
            cx, cy = m["centro_tiles"]
            livre |= np.hypot(x0 + gx * PASSO - cx, y0 + gy * PASSO - cy) <= LIVRE_RAIO
    for p in (kit.get("relevo") or {}).get("picos") or []:
        tx, ty = grade.latlon_para_tile_real(p["lat"], p["lon"])
        livre |= np.hypot(x0 + gx * PASSO - tx, y0 + gy * PASSO - ty) * grade.METROS_POR_TILE <= p["raio_m"]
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
        feitos.append({"pico": p["nome"], "dem_m": round(antes), "real_m": p["altura_m"],
                       "ponto": [int(x0 + px * PASSO), int(y0 + py * PASSO)]})
    return feitos


ENCOSTA = 1.0   # m de queda por m de distância em volta de um mirante (45° reais)


def plataformas(z: np.ndarray, kit: dict, x0: int, y0: int, so_plano: bool = False) -> list[dict]:
    """Marcos com plataforma (mirante) ficam planos na altura mais alta da plataforma. O plano
    cobre a plataforma e a grade (meio_lado + 1) mais um ponto da grade de folga (a altura entre
    dois pontos é interpolada); em volta, o morro desce em cone (ENCOSTA), nunca abaixo do terreno.
    (03/12/2026: aplainar um quadrado largo na altura do topo fez uma torre de lados retos.)
    Roda antes da cidade (o cone vira o terreno em que as fundações se apoiam: K58, prédio meio
    levantado pelo cone) e de novo no fim com so_plano, só para refazer o topo plano."""
    feitos = []
    h, w = z.shape
    gy, gx = np.mgrid[0:h, 0:w]
    for m in kit.get("marcos") or []:
        if "centro_tiles" not in m or "meio_lado" not in m:
            continue
        cx, cy = m["centro_tiles"]
        dx = np.abs(x0 + gx * PASSO - cx)
        dy = np.abs(y0 + gy * PASSO - cy)
        miolo = np.maximum(dx, dy) <= m["meio_lado"]
        if not miolo.any():
            continue
        topo = float(z[miolo].max())
        plano = m["meio_lado"] + 1 + PASSO
        fora = np.hypot(np.maximum(dx - plano, 0), np.maximum(dy - plano, 0)) * grade.METROS_POR_TILE
        # 4º teste: o topo ficava plano demais em volta da grade; o morro agora cai a partir da grade
        # (meio_lado + 1), não do fim do plano. Só no corredor da entrada (a trilha) fica a descida antiga.
        grade_m = m["meio_lado"] + 1
        da_grade = np.hypot(np.maximum(dx - grade_m, 0), np.maximum(dy - grade_m, 0)) * grade.METROS_POR_TILE
        cone = topo - ENCOSTA * da_grade
        ent = m.get("entrada")
        if ent in ("N", "S", "E", "W"):
            sx = x0 + gx * PASSO - cx
            sy = y0 + gy * PASSO - cy
            larg = m.get("largura_entrada", 4) / 2 + PASSO
            lado = {"W": sx < 0, "E": sx > 0, "N": sy < 0, "S": sy > 0}[ent]
            corr = lado & ((dy if ent in ("W", "E") else dx) <= larg)
            cone = np.where(corr, topo - ENCOSTA * fora, cone)
        if not so_plano:
            np.maximum(z, cone, out=z)
        z[fora == 0] = topo
        feitos.append({"marco": m.get("nome"), "altura_real_m": round(topo, 1)})
    return feitos


def bordas(z: np.ndarray) -> np.ndarray:
    h, w = z.shape
    fx = np.clip(np.minimum(np.arange(w), w - 1 - np.arange(w)) / BORDA, 0, 1)
    fy = np.clip(np.minimum(np.arange(h), h - 1 - np.arange(h)) / BORDA, 0, 1)
    return z * np.minimum(fy[:, None], fx[None, :])


def gravar(saida: Path, x0: int, y0: int, metros: np.ndarray, mapa: str) -> None:
    h, w = metros.shape
    nome = mapa.encode("utf-8")
    cab = b"RSBR" + struct.pack("<5if", 1, x0, y0, w, h, float(PASSO)) + struct.pack("<i", len(nome)) + nome
    saida.parent.mkdir(parents=True, exist_ok=True)
    saida.write_bytes(cab + metros.astype("<f4").tobytes())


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
          fig: Path | None = None) -> dict:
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
    metros = metros_viewpoint(real)
    gravar(saida, x0, y0, metros, mapa)
    if fig:
        figura(fig, real, mascara)
    return {"arquivo": str(saida), "x0": x0, "y0": y0, "pontos": [w, h],
            "altura_real_max_m": round(float(real.max()), 1),
            "quadrados_max_no_jogo": round(float(real.max()) / ESCALA, 1),
            "pontos_com_predio": int(mascara.sum()), "pontos_de_rua": int(rua.sum()), "pontos_de_agua": int(agua.sum()),
            "predios": len(lista), "grupos_de_predios": n_grupos, "grupos_planos": n_planos,
            "picos": cumes, "marcos": marcos,
            "kb": round(saida.stat().st_size / 1024)}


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
