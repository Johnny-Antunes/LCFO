"""
Interação dentro do sketch: gaveta Entities <-> grafo, e a aba Add.

Cobre os bugs corrigidos: seleção parcial enviada ao grafo (6 ids aleatórios),
busca/rolagem perdidas a cada clique (gaveta inteira redesenhada), foco com id
cru, vazamento entre descobertas e o Add que trazia vizinhos (e a seguradora)
sem o próprio CPF.
"""

from __future__ import annotations

import asyncio
import re

import pandas as pd
import pytest
from nicegui import ui
from nicegui.testing import User

import database
import enrich_engine
import sqlite3
from lcfo_dominio import sketch_repo
from lcfo_ui.contexto import Pagina
from lcfo_ui.dados import DADOS
from lcfo_ui.grafo import GrafoBidirecionalNiceGUI
from tests.test_centro_comando import _enviar_do_iframe
from tests.test_fumaca import _abrir_primeira_mesa, _clicar

pytestmark = pytest.mark.skipif(not DADOS.cluster_info, reason="banco sem dados ingeridos")


async def _esperar(n=8):
    for _ in range(n):
        await asyncio.sleep(0.02)


def _campo_busca(user: User):
    return next(e for e in user.find(ui.input).elements if (e.props.get("placeholder") or "").startswith("Nome, CPF"))


def _cpf_com_nome():
    c = DADOS.cluster_info[0]
    return next(n for n in c["nodes"] if n.startswith("CPF_") and DADOS.G.nodes[n].get("nome_titular") not in ("", "N/D"))


def _ctx_da_sessao(user: User) -> Pagina:
    """O ctx (Pagina) da sessão simulada: está na closure do handler da ponte do grafo."""
    ponte = next(e for e in user.find(ui.element).elements if e.props.get("id") == "lcfo-graph-bridge")
    handler = next(iter(ponte._event_listeners.values())).handler
    return next(c.cell_contents for c in handler.__closure__ if isinstance(c.cell_contents, Pagina))


def _chave_do_grafo(user: User) -> str:
    iframe = next(e for e in user.find(ui.html).elements if "lcfo_grafo_assets" in (e.content or ""))
    return re.search(r'id="grafo-iframe-(.+?)-[0-9a-f]{6}"', iframe.content).group(1)


# ------------------------------------------------------------------ Add / Enrich (motor)
def test_add_traz_o_proprio_cpf_com_nome_e_sem_seguradora():
    cpf_no = _cpf_com_nome()
    valor_formatado = DADOS.G.nodes[cpf_no]["valor"]            # "123.456.789-01": o analista digita assim
    res = enrich_engine.enriquecer_entidade_local("cpf", valor_formatado)
    assert res["total_encontrado"] > 0
    assert res["no_origem"] == cpf_no
    origem = res["novos_nos"][0]
    assert origem["id"] == cpf_no and origem["nome_titular"] == DADOS.G.nodes[cpf_no]["nome_titular"]
    assert origem["label"] == origem["nome_titular"]           # CPF rotulado pelo nome, como no grafo
    assert not any(n["tipo"] == "empresa" for n in res["novos_nos"])
    ids = {n["id"] for n in res["novos_nos"]}
    assert all(a["from"] in ids and a["to"] in ids for a in res["novas_arestas"])   # nenhuma aresta solta


def test_add_telefone_formatado_e_inexistente():
    tel_no = next(n for n in DADOS.G.nodes if n.startswith("TEL_"))
    res = enrich_engine.enriquecer_entidade_local("telefone", DADOS.G.nodes[tel_no]["valor"])
    assert res["no_origem"] == tel_no
    assert enrich_engine.enriquecer_entidade_local("cpf", "000.000.000-00")["total_encontrado"] == 0


# ------------------------------------------------------------------ gaveta <-> grafo
async def test_selecionar_todos_envia_todos_os_ids_ao_grafo(user: User, monkeypatch: pytest.MonkeyPatch) -> None:
    enviados = []
    monkeypatch.setattr(GrafoBidirecionalNiceGUI, "sincronizar_selecao", lambda self, ids: enviados.append(set(ids)))
    await _abrir_primeira_mesa(user)
    total = len(DADOS.cluster_info[0]["nodes"])
    await _clicar(user, sorted(user.find(ui.checkbox).elements, key=lambda e: e.id)[:1])   # "selecionar todos" (o 1º criado)
    await _esperar()
    assert enviados and len(enviados[-1]) == total                     # antes: 6 aleatórios
    await user.should_see(f"{total} selecionado(s)")


async def test_marcar_preserva_busca_e_lista(user: User) -> None:
    await _abrir_primeira_mesa(user)
    cpf_no = _cpf_com_nome()
    valor = DADOS.G.nodes[cpf_no]["valor"]
    _campo_busca(user).value = valor
    await _esperar()
    await user.should_see("1 de ")
    await _clicar(user, sorted(user.find(ui.checkbox).elements, key=lambda e: e.id)[-1:])
    await user.should_see("1 selecionado(s)", retries=20)
    assert _campo_busca(user).value == valor                           # a busca continua lá
    await user.should_see(DADOS.G.nodes[cpf_no]["nome_titular"])       # e a lista continua filtrada
    await user.should_see("1 de ")


async def test_clique_no_grafo_foca_com_nome_sem_perder_busca(user: User) -> None:
    await _abrir_primeira_mesa(user)
    cpf_no = _cpf_com_nome()
    _campo_busca(user).value = "silva"
    await _esperar()
    chave = _chave_do_grafo(user)
    _enviar_do_iframe(user, chave, {"tipo": "node_click", "nodeId": cpf_no})
    _enviar_do_iframe(user, chave, {"tipo": "clear_selection"})
    await _esperar()
    ctx = _ctx_da_sessao(user)
    assert ctx.st.entidade_foco == cpf_no
    await user.should_see(DADOS.G.nodes[cpf_no]["nome_titular"], retries=20)   # cartão de foco com o nome
    assert _campo_busca(user).value == "silva"                                  # a gaveta não foi redesenhada


async def test_selecao_vinda_do_grafo_marca_a_lista(user: User) -> None:
    await _abrir_primeira_mesa(user)
    alguns = DADOS.cluster_info[0]["nodes"][:3]
    _enviar_do_iframe(user, _chave_do_grafo(user), {"tipo": "sync_selection_from_canvas", "ids": alguns})
    await _esperar()
    await user.should_see("3 selecionado(s)", retries=20)
    ctx = _ctx_da_sessao(user)
    assert ctx.st.selecao_entidades[ctx.st.sketch_ativo_id] == set(alguns)


async def test_descobertas_nao_compartilham_selecao_nem_enrich(user: User) -> None:
    await user.open("/")
    df = pd.DataFrame({"cpf": ["52998224725", "11144477735"], "telefone": ["11987654321", "11912345678"],
                       "placa": ["", ""], "titular": ["FULANO A", "FULANO B"], "cidade": ["SANTOS", "SANTOS"],
                       "uf": ["SP", "SP"], "data": ["2026-09-01", "2026-09-02"], "servico": ["REBOQUE"] * 2,
                       "id_assistencia": ["1", "2"]})
    ctx = _ctx_da_sessao(user)
    with user.client:
        ctx.abrir_descoberta({"alvo_buscado": "Teste A", "termo_limpo": "SANTOS"}, df, {})
    await user.should_not_see("Montando a mesa", retries=300)
    await user.should_see("FULANO A", retries=50)                      # entidades da descoberta, com nome
    ctx.st.selecao_entidades.setdefault("DESCOBERTA", set()).add("CPF_52998224725")
    ctx.st.nos_enriquecidos["DESCOBERTA"] = {"nodes": {"CPF_X": {"id": "CPF_X"}}, "edges": {}}
    with user.client:
        ctx.abrir_descoberta({"alvo_buscado": "Teste B", "termo_limpo": "SANTOS"}, df, {})
    assert not ctx.st.selecao_entidades.get("DESCOBERTA")
    assert "DESCOBERTA" not in ctx.st.nos_enriquecidos


async def test_add_pela_gaveta_foca_o_cpf_e_atualiza_a_lista(user: User) -> None:
    await _abrir_primeira_mesa(user)
    ctx = _ctx_da_sessao(user)
    # um CPF fora da célula aberta (de outra célula), digitado com pontuação
    fora = next(n for c in DADOS.cluster_info[1:] for n in c["nodes"] if n.startswith("CPF_"))
    inicio = sketch_repo.agora()
    await _clicar(user, list(user.find("Add").elements))
    await _esperar()
    campo = next(e for e in user.find(ui.input).elements if (e.props.get("placeholder") or "").startswith("Digite"))
    campo.value = DADOS.G.nodes[fora]["valor"]
    await _clicar(user, list(user.find("Buscar e Adicionar").elements))
    await _esperar(20)
    assert ctx.st.entidade_foco == fora                                # o grafo abre focado no CPF adicionado
    sk = ctx.st.sketch_ativo_id
    balde = sketch_repo.carregar_overlay(sk)["nodes"]                  # gravado nas tabelas do sketch
    try:
        assert fora in balde and not any(k.startswith("EMPRESA_") for k in balde)
        assert balde[fora]["origem"] == "manual"                       # o pedido; os vizinhos vêm como 'pivo'
        assert all(v["origem"] == "pivo" for k, v in balde.items() if k != fora)
        await user.should_see(f"Entities ({len(set(DADOS.cluster_info[0]['nodes']) | set(balde))})", retries=50)
    finally:
        # Não deixa rastro no sketch real (exclusão física só aqui, no teste: a interface nunca apaga).
        ctx.st.nos_enriquecidos.pop(sk, None)
        con = sqlite3.connect(database.DB_PATH)
        for tab in ("sketch_entidades", "sketch_vinculos", "sketch_eventos"):
            col = "quando" if tab == "sketch_eventos" else "criado_em"
            con.execute(f"DELETE FROM {tab} WHERE id_sketch = ? AND {col} >= ?", (sk, inicio))
        con.commit(); con.close()


# ------------------------------------------------------------------ item 4: remover, desfazer, lixeira
def _limpar_rastro(sk: str, inicio: str) -> None:
    """Apaga SÓ o que o teste criou (desde `inicio`): a suíte também roda na base real, com auditoria de verdade."""
    con = sqlite3.connect(database.DB_PATH)
    for tab, col in (("sketch_entidades", "criado_em"), ("sketch_vinculos", "criado_em"), ("sketch_eventos", "quando"),
                     ("sketch_posicoes", "atualizado_em")):
        con.execute(f"DELETE FROM {tab} WHERE id_sketch = ? AND {col} >= ?", (sk, inicio))
    con.commit(); con.close()


async def test_remover_do_sketch_com_motivo_desfazer_e_lixeira(user: User, monkeypatch: pytest.MonkeyPatch) -> None:
    patches = []
    monkeypatch.setattr(GrafoBidirecionalNiceGUI, "enviar_patch", lambda self, p: patches.append(p))
    await _abrir_primeira_mesa(user)
    ctx = _ctx_da_sessao(user)
    sk, inicio = ctx.st.sketch_ativo_id, sketch_repo.agora()
    no = enrich_engine._montar_no_entidade("placa", "ZZZ9Z99", 1, DADOS.cluster_info[0]["hub_id"])
    sketch_repo.adicionar(sk, [no])
    try:
        oficial = DADOS.cluster_info[0]["nodes"][0]
        _enviar_do_iframe(user, _chave_do_grafo(user), {"tipo": "remove_request", "nodeIds": [oficial], "edgeIds": []})
        await user.should_see("Use Isolar nó", retries=20)              # dado oficial: bloqueado
        assert sketch_repo.listar_lixeira(sk) == []

        _enviar_do_iframe(user, _chave_do_grafo(user), {"tipo": "remove_request", "nodeIds": [no["id"]], "edgeIds": []})
        await user.should_see("Remover do sketch", retries=20)
        await user.should_see("1 nó será removido")
        await _clicar(user, [b for b in user.find(ui.button).elements if b.text == "Homônimo"])
        await _clicar(user, [b for b in user.find(ui.button).elements if b.text == "Remover"])
        await _esperar()
        assert no["id"] not in sketch_repo.carregar_overlay(sk)["nodes"]
        assert patches[-1] == {"remove": {"nodes": [no["id"]], "edges": []}}
        lix = sketch_repo.listar_lixeira(sk)
        assert lix[0]["motivo"] == "Homônimo" and lix[0]["n_nos"] == 1

        await user.should_see("Desfazer", retries=20)
        await _clicar(user, [b for b in user.find(ui.button).elements if b.text == "Desfazer"])
        await _esperar()
        assert no["id"] in sketch_repo.carregar_overlay(sk)["nodes"]
        assert patches[-1]["add"]["nodes"][0]["id"] == no["id"]
        assert [e["acao"] for e in sketch_repo.listar_eventos(sk)][:2] == ["restaurar", "remover"]
    finally:
        ctx.st.nos_enriquecidos.pop(sk, None)
        _limpar_rastro(sk, inicio)
