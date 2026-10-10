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
    await user.should_see("Notas (Ctrl+L)")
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
    ("dashboard", "Centro de Comando · Radar Territorial"),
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
    await user.should_see("Notas (Ctrl+L)")


async def test_atalhos_de_painel_lateral(user: User) -> None:
    await _abrir_primeira_mesa(user)
    await _clicar(user, _botoes_com_icone(user, "menu_open"))   # esconde a sidebar
    await _clicar(user, _botoes_com_icone(user, "menu_open"))   # mostra de novo
    await user.should_see("Notas (Ctrl+L)")


async def test_simular_correcao_de_datas_pela_tela(user: User, monkeypatch: pytest.MonkeyPatch) -> None:
    """Fluxo da tela (simular -> relatório -> liberar Aplicar). A lógica da correção em si é testada
    em test_correcao_datas.py com banco temporário; aqui uma simulação rápida evita depender do
    volume de planilhas que houver nas pastas locais."""
    from lcfo_ui import dialogos
    rel = {"aplicado": False, "backup": None,
           "assistencias": {"corrigir": 3, "ja_corretas": 10, "sem_correspondencia": 0, "ambiguas": 0, "arquivos_ausentes": []},
           "criacoes_diarias": {"corrigir": 0, "ja_corretas": 5, "sem_correspondencia": 0, "ambiguas": 1, "arquivos_ausentes": ["X.csv"]},
           "promovidas_e_anexadas": {"corrigir": 1, "ja_corretas": 0, "sem_correspondencia": 0, "ambiguas": 0}}
    monkeypatch.setattr(dialogos, "corrigir_datas_pela_origem", lambda *a, **k: rel)
    await user.open("/")
    await _clicar(user, _botoes_com_icone(user, "storage"))
    await _clicar(user, list(user.find("Manutenção & Integridade").elements))
    await _clicar(user, list(user.find("1. Simular").elements))
    await user.should_see("Promovidas/anexadas a casos", retries=300)
    aplicar = next(iter(user.find("2. Aplicar correção").elements))
    assert aplicar.enabled


def _ativos_do_rail(user: User):
    icones = {"folder_open", "hub", "warning", "dashboard"}
    return {b.props.get("icon") for b in user.find(ui.button).elements
            if b.props.get("icon") in icones and "text-[#FF7300]" in b.classes and "w-9" in b.classes}


@pytest.mark.parametrize("icone", ["hub", "warning", "dashboard", "folder_open"])
async def test_rail_destaca_a_tela_clicada(user: User, icone: str) -> None:
    await user.open("/")
    assert _ativos_do_rail(user) == {"folder_open"}
    await _clicar(user, [b for b in _botoes_com_icone(user, icone) if "w-9" in b.classes])
    assert _ativos_do_rail(user) == {icone}


async def test_entities_nome_busca_e_selecao(user: User) -> None:
    """Regressão: marcar/focar uma entidade quebrava (o laço sobrescrevia ctx). Busca por nome e por CPF formatado."""
    from lcfo_ui.dados import DADOS
    await _abrir_primeira_mesa(user)
    cluster = DADOS.cluster_info[0]
    cpf_no = next(n for n in cluster["nodes"] if n.startswith("CPF_") and DADOS.G.nodes[n].get("nome_titular") not in ("", "N/D"))
    nome = DADOS.G.nodes[cpf_no]["nome_titular"]
    await user.should_see("entidades", retries=50)
    # Os primeiros da lista são titulares com nome, com o CPF formatado embaixo (não só os dígitos).
    import re as _re
    assert any(_re.fullmatch(r"\d{3}\.\d{3}\.\d{3}-\d{2}", getattr(e, "text", "") or "") for e in user.find(ui.label).elements)

    campo = next(e for e in user.find(ui.input).elements if (e.props.get("placeholder") or "").startswith("Nome, CPF"))
    campo.value = nome.split()[0].lower()                                   # parte do nome, minúsculas
    await asyncio.sleep(0.1)
    await user.should_see(nome)
    campo.value = DADOS.G.nodes[cpf_no]["valor"]                            # CPF com pontos e traço
    await asyncio.sleep(0.1)
    await user.should_see(nome)
    await user.should_see("1 de ")

    caixas = sorted(user.find(ui.checkbox).elements, key=lambda c: c.id)   # ordem de criação: [0] = selecionar todos
    await _clicar(user, caixas[-1:])                                        # marca a entidade listada
    await user.should_see("1 selecionado(s)", retries=20)
    await _clicar(user, list(user.find("Limpar Seleção").elements))
    await user.should_not_see("1 selecionado(s)", retries=20)
