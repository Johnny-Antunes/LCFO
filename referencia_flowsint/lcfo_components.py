"""
LCFO Operational Components
Componentes modulares de visualização e navegação.
"""

from typing import Dict, List
import streamlit as st


def render_top_navbar(case_id: str, active_view: str):
    """Renderiza a barra superior fixa de 44px do Flowsint."""
    navbar_html = f"""
    <div class="lcfo-top-navbar">
        <div class="lcfo-breadcrumb">
            <span class="lcfo-breadcrumb-root">Investigações</span>
            <span class="lcfo-breadcrumb-sep">/</span>
            <span class="lcfo-breadcrumb-current">{case_id}</span>
            <span class="lcfo-breadcrumb-sep">/</span>
            <span class="lcfo-breadcrumb-root" style="color: var(--primary-orange);">{active_view}</span>
        </div>
        <div style="display: flex; align-items: center; gap: 12px;">
            <span style="font-size: 11px; color: var(--text-muted); font-family: monospace;">LCFO ENGINE v2.4</span>
            <div style="width: 8px; height: 8px; border-radius: 50%; background-color: #22c55e;"></div>
        </div>
    </div>
    """
    st.markdown(navbar_html, unsafe_allow_html=True)


def render_forensic_banner(case_data: Dict):
    """
    Renderiza o banner de topo com metadados do caso e indicadores
    comportamentais e topológicos.
    """
    score = case_data.get("fraud_score", 0)
    score_badge_class = (
        "lcfo-badge-danger" if score >= 60 else "lcfo-badge-warning"
    )

    card_html = f"""
    <div class="lcfo-case-card">
        <div class="lcfo-case-title-row">
            <div style="display: flex; align-items: center; gap: 10px;">
                <span class="lcfo-case-id">{case_data.get("id", "CASO")}</span>
                <span class="lcfo-badge {score_badge_class}">
                    Fraud Score: {score}/100 [{case_data.get("score_level", "ALTO")}]
                </span>
                <span class="lcfo-badge lcfo-badge-warning">
                    Status: {case_data.get("status", "Em Investigação")}
                </span>
            </div>
            <div style="font-size: 12px; color: var(--text-muted);">
                Atualizado: {case_data.get("updated_at", "Hoje")}
            </div>
        </div>

        <div class="lcfo-metadata-grid">
            <div class="lcfo-meta-item">
                <span class="lcfo-meta-label">Âncora Relacional</span>
                <span class="lcfo-meta-value">{case_data.get("anchor", "N/A")}</span>
            </div>
            <div class="lcfo-meta-item">
                <span class="lcfo-meta-label">Volume de Acionamentos</span>
                <span class="lcfo-meta-value">{case_data.get("triggers_count", 0)} registros</span>
            </div>
            <div class="lcfo-meta-item">
                <span class="lcfo-meta-label">Período de Monitoramento</span>
                <span class="lcfo-meta-value">{case_data.get("period", "N/A")}</span>
            </div>
            <div class="lcfo-meta-item">
                <span class="lcfo-meta-label">Total Entidades na Célula</span>
                <span class="lcfo-meta-value">{case_data.get("entities_count", 0)} mapeadas</span>
            </div>
        </div>

        <div class="lcfo-forensic-box">
            <div class="lcfo-forensic-title">Indicadores Forenses Identificados</div>
            <div class="lcfo-forensic-subtitle">Avaliação Comportamental & Topológica</div>
            <div class="lcfo-forensic-text">
                {case_data.get("forensic_indicators", "")}
            </div>
        </div>
    </div>
    """
    st.markdown(card_html, unsafe_allow_html=True)


def render_view_dock() -> tuple[str, List[str]]:
    """
    Renderiza o Dock de visão central e filtros no Streamlit,
    espelhando o Top Dock do Flowsint.
    """
    cols = st.columns([0.65, 0.35], gap="small")

    with cols[0]:
        view_selected = st.radio(
            label="Visualização Ativa",
            options=["Grafo", "Tabela de Nós", "Relações", "Mapa Geográfico"],
            index=0,
            horizontal=True,
            label_visibility="collapsed",
            key="lcfo_view_toggle",
        )

    with cols[1]:
        with st.popover("⚙️ Filtros Rápidos de Entidade", use_container_width=True):
            st.markdown(
                "<span style='font-size: 12px; font-weight: 600; color: #888;'>CAMADAS VISÍVEIS</span>",
                unsafe_allow_html=True,
            )
            f_segurados = st.checkbox("Segurados / CPFs", value=True)
            f_telefones = st.checkbox("Telefones / Contatos", value=True)
            f_veiculos = st.checkbox("Veículos / Placas", value=True)
            f_oficinas = st.checkbox("Oficinas & Prestadores", value=True)

    active_filters = []
    if f_segurados:
        active_filters.append("individual")
    if f_telefones:
        active_filters.append("phone")
    if f_veiculos:
        active_filters.append("device")
    if f_oficinas:
        active_filters.append("organization")

    return view_selected, active_filters


def render_entities_drawer(nodes: List[Dict], selected_nodes: List[str]):
    """
    Renderiza a barra lateral (256px) com separadores 'Entities' e 'Add'
    no padrão Flowsint.
    """
    st.sidebar.markdown(
        """
        <div style="font-size: 13px; font-weight: 600; padding: 4px 0 12px 0; color: #ededed;">
            Mesa de Trabalho <span style="font-size: 11px; color: #888; font-weight: 400;">(⌘B)</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    tab_entities, tab_add = st.sidebar.tabs(["Entidades", "Adicionar / Importar"])

    with tab_entities:
        # 1. Seletor do topo condicional se houver nós selecionados
        if selected_nodes:
            st.markdown(
                f"""
                <div style="background: rgba(255,115,0,0.08); border: 1px solid rgba(255,115,0,0.3); border-radius: 6px; padding: 8px 10px; margin-bottom: 12px;">
                    <div style="font-size: 11px; font-weight: 600; color: #ff7300;">{len(selected_nodes)} SELECIONADO(S)</div>
                    <div style="font-size: 11px; color: #aaa; margin-top: 2px;">Pronto para enriquecimento ou foco</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

        # 2. Busca interna da lista de entidades
        search = st.text_input("Filtrar na lista...", placeholder="CPF, Nome ou Placa...", label_visibility="collapsed")

        # 3. Lista de entidades catalogadas
        filtered_nodes = [
            n for n in nodes
            if not search or search.lower() in n.get("label", "").lower() or search.lower() in n.get("id", "").lower()
        ]

        st.caption(f"{len(filtered_nodes)} de {len(nodes)} entidades")

        for node in filtered_nodes:
            node_type = node.get("type", "unknown")
            type_colors = {
                "individual": "#4C8EDA",
                "phone": "#4CB5AE",
                "device": "#E3A857",
                "organization": "#BCA18A",
            }
            bar_color = type_colors.get(node_type, "#888888")

            st.markdown(
                f"""
                <div style="border-left: 3px solid {bar_color}; background: #222; padding: 6px 10px; border-radius: 4px; margin-bottom: 6px;">
                    <div style="font-size: 12px; font-weight: 500; color: #eee; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;">
                        {node.get("label")}
                    </div>
                    <div style="font-size: 10px; color: #777;">Tipo: {node_type}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    with tab_add:
        st.markdown("<div style='font-size: 12px; color: #aaa; margin-bottom: 8px;'>Inserir nova entidade avulsa:</div>", unsafe_allow_html=True)
        new_type = st.selectbox("Tipo de Entidade", ["CPF / Segurado", "Telefone", "Placa de Veículo", "Oficina Credenciada"])
        new_val = st.text_input("Identificador / Valor", placeholder="Ex: 11988776655")
        if st.button("+ Adicionar à Mesa", use_container_width=True):
            st.success(f"{new_type} registrado localmente.")