"""
Tipos customizados (lcfo_dominio/tipos_custom.py), em banco temporário: criar sem mexer em
código, colisões recusadas, identidade travada quando em uso, desativar e excluir.
"""

from __future__ import annotations

import pytest

import database
from lcfo_dominio import sketch_repo, tipos, tipos_custom

OFICINA = {"chave": "oficina", "prefixo": "OFC", "rotulo": "Oficina", "cor_fundo": "#7A5A3C", "cor_borda": "#A87F5A",
           "icone": "predio", "normalizacao": "digitos", "regex_validacao": r"\d{14}", "regex_deteccao": r"OF[- ]?\d{14}",
           "confianca": 80, "relacoes": "conserta, indica",
           "campos": [{"nome": "cnpj", "rotulo": "CNPJ", "obrigatorio": True, "primario": True},
                      {"nome": "razao", "rotulo": "Razão social", "obrigatorio": True}]}


@pytest.fixture
def limpo(banco_temporario):
    yield banco_temporario
    for k in [k for k in list(tipos.REGISTRO) if k not in tipos_custom.FABRICA]:     # não vaza para outros testes
        t = tipos.REGISTRO.pop(k)
        tipos._POR_PREFIXO.pop(t.prefixo, None)


def test_tipo_novo_entra_no_registro_sem_codigo(limpo):
    tipos_custom.salvar(OFICINA, "analista")
    t = tipos.obter("oficina")
    assert t and tipos.tipo_do_id("OFC_12345678000199").chave == "oficina"
    assert tipos.payload_tipos({"oficina"})[0]["rotulo"] == "Oficina"
    assert [c.tipo for c in tipos.detectar("OF-12345678000199")] == ["oficina"]                    # quick-add reconhece
    assert "conserta" in tipos.REGISTRO["oficina"].relacoes
    sk = database.criar_sketch("CASO-T", "T")
    nid = sketch_repo.criar_entidade(sk, "oficina", "12.345.678/0001-99")
    assert nid == "OFC_12345678000199"
    with pytest.raises(ValueError):
        sketch_repo.criar_entidade(sk, "oficina", "123")                                         # validação do tipo
    assert {c.nome for c in t.campos if c.obrigatorio and not c.primario} == {"razao"}             # formulário pede a razão social


def test_colisoes_e_definicao_invalida(limpo):
    for ruim, trecho in ((dict(OFICINA, chave="cpf"), "fábrica"), (dict(OFICINA, prefixo="TEL"), "fábrica"),
                         (dict(OFICINA, chave="Oficina!"), "chave"), (dict(OFICINA, cor_fundo="vermelho"), "cor"),
                         (dict(OFICINA, regex_deteccao="(["), "expressão")):
        with pytest.raises(ValueError, match=trecho):
            tipos_custom.salvar(ruim)
    tipos_custom.salvar(OFICINA)
    with pytest.raises(ValueError, match="prefixo"):
        tipos_custom.salvar(dict(OFICINA, chave="outra", prefixo="OFC"))


def test_em_uso_trava_identidade_e_exclusao(limpo):
    tipos_custom.salvar(OFICINA)
    sk = database.criar_sketch("CASO-T", "T")
    sketch_repo.criar_entidade(sk, "oficina", "12345678000199")
    with pytest.raises(ValueError, match="não pode mudar"):
        tipos_custom.salvar(dict(OFICINA, prefixo="OFI"))
    tipos_custom.salvar(dict(OFICINA, rotulo="Oficina mecânica", cor_fundo="#112233"))           # aparência pode mudar
    assert tipos.obter("oficina").rotulo == "Oficina mecânica"
    with pytest.raises(ValueError, match="desative"):
        tipos_custom.excluir("oficina")
    tipos_custom.definir_ativo("oficina", False)
    assert tipos.obter("oficina") is None and tipos.tipo_do_id("OFC_1") is None
    tipos_custom.definir_ativo("oficina", True)
    assert tipos.obter("oficina").rotulo == "Oficina mecânica"


def test_excluir_sem_uso(limpo):
    tipos_custom.salvar(OFICINA)
    tipos_custom.excluir("oficina")
    assert tipos.obter("oficina") is None and tipos_custom.listar() == []


async def test_tela_de_configuracoes_abre_o_editor(user) -> None:
    from nicegui import ui
    from tests.test_fumaca import _botoes_com_icone, _clicar
    await user.open("/")
    await _clicar(user, _botoes_com_icone(user, "settings"))
    await user.should_see("Tipos de fábrica", retries=50)
    await user.should_see("Titular (CPF/CNPJ)")
    await _clicar(user, [b for b in user.find(ui.button).elements if b.text == "Novo tipo"])
    await user.should_see("Novo tipo de entidade", retries=20)
