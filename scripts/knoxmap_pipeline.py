"""Roda o caminho completo do KnoxMap sem abrir a janela (Etapa 0.2, T1/T7).

Usa o próprio servidor do KnoxMap por dentro (Flask test_client), na mesma
ordem da janela: gerar mapa -> prédios -> compilar -> instalar.

Uso (rodar com o Python do .venv do KnoxMap):
    .venv\\Scripts\\python -I <este arquivo> <pasta do KnoxMap> <config.json>

O config.json tem: mapName, title, modId, south, west, north, east,
metersPerTile e, opcionalmente, settings, sketch e drawnOnly (T7).
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path


def main() -> int:
    knox, cfg_path = sys.argv[1], sys.argv[2]
    with open(cfg_path, encoding="utf-8") as fh:
        cfg = json.load(fh)
    os.chdir(knox)
    sys.path.insert(0, knox)
    from app import app  # noqa: E402

    client = app.test_client()
    name = cfg["mapName"]

    # Etiquetas extras permitidas nos desenhos (ex.: "shop", "amenity" para o
    # tipo de loja). O KnoxMap só deixa passar as da lista EXTRA_TAGS; aqui, no
    # nosso próprio script, a lista é ampliada sem mexer nos arquivos dele.
    if cfg.get("extraTags"):
        from generator import sketch as _sk
        _sk.EXTRA_TAGS.update(cfg["extraTags"])

    # D-37: assinatura do KnoxMap no chão, uma vez só e num lugar escolhido.
    # "assinatura": false = não pinta neste pedaço; {"mundo": [x, y]} = pinta no
    # lugar livre mais perto desse tile do mundo (o KnoxMap usa a casa de
    # nascimento). Sem a chave, fica o comportamento original dele.
    if "assinatura" in cfg:
        from knoxbuild import credit_ground as _cg
        ass = cfg["assinatura"]
        if ass is False:
            _cg.paint = lambda ground, veg, free, rows: None
        elif ass:
            cx, cy = cfg.get("cell", [0, 0])
            alvo = (int(ass["mundo"][0]) - cx * 300, int(ass["mundo"][1]) - cy * 300)
            _cg.spawn_house = lambda rows: alvo

    # U46: faixa de pedestre + linha de parada da 1.8.6 em todo cruzamento calculado.
    # No modo de ruas 2 o asfalto é refeito no traçado do jogo e as faixas ficam fora
    # do lugar do cruzamento (e o jogo base não tem faixa). "semFaixasPedestre": true
    # desliga. K42: o roads.py importou o nome, então a troca é no módulo roads.
    if cfg.get("semFaixasPedestre"):
        from generator.rendering import roads as _roads
        _roads.paint_crossings = lambda veg, landscape, buckets, proj: {
            "crosswalk": 0, "stop_line": 0, "kerb_cut": 0}
        print("faixas de pedestre do KnoxMap: desligadas (U46)", flush=True)

    # K74 (04/12/2026): o KnoxMap enfeita toda casa com quintal americano (caminho, caixa de
    # correio, lixeira, canteiro de flores, entrada de carro com cobertura), e o que não é casa
    # ganha canteiros, bancos e entulho em volta. A casa brasileira (muro, portão e garagem
    # próprios) e as quadras de favela (becos) já trazem o quintal delas: essas saem da lista que o
    # `paint_paths` enfeita (o chão delas continua ocupado, nada é pintado por cima). O build.py
    # importa o paint_paths na hora de chamar, então a troca no módulo yards vale (K42). A saída do
    # build não chega ao log do pipeline: a contagem vai para output/<mapa>/rsb_quintal_proprio.txt.
    if cfg.get("quintaisProprios", True):
        from knoxbuild import yards as _yards
        _paint_original = _yards.paint_paths
        _marcas = ("rsb_muros_casa_01", "rsb_paredes_favela_01")

        def _paint_sem_quintal(out_dir, map_name, rows, *a, **kw):
            novos, n = [], 0
            for r in rows:
                try:
                    txt = Path(out_dir, "buildings", r["file"]).read_text(encoding="utf-8", errors="replace")
                except OSError:
                    txt = ""
                # qualquer tipo de lote (casa, ou casa que o KnoxMap marcou com outro tipo):
                # o enfeite de outros tipos (canteiro, banco, pneu) também não serve aqui
                if any(m in txt for m in _marcas):
                    n += 1
                    continue
                novos.append(r)
            Path(out_dir, "rsb_quintal_proprio.txt").write_text(str(n), encoding="utf-8")
            return _paint_original(out_dir, map_name, novos, *a, **kw)

        _yards.paint_paths = _paint_sem_quintal

    # K48: no modo de ruas 2 o KnoxMap redesenha as ruas e arrasta o resto junto
    # (octilinear._carry), canto por canto, num campo de 4 em 4 tiles: cantos de um
    # mesmo prédio andam diferente e o retângulo entorta (a farmácia 14 x 19 chegava
    # 15,6 x 18,5, perdia a planta copiada). Aqui o prédio anda inteiro, pelo
    # deslocamento do centro: continua seguindo a rua, sem mudar de forma.
    # "prediosRigidos": false volta ao original. O _carry é chamado pelo próprio
    # módulo octilinear (nome global), então a troca no módulo vale (K42).
    if cfg.get("prediosRigidos", True):
        from generator import octilinear as _oc
        _carry_orig = _oc._carry

        def _carry_rigido(features, roads, move):
            road_ids = {id(f) for f in roads}
            predios, outros = [], []
            for f in features:
                g = f.geometry
                if (id(f) not in road_ids and f.kind == "way" and "building" in (f.tags or {})
                        and g and len(g) >= 4 and not isinstance(g[0][0], (list, tuple))):
                    predios.append(f)
                else:
                    outros.append(f)
            for f in predios:
                anel = f.geometry[:-1] if f.geometry[0] == f.geometry[-1] else f.geometry
                lat = sum(p[0] for p in anel) / len(anel)
                lon = sum(p[1] for p in anel) / len(anel)
                nlat, nlon = move(lat, lon)
                f.geometry = [(a + nlat - lat, b + nlon - lon) for a, b in f.geometry]
            _carry_orig(outros, roads, move)
        _oc._carry = _carry_rigido
        print("prédios arrastados inteiros pelas ruas redesenhadas (K48)", flush=True)

    # Decoração das lojas: troca peças de um tipo de loja (ex.: gunstore) só
    # durante esta execução, sem mexer nos arquivos do KnoxMap.
    if cfg.get("storeOverrides"):
        from knoxbuild import interiors as _it
        for _kind, _over in cfg["storeOverrides"].items():
            _it.STORES[_kind] = {**_it.STORES.get(_kind, {}), **_over}

    # D-42: legenda do mapa do jogo igual à do Knox County. A tabela do KnoxMap
    # não tem polícia nem bombeiros: caíam em "yes", que o mapa pinta como
    # residencial. No original os dois são "CommunityServices" (conferido no
    # worldmap.xml de Muldraugh: delegacias 9_54 e 7_23, quartéis 23_20 e 47_27).
    from knoxbuild import worldmap as _wm
    _wm.BUILDING_VALUE.update({"police": "CommunityServices", "fire": "CommunityServices",
                               "garage": "Industrial", "fuel": "RetailAndCommercial",
                               "hotel": "Hospitality"})
    # Farmácia é "Medical" no original (RoomTone Pharmacy), mas para o KnoxMap é uma
    # loja ("shop"), e o mapa só recebe o tipo e o contorno de cada prédio (o nome,
    # só de prédio "notável"). As farmácias são achadas pela posição: o prédio que
    # contém o centro de uma farmácia do nosso desenho vira "medical".
    def _centro(f):
        anel = f["geometry"]["coordinates"][0]
        return (sum(p[1] for p in anel) / len(anel), sum(p[0] for p in anel) / len(anel))
    _farmacias = [_centro(f) for f in cfg.get("sketch", {}).get("features", [])
                  if f.get("geometry", {}).get("type") == "Polygon"
                  and (f.get("properties", {}).get("tags") or {}).get("shop") in ("chemist", "pharmacy")]
    _escrever_mapa = _wm.write

    def _mapa_com_legenda(out_dir, map_name, proj, info, buildings):
        from shapely.geometry import Point, Polygon
        pontos = [Point(proj.to_px(lat, lon)) for lat, lon in _farmacias]
        # prédio-marco com legenda própria (ex.: hotel desenhado como "townhall" para
        # o KnoxMap não dividir): pelo nome, que ele guarda por ser prédio público
        legenda = {(f.get("properties", {}).get("tags") or {}).get("name"): (f.get("properties", {}).get("tags") or {}).get("rsb_legenda")
                   for f in cfg.get("sketch", {}).get("features", [])
                   if (f.get("properties", {}).get("tags") or {}).get("rsb_legenda")}
        novos = []
        for px, kind, nome in buildings:
            if nome in legenda:
                kind = legenda[nome]
            if kind == "shop" and len(px) >= 3 and any(Polygon(px).buffer(0.5).contains(q) for q in pontos):
                kind = "medical"
            novos.append((px, kind, nome))
        print(f"legenda: {sum(1 for _p, k, _n in novos if k == 'medical')} prédios médicos "
              f"({len(pontos)} farmácias no desenho)", flush=True)
        return _escrever_mapa(out_dir, map_name, proj, info, novos)
    _wm.write = _mapa_com_legenda

    def post(route: str, body: dict) -> dict:
        t0 = time.time()
        r = client.post(route, json=body)
        data = r.get_json(silent=True) or {}
        print(f"{route}: HTTP {r.status_code} em {time.time() - t0:.0f}s", flush=True)
        short = {k: v for k, v in data.items() if not isinstance(v, (list, dict))}
        print("  ", json.dumps(short, ensure_ascii=False)[:1500], flush=True)
        if r.status_code >= 400:
            raise SystemExit(f"falhou em {route}")
        return data

    def drawn_as_download() -> None:
        """Mapa só desenhado (drawnOnly): o mapa de papel (tecla M) do KnoxMap
        lê ruas, água e mata apenas do "download" do OSM guardado ao lado do
        mapa. Sem download, ele sai só com os prédios (problema U12). Aqui os
        nossos desenhos são gravados nesse mesmo formato."""
        if not cfg.get("drawnOnly") or "sketch" not in cfg:
            return
        from pathlib import Path
        from generator import osm, sketch
        out = Path(knox) / "output" / name
        info = json.loads((out / f"{name}_info.json").read_text(encoding="utf-8"))
        feats = sketch.features(cfg["sketch"])
        osm.save_cache(str(out / info["osm_cache"]), tuple(info["osm_bbox"]), feats)
        print(f"mapa de papel: {len(feats)} desenhos gravados como download", flush=True)

    def install() -> None:
        post("/api/install", {"mapName": name, "title": cfg.get("title", name),
                              "modId": cfg.get("modId", name)})
        extras_knoxmap()
        kit_tiles()
        loot_kit()
        viewpoint_marcos()
        viewpoint_kit()
        relevo()
        zonas_historias()
        cenas_estrada()
        teleporte_debug()
        satelite()
        nomes_e_nascimento()

    def nomes_e_nascimento() -> None:
        """Etapa 2.6 (U12): nomes no mapa do jogo e pontos de nascimento por bairro
        (scripts/gerador/nomes_mapa.py e nascimento.py). As pastas "RSB Nascer - <região>" só têm
        map.info e spawnpoints.lua: a pasta do mapa é sempre a que tem .lotheader."""
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).resolve().parent / "gerador"))
        import mapas_papel
        import nascimento
        import nomes_mapa
        try:
            nomes_mapa.achar_kit(name)
        except SystemExit:
            return   # mapa de teste sem kit de cidade
        maps = Path.home() / "Zomboid" / "mods" / cfg.get("modId", name) / "common/media/maps"
        pasta = next(maps.glob("*/*.lotheader")).parent
        print("nomes:", nomes_mapa.gravar(knox, name, pasta), flush=True)
        print("nascimento:", nascimento.gravar(knox, name, maps, pasta.name), flush=True)
        # D-57: os mapas de papel do saque passam a ser do nosso mapa (scripts/gerador/mapas_papel.py)
        print("mapas de papel:", mapas_papel.gravar(knox, name, maps.parent, pasta.name), flush=True)

    def loot_kit() -> None:
        """Loot da banca de jornal: o recipiente "shelvesmag" fora de loja não tem lista no jogo
        (só dentro de livraria, posto etc.). Usa as listas de revista do próprio jogo (D-19)."""
        if not cfg.get("calcadao"):
            return
        from pathlib import Path
        lua = Path.home() / "Zomboid" / "mods" / cfg.get("modId", name) / "common/media/lua/server/Items/RSB_Distribuicao.lua"
        lua.parent.mkdir(parents=True, exist_ok=True)
        lua.write_text(
            "-- Real Sudeste Brasil: revistas e jornais na banca de jornal (so listas do proprio jogo).\n"
            "local function banca()\n"
            "    local t = Distributions and Distributions[1]\n"
            "    if not t or not t.all or t.all.shelvesmag then return end\n"
            "    t.all.shelvesmag = { procedural = true, procList = {\n"
            "        { name = \"MagazineRackMixed\", min = 1, max = 99, weightChance = 100 },\n"
            "        { name = \"MagazineRackNewspaper\", min = 1, max = 4, weightChance = 80 },\n"
            "    } }\n"
            "end\n"
            "Events.OnPreDistributionMerge.Add(banca)\n", encoding="utf-8")
        print("loot da banca de jornal:", lua, flush=True)

    def cenas_estrada() -> None:
        """Etapa 2.5 (D-18): zonas de engarrafamento no objects.lua do mod (scripts/gerador/cenas.py)."""
        if not cfg.get("cenas"):
            return
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).resolve().parent / "gerador"))
        import cenas as _cenas
        mod = Path.home() / "Zomboid" / "mods" / cfg.get("modId", name)
        objs = sorted(mod.glob("common/media/maps/*/objects.lua"))
        if not objs:
            raise SystemExit(f"objects.lua do mod não encontrado em {mod}")
        print("cenas:", _cenas.aplicar(Path(knox) / "output" / name, objs[0]), flush=True)

    def extras_knoxmap() -> None:
        """K94: o KnoxMap põe no mod duas coisas que o projeto não quer: um fuzil M16 garantido
        numa delegacia (fere o D-19, armas no equilíbrio do jogo base) e o menu "Reset loot"
        para qualquer jogador. O fuzil sai; o menu fica só no modo debug (útil nos testes)."""
        from pathlib import Path
        lua = Path.home() / "Zomboid" / "mods" / cfg.get("modId", name) / "common/media/lua"
        fora = sorted((lua / "server" / "KnoxMap").glob("KnoxMapGunCache*.lua"))
        for f in fora:
            f.unlink()
        menu = lua / "client" / "KnoxMap" / "KnoxMapResetLoot.lua"
        trava = "if not getDebug() then return end -- RSB: so no modo debug (K94)\n"
        if menu.exists():
            texto = menu.read_text(encoding="utf-8")
            if not texto.startswith(trava):
                menu.write_text(trava + texto, encoding="utf-8")
        print(f"extras do KnoxMap: {len(fora)} arquivos do fuzil garantido fora; Reset loot só no debug", flush=True)

    def viewpoint_marcos() -> None:
        """D-07, Etapa 2.4: modelos 3D dos marcos para o Viewpoint (opcional). Copia
        kits/viewpoint/rsb_marcos (scripts/gerador/marco_folha.py) para
        <mod>/common/media/modelpacks/rsb_marcos e grava o Lua que registra o pacote, como o
        Viewpoint Living Props (Viewpoint.ModelPacks.register com dois textos fixos, que o
        Viewpoint também lê do arquivo). Sem o Viewpoint, o Lua não faz nada e o jogo
        mostra as peças isométricas."""
        import shutil
        from pathlib import Path
        if not any(m.get("modelo") for m in cfg.get("marcos") or []):
            return
        raiz = Path(__file__).resolve().parent.parent
        pac = raiz / "kits" / "viewpoint" / "rsb_marcos"
        if not (pac / "pack.properties").exists():
            print("viewpoint: pacote ainda não montado (rode scripts/gerador/marco_folha.py)", flush=True)
            return
        mod_id = cfg.get("modId", name)
        media = Path.home() / "Zomboid" / "mods" / mod_id / "common" / "media"
        destino = media / "modelpacks" / "rsb_marcos"
        if destino.exists():
            shutil.rmtree(destino)
        shutil.copytree(pac, destino)
        lua = media / "lua" / "client" / "RSB" / "RSB_Viewpoint.lua"
        lua.parent.mkdir(parents=True, exist_ok=True)
        lua.write_text(
            "-- Real Sudeste Brasil: modelos 3D dos marcos para o Viewpoint (opcional).\n"
            "-- Sem o Viewpoint nada acontece e o jogo mostra as pecas isometricas.\n"
            "local feito = false\n"
            "local function registrar()\n"
            "    if feito or not Viewpoint or not Viewpoint.ModelPacks then return end\n"
            f"    local ok, res = pcall(Viewpoint.ModelPacks.register, \"{mod_id}\", "
            "\"media/modelpacks/rsb_marcos/pack.properties\")\n"
            "    if ok and res then feito = true elseif not ok then print(\"[RSB] Viewpoint: \" .. tostring(res)) end\n"
            "end\n"
            "registrar()\n"
            "Events.OnGameBoot.Add(registrar)\n"
            "Events.OnGameStart.Add(registrar)\n", encoding="utf-8")
        n = sum(1 for l in (pac / "pack.properties").read_text(encoding="utf-8").splitlines() if l.startswith("bind."))
        print(f"viewpoint: {n} peças ligadas a modelos 3D -> {destino}", flush=True)
        # K61: cor e forma dos marcos no mundo distante do Viewpoint (lido pelo addon rsb_relevo)
        sys.path.insert(0, str(raiz / "scripts" / "gerador"))
        import marco_longe as _ml
        n = _ml.gravar(raiz / "kits" / "tiles", media / "relevo" / "rsb_longe.txt")
        print(f"viewpoint: {n} peças de marco com cor de longe -> {media / 'relevo' / 'rsb_longe.txt'}", flush=True)
        # K87: o addon rsb-marcos do Viewpoint desenha o marco inteiro em qualquer distância
        try:
            sys.path.insert(0, str(raiz / "scripts"))
            import addon_marcos as _am
            n = _am.instalar(media, cfg.get("marcos") or [])
            print(f"viewpoint: addon rsb-marcos com {n} marco(s) -> {media / 'viewpoint' / 'addons'}", flush=True)
        except BaseException as e:  # o mapa não depende do addon
            print(f"viewpoint: addon rsb-marcos não instalado ({e})", flush=True)

    def viewpoint_kit() -> None:
        """D-07 (usuário, 04/12/2026: toda peça nova com modelo 3D): modelos 3D dos objetos do
        Kit Brasil (tanque, caixa d'água..., scripts/gerador/kit_3d.py) para o Viewpoint, num
        pacote à parte (kits/viewpoint/rsb_kit), registrado como o dos marcos."""
        import shutil
        from pathlib import Path
        raiz = Path(__file__).resolve().parent.parent
        pac = raiz / "kits" / "viewpoint" / "rsb_kit"
        if not (pac / "pack.properties").exists():
            print("viewpoint: pacote do Kit Brasil ainda não montado (rode scripts/gerador/kit_3d.py)", flush=True)
            return
        mod_id = cfg.get("modId", name)
        media = Path.home() / "Zomboid" / "mods" / mod_id / "common" / "media"
        destino = media / "modelpacks" / "rsb_kit"
        if destino.exists():
            shutil.rmtree(destino)
        shutil.copytree(pac, destino)
        lua = media / "lua" / "client" / "RSB" / "RSB_ViewpointKit.lua"
        lua.parent.mkdir(parents=True, exist_ok=True)
        lua.write_text(
            "-- Real Sudeste Brasil: modelos 3D dos objetos do Kit Brasil para o Viewpoint (opcional).\n"
            "local feito = false\n"
            "local function registrar()\n"
            "    if feito or not Viewpoint or not Viewpoint.ModelPacks then return end\n"
            f"    local ok, res = pcall(Viewpoint.ModelPacks.register, \"{mod_id}\", "
            "\"media/modelpacks/rsb_kit/pack.properties\")\n"
            "    if ok and res then feito = true elseif not ok then print(\"[RSB] Viewpoint kit: \" .. tostring(res)) end\n"
            "end\n"
            "registrar()\n"
            "Events.OnGameBoot.Add(registrar)\n"
            "Events.OnGameStart.Add(registrar)\n", encoding="utf-8")
        n = sum(1 for l in (pac / "pack.properties").read_text(encoding="utf-8").splitlines() if l.startswith("bind."))
        print(f"viewpoint: {n} peças do Kit Brasil com modelo 3D -> {destino}", flush=True)

    def relevo() -> None:
        """Etapa 2.7 (D-26/D-27): arquivo de alturas do relevo visual do Viewpoint
        (scripts/gerador/relevo.py) em <mod>/common/media/relevo/rsb_relevo.bin, lido pelo
        addon opcional rsb_relevo (Java/ZombieBuddy, scripts/addon_relevo.py, que também é
        reinstalado aqui). Sem o addon, o arquivo fica parado e nada muda."""
        import shutil
        from pathlib import Path
        rcfg = cfg.get("relevo")
        if not rcfg:
            return
        raiz = Path(__file__).resolve().parent.parent
        dem = raiz / rcfg["dem"]
        if not dem.exists():
            print(f"relevo: falta o DEM {dem} (Copernicus GLO-30, ver relevo.py)", flush=True)
            return
        sys.path.insert(0, str(raiz / "scripts" / "gerador"))
        sys.path.insert(0, str(raiz / "scripts"))
        import relevo as _rel
        media = Path.home() / "Zomboid" / "mods" / cfg.get("modId", name) / "common" / "media"
        mapas = [p for p in (media / "maps").glob("*/map.info") if any(p.parent.glob("*.lotheader"))]
        if not mapas:
            print("relevo: pasta do mapa instalado não achada", flush=True)
            return
        pasta = raiz / "saida" / name / "relevo"
        # K66: túneis (rua na superfície no mapa) viram corte no morro; traçado em tiles do gerador
        tuneis = []
        debug = raiz / "saida" / name.removeprefix("rsb_") / "ruas_debug.json"
        if debug.exists():
            esq = json.loads(debug.read_text(encoding="utf-8")).get("esqueleto") or []
            tuneis = [e for e in esq if (e.get("nome") or "").startswith(("Túnel", "Tunel"))]
        res = _rel.gerar(Path(knox) / "output" / name / "lots", dem, pasta / "rsb_relevo.bin",
                         mapas[0].parent.name, {"relevo": rcfg, "marcos": cfg.get("marcos") or [],
                                                "tuneis": tuneis},
                         pasta / "relevo.png")
        destino = media / "relevo" / "rsb_relevo.bin"
        destino.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(pasta / "rsb_relevo.bin", destino)
        print("relevo:", json.dumps(res, ensure_ascii=False), flush=True)
        # D-27 (04/12/2026): a principal tem a cidade a 1:15 ("cidade_real" no kit). A outra versão
        # (a principal sem essa chave, ou 1:6,7 em tudo com ela) fica guardada ao lado;
        # "RSB.bat relevo <mapa> cidade|normal" troca a que o addon lê.
        principal = "cidade" if rcfg.get("cidade_real") else "normal"
        outra = "normal" if principal == "cidade" else "cidade"
        shutil.copy2(pasta / "rsb_relevo.bin", media / "relevo" / f"rsb_relevo_{principal}.bin")
        rc = _rel.gerar(Path(knox) / "output" / name / "lots", dem, pasta / f"rsb_relevo_{outra}.bin",
                        mapas[0].parent.name, {"relevo": rcfg, "marcos": cfg.get("marcos") or [],
                                               "tuneis": tuneis},
                        pasta / f"relevo_{outra}.png", variante=outra)
        shutil.copy2(pasta / f"rsb_relevo_{outra}.bin", media / "relevo" / f"rsb_relevo_{outra}.bin")
        print(f"relevo: principal = {principal}; guardada também a versão {outra} (altura máx "
              f"{rc['quadrados_max_no_jogo']} quadrados)", flush=True)
        if res.get("longe_elevar") and (media / "relevo" / "rsb_longe.txt").exists():
            # K61: a coluna do marco de longe sobe o que o relevo grosso do Viewpoint fica abaixo do morro
            import marco_longe as _ml
            _ml.gravar(raiz / "kits" / "tiles", media / "relevo" / "rsb_longe.txt", res["longe_elevar"],
                       cfg.get("marcos") or [])
            print("viewpoint: colunas de longe elevadas", res["longe_elevar"], flush=True)
        try:
            import addon_relevo  # scripts/addon_relevo.py
            print("relevo: addon instalado em", addon_relevo.instalar(), flush=True)
        except BaseException as e:  # o mapa não depende do addon
            print(f"relevo: addon não instalado ({e})", flush=True)

    def kit_tiles() -> None:
        """Kit Brasil (D-09, D-45): peças novas (kits/tiles/) empacotadas no formato do
        jogo e ligadas ao mod (pack= e tiledef= no mod.info). Só se o mapa usa alguma."""
        if not cfg.get("calcadao"):
            return
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).resolve().parent / "gerador"))
        import kit_tiles as _kt
        raiz = Path(__file__).resolve().parent.parent
        saida = raiz / "saida" / "kit_tiles"
        print("kit Brasil:", json.dumps(_kt.montar(raiz / "kits" / "tiles", saida), ensure_ascii=False), flush=True)
        mod = Path.home() / "Zomboid" / "mods" / cfg.get("modId", name)
        print("kit Brasil no mod:", _kt.instalar(saida, mod), flush=True)

    def calcadao() -> None:
        """D-45: calçadão de Copacabana (scripts/gerador/calcadao.py), depois de compilar:
        troca o chão da faixa nas células de output/<mapa>/lots."""
        if not cfg.get("calcadao"):
            return
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).resolve().parent / "gerador"))
        import calcadao as _cal
        import kit_tiles as _kt
        import knoxpaths
        raiz = Path(__file__).resolve().parent.parent
        # as ferramentas de mapa (render_lots, satélite) precisam ver as folhas novas
        _kt.ferramentas(raiz / "kits" / "tiles", knoxpaths.mapping_tools_dir() / "Tiles" / "2x")
        res = _cal.aplicar(Path(knox) / "output" / name / "lots", cfg["calcadao"])
        print("calçadão:", json.dumps(res, ensure_ascii=False)[:1500], flush=True)

    def satelite() -> None:
        """D-41: visão de satélite do mapa do jogo (pyramid.zip ao lado do worldmap.xml),
        montada dos arquivos compilados por scripts/gerador/satelite.py."""
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).resolve().parent / "gerador"))
        import satelite as _sat
        out = Path(knox) / "output" / name
        info = json.loads((out / f"{name}_info.json").read_text(encoding="utf-8"))
        pl = json.loads((out / "placement.json").read_text(encoding="utf-8")) if (out / "placement.json").exists() else {}
        x0, y0 = int(pl.get("cell_x") or 0) * 300, int(pl.get("cell_y") or 0) * 300
        w, h = int(info["width_tiles"]), int(info["height_tiles"])
        mapas = [p for p in (Path.home() / "Zomboid" / "mods" / cfg.get("modId", name) / "common/media/maps").glob("*/map.info")
                 if any(p.parent.glob("*.lotheader"))]
        if not mapas:
            print("satélite: pasta do mapa instalado não achada", flush=True)
            return
        img = _sat.montar(knox, str(out / "lots"), x0, y0, w, h)
        os.chdir(knox)                      # montar() entra na pasta do KnoxMap; garante o mesmo lugar
        n = _sat.gravar_piramide(img, x0, y0, str(mapas[0].parent / "pyramid.zip"))
        print(f"satélite: {w} x {h} pixels, {n} quadros -> {mapas[0].parent / 'pyramid.zip'}", flush=True)

    def teleporte_debug() -> None:
        """D-39: todo mod RSB leva o menu de teleporte do modo debug (só aparece em debug).
        O Lua é gerado por scripts/gerador/teleporte_debug.py em saida/teleporte/."""
        import shutil
        from pathlib import Path
        lua = Path(__file__).resolve().parent.parent / "saida" / "teleporte" / "RSB_TeleporteDebug.lua"
        if not lua.exists():
            print("teleporte debug: Lua ainda não gerado (rode scripts/gerador/teleporte_debug.py)", flush=True)
            return
        destino = Path.home() / "Zomboid" / "mods" / cfg.get("modId", name) / "common/media/lua/client/RSB"
        destino.mkdir(parents=True, exist_ok=True)
        shutil.copy(lua, destino / lua.name)
        # U21: o contorno exato deste mapa (tiles do mundo), para o menu e a tecla F7
        # nunca mandarem para o vazio (a conta do jogo deixou passar Arraial do Cabo).
        out = Path(knox) / "output" / name
        info = json.loads((out / f"{name}_info.json").read_text(encoding="utf-8"))
        pl = json.loads((out / "placement.json").read_text(encoding="utf-8")) if (out / "placement.json").exists() else {}
        x0, y0 = int(pl.get("cell_x") or 0) * 300, int(pl.get("cell_y") or 0) * 300
        area = (x0, y0, x0 + int(info["width_tiles"]), y0 + int(info["height_tiles"]))
        (destino / "RSB_TeleporteArea.lua").write_text(
            "-- Gerado pelo knoxmap_pipeline.py: contorno do mapa deste mod (x0, y0, x1, y1 em tiles do mundo).\n"
            "RSB_Teleporte = RSB_Teleporte or {}\n"
            f"RSB_Teleporte.areas = {{ {{ {area[0]}, {area[1]}, {area[2]}, {area[3]} }} }}\n", encoding="utf-8")
        print("teleporte debug: área do mapa", area, flush=True)
        print("teleporte debug instalado:", destino / lua.name, flush=True)

    def zonas_historias() -> None:
        """T8 (eventos, D-17): o KnoxMap só grava vagas e área urbana. Aqui entram
        as zonas que ligam as histórias do jogo base: estrada ("Nav"), mata/praia/
        lago ("ZoneStory") e engarrafamento. Ver scripts/gerador/zonas_historias.py."""
        if "zonasHistorias" not in cfg:
            return
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).resolve().parent / "gerador"))
        import zonas_historias as zh
        mods = Path.home() / "Zomboid" / "mods" / cfg.get("modId", name)
        objs = sorted(mods.glob("common/media/maps/*/objects.lua"))
        if not objs:
            raise SystemExit(f"objects.lua do mod não encontrado em {mods}")
        png = Path(__file__).resolve().parent.parent / "saida" / name / "zonas_historias.png"
        png.parent.mkdir(parents=True, exist_ok=True)
        zcfg = dict(cfg["zonasHistorias"] or {})
        if cfg.get("rodovias"):
            # Linha da rodovia (desenho) -> tiles do mapa, com a mesma projeção
            # que o KnoxMap usou (caixa e escala gravadas no _info.json).
            from generator.rendering.projection import Projector
            info = json.loads((Path(knox) / "output" / name / f"{name}_info.json").read_text(encoding="utf-8"))
            bb = info["bbox"]
            pj = Projector.build(bb["south"], bb["west"], bb["north"], bb["east"],
                                 info["meters_per_tile"], info.get("rotation", 0.0))
            zcfg["navPolilinhas"] = [{"pontos": [pj.to_px(lat, lon) for lon, lat in r["coords"]],
                                      "largura": r["largura"]} for r in cfg["rodovias"]]
        res = zh.aplicar(Path(knox) / "output" / name / "lots", objs[0], png, zcfg or None)
        print("zonas de história:", json.dumps(res, ensure_ascii=False), flush=True)
        print("figura:", png, flush=True)

    # "--so-instalar": reinstala um mapa já compilado (ex.: depois de fechar o jogo).
    if "--so-instalar" in sys.argv[3:]:
        install()
        return 0

    gen = {k: cfg[k] for k in ("south", "west", "north", "east", "metersPerTile")}
    gen["mapName"] = name
    for key in ("settings", "sketch", "drawnOnly", "shape"):
        if key in cfg:
            gen[key] = cfg[key]
    # K94 / D-19: sem o fuzil garantido do KnoxMap
    gen["settings"] = {"guaranteed_rifle": 0, **(gen.get("settings") or {})}
    post("/api/generate", gen)
    drawn_as_download()   # antes dos prédios: é nessa etapa que o mapa de papel é escrito

    # U13: no modo de ruas 2 o asfalto sai 1 tile deslocado da faixa amarela;
    # a faixa volta para o meio antes dos prédios (eles releem o _veg_base.bmp).
    if cfg.get("centrarFaixas"):
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).resolve().parent / "gerador"))
        import faixas
        print("faixas:", faixas.centrar(Path(knox) / "output" / name, name), flush=True)

    # U25: o acabamento de cruzamento do KnoxMap faz a rua "vazar" para a areia
    # da praia; a areia volta onde não é a pista da avenida da orla.
    if cfg.get("limparOrla"):
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).resolve().parent / "gerador"))
        import limpar_orla
        print("orla:", limpar_orla.limpar(Path(knox), name, cfg), flush=True)

    # K15/U20: rua diagonal sem calçada em degraus (como no jogo original)
    if cfg.get("semCalcadaDiagonal"):
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).resolve().parent / "gerador"))
        import diagonais
        print("diagonais:", diagonais.tirar(Path(knox), name, cfg), flush=True)

    # quadras de vôlei na areia (scripts/gerador/praia_quadras.py)
    if cfg.get("quadrasPraia"):
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).resolve().parent / "gerador"))
        import praia_quadras
        print("quadras na praia:", praia_quadras.colocar(Path(knox), name, cfg), flush=True)

    # Mapa independente (D-36): o mapa fica sozinho no mundo, na célula 0,0,
    # sem o Knox County do jogo base.
    if "standalone" in cfg:
        post(f"/api/placement/{name}", {"standalone": bool(cfg["standalone"])})

    # Posição escolhida por nós (T2 parte 2): "cell": [x, y] em células de 300
    # tiles do KnoxMap, contadas a partir da origem do mundo.
    if "cell" in cfg:
        post(f"/api/placement/{name}", {"cell_x": cfg["cell"][0], "cell_y": cfg["cell"][1]})

    # Kit de lojas (T8): plantas nossas escolhidas pelo tipo de loja, com a
    # decoração em papéis de móvel (kits/lojas/). Ver scripts/gerador/kit_lojas.py.
    if cfg.get("kitLojas"):
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).resolve().parent / "gerador"))
        import kit_lojas
        from knoxbuild import zones as _zones
        kit = Path(__file__).resolve().parent.parent / cfg["kitLojas"]
        print("decoração:", kit_lojas.aplicar_decoracao(kit), flush=True)
        presets = kit_lojas.instalar_plantas(kit)
        zs = kit_lojas.zonas(cfg.get("sketch", {}), kit, presets)
        _zones.save(str(Path(knox) / "output" / name), name, zs)
        # O cache de prédios do KnoxMap não percebe que a planta mudou: limpar.
        (Path(knox) / "output" / name / "build_cache.json").unlink(missing_ok=True)
        print(f"kit de lojas: {len(presets)} plantas, {len(zs)} lojas com planta própria", flush=True)

    build = {"mapName": name}
    for key in ("sketch", "drawnOnly"):
        if key in cfg:
            build[key] = cfg[key]
    post("/api/buildings", build)

    post("/api/compile", {"mapName": name})
    t0 = time.time()
    while True:
        time.sleep(5)
        st = client.get(f"/api/compile-status?map={name}").get_json() or {}
        if st.get("state") not in ("running", "stopping", "starting", "queued"):
            print(f"compilação: {json.dumps(st, ensure_ascii=False)[:1500]} "
                  f"({time.time() - t0:.0f}s)", flush=True)
            break
    if st.get("state") != "done" or st.get("error"):
        raise SystemExit("compilação falhou")
    calcadao()

    # K85: casas coladas viram prédios próprios (a face de fora de cada uma fica com a cor certa no
    # Viewpoint). Antes dos marcos e do relevo, que leem os prédios (scripts/gerador/separar_predios.py)
    if cfg.get("kitLojas"):
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).resolve().parent / "gerador"))
        import separar_predios as _sp
        print("prédios separados:", json.dumps(_sp.aplicar(Path(knox) / "output" / name / "lots"),
                                               ensure_ascii=False), flush=True)

    # Etapa 2.4: plataformas dos marcos (scripts/gerador/marcos.py)
    if cfg.get("marcos"):
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).resolve().parent / "gerador"))
        import marcos as _marcos
        print("marcos:", json.dumps(_marcos.aplicar(Path(knox) / "output" / name / "lots", cfg["marcos"]),
                                    ensure_ascii=False), flush=True)

    # D-28: morros só visuais (Pão de Açúcar): rocha nas encostas íngremes e base fechada com pedras
    # (scripts/gerador/morro_visual.py; usa o relevo final, então roda depois dos marcos)
    if cfg.get("morrosVisuais") and cfg.get("relevo"):
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).resolve().parent / "gerador"))
        import morro_visual as _mv
        print("morros visuais:", json.dumps(_mv.aplicar(Path(knox) / "output" / name / "lots", cfg),
                                            ensure_ascii=False), flush=True)

    # U41: entrada de carro do estacionamento das cópias até a pista (scripts/gerador/saidas.py)
    if cfg.get("saidasEstacionamento"):
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).resolve().parent / "gerador"))
        import saidas as _saidas
        print("saídas de estacionamento:", json.dumps(
            _saidas.abrir(Path(knox) / "output" / name / "lots", cfg["saidasEstacionamento"]),
            ensure_ascii=False), flush=True)

    # Mobiliário de rua e de praia (seção 6.1): orelhão, banca, ponto de ônibus, papeleira, mesa de
    # bar, guarda-sol e quiosque. Só em mapa com o Kit Brasil no mod ("calcadao" liga o kit_tiles);
    # "mobiliarioRua": false desliga (scripts/gerador/mobiliario_rua.py)
    if cfg.get("calcadao") and cfg.get("mobiliarioRua") is not False:
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).resolve().parent / "gerador"))
        import mobiliario_rua as _mr
        cfg.setdefault("mobiliarioRua", {})
        print("mobiliário de rua:", json.dumps(_mr.aplicar(Path(knox) / "output" / name / "lots", cfg),
                                               ensure_ascii=False), flush=True)

    # Etapa 2.5: engarrafamentos (scripts/gerador/cenas.py): plano das filas e zumbis no compilado
    if cfg.get("cenas"):
        from pathlib import Path
        raiz = Path(__file__).resolve().parent
        sys.path.insert(0, str(raiz / "gerador"))
        import cenas as _cenas
        print("cenas:", json.dumps(_cenas.preparar(
            Path(knox) / "output" / name, cfg["cenas"], raiz.parent / "saida" / name / "cenas",
            cfg.get("tetoZumbis", 7)), ensure_ascii=False), flush=True)

    # "--sem-instalar": gera e compila, mas não cria o mod (para comparar versões).
    if "--sem-instalar" not in sys.argv[3:]:
        install()
    return 0


if __name__ == "__main__":
    sys.exit(main())
