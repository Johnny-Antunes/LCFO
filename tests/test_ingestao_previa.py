"""
Prévia de ingestão (lcfo_dominio/ingestao.py), em banco temporário: analisar não escreve,
rejeitos explicados e corrigíveis, datas ambíguas, duplicatas, cidades sem IBGE, hash conferido,
cancelamento entre lotes, reversão exata e bloqueio quando há linha promovida.
"""

from __future__ import annotations

import hashlib
import sqlite3
from pathlib import Path

import pandas as pd
import pytest

import database
from lcfo_dominio import ingestao


def _hash_db() -> str:
    return hashlib.sha1(Path(database.DB_PATH).read_bytes()).hexdigest()


def _contar(tabela: str) -> int:
    con = sqlite3.connect(database.DB_PATH)
    try:
        return con.execute(f"SELECT COUNT(*) FROM {tabela}").fetchone()[0]
    finally:
        con.close()


@pytest.fixture
def planilha(banco_temporario):
    pasta = banco_temporario / "entrada"
    pasta.mkdir()
    df = pd.DataFrame({
        "Nro Assistencia": ["A1", "A2", "", "A4", "A5", "A6"],
        "CPF": ["529.982.247-25", "", "111.444.777-35", "", "", "52998224725"],   # CPF curto é completado com zeros (golden)
        "Telefone Titular": ["(11) 98765-4321", "99", "", "11912345678", "", ""],
        "Placa": ["ABC1D23", "", "", "", "", ""],
        "Titular": ["FULANO", "CICRANO", "BELTRANO", "X", "Y", "Z"],
        "Data do Servico": ["2026-09-01", "05/09/2026", "2026-09-02", "13/09/2026", "", "2026-09-03"],
        "Cidade Ocorrencia": ["SANTOS", "SANTOS", "SANTOS", "CIDADE QUE NAO EXISTE", "SANTOS", "SANTOS"],
        "Estado Ocorrencia": ["SP", "SP", "SP", "SP", "SP", "SP"],
        "Prestador": ["GUINCHO 1", "", "", "", "", ""],
    })
    caminho = pasta / "criacao_01102026.csv"
    df.to_csv(caminho, sep=";", index=False, encoding="utf-8-sig")
    # uma assistência que já existe na base (duplicata contra a base)
    con = sqlite3.connect(database.DB_PATH)
    con.execute("INSERT INTO criacoes_diarias (arquivo, id_assistencia, data, cpf) VALUES ('outro.csv', 'A6', '2026-01-01', '52998224725')")
    con.commit(); con.close()
    return caminho


def test_analisar_nao_altera_o_banco_e_explica_tudo(planilha):
    antes = _hash_db()
    r = ingestao.analisar_arquivo(str(planilha), "CRIACAO")
    assert _hash_db() == antes                                                  # nenhuma escrita
    assert r["mapeamento"]["id_assistencia"] == "Nro Assistencia" and r["mapeamento"]["cpf"] == "CPF"
    assert r["mapeamento"]["data"] == "Data do Servico" and r["mapeamento"]["servico"] is None   # a data não vira serviço
    assert r["n_linhas"] == 6 and r["n_validas"] == 3 and r["n_rejeitadas"] == 3
    motivos = {x["linha"]: x["motivo"] for x in r["rejeitos"]}
    assert motivos[3] == "Telefone inválido" and motivos[4] == "sem número da assistência" and motivos[6] == "sem CPF, telefone ou placa"
    assert r["datas"]["ambiguas"] == 1 and r["datas"]["mudariam_de_mes"] == 1             # 05/09 lido ao contrário muda de mês
    assert r["duplicatas"] == 1                                                            # A6 já estava
    assert {"cidade": "CIDADE QUE NAO EXISTE", "uf": "SP", "n": 1} in r["sem_ibge"]
    assert "Prestador" in r["nao_mapeadas"] and len(r["amostra"]) == 3


def test_aplicar_com_correcao_descarte_e_reverter(planilha):
    r = ingestao.analisar_arquivo(str(planilha), "CRIACAO")
    base = _contar("criacoes_diarias")
    res = ingestao.aplicar([r], {"corrigidos": {r["arquivo"]: {3: {"telefone": "(11) 98765-0000"}}},
                                 "descartados": {r["arquivo"]: [6]}}, usuario="analista")
    assert res["estado"] == "concluida" and res["inseridas"] == 4 and res["backup"]      # 3 válidas + 1 corrigida
    con = sqlite3.connect(database.DB_PATH)
    linhas = con.execute("SELECT id_assistencia, telefone, id_ingestao, dados_extra_json FROM criacoes_diarias WHERE id_ingestao = ?",
                         (res["id"],)).fetchall()
    estados = dict(con.execute("SELECT linha, estado FROM ingestao_rejeitos WHERE id_execucao = ?", (res["id"],)).fetchall())
    con.close()
    assert {l[0] for l in linhas} == {"A1", "A2", "A4", "A6"} and ("A2", "11987650000") in {(l[0], l[1]) for l in linhas}
    assert '"Prestador": "GUINCHO 1"' in next(l[3] for l in linhas if l[0] == "A1")    # coluna não mapeada guardada
    assert estados == {3: "corrigido", 4: "pendente", 6: "descartado"}
    assert ingestao.listar_execucoes()[0]["n_inseridas"] == 4
    rv = ingestao.reverter(res["id"], "analista")
    assert rv["removidas"] == 4 and _contar("criacoes_diarias") == base                    # contagem exata de antes


def test_hash_mudou_aborta_sem_gravar(planilha):
    r = ingestao.analisar_arquivo(str(planilha), "CRIACAO")
    with open(planilha, "a", encoding="utf-8") as f:
        f.write("A9;52998224725;;;;2026-09-09;SANTOS;SP;\n")
    base = _contar("criacoes_diarias")
    with pytest.raises(ingestao.ArquivoMudou):
        ingestao.aplicar([r], fazer_backup=False)
    assert _contar("criacoes_diarias") == base and ingestao.listar_execucoes() == []


def test_cancelar_entre_lotes(planilha, monkeypatch):
    monkeypatch.setattr(ingestao, "LOTE_GRAVACAO", 1)
    r = ingestao.analisar_arquivo(str(planilha), "CRIACAO")
    feitos = []
    res = ingestao.aplicar([r], fazer_backup=False, progresso=lambda a, f, t: feitos.append(f), cancelado=lambda: len(feitos) >= 2)
    assert res["estado"] == "cancelada" and res.get("inseridas", 0) == 0 or len(feitos) == 2
    assert ingestao.listar_execucoes()[0]["estado"] == "cancelada"


def test_reverter_bloqueado_quando_linha_foi_promovida(planilha):
    r = ingestao.analisar_arquivo(str(planilha), "CRIACAO")
    res = ingestao.aplicar([r], fazer_backup=False)
    con = sqlite3.connect(database.DB_PATH)
    con.execute("INSERT INTO assistencias (arquivo, id_assistencia, data, cpf) VALUES ('PROMOVIDO_CRIACAO', 'A1', '2026-09-01', '52998224725')")
    con.commit(); con.close()
    with pytest.raises(ValueError, match="promovidas"):
        ingestao.reverter(res["id"], fazer_backup=False)


def test_especificacao_reutilizada_pelo_layout(planilha):
    r = ingestao.analisar_arquivo(str(planilha), "CRIACAO")
    mapa = dict(r["mapeamento"], empresa_cliente="Prestador")                    # o analista corrige o mapeamento
    ingestao.salvar_especificacao("Layout Criação", r["colunas"], mapa)
    r2 = ingestao.analisar_arquivo(str(planilha), "CRIACAO")
    assert r2["especificacao"] == "Layout Criação" and r2["mapeamento"]["empresa_cliente"] == "Prestador"


# ------------------------------------------------------------------ tela (sem gravar na base real)
async def test_tela_de_ingestao_analisa_e_revisa_sem_gravar(user, tmp_path, monkeypatch) -> None:
    from nicegui import ui
    from tests.test_fumaca import _botoes_com_icone, _clicar
    pasta = tmp_path / "entrada"; pasta.mkdir()
    pd.DataFrame({"Nro Assistencia": ["Z1", "Z2"], "CPF": ["529.982.247-25", ""], "Telefone Titular": ["", "99"],
                  "Data do Servico": ["2026-09-01", "05/09/2026"], "Cidade Ocorrencia": ["SANTOS", "SANTOS"],
                  "Estado Ocorrencia": ["SP", "SP"]}).to_csv(pasta / "criacao_teste.csv", sep=";", index=False, encoding="utf-8-sig")
    gravou = []
    monkeypatch.setattr(ingestao, "aplicar", lambda *a, **k: gravou.append(1) or {"id": "x", "estado": "concluida"})
    antes = _hash_db()
    await user.open("/")
    await _clicar(user, _botoes_com_icone(user, "upload_file"))
    await user.should_see("Ingestão com prévia", retries=50)
    pasta_in = next(i for i in user.find(ui.input).elements if (i.props.get("label") or "").startswith("Pasta"))
    pasta_in.value = str(pasta)
    await _clicar(user, [b for b in user.find(ui.button).elements if b.text == "Listar arquivos"])
    await user.should_see("criacao_teste.csv", retries=20)
    await _clicar(user, [b for b in user.find(ui.button).elements if b.text == "Analisar (sem gravar)"])
    await user.should_see("Mapeamento das colunas", retries=100)
    await _clicar(user, [b for b in user.find(ui.button).elements if b.text == "Revisar"])
    await user.should_see("Telefone inválido", retries=20)
    await user.should_see("cairiam em outro mês", retries=20)
    assert _hash_db() == antes and not gravou                               # analisar e revisar não gravam nada
