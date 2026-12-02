"""
tools/gerar_banco_demo.py: banco de demonstração 100% fictício.

Gera um banco pequeno numa pasta temporária (processo à parte, com LCFO_DB_PATH apontando para
ela) e confere o conteúdo, a marca de demonstração, as recusas de segurança e que nada do
ambiente vaza para o banco: nem o usuário do Windows, nem caminhos de pasta, nem os caminhos de
rede configurados no database.py. As mensagens de falha citam só a tabela, nunca o valor.
"""

from __future__ import annotations

import getpass
import hashlib
import os
import re
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

import database
from lcfo_dominio.tipos import cnpj_valido, cpf_valido

RAIZ = Path(__file__).resolve().parent.parent
FERRAMENTA = RAIZ / "tools" / "gerar_banco_demo.py"


def _rodar(destino: Path, *args: str) -> subprocess.CompletedProcess:
    env = dict(os.environ, LCFO_DB_PATH=str(destino), PYTHONIOENCODING="utf-8")
    return subprocess.run([sys.executable, str(FERRAMENTA), *args], capture_output=True, text=True,
                          encoding="utf-8", env=env, timeout=300)


@pytest.fixture(scope="module")
def banco(tmp_path_factory):
    destino = tmp_path_factory.mktemp("demo") / "banco_demo.db"
    r = _rodar(destino, "--meses", "3", "--linhas-por-mes", "200")
    assert r.returncode == 0, r.stdout + r.stderr
    con = sqlite3.connect(destino)
    yield destino, con
    con.close()


def _um(con, sql):
    return con.execute(sql).fetchone()[0]


def test_conteudo_minimo(banco):
    _, con = banco
    assert _um(con, "SELECT valor FROM demo_meta WHERE chave = 'origem'") == "LCFO_DEMO_FICTICIO"
    assert _um(con, "SELECT COUNT(*) FROM assistencias") > 0
    assert _um(con, "SELECT COUNT(*) FROM criacoes_diarias") > 0
    assert _um(con, "SELECT COUNT(*) FROM casos_investigacao") == 2
    assert _um(con, "SELECT COUNT(*) FROM caso_sketches") == 2
    assert _um(con, "SELECT COUNT(*) FROM sketch_vinculos WHERE origem = 'manual' AND removido_em IS NULL") >= 1
    assert _um(con, "SELECT COUNT(*) FROM sketch_entidades WHERE motivo_remocao = 'erro de digitação'") == 1  # lixeira
    assert _um(con, "SELECT COUNT(*) FROM sketch_entidades WHERE fundida_em IS NOT NULL") == 2             # fusão
    assert _um(con, "SELECT COUNT(*) FROM sketch_execucoes WHERE estado = 'concluida'") == 1                # pivô
    assert _um(con, "SELECT COUNT(*) FROM sketch_entidades WHERE origem = 'pivo'") > 0
    assert _um(con, "SELECT COUNT(*) FROM casos_historico_pareceres WHERE parecer LIKE '%lcfo-mencao%'") == 1
    assert _um(con, "SELECT COUNT(*) FROM parecer_mencoes") >= 3
    assert _um(con, "SELECT COUNT(*) FROM cidades_risco") == 1


def test_documentos_hub_e_deslocamento(banco):
    _, con = banco
    docs = [r[0] for r in con.execute("SELECT DISTINCT cpf FROM assistencias WHERE cpf != ''")]
    assert docs and all((len(d) == 11 and cpf_valido(d)) or (len(d) == 14 and cnpj_valido(d)) for d in docs)
    assert sum(1 for d in docs if len(d) == 14) == 1
    assert _um(con, "SELECT MAX(n) FROM (SELECT COUNT(DISTINCT cidade || uf) n FROM assistencias GROUP BY telefone)") >= 15
    assert _um(con, """SELECT COUNT(*) FROM (SELECT placa, substr(data, 1, 10) d FROM assistencias WHERE placa != ''
                       GROUP BY placa, d HAVING COUNT(DISTINCT uf) > 1)""") >= 1


def test_nomes_marcados_e_autor_fixo(banco):
    _, con = banco
    assert _um(con, "SELECT COUNT(*) FROM assistencias WHERE titular NOT LIKE '%FICT%'") == 0
    assert _um(con, "SELECT COUNT(*) FROM criacoes_diarias WHERE titular NOT LIKE '%FICT%'") == 0
    assert {r[0] for r in con.execute("SELECT DISTINCT quem FROM sketch_eventos")} == {"demo"}
    assert {r[0] for r in con.execute("SELECT DISTINCT criado_por FROM sketch_entidades")} == {"demo"}


def test_nada_do_ambiente_vaza_para_o_banco(banco):
    _, con = banco
    proibidos = []
    usuario = getpass.getuser()
    if usuario and usuario.lower() != "demo" and len(usuario) >= 3:
        proibidos.append(usuario.lower())
    for nome in dir(database):                                   # caminhos de rede e pastas configurados
        if nome.startswith(("CAMINHO_", "PASTA_")):
            proibidos.append(str(getattr(database, nome)).lower())
    caminho = re.compile(r"[A-Za-z]:[\/]|\\\\")
    tabelas_com_vazamento = set()
    for (tabela,) in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall():
        for linha in con.execute(f"SELECT * FROM [{tabela}]"):
            for v in linha:
                if isinstance(v, str) and (caminho.search(v) or any(p in v.lower() for p in proibidos)):
                    tabelas_com_vazamento.add(tabela)
    assert not tabelas_com_vazamento, f"valores do ambiente gravados nas tabelas: {sorted(tabelas_com_vazamento)}"


def test_recusa_banco_existente_que_nao_e_demo(tmp_path):
    alheio = tmp_path / "qualquer.db"
    con = sqlite3.connect(alheio)
    con.execute("CREATE TABLE assistencias (cpf TEXT)")
    con.commit()
    con.close()
    antes = hashlib.sha256(alheio.read_bytes()).hexdigest()
    r = _rodar(alheio, "--meses", "1", "--linhas-por-mes", "50")
    assert r.returncode == 2 and "recusado" in r.stdout
    assert hashlib.sha256(alheio.read_bytes()).hexdigest() == antes


def test_recusa_destino_chamado_banco_fraudes(tmp_path):
    alvo = tmp_path / "banco_fraudes.db"
    r = _rodar(alvo, "--meses", "1", "--linhas-por-mes", "50")
    assert r.returncode == 2 and "recusado" in r.stdout
    assert not alvo.exists()


def test_regera_sobre_um_banco_demo(tmp_path):
    destino = tmp_path / "banco_demo.db"
    for _ in range(2):                       # a segunda vez substitui o banco marcado como demonstração
        r = _rodar(destino, "--meses", "1", "--linhas-por-mes", "50")
        assert r.returncode == 0, r.stdout + r.stderr
