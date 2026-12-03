"""Reparte um marco 3D em peças de 1 tile x 1 andar e desenha a vista do jogo (Etapa 2.4, D-07, D-51).

Roda dentro do Blender, sem janela:
    ferramentas\\blender\\blender-4.5.17-windows-x64\\blender.exe -b --factory-startup
        --python scripts\\blender\\marco_pecas.py -- <modelo.obj> <textura grande> <pasta de saída> <nome> <frente N|E|S|W> [escala]

escala (padrão 1): aumenta o modelo antes de repartir (Cristo 2x, pedido do usuário em 03/12/2026, D-51).

Por que em peças: o jogo desenha cada objeto no seu tile e no seu andar, e o Viewpoint
troca cada peça (sprite) por um modelo do tamanho de um tile. Um marco de 11 x 13 tiles
vira várias peças, como os objetos grandes do jogo base. Cada peça leva só o pedaço do
modelo que fica dentro do seu tile e do seu andar.

Entrada: o .obj preparado (scripts/blender/preparar_cristo.py): unidade = 1 tile, Z para
cima, centro do pedestal em (0, 0), frente para -Y. Eixos do jogo (e do Viewpoint): X para
leste, Y para o SUL, Z para cima; um andar = raiz(6) = 2,4494897 tiles; origem de cada
peça no centro do tile, no chão do andar.

Saída (<pasta de saída>):
- modelos/<nome>_<n>.obj: o pedaço n, em coordenadas do tile dele (para o Viewpoint);
- cor.png: o marco inteiro na vista do jogo, F vezes maior (para alisar as bordas);
- id.png: de que peça é cada pixel (sem alisar), para recortar sem emendas;
- pecas.json: tamanho das imagens, onde fica a origem e a lista de peças (tile, andar, cor).
As imagens saem espelhadas (o Blender é destro, o jogo é canhoto): marco_folha.py desvira.
Depois: scripts/gerador/marco_folha.py monta a folha de peças e o pacote do Viewpoint.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

ANDAR = math.sqrt(6)            # altura de um andar, em tiles
F = 2                           # a imagem de cor sai F vezes maior (alisa as bordas)
MARGEM = 8                      # px em volta do marco, na imagem
GIRO = {"N": 0, "E": 90, "S": 180, "W": 270}   # frente do modelo: -Y (norte) girado no sentido horário do mapa

args = sys.argv[sys.argv.index("--") + 1:]
modelo, textura, saida = (Path(a).resolve() for a in args[:3])
nome, frente = args[3], args[4].upper()
escala = float(args[5]) if len(args) > 5 else 1.0
NIVEIS = 16                     # código de cor do id.png: 16 níveis por canal (até 4096 peças)
(saida / "modelos").mkdir(parents=True, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.wm.obj_import(filepath=str(modelo), forward_axis="Y", up_axis="Z")
obj = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
me = obj.data

# ---------------------------------------------------------------- 1. gira para a frente pedida
# (x, y) -> (x cos a - y sin a, x sin a + y cos a): com a = 90, o norte (0, -1) vai para o leste (1, 0)
a = math.radians(GIRO[frente])
me.transform(Matrix.Rotation(a, 4, "Z"))
if escala != 1.0:
    me.transform(Matrix.Scale(escala, 4))
me.update()

# ---------------------------------------------------------------- 2. corta nas bordas dos tiles e dos andares
bm = bmesh.new()
bm.from_mesh(me)
xs = [v.co.x for v in bm.verts]
ys = [v.co.y for v in bm.verts]
zs = [v.co.z for v in bm.verts]
planos = []
for n in range(math.floor(min(xs)) - 1, math.ceil(max(xs)) + 1):
    if min(xs) < n + 0.5 < max(xs):
        planos.append(((n + 0.5, 0, 0), (1, 0, 0)))
for n in range(math.floor(min(ys)) - 1, math.ceil(max(ys)) + 1):
    if min(ys) < n + 0.5 < max(ys):
        planos.append(((0, n + 0.5, 0), (0, 1, 0)))
for k in range(1, int(max(zs) // ANDAR) + 1):
    planos.append(((0, 0, k * ANDAR), (0, 0, 1)))
for co, no in planos:
    geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
    bmesh.ops.bisect_plane(bm, geom=geom, plane_co=co, plane_no=no)
bmesh.ops.triangulate(bm, faces=bm.faces[:])
bm.to_mesh(me)
bm.free()
me.update()
me.set_sharp_from_angle(angle=math.radians(35))   # estátua lisa, pedestal com quinas vivas

# ---------------------------------------------------------------- 3. cada triângulo vai para a peça do seu tile e andar
def peca_de(c):
    return (math.floor(c.x + 0.5), math.floor(c.y + 0.5), max(0, math.floor(c.z / ANDAR)))


chaves = {}
for p in me.polygons:
    chaves.setdefault(peca_de(p.center), []).append(p.index)
ordem = sorted(chaves, key=lambda t: (t[2], t[1], t[0]))      # andar, norte->sul, oeste->leste
num = {t: n for n, t in enumerate(ordem)}
if len(ordem) > NIVEIS ** 3:
    raise SystemExit(f"peças demais ({len(ordem)}): o código de cor do id.png só vai até {NIVEIS ** 3}")

# ---------------------------------------------------------------- 4. um .obj por peça, nas coordenadas do tile dela
uv = me.uv_layers.active.data
normais = me.corner_normals
pecas = []
for t in ordem:
    i, j, k = t
    n = num[t]
    base = Vector((i, j, k * ANDAR))
    vs, vts, vns, fs = {}, {}, {}, []

    def idx(tab, chave):
        if chave not in tab:
            tab[chave] = len(tab) + 1
        return tab[chave]

    for pi in chaves[t]:
        p = me.polygons[pi]
        f = []
        for li in p.loop_indices:
            lo = me.loops[li]
            co = me.vertices[lo.vertex_index].co - base
            a_ = idx(vs, (round(co.x, 5), round(co.y, 5), round(co.z, 5)))
            b_ = idx(vts, (round(uv[li].uv.x, 5), round(uv[li].uv.y, 5)))
            nv = normais[li].vector
            c_ = idx(vns, (round(nv.x, 4), round(nv.y, 4), round(nv.z, 4)))
            f.append(f"{a_}/{b_}/{c_}")
        fs.append("f " + " ".join(f))
    linhas = [f"# {nome}_{n} - Z up, tile units (1 tile = 1.0), origin at tile centre/floor",
              f"# peça do marco {nome}: tile {i:+d},{j:+d} do centro, andar {k}",
              f"mtllib {nome}.mtl", f"o {nome}_{n}", f"usemtl {nome}"]
    linhas += [f"v {x:.5f} {y:.5f} {z:.5f}" for x, y, z in vs]
    linhas += [f"vt {u:.5f} {v:.5f}" for u, v in vts]
    linhas += [f"vn {x:.4f} {y:.4f} {z:.4f}" for x, y, z in vns]
    linhas += fs
    (saida / "modelos" / f"{nome}_{n}.obj").write_text("\n".join(linhas) + "\n", encoding="utf-8")
    cor = (n % NIVEIS, (n // NIVEIS) % NIVEIS, n // NIVEIS ** 2)
    pecas.append({"n": n, "i": i, "j": j, "k": k, "triangulos": len(chaves[t]), "cor": cor})

# código de cor da peça em cada canto de triângulo (para o id.png)
attr = me.color_attributes.new("peca", "FLOAT_COLOR", "CORNER")
for t, lista in chaves.items():
    r, g, b = (c / (NIVEIS - 1) for c in pecas[num[t]]["cor"])
    for pi in lista:
        for li in me.polygons[pi].loop_indices:
            attr.data[li].color = (r, g, b, 1.0)
me.color_attributes.active_color = attr
me.color_attributes.render_color_index = me.color_attributes.find("peca")

# ---------------------------------------------------------------- 5. tamanho da imagem (pixels do jogo, 2x)
def tela(x, y, z):
    """Pixel (já desvirado) de um ponto, contado da origem do marco: tile (0,0), chão do andar 0."""
    return (x - y) * 64, (x + y) * 32 - z * 192 / ANDAR


pts = [tela(*v.co) for v in me.vertices]
for p in pecas:                                   # e o retângulo inteiro de cada peça
    px, py = tela(p["i"], p["j"], p["k"] * ANDAR)
    pts += [(px - 64, py - 224), (px + 64, py + 32)]
mnx, mxx = min(q[0] for q in pts), max(q[0] for q in pts)
mny, mxy = min(q[1] for q in pts), max(q[1] for q in pts)
ox = MARGEM - math.floor(mnx)
oy = MARGEM - math.floor(mny)
W = math.ceil(mxx) + ox + MARGEM
H = math.ceil(mxy) + oy + MARGEM
W += W % 2
H += H % 2

# ---------------------------------------------------------------- 6. câmera do jogo (ortográfica, 30 graus, do sudeste)
cena = bpy.context.scene
cam_d = bpy.data.cameras.new("cam")
cam_d.type = "ORTHO"
cam_d.sensor_fit = "HORIZONTAL"
cam_d.ortho_scale = W / (64 * math.sqrt(2))      # 90,51 px por tile na horizontal da tela
cam_d.clip_end = 1000
cam = bpy.data.objects.new("cam", cam_d)
cena.collection.objects.link(cam)
cena.camera = cam
aa = (W / 2 - ox) / 128
alvo = Vector((aa, -aa, (oy - H / 2) * ANDAR / 192))  # o ponto que cai no centro da imagem
el = math.radians(30)
dire = Vector((math.cos(el) / math.sqrt(2), math.cos(el) / math.sqrt(2), math.sin(el)))
cam.location = alvo + dire * 200
cam.rotation_euler = (alvo - cam.location).to_track_quat("-Z", "Y").to_euler()

cena.render.engine = "BLENDER_WORKBENCH"
cena.render.film_transparent = True
cena.render.dither_intensity = 0
cena.render.image_settings.file_format = "PNG"
cena.render.image_settings.color_mode = "RGBA"
cena.display.shading.show_cavity = False
cena.display.shading.show_shadows = False
cena.display.shading.show_object_outline = False

# textura grande (a do Tripo) para o desenho; o Viewpoint usa a menor
img = bpy.data.images.load(str(textura))
for slot in obj.material_slots:
    for nd in slot.material.node_tree.nodes:
        if nd.type == "TEX_IMAGE":
            nd.image = img

# cor: luz de estúdio presa à câmera (a mesma em todas as peças), bordas alisadas
cena.view_settings.view_transform = "Standard"
cena.display.shading.light = "STUDIO"
cena.display.shading.color_type = "TEXTURE"
cena.display.render_aa = "16"
cena.render.resolution_x, cena.render.resolution_y = W * F, H * F
cena.render.filepath = str(saida / "cor.png")
bpy.ops.render.render(write_still=True)

# id: cor chapada de cada peça, sem alisar, sem tratar a cor
cena.view_settings.view_transform = "Raw"
cena.display.shading.light = "FLAT"
cena.display.shading.color_type = "VERTEX"
cena.display.render_aa = "OFF"
cena.render.resolution_x, cena.render.resolution_y = W, H
cena.render.filepath = str(saida / "id.png")
bpy.ops.render.render(write_still=True)

info = {"nome": nome, "frente": frente, "escala": escala, "niveis": NIVEIS, "andar": ANDAR, "F": F, "W": W, "H": H, "ox": ox, "oy": oy,
        "espelhada": True, "pecas": pecas,
        "andares": max(p["k"] for p in pecas) + 1, "triangulos": sum(p["triangulos"] for p in pecas)}
(saida / "pecas.json").write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps({k: v for k, v in info.items() if k != "pecas"} | {"pecas": len(pecas)}, ensure_ascii=False))
