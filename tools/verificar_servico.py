"""
Verifica (SÓ LEITURA) se a base tem datas gravadas no campo "servico".

Antes da correção de 13/10/2026, planilhas com uma coluna "Data do Servico" e sem coluna de
serviço própria tinham a data gravada como serviço. A ferramenta de datas não corrige isso;
só reingerir os arquivos afetados (tela Ingestão: reverta o lote e ingira de novo) corrige.

Uso:
    python tools/verificar_servico.py                 # banco_fraudes.db ao lado do database.py
    python tools/verificar_servico.py caminho/do.db
"""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PADRAO = ("servico GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]*' "
          "OR servico GLOB '[0-9][0-9]/[0-9][0-9]/[0-9][0-9][0-9][0-9]*'")


def main() -> int:
    caminho = Path(sys.argv[1]) if len(sys.argv) > 1 else RAIZ / "banco_fraudes.db"
    if not caminho.exists():
        print(f"Banco não encontrado: {caminho}")
        return 1
    con = sqlite3.connect(f"file:{caminho}?mode=ro", uri=True)      # nunca escreve
    afetado = False
    try:
        for tabela in ("assistencias", "criacoes_diarias"):
            total = con.execute(f"SELECT COUNT(*) FROM {tabela}").fetchone()[0]
            n = con.execute(f"SELECT COUNT(*) FROM {tabela} WHERE {PADRAO}").fetchone()[0]
            print(f"\n{tabela}: {n:,} de {total:,} linha(s) com data no campo serviço".replace(",", "."))
            if not n:
                continue
            afetado = True
            print("  exemplos:", con.execute(f"SELECT servico, COUNT(*) FROM {tabela} WHERE {PADRAO} GROUP BY 1 ORDER BY 2 DESC LIMIT 5").fetchall())
            print("  arquivos de origem (reingerir estes):")
            for arq, q in con.execute(f"SELECT arquivo, COUNT(*) FROM {tabela} WHERE {PADRAO} GROUP BY 1 ORDER BY 2 DESC LIMIT 30"):
                print(f"    {arq}: {q}")
    finally:
        con.close()
    print("\nResultado:", "há linhas afetadas (veja os arquivos acima)." if afetado else "nenhuma linha afetada.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
