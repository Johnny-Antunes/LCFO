"""
Registro de tipos de entidade (lcfo_dominio/tipos.py): identidade, detecção e o
teste "golden" que trava a normalização na forma já gravada no banco.
"""

from __future__ import annotations

import re
import sqlite3
from pathlib import Path

import pytest

import database
from lcfo_dominio import tipos
from lcfo_dominio.tipos import Campo, TipoEntidade

RAIZ = Path(__file__).resolve().parent.parent


# ------------------------------------------------------------------ golden
@pytest.mark.parametrize("tabela", ["assistencias", "criacoes_diarias"])
@pytest.mark.parametrize("chave", ["cpf", "telefone", "placa"])
def test_golden_normalizar_preserva_os_valores_do_banco(tabela, chave):
    """normalizar(v) == v para todo valor distinto da base: os ids (CPF_..., TEL_...) não mudam."""
    caminho = Path(database.DB_PATH)
    if not caminho.exists():
        pytest.skip("sem banco local")
    t = tipos.obter(chave)
    con = sqlite3.connect(f"file:{caminho}?mode=ro", uri=True)      # só leitura: nunca toca a base real
    try:
        vals = [r[0] for r in con.execute(
            f"SELECT DISTINCT {t.coluna_banco} FROM {tabela} WHERE {t.coluna_banco} IS NOT NULL AND TRIM({t.coluna_banco}) <> ''")]
    except sqlite3.OperationalError:
        pytest.skip(f"tabela {tabela} ausente")
    finally:
        con.close()
    divergentes = [v for v in vals if t.normalizar(v) != v]
    assert not divergentes, f"{len(divergentes)} valores mudariam de id, ex.: {divergentes[:5]}"


# ------------------------------------------------------------------ detecção
def test_cpf_so_com_digitos_verificadores_validos():
    assert tipos.detectar("651.981.140-20") == []                    # DV não fecha: não é CPF
    c = tipos.detectar("529.982.247-25")
    assert [x.tipo for x in c] == ["cpf"] and c[0].valor == "52998224725" and c[0].confianca == 95


def test_onze_digitos_ambiguos_devolvem_cpf_e_telefone():
    cands = tipos.detectar("11987654374")                            # fecha como CPF e é celular de SP
    assert {c.tipo for c in cands} == {"cpf", "telefone"}
    assert [c.tipo for c in tipos.detectar("11987654321")] == ["telefone"]   # DV de CPF não fecha


def test_telefone_placa_endereco_cnpj():
    assert tipos.detectar("(11) 98765-4321")[0][:3] == ("telefone", 90, "11987654321")
    assert tipos.detectar("+55 11 3333-4444")[0][:2] == ("telefone", 70)
    assert tipos.detectar("(20) 98765-4321") == []                   # DDD inexistente
    assert tipos.detectar("abc-1d23")[0][:3] == ("placa", 90, "ABC1D23")
    end = tipos.detectar("Av. Paulista, 1000")[0]
    assert end.tipo == "endereco" and end.valor == "AVENIDA PAULISTA, 1000" and end.confianca == 60
    cnpj = {c.tipo: c for c in tipos.detectar("11.222.333/0001-81")}
    assert cnpj["cpf"].valor == "11222333000181"                     # mesmo tipo/coluna da base: CPF_<cnpj>
    assert cnpj["clinica"].confianca == cnpj["cpf"].confianca == 90   # empate: o analista escolhe
    assert tipos.detectar("texto qualquer") == []


def test_identidade_pelo_prefixo():
    assert tipos.tipo_do_id("TEL_11987654321").chave == "telefone"
    assert tipos.formatar_id("PLACA_ABC1D23") == "ABC-1D23"
    assert tipos.formatar_id("CPF_52998224725") == "529.982.247-25"
    assert tipos.tipo_do_id("XYZ_1") is None
    assert tipos.obter("cpf").node_id("52998224725") == "CPF_52998224725"


# ------------------------------------------------------------------ extensão
def test_tipo_novo_so_precisa_do_registro():
    novo = TipoEntidade(chave="oficina_teste", prefixo="OFTST", rotulo="Oficina", cor=("#123456", "#654321"),
                        icone="predio", campos=(Campo("nome", "Nome", True, primario=True),))
    try:
        tipos.registrar(novo)
        assert tipos.tipo_do_id("OFTST_X").chave == "oficina_teste"
        payload = tipos.payload_tipos({"oficina_teste"})
        assert payload[0]["rotulo"] == "Oficina" and payload[0]["cor"]["bg"] == "#123456"
        assert payload[0]["icone"].startswith("data:image/svg+xml")
    finally:
        tipos.REGISTRO.pop("oficina_teste", None)
        tipos._POR_PREFIXO.pop("OFTST", None)


def test_interface_nao_tem_tipos_fixos():
    """Filtros do grafo e da sidebar saem do registro: nada de listas fixas de tipos."""
    html = (RAIZ / "componente_grafo" / "index.html").read_text(encoding="utf-8")
    assert "flt-cpf" not in html and "['cpf', 'telefone', 'placa'" not in html
    sidebar = (RAIZ / "lcfo_ui" / "sidebar.py").read_text(encoding="utf-8")
    assert '["TODOS", "CPF", "TELEFONE", "PLACA"]' not in sidebar and "'Titular (CPF)', 'Telefone', 'Placa'" not in sidebar
    assert not re.search(r'startswith\("(CPF|TEL|PLACA)_"\)', sidebar)


def test_prefixo_repetido_e_recusado():
    with pytest.raises(ValueError):
        tipos.registrar(TipoEntidade(chave="outro", prefixo="CPF", rotulo="x", cor=("#000", "#000"), icone="pessoa"))


def test_sugestoes_de_vinculo_por_par():
    assert "proprietário" in tipos.sugestoes_vinculo("placa", "cpf")
    assert "cônjuge" in tipos.sugestoes_vinculo("cpf", "cpf")
    assert "vizinhos" in tipos.sugestoes_vinculo("pet", "placa")
