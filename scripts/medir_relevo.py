"""Mede o relevo (K62): prédios tortos e ruas íngremes/quebradas, para comparar versões do relevo.py.

Uso (Python do .venv do KnoxMap, na raiz do projeto):
    python -X utf8 scripts/medir_relevo.py ferramentas/knoxmap-1.8.7.2/output/rsb_rio_piloto/lots <pasta de saída> <nome>
Grava <nome>.bin/.png/.npy na pasta e imprime as medidas.
"""
import sys, json, struct, time
from pathlib import Path
import numpy as np
sys.path.insert(0, "scripts/gerador"); sys.path.insert(0, "scripts")
import relevo as R
kit = json.loads(Path("kits/cidades/rio_piloto.json").read_text(encoding="utf-8"))
lots, S, nome = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
variante = sys.argv[4] if len(sys.argv) > 4 else ""   # "cidade": teste da cidade a 1:15
t0 = time.time()
_dbg = Path("saida/rio_piloto/ruas_debug.json")
_tun = [e for e in (json.loads(_dbg.read_text(encoding="utf-8")).get("esqueleto") or [])
        if (e.get("nome") or "").startswith(("Túnel", "Tunel"))] if _dbg.exists() else []
res = R.gerar(lots, Path(kit["relevo"]["dem"]), S / f"{nome}.bin", "x",
              {"relevo": kit["relevo"], "marcos": kit["marcos"], "tuneis": _tun}, S / f"{nome}.png", variante=variante)
print(f"gerado em {time.time()-t0:.0f}s; topo {res['quadrados_max_no_jogo']} q;", res["marcos"])
d = (S/f"{nome}.bin").read_bytes(); _v,x0,y0,w,h = struct.unpack_from("<5i", d, 4); n = struct.unpack_from("<i", d, 28)[0]
z = np.frombuffer(d, "<f4", w*h, 32+n).reshape(h, w) * 0.41
np.save(S/f"{nome}.npy", z)
def alt(sx, sy):
    fx, fy = (sx - x0) / 4, (sy - y0) / 4
    i, j = np.floor(fx).astype(int), np.floor(fy).astype(int)
    tx, ty = fx - i, fy - j
    i = np.clip(i, 0, w-2); j = np.clip(j, 0, h-2)
    return (z[j,i]*(1-tx)*(1-ty) + z[j,i+1]*tx*(1-ty) + z[j+1,i]*(1-tx)*ty + z[j+1,i+1]*tx*ty)
inc = []
for cab in lots.glob("*.lotheader"):
    cx, cy = (int(v) for v in cab.stem.split("_"))
    for rets in R._ler_predios(cab):
        xs, ys = [], []
        for rx, ry, rw, rh in rets:
            gx, gy = np.meshgrid(np.arange(rw), np.arange(rh))
            xs.append((cx*256+rx+gx).ravel() + .5); ys.append((cy*256+ry+gy).ravel() + .5)
        if xs:
            a = alt(np.concatenate(xs), np.concatenate(ys)); inc.append(np.ptp(a))
inc = np.array(inc)
print("prédios por desnível real dentro do prédio (0-0.25, .25-.5, .5-1, 1-2, 2+ q):", np.histogram(inc, [0,.25,.5,1,2,99])[0])
rua, agua = R.ruas(lots, x0, y0, w, h)
livre = R.zona_livre(z.shape, kit, x0, y0)
r = rua & ~livre
dd = np.concatenate([np.abs(np.diff(z, axis=0))[r[1:] & r[:-1]], np.abs(np.diff(z, axis=1))[r[:, 1:] & r[:, :-1]]]) / 4
print("rua: inclinação entre pontos vizinhos de rua (p50 p90 p99 max):", np.round(np.percentile(dd, [50, 90, 99, 100]), 3), "; acima de 10%:", int((dd > .1).sum()), "acima de 20%:", int((dd>.2).sum()), "de", len(dd))
# curvatura: rua quebrada = ponto de rua longe da média dos vizinhos de rua
rf = r.astype(float); p = np.pad(z*rf, 1); q = np.pad(rf, 1)
s = p[:-2,1:-1]+p[2:,1:-1]+p[1:-1,:-2]+p[1:-1,2:]; c = q[:-2,1:-1]+q[2:,1:-1]+q[1:-1,:-2]+q[1:-1,2:]
dev = np.abs(z - s/np.maximum(c,1))[r & (c>=2)]
print("rua: calombo (desvio da média dos vizinhos, p90 p99 max):", np.round(np.percentile(dev, [90,99,100]), 2))
for nm, x, y in (("Corcovado/Cristo", 69569, 66021), ("Pão de Açúcar", 69944, 66008), ("Urca", 69884, 66020), ("estacionamento Paineiras", 69525, 65986)):
    print(f"  {nm}: {z[(y-y0)//4, (x-x0)//4]:.0f} q")
# mesma rua: pares cujo terreno do DEM difere menos de 4 quadrados (fora disso são duas ruas em alturas diferentes)
x1_,y1_ = x0+(w-1)*4, y0+(h-1)*4
z0 = R.amostrar_dem(Path(kit["relevo"]["dem"]), x0, y0, w, h) / R.ESCALA
ok = []
for ax in (0,1):
    dz = np.abs(np.diff(z, axis=ax))/4; dt = np.abs(np.diff(z0, axis=ax))
    m = (r[1:]&r[:-1]) if ax==0 else (r[:,1:]&r[:,:-1])
    ok.append(dz[m & (dt < 4)])
ok = np.concatenate(ok)
print("mesma rua: inclinação (p50 p90 p99 max):", np.round(np.percentile(ok,[50,90,99,100]),3), "; acima de 20%:", int((ok>.2).sum()), "de", len(ok))
