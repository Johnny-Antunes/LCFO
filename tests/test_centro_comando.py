"""
Centro de Comando (cockpit territorial): carregamento em segundo plano, ponte
com o iframe do mapa, ranking, funil com cruzamento de inteligência e autuação.
"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

import pytest
from nicegui import events, ui
from nicegui.testing import User

import anomalias_engine
import database
import territorio_engine as te
from tests.test_fumaca import _botoes_com_icone, _clicar


def _enviar_do_iframe(user: User, chave: str, valor: dict) -> None:
    """Simula uma mensagem do iframe do mapa chegando pela ponte global (lcfo-graph-bridge)."""
    ponte = next(e for e in user.find(ui.element).elements if e.props.get("id") == "lcfo-graph-bridge")
    ouvintes = [l for l in ponte._event_listeners.values() if l.type in ("graph-message", "graphMessage")]
    assert ouvintes, "a ponte não tem ouvinte de graph-message"
    for l in ouvintes:
        with user.client:
            events.handle_event(l.handler, events.GenericEventArguments(
                sender=ponte, client=user.client, args={"detail": json.dumps({"key": chave, "value": valor})}))


async def _esperar(user: User, n=5):
    for _ in range(n):
        await asyncio.sleep(0.02)


async def test_carrega_em_segundo_plano_com_o_banco_local(user: User) -> None:
    await user.open("/")
    await _clicar(user, _botoes_com_icone(user, "dashboard"))
    await user.should_see("Centro de Comando · Radar Territorial")     # aparece na hora
    await user.should_not_see("Calculando o radar territorial", retries=300)
    p = te.montar_dados_mapa_radar()["payload"]
    if p and len(p["meses"]) >= 2:
        await user.should_see("Municípios em destaque", retries=20)
    else:
        await user.should_see("É necessário ingerir arquivos em Criações Diárias", retries=20)


@pytest.fixture
def dados_sinteticos(banco_temporario):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
    import gerar_criacoes_teste as gerador
    gerador.gerar(banco_temporario / "csv", "2026-09", 13, 1500, 42, Path("nao_existe.db"))
    database.carregar_criacoes_diarias_para_sqlite(str(banco_temporario / "csv"))
    te._dados_mapa_radar_cached.cache_clear()
    dados = te.montar_dados_mapa_radar()
    # Um telefone da quadrilha de Santo André também está na Blacklist.
    sa = te.resolver_codigo_ibge("Santo André", "SP")
    info = dados["indice"][sa]
    funil = anomalias_engine.extrair_top_infratores_municipio(info["cidade_norm"], info["uf"], info["cidade_banco"], grafias=info["grafias"])
    tel = funil["top_tels"]["telefone"].iloc[0]
    conn = database.get_db_connection()
    conn.execute("INSERT INTO assistencias (arquivo, id_assistencia, data, cpf, telefone, placa, servico) "
                 "VALUES ('BL.csv', 'X1', '2026-01-10', '', ?, '', 'REBOQUE')", (tel,))
    conn.commit(); conn.close()
    return dados


async def test_fluxo_completo_do_cockpit(user: User, dados_sinteticos, monkeypatch: pytest.MonkeyPatch) -> None:
    from lcfo_ui.telas import centro_comando
    dados = dados_sinteticos
    monkeypatch.setattr(centro_comando, "montar_dados_mapa_radar", lambda: dados)
    meses = dados["payload"]["meses"]
    sa = te.resolver_codigo_ibge("Santo André", "SP")
    mossoro = te.resolver_codigo_ibge("Mossoró", "RN")

    await user.open("/")
    await _clicar(user, _botoes_com_icone(user, "dashboard"))
    await user.should_see("Municípios em destaque", retries=300)
    await user.should_see("set/2026")
    await user.should_see("Santo André")                                  # no ranking

    # Clique no mapa (mensagem do iframe): abre o município na coluna direita, com o funil.
    _enviar_do_iframe(user, "mapa_radar", {"tipo": "mapa_estado", "uf": "SP", "municipio": sa, "mes": len(meses) - 1})
    await _esperar(user)
    await user.should_see("Santo André / SP", retries=50)
    await user.should_see("Modalidades para o dossiê", retries=300)
    await user.should_see("Blacklist", retries=20)                        # cruzamento de inteligência
    await user.should_see("Bairros mais frequentes")
    await user.should_see("VILA ASSUNCAO")

    # Slider do mapa no penúltimo mês (agosto): Mossoró estava em alerta.
    _enviar_do_iframe(user, "mapa_radar", {"tipo": "mapa_estado", "uf": None, "municipio": None, "mes": meses.index("2026-08")})
    await _esperar(user)
    await user.should_see("ago/2026", retries=50)
    await user.should_see("Mossoró", retries=50)

    # Clique numa linha do ranking abre o município.
    linhas = [e for e in user.find(ui.element).elements if "lcfo-linha-ranking" in e.classes]
    assert linhas, "ranking vazio"
    await _clicar(user, linhas[:1])
    await user.should_see("Modalidades para o dossiê", retries=300)
    await user.should_see(f"IBGE {mossoro}", retries=20)

    # Autuar leva à mesa da descoberta.
    await _clicar(user, list(user.find("Autuar Conluio Regional").elements))
    await user.should_see("Promover a Novo Caso", retries=300)



async def test_paineis_de_vidro_recolhem_e_reabrem(user: User, dados_sinteticos, monkeypatch: pytest.MonkeyPatch) -> None:
    from lcfo_ui.telas import centro_comando
    monkeypatch.setattr(centro_comando, "montar_dados_mapa_radar", lambda: dados_sinteticos)
    await user.open("/")
    await _clicar(user, _botoes_com_icone(user, "dashboard"))
    await user.should_see("Municípios em destaque", retries=300)
    await user.should_see("Evolução mensal")
    await _clicar(user, _botoes_com_icone(user, "chevron_right"))        # recolhe o ranking (direita)
    await user.should_not_see("Municípios em destaque")
    await _clicar(user, _botoes_com_icone(user, "chevron_left")[:1])     # recolhe a evolução (esquerda)
    await user.should_not_see("Evolução mensal")
    await user.should_see("Radar Territorial")                            # cabeçalho continua
    for _ in range(2):                                                    # reabre os dois
        botoes = [b for b in user.find(ui.button).elements if b.props.get("icon") is None and "w-11" in b.classes]
        await _clicar(user, botoes[:1])
    await user.should_see("Municípios em destaque", retries=20)
    await user.should_see("Evolução mensal", retries=20)


async def test_autuacao_por_modalidade(user: User, dados_sinteticos, monkeypatch: pytest.MonkeyPatch) -> None:
    """Marcar só 'Auto / Guincho' leva para a mesa apenas as ocorrências de auto da praça."""
    from anomalias_engine import classificar_modalidade
    from lcfo_ui.telas import centro_comando
    from tests.test_sketch_interacao import _ctx_da_sessao
    monkeypatch.setattr(centro_comando, "montar_dados_mapa_radar", lambda: dados_sinteticos)
    sq = te.resolver_codigo_ibge("Santa Quitéria", "CE")            # cenário pet (+ base com auto)
    await user.open("/")
    await _clicar(user, _botoes_com_icone(user, "dashboard"))
    await user.should_see("Municípios em destaque", retries=300)
    _enviar_do_iframe(user, "mapa_radar", {"tipo": "mapa_estado", "uf": "CE", "municipio": sq, "mes": len(dados_sinteticos["payload"]["meses"]) - 1})
    await user.should_see("Modalidades para o dossiê", retries=300)
    await user.should_see("Assistência Pet")
    # Santa Quitéria: só Pet está em alerta (+ explosão de volume => Auto também); desmarca tudo menos Auto
    caixas = sorted([c for c in user.find(ui.checkbox).elements], key=lambda c: c.id)[-3:]   # auto, pet, residencial
    auto, pet, resid = caixas
    for c in (pet, resid):
        if c.value:
            await _clicar(user, [c])
    if not auto.value:
        await _clicar(user, [auto])
    await asyncio.sleep(0.1)
    await _clicar(user, [b for b in user.find(ui.button).elements if "Autuar Conluio Regional" in (b.text or "")])
    await user.should_see("Promover a Novo Caso", retries=300)
    df = _ctx_da_sessao(user).st.dados_descoberta["df"]
    assert len(df) > 0 and set(df["servico"].map(classificar_modalidade)) == {"auto"}
    assert "Auto / Guincho" in _ctx_da_sessao(user).st.dados_descoberta["resumo"]["alvo_buscado"]


async def test_pilula_de_filtro_repinta_o_mapa(user: User, dados_sinteticos, monkeypatch: pytest.MonkeyPatch) -> None:
    from lcfo_ui import mapa as mapa_mod
    from lcfo_ui.telas import centro_comando
    enviados = []
    monkeypatch.setattr(centro_comando, "montar_dados_mapa_radar", lambda: dados_sinteticos)
    monkeypatch.setattr(mapa_mod.MapaTerritorialNiceGUI, "enviar_estado",
                        lambda self, *a, **k: enviados.append(k.get("filtro")))
    await user.open("/")
    await _clicar(user, _botoes_com_icone(user, "dashboard"))
    await user.should_see("Municípios em destaque", retries=300)
    await _clicar(user, _botoes_com_icone(user, "map"))           # outro teste pode ter deixado na Tabela
    await _esperar(user)
    await _clicar(user, [b for b in user.find(ui.button).elements if b.text == "Pet"])
    await _esperar(user)
    assert enviados and enviados[-1] == 2                     # bit Pet vai para o mapa (cinza para o resto)
    await _clicar(user, [b for b in user.find(ui.button).elements if b.text == "Todos"])
    await _esperar(user)
    assert enviados[-1] == 0
