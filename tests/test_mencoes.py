"""
Menções clicáveis nos pareceres (lcfo_dominio/mencoes.py + lcfo_ui/mencoes_ui.py).
"""

from __future__ import annotations

import asyncio
import json
import sqlite3
import time

import pytest
from nicegui import events, ui
from nicegui.testing import User

import database
from lcfo_dominio import mencoes, sketch_repo
from lcfo_ui.dados import DADOS
from lcfo_ui.grafo import GrafoBidirecionalNiceGUI


# ------------------------------------------------------------------ domínio
def test_texto_antigo_vira_mencao_sem_reescrever():
    html = mencoes.preparar_para_exibir("<p>titular @CPF_52998224725 ligou do @TEL_11987654321</p>")
    assert 'data-ref="CPF_52998224725"' in html and '@529.982.247-25' in html
    assert 'data-ref="TEL_11987654321"' in html and 'class="lcfo-mencao"' in html
    assert mencoes.extrair(html) == [("CPF_52998224725", "cpf"), ("TEL_11987654321", "telefone")]
    assert mencoes.preparar_para_exibir(html).count("lcfo-mencao") == 2                # idempotente


def test_sanitizacao_so_deixa_os_atributos_da_mencao():
    sujo = '<span class="lcfo-mencao" data-ref="PLACA_ABC1D23" onclick="roubar()" style="x">@abc</span>'
    limpo = mencoes.limpar_html(sujo)
    assert "onclick" not in limpo and "style" not in limpo and 'data-ref="PLACA_ABC1D23"' in limpo
    assert "<script" not in mencoes.limpar_html('<span class="lcfo-mencao" data-ref="X"><script>x</script>@y</span>')


def test_busca_agrupa_e_limita_por_grupo():
    ents = [(f"CPF_{i:011d}", f"FULANO {i} 3548") for i in range(20)]
    r = mencoes.buscar("3548", ents, [("SKT-1", "Sketch 3548")])
    assert len(r["Entidades"]) == 8 and len(r["Municípios"]) <= 8 and r["Sketches"][0]["ref"] == "SKT_SKT-1"
    assert any(m["ref"] == "MUN_3548708" for m in mencoes.buscar("Sao Bernardo", [], [])["Municípios"])   # nome sem acento
    assert mencoes.buscar("", ents) == {"Entidades": [], "Municípios": [], "Sketches": []}


def test_retrolinks_e_fusao(banco_temporario):
    pid = database.registrar_parecer("CASO-M", "t", "a", "Em Investigação", "<p>@PLACA_ABC1D24 visto</p>")
    assert mencoes.reconstruir_retrolinks(pid, "<p>@PLACA_ABC1D24 visto</p>") == 1
    assert [p["id"] for p in mencoes.citado_em("PLACA_ABC1D24")] == [pid]
    con = sqlite3.connect(database.DB_PATH)
    con.execute("INSERT INTO sketch_aliases VALUES ('SKT-X', 'PLACA_ABC1D24', 'PLACA_ABC1D23')")   # absorvida numa fusão
    con.commit(); con.close()
    assert mencoes.resolver("PLACA_ABC1D24") == "PLACA_ABC1D23"                          # a menção segue o alias
    assert [p["id"] for p in mencoes.citado_em("PLACA_ABC1D23")] == [pid]                # retrolink chega à prioritária


# ------------------------------------------------------------------ interface
def _enviar_mencao(user: User, dados: dict) -> None:
    ponte = next(e for e in user.find(ui.element).elements if e.props.get("id") == "lcfo-mencoes-bridge")
    for l in ponte._event_listeners.values():
        with user.client:
            events.handle_event(l.handler, events.GenericEventArguments(sender=ponte, client=user.client,
                                                                        args={"detail": json.dumps(dados)}))


async def _esperar_ate(condicao, limite: float = 10.0) -> bool:
    """Espera a condição valer (checando a cada 50 ms), até o limite em segundos."""
    fim = time.monotonic() + limite
    while time.monotonic() < fim:
        if condicao():
            return True
        await asyncio.sleep(0.05)
    return bool(condicao())


@pytest.mark.skipif(not DADOS.cluster_info, reason="banco sem dados ingeridos")
async def test_clique_em_mencao_foca_o_no_ou_abre_o_municipio(user: User, monkeypatch) -> None:
    from tests.test_fumaca import _abrir_primeira_mesa
    from tests.test_sketch_interacao import _ctx_da_sessao
    enviadas = []
    monkeypatch.setattr(GrafoBidirecionalNiceGUI, "enviar_mensagem", lambda self, m: enviadas.append(m))
    await _abrir_primeira_mesa(user)
    ctx = _ctx_da_sessao(user)
    no = DADOS.cluster_info[0]["nodes"][0]
    _enviar_mencao(user, {"acao": "abrir", "ref": no})
    assert await _esperar_ate(lambda: enviadas and enviadas[-1] == {"type": "lcfo:focar", "id": no}
                              and ctx.st.entidade_foco == no), enviadas[-1:]                   # foco leve, sem payload
    _enviar_mencao(user, {"acao": "abrir", "ref": "PLACA_QQQ0Q00"})
    await user.should_see("Fora do acervo do dossiê", retries=20)
    _enviar_mencao(user, {"acao": "abrir", "ref": "MUN_3548708"})
    assert await _esperar_ate(lambda: ctx.st.tela_ativa == "Centro de Comando" and ctx.st.radar_mun == "3548708"
                              and ctx.st.radar_uf == "SP"), (ctx.st.tela_ativa, ctx.st.radar_mun, ctx.st.radar_uf)
