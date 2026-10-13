"""
Vínculo manual com rascunho (item 3): criar, editar com reversão, anotar vínculo oficial e o
bloqueio de remover vínculo da base. Roda na mesa real; o que gravar é apagado no fim.
"""

from __future__ import annotations

import pytest
from nicegui.testing import User

from lcfo_dominio import sketch_repo
from lcfo_ui.dados import DADOS
from lcfo_ui.grafo import GrafoBidirecionalNiceGUI
from tests.test_centro_comando import _enviar_do_iframe
from tests.test_fumaca import _abrir_primeira_mesa
from tests.test_sketch_interacao import _chave_do_grafo, _ctx_da_sessao, _esperar, _limpar_rastro

pytestmark = pytest.mark.skipif(not DADOS.cluster_info, reason="banco sem dados ingeridos")


@pytest.fixture
def mensagens(monkeypatch):
    enviadas = []
    monkeypatch.setattr(GrafoBidirecionalNiceGUI, "enviar_mensagem", lambda self, m: enviadas.append(m))
    return enviadas


def _par_oficial():
    c = DADOS.cluster_info[0]
    u, v = next(iter(DADOS.G.subgraph(c["nodes"]).edges()))
    return u, v


async def test_criar_editar_e_reverter_vinculo_manual(user: User, mensagens, monkeypatch) -> None:
    await _abrir_primeira_mesa(user)
    ctx = _ctx_da_sessao(user)
    sk, inicio = ctx.st.sketch_ativo_id, sketch_repo.agora()
    chave = _chave_do_grafo(user)
    a, b = _par_oficial()
    try:
        _enviar_do_iframe(user, chave, {"tipo": "edge_create", "tmp_id": "draft_x", "de": a, "para": b, "rotulo": "cônjuge",
                                        "direcao": "nenhuma", "situacao": "hipotese", "data_ref": "2026-09-12",
                                        "confianca": "4", "observacao": "informado pelo cliente"})
        await _esperar()
        patch = mensagens[-1]["patch"]
        assert patch["remove"]["edges"] == ["draft_x"]
        e = patch["add"]["edges"][0]
        assert (e["label"], e["situacao"], e["dashes"], e["confianca"], e["origem"]) == ("cônjuge", "hipotese", [6, 4], 4, "manual")
        assert not e["arrows"]["to"]["enabled"] and not e["arrows"]["from"]["enabled"]       # sem seta
        assert e["id"] in sketch_repo.carregar_overlay(sk)["edges"]                          # sobrevive à recarga

        _enviar_do_iframe(user, chave, {"tipo": "edge_update", "id": e["id"], "situacao": "confirmado", "rotulo": "sócio"})
        await _esperar()
        upd = mensagens[-1]["patch"]["update"]["edges"][0]
        assert (upd["label"], upd["dashes"]) == ("sócio", False)

        def _falha(*a_, **k_):
            raise RuntimeError("disco cheio")
        monkeypatch.setattr(sketch_repo, "atualizar_vinculo", _falha)
        _enviar_do_iframe(user, chave, {"tipo": "edge_update", "id": e["id"], "rotulo": "irmão"})
        await _esperar()
        assert mensagens[-1]["patch"]["update"]["edges"][0]["label"] == "sócio"           # reverte o otimista
        await user.should_see("revertida", retries=20)
    finally:
        ctx.st.nos_enriquecidos.pop(sk, None)
        _limpar_rastro(sk, inicio)


async def test_vinculo_oficial_so_anota_e_nao_remove(user: User, mensagens) -> None:
    await _abrir_primeira_mesa(user)
    ctx = _ctx_da_sessao(user)
    sk, inicio = ctx.st.sketch_ativo_id, sketch_repo.agora()
    chave = _chave_do_grafo(user)
    a, b = _par_oficial()
    try:
        _enviar_do_iframe(user, chave, {"tipo": "remove_request", "nodeIds": [], "edgeIds": ["e_0"]})
        await user.should_see("Vínculo derivado da base", retries=20)
        _enviar_do_iframe(user, chave, {"tipo": "edge_update", "id": "e_0", "rotulo": "x"})
        await user.should_see("Anotar vínculo", retries=20)

        _enviar_do_iframe(user, chave, {"tipo": "edge_create", "tmp_id": "draft_y", "de": a, "para": b, "rotulo": "mesmo endereço",
                                        "direcao": "de_para", "situacao": "confirmado", "ref_oficial": "e_0"})
        await _esperar()
        e = mensagens[-1]["patch"]["add"]["edges"][0]
        assert e["origem"] == "anotacao" and e["ref_oficial"] == "e_0" and e["id"] != "e_0"   # a oficial fica intacta
        await user.should_see("Anotação gravada", retries=20)
    finally:
        ctx.st.nos_enriquecidos.pop(sk, None)
        _limpar_rastro(sk, inicio)


async def test_rascunho_invalido_some_sem_gravar(user: User, mensagens) -> None:
    await _abrir_primeira_mesa(user)
    ctx = _ctx_da_sessao(user)
    sk = ctx.st.sketch_ativo_id
    antes = len(sketch_repo.listar_eventos(sk))
    _enviar_do_iframe(user, _chave_do_grafo(user), {"tipo": "edge_create", "tmp_id": "draft_z", "de": "CPF_1", "para": "CPF_1"})
    await _esperar()
    assert mensagens[-1]["patch"] == {"remove": {"nodes": [], "edges": ["draft_z"]}}
    assert len(sketch_repo.listar_eventos(sk)) == antes
