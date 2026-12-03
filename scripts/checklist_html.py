"""Checklist de teste em jogo clicável: transforma um TESTE_*.md numa página HTML.

Cada "- [ ]" vira uma caixa de marcar com um campo de anotação ao lado; cada "______" vira um
campo de texto. O que o usuário marca e escreve fica guardado no navegador (localStorage), mesmo
fechando a página. O botão "Copiar resultado" copia tudo em texto (com [x] e as anotações) para
colar na conversa com o Claude.

Uso: python -I -X utf8 scripts/checklist_html.py TESTE_RELEVO_CRISTO.md
     (grava saida/testes/<nome>.html e imprime o caminho)
"""
from __future__ import annotations

import html
import json
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
SAIDA = RAIZ / "saida" / "testes"


def inline(texto: str) -> str:
    """Markdown simples de uma linha: **negrito**, `código`."""
    t = html.escape(texto)
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"`(.+?)`", r"<code>\1</code>", t)
    return t


def blocos(md: str) -> list[dict]:
    """Lê o .md em blocos: título, seção, item (com linhas de continuação) ou parágrafo."""
    saida: list[dict] = []
    for linha in md.splitlines():
        if not linha.strip():
            saida.append({"tipo": "vazio"})
            continue
        m = re.match(r"^(#{1,3})\s+(.*)", linha)
        if m:
            saida.append({"tipo": "h%d" % len(m.group(1)), "texto": m.group(2)})
            continue
        m = re.match(r"^\s*- \[[ xX]\]\s+(.*)", linha)
        if m:
            saida.append({"tipo": "item", "texto": m.group(1)})
            continue
        m = re.match(r"^\s*- (.*)", linha)
        if m:
            saida.append({"tipo": "ponto", "texto": m.group(1)})
            continue
        # continuação do bloco anterior (linha recuada) ou parágrafo novo
        if linha.startswith(" ") and saida and saida[-1]["tipo"] in ("item", "ponto", "p"):
            saida[-1]["texto"] += " " + linha.strip()
        elif saida and saida[-1]["tipo"] == "p":
            saida[-1]["texto"] += " " + linha.strip()
        else:
            saida.append({"tipo": "p", "texto": linha.strip()})
    return saida


def com_campos(texto: str, prefixo: str, n: list[int]) -> str:
    """Troca cada '____' por um campo de texto guardado."""
    partes = re.split(r"_{3,}", texto)
    out = inline(partes[0])
    for p in partes[1:]:
        n[0] += 1
        out += f'<input class="vazio" data-id="{prefixo}c{n[0]}" placeholder="...">' + inline(p)
    return out


def pagina(md_path: Path) -> str:
    md = md_path.read_text(encoding="utf-8")
    md = md.replace("Marque `[x]` no que", "Marque a caixa do que")
    corpo: list[str] = []
    n_item = 0
    n_campo = [0]
    titulo = md_path.stem
    lista_aberta = False
    for b in blocos(md):
        t = b["tipo"]
        if t != "item" and t != "ponto" and lista_aberta and t != "vazio":
            corpo.append("</ul>")
            lista_aberta = False
        if t == "vazio":
            continue
        if t == "h1":
            titulo = b["texto"]
            corpo.append(f"<h1>{inline(b['texto'])}</h1>")
        elif t in ("h2", "h3"):
            corpo.append(f"<{t}>{inline(b['texto'])}</{t}>")
        elif t == "p":
            corpo.append(f"<p>{com_campos(b['texto'], 'p', n_campo)}</p>")
        elif t == "ponto":
            if not lista_aberta:
                corpo.append("<ul>")
                lista_aberta = True
            corpo.append(f"<li>{com_campos(b['texto'], 'p', n_campo)}</li>")
        elif t == "item":
            if lista_aberta:
                corpo.append("</ul>")
                lista_aberta = False
            n_item += 1
            i = f"i{n_item}"
            corpo.append(
                f'<div class="item" data-item="{i}">'
                f'<label><input type="checkbox" data-id="{i}"><span>{com_campos(b["texto"], i, n_campo)}</span></label>'
                f'<textarea data-id="{i}n" rows="1" placeholder="anotação (opcional)"></textarea></div>')
    if lista_aberta:
        corpo.append("</ul>")
    chave = "rsb-teste-" + md_path.stem
    return MODELO.replace("{{TITULO}}", html.escape(titulo)).replace(
        "{{CORPO}}", "\n".join(corpo)).replace("{{CHAVE}}", json.dumps(chave)).replace(
        "{{ARQUIVO}}", html.escape(md_path.name))


MODELO = """<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{{TITULO}}</title>
<style>
 body{font-family:system-ui,Segoe UI,sans-serif;max-width:860px;margin:0 auto;padding:16px 20px 90px;
      line-height:1.45;color:#1d1d1f;background:#fafafa}
 h1{font-size:1.35em} h2{font-size:1.1em;margin-top:1.6em;border-bottom:1px solid #ddd;padding-bottom:4px}
 code{background:#eee;padding:1px 4px;border-radius:3px;font-size:.92em}
 .item{background:#fff;border:1px solid #ddd;border-radius:8px;padding:10px 12px;margin:8px 0}
 .item label{display:flex;gap:10px;cursor:pointer;align-items:flex-start}
 .item input[type=checkbox]{width:22px;height:22px;flex:none;margin-top:1px;cursor:pointer}
 .item.ok{background:#eef8ee;border-color:#9c9}
 .item.ok span{color:#557}
 textarea{width:100%;box-sizing:border-box;margin-top:8px;border:1px solid #ccc;border-radius:6px;
          padding:6px 8px;font:inherit;resize:vertical}
 input.vazio{border:none;border-bottom:1px solid #888;background:#fffbe6;padding:2px 6px;font:inherit;min-width:140px}
 .barra{position:fixed;left:0;right:0;bottom:0;background:#fff;border-top:1px solid #ccc;padding:10px;
        display:flex;gap:10px;justify-content:center;align-items:center}
 .barra button{font:inherit;padding:8px 16px;border-radius:6px;border:1px solid #888;background:#f0f0f0;cursor:pointer}
 .barra button.principal{background:#2b6cb0;color:#fff;border-color:#2b6cb0}
 #aviso{color:#2b6cb0;min-width:150px}
</style></head><body>
{{CORPO}}
<div class="barra">
 <span id="conta"></span>
 <button class="principal" onclick="copiar()">Copiar resultado</button>
 <button onclick="limpar()">Limpar tudo</button>
 <span id="aviso"></span>
</div>
<script>
const CHAVE = {{CHAVE}};
const campos = () => document.querySelectorAll('[data-id]');
let dados = {};
function guardar() { try { localStorage.setItem(CHAVE, JSON.stringify(dados)); } catch (e) { /* sem localStorage: segue sem guardar */ } }
try { dados = JSON.parse(localStorage.getItem(CHAVE) || '{}'); } catch (e) { dados = {}; }
function pintar() {
  let feitos = 0, total = 0;
  document.querySelectorAll('.item').forEach(d => {
    const c = d.querySelector('input[type=checkbox]'); total++; if (c.checked) feitos++;
    d.classList.toggle('ok', c.checked);
  });
  document.getElementById('conta').textContent = feitos + ' de ' + total + ' marcados';
}
campos().forEach(el => {
  const v = dados[el.dataset.id];
  if (el.type === 'checkbox') el.checked = !!v; else if (v) el.value = v;
  el.addEventListener(el.type === 'checkbox' ? 'change' : 'input', () => {
    dados[el.dataset.id] = el.type === 'checkbox' ? el.checked : el.value;
    guardar(); pintar();
  });
});
pintar();
function textoDe(span) {
  let s = '';
  span.childNodes.forEach(n => { s += n.nodeName === 'INPUT' ? '[' + (n.value || '...') + ']' : n.textContent; });
  return s.replace(/\\s+/g, ' ').trim();
}
function copiar() {
  const linhas = ['Resultado de {{ARQUIVO}}'];
  document.body.querySelectorAll('h2, .item, p').forEach(el => {
    if (el.tagName === 'H2') linhas.push('', '## ' + el.textContent);
    else if (el.classList.contains('item')) {
      const c = el.querySelector('input[type=checkbox]');
      linhas.push('- [' + (c.checked ? 'x' : ' ') + '] ' + textoDe(el.querySelector('span')));
      const n = el.querySelector('textarea').value.trim();
      if (n) linhas.push('  Anotação: ' + n);
    } else if (el.querySelector('input.vazio')) linhas.push(textoDe(el));
  });
  const txt = linhas.join('\\n');
  const ok = () => { document.getElementById('aviso').textContent = 'Copiado! Cole na conversa.'; };
  if (navigator.clipboard) navigator.clipboard.writeText(txt).then(ok, () => reserva(txt, ok)); else reserva(txt, ok);
}
function reserva(txt, ok) {
  const t = document.createElement('textarea'); t.value = txt; document.body.appendChild(t);
  t.select(); document.execCommand('copy'); t.remove(); ok();
}
function limpar() {
  if (!confirm('Apagar todas as marcações e anotações?')) return;
  try { localStorage.removeItem(CHAVE); } catch (e) {}
  location.reload();
}
</script></body></html>
"""


if __name__ == "__main__":
    md = Path(sys.argv[1])
    if not md.is_absolute():
        md = RAIZ / md
    SAIDA.mkdir(parents=True, exist_ok=True)
    destino = SAIDA / (md.stem + ".html")
    destino.write_text(pagina(md), encoding="utf-8")
    print(destino)
