"""Prepara o Cristo do Tripo para o Viewpoint (Etapa 2.4, D-29, D-51).

Roda dentro do Blender, sem janela:
    ferramentas\\blender\\blender-4.5.17-windows-x64\\blender.exe -b --factory-startup
        --python scripts\\blender\\preparar_cristo.py -- <modelo.fbx> <pasta de saída>

O que faz (tamanho combinado com o usuário em 03/12/2026: ~11 tiles de braço a braço,
~13 de altura):
1. Usa o FBX do Tripo (malha inteira; o GLB vem picotado nas costuras).
2. Corta o pedestal do Tripo (baixo e retangular) onde a túnica começa e põe no lugar
   um pedestal quadrado de pedra cinza-clara (como o real: placas grandes, juntas finas), em três partes (rodapé, corpo, cornija),
   com blocos e juntas desenhados aqui (a textura clara do Tripo saía branca no 3D).
3. Reduz a estátua para ~TRIANGULOS_ALVO triângulos.
4. Escala para BRACOS_TILES de braço a braço; pé no chão, centro em (0, 0); frente
   para -Y (o giro no mapa sai do bind do Viewpoint).
5. Grava cristo.obj + cristo.mtl + cristo.png, como os do Living Props. A imagem é uma só
   (um material só), com a estátua na metade esquerda e o granito do pedestal na direita:
   cristo.png (1024 x 512, vai no pacote do Viewpoint) e cristo_grande.png (2048 x 1024,
   usada para desenhar a vista isométrica).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector

BRACOS_TILES = 11.0
PEDESTAL_LADO = 4.0          # tiles (cabe no quadrado cinza de 5 x 5 do mirante)
PEDESTAL_ALTURA = 2.4        # tiles: total ~13 com a estátua
TRIANGULOS_ALVO = 8000
TEXTURA_PX = 512             # lado de cada metade da imagem
PEDRA_TILES = 5.0            # a metade do granito cobre 5 x 5 tiles
PEDRA_COR = (0.60, 0.59, 0.56)   # cinza-claro como o pedestal real (o branco de antes estourava ao sol do Viewpoint)
NOME = "rsb_cristo"

args = sys.argv[sys.argv.index("--") + 1:]
modelo, saida = Path(args[0]).resolve(), Path(args[1]).resolve()
saida.mkdir(parents=True, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(modelo))
obj = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
bpy.context.view_layer.objects.active = obj
obj.select_set(True)
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
me = obj.data

# ---------------------------------------------------------------- 1. onde o pedestal acaba
zs = [v.co.z for v in me.vertices]
z0, z1 = min(zs), max(zs)
H = z1 - z0
larg_ped = None
corte = None
for k in range(40):                       # fatias de 1% da altura, de baixo para cima
    a, b = z0 + H * k / 100, z0 + H * (k + 1) / 100
    xs = [v.co.x for v in me.vertices if a <= v.co.z <= b]
    if not xs:
        continue
    w = max(xs) - min(xs)
    if larg_ped is None:
        larg_ped = w
    elif w < larg_ped * 0.80:              # a largura caiu: começou a túnica
        corte = a + H * 0.01               # um pouco acima, para não sobrar degrau do pedestal velho
        break
if corte is None:
    raise SystemExit("não achei o topo do pedestal")

# ---------------------------------------------------------------- 2. corta o pedestal velho
bm = bmesh.new()
bm.from_mesh(me)
geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
res = bmesh.ops.bisect_plane(bm, geom=geom, plane_co=(0, 0, corte), plane_no=(0, 0, 1), clear_inner=True)
borda = [e for e in res["geom_cut"] if isinstance(e, bmesh.types.BMEdge)]
if borda:
    bmesh.ops.holes_fill(bm, edges=borda, sides=0)
bm.to_mesh(me)
bm.free()

# ---------------------------------------------------------------- 3. reduz
tri_antes = sum(len(p.vertices) - 2 for p in me.polygons)
mod = obj.modifiers.new("reduz", "DECIMATE")
mod.ratio = min(1.0, TRIANGULOS_ALVO / tri_antes)
bpy.ops.object.modifier_apply(modifier=mod.name)

# ---------------------------------------------------------------- 4. escala e posição
xs = [v.co.x for v in me.vertices]
s = BRACOS_TILES / (max(xs) - min(xs))
for v in me.vertices:
    v.co *= s
xs = [v.co.x for v in me.vertices]
ys = [v.co.y for v in me.vertices]
zs = [v.co.z for v in me.vertices]
dx, dy, dz = -(max(xs) + min(xs)) / 2, -(max(ys) + min(ys)) / 2, PEDESTAL_ALTURA - min(zs)
for v in me.vertices:
    v.co += Vector((dx, dy, dz))

# ---------------------------------------------------------------- 5. pedestal novo (mesma malha)
bm = bmesh.new()
bm.from_mesh(me)
uvl = bm.loops.layers.uv.active
for f in bm.faces:                           # a estátua passa para a metade esquerda da imagem
    for l in f.loops:
        u, v = l[uvl].uv
        if not (-0.01 <= u <= 1.01 and -0.01 <= v <= 1.01):
            raise SystemExit(f"UV da estátua fora de 0..1: {u:.3f}, {v:.3f}")
        l[uvl].uv = (min(max(u, 0.0), 1.0) * 0.5, v)


def bloco(lado, z_ini, z_fim):
    r = lado / 2
    m = bmesh.ops.create_cube(bm, size=1.0)
    for v in m["verts"]:
        v.co = Vector((v.co.x * lado, v.co.y * lado, z_ini + (v.co.z + 0.5) * (z_fim - z_ini)))
    faces = {f for v in m["verts"] for f in v.link_faces}
    for f in faces:                         # granito: projeção reta, em tiles, na metade direita
        f.normal_update()
        n = f.normal
        for l in f.loops:
            co = l.vert.co
            if abs(n.z) > 0.5:
                s_, t_ = co.x, co.y + PEDRA_TILES / 2
            elif abs(n.x) > abs(n.y):
                s_, t_ = co.y, co.z
            else:
                s_, t_ = co.x, co.z
            l[uvl].uv = (0.5 + (s_ / PEDRA_TILES + 0.5) * 0.5, t_ / PEDRA_TILES)
    return r


h = PEDESTAL_ALTURA
bloco(PEDESTAL_LADO + 0.4, 0.0, 0.25)                   # rodapé
bloco(PEDESTAL_LADO, 0.25, h - 0.25)                    # corpo
bloco(PEDESTAL_LADO + 0.3, h - 0.25, h + 0.02)          # cornija (encosta na túnica)
bmesh.ops.triangulate(bm, faces=bm.faces[:])
bm.to_mesh(me)
bm.free()
me.update()

# ---------------------------------------------------------------- 6. textura: estátua à esquerda, granito à direita
mat = obj.material_slots[0].material
img = None
for n in mat.node_tree.nodes:
    if n.type == "TEX_IMAGE" and n.image and "basecolor" in n.image.name.lower():
        img = n.image
if img is None:
    raise SystemExit("textura de cor não achada")


def ruido(lado, celulas, rng):
    """Ruído suave (0 a 1): uma grade grossa esticada até o lado da imagem."""
    g = rng.random((celulas + 1, celulas + 1))
    x = np.linspace(0, celulas, lado, endpoint=False)
    i = x.astype(int)
    f = x - i
    f = f * f * (3 - 2 * f)
    a = g[i][:, i] * (1 - f) + g[i][:, i + 1] * f
    b = g[i + 1][:, i] * (1 - f) + g[i + 1][:, i + 1] * f
    return a * (1 - f)[:, None] + b * f[:, None]


def granito(lado):
    """Metade direita (lado x lado, linha 0 embaixo): blocos de 1 tile, três fiadas no corpo."""
    rng = np.random.default_rng(7)
    px = (np.arange(lado) + 0.5) / lado * PEDRA_TILES
    s_, t_ = np.meshgrid(px - PEDRA_TILES / 2, px)
    fiada = (PEDESTAL_ALTURA - 0.5) / 2
    r = np.floor((t_ - 0.25) / fiada).astype(int)
    desl = (s_ + 2.0) / 2 + 0.5 * (r % 2)
    c = np.floor(desl).astype(int)
    tom = rng.random((64, 64))[r % 64, c % 64] - 0.5
    dh = np.minimum((t_ - 0.25) % fiada, fiada - (t_ - 0.25) % fiada)
    dv = np.minimum(desl % 1.0, 1.0 - desl % 1.0)
    junta = np.minimum(dh, dv * 2) < 0.012
    luz = ((t_ - 0.25) % fiada > fiada - 0.045) & ~junta          # quina clara logo abaixo da junta
    v = (tom * 0.035 + (ruido(lado, 12, rng) - 0.5) * 0.05 + (ruido(lado, 60, rng) - 0.5) * 0.04
         + (rng.random((lado // 2, lado // 2)).repeat(2, 0).repeat(2, 1) - 0.5) * 0.03)
    cor = np.array(PEDRA_COR)[None, None, :] + v[..., None]
    cor[luz] += 0.02
    cor[junta] *= 0.82
    return np.clip(cor, 0, 1)


def atlas(lado, nome):
    esq = img.copy()
    esq.scale(lado, lado)
    a = np.empty(lado * lado * 4, dtype=np.float32)
    esq.pixels.foreach_get(a)
    tudo = np.ones((lado, lado * 2, 4), dtype=np.float32)
    tudo[:, :lado] = a.reshape(lado, lado, 4)
    tudo[:, lado:, :3] = granito(lado)
    tudo[..., 3] = 1.0
    nova = bpy.data.images.new(nome, lado * 2, lado, alpha=True)
    nova.pixels.foreach_set(tudo.ravel())
    nova.filepath_raw = str(saida / f"{nome}.png")
    nova.file_format = "PNG"
    nova.save()


atlas(TEXTURA_PX, NOME)
atlas(TEXTURA_PX * 2, f"{NOME}_grande")

# ---------------------------------------------------------------- 7. exporta como os do Living Props
for o in list(bpy.context.scene.objects):
    if o is not obj:
        bpy.data.objects.remove(o)
obj.name = NOME
bpy.ops.wm.obj_export(filepath=str(saida / f"{NOME}.obj"), export_selected_objects=False,
                      forward_axis="Y", up_axis="Z", export_materials=False, export_normals=True,
                      export_uv=True, export_triangulated_mesh=True)
obj_txt = (saida / f"{NOME}.obj").read_text(encoding="utf-8").splitlines()
corpo = [l for l in obj_txt if not l.startswith(("#", "mtllib", "usemtl", "o ", "s "))]
cab = [f"# {NOME} - Z up, tile units (1 tile = 1.0), origin at tile centre/floor",
       f"mtllib {NOME}.mtl", f"o {NOME}", f"usemtl {NOME}"]
(saida / f"{NOME}.obj").write_text("\n".join(cab + corpo) + "\n", encoding="utf-8")
(saida / f"{NOME}.mtl").write_text(
    f"newmtl {NOME}\nKd 1 1 1\nKa .25 .25 .25\nKs 0 0 0\nd 1\nillum 1\nmap_Kd {NOME}.png\n", encoding="utf-8")

xs = [v.co.x for v in me.vertices]
ys = [v.co.y for v in me.vertices]
zs = [v.co.z for v in me.vertices]
info = {"corte_pedestal_velho_%": round((corte - z0) / H * 100, 1), "escala": round(s, 3),
        "triangulos": sum(len(p.vertices) - 2 for p in me.polygons), "triangulos_antes": tri_antes,
        "bracos": round(max(xs) - min(xs), 2), "profundidade": round(max(ys) - min(ys), 2),
        "altura": round(max(zs) - min(zs), 2), "pedestal": [PEDESTAL_LADO, PEDESTAL_ALTURA],
        "textura_px": TEXTURA_PX}
(saida / "preparo.json").write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps(info, ensure_ascii=False))
