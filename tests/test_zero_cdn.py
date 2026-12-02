"""
Guarda Zero-CDN: o app roda em rede corporativa sem internet. Nenhum recurso externo (script, CSS,
fonte, ícone, imagem, fetch) pode ser referenciado pelos componentes nem pelo código da interface.

Varre componente_*/**/*.{html,js,css}, lcfo_ui/**/*.py, lcfo_dominio/**/*.py e graph_engine.py.
Ignora comentários e o namespace http://www.w3.org/ (atributo xmlns de SVG, não é requisição).
Arquivos de terceiros vendorizados (listados em lib/MANIFESTO.json) ficam de fora: a integridade
deles é conferida por hash (tests/test_assets_vendorizados.py) e as requisições externas pelo teste
de navegador (tests/test_grafo_navegador.py).

Exceção única: o plano B do vis-network no grafo (FALLBACK_PERMITIDO), usado só quando o arquivo
local falha. Qualquer outra URL externa, em qualquer arquivo, continua reprovando.
"""

from __future__ import annotations

import io
import json
import re
import sys
import tokenize
from pathlib import Path
from typing import Iterator, List, Tuple

RAIZ = Path(__file__).resolve().parent.parent
URL = re.compile(r"https?://[^\s\"'`)<>\\]+", re.I)
PERMITIDAS = ("http://www.w3.org/", "https://www.w3.org/")

# Lista explícita de fallbacks de CDN aceitos: {arquivo: {URL exata}}. Só entra aqui o plano B do
# vis-network: a mesma versão do arquivo local (lib/MANIFESTO.json), fixada no caminho, nunca "latest".
# Carregado por componente_grafo/index.html apenas se o arquivo local não definir `vis`.
FALLBACK_PERMITIDO = {
    "componente_grafo/index.html": {
        "https://cdnjs.cloudflare.com/ajax/libs/vis-network/9.1.9/standalone/umd/vis-network.min.js",
    },
}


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
            if url.startswith(PERMITIDAS) or url in FALLBACK_PERMITIDO.get(rel, ()):
                continue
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


def test_fallback_do_vis_e_unico_fixado_e_igual_ao_local():
    vis_local = next(a for a in json.loads((RAIZ / "lib" / "MANIFESTO.json").read_text(encoding="utf-8"))["arquivos"]
                     if a["caminho"] == "componente_grafo/vis-network.min.js")
    (url,) = FALLBACK_PERMITIDO["componente_grafo/index.html"]
    assert f"/vis-network/{vis_local['versao']}/" in url and "latest" not in url
    html = (RAIZ / "componente_grafo" / "index.html").read_text(encoding="utf-8")
    assert [u for _, u in _urls_web(html)] == [url]                   # uma única URL externa no grafo
    assert html.index('src="vis-network.min.js"') < html.index(url)   # o local vem primeiro


def test_url_de_fallback_em_outro_arquivo_continua_reprovando(monkeypatch, tmp_path):
    falso = tmp_path / "componente_teste" / "x.html"
    falso.parent.mkdir()
    (url,) = FALLBACK_PERMITIDO["componente_grafo/index.html"]
    falso.write_text(f'<script src="{url}"></script>', encoding="utf-8")
    monkeypatch.setattr(sys.modules[__name__], "RAIZ", tmp_path)
    monkeypatch.setattr(sys.modules[__name__], "vendorizados", lambda: set())
    assert violacoes() == [f"componente_teste/x.html:1:{url}"]
