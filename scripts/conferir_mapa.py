"""Conferidor automático de um mapa RSB compilado (D-50).

Confere sozinho, depois de compilar e antes de instalar, as regras que antes eram
conferidas no olho (K22). Cada problema achado em jogo e corrigido vira uma regra
aqui, para não voltar sem ser pego. Lê só os arquivos compilados (`lots`), o config
do pipeline e a lista de teleporte; não muda nada.

Regras (todas automáticas, tiradas do config; um arquivo opcional
`kits/conferencia/<nome>.json` acrescenta mínimos e ajustes):
  compilacao          todas as células do mapa compiladas
  redes_volei         rede de vôlei só dentro das quadras (U45)
  calcadao_quadras    calçadão nunca em cima de quadra (U50)
  reservas_d49        nenhum prédio nas áreas reservadas para marcos (D-49, U48)
  agua                nenhum prédio a menos de N tiles da água (U48)
  plantas_copiadas    toda loja/serviço com cópia usou a planta (U47, U22); casas e prédios
                      desenhados (casa_br/predio_br): até 5% de falta é aviso (K73)
  saidas              estacionamento das cópias ligado à pista (U41)
  marcos              plataforma de cada marco no lugar, sem árvore, com rua na entrada (Etapa 2.4)
  faixas_pedestre     faixas do KnoxMap desligadas (U46)
  quintal_proprio     casa brasileira e favela sem caixa de correio e canteiro do KnoxMap (K74)
  emendas_parede      paredes do Kit Brasil sem listra na emenda entre peças (K78)
  pecas_sem_imagem    toda peça usada tem imagem nos pacotes do jogo ou do Kit Brasil (K82)
  mobiliario_rua      orelhão, banca, ponto de ônibus, guarda-sol etc. fora de vaga, porta e pista
  cenas_estrada       filas de engarrafamento no asfalto, na mão certa e com passagem (Etapa 2.5)
  acabamento_sem_3d   acabamento de parede nosso que some no Viewpoint (K95; aviso)
  plantas_desenhadas  plantas do Kit Brasil e da Candelária: pé de escada livre, nada na frente de porta,
                      pia/fogão encostados, quarto com cama, peça proibida ou sem imagem (K79, K81, K83)
  moradias_sem_cama   prédio com quarto ou sala sem nenhuma cama (U4, K81; aviso)
  teleporte_teste     pontos do grupo TESTE dentro do mapa e fora da água
  nomes_mapa          nomes no mapa do jogo, sem nome de favela, menos Rocinha e Vidigal (U12, D-53, D-54)
  mapas_papel         mapas de papel do saque: todos do nosso mapa, sem área vazia nem nome de favela (D-57)
  nascimento          pontos de nascimento em quadrado livre, dentro de moradia, com saída para a rua
  minimos             contagens mínimas do arquivo do mapa
  variacao            contagens que caíram muito desde a última conferência (aviso)

Saída: `saida/<nome>/conferencia/relatorio.json` (o anterior vira `anterior.json`
quando o mapa compilado muda) e um resumo na tela. Código de saída 0 = tudo certo
(avisos não reprovam), 1 = alguma regra falhou.

Uso (Python do .venv do KnoxMap, da pasta do projeto):
    python -I -X utf8 scripts/conferir_mapa.py <pasta KnoxMap> <config.json>
"""
from __future__ import annotations

import collections
import csv
import glob
import hashlib
import json
import math
import os
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts" / "gerador"))

AGUA = "blends_natural_02_"
REDE = re.compile(r"^recreational_sports_01_(8[89]|9[0-3])$")
BANCO = re.compile(r"^furniture_seating_outdoor_01_(1[89]|2[0-7])$")
VARIACAO_MAX = 0.20      # queda maior que isto numa contagem, desde a última conferência, vira aviso


class Relatorio:
    def __init__(self):
        self.regras = []

    def add(self, regra, estado, detalhe, **dados):
        self.regras.append({"regra": regra, "estado": estado, "detalhe": detalhe, **dados})

    @property
    def aprovado(self):
        return not any(r["estado"] == "falha" for r in self.regras)


def _dentro(x, y, caixa):
    return caixa[0] <= x <= caixa[2] and caixa[1] <= y <= caixa[3]


def _moradias_sem_cama(lots: Path) -> tuple[int, list]:
    """U4/K81: prédios onde se mora (quarto ou sala) sem nenhuma cama em andar nenhum.

    Lê a área de cada cômodo no cabeçalho e as peças de cama de todos os andares no mapa inteiro
    (um prédio na divisa de duas células tem a cama na célula vizinha)."""
    import struct
    import zonas_historias as zh
    camas, predios = set(), []
    for cab in sorted(lots.glob("*.lotheader")):
        cx, cy = (int(v) for v in cab.stem.split("_"))
        ox, oy = cx * zh.CELL, cy * zh.CELL
        data = cab.read_bytes()
        pos = 8 if data[:4] == b"LOTH" else 4
        (n,) = struct.unpack_from("<i", data, pos); pos += 4
        nomes = []
        for _ in range(n):
            s, pos = zh._linha(data, pos)
            nomes.append(s)
        _cw, _ch, lo, hi = struct.unpack_from("<4i", data, pos); pos += 16
        (nr,) = struct.unpack_from("<i", data, pos); pos += 4
        comodos = []
        for _ in range(nr):
            nome, pos = zh._linha(data, pos)
            nivel, nrect = struct.unpack_from("<2i", data, pos); pos += 8
            comodos.append((nome, nivel, [struct.unpack_from("<4i", data, pos + 16 * i) for i in range(nrect)]))
            pos += 16 * nrect
            (nobj,) = struct.unpack_from("<i", data, pos); pos += 4 + 12 * nobj
        (nb,) = struct.unpack_from("<i", data, pos); pos += 4
        for _ in range(nb):
            (k,) = struct.unpack_from("<i", data, pos); pos += 4
            ids = struct.unpack_from(f"<{k}i", data, pos); pos += 4 * k
            cs = [comodos[i] for i in ids if 0 <= i < len(comodos)]
            if {c[0] for c in cs} & {"bedroom", "kidsbedroom", "livingroom"}:
                predios.append([(c[1], ox + x, oy + y, w, h) for c in cs for (x, y, w, h) in c[2]])
        cama = {i for i, s in enumerate(nomes) if s.startswith("furniture_bedding")}
        pack = (lots / f"world_{cx}_{cy}.lotpack").read_bytes()
        p = 8 if pack[:4] == b"LOTP" else 4
        (n,) = struct.unpack_from("<i", pack, p); p += 4
        offs = struct.unpack_from(f"<{n}q", pack, p)
        for kx in range(zh.CHUNKS):
            for ky in range(zh.CHUNKS):
                p = offs[kx * zh.CHUNKS + ky]
                if p < 0:
                    continue
                pular = 0
                for z in range(lo, hi + 1):
                    for x in range(zh.CHUNK):
                        for y in range(zh.CHUNK):
                            if pular > 0:
                                pular -= 1
                                continue
                            (c,) = struct.unpack_from("<i", pack, p); p += 4
                            if c == -1:
                                (pular,) = struct.unpack_from("<i", pack, p); p += 4
                                pular -= 1
                                continue
                            ids = struct.unpack_from(f"<{c - 1}i", pack, p + 4); p += 4 * c
                            if cama.intersection(ids):
                                camas.add((ox + kx * zh.CHUNK + x, oy + ky * zh.CHUNK + y, z))
    sem = []
    for rects in predios:
        if not any((x, y, z) in camas for z, rx, ry, w, h in rects
                   for x in range(rx, rx + w) for y in range(ry, ry + h)):
            sem.append((min(r[1] for r in rects), min(r[2] for r in rects)))
    return len(predios), sorted(sem)


def _lavadoras_moeda(tbx: Path) -> int:
    """Lavadoras e secadoras de moedas (appliances_laundry_01_004 a 015) colocadas num .tbx (U14)."""
    import xml.etree.ElementTree as ET
    r = ET.parse(tbx).getroot()
    moeda = [any(re.match(r"appliances_laundry_01_0(0[4-7]|1[2-5])$", t.get("name") or "")
                 for e in fu for t in e) for fu in r.findall("furniture")]
    return sum(1 for fl in r.findall("floor") for o in fl.findall("object")
               if o.get("type") == "furniture" and moeda[int(o.get("FurnitureTiles"))])


def hash_lots(lots: Path) -> str:
    h = hashlib.md5()
    for f in sorted(lots.iterdir()):
        if f.is_file():
            h.update(f.name.encode())
            h.update(f.read_bytes())
    return h.hexdigest()


def plantas_usadas(knox: Path, nome: str) -> tuple[dict, dict]:
    """(quantas zonas pedem cada planta, quantos prédios saíram iguais a ela)."""
    zonas = json.loads((knox / "output" / nome / f"{nome}_zones.json").read_text(encoding="utf-8")) \
        if (knox / "output" / nome / f"{nome}_zones.json").exists() else []
    if isinstance(zonas, dict):
        zonas = zonas.get("zones", [])
    pedidas = collections.Counter(p for z in zonas for p in z.get("presets", []))
    corpo = lambda t: re.sub(r"\s+", "", t[t.find("<room"):])
    alvo = {}
    for n in pedidas:
        f = knox / "presets" / "buildings" / f"{n}.tbx"
        if f.exists():
            alvo[n] = corpo(f.read_text(encoding="utf-8"))
    # plantas que só mudam de cor (casinhas, casas de bairro médio) têm os mesmos cômodos: cada
    # prédio feito conta uma vez só, repartido entre as plantas iguais na ordem dos pedidos
    grupos = collections.defaultdict(list)
    for n, a in alvo.items():
        grupos[a].append(n)
    feitos = collections.Counter()
    for f in glob.glob(str(knox / "output" / nome / "buildings" / "*.tbx")):
        c = corpo(Path(f).read_text(encoding="utf-8"))
        if c in grupos:
            feitos[c] += 1
    usadas = collections.Counter()
    for a, ns in grupos.items():
        resto = feitos[a]
        for n in sorted(ns):
            usadas[n] = min(pedidas[n], resto)
            resto -= usadas[n]
        if resto > 0:
            usadas[sorted(ns)[0]] += resto
    return dict(pedidas), {n: q for n, q in usadas.items() if q}


def conferir(knox: Path, cfg_path: Path) -> tuple[Relatorio, dict]:
    import zonas_historias as zh
    from shapely.geometry import Point, Polygon
    from shapely.strtree import STRtree

    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    nome = cfg["mapName"]
    out = knox / "output" / nome
    lots = out / "lots"
    regras_mapa = RAIZ / "kits" / "conferencia" / f"{cfg_path.stem}.json"
    extra = json.loads(regras_mapa.read_text(encoding="utf-8")) if regras_mapa.exists() else {}
    R = Relatorio()
    cont = {}

    info = json.loads((out / f"{nome}_info.json").read_text(encoding="utf-8"))
    pl = json.loads((out / "placement.json").read_text(encoding="utf-8")) if (out / "placement.json").exists() else {}
    x0, y0 = int(pl.get("cell_x") or 0) * 300, int(pl.get("cell_y") or 0) * 300
    w, h = int(info["width_tiles"]), int(info["height_tiles"])

    # compilação: uma célula de 256 para cada pedaço do mapa
    esperadas = {(cx, cy) for cx in range(x0 // 256, (x0 + w - 1) // 256 + 1)
                 for cy in range(y0 // 256, (y0 + h - 1) // 256 + 1)}
    achadas = {tuple(int(v) for v in f.stem.split("_")) for f in lots.glob("*.lotheader")}
    faltam = sorted(esperadas - achadas)
    R.add("compilacao", "ok" if not faltam else "falha",
          f"{len(achadas & esperadas)} de {len(esperadas)} células" + (f"; faltam {faltam[:5]}" if faltam else ""))

    chao, _ocup, casas = zh.ler_mapa(lots)
    agua = {k for k, p in chao.items() if p and p[0].startswith(AGUA)}
    paredes = {k for k, p in chao.items() if any(n.startswith("walls_") for n in p)}
    cont["tiles_parede"] = len(paredes)
    cont["casas_com_comodos"] = casas.get("total", 0)
    cont["casas_completas"] = casas.get("servem", 0)

    # U45: rede de vôlei só nas quadras
    quadras = [(q["rx0"] + x0, q["ry0"] + y0, q["rx1"] + x0, q["ry1"] + y0) for q in cfg.get("quadrasPraia", [])]
    redes = [k for k, p in chao.items() if any(REDE.match(n) for n in p)]
    fora = [k for k in redes if not any(_dentro(*k, c) for c in quadras)]
    cont["redes_volei"] = len(redes)
    cont["bancos"] = sum(1 for p in chao.values() for n in p if BANCO.match(n))
    R.add("redes_volei", "ok" if not fora else "falha",
          f"{len(redes)} peças de rede, {len(fora)} fora das {len(quadras)} quadras", exemplos=fora[:5])

    # U50: calçadão nunca em cima de quadra
    calc = [k for k, p in chao.items() if any(n.startswith("rsb_calcadao_01") for n in p)]
    sobre = [k for k in calc if any(_dentro(*k, c) for c in quadras)]
    cont["tiles_calcadao"] = len(calc)
    if cfg.get("calcadao"):
        R.add("calcadao_quadras", "ok" if not sobre else "falha",
              f"{len(calc)} tiles de calçadão, {len(sobre)} dentro de quadra", exemplos=sobre[:5])

    # D-49 / U48: reservas sem prédio
    reservas = cfg.get("reservasD49", [])
    if reservas:
        polis = [(r["nome"], Polygon(r["anel"])) for r in reservas]
        ruins = {}
        for x, y in paredes:
            p = Point(x + 0.5, y + 0.5)
            for n, g in polis:
                if g.contains(p):
                    ruins.setdefault(n, []).append((x, y))
        R.add("reservas_d49", "ok" if not ruins else "falha",
              f"{len(polis)} áreas reservadas; " + ("nenhuma parede dentro" if not ruins else
                                                   "; ".join(f"{n}: {len(v)} tiles de parede" for n, v in ruins.items())),
              exemplos={n: v[:3] for n, v in ruins.items()})

    # U48: prédio colado na água
    dist = int(extra.get("distancia_agua", 2))
    perto = [k for k in paredes if any((k[0] + dx, k[1] + dy) in agua
                                       for dx in range(-dist, dist + 1) for dy in range(-dist, dist + 1))]
    R.add("agua", "ok" if not perto else "falha",
          f"{len(perto)} tiles de parede a menos de {dist + 1} tiles da água", exemplos=perto[:5])

    # U47 / U22: plantas copiadas usadas
    pedidas, usadas = plantas_usadas(knox, nome)
    faltando = {n: f"{usadas.get(n, 0)} de {q}" for n, q in pedidas.items() if usadas.get(n, 0) < q}
    cont["plantas_pedidas"] = sum(pedidas.values())
    cont["plantas_usadas"] = sum(min(usadas.get(n, 0), q) for n, q in pedidas.items())
    # K73: casas e prédios de apartamento desenhados (casa_br, predio_br) às vezes perdem o lote para
    # um vizinho que o KnoxMap empurrou para fora da calçada (_clear_of); ali sai uma casa ou prédio
    # comum do KnoxMap. Até 5% deles é aviso; lojas, serviços e marcos continuam sem tolerância.
    # As quadras de favela do morro (sem rua, coladas com 1 tile de beco) perdem mais: até 10% delas.
    resid = re.compile(r"RSB Vanilla ((casa|predio|palito)_br|casa_alta|casinha|favela)_")
    so_resid = all(resid.match(n) for n in faltando)
    dentro = True
    # A casinha 7 x 8 (K81) vai nos lotes mais apertados, que o KnoxMap mais empurra; a que não cabe
    # volta a ser a casinha do KnoxMap (o que já saía antes dela): perda de casinha é só aviso.
    for grupo, teto in ((r"RSB Vanilla favela_", 0.10), (r"RSB Vanilla ((casa|predio|palito)_br|casa_alta)_", 0.05),
                        (r"RSB Vanilla casinha_", 1.0)):
        g = re.compile(grupo)
        falta_g = sum(q - usadas.get(n, 0) for n, q in pedidas.items() if g.match(n) and usadas.get(n, 0) < q)
        pedidas_g = sum(q for n, q in pedidas.items() if g.match(n))
        dentro = dentro and falta_g <= max(1, teto * pedidas_g)
    estado = "ok" if not faltando else ("aviso" if so_resid and dentro else "falha")
    if pedidas:
        R.add("plantas_copiadas", estado,
              f"{cont['plantas_usadas']} de {cont['plantas_pedidas']} prédios com a planta pedida"
              + (f"; faltam: {faltando}" if faltando else ""), por_planta=usadas)

    # K74: casas com quintal próprio (casa brasileira, favela) sem o quintal americano do KnoxMap
    com_quintal = sum(q for n, q in usadas.items() if re.match(r"RSB Vanilla (casa_br|casa_alta|casinha|favela)_", n))
    if com_quintal:
        marca = knox / "output" / nome / "rsb_quintal_proprio.txt"
        achados = marca.exists()
        n_fora = int(marca.read_text(encoding="utf-8").strip() or 0) if achados else 0
        R.add("quintal_proprio", "ok" if n_fora >= com_quintal else "falha",
              f"{com_quintal} casas com quintal próprio; {n_fora} sem o quintal americano do KnoxMap"
              + ("" if achados else " (sem output/<mapa>/rsb_quintal_proprio.txt: troca do K74 desligada?)"))

    # K78: emenda entre peças de parede do Kit Brasil (listra a cada tile)
    sys.path.insert(0, str(RAIZ / "scripts"))
    import conferir_emendas as CE
    import contextlib, io
    with contextlib.redirect_stdout(io.StringIO()) as saida_ce:
        sys.argv_ce, sys.argv = sys.argv, ["conferir_emendas.py", str(RAIZ / "kits" / "tiles")]
        try:
            ruim = CE.main()
        finally:
            sys.argv = sys.argv_ce
    linhas_ce = [l for l in saida_ce.getvalue().splitlines() if not l.endswith(": ok")]
    R.add("emendas_parede", "falha" if ruim else "ok",
          "; ".join(linhas_ce) if ruim else "paredes do Kit Brasil sem listra na emenda entre peças")

    # K82: peça sem imagem (na lista do jogo mas fora dos pacotes) vira "?" vermelho no jogo
    import conferir_imagens as CI
    sem_img = CI.sem_imagem(lots)
    R.add("pecas_sem_imagem", "falha" if sem_img else "ok",
          (f"{len(sem_img)} peças sem imagem no jogo nem no Kit Brasil" if sem_img
           else "toda peça usada tem imagem"), exemplos=sem_img[:10])
    # Etapa 2.5: engarrafamentos (scripts/gerador/cenas.py)
    if cfg.get("cenas"):
        import cenas as CN
        if not (out / "rsb_cenas.json").exists():
            R.add("cenas_estrada", "falha", "sem output/<mapa>/rsb_cenas.json: cenas.preparar não rodou")
        else:
            plano = CN.ler_plano(out)
            c = CN.conferir(chao, plano, lots, cfg.get("tetoZumbis", 7))
            vazias = [i["nome"] for i in plano["resumo"] if not i["zonas"]]
            cont["vagas_engarrafamento"] = c["vagas"]
            R.add("cenas_estrada", "falha" if c["erros"] or vazias else "ok",
                  f"{c['zonas']} zonas, {c['vagas']} vagas, {c['erros']} erros; zumbis máx {c['zumbis_max']}"
                  + (f"; sem fila: {vazias}" if vazias else ""), exemplos=c["exemplos"])

    # Mobiliário de rua e de praia (scripts/gerador/mobiliario_rua.py)
    if (out / "rsb_mobiliario_rua.json").exists():
        import mobiliario_rua as MR
        e = MR.conferir(lots, cfg)
        R.add("mobiliario_rua", "falha" if e else "ok",
              f"{len(e)} peças mal postas" if e else "peças de rua e praia fora de vaga, porta, pista e prédio",
              exemplos=e[:10])

    # K95: acabamento de parede que aparece no isométrico e some no Viewpoint (attached sem WallOverlay)
    sem3d = CI.acabamento_sem_3d(lots)
    R.add("acabamento_sem_3d", "aviso" if sem3d else "ok",
          (f"{len(sem3d)} peças de acabamento somem no Viewpoint" if sem3d
           else "acabamentos de parede com 3D"), exemplos=sem3d[:10])

    # K79/K81/K82/K83: plantas desenhadas à mão (escada, ambiente com sentido, peça sem imagem).
    # Parede "solta" é só aviso: a nave e as torres da Candelária e o CIEP têm parede alta de propósito.
    import conferir_tbx as CT
    graves, avisos_t = {}, 0
    plantas = [a for a in sorted((RAIZ / "kits" / "lojas" / "brasil").glob("*.tbx"))
               if a.stem != "casa_laje_exemplo"]      # só exemplo para o BuildingEd, não vai ao mapa
    plantas.append(RAIZ / "kits" / "marcos" / "candelaria_E.tbx")
    for arq in plantas:
        pr = CT.conferir(arq)
        g = [p for p in pr if " solta em " not in p]
        avisos_t += len(pr) - len(g)
        if g:
            graves[arq.name] = g[:3]
    R.add("plantas_desenhadas", "falha" if graves else "ok",
          f"{len(plantas)} plantas desenhadas; " + (f"{len(graves)} com problema" if graves else "escadas, ambientes e peças certos")
          + (f" ({avisos_t} paredes altas sem cômodo, de propósito)" if avisos_t else ""), exemplos=dict(list(graves.items())[:5]))

    # U41: estacionamento ligado à pista
    if cfg.get("saidasEstacionamento"):
        import saidas as S
        from calcadao import e_asfalto
        pilha = lambda x, y: chao.get((x, y), [])
        ruins = []
        for s in cfg["saidasEstacionamento"]:
            dx, dy = S.PASSO[s["lado"]]
            linhas = S.linhas_da_rampa(s, pilha)
            if linhas is None:
                ruins.append(f"lote {s['x0']},{s['y0']}: estacionamento não achado")
                continue
            soltas = [(bx, by) for bx, by in linhas if not e_asfalto(pilha(bx + dx, by + dy))]
            if soltas:
                ruins.append(f"lote {s['x0']},{s['y0']}: {len(soltas)} de {len(linhas)} linhas sem asfalto logo depois do estacionamento")
        R.add("saidas", "ok" if not ruins else "falha",
              f"{len(cfg['saidasEstacionamento'])} estacionamentos" + ("; todos ligados à pista" if not ruins else "; " + "; ".join(ruins)))

    # Etapa 2.4: plataforma de cada marco carimbada, sem árvore/parede, com rua na entrada
    if cfg.get("marcos"):
        import marcos as MK
        ruins = MK.conferir(lots, cfg["marcos"])
        R.add("marcos", "ok" if not ruins else "falha",
              f"{len(cfg['marcos'])} marcos" + ("; plataformas e entradas certas" if not ruins else "; " + "; ".join(ruins)))

    # D-28 (04/12/2026): morro só visual com a base fechada (ninguém sobe andando)
    if cfg.get("morrosVisuais") and cfg.get("relevo"):
        import morro_visual as MV
        ruins = MV.conferir(lots, cfg)
        R.add("morros_visuais", "ok" if not ruins else "falha",
              f"{len(cfg['morrosVisuais'])} morros" + ("; base fechada, rocha no lugar" if not ruins else "; " + "; ".join(ruins)))

    # K69: o KnoxMap põe uma agulha de campanário (pilha de ramps_01_19) ao lado de toda
    # igreja; prédio-marco desenhado (paredes do Kit Brasil) não pode ganhar uma
    agulhas = [k for k, p in chao.items() if "ramps_01_19" in p]
    coladas = [k for k in agulhas if any(any(n.startswith("rsb_paredes_") for n in chao.get((k[0] + dx, k[1] + dy), []))
                                         for dx in range(-2, 3) for dy in range(-2, 3))]
    R.add("agulhas_marcos", "ok" if not coladas else "falha",
          f"{len(agulhas)} agulhas de igreja do KnoxMap; " + ("nenhuma colada em prédio desenhado" if not coladas
                                                               else f"{len(coladas)} coladas em prédio desenhado"),
          exemplos=coladas[:5])

    # U4/K81: onde se mora tem cama. Restam só prédios estreitos do KnoxMap (palitos da orla,
    # quiosque): aviso, para não travar a instalação; a contagem entra na variação.
    n_mor, sem_cama = _moradias_sem_cama(lots)
    cont["moradias_sem_cama"] = len(sem_cama)
    R.add("moradias_sem_cama", "ok" if not sem_cama else "aviso",
          f"{n_mor} prédios com quarto ou sala; {len(sem_cama)} sem nenhuma cama", exemplos=sem_cama[:10])

    # U14: porão de casa/apartamento com lavanderia de moedas (fileiras de máquinas)
    poroes, moedas = 0, {}
    for f in (out / "buildings").glob("*_bsmt.tbx"):
        poroes += 1
        n = _lavadoras_moeda(f)
        if n:
            moedas[f.stem] = n
    cont["poroes"] = poroes
    R.add("poroes_lavanderia", "ok" if not moedas else "falha",
          f"{poroes} porões; " + ("nenhum com lavanderia de moedas" if not moedas else
                                  f"{len(moedas)} com lavanderia de moedas ({sum(moedas.values())} máquinas)"),
          exemplos=dict(list(moedas.items())[:5]))

    # U46
    R.add("faixas_pedestre", "ok" if cfg.get("semFaixasPedestre") else "aviso",
          "faixas de pedestre do KnoxMap desligadas" if cfg.get("semFaixasPedestre")
          else "config sem \"semFaixasPedestre\": o KnoxMap pinta faixas em todo cruzamento calculado (U46)")

    # pontos do grupo TESTE do teleporte
    tel = json.loads((RAIZ / "kits" / "marcos" / "teleporte.json").read_text(encoding="utf-8"))
    # "mapa" no grupo = mapName do mapa que ele testa (sem ele, o Rio piloto)
    teste = [p for g in tel.get("grupos", []) if g["grupo"].startswith("TESTE")
             and g.get("mapa", "rsb_rio_piloto") == cfg["mapName"] for p in g["pontos"] if "tile" in p]
    ruins = []
    for p in teste:
        x, y = p["tile"]
        if not (x0 <= x < x0 + w and y0 <= y < y0 + h):
            continue                     # ponto de outro mapa
        pil = chao.get((x, y), [])
        if not pil or pil[0].startswith(AGUA):
            ruins.append(f"{p['nome']} ({x}, {y}): água ou vazio")
        elif (x, y) in paredes:
            ruins.append(f"{p['nome']} ({x}, {y}): dentro de uma parede")
    R.add("teleporte_teste", "ok" if not ruins else "falha",
          f"{len(teste)} pontos no grupo TESTE" + ("; todos em chão andável" if not ruins else "; " + "; ".join(ruins)))

    # contagens do KnoxMap
    pc = out / f"{nome}_placements.csv"
    if pc.exists():
        linhas = list(csv.DictReader(pc.open(encoding="utf-8")))
        cont["predios"] = len(linhas)
        for k, v in collections.Counter(r["kind"] for r in linhas).items():
            cont[f"predios_{k}"] = v

    minimos = extra.get("minimos", {})
    baixos = {k: f"{cont.get(k, 0)} < {v}" for k, v in minimos.items() if cont.get(k, 0) < v}
    if minimos:
        R.add("minimos", "ok" if not baixos else "falha",
              f"{len(minimos)} mínimos do mapa" + (f"; abaixo: {baixos}" if baixos else "; todos atingidos"))
    # U12 / Etapa 2.6: nomes no mapa do jogo e pontos de nascimento (montados numa pasta de trabalho)
    import nascimento
    import nomes_mapa
    pasta_t = RAIZ / "saida" / cfg_path.stem / "maps"
    try:
        nomes_mapa.gravar(knox, nome, pasta_t / "principal")
        nascimento.gravar(knox, nome, pasta_t, "principal")
        for regra, e in (("nomes_mapa", nomes_mapa.conferir(knox, nome, pasta_t / "principal")),
                         ("nascimento", nascimento.conferir(knox, nome, pasta_t, "principal"))):
            R.add(regra, "falha" if e else "ok", "; ".join(e[:5]) or "sem erros")
        import mapas_papel
        mapas_papel.gravar(knox, nome, pasta_t.parent, "principal")
        e = mapas_papel.conferir(knox, nome, pasta_t.parent, "principal")
        R.add("mapas_papel", "falha" if e else "ok", "; ".join(e[:5]) or "sem erros")
    except (Exception, SystemExit) as e:
        R.add("nomes_mapa", "falha", f"não deu para montar os nomes e os pontos de nascimento: {e!r}")
    return R, cont


def main() -> int:
    knox, cfg_path = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    pasta = RAIZ / "saida" / cfg_path.stem / "conferencia"
    pasta.mkdir(parents=True, exist_ok=True)
    R, cont = conferir(knox, cfg_path)
    h = hash_lots(knox / "output" / cfg["mapName"] / "lots")
    atual, ant = pasta / "relatorio.json", pasta / "anterior.json"
    if atual.exists():
        velho = json.loads(atual.read_text(encoding="utf-8"))
        if velho.get("hash_lots") != h:
            atual.replace(ant)               # versão nova do mapa: a última vira a anterior
    if ant.exists():
        antes = json.loads(ant.read_text(encoding="utf-8")).get("contagens", {})
        caiu = {k: f"{antes[k]} -> {v}" for k, v in cont.items()
                if isinstance(antes.get(k), int) and antes[k] >= 20 and v < antes[k] * (1 - VARIACAO_MAX)}
        R.add("variacao", "aviso" if caiu else "ok",
              "nenhuma contagem caiu mais de 20% desde a versão anterior" if not caiu
              else f"caíram mais de 20% desde a versão anterior: {caiu}")
    rel = {"mapa": cfg["mapName"], "config": str(cfg_path), "hash_lots": h,
           "aprovado": R.aprovado, "regras": R.regras, "contagens": cont}
    atual.write_text(json.dumps(rel, ensure_ascii=False, indent=1), encoding="utf-8")
    marca = {"ok": "OK   ", "falha": "FALHA", "aviso": "AVISO"}
    print(f"Conferência de {cfg['mapName']}:")
    for r in R.regras:
        print(f"  {marca[r['estado']]} {r['regra']}: {r['detalhe']}")
    print(f"  contagens: {json.dumps(cont, ensure_ascii=False)}")
    print("RESULTADO:", "APROVADO" if R.aprovado else "REPROVADO", f"({atual})")
    return 0 if R.aprovado else 1


if __name__ == "__main__":
    sys.exit(main())
