"""Fixtures compartilhadas."""

from __future__ import annotations

import pytest

import anomalias_engine
import database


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
