"""
Pivôs, execuções, proveniência, cache e receitas (lcfo_dominio/pivos.py), em banco
temporário com assistências plantadas.
"""

from __future__ import annotations

import sqlite3

import pytest

import database
from lcfo_dominio import pivos
from lcfo_dominio import sketch_repo as repo

A, B = "52998224725", "11144477735"          # CPFs
T, P, P2 = "11987654321", "ABC1D23", "XYZ9Z88"
H = "11900001111"                            # telefone "hub"
MUNICIPIOS = [("SAO PAULO", "SP"), ("CAMPINAS", "SP"), ("SANTOS", "SP"), ("SOROCABA", "SP"), ("OSASCO", "SP"),
              ("GUARULHOS", "SP"), ("JUNDIAI", "SP"), ("PIRACICABA", "SP"), ("BAURU", "SP"), ("FRANCA", "SP"),
              ("MARILIA", "SP"), ("LIMEIRA", "SP"), ("TAUBATE", "SP"), ("BARUERI", "SP"), ("CARAPICUIBA", "SP"),
              ("DIADEMA", "SP"), ("MAUA", "SP")]


def _inserir(linhas):
    con = sqlite3.connect(database.DB_PATH)
    con.executemany("""INSERT INTO assistencias (arquivo, id_assistencia, data, titular, cpf, telefone, placa, servico, cidade, uf,
                       empresa_cliente) VALUES ('t',?,?,?,?,?,?,?,?,?,?)""", linhas)
    con.commit(); con.close()


@pytest.fixture
def base(banco_temporario):
    pivos.limpar_cache()
    _inserir([
        ("AS1", "2026-09-01", "FULANO A", A, T, P, "REBOQUE", "SAO PAULO", "SP", "SEG X"),
        ("AS2", "2026-09-01", "FULANO A", A, T, "", "CHAVEIRO", "MANAUS", "AM", "SEG X"),     # mesmo dia, ~2.700 km
        ("AS3", "2026-09-05", "BELTRANO B", B, T, P2, "REBOQUE", "SANTOS", "SP", "SEG Y"),
    ] + [(f"H{i}", "2026-08-01", "X", f"{10000000000 + i:011d}", H, "", "PANE", c, u, "S") for i, (c, u) in enumerate(MUNICIPIOS)]
      + [("H99", "2026-08-02", "BELTRANO B", B, H, "", "PANE", "SAO PAULO", "SP", "S")])
    sk = database.criar_sketch("CASO-P", "Pivôs")
    yield sk
    pivos.limpar_cache()


def _ent(nid, tipo):
    return {"node_id": nid, "tipo": tipo, "campos": {}}


def test_vinculos_diretos_respeita_profundidade_e_tipos(base):
    r1, _ = pivos.calcular("vinculos_diretos", [_ent(f"CPF_{A}", "cpf")], {"profundidade": 1})
    assert {n["id"] for n in r1["nos"]} == {f"TEL_{T}", f"PLACA_{P}"}
    r2, _ = pivos.calcular("vinculos_diretos", [_ent(f"CPF_{A}", "cpf")], {"profundidade": 2})
    assert {f"CPF_{B}", f"PLACA_{P2}"} <= {n["id"] for n in r2["nos"]}
    so_tel, _ = pivos.calcular("vinculos_diretos", [_ent(f"CPF_{A}", "cpf")], {"tipos_saida": ["telefone"]})
    assert {n["id"] for n in so_tel["nos"]} == {f"TEL_{T}"}
    assert pivos.normalizar_parametros(pivos.CATALOGO["vinculos_diretos"], {"profundidade": 9})["profundidade"] == 3


def test_execucao_grava_proveniencia_e_reexecutar_nao_duplica(base):
    r = pivos.executar(base, "vinculos_diretos", [_ent(f"CPF_{A}", "cpf")])
    assert r["estado"] == "concluida" and len(r["nos_novos"]) == 2 and not r["cache_hit"]
    no = repo.carregar_overlay(base)["nodes"][f"TEL_{T}"]
    assert no["id_execucao"] == r["id"] and no["origem"] == "pivo"
    ex = pivos.obter_execucao(r["id"])
    assert ex["estado"] == "concluida" and ex["n_nos_novos"] == 2 and ex["versao_base"].startswith("assistencias:") and ex["ms"] >= 0
    r2 = pivos.executar(base, "vinculos_diretos", [_ent(f"CPF_{A}", "cpf")])
    assert r2["nos_novos"] == [] and r2["cache_hit"] is True
    assert pivos.obter_execucao(r2["id"])["n_existentes"] == 2


def test_desfazer_execucao_remove_so_o_lote_dela(base):
    manual = repo.criar_entidade(base, "placa", "QQQ1Q11")
    r1 = pivos.executar(base, "vinculos_diretos", [_ent(f"CPF_{A}", "cpf")], {"tipos_saida": ["telefone"]})
    r2 = pivos.executar(base, "acionamentos", [_ent(f"CPF_{B}", "cpf")])
    d = pivos.desfazer_execucao(base, r1["id"])
    nos = repo.carregar_overlay(base)["nodes"]
    assert d["nos"] == 1 and f"TEL_{T}" not in nos and manual in nos
    assert all(n in nos for n in r2["nos_novos"])
    assert repo.listar_lixeira(base)[0]["motivo"].startswith("Desfazer execução")


def test_hub_e_sinalizado_e_nao_expandido(base):
    est = pivos.estimar("vinculos_diretos", [_ent(f"TEL_{H}", "telefone")])
    assert est["hubs"] and est["hubs"][0]["node_id"] == f"TEL_{H}"
    res, _ = pivos.calcular("vinculos_diretos", [_ent(f"TEL_{H}", "telefone")])
    assert res["hubs"] and res["nos"] == []                                  # não expandido sem confirmação
    conf, _ = pivos.calcular("vinculos_diretos", [_ent(f"TEL_{H}", "telefone")], {"expandir_hubs": True})
    assert len(conf["nos"]) == len(MUNICIPIOS) + 1


def test_cancelar_interrompe_sem_gravar(base):
    r = pivos.executar(base, "vinculos_diretos", [_ent(f"CPF_{A}", "cpf")], cancelado=lambda: True)
    assert r["estado"] == "cancelada" and repo.contar_entidades(base) == 0
    assert pivos.obter_execucao(r["id"])["estado"] == "cancelada"


def test_acionamentos_e_deslocamento_improvavel(base):
    r = pivos.executar(base, "acionamentos", [_ent(f"CPF_{A}", "cpf")])
    nos = repo.carregar_overlay(base)["nodes"]
    assert {"ASS_AS1", "ASS_AS2"} <= set(nos) and nos["ASS_AS1"]["tipo"] == "assistencia"
    res, _ = pivos.calcular("deslocamentos", [_ent(f"TEL_{T}", "telefone")])
    hip = [e for e in res["arestas"] if e.get("situacao") == "hipotese"]
    assert hip and "Deslocamento improvável" in hip[0]["title"] and "sem hora" in hip[0]["title"]
    pivos.executar(base, "deslocamentos", [_ent(f"TEL_{T}", "telefone")])
    assert any(e["situacao"] == "hipotese" for e in repo.carregar_overlay(base)["edges"].values())


def test_receita_calcula_sem_gravar_e_executa_um_log_por_passo(base):
    rec = pivos.obter_receita("rec_rede_titular")
    calc = pivos.calcular_receita(rec, [_ent(f"CPF_{A}", "cpf")])
    assert [c["itens"] for c in calc] == [1, 2] and repo.contar_entidades(base) == 0      # tel T; depois placas P e P2
    out = pivos.executar_receita(base, rec, [_ent(f"CPF_{A}", "cpf")])
    assert len(out["passos"]) == 2
    exs = [e for e in pivos.listar_execucoes(base) if e["id_receita_exec"] == out["id_receita_exec"]]
    assert len(exs) == 2
    assert {f"TEL_{T}", f"PLACA_{P}", f"PLACA_{P2}"} <= set(repo.carregar_overlay(base)["nodes"])
    assert pivos.validar_receita("endereco", [{"pivo": "acionamentos"}])                      # tipos não casam
    rid = pivos.salvar_receita("Minha", "cpf", [{"pivo": "acionamentos"}])
    assert pivos.obter_receita(rid)["nome"] == "Minha"
