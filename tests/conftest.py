"""Fixtures compartilhadas.

ISOLAMENTO DA BASE: antes de importar qualquer módulo do LCFO, o banco real é COPIADO (API de
backup do SQLite, consistente mesmo em WAL) para uma pasta temporária, e LCFO_DB_PATH aponta
para a cópia. Os testes de interface criam e apagam linhas — agora só na cópia; a base de
produção nunca é aberta para escrita pelo pytest. A cópia é apagada no fim da sessão.

LCFO_DEMO=1: a origem da cópia passa a ser o banco de demonstração (demo/banco_demo.db, gerado
por tools/gerar_banco_demo.py) e a base real nem é aberta. Sem a variável, nada muda.
"""

from __future__ import annotations

import atexit
import os
import shutil
import sqlite3
import tempfile
from pathlib import Path

_RAIZ = Path(__file__).resolve().parent.parent
BANCO_REAL = _RAIZ / "banco_fraudes.db"
BANCO_DEMO = _RAIZ / "demo" / "banco_demo.db"
USAR_DEMO = os.environ.get("LCFO_DEMO") == "1"
if USAR_DEMO and not BANCO_DEMO.exists():
    raise SystemExit("LCFO_DEMO=1, mas demo/banco_demo.db não existe: rode python tools/gerar_banco_demo.py")
ORIGEM = BANCO_DEMO if USAR_DEMO else BANCO_REAL
_PASTA_COPIA = Path(tempfile.mkdtemp(prefix="lcfo_testes_"))
BANCO_COPIA = _PASTA_COPIA / "banco_fraudes.db"
if ORIGEM.exists():
    _origem = sqlite3.connect(f"file:{ORIGEM}?mode=ro", uri=True)           # só leitura na origem
    _destino = sqlite3.connect(BANCO_COPIA)
    try:
        _origem.backup(_destino)
        if USAR_DEMO:                                                      # só aceita banco marcado como demo
            marca = _destino.execute("SELECT valor FROM demo_meta WHERE chave = 'origem'").fetchone()
            if not marca or marca[0] != "LCFO_DEMO_FICTICIO":
                raise SystemExit("demo/banco_demo.db não tem a marca de demonstração; regere com tools/gerar_banco_demo.py")
    finally:
        _destino.close()
        _origem.close()
os.environ["LCFO_DB_PATH"] = str(BANCO_COPIA)
atexit.register(shutil.rmtree, _PASTA_COPIA, ignore_errors=True)

import pytest  # noqa: E402

import anomalias_engine  # noqa: E402
import database  # noqa: E402

assert Path(database.DB_PATH).resolve() != BANCO_REAL.resolve(), "os testes não podem usar a base real"


@pytest.fixture
def banco_temporario(tmp_path, monkeypatch):
    """Banco SQLite vazio (schema completo) no lugar do banco_fraudes.db, só durante o teste."""
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "teste.db")
    database.garantir_schema_db()
    anomalias_engine.calcular_anomalias_macro_cached.cache_clear()
    anomalias_engine._agregado_consolidado_cached.cache_clear()
    anomalias_engine._extrair_top_infratores_cached.cache_clear()
    yield tmp_path
    anomalias_engine.calcular_anomalias_macro_cached.cache_clear()
    anomalias_engine._agregado_consolidado_cached.cache_clear()
    anomalias_engine._extrair_top_infratores_cached.cache_clear()
