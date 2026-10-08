"""
Ponta a ponta com os dados de teste: gera os CSVs (tools/gerar_criacoes_teste.py),
ingere pela função real de ingestão num banco TEMPORÁRIO e confere que o
radar encontra exatamente os cenários plantados. Não toca no banco_fraudes.db.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

import anomalias_engine  # noqa: E402
import database  # noqa: E402
import gerar_criacoes_teste as gerador  # noqa: E402


@pytest.fixture
def banco_temporario(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "teste.db")
    database.garantir_schema_db()
    anomalias_engine.calcular_anomalias_macro_cached.cache_clear()
    anomalias_engine._extrair_top_infratores_cached.cache_clear()
    yield tmp_path
    anomalias_engine.calcular_anomalias_macro_cached.cache_clear()
    anomalias_engine._extrair_top_infratores_cached.cache_clear()


def test_cenarios_plantados_aparecem_no_radar(banco_temporario):
    pasta = banco_temporario / "csv"
    resumo, meses, _ = gerador.gerar(pasta, "2026-09", 13, 1500, 42, Path("nao_existe.db"))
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
    gerador.gerar(pasta, "2026-09", 4, 300, 1, Path("nao_existe.db"))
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
