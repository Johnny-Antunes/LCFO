"""
Quick-add no canvas e colar com detecção de tipo (item 2): o iframe pede, o Python detecta,
grava no sketch e responde com patch. Roda na mesa real; o que gravar é apagado no fim.
"""

from __future__ import annotations

import pytest
from nicegui import ui
from nicegui.testing import User

from lcfo_dominio import sketch_repo
from lcfo_ui import quick_add
from lcfo_ui.dados import DADOS
from lcfo_ui.grafo import GrafoBidirecionalNiceGUI
from tests.test_centro_comando import _enviar_do_iframe
from tests.test_fumaca import _abrir_primeira_mesa, _clicar
from tests.test_sketch_interacao import _chave_do_grafo, _ctx_da_sessao, _esperar, _limpar_rastro

pytestmark = pytest.mark.skipif(not DADOS.cluster_info, reason="banco sem dados ingeridos")


# ------------------------------------------------------------------ regras puras
def test_colar_vinte_linhas_mistas_classifica_todas():
    linhas = (["529.982.247-25", "(11) 98765-4321", "abc-1d23", "Av. Paulista, 1000", "11987654374"] * 4)
    itens = quick_add.classificar_linhas(linhas)
    assert len(itens) == 20 and all(it["candidatos"] for it in itens)
    tipos_ = [it["tipo"] for it in itens[:5]]
    assert tipos_ == ["cpf", "telefone", "placa", "endereco", None]          # a ambígua fica sem tipo
    assert itens[4]["ambiguo"] and {c["tipo"] for c in itens[4]["candidatos"]} == {"cpf", "telefone"}
    assert quick_add.classificar_linhas(["texto qualquer"])[0]["incluir"] is False


def test_grade_em_volta_do_cursor():
    g = quick_add.posicoes_em_grade(4, 100, 200)
    assert len(g) == 4 and sum(p["x"] for p in g) / 4 == 100 and sum(p["y"] for p in g) / 4 == 200


# ------------------------------------------------------------------ fluxo na mesa
@pytest.fixture
def mensagens(monkeypatch):
    enviadas = []
    monkeypatch.setattr(GrafoBidirecionalNiceGUI, "enviar_mensagem", lambda self, m: enviadas.append(m))
    return enviadas


async def test_quick_add_detecta_cria_e_nao_duplica(user: User, mensagens) -> None:
    await _abrir_primeira_mesa(user)
    ctx = _ctx_da_sessao(user)
    sk, inicio = ctx.st.sketch_ativo_id, sketch_repo.agora()
    chave = _chave_do_grafo(user)
    try:
        _enviar_do_iframe(user, chave, {"tipo": "quick_add_detect", "req_id": 7, "texto": "zzz-9z99"})
        res = mensagens[-1]
        assert res["type"] == "lcfo:quick_add_result" and res["req_id"] == 7
        assert res["candidatos"][0]["tipo"] == "placa" and res["candidatos"][0]["valor_fmt"] == "ZZZ-9Z99"

        _enviar_do_iframe(user, chave, {"tipo": "quick_add_commit", "tmp_id": "tmp_a", "tipo_entidade": "placa",
                                        "valor": "zzz-9z99", "x": 321, "y": -45})
        await _esperar()
        patch = mensagens[-1]["patch"]
        assert patch["remove"]["nodes"] == ["tmp_a"] and patch["add"]["nodes"][0]["id"] == "PLACA_ZZZ9Z99"
        assert patch["focus"] == "PLACA_ZZZ9Z99"
        no = sketch_repo.carregar_overlay(sk)["nodes"]["PLACA_ZZZ9Z99"]           # sobrevive à recarga, no lugar
        assert (no["x"], no["y"], no["origem"]) == (321, -45, "manual")

        _enviar_do_iframe(user, chave, {"tipo": "quick_add_commit", "tmp_id": "tmp_b", "tipo_entidade": "placa",
                                        "valor": "ZZZ9Z99", "x": 0, "y": 0})
        await _esperar()
        assert mensagens[-1]["patch"] == {"remove": {"nodes": ["tmp_b"], "edges": []}, "focus": "PLACA_ZZZ9Z99"}
        assert sketch_repo.contar_entidades(sk) == 1

        oficial = next(n for n in DADOS.cluster_info[0]["nodes"] if n.startswith("PLACA_"))
        _enviar_do_iframe(user, chave, {"tipo": "quick_add_commit", "tmp_id": "tmp_c", "tipo_entidade": "placa",
                                        "valor": oficial.split("_", 1)[1], "x": 0, "y": 0})
        await _esperar()
        assert mensagens[-1]["patch"]["focus"] == oficial and sketch_repo.contar_entidades(sk) == 1   # oficial: só foca

        _enviar_do_iframe(user, chave, {"tipo": "quick_add_commit", "tmp_id": "tmp_d", "tipo_entidade": "placa",
                                        "valor": "12", "x": 0, "y": 0})
        await _esperar()
        assert mensagens[-1]["patch"] == {"remove": {"nodes": ["tmp_d"], "edges": []}}            # inválido: some
        await user.should_see("valor inválido", retries=20)
    finally:
        ctx.st.nos_enriquecidos.pop(sk, None)
        _limpar_rastro(sk, inicio)
        _limpar_posicoes(sk)


def _limpar_posicoes(sk: str) -> None:
    import sqlite3, database
    con = sqlite3.connect(database.DB_PATH)
    con.execute("DELETE FROM sketch_posicoes WHERE id_sketch = ? AND node_id NOT IN (SELECT node_id FROM sketch_entidades WHERE id_sketch = ?)",
                (sk, sk))
    con.commit(); con.close()


async def test_endereco_pede_campos_obrigatorios(user: User, mensagens) -> None:
    await _abrir_primeira_mesa(user)
    ctx = _ctx_da_sessao(user)
    sk, inicio = ctx.st.sketch_ativo_id, sketch_repo.agora()
    try:
        _enviar_do_iframe(user, _chave_do_grafo(user), {"tipo": "quick_add_commit", "tmp_id": "tmp_e", "tipo_entidade": "endereco",
                                                        "valor": "R. das Flores 12", "x": 5, "y": 5})
        await user.should_see("Nova entidade · Endereço", retries=20)
        assert mensagens[-1]["patch"] == {"remove": {"nodes": ["tmp_e"], "edges": []}}            # não criou incompleto
        assert sketch_repo.contar_entidades(sk) == 0
        await _clicar(user, [b for b in user.find(ui.button).elements if b.text == "Criar"])
        await user.should_see("Faltam: Cidade, UF", retries=20)
        await _clicar(user, [b for b in user.find(ui.button).elements if b.text == "Criar só com o essencial"])
        await _esperar()
        assert "END_RUA DAS FLORES, 12" in sketch_repo.carregar_overlay(sk)["nodes"]
    finally:
        ctx.st.nos_enriquecidos.pop(sk, None)
        _limpar_rastro(sk, inicio)
        _limpar_posicoes(sk)


async def test_colar_abre_previa_e_exige_escolha_na_ambigua(user: User, mensagens) -> None:
    await _abrir_primeira_mesa(user)
    ctx = _ctx_da_sessao(user)
    sk, inicio = ctx.st.sketch_ativo_id, sketch_repo.agora()
    try:
        _enviar_do_iframe(user, _chave_do_grafo(user), {"tipo": "paste_request", "x": 0, "y": 0,
                                                        "linhas": ["zzz-9z98", "(11) 3333-4444", "11987654374"]})
        await user.should_see("Colar 3 linha(s) no sketch", retries=20)
        await user.should_see("1 linha(s) marcada(s) sem tipo escolhido.")
        btn = next(b for b in user.find(ui.button).elements if b.text.startswith("Adicionar"))
        assert not btn.enabled                                                  # ambígua sem escolha: bloqueia
        sel_ambigua = [s for s in user.find(ui.select).elements if s.value is None][0]
        sel_ambigua.value = "telefone"
        await _esperar()
        assert btn.enabled and btn.text == "Adicionar 3"
        await _clicar(user, [btn])
        await _esperar()
        ov = sketch_repo.carregar_overlay(sk)["nodes"]
        assert {"PLACA_ZZZ9Z98", "TEL_1133334444", "TEL_11987654374"} <= set(ov)
        assert len(mensagens[-1]["patch"]["add"]["nodes"]) == 3
        ev = sketch_repo.listar_eventos(sk)[0]
        assert ev["acao"] == "criar_entidades"                                  # um evento para o lote
    finally:
        ctx.st.nos_enriquecidos.pop(sk, None)
        _limpar_rastro(sk, inicio)
        _limpar_posicoes(sk)
