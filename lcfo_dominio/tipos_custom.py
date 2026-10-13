"""
Tipos de entidade customizados por interface (item 13).

O analista cria um tipo (ex.: "Oficina") na tela Configurações, sem mexer em código. Condicional
pela própria especificação: só faz sentido quando clinica, endereco e pet (nativos do item 1)
não cobrem o caso.

Estados:
  - rascunho: editável e invisível no quick-add (não entra no registro);
  - publicado: entra no registro — quick-add, sidebar, filtros e legenda, sem reiniciar;
  - arquivado: continua no registro para desenhar as entidades existentes, mas não aceita novas.

Integridade:
  - chave em minúsculas e única; prefixo de 2 a 5 letras maiúsculas, único entre nativos e
    customizados (colisão com CPF, ASS etc. é recusada);
  - exatamente um campo primário; depois de publicado e com entidades, nem o campo primário nem
    o prefixo mudam (formam a identidade);
  - campos podem ser acrescentados; remover arquiva o campo (os valores ficam no JSON da entidade);
  - toda mudança gera nova versão e checksum; a entidade guarda a versao_tipo com que foi criada;
  - a detecção é uma regex opcional com confiança FIXA em 50: nunca vence um detector nativo;
  - a definição sai e entra como JSON (levar o tipo a outra instalação).
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import defaultdict
from datetime import datetime
from typing import Any, Dict, List, Optional

import database
from lcfo_dominio import tipos
from lcfo_dominio.icones import FORMAS, PICTOGRAMAS
from lcfo_dominio.tipos import Campo, TipoEntidade

ESTADOS = ("rascunho", "publicado", "arquivado")
TIPOS_CAMPO = {"texto": "Texto", "numero": "Número", "data": "Data", "booleano": "Sim ou não", "lista": "Lista"}
CONFIANCA_DETECCAO = 50
FORMATO_EXPORTACAO = "lcfo-tipo/1"
FABRICA = set(tipos.REGISTRO)          # os nativos (registrados no import de tipos.py)
_RE_CHAVE = re.compile(r"^[a-z][a-z0-9_]{1,30}$")
_RE_PREFIXO = re.compile(r"^[A-Z]{2,5}$")
_CAMPOS_DEF = ("chave", "rotulo", "prefixo", "cor", "forma", "icone", "campos", "modelo_rotulo", "relacoes", "regex_deteccao")


def _paleta():
    from lcfo_dominio.sketch_repo import CORES_APARENCIA
    return CORES_APARENCIA


# ------------------------------------------------------------------ definição -> TipoEntidade
def _normalizador(primario: Dict[str, Any]):
    """Identidade: com máscara ou campo numérico, só os caracteres significativos (12.345... = 12345...);
    senão, texto canônico (maiúsculas, sem acento)."""
    if primario.get("mascara") or primario.get("tipo") == "numero":
        return lambda v: re.sub(r"[^0-9A-Za-z]", "", str(v)).upper()
    return tipos._texto_canonico


def _validador(primario: Dict[str, Any]):
    mascara, regex = primario.get("mascara") or "", primario.get("regex") or ""
    def validar(v: str) -> bool:
        if not v:
            return False
        if mascara and not tipos.casa_mascara(v, mascara):
            return False
        return not regex or bool(re.fullmatch(regex, v))
    return validar


def _formatador(primario: Dict[str, Any]):
    mascara = primario.get("mascara") or ""
    if not mascara:
        return lambda v: v
    def formatar(v: str) -> str:
        it, out = iter(v), []
        try:
            for m in mascara:
                out.append(next(it) if m in "09A" else m)
        except StopIteration:
            return v
        return "".join(out)
    return formatar


def _rotulador(modelo: str):
    if not modelo:
        return None
    def rotular(d: dict) -> str:
        r = modelo.format_map(defaultdict(str, {k: ("" if v is None else v) for k, v in d.items()})).strip()
        return re.sub(r"\(\s*\)", "", r).strip(" -·,")         # campo vazio não deixa "()" sobrando
    return rotular


def _detector(regex: str):
    if not regex:
        return lambda t: 0
    r = re.compile(regex, re.I)
    return lambda t: CONFIANCA_DETECCAO if r.fullmatch(str(t).strip()) else 0


def montar_tipo(d: Dict[str, Any], estado: str, versao: int) -> TipoEntidade:
    primario = next(c for c in d["campos"] if c.get("primario"))
    fundo, borda = _paleta().get(d.get("cor"), _paleta()["cinza"])
    campos = tuple(Campo(c["nome"], c.get("rotulo") or c["nome"], bool(c.get("obrigatorio")), c.get("tipo") or "texto",
                         bool(c.get("primario")), tuple(c.get("opcoes") or ()), c.get("regex") or "", c.get("mascara") or "",
                         bool(c.get("arquivado"))) for c in d["campos"])
    return TipoEntidade(
        chave=d["chave"], prefixo=d["prefixo"], rotulo=d["rotulo"], cor=(fundo, borda),
        icone=d.get("icone") if d.get("icone") in PICTOGRAMAS else "documento", campos=campos,
        normalizar=_normalizador(primario), validar=_validador(primario), detectar=_detector(d.get("regex_deteccao") or ""),
        formatar=_formatador(primario), rotulo_no=_rotulador(d.get("modelo_rotulo") or ""),
        relacoes=tuple(x.strip() for x in (d.get("relacoes") or "").split(",") if x.strip()),
        aceita_novas=(estado == "publicado"), versao=versao, customizado=True,
        contorno=d.get("forma") if d.get("forma") in FORMAS else "circulo")


def checksum(d: Dict[str, Any]) -> str:
    canon = json.dumps({k: d.get(k) for k in _CAMPOS_DEF}, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canon.encode("utf-8")).hexdigest()


def _limpa(d: Dict[str, Any]) -> Dict[str, Any]:
    campos = []
    for c in d.get("campos") or []:
        campos.append({"nome": str(c.get("nome") or "").strip(), "rotulo": str(c.get("rotulo") or c.get("nome") or "").strip(),
                       "tipo": c.get("tipo") if c.get("tipo") in TIPOS_CAMPO else "texto", "obrigatorio": bool(c.get("obrigatorio")),
                       "primario": bool(c.get("primario")), "regex": str(c.get("regex") or ""), "mascara": str(c.get("mascara") or ""),
                       "opcoes": [str(o).strip() for o in (c.get("opcoes") or []) if str(o).strip()], "arquivado": bool(c.get("arquivado"))})
    return {"chave": str(d.get("chave") or "").strip(), "rotulo": str(d.get("rotulo") or "").strip(),
            "prefixo": str(d.get("prefixo") or "").strip().upper(), "cor": d.get("cor") or "cinza", "forma": d.get("forma") or "circulo",
            "icone": d.get("icone") or "documento", "campos": campos, "modelo_rotulo": str(d.get("modelo_rotulo") or "").strip(),
            "relacoes": str(d.get("relacoes") or "").strip(), "regex_deteccao": str(d.get("regex_deteccao") or "").strip()}


# ------------------------------------------------------------------ validação
def validar_definicao(d: Dict[str, Any], atual: Optional[Dict[str, Any]] = None) -> List[str]:
    erros = []
    if not _RE_CHAVE.match(d["chave"]):
        erros.append("chave: minúsculas, dígitos e _, sem espaços, começando por letra (ex.: oficina)")
    if not _RE_PREFIXO.match(d["prefixo"]):
        erros.append("prefixo: 2 a 5 letras maiúsculas (ex.: OFC)")
    if not d["rotulo"]:
        erros.append("nome obrigatório")
    if d["cor"] not in _paleta():
        erros.append("cor fora da paleta")
    if d["forma"] not in FORMAS or d["icone"] not in PICTOGRAMAS:
        erros.append("forma ou ícone fora da lista")
    if d["chave"] in FABRICA:
        erros.append("chave já usada por um tipo nativo")
    if d["prefixo"] in {tipos.REGISTRO[k].prefixo for k in FABRICA if k in tipos.REGISTRO}:
        erros.append(f"prefixo {d['prefixo']} já usado por um tipo nativo")
    for outro in listar():
        if atual and outro["chave"] == atual["chave"]:
            continue
        if outro["chave"] == d["chave"]:
            erros.append("já existe um tipo customizado com essa chave")
        if outro["prefixo"] == d["prefixo"]:
            erros.append(f"prefixo {d['prefixo']} já usado por outro tipo customizado")
    ativos = [c for c in d["campos"] if not c["arquivado"]]
    if sum(1 for c in ativos if c["primario"]) != 1:
        erros.append("exatamente um campo primário (a identidade)")
    nomes = [c["nome"] for c in d["campos"]]
    if any(not re.fullmatch(r"[a-z][a-z0-9_]{0,40}", n) for n in nomes) or len(set(nomes)) != len(nomes):
        erros.append("nomes de campo: minúsculas, dígitos e _, únicos")
    for c in d["campos"]:
        if c["tipo"] == "lista" and not c["opcoes"]:
            erros.append(f"campo {c['nome']}: lista sem opções")
        if c["regex"]:
            try:
                re.compile(c["regex"])
            except re.error as e:
                erros.append(f"campo {c['nome']}: regex inválida ({e})")
    if d["regex_deteccao"]:
        try:
            re.compile(d["regex_deteccao"])
        except re.error as e:
            erros.append(f"detecção: regex inválida ({e})")
    if d["modelo_rotulo"]:
        usados = set(re.findall(r"\{(\w+)\}", d["modelo_rotulo"]))
        if usados - set(nomes) - {"valor"}:
            erros.append(f"modelo de rótulo cita campos inexistentes: {', '.join(sorted(usados - set(nomes) - {'valor'}))}")
    if atual and atual["estado"] != "rascunho" and em_uso(atual["chave"]):
        ant = atual["definicao"]
        prim_ant = next((c for c in ant["campos"] if c.get("primario")), {})
        prim_novo = next((c for c in d["campos"] if c["primario"]), {})
        if d["prefixo"] != ant["prefixo"]:
            erros.append("prefixo não pode mudar: o tipo publicado já tem entidades (mudaria os ids)")
        if d["chave"] != ant["chave"]:
            erros.append("chave não pode mudar: o tipo publicado já tem entidades")
        if {k: prim_ant.get(k) for k in ("nome", "tipo", "mascara", "regex")} != {k: prim_novo.get(k) for k in ("nome", "tipo", "mascara", "regex")}:
            erros.append("o campo primário não pode mudar: o tipo publicado já tem entidades")
    return erros


# ------------------------------------------------------------------ persistência
def _linha(r) -> Dict[str, Any]:
    d = json.loads(r["definicao_json"])
    return {"id": r["id"] or f"tc_{r['chave']}", "chave": r["chave"], "prefixo": r["prefixo"] or d.get("prefixo"),
            "rotulo": d.get("rotulo"), "estado": r["estado"] or "publicado", "versao": int(r["versao"] or 1),
            "checksum": r["checksum"] or checksum(d), "definicao": d, "criado_em": r["criado_em"], "criado_por": r["criado_por"]}


def listar(estado: Optional[str] = None) -> List[Dict[str, Any]]:
    conn = database.get_db_connection()
    try:
        rows = conn.execute("SELECT * FROM tipos_customizados ORDER BY criado_em").fetchall()
    finally:
        conn.close()
    out = [_linha(r) for r in rows]
    return [x for x in out if x["estado"] == estado] if estado else out


def obter(chave: str) -> Optional[Dict[str, Any]]:
    return next((x for x in listar() if x["chave"] == chave), None)


def em_uso(chave: str) -> int:
    conn = database.get_db_connection()
    try:
        return conn.execute("SELECT COUNT(*) FROM sketch_entidades WHERE tipo = ?", (chave,)).fetchone()[0]
    finally:
        conn.close()


def salvar(definicao: Dict[str, Any], usuario: str = "") -> Dict[str, Any]:
    """Cria (como rascunho) ou edita. Remover um campo de um tipo já publicado o arquiva."""
    d = _limpa(definicao)
    atual = obter(d["chave"])
    if atual and atual["estado"] != "rascunho":
        novos = {c["nome"] for c in d["campos"]}
        for c in atual["definicao"]["campos"]:                 # campo que sumiu vira arquivado (valores preservados)
            if c["nome"] not in novos:
                d["campos"].append({**c, "arquivado": True, "primario": False})
    erros = validar_definicao(d, atual)
    if erros:
        raise ValueError("; ".join(erros))
    cs = checksum(d)
    agora = datetime.now().isoformat(timespec="seconds")
    conn = database.get_db_connection()
    try:
        if atual is None:
            conn.execute("""INSERT INTO tipos_customizados (id, chave, prefixo, definicao_json, estado, versao, checksum, ativo,
                            criado_em, criado_por, atualizado_em) VALUES (?,?,?,?,'rascunho',1,?,1,?,?,?)""",
                         (f"tc_{d['chave']}", d["chave"], d["prefixo"], json.dumps(d, ensure_ascii=False), cs, agora, usuario, agora))
        elif cs != atual["checksum"]:                           # toda mudança: nova versão e checksum
            conn.execute("""UPDATE tipos_customizados SET prefixo = ?, definicao_json = ?, versao = versao + 1, checksum = ?,
                            atualizado_em = ? WHERE chave = ?""", (d["prefixo"], json.dumps(d, ensure_ascii=False), cs, agora, d["chave"]))
        conn.commit()
    finally:
        conn.close()
    registrar_todos()
    return obter(d["chave"])


def definir_estado(chave: str, estado: str) -> Dict[str, Any]:
    if estado not in ESTADOS:
        raise ValueError(f"estado inválido: {estado}")
    atual = obter(chave)
    if not atual:
        raise ValueError("tipo inexistente")
    if estado == "rascunho" and atual["estado"] != "rascunho" and em_uso(chave):
        raise ValueError("o tipo já tem entidades: não volta a rascunho (arquive se não quiser novas)")
    conn = database.get_db_connection()
    try:
        conn.execute("UPDATE tipos_customizados SET estado = ?, ativo = ?, atualizado_em = ? WHERE chave = ?",
                     (estado, int(estado != "rascunho"), datetime.now().isoformat(timespec="seconds"), chave))
        conn.commit()
    finally:
        conn.close()
    registrar_todos()
    return obter(chave)


def excluir(chave: str) -> None:
    n = em_uso(chave)
    if n:
        raise ValueError(f"o tipo tem {n} entidade(s) em sketches: arquive em vez de excluir")
    conn = database.get_db_connection()
    try:
        conn.execute("DELETE FROM tipos_customizados WHERE chave = ?", (chave,))
        conn.commit()
    finally:
        conn.close()
    registrar_todos()


# ------------------------------------------------------------------ exportar / importar
def exportar(chave: str) -> str:
    t = obter(chave)
    if not t:
        raise ValueError("tipo inexistente")
    return json.dumps({"formato": FORMATO_EXPORTACAO, "versao": t["versao"], "checksum": t["checksum"],
                       "definicao": t["definicao"]}, ensure_ascii=False, indent=2)


def importar(texto: str, usuario: str = "") -> Dict[str, Any]:
    """Recria o tipo a partir do JSON exportado (entra como rascunho; publicar é decisão de quem importa)."""
    try:
        pacote = json.loads(texto)
    except Exception as e:
        raise ValueError(f"JSON inválido: {e}")
    if pacote.get("formato") != FORMATO_EXPORTACAO or not isinstance(pacote.get("definicao"), dict):
        raise ValueError("arquivo não é uma definição de tipo do LCFO")
    d = _limpa(pacote["definicao"])
    if pacote.get("checksum") and checksum(d) != pacote["checksum"]:
        raise ValueError("checksum não confere: a definição foi alterada fora da ferramenta")
    if obter(d["chave"]):
        raise ValueError(f"já existe um tipo com a chave {d['chave']}")
    return salvar(d, usuario)


# ------------------------------------------------------------------ registro
def registrar_todos() -> int:
    """Publicados e arquivados entram no registro (arquivado só desenha); rascunhos e excluídos saem.
    Os nativos nunca saem."""
    vivos = {x["chave"]: x for x in listar() if x["estado"] in ("publicado", "arquivado")}
    for chave in [k for k in list(tipos.REGISTRO) if k not in FABRICA and k not in vivos]:
        t = tipos.REGISTRO.pop(chave)
        tipos._POR_PREFIXO.pop(t.prefixo, None)
    for x in vivos.values():
        antigo = tipos.REGISTRO.get(x["chave"])
        if antigo:
            tipos._POR_PREFIXO.pop(antigo.prefixo, None)
        tipos.registrar(montar_tipo(x["definicao"], x["estado"], x["versao"]))
    return len(vivos)
