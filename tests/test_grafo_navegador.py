"""
Grafo no navegador, sem internet (Zero-CDN).

Serve componente_grafo/ por um servidor estático local, abre o index.html num Chromium headless
(Playwright), entrega um payload e confere que a rede foi criada com o número de nós esperado.
Toda requisição a host que não seja 127.0.0.1 é registrada e ABORTADA (nada sai para a internet).
Com o arquivo local funcionando, não pode haver nenhuma. Sem ele, a única aceita é o plano B do
vis-network na CDN fixada; quando o teste simula "CDN no ar", a resposta é o próprio arquivo local.
Pula sozinho onde o Playwright não estiver instalado (ver requirements-dev.txt).
"""

from __future__ import annotations

import functools
import http.server
import json
import threading
from pathlib import Path
from urllib.parse import urlparse

import pytest

sync_api = pytest.importorskip("playwright.sync_api")

PASTA = Path(__file__).resolve().parent.parent / "componente_grafo"
VIS_CDN = "https://cdnjs.cloudflare.com/ajax/libs/vis-network/9.1.9/standalone/umd/vis-network.min.js"
PAYLOAD_MINIMO = {
    "nodes": [{"id": f"N{i}", "label": f"N{i}", "tipo": "cpf", "x": i * 120, "y": 0} for i in range(3)],
    "edges": [{"id": "e1", "from": "N0", "to": "N1"}, {"id": "e2", "from": "N1", "to": "N2"}],
    "hub_id": "N0", "layout_ativo": "organico", "base_font_size": 11,
}


def _payload():
    """O menor payload real de componente_grafo/_payloads/ (pasta ignorada pelo git), ou o mínimo."""
    candidatos = []
    for p in sorted((PASTA / "_payloads").glob("*.json")) if (PASTA / "_payloads").exists() else []:
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        if isinstance(d, dict) and d.get("nodes"):
            candidatos.append((len(d["nodes"]), p.name, d))
    if candidatos:
        _, nome, d = min(candidatos, key=lambda c: c[0])
        return nome, d
    return "payload mínimo (3 nós)", PAYLOAD_MINIMO


class _Silencioso(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


@pytest.fixture(scope="module")
def servidor():
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(_Silencioso, directory=str(PASTA)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


@pytest.fixture(scope="module")
def navegador():
    with sync_api.sync_playwright() as pw:
        try:
            b = pw.chromium.launch()
        except Exception as e:                       # chromium não baixado: python -m playwright install chromium
            pytest.skip(f"Chromium do Playwright indisponível: {e}")
        yield b
        b.close()


def _abrir(navegador, servidor, payload, bloquear_vis=False, cdn_no_ar=False):
    externas, erros = [], []
    page = navegador.new_page()

    def rota(route):
        url = route.request.url
        host = urlparse(url).hostname
        if host not in ("127.0.0.1",) and not url.startswith(("data:", "blob:")):
            externas.append(url)
            if cdn_no_ar and url == VIS_CDN:               # simula a CDN respondendo, sem internet
                return route.fulfill(status=200, content_type="application/javascript",
                                     body=(PASTA / "vis-network.min.js").read_bytes())
            return route.abort()
        if bloquear_vis and url.endswith("/vis-network.min.js"):
            return route.fulfill(status=404, body="")
        if url.endswith("/__payload_teste.json"):
            return route.fulfill(status=200, content_type="application/json", body=json.dumps(payload))
        return route.continue_()

    page.route("**/*", rota)
    page.on("pageerror", lambda e: erros.append(str(e)))
    page.goto(f"{servidor}/index.html", wait_until="load")
    return page, externas, erros


def test_grafo_carrega_offline_com_os_nos_do_payload(navegador, servidor):
    nome, payload = _payload()
    page, externas, erros = _abrir(navegador, servidor, payload)
    try:
        assert page.evaluate("typeof vis !== 'undefined' && vis.Network !== undefined"), "vis-network local não carregou"
        assert page.evaluate("document.querySelector('script[src*=\"vis-network\"]').getAttribute('src')") == "vis-network.min.js"
        page.evaluate("window.postMessage({type: 'streamlit:render_url', url: '__payload_teste.json'}, '*')")
        page.wait_for_function("typeof network !== 'undefined' && network !== null && nodesDataSet.length > 0", timeout=30000)
        assert page.evaluate("nodesDataSet.length") == len(payload["nodes"]), nome
        assert page.locator("#aviso-vis-ausente").count() == 0
        assert not externas, "Requisições externas (bloqueadas):\n" + "\n".join(externas)
        assert not [e for e in erros if "vis" in e.lower()], erros
    finally:
        page.close()


def _carregar_payload(page, payload):
    page.evaluate("window.postMessage({type: 'streamlit:render_url', url: '__payload_teste.json'}, '*')")
    page.wait_for_function("typeof network !== 'undefined' && network !== null && nodesDataSet.length > 0", timeout=30000)
    assert page.evaluate("nodesDataSet.length") == len(payload["nodes"])


def test_sem_vis_local_usa_a_cdn_fixada(navegador, servidor):
    page, externas, _ = _abrir(navegador, servidor, PAYLOAD_MINIMO, bloquear_vis=True, cdn_no_ar=True)
    try:
        assert page.evaluate("typeof vis !== 'undefined' && vis.Network !== undefined"), "plano B da CDN não carregou"
        _carregar_payload(page, PAYLOAD_MINIMO)
        assert page.locator("#aviso-vis-ausente").count() == 0
        assert externas == [VIS_CDN]                                   # só a CDN fixada, uma vez
    finally:
        page.close()


def test_sem_vis_local_e_sem_cdn_mostra_aviso_com_os_dois_enderecos(navegador, servidor):
    page, externas, _ = _abrir(navegador, servidor, PAYLOAD_MINIMO, bloquear_vis=True)
    try:
        aviso = page.locator("#aviso-vis-ausente")
        aviso.wait_for(state="visible", timeout=10000)
        assert aviso.inner_text().splitlines() == [
            "vis-network não encontrado.",
            f"Arquivo local falhou: {servidor}/vis-network.min.js",
            f"CDN falhou: {VIS_CDN}",
        ]
        assert externas == [VIS_CDN]                                   # nenhuma outra URL externa
    finally:
        page.close()
