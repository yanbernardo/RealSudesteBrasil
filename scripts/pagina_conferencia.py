"""Página única com o laudo da conferência e as figuras dos pontos TESTE (D-50).

Junta `saida/<nome>/conferencia/relatorio.json` (do `conferir_mapa.py`) e as
figuras de `figuras/` (do `figuras_teste.py`) num só arquivo HTML, com as imagens
dentro dele (abre com dois cliques, sem internet, e pode ser publicado como está).

Saída: `saida/<nome>/conferencia/relatorio.html`.

Uso: python -I -X utf8 scripts/pagina_conferencia.py <nome do mapa, ex.: rio_piloto>
"""
from __future__ import annotations

import base64
import datetime as dt
import html
import io
import json
import sys
from pathlib import Path

from PIL import Image

RAIZ = Path(__file__).resolve().parent.parent
LARGURA = 1800          # px de cada figura na página (JPEG)

NOMES = {
    "compilacao": "Todas as células compiladas",
    "redes_volei": "Redes de vôlei só nas quadras (U45)",
    "calcadao_quadras": "Calçadão fora das quadras (U50)",
    "reservas_d49": "Áreas reservadas sem prédio (D-49, U48)",
    "agua": "Nenhum prédio colado na água (U48)",
    "plantas_copiadas": "Lojas e serviços com a planta copiada (U47, U22)",
    "saidas": "Estacionamentos ligados à pista (U41)",
    "faixas_pedestre": "Faixas de pedestre do KnoxMap desligadas (U46)",
    "marcos": "Plataformas dos marcos no lugar, com rua na entrada (Etapa 2.4)",
    "teleporte_teste": "Pontos de teste em chão andável",
    "minimos": "Contagens mínimas do mapa",
    "variacao": "Nada caiu muito desde a versão anterior",
}
SELO = {"ok": ("ok", "Certo"), "falha": ("falha", "Falhou"), "aviso": ("aviso", "Atenção")}

CSS = """
:root{--bg:#f6f5f1;--card:#fff;--txt:#1d1f21;--sub:#5b6066;--linha:#e2e0da;
--ok:#1f7a4a;--okbg:#e3f3ea;--falha:#b3261e;--falhabg:#fbe5e3;--aviso:#8a5a00;--avisobg:#fbf0d6}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){--bg:#17191b;--card:#212427;--txt:#e9e9e6;
--sub:#a3a8ad;--linha:#33373b;--ok:#6fd39c;--okbg:#173527;--falha:#ff8a80;--falhabg:#3d1d1a;--aviso:#f2c25b;--avisobg:#3a2f14}}
:root[data-theme="dark"]{--bg:#17191b;--card:#212427;--txt:#e9e9e6;--sub:#a3a8ad;--linha:#33373b;--ok:#6fd39c;
--okbg:#173527;--falha:#ff8a80;--falhabg:#3d1d1a;--aviso:#f2c25b;--avisobg:#3a2f14}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--txt);font:16px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif}
main{max-width:1200px;margin:0 auto;padding:24px 16px 64px}
h1{font-size:1.6rem;margin:0 0 4px}h2{font-size:1.2rem;margin:36px 0 12px}
.sub{color:var(--sub);margin:0}
.resultado{display:inline-block;margin:16px 0 4px;padding:6px 14px;border-radius:999px;font-weight:600}
.resultado.ok{background:var(--okbg);color:var(--ok)}.resultado.falha{background:var(--falhabg);color:var(--falha)}
table{width:100%;border-collapse:collapse;background:var(--card);border:1px solid var(--linha);border-radius:10px;overflow:hidden}
td{padding:10px 12px;border-top:1px solid var(--linha);vertical-align:top}tr:first-child td{border-top:0}
td.selo{width:92px}td.det{color:var(--sub);font-size:.92rem;overflow-wrap:anywhere}
.s{display:inline-block;padding:2px 10px;border-radius:999px;font-size:.85rem;font-weight:600}
.s.ok{background:var(--okbg);color:var(--ok)}.s.falha{background:var(--falhabg);color:var(--falha)}.s.aviso{background:var(--avisobg);color:var(--aviso)}
.cont{display:flex;flex-wrap:wrap;gap:8px}.cont span{background:var(--card);border:1px solid var(--linha);border-radius:8px;padding:4px 10px;font-size:.9rem}
.cont b{font-variant-numeric:tabular-nums}
figure{margin:0 0 28px;background:var(--card);border:1px solid var(--linha);border-radius:10px;overflow:hidden}
figure img{display:block;width:100%;height:auto;background:#181a1c}
figcaption{padding:10px 14px}figcaption small{color:var(--sub)}
nav{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:16px}nav a{font-size:.88rem;color:var(--txt);text-decoration:none;
background:var(--card);border:1px solid var(--linha);border-radius:999px;padding:3px 10px}
@media (max-width:600px){td.selo{width:70px}h1{font-size:1.3rem}}
"""


def _jpeg(png: Path) -> str:
    im = Image.open(png).convert("RGB")
    if im.width > LARGURA:
        im = im.resize((LARGURA, round(im.height * LARGURA / im.width)), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=82, optimize=True)
    return base64.b64encode(buf.getvalue()).decode()


def montar(nome: str) -> Path:
    pasta = RAIZ / "saida" / nome / "conferencia"
    rel = json.loads((pasta / "relatorio.json").read_text(encoding="utf-8"))
    figs_json = pasta / "figuras" / "figuras.json"
    figs = json.loads(figs_json.read_text(encoding="utf-8")) if figs_json.exists() else []
    quando = dt.datetime.fromtimestamp((pasta / "relatorio.json").stat().st_mtime).strftime("%d/%m/%Y %H:%M")
    e = html.escape
    ok = rel.get("aprovado")
    linhas = []
    for r in rel["regras"]:
        cls, txt = SELO.get(r["estado"], ("aviso", r["estado"]))
        linhas.append(f'<tr><td class="selo"><span class="s {cls}">{txt}</span></td>'
                      f'<td><b>{e(NOMES.get(r["regra"], r["regra"]))}</b><div class="det">{e(r["detalhe"])}</div></td></tr>')
    cont = "".join(f"<span>{e(k.replace('_', ' '))}: <b>{v}</b></span>" for k, v in rel.get("contagens", {}).items())
    nav, blocos = [], []
    for i, f in enumerate(figs, 1):
        if not f.get("arquivo"):
            continue
        nav.append(f'<a href="#p{i}">{i}. {e(f["nome"])}</a>')
        x, y = f["tile"]
        blocos.append(f'<figure id="p{i}"><img loading="lazy" alt="{e(f["nome"])}" '
                      f'src="data:image/jpeg;base64,{_jpeg(pasta / "figuras" / f["arquivo"])}">'
                      f'<figcaption><b>{i}. {e(f["nome"])}</b><br><small>Tile do jogo ({x}, {y}). '
                      f'Círculo vermelho = onde o teleporte deixa você. Esquerda: com telhados; direita: só o térreo.'
                      f'</small></figcaption></figure>')
    pagina = f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Conferência {e(nome)}</title><style>{CSS}</style></head><body><main>
<h1>Conferência do mapa {e(rel['mapa'])}</h1>
<p class="sub">Conferido em {quando} pelo <code>RSB.bat</code> (D-50). O que está aqui foi tirado do mapa compilado, não do jogo rodando.</p>
<div class="resultado {'ok' if ok else 'falha'}">{'APROVADO: pode instalar' if ok else 'REPROVADO: não instalar'}</div>
<h2>Regras automáticas</h2><table>{''.join(linhas)}</table>
<h2>Contagens</h2><div class="cont">{cont}</div>
<h2>Pontos do grupo TESTE do teleporte ({len(blocos)})</h2>
<p class="sub">Use o menu de teleporte do modo debug, grupo TESTE, na mesma ordem.</p>
<nav>{''.join(nav)}</nav>
{''.join(blocos) or '<p class="sub">Nenhuma figura. Rode o figuras_teste.py.</p>'}
</main></body></html>"""
    saida = pasta / "relatorio.html"
    saida.write_text(pagina, encoding="utf-8")
    return saida


def main() -> int:
    nome = Path(sys.argv[1]).stem
    s = montar(nome)
    print(f"página: {s} ({s.stat().st_size / 1e6:.1f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
