"""
Mapa territorial: junção com o IBGE e alertas mês a mês.
O último mês dos alertas vetorizados tem que ser idêntico ao radar.
"""

from __future__ import annotations

from pathlib import Path

import pytest

import anomalias_engine
import database
import territorio_engine as te


def test_malha_tem_todos_os_municipios():
    mun = te.carregar_municipios_ibge()
    assert len(mun) == 5570
    assert mun["3550308"] == {"nome": "São Paulo", "uf": "SP", "pop": mun["3550308"]["pop"]}
    assert all(m["pop"] > 0 for m in mun.values())


@pytest.mark.parametrize("cidade, uf, codigo", [
    ("São Paulo", "SP", "3550308"), ("SAO PAULO", "sp", "3550308"), ("sao paulo", "São Paulo", "3550308"),
    ("Santo André", "SP", "3547809"), ("ITAPUÍ", "SP", "3522901"),
    ("Açu", "RN", "2400208"), ("ASSU", "RN", "2400208"),                # grafia histórica (alias)
    ("São Thomé das Letras", "MG", "3165206"),
    ("Campo Grande", "MS", "5002704"), ("Campo Grande", "RN", "2401305"),  # homônimos: a UF decide
    ("CIDADE NAO LOCALIZADA", "SP", None), ("SANTO ANDRE.", "SP", "3547809"),
])
def test_resolver_codigo_ibge(cidade, uf, codigo):
    assert te.resolver_codigo_ibge(cidade, uf) == codigo


def _ingerir_teste(pasta: Path, linhas_por_mes=1500):
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
    import gerar_criacoes_teste as gerador
    gerador.gerar(pasta, "2026-09", 13, linhas_por_mes, 42, Path("nao_existe.db"))
    database.carregar_criacoes_diarias_para_sqlite(str(pasta))
    database.cadastrar_cidade_risco("CAUCAIA", "CE", "teste", "teste")
    te._dados_mapa_radar_cached.cache_clear()


def test_ultimo_mes_identico_ao_radar(banco_temporario):
    _ingerir_teste(banco_temporario / "csv")
    df_radar, kpis, mes = anomalias_engine.obter_radar_anomalias_macro()
    dados = te.montar_dados_mapa_radar()
    p = dados["payload"]
    assert p["meses"][-1] == mes == "2026-09"

    do_radar = {(r.cidade, r.uf): (sorted(r.alertas), r.volume_atual) for r in df_radar.itertuples()}
    resumo = te.resumo_do_mes(dados, len(p["meses"]) - 1)
    do_mapa = {}
    for l in resumo["em_alerta"]:
        info = dados["indice"][l["codigo"]]
        do_mapa[(info["cidade_norm"], info["uf"])] = (sorted(l["alertas"]), l["volume"])
    assert do_mapa == do_radar
    assert resumo["kpis"]["municipios_em_alerta"] == kpis["total_anomalias"]
    assert resumo["kpis"]["watchlist"] == kpis["alertas_watchlist"]


def test_linha_do_tempo_e_auditoria(banco_temporario):
    _ingerir_teste(banco_temporario / "csv")
    dados = te.montar_dados_mapa_radar()
    p, meses = dados["payload"], dados["payload"]["meses"]
    fs = te.resolver_codigo_ibge("Feira de Santana", "BA")
    mo = te.resolver_codigo_ibge("Mossoró", "RN")
    i_feira, i_mossoro = meses.index("2026-04"), meses.index("2026-08")
    assert p["municipios"][fs]["a"][i_feira] & 1                       # pico 5 meses antes do último
    assert not p["municipios"][fs]["a"][-1]
    assert p["municipios"][mo]["a"][i_mossoro] & 1                     # pico no penúltimo mês...
    resumo = te.resumo_do_mes(dados, len(meses) - 1)
    assert mo in {s["codigo"] for s in resumo["sairam"]}               # ...e saiu no último
    assert te.resolver_codigo_ibge("Itapuí", "SP") in resumo["novos"]
    # grafias que não casam com o IBGE vão para a auditoria, com o volume
    assert any(a["cidade"] == "CIDADE NAO LOCALIZADA" for a in dados["auditoria"]) is False  # filtrada pelo radar
    assert 0.99 < p["pct_mapeado"] <= 1.0
    soma_payload = sum(sum(x or 0 for x in d["v"]) for d in p["municipios"].values()) + sum(a["total"] for a in dados["auditoria"])
    soma_df = int(anomalias_engine._agregado_consolidado()["total_mes"].sum())
    assert soma_payload == soma_df                                     # nada some na junção


def test_payload_do_caso():
    import pandas as pd
    df = pd.DataFrame({"cidade": ["SÃO PAULO", "SAO PAULO", "SANTOS", "XYZ"], "uf": ["SP"] * 4})
    p = te.montar_payload_mapa_caso(df)
    assert p["municipios"]["3550308"]["v"] == [2]
    assert p["municipios"][te.resolver_codigo_ibge("Santos", "SP")]["v"] == [1]
    assert p["auditoria"] == [{"cidade": "XYZ", "uf": "SP", "total": 1}]
    assert p["pct_mapeado"] == 0.75
