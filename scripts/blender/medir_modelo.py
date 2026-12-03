"""Mede um modelo 3D (GLB, GLTF, FBX ou OBJ) e desenha as vistas (Etapa 2.4, D-29).

Roda dentro do Blender, sem janela:
    ferramentas\\blender\\blender-4.5.17-windows-x64\\blender.exe -b --factory-startup
        --python scripts\\blender\\medir_modelo.py -- <modelo> <pasta de saída>

Grava em <pasta de saída>:
- medidas.json: objetos, vértices, triângulos, materiais e texturas (tamanho),
  caixa (largura x profundidade x altura, no eixo Z para cima do Blender), eixo
  mais comprido, pedaços soltos, arestas abertas, simetria esquerda/direita e o
  perfil de largura por fatia de altura (mostra braços e pedestal).
- vistas.png: frente, direita, costas, esquerda e 3/4, com textura, câmera ortográfica.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

args = sys.argv[sys.argv.index("--") + 1:]
modelo, saida = Path(args[0]).resolve(), Path(args[1]).resolve()   # o Blender não entende caminho relativo ao gravar
saida.mkdir(parents=True, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
ext = modelo.suffix.lower()
if ext in (".glb", ".gltf"):
    bpy.ops.import_scene.gltf(filepath=str(modelo))
elif ext == ".fbx":
    bpy.ops.import_scene.fbx(filepath=str(modelo))
elif ext == ".obj":
    # os .obj do Viewpoint são Z para cima (o padrão do Blender seria Y para cima)
    bpy.ops.wm.obj_import(filepath=str(modelo), forward_axis="Y", up_axis="Z")
else:
    raise SystemExit(f"formato não suportado: {ext}")

malhas = [o for o in bpy.context.scene.objects if o.type == "MESH"]
dg = bpy.context.evaluated_depsgraph_get()
pts, tris, verts, abertas, pedacos = [], 0, 0, 0, 0
mats, imgs = set(), {}
for o in malhas:
    me = o.evaluated_get(dg).to_mesh()
    mw = o.matrix_world
    pts += [mw @ v.co for v in me.vertices]
    verts += len(me.vertices)
    me.calc_loop_triangles()
    tris += len(me.loop_triangles)
    bm = bmesh.new()
    bm.from_mesh(me)
    abertas += sum(1 for e in bm.edges if not e.is_manifold)
    # pedaços soltos (ilhas de faces ligadas)
    visto = set()
    for f in bm.faces:
        if f.index in visto:
            continue
        pedacos += 1
        pilha = [f]
        visto.add(f.index)
        while pilha:
            g = pilha.pop()
            for e in g.edges:
                for h in e.link_faces:
                    if h.index not in visto:
                        visto.add(h.index)
                        pilha.append(h)
    bm.free()
    for slot in o.material_slots:
        if slot.material:
            mats.add(slot.material.name)
            if slot.material.use_nodes:
                for n in slot.material.node_tree.nodes:
                    if n.type == "TEX_IMAGE" and n.image:
                        imgs[n.image.name] = list(n.image.size)
    o.evaluated_get(dg).to_mesh_clear()

xs, ys, zs = [p.x for p in pts], [p.y for p in pts], [p.z for p in pts]
mn = Vector((min(xs), min(ys), min(zs)))
mx = Vector((max(xs), max(ys), max(zs)))
dim = mx - mn
centro = (mn + mx) / 2

# simetria: espelha em X pelo centro e mede a distância ao vértice mais perto (amostra)
from mathutils.kdtree import KDTree
kd = KDTree(len(pts))
for i, p in enumerate(pts):
    kd.insert(p, i)
kd.balance()
passo = max(1, len(pts) // 4000)
dists = []
for p in pts[::passo]:
    q = Vector((2 * centro.x - p.x, p.y, p.z))
    dists.append(kd.find(q)[2])
dists.sort()
sim = {"mediana": dists[len(dists) // 2], "p90": dists[int(len(dists) * 0.9)]}

# perfil: largura (X) e profundidade (Y) de cada fatia de 5% da altura
perfil = []
for k in range(20):
    z0, z1 = mn.z + dim.z * k / 20, mn.z + dim.z * (k + 1) / 20
    sel = [p for p in pts if z0 <= p.z <= z1]
    if sel:
        perfil.append({"de_%": k * 5, "ate_%": (k + 1) * 5,
                       "largura": round(max(p.x for p in sel) - min(p.x for p in sel), 4),
                       "profundidade": round(max(p.y for p in sel) - min(p.y for p in sel), 4),
                       "centro_x": round((max(p.x for p in sel) + min(p.x for p in sel)) / 2, 4)})

med = {
    "arquivo": modelo.name, "objetos": [o.name for o in malhas],
    "vertices": verts, "triangulos": tris, "materiais": sorted(mats), "texturas": imgs,
    "caixa": {"largura_x": round(dim.x, 4), "profundidade_y": round(dim.y, 4), "altura_z": round(dim.z, 4)},
    "minimo": [round(v, 4) for v in mn], "maximo": [round(v, 4) for v in mx],
    "pedacos_soltos": pedacos, "arestas_abertas": abertas,
    "simetria_x": {k: round(v, 4) for k, v in sim.items()},
    "perfil": perfil,
}
(saida / "medidas.json").write_text(json.dumps(med, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps({k: v for k, v in med.items() if k != "perfil"}, ensure_ascii=False))

# ---------------------------------------------------------------- vistas
cena = bpy.context.scene
cena.render.engine = "BLENDER_WORKBENCH"
cena.display.shading.light = "STUDIO"
cena.display.shading.color_type = "TEXTURE"
cena.render.resolution_x, cena.render.resolution_y = 600, 800
cena.render.film_transparent = False
mundo = bpy.data.worlds.new("fundo")
cena.world = mundo
mundo.color = (0.85, 0.85, 0.85)
cam_d = bpy.data.cameras.new("cam")
cam_d.type = "ORTHO"
cam_d.ortho_scale = max(dim.x, dim.y, dim.z) * 1.15
cam = bpy.data.objects.new("cam", cam_d)
cena.collection.objects.link(cam)
cena.camera = cam
raio = max(dim) * 3
vistas = [("frente", 0), ("direita", 90), ("costas", 180), ("esquerda", 270), ("tres_quartos", 45)]
arqs = []
for nome, ang in vistas:
    a = math.radians(ang)
    # "frente" olha do -Y para o +Y (frente do glTF importado fica para -Y)
    cam.location = centro + Vector((raio * math.sin(a), -raio * math.cos(a), dim.z * (0.25 if nome == "tres_quartos" else 0)))
    d = centro - cam.location
    cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    arq = saida / f"vista_{nome}.png"
    cena.render.filepath = str(arq)
    bpy.ops.render.render(write_still=True)
    arqs.append((nome, arq))

# folha com as vistas lado a lado (Pillow não existe no Blender: usa as imagens do próprio Blender)
W, H = cena.render.resolution_x, cena.render.resolution_y
folha = bpy.data.images.new("folha", W * len(arqs), H)
px = [0.0] * (W * len(arqs) * H * 4)
for k, (_n, arq) in enumerate(arqs):
    im = bpy.data.images.load(str(arq))
    src = list(im.pixels)
    for y in range(H):
        ini = (y * W * len(arqs) + k * W) * 4
        px[ini:ini + W * 4] = src[y * W * 4:(y + 1) * W * 4]
folha.pixels = px
folha.filepath_raw = str(saida / "vistas.png")
folha.file_format = "PNG"
folha.save()
print("vistas:", saida / "vistas.png")
