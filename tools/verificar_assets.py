"""
Confere os arquivos vendorizados contra lib/MANIFESTO.json (Zero-CDN).

Somente leitura, offline, só biblioteca padrão. Recalcula o SHA-256 de cada arquivo e imprime
OK, DIVERGE ou AUSENTE. Arquivos com "normalizar_eol": true (legados de lib/) têm o hash do
conteúdo com quebras de linha LF, para não depender do core.autocrlf do git.

Uso:
    python tools/verificar_assets.py          # sai com código 1 se algo divergir ou faltar
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import List, Tuple

RAIZ = Path(__file__).resolve().parent.parent
MANIFESTO = RAIZ / "lib" / "MANIFESTO.json"


def sha256(caminho: Path, normalizar_eol: bool) -> str:
    dados = caminho.read_bytes()
    if normalizar_eol:
        dados = dados.replace(b"\r\n", b"\n")
    return hashlib.sha256(dados).hexdigest()


def verificar() -> List[Tuple[str, str, str]]:
    """[(situação, caminho, detalhe)] para cada arquivo do manifesto."""
    manifesto = json.loads(MANIFESTO.read_text(encoding="utf-8"))
    saida = []
    for a in manifesto["arquivos"]:
        p = RAIZ / a["caminho"]
        if not p.exists():
            saida.append(("AUSENTE", a["caminho"], ""))
            continue
        obtido = sha256(p, bool(a.get("normalizar_eol")))
        if obtido == a["sha256"]:
            saida.append(("OK", a["caminho"], f"{a.get('nome', '')} {a.get('versao', '')}".strip()))
        else:
            saida.append(("DIVERGE", a["caminho"], f"esperado {a['sha256'][:16]}…, obtido {obtido[:16]}…"))
    return saida


def main() -> int:
    resultado = verificar()
    for situacao, caminho, detalhe in resultado:
        print(f"{situacao:8s} {caminho}" + (f"  ({detalhe})" if detalhe else ""))
    ruins = [r for r in resultado if r[0] != "OK"]
    print(f"\n{len(resultado) - len(ruins)} de {len(resultado)} arquivo(s) conferem.")
    return 1 if ruins else 0


if __name__ == "__main__":
    sys.exit(main())
