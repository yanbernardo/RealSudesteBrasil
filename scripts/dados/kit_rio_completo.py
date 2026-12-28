"""Monta `kits/cidades/rio_completo.json` (Etapa 2.6): o município do Rio inteiro como um mapa
separado do piloto. A Zona Sul e o Centro vêm do `rio_piloto.json` ("herda"); aqui entra o resto:

- recortes: o município (IBGE, sem Paquetá, que só se alcança de barco) e pedaços menores;
- bairros: os 165 oficiais (contorno do OSM). Classe (D-53) pelo IDH-M do bairro (Censo 2000, a
  última tabela por bairro; Atlas do Desenvolvimento Humano/IPP): alta >= 0,955, baixa < 0,815.
  O que o piloto já diz da Zona Sul e do Centro fica como está;
- Av. Brasil, Linha Vermelha e Linha Amarela em pista dupla, no traçado real suavizado;
- praias (D-44) tiradas do OSM (natural=beach), com a ponta de cada uma na costa;
- reservas de marcos (D-49) e favelas em morro, sem nome (R15), conferidas no DEM.

O que é escolha à mão está nas listas deste arquivo: mude aqui e rode de novo (não edite o JSON).

Uso (Python do .venv do KnoxMap, da pasta do projeto):
    python -X utf8 scripts/dados/kit_rio_completo.py [recorte em uso, ex.: zona_norte]
"""
from __future__ import annotations

import heapq
import json
import math
import pathlib
import sys

import numpy as np
import shapely
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import linemerge, unary_union

RAIZ = pathlib.Path(__file__).resolve().parents[2]
sys.path[:0] = [str(RAIZ / "scripts"), str(RAIZ / "scripts/dados"), str(RAIZ / "scripts/gerador")]
import cidade  # noqa: E402
import grade  # noqa: E402
from leitores import ler_overpass, ler_shapefile_zip  # noqa: E402

DADOS = RAIZ / "dados"
OSM = DADOS / "osm_rio"
KNOX = RAIZ / "ferramentas" / "knoxmap-1.8.7.2"
DEM = RAIZ / "dados/dem/Copernicus_DSM_COG_10_S23_00_W044_00_DEM.tif"

# IDH-M por bairro (2000), https://pt.wikipedia.org/wiki/Lista_de_bairros_do_Rio_de_Janeiro_por_IDH
IDH = """Gávea .970;Leblon .967;Jardim Guanabara .963;Ipanema .962;Lagoa .959;Flamengo .959;Humaitá .959;Barra da Tijuca .959
Joá .959;Laranjeiras .957;Jardim Botânico .957;Copacabana .956;Leme .955;Botafogo .952;Urca .952;Maracanã .944;Glória .940
Grajaú .938;Méier .931;Tijuca .926;Alto da Boa Vista .926;Todos os Santos .922;Anil .911;Vila da Penha .909;Andaraí .909
Riachuelo .905;Campinho .904;Vila Valqueire .904;Moneró .904;Portuguesa .904;Catete .901;Vila Isabel .901;Cachambi .900
Pechincha .900;Freguesia (Jacarepaguá) .898;Recreio dos Bandeirantes .894;Grumari .894;Centro .894;Lapa .894;Higienópolis .882
Santa Teresa .878;Cosme Velho .878;Água Santa .877;Encantado .877;Taquara .876;Vila Kosmos .876;Vidigal .873;São Conrado .873
Cidade Nova .867;Praça da Bandeira .867;Bonsucesso .861;Cocotá .861;Bancários .861;Maria da Graça .860;Del Castilho .860
Ribeira .859;Cacuia .859;Lins de Vasconcelos .859;Engenho Novo .858;Zumbi .858;Pitangueiras .858;Praia da Bandeira .858
Ramos .857;Engenho de Dentro .857;Abolição .857;Deodoro .856;Vila Militar .856;Campo dos Afonsos .856;Jardim Sulacap .856
Osvaldo Cruz .855;Olaria .853;Bento Ribeiro .851;Piedade .850;Quintino Bocaiúva .850;Rio Comprido .849;Praça Seca .845
Jardim América .839;Jacaré .839;Rocha .839;Sampaio .839;Freguesia (Ilha) .839;Jardim Carioca .836;Engenho da Rainha .835
Brás de Pina .835;São Cristóvão .833;Vasco da Gama .833;Cascadura .833;Parque Anchieta .833;Madureira .831;Pilares .831
Tanque .831;Estácio .829;Curicica .828;Penha Circular .826;Benfica .825;Paquetá .822;Itanhangá .822;Tauá .817;Rocha Miranda .815
Marechal Hermes .814;Turiaçu .812;Guadalupe .810;Inhaúma .810;Campo Grande .810;Cavalcanti .807;Engenheiro Leal .807
Vaz Lobo .807;Ricardo de Albuquerque .807;Coelho Neto .806;Padre Miguel .804;Penha .804;Honório Gurgel .804;Realengo .803
Senador Vasconcelos .802;Tomás Coelho .802;Magalhães Bastos .802;Catumbi .802;Mangueira .800;São Francisco Xavier .800
Vista Alegre .798;Irajá .798;Bangu .794;Saúde .792;Gamboa .792;Santo Cristo .792;Cordovil .791;Pavuna .790;Anchieta .788
Santíssimo .780;Galeão .778;Cidade Universitária .778;Vicente de Carvalho .773;Jacarepaguá .769;Senador Camará .768
Gardênia Azul .768;Vigário Geral .763;Colégio .762;Sepetiba .761;Cosmos .759;Caju .753;Paciência .751;Cidade de Deus .751
Barros Filho .750;Inhoaíba .747;Camorim .746;Vargem Pequena .746;Vargem Grande .746;Parada de Lucas .745;Guaratiba .744
Barra de Guaratiba .744;Pedra de Guaratiba .744;Santa Cruz .742;Rocinha .732;Jacarezinho .731;Manguinhos .726;Maré .722
Acari .720;Parque Colúmbia .720;Costa Barros .713;Complexo do Alemão .700"""
# sem linha na tabela (bairros criados depois): classe do bairro de onde saíram
IDH_IRMAOS = {"Barra Olímpica": "Barra da Tijuca", "Gericinó": "Bangu", "Jabour": "Senador Camará",
              "Vila Kennedy": "Bangu", "Ilha de Guaratiba": "Guaratiba"}
ALTA, BAIXA = 0.955, 0.815

# Tipo de construção (o que não está aqui: "misto" nas zonas norte e central, "suburbio" onde é quase só casa)
TIPOS = {
    "denso": ["Tijuca", "Maracanã", "Praça da Bandeira", "Vila Isabel", "Andaraí", "Méier", "Cachambi", "Todos os Santos",
              "Rio Comprido", "Lapa"],
    "torres": ["Barra da Tijuca", "Barra Olímpica", "São Conrado"],
    "casas": ["Alto da Boa Vista", "Joá", "Itanhangá", "Jardim Guanabara", "Grajaú", "Grumari", "Vila Valqueire",
              "Vila Militar", "Campo dos Afonsos", "Jardim Sulacap", "Moneró", "Portuguesa", "Galeão", "Cidade Universitária"],
    "suburbio": ["Bangu", "Campo Grande", "Santa Cruz", "Realengo", "Padre Miguel", "Senador Camará", "Jabour", "Vila Kennedy",
                 "Gericinó", "Santíssimo", "Senador Vasconcelos", "Inhoaíba", "Cosmos", "Paciência", "Sepetiba", "Guaratiba",
                 "Barra de Guaratiba", "Pedra de Guaratiba", "Ilha de Guaratiba", "Vargem Grande", "Vargem Pequena", "Camorim",
                 "Magalhães Bastos", "Deodoro", "Ricardo de Albuquerque", "Anchieta", "Parque Anchieta", "Pavuna", "Costa Barros",
                 "Barros Filho", "Acari", "Parque Colúmbia", "Coelho Neto", "Honório Gurgel", "Guadalupe", "Marechal Hermes",
                 "Bento Ribeiro", "Rocha Miranda", "Turiaçu", "Colégio", "Irajá", "Vista Alegre", "Cordovil", "Parada de Lucas",
                 "Vigário Geral", "Jardim América", "Brás de Pina", "Cidade de Deus", "Gardênia Azul", "Curicica", "Tanque",
                 "Osvaldo Cruz", "Cavalcanti", "Engenheiro Leal", "Vaz Lobo", "Tomás Coelho", "Engenho da Rainha", "Maré",
                 "Manguinhos", "Jacarezinho", "Complexo do Alemão", "Mangueira", "Rocinha", "Água Santa", "Tauá", "Bancários",
                 "Freguesia (Ilha)", "Pitangueiras", "Zumbi", "Ribeira", "Cacuia", "Praia da Bandeira", "Jacarepaguá"],
}

PISTAS_DUPLAS = ["Avenida Brasil", "Linha Vermelha", "Linha Amarela"]
VIAS_FORA = ["Viaduto Procurador José Alves de Morais"]      # alça que a 1:15 vira um "V" de duas pistas coladas
PISTA, CANTEIRO = 10, 6          # Dutra do T8d (rodovia.py) + 2: com 4 o roteador do KnoxMap encostava as pistas
SUAVIZAR = 16                    # tiles: detalhe do traçado menor que isto some

# D-49: (nome, tipo do chão até o marco existir, lon, lat, raio em tiles, nomes no OSM). "nada" = só não construir.
RESERVAS = [
    # próximos marcos escolhidos pelo usuário (28/12/2026); o Forte de Copacabana já vem do piloto
    ("Arcos da Lapa", "park", -43.1800, -22.9130, 10, []),
    ("Museu do Amanhã", "park", -43.1794, -22.8944, 12, []),
    ("Quinta da Boa Vista e Museu Nacional", "park", -43.2240, -22.9056, 20, ["Quinta da Boa Vista"]),
    ("Maracanã", "park", -43.2302, -22.9121, 15, ["Estádio Jornalista Mário Filho"]),
    ("Floresta da Tijuca", "nada", -43.2850, -22.9560, 30, ["Floresta da Tijuca"]),
    ("Estádio de São Januário", "park", -43.2284, -22.8909, 9, []),
    ("Feira de São Cristóvão", "park", -43.2203, -22.8977, 8, []),
    ("Sambódromo", "park", -43.1968, -22.9114, 8, []),
    ("Castelo da Fiocruz", "park", -43.2440, -22.8765, 10, []),
    ("Igreja da Penha", "park", -43.2750, -22.8437, 8, []),
    ("Estádio Nilton Santos", "park", -43.2923, -22.8932, 13, ["Estádio Olímpico Nilton Santos"]),
    ("Parque Madureira", "park", -43.3395, -22.8680, 10, ["Parque Madureira"]),
    ("Campo de Santana", "park", -43.1886, -22.9063, 8, ["Campo de Santana"]),
    ("Aeroporto Santos Dumont", "grass", -43.1631, -22.9105, 12, ["Aeroporto Santos Dumont"]),
    ("Aeroporto do Galeão", "grass", -43.2436, -22.8090, 40, ["RIOgaleão - Aeroporto Internacional Tom Jobim"]),
    ("Aeroporto de Jacarepaguá", "grass", -43.3701, -22.9875, 20, ["Aeroporto de Jacarepaguá - Roberto Marinho"]),
    ("Base Aérea de Santa Cruz", "grass", -43.7191, -22.9320, 40, ["Base Aérea de Santa Cruz"]),
    ("Campo dos Afonsos e Museu Aeroespacial", "grass", -43.3830, -22.8760, 25, ["Base Aérea dos Afonsos"]),
    ("Parque Olímpico", "park", -43.3936, -22.9769, 14, ["Parque Olímpico", "Parque Rita Lee"]),
    ("Hipódromo da Gávea", "park", -43.2230, -22.9740, 13, []),
    ("Parque de Marapendi", "park", -43.4000, -23.0100, 14, ["Parque Natural Municipal de Marapendi"]),
    ("Bosque da Barra", "park", -43.3715, -23.0005, 14, ["Parque Natural Municipal Bosque da Barra"]),
    ("Sítio Burle Marx", "park", -43.5460, -23.0225, 12, ["Sítio Roberto Burle Marx"]),
    ("Parque da Cidade e Museu Histórico", "park", -43.2440, -22.9790, 8, []),
]

# Favelas em morro (usuário, 05/12/2026: só onde há morro): (lon, lat, raio em tiles). O nome real não
# aparece em lugar nenhum (R15). As da Zona Sul e do Centro vêm do piloto. As áreas planas (bairros
# pobres sem morro) ganham casas populares, não quadras de favela.
FAVELAS = [(-43.2555, -22.9385, 16), (-43.2475, -22.9420, 13), (-43.2370, -22.9335, 14), (-43.2225, -22.9270, 16),
           (-43.2590, -22.9320, 12), (-43.2520, -22.9080, 14), (-43.2375, -22.9045, 18), (-43.2310, -22.9015, 9),
           (-43.2830, -22.9190, 22), (-43.2670, -22.9080, 11), (-43.2720, -22.8590, 46), (-43.2880, -22.8480, 24),
           (-43.3180, -22.8560, 14), (-43.3350, -22.8680, 10), (-43.3560, -22.8990, 16), (-43.1870, -22.7980, 16),
           (-43.2445, -22.8565, 9), (-43.3000, -22.8760, 11), (-43.3100, -22.8960, 11), (-43.3450, -22.8890, 11),
           (-43.3820, -22.8220, 22), (-43.3650, -22.8240, 17), (-43.2480, -22.9885, 34), (-43.3230, -22.9870, 14)]

ROCINHA = (-43.2480, -22.9885)

# Largura da areia (tiles) das praias grandes; as outras saem pelo tamanho (D-40, D-44)
LARGURA_PRAIA = {"Barra da Tijuca": 22, "Reserva": 22, "Recreio": 22, "Macumba": 18, "Pontal": 18, "Pepino": 18, "Grumari": 18}


def tile(lo, la):
    return Point(grade.latlon_para_tile_real(la, lo))


def lonlat(x, y):
    la, lo = grade.tile_para_latlon(x, y)
    return [round(lo, 5), round(la, 5)]


def maior(g):
    return max(cidade.poligonos(g), key=lambda p: p.area)


def anel(g, tol):
    return [lonlat(x, y) for x, y in maior(g).simplify(tol).exterior.coords[:-1]]


def eixo(nome, vias):
    """Linha do meio de uma avenida que o OSM desenha em 2 a 4 pistas: o caminho mais curto entre as
    duas pontas mais afastadas (por qualquer pista, sem ligar para a mão), depois suavizado."""
    segs = [cidade.tiles(g) for t, g in vias if (t.get("name") == nome) and t["highway"] in ("motorway", "trunk", "primary")
            and g.geom_type == "LineString"]
    viz, nos = {}, {}

    def liga(a, b, custo):
        viz.setdefault(a, []).append((b, custo))
        viz.setdefault(b, []).append((a, custo))
    for l in segs:
        cs = [(round(x, 2), round(y, 2)) for x, y in l.coords]
        for a, b in zip(cs, cs[1:]):
            if a != b:
                liga(a, b, math.dist(a, b))
        nos[cs[0]] = nos[cs[-1]] = True
    pontas = list(nos)
    arv = shapely.STRtree([Point(p) for p in pontas])
    for i, p in enumerate(pontas):                 # vãos (viaduto com outro nome, troca de pista): custam caro
        for j in arv.query(Point(p).buffer(60)):
            if j > i:
                liga(p, pontas[j], 6 + 4 * math.dist(p, pontas[j]))

    def longe(ini):
        d, pai, fila = {ini: 0.0}, {}, [(0.0, ini)]
        while fila:
            c, a = heapq.heappop(fila)
            if c > d[a]:
                continue
            for b, w in viz[a]:
                if c + w < d.get(b, 1e18):
                    d[b], pai[b] = c + w, a
                    heapq.heappush(fila, (c + w, b))
        return max(d, key=d.get), pai
    a, _ = longe(max(pontas, key=lambda p: p[0]))
    b, pai = longe(a)
    cam = [b]
    while cam[-1] in pai:
        cam.append(pai[cam[-1]])
    return oito_direcoes(list(LineString(cam).simplify(SUAVIZAR).coords))


def oito_direcoes(pts):
    """Traçado só com retas nos eixos e a 45 graus, como as estradas do jogo base. O KnoxMap (modo de
    ruas 2) faz isso com cada rua sozinha; numa pista dupla ele juntava as duas pistas num asfalto só.
    Cada trecho vira uma reta no eixo e uma a 45 graus, começando pela que segue o rumo que já vinha."""
    out, rumo = [(round(pts[0][0]), round(pts[0][1]))], None
    for x, y in pts[1:]:
        ax, ay = out[-1]
        dx, dy = round(x) - ax, round(y) - ay
        m, resto = min(abs(dx), abs(dy)), abs(abs(dx) - abs(dy))
        sx, sy = (dx > 0) - (dx < 0), (dy > 0) - (dy < 0)
        diag, reto = (sx * m, sy * m), ((sx * resto, 0) if abs(dx) > abs(dy) else (0, sy * resto))
        if m < 8:                       # quase no eixo: uma reta só (o desvio passa para o trecho seguinte)
            partes = [(dx, 0) if abs(dx) > abs(dy) else (0, dy)]
        elif resto < 8:                 # quase a 45 graus
            partes = [diag]
        else:
            partes = [diag, reto]
            if rumo and math.hypot(*reto) and (rumo[0] * reto[0] + rumo[1] * reto[1]) / math.hypot(*reto) \
                    > (rumo[0] * diag[0] + rumo[1] * diag[1]) / math.hypot(*diag):
                partes.reverse()
        for px, py in partes:
            if (px, py) == (0, 0):
                continue
            n = math.hypot(px, py)
            u = (px / n, py / n)
            q = (out[-1][0] + px, out[-1][1] + py)
            if rumo and abs(u[0] - rumo[0]) + abs(u[1] - rumo[1]) < 1e-6:
                out[-1] = q             # mesma reta
            else:
                out.append(q)
            rumo = u
    return LineString(out)


def duas_pistas(nome, l):
    out = []
    for lado, sentido in ((-(PISTA + CANTEIRO) / 2, 1), ((PISTA + CANTEIRO) / 2, -1)):
        c = max(cidade.linhas(l.offset_curve(lado, join_style="mitre")), key=lambda k: k.length)
        out.append({"nome": nome, "kind": "motorway", "largura": PISTA,
                    "pontos": [[round(x, 1), round(y, 1)] for x, y in list(c.coords)[::sentido]]})
    return out


def praias_osm(kit, muni, mar, ja):
    """D-44: cada praia do OSM no município vira uma entrada (pontas na costa). Praias encostadas viram uma só."""
    costas = cidade.linhas(linemerge(cidade.linhas(mar.boundary)))
    feitas = unary_union([tile(*p[k]).buffer(1) for p in ja for k in ("de", "ate")]
                         + [LineString([tile(*p["de"]), tile(*p["ate"])]).buffer(25) for p in ja])
    trechos = {}
    for t, g in ler_overpass(OSM / "areas.json"):
        if t.get("natural") != "beach":
            continue
        g = cidade.tiles(g)
        if muni.distance(g) > 12 or g.intersects(feitas):
            continue
        k = min(range(len(costas)), key=lambda i: costas[i].distance(g))
        L = costas[k]
        cs = shapely.get_coordinates(g.segmentize(2.0) if g.geom_type == "LineString" else g.boundary.segmentize(2.0))
        ds = sorted(L.project(Point(c)) for c in cs if L.distance(Point(c)) < 9)
        if len(ds) < 2:
            continue
        if L.is_ring and ds[-1] - ds[0] > L.length / 2:      # passa pelo começo do anel
            ds = sorted(d if d > L.length / 2 else d + L.length for d in ds)
        trechos.setdefault(k, []).append([ds[0], ds[-1], t.get("name") or "praia"])
    out = []
    for k, ts in trechos.items():
        L, juntas = costas[k], []
        for a, b, n in sorted(ts):
            if juntas and a - juntas[-1][1] < 14:
                juntas[-1][1] = max(b, juntas[-1][1])
                juntas[-1][2].append(n)
            else:
                juntas.append([a, b, [n]])
        # onde a costa dá a volta numa pedra (Pontal do Recreio: 60 tiles de costa e as pontas a menos
        # de 25) a areia virava uma bola no mar: a praia é cortada em duas ali
        partes = []
        for a, b, ns in juntas:
            def em(d):
                return L.interpolate(d % L.length if L.is_ring else min(max(d, 0), L.length))
            bons = [d for d in np.arange(a, b, 2.0) if b - a < 90 or em(d - 30).distance(em(d + 30)) >= 25]
            grupos = []
            for d in bons:
                if grupos and d - grupos[-1][1] <= 2.01:
                    grupos[-1][1] = d
                else:
                    grupos.append([d, d])
            partes += [[g0, g1 if g1 < b - 2 else b, ns] for g0, g1 in grupos]
        for a, b, ns in partes:
            if b - a < 14:                                   # menos de 210 m: some a 1:15
                continue
            nomes = list(dict.fromkeys(ns))
            larg = max([v for q, v in LARGURA_PRAIA.items() for n in nomes if q in n] or [int(min(14, 6 + (b - a) / 10))])
            p, q = (L.interpolate(d % L.length if L.is_ring else d) for d in (a, b))
            out.append({"nome": ", ".join(nomes[:4]), "de": lonlat(p.x, p.y), "ate": lonlat(q.x, q.y), "largura": larg})
    return out


def favelas_no_morro(lista, urbano):
    """Confere no DEM: o centro anda até 14 tiles para o lugar mais inclinado com cidade (IBGE) em volta;
    sem morro (menos de 35 m de desnível no círculo), sai."""
    import relevo
    out, fora = [], 0
    for lo, la, r in lista:
        c = tile(lo, la)
        x0, y0, n = int(c.x) - 60, int(c.y) - 60, 31
        z = relevo.amostrar_dem(DEM, x0, y0, n, n)
        gy, gx = np.gradient(z)
        incl = np.hypot(gx, gy)
        xs, ys = np.meshgrid(x0 + np.arange(n) * relevo.PASSO, y0 + np.arange(n) * relevo.PASSO)
        melhor = None
        for dx in range(-12, 13, 4):
            for dy in range(-12, 13, 4):
                m = np.hypot(xs - c.x - dx, ys - c.y - dy) <= r
                u = Point(c.x + dx, c.y + dy).buffer(r).intersection(urbano).area / (math.pi * r * r)
                nota = float(incl[m].mean()) * (0.25 + u) - 0.02 * math.hypot(dx, dy)
                if melhor is None or nota > melhor[0]:
                    melhor = (nota, dx, dy, float(z[m].max() - z[m].min()), u)
        if melhor[3] < 35:
            fora += 1
            print("  sem morro no DEM, saiu:", (round(c.x), round(c.y)), round(melhor[3]), "m")
            continue
        # Rocinha e Vidigal são bairros oficiais e podem ter nome (usuário, 28/12/2026); as outras, nunca
        out.append({"nome": "Rocinha" if (lo, la) == ROCINHA else f"favela {len(out) + 1:02d}", "centro_tiles": [round(c.x + melhor[1]), round(c.y + melhor[2])],
                    "raio": r, "_desnivel_m": round(melhor[3])})
    print(f"favelas em morro: {len(out)} ({fora} fora)")
    return out


def main() -> int:
    usar = sys.argv[1] if len(sys.argv) > 1 else "zona_norte"
    piloto = json.loads((RAIZ / "kits/cidades/rio_piloto.json").read_text(encoding="utf-8"))
    muni, outros = None, []
    for a, g in ler_shapefile_zip(DADOS / "ibge/municipios_rj/RJ_Municipios_2024.zip", bbox=(-43.85, -23.12, -43.05, -22.7)):
        if a["NM_MUN"] == "Rio de Janeiro":
            muni = cidade.tiles(g)
        else:
            outros.append(cidade.tiles(g))
    muni = unary_union([p for p in cidade.poligonos(muni) if p.centroid.x < 70150])       # sem Paquetá
    bairros = {t["name"]: cidade.tiles(g) for t, g in ler_overpass(OSM / "bairros.json")
               if t.get("name") and g.geom_type != "LineString" and muni.contains(cidade.tiles(g).representative_point())}
    rec = maior(muni.buffer(45).buffer(-33).difference(unary_union(outros)).buffer(-1).buffer(1))
    zn = ["São Cristóvão", "Vasco da Gama", "Caju", "Benfica", "Mangueira", "Maracanã", "Praça da Bandeira", "Tijuca", "Vila Isabel",
          "Andaraí", "Grajaú", "Rio Comprido", "Manguinhos", "Maré", "Bonsucesso", "Higienópolis", "Jacaré", "Jacarezinho", "Rocha",
          "Riachuelo", "São Francisco Xavier", "Sampaio", "Engenho Novo", "Santo Cristo", "Cidade Nova", "Estácio", "Catumbi",
          "Ramos", "Olaria", "Maria da Graça", "Del Castilho", "Cidade Universitária"]
    falta = [b for b in zn if b not in bairros]
    assert not falta, falta
    rec_zn = maior(unary_union([bairros[b] for b in zn]).buffer(25).buffer(-20).intersection(rec))

    # classes e tipos: a Zona Sul e o Centro ficam como no piloto
    idh = {}
    for item in IDH.replace("\n", ";").split(";"):
        n, v = item.rsplit(" ", 1)
        idh[n] = float(v)
    idh.update({n: idh[p] for n, p in IDH_IRMAOS.items()})
    print("bairros sem IDH:", sorted(set(bairros) - set(idh)))
    ditos = {n for ns in piloto["bairros"].values() for n in ns}
    classe_ja = {n for ns in piloto["classes"].values() for n in ns}
    classes = {"alta": [], "baixa": []}
    for n in sorted(bairros):
        if n in ditos or n in classe_ja or n not in idh:
            continue
        if idh[n] >= ALTA:
            classes["alta"].append(n)
        elif idh[n] < BAIXA:
            classes["baixa"].append(n)
    tipos = {t: [n for n in ns if n not in ditos] for t, ns in TIPOS.items()}
    assert not [n for ns in tipos.values() for n in ns if n not in bairros], "nome de bairro errado em TIPOS"

    vias = ler_overpass(OSM / "vias.json")
    extras = []
    for n in PISTAS_DUPLAS:
        e = eixo(n, vias)
        print(f"{n}: {e.length:.0f} tiles, {len(e.coords)} pontos")
        extras += duas_pistas(n, e)

    mold = cidade.Moldura(KNOX, *rec.bounds)
    pontos_mar = [[-43.70, -23.03], [-43.40, -23.06], [-43.20, -22.845], [-43.155, -22.86]]
    base = {**piloto, "dados": "osm_rio", "mar": piloto["mar"] + pontos_mar}
    mar, _lag, _terra = cidade.chao(DADOS, base, mold, rec)
    pr = praias_osm(base, muni, mar, piloto["praias"])
    print(f"praias do OSM: {len(pr)}")

    ll = Polygon([lonlat(x, y) for x, y in rec.exterior.coords])
    urb = unary_union([cidade.tiles(g.buffer(0)) for a, g in ler_shapefile_zip(
        DADOS / "ibge/areas_urbanizadas/AreasUrbanizadas2019_Brasil.zip", bbox=ll.bounds) if a.get("Tipo") == "Área urbanizada"])
    fav = favelas_no_morro(FAVELAS, urb)

    kit = {
        "_leia": "Etapa 2.6: município do Rio inteiro, mapa separado do piloto. FEITO por scripts/dados/kit_rio_completo.py: mude lá e "
                 "rode de novo. 'herda' = tudo do rio_piloto.json; chave com + acrescenta à do piloto (cidade.py: carregar_kit).",
        "herda": "rio_piloto.json", "mapName": "rsb_rio", "title": "RSB - Rio de Janeiro", "dados": "osm_rio",
        "_recortes": "polígonos (lon, lat). recorte_em_uso = o pedaço que o gerador faz; o mapa e o mod são os mesmos.",
        "recorte_em_uso": usar,
        "recortes": {"municipio": anel(rec, 6), "zona_norte": anel(rec_zn, 4)},
        "+mar": pontos_mar,
        "bairros_contorno": "bairros.json", "favelas_separadas": True, "folga_igreja": 7, "vao_favela": 2, "ruas_knoxmap": 3,
        "+bairros": tipos, "+classes": classes,
        "+mistura": {"torres": {"lote": [0.12, 0.55, 0.33], "andares": [8, 14], "predio_frente": [12, 16], "predio_fundo": 14},
                     "suburbio": {"lote": [0.12, 0.08, 0.8], "andares": [2, 4]}},
        "_vias_prontas": "avenidas desenhadas em +vias_extras (duas pistas de 10 com canteiro de 6, traçado real suavizado); as do OSM "
                         "com esse nome não entram de novo",
        "vias_prontas": PISTAS_DUPLAS + VIAS_FORA, "+vias_extras": extras,
        "+praias": pr,
        "+reservas": [{"nome": n, "tipo": t, "centro_tiles": [round(tile(lo, la).x), round(tile(lo, la).y)], "raio": r,
                       **({"osm_nomes": o} if o else {})} for n, t, lo, la, r, o in RESERVAS],
        "+favelas": fav,
        "cenas": [{"nome": "Engarrafamento da Av. Brasil", "tipo": "engarrafamento", "avenida": "Avenida Brasil"}],
    }
    txt = json.dumps(kit, ensure_ascii=False, indent=1)
    import re
    txt = re.sub(r"\[\s*(-?[\d.]+),\s*(-?[\d.]+)\s*\]", r"[\1, \2]", txt)          # pares numa linha só
    (RAIZ / "kits/cidades/rio_completo.json").write_text(txt + "\n", encoding="utf-8")
    print("recortes (tiles):", {n: [round(v) for v in g.bounds] for n, g in (("municipio", rec), ("zona_norte", rec_zn))})
    return 0


if __name__ == "__main__":
    sys.exit(main())
