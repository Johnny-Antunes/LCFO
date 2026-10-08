"""
Teste de fumaça da interface: simula um usuário (sem navegador) percorrendo
todas as telas e painéis, contra o banco real (banco_fraudes.db).

Objetivo: garantir que nenhuma refatoração ou evolução quebre uma tela já
existente. Falha se qualquer tela lançar exceção (o plugin do NiceGUI
reprova o teste se houver log de ERROR).

Rodar:  python -m pytest -q
"""

from __future__ import annotations

import asyncio

import pytest
from nicegui import ui
from nicegui.testing import User
from nicegui.testing.user_interaction import UserInteraction

from lcfo_ui.config import ICONE_TOOLBAR
from lcfo_ui.dados import DADOS
from lcfo_ui.telas.paineis import PAINEIS

pytestmark = pytest.mark.skipif(not DADOS.cluster_info, reason="banco sem dados ingeridos")


async def _clicar(user: User, elementos) -> None:
    """Clica e devolve o controle ao event loop: no NiceGUI 3 o refresh() dos
    refreshables roda na próxima iteração do loop, não dentro do clique."""
    assert elementos, "nenhum elemento encontrado para clicar"
    UserInteraction(user, set(elementos), None).click()
    for _ in range(5):
        await asyncio.sleep(0.01)


def _botoes_com_icone(user: User, icone: str):
    return [b for b in user.find(ui.button).elements if b.props.get("icon") == icone]


def _elementos_clicaveis_com_classe(user: User, tipo, classe: str):
    """Elementos do tipo exato (sem subclasses — ex.: ui.label também é ui.element) com a classe e um handler de click."""
    return sorted(
        (e for e in user.find(tipo).elements
         if type(e) is tipo and classe in e.classes and "click" in [l.type for l in e._event_listeners.values()]),
        key=lambda e: e.id,
    )


async def _abrir_primeira_mesa(user: User) -> None:
    await user.open("/")
    await user.should_see("Investigations")
    # Primeiro card da fila -> overview do dossiê
    await _clicar(user, _elementos_clicaveis_com_classe(user, ui.card, "cursor-pointer")[:1])
    await user.should_see("Sketches (")
    # Primeiro sketch -> mesa
    await _clicar(user, _elementos_clicaveis_com_classe(user, ui.element, "cursor-pointer")[:1])
    await user.should_see("Toggle notes (Ctrl+L)")
    # 1ª abertura prepara os dados numa thread (spinner) e depois redesenha
    await user.should_not_see("Montando a mesa", retries=300)
    await user.should_see("FRAUD SCORE", retries=50)


async def test_dashboard(user: User) -> None:
    await user.open("/")
    await user.should_see("Investigations")
    await user.should_see("Fila de Investigação Priorizada")


@pytest.mark.parametrize("icone, texto", [
    ("hub", "Base Mestra de Entidades Monitoradas"),
    ("warning", "Watchlist de Municípios de Alto Risco"),
    ("dashboard", "Centro de Comando Proativo"),
    ("folder_open", "Investigations"),
])
async def test_telas_do_rail(user: User, icone: str, texto: str) -> None:
    await user.open("/")
    await _clicar(user, _botoes_com_icone(user, icone)[:1])
    await user.should_see(texto)


async def test_overview_e_todos_os_paineis_da_mesa(user: User, monkeypatch: pytest.MonkeyPatch) -> None:
    renderizados = []
    for nome, render in list(PAINEIS.items()):
        monkeypatch.setitem(PAINEIS, nome, lambda m, lado, _n=nome, _r=render: (renderizados.append(_n), _r(m, lado)))

    await _abrir_primeira_mesa(user)
    for painel, icone in ICONE_TOOLBAR.items():
        # só os botões da toolbar da mesa (o rail também tem ícone "hub")
        await _clicar(user, [b for b in _botoes_com_icone(user, icone) if "lcfo-dock-btn" in b.classes])
    assert set(renderizados) == set(PAINEIS), f"painéis não renderizados: {set(PAINEIS) - set(renderizados)}"
    # Cockpit (tela dividida) e painel de notas
    await _clicar(user, _botoes_com_icone(user, "vertical_split"))
    await user.should_see("Toggle notes (Ctrl+L)")


async def test_atalhos_de_painel_lateral(user: User) -> None:
    await _abrir_primeira_mesa(user)
    await _clicar(user, _botoes_com_icone(user, "menu_open"))   # esconde a sidebar
    await _clicar(user, _botoes_com_icone(user, "menu_open"))   # mostra de novo
    await user.should_see("Toggle notes (Ctrl+L)")


async def test_centro_comando_carrega_radar_em_segundo_plano(user: User) -> None:
    await user.open("/")
    await _clicar(user, _botoes_com_icone(user, "dashboard"))
    await user.should_see("Centro de Comando Proativo")          # cabeçalho aparece na hora
    await user.should_not_see("Calculando o radar territorial", retries=300)  # radar chega depois (thread)
    if _tem_anomalias():
        await user.should_see("Desdobramento Investigativo", retries=5)
    else:
        await user.should_see("É necessário ingerir arquivos em Criações Diárias", retries=5)


def _tem_anomalias() -> bool:
    from anomalias_engine import obter_radar_anomalias_macro
    return not obter_radar_anomalias_macro()[0].empty


async def test_centro_comando_funil_e_autuacao(user: User, monkeypatch: pytest.MonkeyPatch) -> None:
    """Fluxo completo com uma anomalia simulada: radar -> funil do município (assíncrono) -> autuar caso."""
    import pandas as pd
    import database
    from lcfo_ui.telas import centro_comando

    conn = database.get_db_connection()
    try:
        df_ocorr = pd.read_sql_query("SELECT * FROM assistencias LIMIT 40", conn)
    finally:
        conn.close()
    df_ano = pd.DataFrame([{
        "cidade": "CIDADE TESTE", "cidade_banco": "CIDADE TESTE", "uf": "SP", "mes_ref": "2026-07",
        "volume_atual": 40, "media_hist": 2.0, "desvio_macro": "+20.0x", "meses_ativos_hist": 5,
        "pet_atual": 9, "media_pet": 0.5, "res_atual": 0, "media_res": 0.0,
        "alertas": ["Explosão de Volume Macro"], "alertas_str": "Explosão de Volume Macro",
        "watchlist": "Não", "latitude": -23.5, "longitude": -46.6,
    }])
    kpis = {"total_anomalias": 1, "alertas_pet": 0, "alertas_res": 0, "alertas_watchlist": 0, "alertas_sem_hist": 0}
    top = lambda col: df_ocorr.groupby(col).size().reset_index(name="total").head(5)
    dados_inf = {
        "total_ocorrencias": len(df_ocorr), "df_completo": df_ocorr,
        "top_cpfs": df_ocorr.groupby(["cpf", "titular"]).size().reset_index(name="total").head(5),
        "top_tels": top("telefone"), "top_placas": top("placa"), "nos_sugeridos": [],
    }
    monkeypatch.setattr(centro_comando, "obter_radar_anomalias_macro", lambda: (df_ano, kpis, "2026-07"))
    monkeypatch.setattr(centro_comando, "extrair_top_infratores_municipio", lambda **k: dados_inf)

    await user.open("/")
    await _clicar(user, _botoes_com_icone(user, "dashboard"))
    await user.should_see("Desdobramento Investigativo da Anomalia Municipal", retries=100)
    await user.should_see("Top Titulares (CPF):", retries=100)
    await _clicar(user, list(user.find("Autuar Caso a partir Desta Anomalia Territorial").elements))
    await user.should_see("Promover a Novo Caso", retries=100)  # mesa da descoberta aberta


async def test_simular_correcao_de_datas_pela_tela(user: User) -> None:
    """Só a simulação (não grava nada): o relatório aparece e o botão de aplicar é liberado."""
    await user.open("/")
    await _clicar(user, _botoes_com_icone(user, "storage"))
    await _clicar(user, list(user.find("Manutenção & Integridade").elements))
    await _clicar(user, list(user.find("1. Simular").elements))
    await user.should_see("Promovidas/anexadas a casos", retries=300)
    aplicar = next(iter(user.find("2. Aplicar correção").elements))
    assert aplicar.enabled
