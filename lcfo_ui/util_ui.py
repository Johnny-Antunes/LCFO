"""
Pequenos utilitários de UI.
"""

from __future__ import annotations


import pandas as pd


def sanitizar_df_para_tabela(df: pd.DataFrame) -> pd.DataFrame:
    return df.astype(object).where(pd.notnull(df), None)


# ------------------------------------------------------------------ campos de entidade por tipo (itens 9 e 13)
def widget_campo(c, valor=None):
    """Campo do formulário conforme o tipo (texto, número, data, sim ou não, lista); máscara como dica."""
    from nicegui import ui
    rot = c.rotulo + (' *' if c.obrigatorio else '')
    if c.tipo == "numero":
        try:
            v = float(str(valor).replace(",", ".")) if valor not in (None, "") else None
        except ValueError:
            v = None
        return ui.number(rot, value=v).props('dense outlined').classes('w-full text-xs')
    if c.tipo == "data":
        return ui.input(rot, value=str(valor or "")).props('dense outlined type=date').classes('w-full text-xs')
    if c.tipo == "booleano":
        return ui.checkbox(c.rotulo, value=str(valor).lower() in ("true", "sim", "1")).props('dense').classes('text-xs text-gray-300')
    if c.tipo == "lista" and c.opcoes:
        return ui.select({"": "—", **{o: o for o in c.opcoes}}, value=str(valor or ""), label=rot).props('dense outlined').classes('w-full text-xs')
    w = ui.input(rot, value=str(valor or ""), placeholder=c.mascara or None).props('dense outlined').classes('w-full text-xs')
    return w


def valor_widget(c, w):
    """Valor do campo como texto (o JSON da entidade guarda texto); vazio = ''."""
    v = w.value
    if c.tipo == "booleano":
        return "sim" if v else "não"
    if c.tipo == "numero":
        if v in (None, ""):
            return ""
        return str(int(v)) if float(v).is_integer() else str(v)
    return (str(v) if v is not None else "").strip()
