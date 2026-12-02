"""
Ponta a ponta com os dados de teste: gera os CSVs (tools/gerar_criacoes_teste.py),
ingere pela função real de ingestão num banco TEMPORÁRIO e confere que o
radar encontra exatamente os cenários plantados. Não toca no banco_fraudes.db.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

import anomalias_engine  # noqa: E402
import database  # noqa: E402
import gerar_criacoes_teste as gerador  # noqa: E402


def test_cenarios_plantados_aparecem_no_radar(banco_temporario):
    pasta = banco_temporario / "csv"
    resumo, meses = gerador.gerar(pasta, "2026-09", 13, 1500, 42)
    assert len(resumo) == 13

    total_arqs, inseridos, msg, erros = database.carregar_criacoes_diarias_para_sqlite(str(pasta))
    assert erros == [] and inseridos > 0, (msg, erros)
    database.cadastrar_cidade_risco("CAUCAIA", "CE", gerador.MOTIVO_WATCHLIST_TESTE, "teste")

    df, kpis, mes_ref = anomalias_engine.obter_radar_anomalias_macro()
    assert mes_ref == "2026-09"
    alertas = {(r.cidade, r.uf): set(r.alertas) for r in df.itertuples()}

    assert "Explosão de Volume Macro" in alertas[("SANTO ANDRE", "SP")]
    assert "Anomalia em Serviços Pet" in alertas[("SANTA QUITERIA", "CE")]
    assert "Salto em Serviços Residenciais" in alertas[("JUAZEIRO DO NORTE", "CE")]
    assert "Pico sem Histórico Prévio" in alertas[("ITAPUI", "SP")]
    assert alertas[("CAUCAIA", "CE")] == {"Município em Watchlist de Risco"}
    assert ("MOSSORO", "RN") not in alertas            # pico foi no penúltimo mês
    assert ("FEIRA DE SANTANA", "BA") not in alertas   # pico foi 5 meses antes
    # nenhum falso positivo fora dos cenários
    assert set(alertas) == {("SANTO ANDRE", "SP"), ("SANTA QUITERIA", "CE"), ("JUAZEIRO DO NORTE", "CE"),
                            ("ITAPUI", "SP"), ("CAUCAIA", "CE")}, set(alertas)

    # funil: a quadrilha de Santo André domina os operadores
    funil = anomalias_engine.extrair_top_infratores_municipio("SANTO ANDRE", "SP", "SANTO ANDRÉ")
    assert funil["total_ocorrencias"] >= 48
    assert funil["top_tels"]["total"].iloc[0] >= 15

    # sujeira proposital: sem número de assistência ou sem contato válido é descartada
    conn = database.get_db_connection()
    try:
        assert conn.execute("SELECT COUNT(*) FROM criacoes_diarias WHERE id_assistencia = '' OR titular IN ('SEM NUMERO', 'SEM CONTATO')").fetchone()[0] == 0
        # datas no formato dd/mm/aaaa caem no mês certo (cada arquivo = um mês)
        meses_por_arquivo = conn.execute(
            "SELECT arquivo, COUNT(DISTINCT substr(data, 1, 7)) FROM criacoes_diarias GROUP BY arquivo").fetchall()
        assert all(n == 1 for _, n in meses_por_arquivo), meses_por_arquivo
    finally:
        conn.close()


def test_remover_apaga_somente_dados_de_teste(banco_temporario):
    pasta = banco_temporario / "csv"
    gerador.gerar(pasta, "2026-09", 4, 300, 1)
    database.carregar_criacoes_diarias_para_sqlite(str(pasta))
    conn = database.get_db_connection()
    conn.execute("INSERT INTO criacoes_diarias (arquivo, id_assistencia, data, cpf, cidade, uf, servico) "
                 "VALUES ('REAL.csv', '1', '2026-09-01', '12345678901', 'X', 'SP', 'REBOQUE')")
    conn.commit()
    conn.close()

    gerador.remover_do_banco()

    conn = database.get_db_connection()
    try:
        assert [tuple(r) for r in conn.execute("SELECT arquivo FROM criacoes_diarias")] == [("REAL.csv",)]
        assert conn.execute("SELECT COUNT(*) FROM arquivos_processados WHERE nome_arquivo LIKE 'TESTE_%'").fetchone()[0] == 0
    finally:
        conn.close()


def _sem_identificadores(saida: str):
    assert not re.search(r"\d{10,}", saida), "a saída não pode trazer CPF ou telefone"


def test_remover_age_so_no_que_e_ficticio(banco_temporario, capsys):
    pasta = banco_temporario / "csv"
    gerador.gerar(pasta, "2026-09", 2, 200, 3)
    database.carregar_criacoes_diarias_para_sqlite(str(pasta))
    conn = database.get_db_connection()
    conn.execute("INSERT INTO criacoes_diarias (arquivo, id_assistencia, data, titular, cpf, cidade, uf, servico) "
                 "VALUES ('TESTE_CRIACOES_2026-09.csv', 'X1', '2026-09-02', 'TITULAR SEM MARCA', '52998224725', 'X', 'SP', 'REBOQUE')")
    conn.execute("INSERT INTO cidades_risco (cidade, uf, motivo, analista, data_cadastro) VALUES ('SANTOS', 'SP', 'motivo do analista', 'a', '')")
    conn.commit()
    conn.close()

    r = gerador.remover_do_banco()
    _sem_identificadores(capsys.readouterr().out)

    conn = database.get_db_connection()
    try:
        assert r["removidas"] > 0 and r["mantidas"] == 1
        assert [tuple(x) for x in conn.execute("SELECT titular FROM criacoes_diarias")] == [("TITULAR SEM MARCA",)]
        assert [x[0] for x in conn.execute("SELECT nome_arquivo FROM arquivos_processados")] == ["TESTE_CRIACOES_2026-09.csv"]
        assert conn.execute("SELECT COUNT(*) FROM cidades_risco WHERE cidade = 'SANTOS'").fetchone()[0] == 1
    finally:
        conn.close()


def test_watchlist_nao_altera_registro_que_nao_e_ficticio(banco_temporario, capsys):
    database.cadastrar_cidade_risco("CAUCAIA", "CE", "motivo do analista", "a")
    assert gerador.cadastrar_watchlist() is False
    gerador.remover_do_banco()
    _sem_identificadores(capsys.readouterr().out)
    conn = database.get_db_connection()
    try:
        assert conn.execute("SELECT motivo FROM cidades_risco WHERE cidade = 'CAUCAIA'").fetchone()[0] == "motivo do analista"
    finally:
        conn.close()


def test_watchlist_ficticia_cadastra_e_sai_no_remover(banco_temporario, capsys):
    assert gerador.cadastrar_watchlist() is True
    assert gerador.remover_do_banco()["watchlist"] == 1
    _sem_identificadores(capsys.readouterr().out)
