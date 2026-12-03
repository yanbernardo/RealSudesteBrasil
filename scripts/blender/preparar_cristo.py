"""Prepara o Cristo do Tripo para o Viewpoint (Etapa 2.4, D-29, D-51).

Roda dentro do Blender, sem janela:
    ferramentas\\blender\\blender-4.5.17-windows-x64\\blender.exe -b --factory-startup
        --python scripts\\blender\\preparar_cristo.py -- <modelo.fbx> <pasta de saída>

O que faz (tamanho combinado com o usuário em 03/12/2026: ~11 tiles de braço a braço,
~13 de altura):
1. Usa o FBX do Tripo (malha inteira; o GLB vem picotado nas costuras).
2. Corta o pedestal do Tripo (baixo e retangular) onde a túnica começa e põe no lugar
   um pedestal quadrado de pedra, em três partes (rodapé, corpo, cornija), com a
   textura tirada de um pedaço de pedra do próprio pedestal cortado (um material só).
3. Reduz a estátua para ~TRIANGULOS_ALVO triângulos.
4. Escala para BRACOS_TILES de braço a braço; pé no chão, centro em (0, 0); frente
   para -Y (o giro no mapa sai do bind do Viewpoint).
5. Grava cristo.obj + cristo.mtl + cristo.png (só a cor, 512 px), como os do Living Props.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

BRACOS_TILES = 11.0
PEDESTAL_LADO = 4.0          # tiles (cabe no quadrado cinza de 5 x 5 do mirante)
PEDESTAL_ALTURA = 2.4        # tiles: total ~13 com a estátua
TRIANGULOS_ALVO = 8000
TEXTURA_PX = 512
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

# UV de um pedaço de pedra do pedestal velho (centro das faces de baixo)
uv = me.uv_layers.active.data
uvs = [uv[li].uv.copy() for p in me.polygons if p.center.z < corte for li in p.loop_indices]
uv_pedra = sum(uvs, Vector((0, 0))) / len(uvs)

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


def bloco(lado, z_ini, z_fim):
    r = lado / 2
    m = bmesh.ops.create_cube(bm, size=1.0)
    for v in m["verts"]:
        v.co = Vector((v.co.x * lado, v.co.y * lado, z_ini + (v.co.z + 0.5) * (z_fim - z_ini)))
    faces = {f for v in m["verts"] for f in v.link_faces}
    for f in faces:
        for i, l in enumerate(f.loops):     # um pedacinho de pedra da textura
            l[uvl].uv = uv_pedra + Vector(((i in (1, 2)) * 0.02, (i in (2, 3)) * 0.02))
    return r


h = PEDESTAL_ALTURA
bloco(PEDESTAL_LADO + 0.4, 0.0, 0.25)                   # rodapé
bloco(PEDESTAL_LADO, 0.25, h - 0.25)                    # corpo
bloco(PEDESTAL_LADO + 0.3, h - 0.25, h + 0.02)          # cornija (encosta na túnica)
bmesh.ops.triangulate(bm, faces=bm.faces[:])
bm.to_mesh(me)
bm.free()
me.update()

# ---------------------------------------------------------------- 6. textura: só a cor, 512 px
mat = obj.material_slots[0].material
img = None
for n in mat.node_tree.nodes:
    if n.type == "TEX_IMAGE" and n.image and "basecolor" in n.image.name.lower():
        img = n.image
if img is None:
    raise SystemExit("textura de cor não achada")
nova = img.copy()
nova.scale(TEXTURA_PX, TEXTURA_PX)
png = saida / f"{NOME}.png"
nova.filepath_raw = str(png)
nova.file_format = "PNG"
nova.save()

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
