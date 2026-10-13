"""
Tipos customizados por interface (lcfo_dominio/tipos_custom.py), em banco temporário — os
critérios de aceite do item 13: Oficina publicada aparece sem mudar código; arquivar impede novas
criações e mantém as existentes; prefixo em uso travado e duplicado recusado; exportar e
reimportar gera um tipo idêntico.
"""

from __future__ import annotations

import json

import pytest

import database
from lcfo_dominio import sketch_repo, tipos, tipos_custom

OFICINA = {"chave": "oficina", "prefixo": "OFC", "rotulo": "Oficina", "cor": "ambar", "forma": "hexagono", "icone": "predio",
           "modelo_rotulo": "{razao_social} ({cidade})", "relacoes": "conserta, indica", "regex_deteccao": r"OF[- ]?\d{14}",
           "campos": [{"nome": "cnpj", "rotulo": "CNPJ", "tipo": "texto", "obrigatorio": True, "primario": True, "mascara": "00.000.000/0000-00"},
                      {"nome": "razao_social", "rotulo": "Razão social", "tipo": "texto", "obrigatorio": True},
                      {"nome": "cidade", "rotulo": "Cidade", "tipo": "texto"}]}


@pytest.fixture
def limpo(banco_temporario):
    yield banco_temporario
    for k in [k for k in list(tipos.REGISTRO) if k not in tipos_custom.FABRICA]:     # não vaza para outros testes
        t = tipos.REGISTRO.pop(k)
        tipos._POR_PREFIXO.pop(t.prefixo, None)


def test_rascunho_fica_fora_e_publicado_entra_sem_codigo(limpo):
    t = tipos_custom.salvar(OFICINA, "analista")
    assert t["estado"] == "rascunho" and t["versao"] == 1 and len(t["checksum"]) == 64
    assert tipos.obter("oficina") is None                                              # rascunho: invisível no quick-add
    tipos_custom.definir_estado("oficina", "publicado")
    o = tipos.obter("oficina")
    assert o and o.aceita_novas and o.contorno == "hexagono"
    assert tipos.payload_tipos({"oficina"})[0]["rotulo"] == "Oficina"                  # legenda e filtros
    sk = database.criar_sketch("CASO-T", "T")
    nid = sketch_repo.criar_entidade(sk, "oficina", "12.345.678/0001-99", campos={"razao_social": "AUTO CENTER X", "cidade": "Santos"})
    assert nid == "OFC_12345678000199"                                                 # máscara: com ou sem pontuação, mesma identidade
    no = sketch_repo.carregar_overlay(sk)["nodes"][nid]
    assert no["label"] == "AUTO CENTER X (Santos)" and no["valor"] == "12.345.678/0001-99"   # modelo de rótulo
    con = database.get_db_connection()
    assert con.execute("SELECT versao_tipo FROM sketch_entidades WHERE node_id = ?", (nid,)).fetchone()[0] == 1
    con.close()
    with pytest.raises(ValueError):
        sketch_repo.criar_entidade(sk, "oficina", "123")                               # fora da máscara


def test_deteccao_customizada_nunca_vence_a_nativa(limpo):
    tipos_custom.salvar(dict(OFICINA, regex_deteccao=r"\d{11}"))                      # colide de propósito com CPF/celular
    tipos_custom.definir_estado("oficina", "publicado")
    c = tipos.detectar("52998224725")
    assert c[0].tipo == "cpf" and all(x.confianca == 50 for x in c if x.tipo == "oficina")


def test_arquivar_impede_novas_e_mantem_as_existentes(limpo):
    tipos_custom.salvar(OFICINA); tipos_custom.definir_estado("oficina", "publicado")
    sk = database.criar_sketch("CASO-T", "T")
    nid = sketch_repo.criar_entidade(sk, "oficina", "12345678000199")
    tipos_custom.definir_estado("oficina", "arquivado")
    assert tipos.tipo_do_id(nid).chave == "oficina"                                    # continua desenhada
    assert nid in sketch_repo.carregar_overlay(sk)["nodes"]
    with pytest.raises(ValueError, match="arquivado"):
        sketch_repo.criar_entidade(sk, "oficina", "98765432000155")
    assert not any(c.tipo == "oficina" for c in tipos.detectar("OF-98765432000155"))
    with pytest.raises(ValueError, match="rascunho"):
        tipos_custom.definir_estado("oficina", "rascunho")


def test_prefixo_em_uso_travado_e_duplicado_recusado(limpo):
    for ruim, trecho in ((dict(OFICINA, prefixo="CPF"), "nativo"), (dict(OFICINA, prefixo="ASS"), "nativo"),
                         (dict(OFICINA, chave="cpf"), "nativo"), (dict(OFICINA, prefixo="OFICINA"), "2 a 5"),
                         (dict(OFICINA, campos=[dict(OFICINA["campos"][0], primario=False)]), "primário"),
                         (dict(OFICINA, modelo_rotulo="{inexistente}"), "modelo")):
        with pytest.raises(ValueError, match=trecho):
            tipos_custom.salvar(ruim)
    tipos_custom.salvar(OFICINA)
    with pytest.raises(ValueError, match="prefixo OFC"):
        tipos_custom.salvar(dict(OFICINA, chave="outra"))
    tipos_custom.definir_estado("oficina", "publicado")
    sk = database.criar_sketch("CASO-T", "T")
    sketch_repo.criar_entidade(sk, "oficina", "12345678000199")
    with pytest.raises(ValueError, match="prefixo não pode mudar"):
        tipos_custom.salvar(dict(OFICINA, prefixo="OFI"))
    with pytest.raises(ValueError, match="primário não pode mudar"):
        tipos_custom.salvar(dict(OFICINA, campos=[dict(OFICINA["campos"][0], mascara="")] + OFICINA["campos"][1:]))


def test_remover_campo_arquiva_e_toda_mudanca_gera_versao(limpo):
    tipos_custom.salvar(OFICINA); tipos_custom.definir_estado("oficina", "publicado")
    v1 = tipos_custom.obter("oficina")
    t = tipos_custom.salvar(dict(OFICINA, campos=OFICINA["campos"][:2] + [{"nome": "telefone", "rotulo": "Telefone"}],
                                 modelo_rotulo="{razao_social}"))
    assert t["versao"] == 2 and t["checksum"] != v1["checksum"]
    cidade = next(c for c in t["definicao"]["campos"] if c["nome"] == "cidade")
    assert cidade["arquivado"] is True                                                 # o valor continua no JSON da entidade
    assert tipos_custom.salvar(t["definicao"])["versao"] == 2                          # sem mudança, sem versão nova
    assert tipos.obter("oficina").versao == 2


def test_exportar_e_reimportar_gera_tipo_identico(limpo):
    tipos_custom.salvar(OFICINA)
    original = tipos_custom.obter("oficina")
    pacote = tipos_custom.exportar("oficina")
    tipos_custom.excluir("oficina")
    novo = tipos_custom.importar(pacote, "outra instalação")
    assert novo["definicao"] == original["definicao"] and novo["checksum"] == original["checksum"]
    adulterado = json.loads(pacote)
    adulterado["definicao"]["prefixo"] = "XYZ"
    tipos_custom.excluir("oficina")
    with pytest.raises(ValueError, match="checksum"):
        tipos_custom.importar(json.dumps(adulterado))


def test_formato_dos_campos(limpo):
    tipos_custom.salvar(dict(OFICINA, campos=OFICINA["campos"] + [
        {"nome": "porte", "rotulo": "Porte", "tipo": "lista", "opcoes": ["pequeno", "grande"]},
        {"nome": "fundacao", "rotulo": "Fundação", "tipo": "data"}, {"nome": "funcionarios", "rotulo": "Funcionários", "tipo": "numero"}]))
    tipos_custom.definir_estado("oficina", "publicado")
    assert tipos.validar_campos("oficina", {"porte": "médio", "fundacao": "10/10/2020", "funcionarios": "dez"}) == [
        "Porte: escolha uma das opções", "Fundação: data no formato aaaa-mm-dd", "Funcionários: número inválido"]
    assert tipos.validar_campos("oficina", {"porte": "grande", "fundacao": "2020-10-10", "funcionarios": "12"}) == []


async def test_tela_de_configuracoes_abre_o_editor(user) -> None:
    from nicegui import ui
    from tests.test_fumaca import _botoes_com_icone, _clicar
    await user.open("/")
    await _clicar(user, _botoes_com_icone(user, "settings"))
    await user.should_see("Tipos nativos (somente leitura)", retries=50)
    await user.should_see("Titular (CPF/CNPJ)")
    await _clicar(user, [b for b in user.find(ui.button).elements if b.text == "Novo tipo"])
    await user.should_see("Novo tipo de entidade", retries=20)
