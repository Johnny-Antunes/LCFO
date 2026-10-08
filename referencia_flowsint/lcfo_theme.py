"""
LCFO Design System - Flowsint Theme Engine
Módulo de injeção de CSS para estilização do Streamlit no padrão Flowsint.
"""

import streamlit as st


def inject_flowsint_theme():
    theme_css = """
    <style>
    /* =========================================================================
       1. RESET & FUNDAÇÃO VISUAL FLOWSINT (#161616 / #1F1F1F)
       ========================================================================= */
    :root {
        --bg-main: #161616;
        --bg-card: #1f1f1f;
        --bg-card-hover: #262626;
        --border-subtle: rgba(255, 255, 255, 0.08);
        --border-active: rgba(255, 115, 0, 0.5);
        --primary-orange: #ff7300;
        --primary-orange-glow: rgba(255, 115, 0, 0.15);
        --text-primary: #ededed;
        --text-muted: #888888;
        --badge-danger-bg: rgba(239, 68, 68, 0.15);
        --badge-danger-text: #ef4444;
        --badge-warning-bg: rgba(245, 158, 11, 0.15);
        --badge-warning-text: #f59e0b;
        --badge-success-bg: rgba(34, 197, 94, 0.15);
        --badge-success-text: #22c55e;
    }

    /* Ocultar elementos nativos intrusivos do Streamlit */
    #MainMenu, header, footer {
        visibility: hidden;
        height: 0;
    }
    
    .stApp {
        background-color: var(--bg-main) !important;
        color: var(--text-primary) !important;
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", sans-serif;
    }

    /* Ajustar padding principal para acomodar a Top Navbar fixa de 44px */
    .block-container {
        padding-top: 54px !important;
        padding-bottom: 24px !important;
        padding-left: 24px !important;
        padding-right: 24px !important;
        max-width: 100% !important;
    }

    /* =========================================================================
       2. TOP NAVBAR FIXA (44px / h-11)
       ========================================================================= */
    .lcfo-top-navbar {
        position: fixed;
        top: 0;
        left: 0;
        right: 0;
        height: 44px;
        background-color: rgba(22, 22, 22, 0.92);
        backdrop-filter: blur(8px);
        border-bottom: 1px solid var(--border-subtle);
        z-index: 9999;
        display: flex;
        align-items: center;
        justify-content: space-between;
        padding: 0 16px;
    }

    .lcfo-breadcrumb {
        display: flex;
        align-items: center;
        gap: 8px;
        font-size: 13px;
    }

    .lcfo-breadcrumb-root {
        color: var(--text-muted);
        text-decoration: none;
    }

    .lcfo-breadcrumb-sep {
        color: var(--border-subtle);
    }

    .lcfo-breadcrumb-current {
        color: var(--text-primary);
        font-weight: 500;
    }

    /* =========================================================================
       3. CASE HEADER & INDICADORES FORENSES
       ========================================================================= */
    .lcfo-case-card {
        background-color: var(--bg-card);
        border: 1px solid var(--border-subtle);
        border-radius: 8px;
        padding: 16px 20px;
        margin-bottom: 16px;
    }

    .lcfo-case-title-row {
        display: flex;
        align-items: center;
        justify-content: space-between;
        flex-wrap: wrap;
        gap: 12px;
        margin-bottom: 12px;
    }

    .lcfo-case-id {
        font-size: 18px;
        font-weight: 600;
        color: var(--text-primary);
        letter-spacing: -0.01em;
    }

    .lcfo-badge {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        padding: 2px 10px;
        border-radius: 9999px;
        font-size: 11px;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.05em;
    }

    .lcfo-badge-danger {
        background-color: var(--badge-danger-bg);
        color: var(--badge-danger-text);
        border: 1px solid rgba(239, 68, 68, 0.3);
    }

    .lcfo-badge-warning {
        background-color: var(--badge-warning-bg);
        color: var(--badge-warning-text);
        border: 1px solid rgba(245, 158, 11, 0.3);
    }

    .lcfo-metadata-grid {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
        gap: 16px;
        padding: 12px 0;
        border-top: 1px solid var(--border-subtle);
        border-bottom: 1px solid var(--border-subtle);
        margin-bottom: 12px;
    }

    .lcfo-meta-item {
        display: flex;
        flex-direction: column;
        gap: 2px;
    }

    .lcfo-meta-label {
        font-size: 11px;
        color: var(--text-muted);
        text-transform: uppercase;
        letter-spacing: 0.04em;
    }

    .lcfo-meta-value {
        font-size: 13px;
        font-weight: 500;
        color: var(--text-primary);
        font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
    }

    .lcfo-forensic-box {
        background: rgba(255, 115, 0, 0.03);
        border: 1px solid rgba(255, 115, 0, 0.15);
        border-radius: 6px;
        padding: 10px 14px;
        margin-top: 8px;
    }

    .lcfo-forensic-title {
        font-size: 11px;
        font-weight: 700;
        color: var(--primary-orange);
        text-transform: uppercase;
        letter-spacing: 0.05em;
        margin-bottom: 4px;
    }

    .lcfo-forensic-subtitle {
        font-size: 11px;
        color: var(--text-muted);
        margin-bottom: 6px;
    }

    .lcfo-forensic-text {
        font-size: 12px;
        line-height: 1.5;
        color: #d1d5db;
    }

    /* =========================================================================
       4. BARRA DE VISÃO E FILTROS (DOCK CENTRAL ESTILO FLOWSINT)
       ========================================================================= */
    .lcfo-view-dock {
        background-color: var(--bg-card);
        border: 1px solid var(--border-subtle);
        border-radius: 8px;
        padding: 4px 8px;
        display: flex;
        align-items: center;
        justify-content: space-between;
        margin-bottom: 16px;
    }

    /* Estilização dos widgets nativos do Streamlit para manter consistência */
    div[data-testid="stRadio"] > div {
        flex-direction: row !important;
        gap: 4px !important;
    }

    div[data-testid="stRadio"] label {
        background-color: transparent !important;
        border: 1px solid transparent !important;
        padding: 4px 12px !important;
        border-radius: 6px !important;
        cursor: pointer !important;
        transition: all 0.2s ease !important;
    }

    div[data-testid="stRadio"] label:hover {
        background-color: rgba(255, 255, 255, 0.04) !important;
    }

    div[data-testid="stRadio"] label[data-checked="true"] {
        background-color: rgba(255, 115, 0, 0.12) !important;
        border-color: rgba(255, 115, 0, 0.3) !important;
        color: var(--primary-orange) !important;
    }

    /* =========================================================================
       5. SIDEBAR NATIVA ADAPTADA (ESTILO FLOWSINT DRAWER)
       ========================================================================= */
    section[data-testid="stSidebar"] {
        background-color: var(--bg-card) !important;
        border-right: 1px solid var(--border-subtle) !important;
        width: 16rem !important;
    }

    section[data-testid="stSidebar"] .block-container {
        padding-top: 54px !important;
        padding-left: 12px !important;
        padding-right: 12px !important;
    }
    </style>
    """
    st.markdown(theme_css, unsafe_allow_html=True)