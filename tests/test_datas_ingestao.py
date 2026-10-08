"""
Datas lidas na ingestão (utils.tratar_data_flexivel).

Regressão: com dayfirst=True, "2026-09-01" (ISO / Excel lido como texto)
virava 9 de janeiro — dia e mês trocados sempre que o dia era <= 12.
"""

from __future__ import annotations

import pytest

from utils import tratar_data_flexivel


@pytest.mark.parametrize("entrada, esperado", [
    # ano na frente: sempre ano-mês-dia
    ("2026-09-01", "2026-09-01"),
    ("2026-09-13", "2026-09-13"),
    ("2026-03-05 00:00:00", "2026-03-05"),      # célula de data do Excel lida como texto
    ("2026-09-01 08:30:00", "2026-09-01"),
    ("2026-09-01T08:30:00", "2026-09-01"),
    ("0026-09-01", "2026-09-01"),               # ano corrompido "0026"
    # formato brasileiro: dia primeiro (comportamento mantido)
    ("01/09/2026", "2026-09-01"),
    ("13/09/2026", "2026-09-13"),
    ("05/03/2026 14:35", "2026-03-05"),
])
def test_datas_reconhecidas(entrada, esperado):
    assert tratar_data_flexivel(entrada, "arquivo.csv") == esperado


def test_data_invalida_cai_na_data_do_nome_do_arquivo():
    assert tratar_data_flexivel("2026-13-45", "CRIACAO_15092026.csv") == "2026-09-15"
    assert tratar_data_flexivel("", "CRIACAO_15092026.csv") == "2026-09-15"
