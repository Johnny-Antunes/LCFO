"""Caches da mesa devolvem exatamente o que o cálculo direto devolveria."""

from __future__ import annotations

import pytest

from correlation_engine import calcular_score_caso
from graph_engine import processar_grafo_dataframe
from lcfo_ui.dados import DADOS
from lcfo_ui.servicos import (
    calcular_score_caso_em_cache, consultar_detalhes_caso, processar_grafo_dataframe_em_cache,
)

pytestmark = pytest.mark.skipif(not DADOS.cluster_info, reason="banco sem dados ingeridos")


def _caso():
    c = DADOS.cluster_info[0]
    pref = lambda p: [n[len(p):] for n in c["nodes"] if n.startswith(p)]
    return c, consultar_detalhes_caso(pref("CPF_"), pref("TEL_"), pref("PLACA_"))


def test_score_em_cache_igual_ao_direto():
    c, df = _caso()
    sub = DADOS.G.subgraph(c["nodes"])
    direto = calcular_score_caso(c, df, sub, betweenness_precalculado=0.5)
    assert calcular_score_caso_em_cache(c, df, sub, 0.5) == direto
    assert calcular_score_caso_em_cache(c, df, sub, 0.5) == direto      # 2ª vez: do cache
    # mudar os dados muda a chave
    assert calcular_score_caso_em_cache(c, df.head(3), sub, 0.5) == calcular_score_caso(c, df.head(3), sub, betweenness_precalculado=0.5)


def test_cache_devolve_copia():
    c, df = _caso()
    r1 = calcular_score_caso_em_cache(c, df, None, None)
    r1[3].append("ALTERADO PELO CHAMADOR")
    assert "ALTERADO PELO CHAMADOR" not in calcular_score_caso_em_cache(c, df, None, None)[3]


def test_grafo_de_descoberta_em_cache_igual_ao_direto():
    _, df = _caso()
    assert processar_grafo_dataframe_em_cache(df, "x") == processar_grafo_dataframe(df, alvo_principal="x")
