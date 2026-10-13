"""
Cada módulo importado PRIMEIRO, num processo novo (como `python app_nicegui.py` faz).

Os testes comuns importam database antes de tudo (conftest) e por isso não pegavam um import
circular: database chama garantir_schema_db() no próprio import, e o esquema do domínio não
pode depender de módulos que importam database.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent


@pytest.mark.parametrize("modulo", ["lcfo_dominio.sketch_repo", "lcfo_dominio.pivos", "lcfo_dominio.fusao",
                                    "lcfo_dominio.tipos", "lcfo_dominio.schema", "database"])
def test_modulo_importa_sozinho(modulo):
    r = subprocess.run([sys.executable, "-c", f"import {modulo}"], cwd=RAIZ, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-2000:]


def test_app_sobe_ate_o_ui_run():
    """Executa app_nicegui.py com ui.run trocado por um marcador (não sobe servidor)."""
    codigo = ("src = open('app_nicegui.py', encoding='utf-8').read().replace('ui.run(', 'print(\"SUBIU\") or (lambda *a, **k: None)(')\n"
              "exec(compile(src, 'app_nicegui.py', 'exec'))")
    r = subprocess.run([sys.executable, "-c", codigo], cwd=RAIZ, capture_output=True, text=True, timeout=180)
    assert r.returncode == 0 and "SUBIU" in r.stdout, r.stderr[-2000:]


def test_suite_nunca_usa_a_base_real():
    """O conftest copia o banco e aponta LCFO_DB_PATH para a cópia antes de qualquer import."""
    import database
    import graph_engine
    from tests.conftest import BANCO_REAL
    assert Path(database.DB_PATH).resolve() != BANCO_REAL.resolve()
    assert Path(graph_engine.DB_PATH).resolve() == Path(database.DB_PATH).resolve()
