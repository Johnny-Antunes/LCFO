"""
tools/listar_servicos.py: só leitura, sem identificadores, com as mesmas regras de modalidade do app.
"""

from __future__ import annotations

import hashlib
import os
import re
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from anomalias_engine import classificar_modalidade

RAIZ = Path(__file__).resolve().parent.parent
FERRAMENTA = RAIZ / "tools" / "listar_servicos.py"
sys.path.insert(0, str(RAIZ / "tools"))
import listar_servicos  # noqa: E402

SERVICOS = [("REBOQUE", 5), ("ATENDIMENTO VETERINARIO", 4), ("ELETRICISTA", 3), ("CONSULTA DE COBERTURA", 3),
            ("ATENDIMENTO MEDICO 98765432100", 3), ("TEXTO LIVRE RARO 52998224725", 1)]


@pytest.fixture
def banco(tmp_path):
    caminho = tmp_path / "base.db"
    con = sqlite3.connect(caminho)
    con.execute("CREATE TABLE criacoes_diarias (id INTEGER PRIMARY KEY, servico TEXT, cpf TEXT, telefone TEXT, "
                "placa TEXT, titular TEXT, cidade TEXT)")
    for servico, n in SERVICOS:
        for i in range(n):
            con.execute("INSERT INTO criacoes_diarias (servico, cpf, telefone, placa, titular, cidade) VALUES (?,?,?,?,?,?)",
                        (servico, "11144477735", "11987650000", "FIC1A23", "PESSOA FICTÍCIA", "CIDADE FICTICIA"))
    con.commit()
    con.close()
    return caminho


def _rodar(caminho: Path, *args):
    env = dict(os.environ, LCFO_DB_PATH=str(caminho), PYTHONIOENCODING="utf-8")
    return subprocess.run([sys.executable, str(FERRAMENTA), *args], capture_output=True, text=True,
                          encoding="utf-8", env=env, timeout=60)


def test_lista_com_modalidade_e_nao_altera_o_banco(banco):
    antes = hashlib.sha256(banco.read_bytes()).hexdigest()
    r = _rodar(banco)
    assert r.returncode == 0, r.stdout + r.stderr
    linhas = {re.sub(r"\s+", " ", ln.strip()) for ln in r.stdout.splitlines()}
    assert "5 auto sim REBOQUE" in linhas
    assert "4 pet sim ATENDIMENTO VETERINARIO" in linhas
    assert "3 residencial sim ELETRICISTA" in linhas
    assert "3 auto não (excluído) CONSULTA DE COBERTURA" in linhas
    assert "3 auto sim ATENDIMENTO MEDICO #" in linhas          # dígitos mascarados
    assert "TEXTO LIVRE RARO" not in r.stdout                  # menos de 3 ocorrências: oculto
    assert "1 nome(s) com menos de 3 ocorrências ocultado(s)" in r.stdout
    assert hashlib.sha256(banco.read_bytes()).hexdigest() == antes


def test_saida_sem_identificadores(banco):
    saida = _rodar(banco).stdout
    assert not re.search(r"\d{10,}", saida)
    for proibido in ("11144477735", "11987650000", "FIC1A23", "PESSOA", "CIDADE FICTICIA"):
        assert proibido not in saida


def test_banco_inexistente_nao_e_criado(tmp_path):
    alvo = tmp_path / "nao_existe.db"
    r = _rodar(alvo)
    assert r.returncode == 2 and not alvo.exists()


def test_regras_iguais_as_do_app():
    amostras = ["REBOQUE", "TRANSPORTE PET", "ATENDIMENTO VETERINÁRIO", "CHAVEIRO RESIDENCIAL", "REPARO HIDRAULICO",
                "ELÉTRICA", "DESENTUPIMENTO", "ASSISTENCIA MEDICA", "", None]
    for s in amostras:
        assert listar_servicos.modalidade(s) == classificar_modalidade(s), s


def test_nao_importa_database():
    fonte = FERRAMENTA.read_text(encoding="utf-8")
    assert "import database" not in fonte and "from database" not in fonte
    assert "mode=ro" in fonte
