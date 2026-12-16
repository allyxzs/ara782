import json
import sys

from .core import analisar, grafico_svg, relatorio_demo, resumo_texto
from .server import PORTA, servir

VERSAO = "1.0.0"
USO = f"""ARA 782 — Otimizador SQL (oficina mecânica)
Consultas reescritas e índices com prova numérica. Nada sai da máquina.

Uso:
  ara782 demo                      ordem de serviço determinística de exemplo
  ara782 otimizar [arquivo.sql]    analisa SQL (ou JSON) — sem arquivo: stdin
  ara782 otimizar --json arq.sql   relatório em JSON
  ara782 grafico [arquivo]         gera o SVG antes×depois (ou stdout)
  ara782 serve                     oficina web em http://127.0.0.1:{PORTA}
  ara782 --version | --help
"""


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] in ("--help", "-h", "ajuda"):
        print(USO)
        return 0
    comando, resto = args[0], args[1:]
    if comando in ("--version", "-v"):
        print("ara782", VERSAO)
    elif comando == "demo":
        print(resumo_texto(relatorio_demo()), end="")
    elif comando == "grafico":
        if resto:
            with open(resto[0], "w", encoding="utf-8") as f:
                f.write(grafico_svg())
        else:
            print(grafico_svg(), end="")
    elif comando == "serve":
        servir()
    elif comando in ("otimizar", "analisar"):
        json_out = "--json" in resto
        resto = [a for a in resto if a != "--json"]
        try:
            texto = open(resto[0], encoding="utf-8").read() if resto and resto[0] != "-" \
                else sys.stdin.read()
            rel = analisar(texto)
        except (OSError, ValueError) as e:
            print(f"erro ao ler/analisar: {e}", file=sys.stderr)
            return 1
        print(json.dumps(rel, ensure_ascii=False, indent=2) if json_out
              else resumo_texto(rel), end="" if not json_out else "\n")
    else:
        print("comando desconhecido:", comando, file=sys.stderr)
        print(USO)
        return 1
    return 0
