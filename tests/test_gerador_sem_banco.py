"""
tools/gerar_criacoes_teste.py gera as planilhas só com dados próprios: a geração nunca abre
banco nenhum (nem o apontado por LCFO_DB_PATH) e não imprime identificadores de pessoas.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
FERRAMENTA = RAIZ / "tools" / "gerar_criacoes_teste.py"

# Roda a ferramenta num processo à parte com sqlite3.connect sabotado: se ela tentar abrir
# qualquer banco, o processo termina com erro.
SABOTAGEM = (
    "import runpy, sqlite3, sys\n"
    "def _proibido(*a, **k):\n"
    "    raise SystemExit('a ferramenta tentou abrir um banco: ' + repr(a[:1]))\n"
    "sqlite3.connect = _proibido\n"
    "sys.argv = [sys.argv[1]] + sys.argv[2:]\n"
    "runpy.run_path(sys.argv[0], run_name='__main__')\n"
)


def test_geracao_nunca_abre_banco_nem_imprime_identificadores(tmp_path):
    inexistente = tmp_path / "nao_existe.db"
    env = dict(os.environ, LCFO_DB_PATH=str(inexistente), PYTHONIOENCODING="utf-8")
    r = subprocess.run([sys.executable, "-c", SABOTAGEM, str(FERRAMENTA), "--saida", str(tmp_path / "csv"),
                        "--meses", "2", "--linhas-por-mes", "50"],
                       capture_output=True, text=True, encoding="utf-8", env=env, timeout=120)
    assert r.returncode == 0, r.stdout + r.stderr
    assert len(list((tmp_path / "csv").glob("TESTE_CRIACOES_*.csv"))) == 2
    assert not inexistente.exists()
    assert not re.search(r"\d{10,}", r.stdout), "a saída não pode trazer CPF ou telefone"


def test_codigo_da_geracao_nao_usa_sqlite():
    fonte = FERRAMENTA.read_text(encoding="utf-8")
    assert "sqlite3" not in fonte
    assert "banco_fraudes" not in fonte


def test_cpfs_validos_e_nomes_marcados(tmp_path):
    sys.path.insert(0, str(RAIZ / "tools"))
    import gerar_criacoes_teste as gerador
    from lcfo_dominio.tipos import cpf_valido

    gerador.gerar(tmp_path, "2026-09", 1, 200, 7)
    linhas = (tmp_path / "TESTE_CRIACOES_2026-09.csv").read_text(encoding="utf-8-sig").splitlines()[1:]
    campos = [ln.split(";") for ln in linhas]
    normais = [c for c in campos if c[2] not in ("SEM NUMERO", "SEM CONTATO")]
    assert normais and all(cpf_valido(c[3]) for c in normais)
    assert all(c[2].endswith(" FICTÍCIA") for c in normais)
