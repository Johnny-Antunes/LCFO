"""
Anti-deriva da documentação: todo caminho citado nos documentos do projeto (entre crases, ou como
argumento depois de "python ") precisa existir no repositório, a partir da raiz ou da pasta do
próprio documento (o README_ARQUITETURA.md de lcfo_ui/ cita "pagina.py", por exemplo).

Conta como caminho um trecho sem espaços feito só de letras, dígitos, "_", "-", "." e "/" que
tenha "/" ou termine numa extensão conhecida. Ficam de fora curingas (*.db), marcadores
(tests/test_<nome>.py), classes CSS (bg-[#18181A]/90) e nomes de funções.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
DOCUMENTOS = [
    "CLAUDE.md", "README.md",
    "docs/LCFO_CONTEXTO_GERAL.md", "docs/GUIA_DE_ENTRADA.md", "docs/DECISOES.md", "docs/CODIGO_LEGADO.md",
    "docs/ESTADO_ESPECIFICACAO.md", "docs/ROADMAP.md", "docs/REGRAS_DE_RISCO.md", "docs/MODALIDADES_E_SERVICOS.md",
    "lcfo_ui/README_ARQUITETURA.md", "lib/LEIAME.md",
]
EXTENSOES = {"py", "js", "json", "md", "html", "css", "txt", "toml", "ini", "cfg", "yml", "yaml"}
_CANDIDATO = re.compile(r"^[\w.\-/]+$")


def _parece_caminho(trecho: str) -> bool:
    if not _CANDIDATO.match(trecho) or trecho.startswith("-"):
        return False
    if "/" in trecho:
        return True
    if trecho.startswith(".git"):          # .gitattributes, .gitignore
        return True
    return "." in trecho and trecho.rsplit(".", 1)[1].lower() in EXTENSOES


def caminhos_citados(texto: str) -> set[str]:
    achados = set()
    for trecho in re.findall(r"`([^`\n]+)`", texto):
        if _parece_caminho(trecho.strip()):
            achados.add(trecho.strip())
    for args in re.findall(r"\bpython\s+([^`\n]+)", texto):
        for token in args.split():
            token = token.rstrip(".,;:)")
            if _parece_caminho(token):
                achados.add(token)
    return achados


@pytest.mark.parametrize("documento", DOCUMENTOS)
def test_caminhos_citados_existem(documento):
    texto = (RAIZ / documento).read_text(encoding="utf-8")
    citados = caminhos_citados(texto)
    assert citados, f"{documento}: nenhum caminho reconhecido (o extrator quebrou?)"
    pasta_doc = (RAIZ / documento).parent
    faltando = sorted(c for c in citados
                      if not ((RAIZ / c.rstrip("/")).exists() or (pasta_doc / c.rstrip("/")).exists()))
    assert not faltando, f"{documento} cita caminhos inexistentes: {faltando}"


def test_extrator_reconhece_e_ignora_o_que_deve():
    texto = ("`database.py` `lcfo_ui/telas/` `*.db` `tests/test_<nome>.py` `bg-[#18181A]/90` "
             "`h-screen overflow-hidden` `run.io_bound` `#FF7300` `.gitattributes`\n"
             "rode python tools/verificar_assets.py e python -m pytest -q\n")
    assert caminhos_citados(texto) == {"database.py", "lcfo_ui/telas/", ".gitattributes", "tools/verificar_assets.py"}


def test_caminho_inexistente_e_pego():
    assert "nao_existe/arquivo.py" in caminhos_citados("veja `nao_existe/arquivo.py`")


@pytest.mark.parametrize("documento", DOCUMENTOS)
def test_sem_caracteres_de_controle(documento):
    """Um "\\b" ou "\\a" mal escapado vira caractere invisível e some do caminho (ex.: demo\\banco_demo.db)."""
    texto = (RAIZ / documento).read_text(encoding="utf-8")
    ruins = sorted({hex(ord(c)) for c in texto if ord(c) < 32 and c not in "\n\r\t"})
    assert not ruins, f"{documento} tem caracteres de controle: {ruins}"
