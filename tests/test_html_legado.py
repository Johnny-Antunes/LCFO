"""
HTML legado do graph_engine (obter_vis_js_local / gerar_html_grafo, usadas só por appv3.py):
Zero-CDN mesmo no caminho antigo — o vis-network vem embutido do arquivo vendorizado e, sem ele,
sai um aviso visível em vez de um link externo.
"""

from __future__ import annotations

import inspect
import re
from pathlib import Path

import graph_engine

RAIZ = Path(__file__).resolve().parent.parent


def test_com_o_arquivo_embute_o_vis_sem_src():
    html = graph_engine.obter_vis_js_local()
    # nenhuma tag <script> com atributo src (o código do vis tem "img.src=" internamente: não é tag)
    assert html.startswith("<script") and not re.search(r"<script\b[^>]*\bsrc\s*=", html, re.I)
    assert len(html.encode("utf-8")) > 600 * 1024                    # o vis-network inteiro, embutido
    assert "@version 9.1.9" in html


def test_sem_o_arquivo_devolve_aviso_e_nenhum_link(monkeypatch, tmp_path):
    monkeypatch.setattr(graph_engine, "CAMINHO_VIS_JS", tmp_path / "nao_existe.js")
    html = graph_engine.obter_vis_js_local()
    assert "vis-network.min.js não encontrado em componente_grafo/" in html
    assert "http://" not in html and "https://" not in html


def test_gerar_html_grafo_usa_o_vis_embutido():
    html = graph_engine.gerar_html_grafo("[]", "[]")
    assert "@version 9.1.9" in html and "cdnjs" not in html


def test_assinaturas_que_o_appv3_usa_continuam():
    assert list(inspect.signature(graph_engine.obter_vis_js_local).parameters) == []
    assert list(inspect.signature(graph_engine.gerar_html_grafo).parameters) == [
        "vis_nodes_json", "vis_edges_json", "base_font_size", "hub_id", "target_node_id", "layout_ativo", "espacamento", "tema"]
    chamada = re.search(r"gerar_html_grafo\((.*?)\)\n", (RAIZ / "appv3.py").read_text(encoding="utf-8"), re.S).group(1)
    for kw in ("vis_nodes_json", "vis_edges_json", "base_font_size", "hub_id", "target_node_id", "layout_ativo", "espacamento"):
        assert f"{kw}=" in chamada
