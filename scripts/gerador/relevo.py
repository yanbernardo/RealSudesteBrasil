"""Relevo visual do Viewpoint para um mapa RSB (Etapa 2.7, D-26, D-27, D-28).

Grava o arquivo de alturas que o addon "Real Sudeste Brasil - Relevo" (Java, ZombieBuddy,
ferramentas em addons/rsb_relevo/) entrega ao Viewpoint. Só visual: o jogo continua plano.

Como o Viewpoint guarda o relevo (Viewpoint 0.1.7, lido do Viewpoint.jar):
- uma grade de alturas em metros, um ponto a cada 4 quadrados, a partir do quadrado (0, 0) do
  mundo; o addon desloca a leitura para a origem do nosso arquivo (x0, y0), porque o nosso
  mapa fica longe do (0, 0) (perto de 69000, 65000);
- altura na tela, em quadrados = metros × "Height" (opção do Viewpoint, padrão 0,5) × 0,82;
- o chão sob a câmera é sempre a referência (altura 0): do mirante, a cidade fica lá embaixo.

Escala (D-27): 1:10. Um quadrado do jogo vale 1 m na vertical (como na horizontal), então o
Corcovado (~705 m) fica com ~70 quadrados. Com o "Height" no padrão (0,5), gravamos
metros = altura real / 10 / (0,5 × 0,82). Para ver 1:15, basta baixar o "Height" para 0,33.

Passos:
1. Lê o bloco do Copernicus DEM (GLO-30, 30 m por ponto) e amostra cada ponto da grade
   (tile -> lat/lon pela scripts/grade.py, D-02).
2. O DEM é de superfície (prédios e árvores entram na altura). Nas partes baixas da cidade
   (abaixo de `BAIXO` m), fica o menor valor da vizinhança de 3 × 3 pontos do DEM (~90 m):
   tira os prédios sem baixar os morros.
3. Prédios em patamar: os quadrados com cômodo (no andar 0 das células compiladas) viram
   grupos ligados; cada grupo com desnível pequeno fica plano na altura média.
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
from collections import deque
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
ESCALA = 10                   # D-27: 1:10
BAIXO = 40.0                  # m reais: abaixo disto, prédios do DEM saem (passo 2)
PATAMAR_MAX = 30.0            # m reais: grupo de prédios com desnível maior não fica plano
BORDA = 16                    # pontos (64 quadrados): rampa até o mar nas bordas da grade


def metros_viewpoint(real_m: np.ndarray) -> np.ndarray:
    return real_m / ESCALA / (HEIGHT_PADRAO * QUADRADOS_POR_METRO)


def limites(lots: Path) -> tuple[int, int, int, int]:
    cel = [tuple(int(v) for v in p.stem.split("_")) for p in lots.glob("*.lotheader")]
    xs, ys = [c[0] for c in cel], [c[1] for c in cel]
    return min(xs) * CELL, min(ys) * CELL, (max(xs) + 1) * CELL, (max(ys) + 1) * CELL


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


def predios(lots: Path, x0: int, y0: int, w: int, h: int) -> np.ndarray:
    """Pontos da grade com prédio em volta (quadrado de 4 × 4 do ponto). O campo de cômodo
    do .lotpack vem sempre -1 no que o KnoxMap compila; então prédio = parede ou piso
    interno no andar 0, ou qualquer peça no andar 1."""
    m = np.zeros((h, w), bool)
    for cab in lots.glob("*.lotheader"):
        cx, cy = (int(v) for v in cab.stem.split("_"))
        c = Celula(lots, cx, cy)
        if not c.cab.lo <= 0 <= c.cab.hi:
            continue
        eh = [n.startswith(PREDIO) for n in c.cab.nomes]
        base = (0 - c.cab.lo) * CHUNK * CHUNK
        cima = base + CHUNK * CHUNK if c.cab.hi >= 1 else None
        for i in range(c.pac.n):
            q = c.pac.pedaco(i)
            if q is None:
                continue
            gx0, gy0 = cx * CELL + (i // CHUNKS) * CHUNK, cy * CELL + (i % CHUNKS) * CHUNK
            for k in range(CHUNK * CHUNK):
                s = q[base + k]
                if (s is not None and any(eh[t] for t in s[1])) or (cima is not None and q[cima + k] is not None):
                    px = (gx0 + k // CHUNK - x0 + PASSO // 2) // PASSO
                    py = (gy0 + k % CHUNK - y0 + PASSO // 2) // PASSO
                    if 0 <= px < w and 0 <= py < h:
                        m[py, px] = True
    return m


def patamares(z: np.ndarray, mascara: np.ndarray) -> tuple[np.ndarray, int]:
    """Cada grupo ligado de pontos com prédio fica plano (se o desnível for pequeno)."""
    z = z.copy()
    visto = np.zeros_like(mascara)
    h, w = mascara.shape
    n = 0
    for y0, x0 in zip(*np.nonzero(mascara)):
        if visto[y0, x0]:
            continue
        grupo, fila = [], deque([(y0, x0)])
        visto[y0, x0] = True
        while fila:
            y, x = fila.popleft()
            grupo.append((y, x))
            for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                yy, xx = y + dy, x + dx
                if 0 <= yy < h and 0 <= xx < w and mascara[yy, xx] and not visto[yy, xx]:
                    visto[yy, xx] = True
                    fila.append((yy, xx))
        ys, xs = np.array(grupo).T
        v = z[ys, xs]
        if v.max() - v.min() <= PATAMAR_MAX:
            z[ys, xs] = v.mean()
            n += 1
    return z, n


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


def plataformas(z: np.ndarray, kit: dict, x0: int, y0: int) -> list[dict]:
    """Marcos com plataforma (mirante) ficam planos na altura mais alta da plataforma. O plano
    cobre a plataforma e a grade (meio_lado + 1) mais um ponto da grade de folga (a altura entre
    dois pontos é interpolada); em volta, o morro desce em cone (ENCOSTA), nunca abaixo do terreno.
    (03/12/2026: aplainar um quadrado largo na altura do topo fez uma torre de lados retos.)"""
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
        cone = topo - ENCOSTA * fora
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
    mascara = predios(lots, x0, y0, w, h)
    real, n_pat = patamares(real, mascara)
    marcos = plataformas(real, kit or {}, x0, y0)
    real = bordas(real)
    metros = metros_viewpoint(real)
    gravar(saida, x0, y0, metros, mapa)
    if fig:
        figura(fig, real, mascara)
    return {"arquivo": str(saida), "x0": x0, "y0": y0, "pontos": [w, h],
            "altura_real_max_m": round(float(real.max()), 1),
            "quadrados_max_no_jogo": round(float(real.max()) / ESCALA, 1),
            "pontos_com_predio": int(mascara.sum()), "patamares": n_pat, "picos": cumes, "marcos": marcos,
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
