"""
Lista os nomes de serviço que existem no banco, com a contagem e a modalidade que o app atribui
a cada um. SOMENTE LEITURA: abre o banco em modo leitura e nunca grava.

Serve para entender os nomes reais dos serviços (por exemplo, os de assistência médica) antes de
mexer nas regras de modalidade. Ver docs/MODALIDADES_E_SERVICOS.md.

Proteções:
  - lê só a coluna de serviço; nunca lê nem imprime CPF, telefone, placa, nome ou município;
  - oculta os serviços com menos de 3 ocorrências (texto livre raro pode conter dado pessoal) e
    mostra só quantos foram ocultados;
  - troca qualquer sequência de 4 ou mais dígitos por "#".

Não importa o database.py (ele grava o esquema no banco ao ser importado).

Uso (na pasta do projeto):
    python tools/listar_servicos.py                    # banco ao lado do database.py
    $env:LCFO_DB_PATH = "outro.db"; python tools/listar_servicos.py
    python tools/listar_servicos.py --base blacklist   # criacoes (padrão), blacklist ou ambas
"""

from __future__ import annotations

import argparse
import os
import re
import sqlite3
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
MINIMO = 3
TABELAS = {"criacoes": ["criacoes_diarias"], "blacklist": ["assistencias"], "ambas": ["criacoes_diarias", "assistencias"]}

# Cópia das regras do app (anomalias_engine.py). tests/test_listar_servicos.py garante que continuem iguais.
TRECHOS_PET = ("PET", "VETERIN")
TRECHOS_RESID = ("ELETRIC", "ENCANAD", "CHAVEIR", "DESENTUP", "HIDRAUL")
TRECHOS_FORA_DO_RADAR = ("INFORMATIV", "CONSULTA")


def modalidade(servico: str) -> str:
    """Igual a anomalias_engine.classificar_modalidade."""
    s = str(servico or "").upper()
    if any(x in s for x in TRECHOS_PET):
        return "pet"
    if any(x in s for x in TRECHOS_RESID):
        return "residencial"
    return "auto"


def no_radar(servico: str) -> str:
    s = str(servico or "").upper()
    return "não (excluído)" if any(x in s for x in TRECHOS_FORA_DO_RADAR) else "sim"


def mascarar(texto: str) -> str:
    return re.sub(r"\d{4,}", "#", str(texto))


def contar(caminho: Path, base: str) -> dict:
    con = sqlite3.connect(f"file:{caminho.as_posix()}?mode=ro", uri=True)
    try:
        contagem: dict = {}
        for tabela in TABELAS[base]:
            existe = con.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (tabela,)).fetchone()
            if not existe:
                continue
            for servico, n in con.execute(f"SELECT COALESCE(servico, ''), COUNT(*) FROM {tabela} GROUP BY 1"):
                contagem[servico] = contagem.get(servico, 0) + n
        return contagem
    finally:
        con.close()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", choices=sorted(TABELAS), default="criacoes", help="tabela lida (padrão: criacoes)")
    a = ap.parse_args(argv)
    try:
        sys.stdout.reconfigure(encoding=sys.stdout.encoding or "utf-8", errors="replace")
    except Exception:
        pass

    caminho = Path(os.environ.get("LCFO_DB_PATH") or RAIZ / "banco_fraudes.db")
    if not caminho.exists():
        print("Banco não encontrado. Defina LCFO_DB_PATH ou rode na pasta do projeto.")
        return 2

    contagem = contar(caminho, a.base)
    visiveis = sorted(((n, s) for s, n in contagem.items() if n >= MINIMO), key=lambda x: (-x[0], x[1]))
    ocultos = [(n, s) for s, n in contagem.items() if n < MINIMO]

    print(f"Serviços em {a.base} ({len(contagem)} nomes distintos, {sum(contagem.values())} linhas)")
    print(f"{'linhas':>8}  {'modalidade':<12} {'no radar':<15} serviço")
    for n, s in visiveis:
        print(f"{n:>8}  {modalidade(s):<12} {no_radar(s):<15} {mascarar(s) or '(vazio)'}")
    if ocultos:
        print(f"\n{len(ocultos)} nome(s) com menos de {MINIMO} ocorrências ocultado(s) "
              f"({sum(n for n, _ in ocultos)} linha(s)).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
