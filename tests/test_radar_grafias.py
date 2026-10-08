"""Radar e funil juntam as grafias de um mesmo município ("São José", "SAO JOSE", "sao jose"/"sc")."""

from __future__ import annotations

import anomalias_engine
import database


def _inserir(linhas):
    conn = database.get_db_connection()
    conn.executemany(
        "INSERT INTO criacoes_diarias (arquivo, id_assistencia, data, cpf, telefone, placa, servico, cidade, uf) "
        "VALUES ('t.csv', ?, ?, ?, '', '', 'REBOQUE', ?, ?)", linhas)
    conn.commit()
    conn.close()


def test_grafias_somadas_no_radar_e_no_funil(banco_temporario):
    linhas, seq = [], 0

    def add(n, mes, cidade, uf):
        nonlocal seq
        for _ in range(n):
            seq += 1
            linhas.append((str(seq), f"2026-{mes:02d}-10", f"{seq:011d}", cidade, uf))

    for mes in range(1, 7):                      # histórico: 10/mês, metade em cada grafia
        add(5, mes, "SÃO JOSÉ", "SC")
        add(5, mes, "SAO JOSE", "SC")
        add(12, mes, "BLUMENAU", "SC")           # controle: uma grafia só, estável
    add(20, 7, "SÃO JOSÉ", "SC")                 # mês atual: 50 no total, em três grafias
    add(20, 7, "SAO JOSE", "SC")
    add(10, 7, "sao jose", "sc")
    add(12, 7, "BLUMENAU", "SC")
    _inserir(linhas)

    df, kpis, mes = anomalias_engine.obter_radar_anomalias_macro()
    assert mes == "2026-07"
    sj = df[(df["cidade"] == "SAO JOSE") & (df["uf"] == "SC")]
    assert len(sj) == 1, "o município aparece uma vez só, não uma por grafia"
    linha = sj.iloc[0]
    assert linha["volume_atual"] == 50
    assert linha["media_hist"] == 10.0                     # média por mês, não por grafia
    assert "Explosão de Volume Macro" in linha["alertas"]
    assert set(linha["grafias_banco"]) == {("SÃO JOSÉ", "SC"), ("SAO JOSE", "SC"), ("sao jose", "sc")}
    assert linha["cidade_banco"] in {"SÃO JOSÉ", "SAO JOSE"}  # grafia mais frequente
    assert "BLUMENAU" not in set(df["cidade"])              # estável: sem alerta

    funil = anomalias_engine.extrair_top_infratores_municipio(
        linha["cidade"], linha["uf"], linha["cidade_banco"], grafias=linha["grafias_banco"])
    # o funil traz o histórico inteiro do município (não só o mês do alerta): 60 + 50
    assert funil["total_ocorrencias"] == 110
    # sem as grafias (comportamento antigo): UPPER() pega "sao jose" mas nunca "SÃO JOSÉ"
    antigo = anomalias_engine.extrair_top_infratores_municipio("SAO JOSE", "SC", "SAO JOSE")
    assert antigo["total_ocorrencias"] == 60
