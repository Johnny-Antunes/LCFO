"""Busca global (Ctrl+J): fontes, ordem, teclado e ações."""

from __future__ import annotations

import asyncio

import pytest
from nicegui import ui
from nicegui.testing import User
from nicegui.testing.user_interaction import UserInteraction

from lcfo_ui.busca_global import COMANDOS, buscar_global
from lcfo_ui.dados import DADOS


def test_sem_termo_sugere_comandos():
    assert [r["titulo"] for r in buscar_global("")] == [c["titulo"] for c in COMANDOS]


def test_municipios_sem_acento_e_comeco_primeiro():
    res = [r for r in buscar_global("sao paulo") if r["grupo"] == "Municípios"]
    assert res[0]["acao"] == ("municipio", "3550308")
    santo = [r["titulo"] for r in buscar_global("santo") if r["grupo"] == "Municípios"]
    assert santo[0].startswith("Santo")                          # começo do nome antes de "Espírito Santo..."


def test_comandos_por_nome():
    assert buscar_global("base")[0]["acao"] == ("tela", "Base Mestra")


@pytest.mark.skipif(DADOS.G is None, reason="sem grafo")
def test_entidade_por_digitos():
    no = next(n for n in DADOS.G.nodes if n.startswith("TEL_"))
    trecho = no.split("_", 1)[1][-6:]
    res = [r for r in buscar_global(trecho) if r["grupo"] == "Entidades"]
    assert any(r["acao"] == ("entidade", no) for r in res) or len(res) == 6


async def _esperar():
    for _ in range(5):
        await asyncio.sleep(0.02)


def _disparar(user: User, elemento, evento: str):
    for l in elemento._event_listeners.values():
        if l.type == evento:
            from nicegui import events
            with user.client:
                events.handle_event(l.handler, events.GenericEventArguments(sender=elemento, client=user.client, args=None))


async def test_teclado_na_paleta(user: User) -> None:
    await user.open("/")
    UserInteraction(user, {next(iter(user.find("Buscar no LCFO... (Ctrl+J)").elements))}, None).click()
    await _esperar()
    campo = next(e for e in user.find(ui.input).elements if "Buscar casos" in (e.props.get("placeholder") or ""))
    campo.value = "watch"
    await _esperar()
    await user.should_see("Watchlist")
    tipos = {l.type for l in campo._event_listeners.values()}
    assert {"keydown.down.prevent", "keydown.up.prevent", "keydown.enter.prevent"} <= tipos, tipos
    campo.value = ""                                              # volta às sugestões (7 comandos)
    await _esperar()
    _disparar(user, campo, "keydown.down.prevent")                # 2º
    _disparar(user, campo, "keydown.down.prevent")                # 3º = Base Mestra
    _disparar(user, campo, "keydown.up.prevent")                  # 2º = Centro de Comando
    _disparar(user, campo, "keydown.up.prevent")                  # 1º
    _disparar(user, campo, "keydown.up.prevent")                  # volta ao último
    _disparar(user, campo, "keydown.down.prevent")                # 1º
    _disparar(user, campo, "keydown.down.prevent")                # 2º
    _disparar(user, campo, "keydown.down.prevent")                # 3º = Base Mestra
    await _esperar()
    _disparar(user, campo, "keydown.enter.prevent")
    await user.should_see("Base Mestra de Entidades Monitoradas", retries=50)
