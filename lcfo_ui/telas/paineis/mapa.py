"""
Painel da mesa: Radar Territorial (Mapa) do caso.

Mesmo componente em Canvas do Centro de Comando, em modo "caso": colore os
municípios pelos acionamentos do caso e enquadra a câmera neles. À direita,
a lista de municípios (clique leva o mapa até ele) e os bairros do
município aberto. Os pontos de cada assistência não são plotados: hoje a
coordenada de cada uma é o centro da cidade, então o município é a menor
unidade fiel.
"""

from __future__ import annotations

from typing import Any, Dict

from nicegui import ui

from lcfo_ui.mapa import MapaTerritorialNiceGUI
from lcfo_ui.servicos import carregar_municipios_ibge, montar_payload_mapa_caso
from lcfo_ui.telas.contexto_mesa import ContextoMesa
from territorio_engine import resolver_codigo_ibge


def render(m: ContextoMesa, lado: str) -> None:
    ctx, df_dados = m.ctx, m.df_dados
    payload = montar_payload_mapa_caso(df_dados)
    if not payload["municipios"]:
        with ui.column().classes('w-full h-full pt-14 px-8'):
            ui.label('Sem municípios identificáveis nas ocorrências deste caso.').classes('text-[#71717A]')
        return

    ibge = carregar_municipios_ibge()
    total = sum(d["v"][0] for d in payload["municipios"].values()) or 1
    estado: Dict[str, Any] = {"uf": None, "mun": None, "mapa": None}

    def ao_mudar_mapa(valor: Dict[str, Any]):
        if valor.get("tipo") != "mapa_estado":
            return
        estado["uf"], estado["mun"] = valor.get("uf"), valor.get("municipio")
        lista.refresh()

    def abrir(cod):
        estado["uf"], estado["mun"] = ibge[cod]["uf"], cod
        estado["mapa"].enviar_estado(estado["uf"], cod, 0)
        lista.refresh()

    @ui.refreshable
    def lista():
        ui.label('Municípios do caso').classes('text-[10px] font-semibold text-[#71717A] uppercase tracking-wider')
        for cod, d in sorted(payload["municipios"].items(), key=lambda x: -x[1]["v"][0]):
            ativo = cod == estado["mun"]
            with ui.row().classes(
                f"w-full items-center gap-2 no-wrap px-2 py-1 rounded cursor-pointer hover:bg-[#222225] "
                f"{'bg-[#FF7300]/10 border border-[#FF7300]/40' if ativo else 'border border-transparent'}"
            ).on('click', lambda c=cod: abrir(c)):
                ui.label(ibge[cod]["uf"]).classes('text-[10px] font-bold text-[#71717A] w-6 shrink-0')
                ui.label(ibge[cod]["nome"]).classes('text-xs text-gray-200 truncate flex-1')
                ui.label(str(d["v"][0])).classes('text-xs font-bold text-gray-300 shrink-0')
                ui.label(f"{d['v'][0] / total * 100:.0f}%").classes('text-[10px] text-[#71717A] w-8 text-right shrink-0')
        if payload["auditoria"]:
            ui.label('Sem código IBGE').classes('text-[10px] font-semibold text-[#C9A66B] uppercase tracking-wider mt-2')
            for a in payload["auditoria"]:
                ui.label(f"{a['cidade']} / {a['uf']} — {a['total']}").classes('text-[11px] text-gray-400')

        if estado["mun"] and {"cidade", "uf", "bairro"} <= set(df_dados.columns):
            do_mun = df_dados[[resolver_codigo_ibge(c, u) == estado["mun"] for c, u in zip(df_dados["cidade"], df_dados["uf"])]]
            bairros = do_mun["bairro"].fillna("").astype(str).str.strip()
            top = bairros[bairros != ""].value_counts().head(10)
            ui.label(f"Bairros · {ibge[estado['mun']]['nome']}").classes(
                'text-[10px] font-semibold text-[#71717A] uppercase tracking-wider mt-3')
            if top.empty:
                ui.label('sem bairro informado').classes('text-[11px] text-[#52525B]')
            for b, n in top.items():
                with ui.row().classes('w-full justify-between no-wrap px-2'):
                    ui.label(b).classes('text-[11px] text-gray-300 truncate')
                    ui.label(str(n)).classes('text-[11px] text-gray-400 shrink-0')

    with ui.row().classes('w-full h-full gap-0 no-wrap pt-14'):
        with ui.element('div').classes('relative flex-1 min-w-0 h-full'):
            estado["mapa"] = MapaTerritorialNiceGUI(ctx, f"mapa_caso_{m.identificador_caso}_{lado}", ao_mudar_mapa).render(payload)
        with ui.column().classes('w-[280px] shrink-0 h-full p-3 gap-1 overflow-y-auto custom-scroll border-l border-[#2B2B2F] bg-[#141416]'):
            lista()
