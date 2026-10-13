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


# ------------------------------------------------------------------ item 6: fusão pela interface
async def test_fundir_pela_interface_e_desfazer(user: User, mensagens) -> None:
    from lcfo_ui import overlay
    from nicegui import ui
    from tests.test_fumaca import _clicar
    await _abrir_primeira_mesa(user)
    ctx = _ctx_da_sessao(user)
    sk, inicio = ctx.st.sketch_ativo_id, sketch_repo.agora()
    chave = _chave_do_grafo(user)
    a, b = _par_oficial()
    try:
        x = sketch_repo.criar_entidade(sk, "placa", "ZZZ9Z98")
        y = sketch_repo.criar_entidade(sk, "placa", "ZZZ9Z99", campos={"modelo": "GOL"})
        sketch_repo.criar_vinculo(sk, y, a, rotulo="condutor")
        overlay.carregar(ctx.st, sk, forcar=True)
        ctx.sidebar_container.refresh()
        await user.should_see("Possíveis duplicatas", retries=20)              # sugestão, não decisão

        _enviar_do_iframe(user, chave, {"tipo": "merge_request", "ids": [x, y]})
        await user.should_see("Fundir 2 entidades", retries=20)
        await user.should_see("0 vínculo(s) redirecionado(s)")      # a prioritária (mais completa) já tem o vínculo
        await _clicar(user, [max((bt for bt in user.find(ui.button).elements if bt.text == "Fundir"), key=lambda e: e.id)])
        await _esperar()
        ov = sketch_repo.carregar_overlay(sk)
        sobrou = x if x in ov["nodes"] else y
        perdeu = y if sobrou == x else x
        assert perdeu not in ov["nodes"] and any(e["from"] == sobrou and e["to"] == a for e in ov["edges"].values())
        assert perdeu in mensagens[-1]["patch"]["remove"]["nodes"]

        await user.should_see("Desfazer fusão", retries=20)
        await _clicar(user, [bt for bt in user.find(ui.button).elements if bt.text == "Desfazer fusão"])
        await _esperar()
        ov = sketch_repo.carregar_overlay(sk)
        assert x in ov["nodes"] and y in ov["nodes"]
        assert sorted((e["from"], e["to"], e["rotulo"]) for e in ov["edges"].values()) == [(y, a, "condutor")]

        o1, o2 = [n for n in DADOS.cluster_info[0]["nodes"] if n.startswith("PLACA_")][:2]   # duas oficiais do mesmo tipo
        _enviar_do_iframe(user, chave, {"tipo": "merge_request", "ids": [o1, o2]})
        await user.should_see("Duas entidades da base oficial", retries=20)
        await _clicar(user, [bt for bt in user.find(ui.button).elements if bt.text == "Vincular como mesma entidade"])
        await _esperar()
        assert any(e["rotulo"] == "MESMA_ENTIDADE" for e in sketch_repo.carregar_overlay(sk)["edges"].values())
    finally:
        ctx.st.nos_enriquecidos.pop(sk, None)
        _limpar_rastro(sk, inicio)
        import sqlite3, database
        con = sqlite3.connect(database.DB_PATH)
        con.execute("DELETE FROM sketch_aliases WHERE id_sketch = ? AND node_id_antigo IN ('PLACA_ZZZ9Z98', 'PLACA_ZZZ9Z99')", (sk,))
        con.commit(); con.close()


# ------------------------------------------------------------------ item 7: pivô pela interface
async def test_pivo_pela_folha_roda_fora_do_loop_e_desfaz(user: User, mensagens) -> None:
    import asyncio
    from nicegui import ui
    from lcfo_dominio import pivos
    from tests.test_fumaca import _clicar
    await _abrir_primeira_mesa(user)
    ctx = _ctx_da_sessao(user)
    sk, inicio = ctx.st.sketch_ativo_id, sketch_repo.agora()
    chave = _chave_do_grafo(user)
    cpf = next(n for n in DADOS.cluster_info[0]["nodes"] if n.startswith("CPF_"))
    pivos.limpar_cache()
    try:
        _enviar_do_iframe(user, chave, {"tipo": "pivot_request", "pivo": "acionamentos", "nodeIds": [cpf]})
        await user.should_see("Acionamentos", retries=20)
        await user.should_see("Estimativa:", retries=20)
        await _clicar(user, [b for b in user.find(ui.button).elements if b.text == "Rodar"])
        for _ in range(100):                                           # roda numa thread; o loop segue livre
            await asyncio.sleep(0.05)
            ex = pivos.listar_execucoes(sk, 1)
            if ex and ex[0]["estado"] in ("concluida", "falha"):
                break
        assert ex[0]["estado"] == "concluida" and ex[0]["pivo"] == "acionamentos"
        await _esperar(20)
        ov = sketch_repo.carregar_overlay(sk)["nodes"]
        novos = [n for n in ov.values() if n.get("id_execucao") == ex[0]["id"]]
        assert novos and all(n["tipo"] == "assistencia" for n in novos)
        assert any("add" in m.get("patch", {}) for m in mensagens if m.get("type") == "lcfo:graph_patch")
        await user.should_see("Concluída", retries=30)                 # aba Atividade
        await _clicar(user, [b for b in user.find(ui.button).elements if b.text == "Desfazer"])
        await _esperar()
        assert not [n for n in sketch_repo.carregar_overlay(sk)["nodes"].values() if n.get("id_execucao") == ex[0]["id"]]
    finally:
        ctx.st.nos_enriquecidos.pop(sk, None)
        ctx.st.aba_painel_lateral = "Entities"
        _limpar_rastro(sk, inicio)
        import sqlite3, database
        con = sqlite3.connect(database.DB_PATH)
        con.execute("DELETE FROM sketch_execucoes WHERE id_sketch = ? AND iniciado_em >= ?", (sk, inicio))
        con.commit(); con.close()


# ------------------------------------------------------------------ item 8: posições em lote
async def test_posicoes_salvas_em_lote_sobrevivem_a_recarga(user: User, mensagens) -> None:
    import sqlite3, database
    from lcfo_ui.grafo import montar_payload_grafo
    await _abrir_primeira_mesa(user)
    ctx = _ctx_da_sessao(user)
    sk, inicio = ctx.st.sketch_ativo_id, sketch_repo.agora()
    chave = _chave_do_grafo(user)
    a, b = _par_oficial()
    if sketch_repo.carregar_posicoes(sk, "organico") or sketch_repo.carregar_posicoes(sk, "arvore"):
        pytest.skip("o sketch real já tem posições arrumadas: o teste não mexe nelas")
    try:
        _enviar_do_iframe(user, chave, {"tipo": "save_positions", "layout": "organico", "rev": 3,
                                        "posicoes": {a: {"x": 1234, "y": -567}, "tmp_x": {"x": 0, "y": 0}}})
        await _esperar()
        assert mensagens[-1] == {"type": "lcfo:positions_saved", "rev": 3}
        assert sketch_repo.carregar_posicoes(sk, "organico") == {a: {"x": 1234.0, "y": -567.0, "fixado": False}}   # tmp_ não grava
        cg = next(iter(ctx.st.contexto_grafo_ativo.values()))
        p = cg["montar_payload"]("organico")
        no = next(n for n in p["nodes"] if n["id"] == a)
        assert (no["x"], no["y"]) == (1234, -567)                                   # a recarga preserva
        assert any(e.get("datas") for e in p["edges"])                              # datas para o caminho cronológico

        _enviar_do_iframe(user, chave, {"tipo": "pin_nodes", "layout": "arvore", "fixado": True, "posicoes": {b: {"x": 5, "y": 6}}})
        _enviar_do_iframe(user, chave, {"tipo": "save_positions", "layout": "arvore", "rev": 4, "posicoes": {a: {"x": 9, "y": 9}}})
        await _esperar()
        _enviar_do_iframe(user, chave, {"tipo": "clear_layout_positions", "layout": "arvore"})          # "refazer tudo"
        await _esperar()
        assert sketch_repo.carregar_posicoes(sk, "arvore") == {b: {"x": 5.0, "y": 6.0, "fixado": True}}   # só o fixado fica
        assert cg["montar_payload"]("arvore")["posicoes_por_layout"]["arvore"][b]["fixado"] is True
    finally:
        _limpar_rastro(sk, inicio)


# ------------------------------------------------------------------ item 9: painel editável, notas, flag
async def test_flag_nota_e_campos_persistem(user: User, mensagens) -> None:
    import asyncio
    from nicegui import ui
    from tests.test_fumaca import _clicar
    await _abrir_primeira_mesa(user)
    ctx = _ctx_da_sessao(user)
    sk, inicio = ctx.st.sketch_ativo_id, sketch_repo.agora()
    chave = _chave_do_grafo(user)
    a, _ = _par_oficial()
    if sketch_repo.detalhes(sk, a)["origem"]:
        pytest.skip("o nó oficial já tem anotação real neste sketch")
    try:
        _enviar_do_iframe(user, chave, {"tipo": "entity_update", "node_id": a, "aparencia": {"flag": "red"}})
        await _esperar()
        upd = mensagens[-1]["patch"]["update"]["nodes"][0]
        assert upd["id"] == a and upd["flag"] == "red" and upd["borderWidth"] == 4
        cg = next(iter(ctx.st.contexto_grafo_ativo.values()))
        no = next(n for n in cg["montar_payload"]("organico")["nodes"] if n["id"] == a)
        assert no["flag"] == "red"                                                   # sobrevive à recarga
        assert sketch_repo.detalhes(sk, a)["origem"] == "anotacao_oficial"           # o dado oficial não muda

        _enviar_do_iframe(user, chave, {"tipo": "node_select", "node_id": a})
        await user.should_see("base oficial (anotação por cima)", retries=20)
        ed = user.find(ui.editor).elements.pop()
        ed.value = "<p>visto no endereço</p>"
        for _ in range(30):                                                          # salva sozinho ~800 ms depois
            await asyncio.sleep(0.1)
            if sketch_repo.detalhes(sk, a)["nota"]:
                break
        assert sketch_repo.detalhes(sk, a)["nota"] == "<p>visto no endereço</p>"
        await user.should_see("salvo", retries=20)

        x = sketch_repo.criar_entidade(sk, "placa", "ZZZ9Z97")
        _enviar_do_iframe(user, chave, {"tipo": "node_select", "node_id": x})
        await user.should_see("Salvar campos", retries=20)
        modelo = next(i for i in user.find(ui.input).elements if (i.props.get("label") or "").startswith("Modelo"))
        modelo.value = "GOL"
        await _clicar(user, [b for b in user.find(ui.button).elements if b.text == "Salvar campos"])
        await _esperar()
        assert sketch_repo.detalhes(sk, x)["campos"]["modelo"] == "GOL"
    finally:
        ctx.st.nos_enriquecidos.pop(sk, None)
        _limpar_rastro(sk, inicio)


# ------------------------------------------------------------------ item 12: filtros por regra salvos
async def test_filtro_por_regra_salvo_e_excluido(user: User, mensagens) -> None:
    await _abrir_primeira_mesa(user)
    ctx = _ctx_da_sessao(user)
    sk, inicio = ctx.st.sketch_ativo_id, sketch_repo.agora()
    chave = _chave_do_grafo(user)
    cg = next(iter(ctx.st.contexto_grafo_ativo.values()))
    p = cg["montar_payload"]("organico")
    campos = {c["campo"]: c for c in p["campos_filtraveis"]}
    assert {"tipo", "grau", "origem", "flag", "execucao", "primeira_data"} <= set(campos)
    assert {o["valor"] for o in campos["tipo"]["opcoes"]} == {n["tipo"] for n in p["nodes"]}      # tipos do registro presentes
    antes = len(sketch_repo.listar_filtros(sk))
    try:
        filtro = {"combinacao": "todas", "modo": "ocultar", "regras": [{"campo": "tipo", "operador": "é um de", "valor": ["placa"]},
                                                                       {"campo": "grau", "operador": "≥", "valor": "3"},
                                                                       {"campo": "x", "operador": "inventado", "valor": 1}]}
        _enviar_do_iframe(user, chave, {"tipo": "filter_save", "nome": "Placas com 3+", "filtro": filtro})
        await _esperar()
        salvos = mensagens[-1]["filtros"]
        assert mensagens[-1]["type"] == "lcfo:filtros_salvos" and len(salvos) == antes + 1
        novo = next(f for f in salvos if f["nome"] == "Placas com 3+")
        assert len(novo["filtro"]["regras"]) == 2                                   # a regra inválida não é gravada
        assert any(f["nome"] == "Placas com 3+" for f in cg["montar_payload"]("organico")["filtros_salvos"])   # volta na recarga
        _enviar_do_iframe(user, chave, {"tipo": "filter_delete", "id": novo["id"]})
        await _esperar()
        assert len(sketch_repo.listar_filtros(sk)) == antes
    finally:
        import sqlite3, database
        con = sqlite3.connect(database.DB_PATH)
        con.execute("DELETE FROM sketch_filtros WHERE id_sketch = ? AND criado_em >= ?", (sk, inicio))
        con.commit(); con.close()
        _limpar_rastro(sk, inicio)
