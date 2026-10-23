"""
Guarda Zero-CDN: o app roda em rede corporativa sem internet. Nenhum recurso externo (script, CSS,
fonte, ícone, imagem, fetch) pode ser referenciado pelos componentes nem pelo código da interface.

Varre componente_*/**/*.{html,js,css}, lcfo_ui/**/*.py, lcfo_dominio/**/*.py e graph_engine.py.
Ignora comentários e o namespace http://www.w3.org/ (atributo xmlns de SVG, não é requisição).
Arquivos de terceiros vendorizados (listados em lib/MANIFESTO.json) ficam de fora: a integridade
deles é conferida por hash (tests/test_assets_vendorizados.py) e a ausência de requisições externas
pelo teste de navegador (tests/test_grafo_navegador.py).
"""

from __future__ import annotations

import io
import json
import re
import tokenize
from pathlib import Path
from typing import Iterator, List, Tuple

RAIZ = Path(__file__).resolve().parent.parent
URL = re.compile(r"https?://[^\s\"'`)<>\\]+", re.I)
PERMITIDAS = ("http://www.w3.org/", "https://www.w3.org/")


def vendorizados() -> set:
    manifesto = RAIZ / "lib" / "MANIFESTO.json"
    if not manifesto.exists():
        return {"componente_grafo/vis-network.min.js"}
    return {a["caminho"] for a in json.loads(manifesto.read_text(encoding="utf-8"))["arquivos"]}


def arquivos() -> Iterator[Path]:
    for pasta in sorted(RAIZ.glob("componente_*")):
        for ext in ("html", "js", "css"):
            yield from sorted(p for p in pasta.rglob(f"*.{ext}") if "_payloads" not in p.parts)
    for pasta in ("lcfo_ui", "lcfo_dominio"):
        yield from sorted((RAIZ / pasta).rglob("*.py"))
    yield RAIZ / "graph_engine.py"


def _apagar(m: re.Match) -> str:
    return re.sub(r"[^\n]", " ", m.group(0))          # preserva as quebras de linha (números de linha)


def _urls_web(texto: str) -> List[Tuple[int, str]]:
    """HTML/JS/CSS: tira comentários de bloco (/* */ e <!-- -->) e de linha (// fora de '://')."""
    texto = re.sub(r"/\*.*?\*/", _apagar, texto, flags=re.S)
    texto = re.sub(r"<!--.*?-->", _apagar, texto, flags=re.S)
    out = []
    for n, linha in enumerate(texto.splitlines(), 1):
        for m in URL.finditer(linha):
            antes = linha[:m.start()]
            if re.search(r"(^|[^:\"'`])//", antes):         # depois de um // de comentário
                continue
            out.append((n, m.group(0)))
    return out


def _urls_python(texto: str) -> List[Tuple[int, str]]:
    """Python: comentários (#) saem pelo tokenize; strings (inclusive HTML embutido) são varridas."""
    out = []
    for tok in tokenize.generate_tokens(io.StringIO(texto).readline):
        if tok.type == tokenize.COMMENT:
            continue
        for i, linha in enumerate(tok.string.splitlines()):
            for m in URL.finditer(linha):
                out.append((tok.start[0] + i, m.group(0)))
    return out


def violacoes() -> List[str]:
    fora = vendorizados()
    achados = []
    for p in arquivos():
        rel = p.relative_to(RAIZ).as_posix()
        if rel in fora or not p.exists():
            continue
        texto = p.read_text(encoding="utf-8", errors="replace")
        for n, url in (_urls_python(texto) if p.suffix == ".py" else _urls_web(texto)):
            if not url.startswith(PERMITIDAS):
                achados.append(f"{rel}:{n}:{url}")
    return achados


def test_nenhum_recurso_externo_no_app():
    achados = violacoes()
    assert not achados, "Recursos externos (Zero-CDN):\n" + "\n".join(achados)


def test_detector_ignora_comentarios_e_xmlns():
    web = "/* https://a.com */\n<!-- https://b.com -->\nconst x = 1; // https://c.com\n<svg xmlns=\"http://www.w3.org/2000/svg\">\n<script src=\"https://d.com/x.js\">"
    assert [u for _, u in _urls_web(web) if not u.startswith(PERMITIDAS)] == ["https://d.com/x.js"]
    py = "# https://a.com\nx = 'https://b.com'\n"
    assert [u for _, u in _urls_python(py)] == ["https://b.com"]
