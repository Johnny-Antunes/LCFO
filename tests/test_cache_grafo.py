"""
O grafo deve ser reaproveitado enquanto `assistencias` não muda, e
recalculado quando muda (ingestão / promoção / fusão). Não grava no banco:
simula a mudança de versão. Sem banco (clone limpo), não há grafo: os testes pulam.
"""

from __future__ import annotations

import pytest

import graph_engine


@pytest.fixture
def grafo():
    g, _ = graph_engine.carregar_redes()
    if g is None:
        pytest.skip("banco sem dados ingeridos")
    return g


def test_mesma_versao_reaproveita_o_grafo(grafo):
    g2, _ = graph_engine.carregar_redes()
    assert grafo is g2


def test_versao_nova_recalcula_o_grafo(grafo, monkeypatch):
    versao = graph_engine.obter_versao_assistencias()
    monkeypatch.setattr(graph_engine, "obter_versao_assistencias", lambda: (versao[0] + 1, versao[1] + 1))
    g2, _ = graph_engine.carregar_redes()
    assert grafo is not g2
    assert grafo.number_of_nodes() == g2.number_of_nodes()  # mesmos dados -> mesmo grafo, só que recalculado
