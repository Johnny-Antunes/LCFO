"""
Assets vendorizados conferem com lib/MANIFESTO.json (tools/verificar_assets.py).
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "tools"))

import verificar_assets  # noqa: E402


def test_todos_os_assets_conferem():
    ruins = [r for r in verificar_assets.verificar() if r[0] != "OK"]
    assert not ruins, "\n".join(f"{s} {c} {d}" for s, c, d in ruins)


def test_vis_network_ativo_e_a_versao_referenciada():
    m = {a["caminho"]: a for a in json.loads((RAIZ / "lib" / "MANIFESTO.json").read_text(encoding="utf-8"))["arquivos"]}
    vis = m["componente_grafo/vis-network.min.js"]
    cabecalho = (RAIZ / vis["caminho"]).read_text(encoding="utf-8", errors="replace")[:600]
    assert vis["versao"] == "9.1.9" and "@version 9.1.9" in cabecalho


def test_ferramenta_roda_offline_e_sai_com_zero():
    r = subprocess.run([sys.executable, str(RAIZ / "tools" / "verificar_assets.py")], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "DIVERGE" not in r.stdout and "AUSENTE" not in r.stdout


def test_divergencia_e_detectada(tmp_path, monkeypatch):
    falso = tmp_path / "MANIFESTO.json"
    falso.write_text(json.dumps({"arquivos": [{"caminho": "componente_grafo/vis-network.min.js", "sha256": "0" * 64}]}),
                     encoding="utf-8")
    monkeypatch.setattr(verificar_assets, "MANIFESTO", falso)
    assert verificar_assets.verificar()[0][0] == "DIVERGE"
