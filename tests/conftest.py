"""Fixtures compartilhadas.

ISOLAMENTO DA BASE: antes de importar qualquer módulo do LCFO, o banco real é COPIADO (API de
backup do SQLite, consistente mesmo em WAL) para uma pasta temporária, e LCFO_DB_PATH aponta
para a cópia. Os testes de interface criam e apagam linhas — agora só na cópia; a base de
produção nunca é aberta para escrita pelo pytest. A cópia é apagada no fim da sessão.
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
_PASTA_COPIA = Path(tempfile.mkdtemp(prefix="lcfo_testes_"))
BANCO_COPIA = _PASTA_COPIA / "banco_fraudes.db"
if BANCO_REAL.exists():
    _origem = sqlite3.connect(f"file:{BANCO_REAL}?mode=ro", uri=True)       # só leitura na base real
    _destino = sqlite3.connect(BANCO_COPIA)
    try:
        _origem.backup(_destino)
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
