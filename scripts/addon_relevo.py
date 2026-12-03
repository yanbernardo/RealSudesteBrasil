"""Addon "Real Sudeste Brasil - Relevo" (Etapa 2.7, D-26): compilar e instalar.

O código fica em addons/rsb_relevo/src/rsbrelevo/ (Java 21, ZombieBuddy). Este script:
- compila com o JDK 21 só contra o ZombieBuddy.jar: o jogo (feito para Java 25) e o Viewpoint
  são usados só por reflexão, então não entram na compilação;
- grava o mod em ~/Zomboid/mods/rsb_relevo (42/mod.info, 42/media/java/client/RSB_Relevo.jar,
  common/), opcional: exige Viewpoint e ZombieBuddy; o mapa continua sem Java (D-06).

O arquivo de alturas não fica aqui: vai no mod do mapa (media/relevo/rsb_relevo.bin), gravado
pelo knoxmap_pipeline.py na instalação (scripts/gerador/relevo.py).

Uso: python -I -X utf8 scripts/addon_relevo.py [compilar|instalar]   (instalar já compila)
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
FONTE = RAIZ / "addons" / "rsb_relevo" / "src"
SAIDA = RAIZ / "saida" / "addon_relevo"
JAR = "RSB_Relevo.jar"
MOD_ID = "rsb_relevo"
STEAM = Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Steam" / "steamapps"
ZB = STEAM / "workshop" / "content" / "108600" / "3619862853" / "mods" / "ZombieBuddy" / "libs" / "ZombieBuddy.jar"

MOD_INFO = """name=Real Sudeste Brasil - Relevo (Viewpoint)
id=rsb_relevo
require=\\Viewpoint,\\ZombieBuddy
description=Opcional. Relevo visual do Viewpoint nos mapas Real Sudeste Brasil: morros como o Corcovado e o Pao de Acucar aparecem com altura no 3D. So visual: o jogo continua plano e o isometrico nao muda. Precisa do Viewpoint e do ZombieBuddy.
javaJarFile=media/java/client/RSB_Relevo.jar
javaPkgName=rsbrelevo
ZBVersionMin=2.3.0
"""


def jdk() -> Path:
    for base in (Path(r"C:\Program Files\Microsoft"), Path(r"C:\Program Files\Java"), Path(r"C:\Program Files\Eclipse Adoptium")):
        for d in sorted(base.glob("jdk-21*"), reverse=True) if base.exists() else []:
            if (d / "bin" / "javac.exe").exists():
                return d / "bin"
    raise SystemExit("JDK 21 não achado (javac)")


def conferir_acesso(b: Path, classes: Path) -> None:
    """K56: o ZombieBuddy copia o corpo de cada @Patch para dentro da classe do Viewpoint, que é de
    outro pacote. Tudo o que esse corpo usa de outras classes nossas precisa ser public, senão o
    jogo dá IllegalAccessError no primeiro quadro. Confere no bytecode antes de empacotar."""
    pac = classes / "rsbrelevo"
    patches = [p for p in pac.glob("P*.class") if "$" not in p.name]
    usados: set[tuple[str, str]] = set()
    import re
    for p in patches:
        txt = subprocess.run([str(b / "javap"), "-c", "-p", str(p)], capture_output=True,
                             text=True, check=True).stdout
        for cls, nome in re.findall(r"// (?:Field|Method) (rsbrelevo/\w+)\.(\w+)", txt):
            if cls != "rsbrelevo/" + p.stem:
                usados.add((cls.split("/")[1], nome))
    erros = []
    for cls in sorted({c for c, _ in usados}):
        arq = pac / f"{cls}.class"
        txt = subprocess.run([str(b / "javap"), "-p", str(arq)], capture_output=True,
                             text=True, check=True).stdout
        linhas = txt.splitlines()
        if not any(l.startswith("public") and f"class rsbrelevo.{cls}" in l for l in linhas):
            erros.append(f"classe {cls} não é public")
        for c, nome in sorted(usados):
            if c != cls:
                continue
            decl = [l for l in linhas if re.search(rf"[\s.]{nome}(\(|;|,)", l)]
            if not decl or not all(l.strip().startswith("public") for l in decl):
                erros.append(f"{cls}.{nome} é usado dentro de um @Patch e não é public")
    if erros:
        raise SystemExit("addon de relevo: " + "; ".join(erros))
    print(f"acesso dos @Patch conferido: {len(usados)} membros, todos public")


def compilar() -> Path:
    if not ZB.exists():
        raise SystemExit(f"falta {ZB}")
    b = jdk()
    SAIDA.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        fontes = [str(p) for p in sorted(FONTE.rglob("*.java"))]
        subprocess.run([str(b / "javac"), "--release", "21", "-encoding", "UTF-8", "-nowarn",
                        "-cp", str(ZB), "-d", tmp, *fontes], check=True)
        conferir_acesso(b, Path(tmp))
        jar = SAIDA / JAR
        jar.unlink(missing_ok=True)
        subprocess.run([str(b / "jar"), "--create", "--file", str(jar), "-C", tmp, "."], check=True)
    return jar


def instalar() -> Path:
    jar = compilar()
    mod = Path.home() / "Zomboid" / "mods" / MOD_ID
    v42 = mod / "42"
    destino = v42 / "media" / "java" / "client"
    destino.mkdir(parents=True, exist_ok=True)
    (mod / "common").mkdir(parents=True, exist_ok=True)
    shutil.copy2(jar, destino / JAR)
    (v42 / "mod.info").write_text(MOD_INFO, encoding="utf-8")
    return mod


if __name__ == "__main__":
    acao = (sys.argv[1:] or ["instalar"])[0]
    print(compilar() if acao == "compilar" else instalar())
