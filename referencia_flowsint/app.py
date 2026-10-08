"""
LCFO - Sistema Pericial de Detecção de Fraudes em Seguros
Ponto de entrada da aplicação estruturado no padrão Flowsint.
"""

import streamlit as st
import pandas as pd
from lcfo_theme import inject_flowsint_theme
from lcfo_components import (
    render_top_navbar,
    render_forensic_banner,
    render_view_dock,
    render_entities_drawer,
)

# 1. Configuração da Página Streamlit
st.set_page_config(
    page_title="LCFO | Análise Forense de Fraudes",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# 2. Injeção do Tema Escuro Flowsint
inject_flowsint_theme()

# 3. Base de Dados da Investigação Atual (Sinistro Âncora)
CASE_DATA = {
    "id": "CASO CEL-747479",
    "fraud_score": 63,
    "score_level": "ALTO",
    "status": "Em Investigação",
    "anchor": "TEL_11970001122",
    "triggers_count": 305,
    "period": "02/01/2026 → 05/12/2026",
    "updated_at": "Hoje às 11:42",
    "entities_count": 48,
    "forensic_indicators": (
        "Telefone compartilhado por múltiplos titulares (6.8 CPFs/contato) • "
        "Alta frequência operacional: 0.90 assistências/dia • "
        "Atividade operacional recente: acionamento identificado nos últimos 15 dias • "
        "Topologia em estrela: âncora central concentra 52% dos vínculos • "
        "Estrutura com pontes críticas (Betweenness de 0.53)"
    ),
}

# Dados mockados de nós para alimentar a gaveta lateral e visões tabulares
NODES_MOCK = [
    {"id": "TEL_11970001122", "label": "(11) 97000-1122", "type": "phone"},
    {"id": "CPF_10928374822", "label": "Carlos Eduardo Silva", "type": "individual"},
    {"id": "CPF_29384710299", "label": "Mariana Santos Oliveira", "type": "individual"},
    {"id": "CPF_83920194811", "label": "Roberto Alencar Faria", "type": "individual"},
    {"id": "CAR_ABC1D23", "label": "Toyota Corolla (ABC-1D23)", "type": "device"},
    {"id": "OFI_99210", "label": "Auto Mecânica Express Sul", "type": "organization"},
]

# Inicialização de estado de seleção
if "selected_nodes" not in st.session_state:
    st.session_state.selected_nodes = ["TEL_11970001122"]

# 4. Renderização da Top Navbar Fixa (44px)
render_top_navbar(case_id=CASE_DATA["id"], active_view="Mesa de Investigação")

# 5. Renderização do Painel Lateral / Drawer de Entidades (256px)
render_entities_drawer(nodes=NODES_MOCK, selected_nodes=st.session_state.selected_nodes)

# 6. Renderização do Banner de Caso & Indicadores Forenses
render_forensic_banner(case_data=CASE_DATA)

# 7. Renderização do Dock de Visões e Filtros
active_view, active_filters = render_view_dock()

# 8. Roteamento do Conteúdo de Acordo com a Visão Selecionada
st.markdown("<div style='margin-top: 4px;'></div>", unsafe_allow_html=True)

if active_view == "Grafo":
    st.markdown(
        """
        <div style="background: #1a1a1a; border: 1px dashed rgba(255,255,255,0.15); border-radius: 8px; height: 580px; display: flex; flex-direction: column; align-items: center; justify-content: center; position: relative;">
            <div style="font-size: 14px; font-weight: 500; color: #ededed;">ÁREA DO MOTOR GRÁFICO (CANVAS 2D)</div>
            <div style="font-size: 12px; color: #888; max-width: 460px; text-align: center; margin-top: 6px;">
                Espaço isolado para o ForceGraph2D com suporte a LOD, culling por matriz afim e nós circulares otimizados (Pronto para o pacote da Fase 2).
            </div>
            <div style="position: absolute; bottom: 12px; left: 12px; background: rgba(0,0,0,0.6); padding: 4px 10px; border-radius: 4px; font-size: 11px; color: #aaa;">
                Filtros ativos: Segurados, Telefones, Veículos, Oficinas
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

elif active_view == "Tabela de Nós":
    df_nodes = pd.DataFrame(NODES_MOCK)
    st.dataframe(
        df_nodes,
        use_container_width=True,
        hide_index=True,
        column_config={
            "id": st.column_config.TextColumn("Identificador Técnico"),
            "label": st.column_config.TextColumn("Rótulo / Descrição"),
            "type": st.column_config.TextColumn("Classificação"),
        },
    )

elif active_view == "Relações":
    relations_mock = [
        {"Origem": "TEL_11970001122", "Relação": "VINCULADO_A", "Destino": "Carlos Eduardo Silva", "Confiança": "98%"},
        {"Origem": "TEL_11970001122", "Relação": "VINCULADO_A", "Destino": "Mariana Santos Oliveira", "Confiança": "95%"},
        {"Origem": "Carlos Eduardo Silva", "Relação": "CONDUTOR_DE", "Destino": "Toyota Corolla (ABC-1D23)", "Confiança": "100%"},
        {"Origem": "Toyota Corolla (ABC-1D23)", "Relação": "REPARADO_EM", "Destino": "Auto Mecânica Express Sul", "Confiança": "89%"},
    ]
    df_rel = pd.DataFrame(relations_mock)
    st.dataframe(df_rel, use_container_width=True, hide_index=True)

elif active_view == "Mapa Geográfico":
    st.info("Camada geoespacial de acionamentos e raio Haversine de prestadores associados.")
    geo_mock = pd.DataFrame({
        "lat": [-23.55052, -23.55800, -23.54200],
        "lon": [-46.633308, -46.64000, -46.62000]
    })
    st.map(geo_mock, zoom=12)