"""Prévia em 3D do relevo do Viewpoint (Etapa 2.7): vista em perspectiva do arquivo de alturas.

Lê o rsb_relevo.bin (scripts/gerador/relevo.py), monta a malha na altura que o Viewpoint mostra
com o Height padrão (metros × 0,5 × 0,82 = quadrados; horizontal também em quadrados), pinta com a
figura do relevo (relevo.png) e põe o modelo do Cristo no topo. Só para conferir antes do jogo.

Uso: blender -b -P previa_relevo.py -- <bin> <figura png> <cristo .obj> <saída png>
     <olho x y z> <alvo x y z> [cristo x y]   (quadrados do mundo; z = altura em quadrados)
"""
import math
import struct
import sys

import bpy
import numpy as np
from mathutils import Vector

a = sys.argv[sys.argv.index("--") + 1:]
BIN, FIG, OBJ, SAIDA = a[0], a[1], a[2], a[3]
OLHO = [float(v) for v in a[4:7]]
ALVO = [float(v) for v in a[7:10]]
CRISTO = [float(v) for v in a[10:12]] if len(a) >= 12 else None
FATOR = 0.5 * 0.82   # Height padrão × Tuning.reliefSquaresPerMetre

dados = open(BIN, "rb").read()
assert dados[:4] == b"RSBR"
_v, x0, y0, w, h = struct.unpack_from("<5i", dados, 4)
passo = struct.unpack_from("<f", dados, 24)[0]
n = struct.unpack_from("<i", dados, 28)[0]
z = np.frombuffer(dados, "<f4", w * h, 32 + n).reshape(h, w) * FATOR

bpy.ops.wm.read_factory_settings(use_empty=True)
cena = bpy.context.scene

# malha: Blender X = leste, Y = norte (o jogo tem Y para o sul), Z = altura
jj, ii = np.mgrid[0:h, 0:w]
vx = (x0 + ii * passo).ravel().astype(float)
vy = (-(y0 + jj * passo)).ravel().astype(float)
verts = np.stack([vx, vy, z.ravel()], 1)
idx = np.arange(w * h).reshape(h, w)
faces = np.stack([idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]], -1).reshape(-1, 4)
me = bpy.data.meshes.new("relevo")
me.from_pydata(verts.tolist(), [], faces.tolist())
uv = me.uv_layers.new()
u = (ii / (w - 1)).ravel()
v = (1 - jj / (h - 1)).ravel()
cantos = faces.ravel()
uv.data.foreach_set("uv", np.stack([u[cantos], v[cantos]], 1).ravel())
for p in me.polygons:
    p.use_smooth = True
ob = bpy.data.objects.new("relevo", me)
cena.collection.objects.link(ob)
mat = bpy.data.materials.new("relevo")
mat.use_nodes = True
tex = mat.node_tree.nodes.new("ShaderNodeTexImage")
tex.image = bpy.data.images.load(FIG)
tex.interpolation = "Closest"
mat.node_tree.links.new(tex.outputs["Color"], mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"])
me.materials.append(mat)

if CRISTO:
    bpy.ops.wm.obj_import(filepath=OBJ, forward_axis="Y", up_axis="Z")
    est = bpy.context.selected_objects[0]
    cx, cy = CRISTO
    i, j = (cx - x0) / passo, (cy - y0) / passo
    topo = float(z[int(round(j)), int(round(i))])
    est.location = (cx + 0.5, -(cy + 0.5), topo)
    est.scale = (1, -1, 1)   # Viewpoint: Y para o sul

cam = bpy.data.cameras.new("cam")
cam.lens = 28
cam.clip_start, cam.clip_end = 1, 5000
co = bpy.data.objects.new("cam", cam)
cena.collection.objects.link(co)
co.location = (OLHO[0], -OLHO[1], OLHO[2])
d = Vector((ALVO[0], -ALVO[1], ALVO[2])) - co.location
co.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
cena.camera = co

sol = bpy.data.lights.new("sol", "SUN")
sol.energy = 3.5
so = bpy.data.objects.new("sol", sol)
so.rotation_euler = (math.radians(50), 0, math.radians(-40))
cena.collection.objects.link(so)
mundo = bpy.data.worlds.new("ceu")
mundo.color = (0.55, 0.7, 0.9)
cena.world = mundo

cena.render.engine = "BLENDER_WORKBENCH"
sh = cena.display.shading
sh.light = "STUDIO"
sh.color_type = "TEXTURE"
sh.show_shadows = True
sh.show_cavity = False
sh.background_type = "WORLD"
cena.render.resolution_x, cena.render.resolution_y = 1600, 900
cena.render.filepath = SAIDA
bpy.ops.render.render(write_still=True)
print("previa:", SAIDA)
