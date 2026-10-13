"""
Tela de configurações — "Tipos de entidade" (item 13): nativos (só leitura) e customizados
(criar, editar, publicar, arquivar, exportar/importar JSON). Regras em lcfo_dominio/tipos_custom.py.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Any, Dict, List, Optional

from nicegui import events, ui

from lcfo_dominio import sketch_repo, tipos, tipos_custom
from lcfo_dominio.icones import FORMAS, PICTOGRAMAS, svg_no

from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from lcfo_ui.contexto import Pagina

CARD = 'bg-[#141416] border border-[#2B2B2F] rounded-lg p-3 gap-1'
COR_ESTADO = {"rascunho": "#8B95A5", "publicado": "#6FA98A", "arquivado": "#C9A66B"}
NOMES_FORMA = {"circulo": "Círculo", "quadrado": "Quadrado", "losango": "Losango", "hexagono": "Hexágono", "triangulo": "Triângulo"}


def _sugerir_chave(rotulo: str) -> str:
    s = "".join(c for c in unicodedata.normalize("NFKD", rotulo) if not unicodedata.combining(c)).lower()
    s = re.sub(r"[^a-z0-9]+", "_", s).strip("_")
    return (s if s and s[0].isalpha() else f"t_{s}")[:30]


def _icone(d: Dict[str, Any]) -> str:
    fundo, borda = sketch_repo.CORES_APARENCIA.get(d.get("cor"), sketch_repo.CORES_APARENCIA["cinza"])
    return svg_no(d.get("icone") or "documento", fundo, borda, False, d.get("forma") or "circulo")


def render(ctx: "Pagina") -> None:
    with ui.column().classes('w-full h-full overflow-y-auto custom-scroll px-8 py-6 gap-4 max-w-6xl'):
        ui.label('Configurações · Tipos de entidade').classes('text-lg font-bold text-gray-100')
        ui.label('Crie tipos só quando clínica, endereço e pet (nativos) não cobrirem o caso. Rascunho fica fora do quick-add; '
                 'publicado aparece no quick-add, na gaveta, nos filtros e na legenda sem reiniciar; arquivado não aceita '
                 'entidades novas, mas as existentes continuam no grafo.').classes('text-xs text-[#71717A]')

        @ui.refreshable
        def lista():
            with ui.row().classes('w-full items-center gap-2 mt-2'):
                ui.label('Tipos customizados').classes('text-sm font-bold text-gray-200 flex-1')
                ui.button('Novo tipo', icon='add', color=None, on_click=lambda: abrir_editor(ctx, None, lista.refresh)).props(
                    'dense no-caps').classes('text-xs bg-[#FF7300] text-white rounded-md px-3')

                ui.button('Importar JSON', icon='upload', color=None, on_click=lambda: _dialogo_importar(lista.refresh)).props(
                    'flat dense no-caps').classes('text-xs text-gray-300')
            customs = tipos_custom.listar()
            if not customs:
                ui.label('Nenhum ainda.').classes('text-xs text-[#71717A]')
            with ui.grid(columns=3).classes('w-full gap-3'):
                for x in customs:
                    d, n = x["definicao"], tipos_custom.em_uso(x["chave"])
                    with ui.column().classes(CARD):
                        with ui.row().classes('items-center gap-2 no-wrap w-full'):
                            ui.image(_icone(d)).classes('w-7 h-7 shrink-0')
                            ui.label(d["rotulo"]).classes('text-sm font-semibold text-gray-100 flex-1 truncate')
                            ui.label(x["estado"]).classes('text-[10px] font-bold').style(f'color:{COR_ESTADO[x["estado"]]}')
                        ui.label(f"{x['prefixo']}_… · versão {x['versao']} · {n} entidade(s) · checksum {x['checksum'][:8]}").classes(
                            'text-[10px] text-[#71717A]')
                        with ui.row().classes('gap-1 flex-wrap'):
                            ui.button('Editar', color=None, on_click=lambda x=x: abrir_editor(ctx, x, lista.refresh)).props(
                                'flat dense no-caps size=sm').classes('text-[11px] text-[#FF7300]')
                            if x["estado"] != "publicado":
                                ui.button('Publicar', color=None, on_click=lambda x=x: _confirmar_publicar(x, lista.refresh)).props(
                                    'flat dense no-caps size=sm').classes('text-[11px] text-[#6FA98A]')
                            if x["estado"] == "publicado":
                                ui.button('Arquivar', color=None, on_click=lambda x=x: _mudar(x, "arquivado", lista.refresh)).props(
                                    'flat dense no-caps size=sm').classes('text-[11px] text-[#C9A66B]')
                            ui.button('Exportar', color=None, on_click=lambda x=x: ui.download(
                                tipos_custom.exportar(x["chave"]).encode("utf-8"), f"tipo_{x['chave']}_v{x['versao']}.json")).props(
                                'flat dense no-caps size=sm').classes('text-[11px] text-gray-300')
                            if not n:
                                ui.button('Excluir', color=None, on_click=lambda x=x: _excluir(x, lista.refresh)).props(
                                    'flat dense no-caps size=sm').classes('text-[11px] text-[#C0625F]')

            ui.label('Tipos nativos (somente leitura)').classes('text-sm font-bold text-gray-200 mt-4')
            with ui.grid(columns=3).classes('w-full gap-3'):
                for k in sorted(tipos_custom.FABRICA):
                    t = tipos.REGISTRO[k]
                    with ui.column().classes(CARD):
                        with ui.row().classes('items-center gap-2 no-wrap'):
                            ui.image(t.icone_svg()).classes('w-7 h-7')
                            ui.label(t.rotulo).classes('text-sm font-semibold text-gray-100')
                        ui.label(f"{t.prefixo}_… · " + ", ".join(c.rotulo for c in t.campos)).classes('text-[11px] text-[#71717A]')
        lista()


def _dialogo_importar(depois) -> None:
    with ui.dialog() as dlg, ui.card().classes('bg-[#18181A] border border-[#2B2B2F] rounded-xl p-4 w-[420px] gap-2'):
        ui.label('Importar definição de tipo').classes('text-sm font-bold text-gray-100')
        ui.label('Arquivo .json exportado por outra instalação do LCFO. Entra como rascunho; o checksum é conferido.').classes(
            'text-[11px] text-[#71717A]')

        async def _importar(e: events.UploadEventArguments):
            try:
                dados = e.content.read() if hasattr(e, "content") else await e.file.read()
                t = tipos_custom.importar(dados.decode("utf-8"), sketch_repo.usuario_atual())
                ui.notify(f"Tipo '{t['rotulo']}' importado como rascunho (versão {t['versao']}).", type="positive")
                dlg.close()
            except Exception as ex:
                ui.notify(f"Não importado: {ex}", type="warning")
            depois()
        ui.upload(auto_upload=True, on_upload=_importar).props('dense flat accept=.json max-files=1 color=grey-8').classes('w-full')
        ui.button('Fechar', color=None, on_click=dlg.close).props('flat dense no-caps').classes('self-end text-xs text-gray-400')
    dlg.open()


def _mudar(x, estado, depois) -> None:
    try:
        tipos_custom.definir_estado(x["chave"], estado)
        ui.notify(f"{x['rotulo']}: {estado}.", type="positive")
    except ValueError as e:
        ui.notify(str(e), type="warning")
    depois()


def _excluir(x, depois) -> None:
    try:
        tipos_custom.excluir(x["chave"])
    except ValueError as e:
        ui.notify(str(e), type="warning")
    depois()


def _confirmar_publicar(x, depois) -> None:
    with ui.dialog() as dlg, ui.card().classes('bg-[#18181A] border border-[#2B2B2F] rounded-xl p-4 w-[440px] gap-2'):
        ui.label(f"Publicar {x['rotulo']}?").classes('text-sm font-bold text-gray-100')
        ui.label(f"O tipo passa a aparecer no quick-add, na gaveta, nos filtros e na legenda. Assim que houver entidades, "
                 f"o prefixo ({x['prefixo']}) e o campo primário não poderão ser mudados: eles formam a identidade.").classes(
            'text-xs text-gray-300')
        with ui.row().classes('w-full justify-end gap-2'):
            ui.button('Cancelar', color=None, on_click=dlg.close).props('flat dense no-caps').classes('text-xs text-gray-400')
            ui.button('Publicar', color=None, on_click=lambda: (dlg.close(), _mudar(x, "publicado", depois))).props(
                'dense no-caps').classes('text-xs bg-[#FF7300] text-white rounded-md px-3')
    dlg.open()


def abrir_editor(ctx: "Pagina", x: Optional[Dict[str, Any]], depois) -> None:
    novo = x is None
    d = dict(x["definicao"]) if x else {"cor": "cinza", "forma": "circulo", "icone": "documento", "modelo_rotulo": "", "relacoes": "",
                                        "regex_deteccao": "", "campos": [{"nome": "identificacao", "rotulo": "Identificação", "tipo": "texto",
                                                                          "obrigatorio": True, "primario": True}]}
    travado = (not novo) and x["estado"] != "rascunho" and tipos_custom.em_uso(x["chave"]) > 0
    campos: List[Dict[str, Any]] = [dict(c) for c in d.get("campos") or []]
    sel = {"cor": d.get("cor") or "cinza", "forma": d.get("forma") or "circulo", "icone": d.get("icone") or "documento"}
    with ui.dialog() as dlg, ui.card().classes('bg-[#18181A] border border-[#2B2B2F] rounded-xl p-4 w-[760px] max-w-[96vw] gap-2'):
        ui.label('Novo tipo de entidade' if novo else f"Editar {d['rotulo']} · versão {x['versao']} · {x['estado']}").classes(
            'text-sm font-bold text-gray-100')
        if travado:
            ui.label('Publicado e com entidades: chave, prefixo e campo primário ficam travados (formam a identidade). '
                     'Campos novos podem ser acrescentados; remover um campo o arquiva.').classes('text-[11px] text-[#C9A66B]')
        with ui.row().classes('w-full gap-2 no-wrap'):
            rot = ui.input('Nome', value=d.get("rotulo", "")).props('dense outlined').classes('flex-1 text-xs')
            chave = ui.input('Chave', value=d.get("chave", "")).props('dense outlined').classes('w-40 text-xs')
            pref = ui.input('Prefixo (2 a 5 letras)', value=d.get("prefixo", "")).props('dense outlined').classes('w-40 text-xs')
        if travado or not novo:
            chave.disable()
        if travado:
            pref.disable()
        if novo:
            def _auto(e):
                k = _sugerir_chave(e.value or "")
                chave.value = k
                pref.value = re.sub(r"[^A-Z]", "", k.upper())[:3] or "TIP"
            rot.on_value_change(_auto)

        previa = ui.image(_icone(sel)).classes('w-10 h-10')

        @ui.refreshable
        def aparencia():
            with ui.row().classes('w-full items-center gap-1.5 flex-wrap'):
                ui.label('Cor').classes('text-[10px] text-[#71717A] w-12')
                for k, (fundo, borda) in sketch_repo.CORES_APARENCIA.items():
                    ui.element('div').classes('w-5 h-5 rounded-full cursor-pointer').style(
                        f'background:{fundo}; border:2px solid {"#FFFFFF" if sel["cor"] == k else borda}').on(
                        'click', lambda k=k: (sel.__setitem__("cor", k), previa.set_source(_icone(sel)), aparencia.refresh()))
            with ui.row().classes('w-full items-center gap-1 flex-wrap'):
                ui.label('Forma').classes('text-[10px] text-[#71717A] w-12')
                for k, nome in NOMES_FORMA.items():
                    ui.button(nome, color=None, on_click=lambda k=k: (sel.__setitem__("forma", k), previa.set_source(_icone(sel)), aparencia.refresh())).props(
                        'flat dense no-caps size=sm').classes('text-[11px] rounded border ' + (
                            'border-[#FF7300] text-[#FF7300]' if sel["forma"] == k else 'border-[#2B2B2F] text-gray-300'))
            with ui.row().classes('w-full items-center gap-1 flex-wrap'):
                ui.label('Ícone').classes('text-[10px] text-[#71717A] w-12')
                for k in PICTOGRAMAS:
                    ui.image(svg_no(k, "#3A3A40", "#FF7300" if sel["icone"] == k else "#3A3A40")).classes('w-7 h-7 cursor-pointer').on(
                        'click', lambda k=k: (sel.__setitem__("icone", k), previa.set_source(_icone(sel)), aparencia.refresh())).tooltip(k)
        aparencia()

        ui.label('Campos (exatamente um primário: a identidade)').classes('text-[10px] font-semibold text-[#71717A] uppercase tracking-wider mt-1')
        caixa = ui.column().classes('w-full gap-1')

        def _desenhar_campos():
            caixa.clear()
            with caixa:
                for i, c in enumerate(campos):
                    trava_c = travado and c.get("primario")
                    with ui.row().classes('w-full items-center gap-1.5 no-wrap' + (' opacity-50' if c.get("arquivado") else '')):
                        n = ui.input('Nome', value=c.get("nome", ""), on_change=lambda e, c=c: c.__setitem__("nome", _sugerir_chave(e.value or "") or "campo")).props(
                            'dense outlined').classes('w-28 text-xs')
                        ui.input('Rótulo', value=c.get("rotulo", ""), on_change=lambda e, c=c: c.__setitem__("rotulo", e.value)).props(
                            'dense outlined').classes('w-36 text-xs')
                        tp = ui.select(tipos_custom.TIPOS_CAMPO, value=c.get("tipo") or "texto", label='Tipo',
                                       on_change=lambda e, c=c: (c.__setitem__("tipo", e.value), _desenhar_campos())).props('dense outlined').classes('w-28 text-xs')
                        mk = ui.input('Máscara / regex', value=c.get("mascara") or c.get("regex") or "",
                                      on_change=lambda e, c=c: _mascara_ou_regex(c, e.value)).props('dense outlined').classes('w-36 text-xs').tooltip(
                            'Máscara: 0 ou 9 = dígito, A = letra, o resto é literal (ex.: 00.000.000/0000-00). Outro texto vale como regex.')
                        if c.get("tipo") == "lista":
                            ui.input('Opções (vírgulas)', value=", ".join(c.get("opcoes") or []),
                                     on_change=lambda e, c=c: c.__setitem__("opcoes", [o.strip() for o in (e.value or "").split(",") if o.strip()])).props(
                                'dense outlined').classes('w-36 text-xs')
                        ui.checkbox('obrig.', value=bool(c.get("obrigatorio")), on_change=lambda e, c=c: c.__setitem__("obrigatorio", e.value)).props(
                            'dense').classes('text-[11px] text-gray-300')
                        if trava_c:
                            for w in (n, tp, mk):
                                w.disable()
                        if c.get("arquivado"):
                            ui.button('restaurar', color=None, on_click=lambda c=c: (c.__setitem__("arquivado", False), _desenhar_campos())).props(
                                'flat dense no-caps size=sm').classes('text-[11px] text-gray-300')
                            continue

                        def _primario(i=i):
                            for j, cc in enumerate(campos):
                                cc["primario"] = (j == i)
                            _desenhar_campos()
                        if c.get("primario"):
                            ui.label('primário').classes('text-[11px] text-[#FF7300]')
                        elif not travado:
                            ui.button('primário?', color=None, on_click=_primario).props('flat dense no-caps size=sm').classes('text-[11px] text-gray-400')
                        if not c.get("primario"):
                            ui.button(icon='close', color=None, on_click=lambda i=i: (campos.pop(i), _desenhar_campos())).props(
                                'flat dense round size=xs').classes('text-gray-500').tooltip('Remover (num tipo publicado, o campo é arquivado)')
                ui.button('+ campo', color=None, on_click=lambda: (campos.append({"nome": f"campo_{len(campos)}", "rotulo": "", "tipo": "texto"}),
                                                                    _desenhar_campos())).props('flat dense no-caps size=sm').classes('text-[11px] text-[#FF7300]')

        def _mascara_ou_regex(c, v):
            v = (v or "").strip()
            if v and re.fullmatch(r"[09A.\-/() ]+", v):
                c["mascara"], c["regex"] = v, ""
            else:
                c["mascara"], c["regex"] = "", v
        _desenhar_campos()
        with ui.row().classes('w-full gap-2 no-wrap'):
            modelo = ui.input('Modelo de rótulo', value=d.get("modelo_rotulo") or "", placeholder='{razao_social} ({cidade})').props(
                'dense outlined').classes('flex-1 text-xs')
            rel = ui.input('Relações sugeridas (vírgulas)', value=d.get("relacoes") or "").props('dense outlined').classes('flex-1 text-xs')
            det = ui.input('Detecção no quick-add (regex)', value=d.get("regex_deteccao") or "").props('dense outlined').classes('flex-1 text-xs').tooltip(
                'Confiança fixa em 50: nunca vence um detector nativo.')
        erro = ui.label('').classes('text-[11px] text-[#C0625F]')
        with ui.row().classes('w-full justify-end gap-2'):
            ui.button('Cancelar', color=None, on_click=dlg.close).props('flat dense no-caps').classes('text-xs text-gray-400')

            def _salvar():
                defin = {"chave": chave.value, "prefixo": (pref.value or "").upper(), "rotulo": rot.value, "cor": sel["cor"],
                         "forma": sel["forma"], "icone": sel["icone"], "campos": campos, "modelo_rotulo": modelo.value,
                         "relacoes": rel.value, "regex_deteccao": det.value}
                try:
                    t = tipos_custom.salvar(defin, sketch_repo.usuario_atual())
                except ValueError as e:
                    erro.set_text(str(e))
                    return
                dlg.close()
                ui.notify(f"'{t['rotulo']}' salvo (versão {t['versao']}, {t['estado']}).", type="positive")
                depois()
            ui.button('Salvar', color=None, on_click=_salvar).props('dense no-caps').classes('text-xs bg-[#FF7300] text-white rounded-md px-3')
    dlg.open()
