"""
Persistência do sketch em tabelas (lcfo_dominio/sketch_repo.py): escrita com evento,
transação atômica, lixeira, posições, overlay e a migração do blob JSON antigo.
Tudo em banco temporário (fixture banco_temporario).
"""

from __future__ import annotations

import json
import sqlite3
import time

import pytest

import database
import enrich_engine
from lcfo_dominio import sketch_repo as repo
from lcfo_dominio import tipos


@pytest.fixture
def sketch(banco_temporario):
    return database.criar_sketch("CASO-T", "Sketch de teste")


def _no_enrich(tipo, valor, pai="CPF_52998224725", nome=""):
    return enrich_engine._montar_no_entidade(tipo, valor, 2, pai, nome=nome)


def _aresta(de, para, i=0):
    return {"id": f"enr_{de}__{para}", "from": de, "to": para, "title": f"vínculo {i}", "ocorrencias": 3,
            "color": {"color": "#71717A"}, "width": 1.4}


def _contar(tabela, id_sketch):
    con = sqlite3.connect(database.DB_PATH)
    try:
        return con.execute(f"SELECT COUNT(*) FROM {tabela} WHERE id_sketch = ?", (id_sketch,)).fetchone()[0]
    finally:
        con.close()


# ------------------------------------------------------------------ escrita, evento, versão
def test_adicionar_grava_com_origem_evento_e_versao(sketch):
    nos = [_no_enrich("cpf", "52998224725", nome="FULANO"), _no_enrich("telefone", "11987654321")]
    r = repo.adicionar(sketch, nos, [_aresta("CPF_52998224725", "TEL_11987654321")],
                       origem_por_no={"CPF_52998224725": "manual"}, quem="analista1")
    assert r["nos_novos"] == ["CPF_52998224725", "TEL_11987654321"] and len(r["vinculos_novos"]) == 1
    ov = repo.carregar_overlay(sketch)
    assert ov["nodes"]["CPF_52998224725"]["origem"] == "manual"
    assert ov["nodes"]["TEL_11987654321"]["origem"] == "pivo"
    assert ov["nodes"]["CPF_52998224725"]["label"] == "FULANO"
    assert repo.versao(sketch) == 1
    ev = repo.listar_eventos(sketch)
    assert ev[0]["acao"] == "adicionar" and ev[0]["quem"] == "analista1" and ev[0]["quando"]


def test_repetir_nao_duplica(sketch):
    nos = [_no_enrich("placa", "ABC1D23")]
    repo.adicionar(sketch, nos)
    r = repo.adicionar(sketch, nos)
    assert r["nos_novos"] == [] and r["existentes"] == ["PLACA_ABC1D23"]
    assert _contar("sketch_entidades", sketch) == 1
    assert repo.versao(sketch) == 1                       # nada mudou: sem evento novo


def test_criar_entidade_manual_normaliza_e_valida(sketch):
    nid = repo.criar_entidade(sketch, "placa", "abc-1d23", quem="a")
    assert nid == "PLACA_ABC1D23"
    assert repo.criar_entidade(sketch, "placa", "ABC1D23") == nid            # mesma identidade
    assert _contar("sketch_entidades", sketch) == 1
    with pytest.raises(ValueError):
        repo.criar_entidade(sketch, "placa", "12")
    no = repo.carregar_overlay(sketch)["nodes"][nid]
    assert no["label"] == "ABC-1D23" and no["image"].startswith("data:image/svg") and no["origem"] == "manual"


def test_campo_primario_nao_e_editavel(sketch):
    nid = repo.criar_entidade(sketch, "telefone", "(11) 98765-4321")
    repo.atualizar_entidade(sketch, nid, campos={"operadora": "X"}, nota="ligou duas vezes", aparencia={"flag": "red"})
    with pytest.raises(ValueError):
        repo.atualizar_entidade(sketch, nid, campos={"telefone": "11900000000"})
    no = repo.carregar_overlay(sketch)["nodes"][nid]
    assert no["aparencia"] == {"flag": "red"} and no["tem_nota"] and no["borderWidth"] == 4


def test_vinculo_manual_hipotese_tracejado(sketch):
    a = repo.criar_entidade(sketch, "cpf", "529.982.247-25")
    b = repo.criar_entidade(sketch, "cpf", "111.444.777-35")
    vid = repo.criar_vinculo(sketch, a, b, rotulo="cônjuge", situacao="hipotese", observacao="informado pelo cliente")
    e = repo.carregar_overlay(sketch)["edges"][vid]
    assert e["dashes"] == [6, 4] and e["label"] == "cônjuge" and e["situacao"] == "hipotese"
    repo.atualizar_vinculo(sketch, vid, situacao="confirmado")
    assert repo.carregar_overlay(sketch)["edges"][vid]["dashes"] is False
    with pytest.raises(ValueError):
        repo.atualizar_vinculo(sketch, vid, de_id="X")


# ------------------------------------------------------------------ transação
def test_excecao_no_meio_nao_deixa_linhas_pela_metade(sketch, monkeypatch):
    def _falha(*a, **k):
        raise RuntimeError("falha injetada")
    monkeypatch.setattr(repo, "registrar_evento", _falha)        # o evento é a última escrita da transação
    with pytest.raises(RuntimeError):
        repo.adicionar(sketch, [_no_enrich("cpf", "52998224725"), _no_enrich("telefone", "11987654321")],
                       [_aresta("CPF_52998224725", "TEL_11987654321")])
    assert _contar("sketch_entidades", sketch) == 0 and _contar("sketch_vinculos", sketch) == 0
    assert _contar("sketch_eventos", sketch) == 0


# ------------------------------------------------------------------ lixeira
def test_remover_em_cascata_e_restaurar_o_lote(sketch):
    cpf = "CPF_52998224725"
    vizinhos = [_no_enrich("telefone", f"1198765432{i}") for i in range(3)]
    repo.adicionar(sketch, [_no_enrich("cpf", "52998224725")] + vizinhos, [_aresta(cpf, v["id"], i) for i, v in enumerate(vizinhos)])
    repo.salvar_posicoes(sketch, "organico", {cpf: {"x": 10, "y": 20}})
    r = repo.remover(sketch, [cpf], motivo="homônimo", quem="analista1")
    assert r["nos"] == 1 and r["vinculos"] == 3
    ov = repo.carregar_overlay(sketch)
    assert cpf not in ov["nodes"] and not ov["edges"]
    lix = repo.listar_lixeira(sketch)
    assert lix[0]["n_nos"] == 1 and lix[0]["n_vinculos"] == 3 and lix[0]["motivo"] == "homônimo" and lix[0]["quem"] == "analista1"
    rr = repo.restaurar(sketch, r["lote"])
    assert (rr["nos"], rr["vinculos"], rr["ids_nos"]) == (1, 3, [cpf])
    ov = repo.carregar_overlay(sketch)
    assert cpf in ov["nodes"] and len(ov["edges"]) == 3
    assert repo.carregar_posicoes(sketch, "organico")[cpf]["x"] == 10
    acoes = [e["acao"] for e in repo.listar_eventos(sketch)]
    assert acoes[:2] == ["restaurar", "remover"]


def test_limpar_enrich_vai_para_a_lixeira(sketch):
    repo.adicionar(sketch, [_no_enrich("cpf", "52998224725"), _no_enrich("placa", "ABC1D23")])
    r = repo.remover(sketch, origens=("pivo", "manual"), motivo="Limpar Enrich")
    assert r["nos"] == 2 and repo.contar_entidades(sketch) == 0
    assert repo.restaurar(sketch, r["lote"])["nos"] == 2


def test_readicionar_o_que_esta_na_lixeira_reativa(sketch):
    no = _no_enrich("placa", "ABC1D23")
    repo.adicionar(sketch, [no])
    repo.remover(sketch, [no["id"]], motivo="erro")
    r = repo.adicionar(sketch, [no])
    assert r["reativados"] == [no["id"]] and repo.contar_entidades(sketch) == 1


# ------------------------------------------------------------------ desempenho
def test_overlay_de_2000_entidades_em_menos_de_50ms(sketch):
    nos = [_no_enrich("telefone", f"119{i:08d}") for i in range(2000)]
    repo.adicionar(sketch, nos)
    repo.carregar_overlay(sketch)                         # aquece o cache dos ícones
    t0 = time.perf_counter()
    ov = repo.carregar_overlay(sketch)
    ms = (time.perf_counter() - t0) * 1000
    assert len(ov["nodes"]) == 2000
    assert ms < 50, f"{ms:.1f} ms"


# ------------------------------------------------------------------ migração do JSON
def test_migracao_preserva_o_payload_e_e_idempotente(sketch, banco_temporario):
    nos = {n["id"]: n for n in [_no_enrich("cpf", "52998224725", nome="FULANO"), _no_enrich("telefone", "11987654321"),
                                {"id": "EMPRESA_SEGURADORA X", "tipo": "empresa", "label": "SEGURADORA X", "valor": "SEGURADORA X"}]}
    arestas = {e["id"]: e for e in [_aresta("CPF_52998224725", "TEL_11987654321")]}
    database.salvar_nos_extras_sketch(sketch, nos, arestas)
    vazio = database.criar_sketch("CASO-T", "Outro")
    quebrado = database.criar_sketch("CASO-T", "Quebrado")
    con = sqlite3.connect(database.DB_PATH)
    con.execute("UPDATE caso_sketches SET nos_extras_json = '{\"nodes\": [1, 2]}' WHERE id_sketch = ?", (quebrado,))
    con.commit(); con.close()

    rel = repo.migrar_nos_extras()
    assert rel["sketches"] == 1 and rel["nos"] == 3 and rel["vinculos"] == 1
    assert rel["backup"] and (banco_temporario / "backups").exists()
    assert any(i["id_sketch"] == quebrado for i in rel["ignorados"])          # listado, não descartado em silêncio

    ov = repo.carregar_overlay(sketch)
    assert set(ov["nodes"]) == set(nos) and set(ov["edges"]) == set(arestas)
    for nid, antigo in nos.items():                                           # mesmo conteúdo (a imagem é regenerada)
        novo = ov["nodes"][nid]
        assert {k: v for k, v in antigo.items() if k != "image"} == {k: novo[k] for k in antigo if k != "image"}
    e_antiga, e_nova = next(iter(arestas.values())), next(iter(ov["edges"].values()))
    assert {k: e_nova[k] for k in e_antiga} == e_antiga
    assert repo.listar_eventos(sketch)[0]["acao"] == "migrar_json"

    assert repo.migrar_nos_extras() == {"sketches": 0, "nos": 0, "vinculos": 0, "ignorados": [], "backup": None}
    assert repo.contar_entidades(vazio) == 0
    assert json.loads(database.carregar_sketch(sketch)["nos_extras_json"])["nodes"]       # JSON intacto (só leitura)



# ------------------------------------------------------------------ item 9: anotações, aparência, flags
def test_anotar_oficial_cria_anotacao_sem_tocar_o_dado(sketch):
    oficial = "CPF_52998224725"                                         # não está no sketch: é do cluster
    assert repo.anotar(sketch, oficial, nota="<p>visto no local</p>", aparencia={"cor": "verde", "forma": "losango", "flag": "red"}) == "anotacao"
    ov = repo.carregar_overlay(sketch)
    assert oficial not in ov["nodes"] and ov["anotacoes"][oficial]["aparencia"]["forma"] == "losango"
    d = repo.detalhes(sketch, oficial)
    assert d["oficial"] and d["nota"] == "<p>visto no local</p>" and d["nota_por"]["quem"]
    con = sqlite3.connect(database.DB_PATH)
    assert con.execute("SELECT COUNT(*) FROM assistencias").fetchone()[0] == 0          # nada na base oficial
    con.close()


def test_aparencia_vira_estilo_e_valores_invalidos_sao_ignorados(sketch):
    nid = repo.criar_entidade(sketch, "placa", "ABC1D23")
    assert repo.anotar(sketch, nid, aparencia={"cor": "rosa", "tamanho": "G", "forma": "xis", "flag": "roxa"}) == "entidade"
    no = repo.carregar_overlay(sketch)["nodes"][nid]
    assert no["aparencia"] == {"cor": "rosa", "tamanho": "G"} and no["size"] == 28 and no["color"]["background"] == "#A84F7A"
    e = repo.estilo_no("placa", {})
    assert e["color"]["background"] == tipos.obter("placa").cor[0] and e["flag"] is None
    repo.salvar_rotulos_flags(sketch, {"red": "laranja confirmado", "xx": "ignorado"})
    assert repo.rotulos_flags(sketch) == {"red": "laranja confirmado"}
