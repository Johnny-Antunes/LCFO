"""
Fusão de entidades (lcfo_dominio/fusao.py), em banco temporário: vínculos paralelos,
autolaço, desfazer idêntico, oficiais, aliases de posição e sugestões de duplicatas.
"""

from __future__ import annotations

import pytest

import database
from lcfo_dominio import fusao
from lcfo_dominio import sketch_repo as repo

P, A1, A2 = "PLACA_ABC1D23", "PLACA_ABC1D24", "PLACA_ABD1C23"
C, D = "CPF_52998224725", "CPF_11144477735"


@pytest.fixture
def sk(banco_temporario):
    s = database.criar_sketch("CASO-F", "Fusão")
    repo.criar_entidade(s, "placa", "ABC1D23")
    repo.criar_entidade(s, "placa", "ABC1D24", campos={"modelo": "GOL"})
    repo.criar_entidade(s, "placa", "ABD1C23")
    repo.criar_entidade(s, "cpf", "52998224725")
    repo.criar_entidade(s, "cpf", "11144477735")
    repo.criar_vinculo(s, P, C, rotulo="proprietário", data_ref="2026-05-01", observacao="DETRAN")
    repo.criar_vinculo(s, A1, C, rotulo="proprietário", data_ref="2026-03-01", observacao="cliente")   # igual ao de P
    repo.criar_vinculo(s, A1, C, rotulo="condutor")                                                    # rótulo diferente
    repo.criar_vinculo(s, A2, D, rotulo="proprietário")
    repo.criar_vinculo(s, A1, A2, rotulo="mesmo endereço", direcao="nenhuma")                          # vira autolaço
    return s


def _ativos(s):
    ov = repo.carregar_overlay(s)
    return ov["nodes"], ov["edges"]


def test_fundir_tres_mantem_rotulos_e_une_so_os_iguais(sk):
    assert fusao.previa(sk, P, [A1, A2]) == {"redirecionados": 3, "unidos": 1, "descartados": 1}
    r = fusao.fundir(sk, P, [A1, A2])
    nos, arestas = _ativos(sk)
    assert A1 not in nos and A2 not in nos and P in nos
    vis = sorted((e["from"], e["to"], e["rotulo"]) for e in arestas.values())
    assert vis == sorted([(P, C, "proprietário"), (P, C, "condutor"), (P, D, "proprietário")])
    unido = next(e for e in arestas.values() if e["rotulo"] == "proprietário" and e["to"] == C)
    assert unido["data_ref"] == "2026-03-01" and unido["observacao"] == "DETRAN | cliente"
    con = database.get_db_connection()
    n = con.execute("SELECT n_ocorrencias FROM sketch_vinculos WHERE id = ?", (unido["id"],)).fetchone()[0]
    con.close()
    assert n == 2
    assert len(r["descartados"]) == 1
    assert nos[P].get("nome_titular", "") == "" and r["campos"]["modelo"] == "GOL"          # vazio da prioritária preenchido
    assert fusao.resolver_id(sk, A1) == P
    lix = repo.listar_lixeira(sk)
    assert fusao.eh_lote_de_fusao(lix[0]["motivo"]) and lix[0]["n_nos"] == 2


def test_desfazer_devolve_o_grafo_identico(sk):
    antes = _ativos(sk)
    r = fusao.fundir(sk, P, [A1, A2], campos_escolhidos={"modelo": "UNO"})
    fusao.desfazer_fusao(sk, r["lote"])
    depois = _ativos(sk)
    assert depois == antes                                                                   # nós e arestas idênticos
    assert fusao.resolver_id(sk, A1) == A1
    assert [e["acao"] for e in repo.listar_eventos(sk)][:2] == ["desfazer_fusao", "fusao"]
    assert repo.listar_lixeira(sk) == []                                                     # o lote desfeito não polui a lixeira


def test_oficiais_nao_fundem_e_nao_sao_absorvidas(sk):
    with pytest.raises(fusao.ErroFusao) as e:
        fusao.fundir(sk, "PLACA_OFC1A11", ["PLACA_OFC1A12"], oficiais={"PLACA_OFC1A11", "PLACA_OFC1A12"})
    assert e.value.sugestao == "mesma_entidade"
    vid = fusao.vincular_mesma_entidade(sk, "PLACA_OFC1A11", "PLACA_OFC1A12")
    e_ = repo.carregar_vinculo(sk, vid)
    assert e_["rotulo"] == "MESMA_ENTIDADE" and e_["situacao"] == "hipotese"
    with pytest.raises(fusao.ErroFusao):
        fusao.fundir(sk, P, ["PLACA_OFC1A11"], oficiais={"PLACA_OFC1A11"})
    with pytest.raises(fusao.ErroFusao):
        fusao.fundir(sk, P, [C])                                                             # tipos diferentes


def test_prioritaria_oficial_recebe_anotacao_sem_mudar_o_dado(sk):
    oficial = "PLACA_OFC1A11"
    r = fusao.fundir(sk, oficial, [A1], oficiais={oficial}, campos_oficiais={oficial: {}})
    ov = repo.carregar_overlay(sk)
    assert oficial not in ov["nodes"] and oficial in ov["anotacoes"]                         # o nó segue vindo do cluster
    assert any(e["from"] == oficial and e["to"] == C for e in ov["edges"].values())
    fusao.desfazer_fusao(sk, r["lote"])
    assert oficial not in repo.carregar_overlay(sk)["anotacoes"]


def test_posicao_da_absorvida_resolve_para_a_prioritaria(sk):
    repo.salvar_posicoes(sk, "organico", {A1: {"x": 77, "y": 88}})
    fusao.fundir(sk, P, [A1])
    no = repo.carregar_overlay(sk)["nodes"][P]
    assert (no["x"], no["y"]) == (77, 88)


def test_sugestoes_de_duplicatas_nunca_fundem_sozinhas(sk):
    ids = [P, A1, A2, "TEL_11987654321", "TEL_11987654312", "TEL_21999998888"]
    sug = fusao.sugerir_duplicatas(sk, ids)
    pares = {(s["a"], s["b"]): s["motivo"] for s in sug}
    assert pares[(P, A1)] == "um caractere trocado"
    assert pares[("TEL_11987654312", "TEL_11987654321")] == "dois caracteres transpostos"
    assert (P, A2) not in pares                                                              # duas trocas: não sugere
    fusao.descartar_sugestao(sk, P, A1)
    assert (P, A1) not in {(s["a"], s["b"]) for s in fusao.sugerir_duplicatas(sk, ids, descartados=fusao.pares_descartados(sk))}
    assert repo.contar_entidades(sk) == 5                                                    # nada foi fundido


def test_desfazer_fora_de_ordem_e_bloqueado(sk):
    """B em A, depois A em C: desfazer a primeira antes da segunda deixaria duplicatas."""
    c3 = repo.criar_entidade(sk, "placa", "ABC1D33")
    f1 = fusao.fundir(sk, P, [A1])
    f2 = fusao.fundir(sk, c3, [P])
    with pytest.raises(fusao.ErroFusao, match="mais recente primeiro") as e:
        fusao.desfazer_fusao(sk, f1["lote"])
    assert e.value.sugestao == "ordem"
    antes = repo.carregar_overlay(sk)
    fusao.desfazer_fusao(sk, f2["lote"])                     # a mais recente primeiro
    fusao.desfazer_fusao(sk, f1["lote"])                     # agora a primeira pode
    nos = repo.carregar_overlay(sk)["nodes"]
    assert {P, A1, c3} <= set(nos) and antes != repo.carregar_overlay(sk)


def test_nota_depois_da_fusao_nao_impede_desfazer(sk):
    f = fusao.fundir(sk, P, [A1])
    repo.anotar(sk, P, nota="conferido")
    repo.salvar_posicoes(sk, "organico", {P: {"x": 1, "y": 2}})
    fusao.desfazer_fusao(sk, f["lote"])
    assert A1 in repo.carregar_overlay(sk)["nodes"]
