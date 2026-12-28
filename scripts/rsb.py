"""Comando único do projeto (D-50): gerar, conferir e instalar um mapa RSB.

    rsb gerar <mapa>      desenho (cidade.py) -> KnoxMap compila (sem instalar) ->
                          teleporte -> conferidor automático. Diz APROVADO ou REPROVADO.
    rsb conferir <mapa>   só o conferidor, no que já está compilado.
    rsb instalar <mapa>   instala no jogo, só se: o jogo estiver FECHADO (J4), a última
                          conferência deste mapa for APROVADA e o compilado for o mesmo
                          que foi conferido. Depois confere se o instalado é igual.
    rsb relevo <mapa> [normal|cidade]
                          troca o relevo do Viewpoint do mapa instalado (jogo FECHADO):
                          cidade = a principal (D-27: cidade a 1:15, morros a 1:6,7);
                          normal = 1:6,7 em tudo. Sem a palavra, só diz qual está em uso.

<mapa> = nome do kit da cidade (ex.: rio_piloto, de kits/cidades/rio_piloto.json) ou
de um config já pronto em scripts/testes/<nome>.json (aí o desenho não é refeito).

Na pasta do projeto: `RSB.bat gerar rio_piloto` (usa o Python do KnoxMap, D-48).
Registros em saida/<nome>/ (cidade_log.txt, pipeline_log.txt, instalar_log.txt) e
a conferência em saida/<nome>/conferencia/relatorio.json. Toda conferência também
desenha os pontos do grupo TESTE (figuras_teste.py) e monta a página
saida/<nome>/conferencia/relatorio.html (pagina_conferencia.py), para o usuário ver
antes do teste em jogo.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
KNOX_PADRAO = RAIZ / "ferramentas" / "knoxmap-1.8.7.2"      # D-48


def _py(knox: Path) -> str:
    p = knox / ".venv" / "Scripts" / "python.exe"
    return str(p) if p.exists() else sys.executable


def _rodar(passo: str, args: list, log: Path, cwd: Path | None = None) -> int:
    t0 = time.time()
    print(f"- {passo}...", flush=True)
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("w", encoding="utf-8") as fh:
        r = subprocess.run([str(a) for a in args], cwd=cwd, stdout=fh, stderr=subprocess.STDOUT)
    print(f"  {'ok' if r.returncode == 0 else 'ERRO'} em {time.time() - t0:.0f}s (registro: {log.relative_to(RAIZ)})", flush=True)
    if r.returncode != 0:
        print("  últimas linhas do registro:")
        for linha in log.read_text(encoding="utf-8", errors="replace").splitlines()[-8:]:
            print("   ", linha[:300])
    return r.returncode


def _mapa(nome: str) -> tuple[str, Path | None, Path]:
    """(nome, kit da cidade ou None, config do pipeline)."""
    n = Path(nome).stem
    kit = RAIZ / "kits" / "cidades" / f"{n}.json"
    cfg = RAIZ / "scripts" / "testes" / f"{n}.json"
    if not kit.exists() and not cfg.exists():
        raise SystemExit(f"mapa '{n}' não achado: nem {kit.relative_to(RAIZ)} nem {cfg.relative_to(RAIZ)}")
    return n, (kit if kit.exists() else None), cfg


def _hash_lots(lots: Path) -> str:
    h = hashlib.md5()
    for f in sorted(lots.iterdir()):
        if f.is_file():
            h.update(f.name.encode())
            h.update(f.read_bytes())
    return h.hexdigest()


def _jogo_aberto() -> bool:
    r = subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True, text=True, errors="replace")
    return "projectzomboid" in r.stdout.lower()


def conferir(knox: Path, nome: str, cfg: Path) -> int:
    print("- conferidor automático:", flush=True)
    py = _py(knox)
    r = subprocess.run([py, "-I", "-X", "utf8", RAIZ / "scripts" / "conferir_mapa.py", knox, cfg])
    # figuras dos pontos TESTE e a página do laudo; não mudam o resultado da conferência
    saida = RAIZ / "saida" / nome
    if not _rodar("figuras dos pontos TESTE (figuras_teste.py)",
                  [py, "-I", "-X", "utf8", RAIZ / "scripts" / "figuras_teste.py", knox, cfg],
                  saida / "figuras_log.txt"):
        if not _rodar("página do laudo (pagina_conferencia.py)",
                      [py, "-I", "-X", "utf8", RAIZ / "scripts" / "pagina_conferencia.py", cfg.stem],
                      saida / "pagina_log.txt"):
            print(f"  abra: saida\\{cfg.stem}\\conferencia\\relatorio.html")
    return r.returncode


def gerar(knox: Path, nome: str, kit: Path | None, cfg: Path) -> int:
    py = _py(knox)
    saida = RAIZ / "saida" / nome
    if kit is not None:
        if _rodar("desenho da cidade (cidade.py)",
                  [py, "-I", "-X", "utf8", RAIZ / "scripts" / "gerador" / "cidade.py", knox, RAIZ / "dados", kit, cfg,
                   saida / "desenho.png"], saida / "cidade_log.txt"):
            return 1
        ult = (saida / "cidade_log.txt").read_text(encoding="utf-8").strip().splitlines()[-1]
        try:
            res = json.loads(ult)
            print(f"  prédios {res.get('predios')}, casas {res.get('casas')}, lojas {res.get('lojas')}, cópias {res.get('copias')}")
        except ValueError:
            pass
    else:
        print(f"- desenho: usando o config pronto {cfg.relative_to(RAIZ)}")
    # K44: caminhos absolutos e a pasta do KnoxMap como pasta de trabalho
    if _rodar("KnoxMap: gerar, prédios e compilar (sem instalar)",
              [py, "-I", "-X", "utf8", RAIZ / "scripts" / "knoxmap_pipeline.py", knox, cfg, "--sem-instalar"],
              saida / "pipeline_log.txt", cwd=knox):
        return 1
    if _rodar("menu de teleporte (teleporte_debug.py)",
              [py, "-I", "-X", "utf8", RAIZ / "scripts" / "gerador" / "teleporte_debug.py", RAIZ / "dados",
               RAIZ / "saida" / "teleporte"], saida / "teleporte_log.txt"):
        return 1
    return conferir(knox, nome, cfg)


def instalar(knox: Path, nome: str, cfg: Path, forcar: bool) -> int:
    c = json.loads(cfg.read_text(encoding="utf-8"))
    mapa = c["mapName"]
    lots = knox / "output" / mapa / "lots"
    if _jogo_aberto():
        print("NÃO INSTALADO: o Project Zomboid está aberto. Feche o jogo e rode de novo (J4).")
        return 1
    rel_path = RAIZ / "saida" / nome / "conferencia" / "relatorio.json"
    if not rel_path.exists():
        print(f"NÃO INSTALADO: este mapa ainda não foi conferido (rode: RSB.bat gerar {nome}).")
        return 1
    rel = json.loads(rel_path.read_text(encoding="utf-8"))
    if not forcar:
        if not rel.get("aprovado"):
            print("NÃO INSTALADO: a última conferência REPROVOU o mapa. Veja", rel_path.relative_to(RAIZ))
            return 1
        if rel.get("hash_lots") != _hash_lots(lots):
            print(f"NÃO INSTALADO: o mapa compilado mudou depois da conferência (rode: RSB.bat conferir {nome}).")
            return 1
    py = _py(knox)
    saida = RAIZ / "saida" / nome
    if _rodar("menu de teleporte (teleporte_debug.py)",
              [py, "-I", "-X", "utf8", RAIZ / "scripts" / "gerador" / "teleporte_debug.py", RAIZ / "dados",
               RAIZ / "saida" / "teleporte"], saida / "teleporte_log.txt"):
        return 1
    if _rodar("instalar no jogo",
              [py, "-I", "-X", "utf8", RAIZ / "scripts" / "knoxmap_pipeline.py", knox, cfg, "--so-instalar"],
              saida / "instalar_log.txt", cwd=knox):
        return 1
    # o instalado tem de ser o conferido
    mod = Path.home() / "Zomboid" / "mods" / c.get("modId", mapa) / "common"
    pastas = [p.parent for p in (mod / "media" / "maps").glob("*/map.info") if any(p.parent.glob("*.lotheader"))]
    erros = []
    if not pastas:
        erros.append("pasta do mapa instalado não achada")
    else:
        for f in lots.glob("world_*.lotpack"):
            g = pastas[0] / f.name
            if not g.exists() or g.read_bytes() != f.read_bytes():
                erros.append(f"{f.name} diferente do conferido")
    lua = mod / "media" / "lua" / "client" / "RSB" / "RSB_TeleporteDebug.lua"
    tel = json.loads((RAIZ / "kits" / "marcos" / "teleporte.json").read_text(encoding="utf-8"))
    texto = lua.read_text(encoding="utf-8", errors="replace") if lua.exists() else ""
    faltam = [p.get("nome") for g in tel["grupos"] if g["grupo"].startswith("TESTE") for p in g["pontos"]
              if p.get("nome") and p["nome"] not in texto]
    if faltam:
        erros.append(f"pontos do grupo TESTE fora do menu instalado: {faltam[:3]}")
    if erros:
        print("INSTALADO COM PROBLEMA:", "; ".join(erros))
        return 1
    print(f"INSTALADO: {mapa} no mod {c.get('modId', mapa)} (igual ao conferido; teleporte atualizado).")
    return 0


def relevo(nome: str, cfg: Path, versao: str | None) -> int:
    """Troca o arquivo de alturas que o addon rsb_relevo lê (teste separado de 03/12/2026)."""
    import shutil
    c = json.loads(cfg.read_text(encoding="utf-8"))
    pasta = Path.home() / "Zomboid" / "mods" / c.get("modId", c["mapName"]) / "common" / "media" / "relevo"
    atual = pasta / "rsb_relevo.bin"
    if not atual.exists():
        print(f"Relevo não instalado em {pasta} (rode: RSB.bat instalar {nome}).")
        return 1
    conteudo = atual.read_bytes()
    em_uso = next((v for v in ("normal", "cidade") if (pasta / f"rsb_relevo_{v}.bin").exists()
                   and (pasta / f"rsb_relevo_{v}.bin").read_bytes() == conteudo), "outra")
    if not versao:
        print(f"Relevo em uso: {em_uso}.")
        return 0
    origem = pasta / f"rsb_relevo_{versao}.bin"
    if not origem.exists():
        print(f"Falta {origem.name} (rode: RSB.bat gerar {nome} e RSB.bat instalar {nome}).")
        return 1
    if _jogo_aberto():
        print("NÃO TROCADO: o Project Zomboid está aberto. Feche o jogo e rode de novo (J4).")
        return 1
    shutil.copy2(origem, atual)
    print(f"Relevo trocado: {em_uso} -> {versao}. Abra o jogo para ver.")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Comando único do Real Sudeste Brasil (D-50).")
    ap.add_argument("acao", choices=["gerar", "conferir", "instalar", "relevo"])
    ap.add_argument("mapa", help="ex.: rio_piloto")
    ap.add_argument("versao", nargs="?", choices=["normal", "cidade"], help="só para 'relevo'")
    ap.add_argument("--knoxmap", default=str(KNOX_PADRAO), help="pasta do KnoxMap (padrão: a do D-48)")
    ap.add_argument("--forcar", action="store_true",
                    help="instalar mesmo reprovado (só com o OK do usuário; o jogo fechado continua obrigatório)")
    a = ap.parse_args()
    knox = Path(a.knoxmap).resolve()
    nome, kit, cfg = _mapa(a.mapa)
    t0 = time.time()
    print(f"RSB {a.acao} {nome}  (KnoxMap: {knox.name})")
    if a.acao == "gerar":
        r = gerar(knox, nome, kit, cfg)
    elif a.acao == "conferir":
        r = conferir(knox, nome, cfg)
    elif a.acao == "relevo":
        r = relevo(nome, cfg, a.versao)
    else:
        r = instalar(knox, nome, cfg, a.forcar)
    print(f"Fim em {time.time() - t0:.0f}s.")
    return r


if __name__ == "__main__":
    sys.exit(main())
