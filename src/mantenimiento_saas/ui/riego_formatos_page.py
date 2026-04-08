# -*- coding: utf-8 -*-
"""Módulo: Formatos de Riego — UI minimalista."""
from __future__ import annotations

import base64
import hashlib
import html as html_module
import json
from pathlib import Path

import pandas as pd
import streamlit as st
import streamlit.components.v1 as _components

from mantenimiento_saas.data.service_riego import (
    cargar_calibraciones,
    cargar_losa_filtrados,
    cargar_fertiductos,
    cargar_regulacion_presiones,
)
from mantenimiento_saas.ui.render_calibracion import build_formato_html, html_to_pdf_bytes
from mantenimiento_saas.ui.styles import (
    MSAAS_DASHBOARD_BG_OVERLAY_HTML,
    MSAAS_DASHBOARD_PAGE_SHELL_CSS,
    MSAAS_RIEGO_CALIB_NEUTRAL_SHELL_CSS,
)

_SIGS_DIR = Path(__file__).parent.parent.parent.parent / "signatures"
_SIGS_DIR.mkdir(exist_ok=True)
_APROBACIONES_DB = _SIGS_DIR / "aprobaciones_calibracion.json"

_FORMATOS = [
    {"key": "calibracion",  "label": "Calibración de Fertímetros",        "icon": "⚗️",  "short": "Calibración",
     "menu_desc": "Márgenes, series FC y aprobación"},
    {"key": "losa",         "label": "Evaluación de Losa de Filtrados",   "icon": "🔬",  "short": "Losa Filtrados",
     "menu_desc": "Estado de losa y registros de campo"},
    {"key": "fertiductos",  "label": "Evaluación de Línea de Fertiductos","icon": "📐",  "short": "Fertiductos",
     "menu_desc": "Líneas, presiones y fugas"},
    {"key": "presiones",    "label": "Regulación de Presiones",           "icon": "🎛️", "short": "Presiones",
     "menu_desc": "Mediciones y ajustes por cabezal"},
]


# ══════════════════════════════════════════════════════════════════════════════
#  CSS — Inter + paleta tarjetas (#111827, #6B7280, #E5E7EB); fondo = panel mantenimiento
# ══════════════════════════════════════════════════════════════════════════════
_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

* { box-sizing: border-box; font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif; }

[data-testid="stToolbar"],
[data-testid="stDecoration"],
[data-testid="stStatusWidget"],
header[data-testid="stHeader"],
footer {
  display: none !important;
  visibility: hidden !important;
  height: 0 !important;
}
/* Overlay verde del dashboard (solo si está inyectado; en Calibración neutra no existe) */
#msaas-bg {
  opacity: 0.5 !important;
}

[data-testid="stMainBlockContainer"] {
  padding-top: 0.75rem !important;
  padding-left: 1.5rem !important;
  padding-right: 1.5rem !important;
  max-width: 100% !important;
  background-color: rgba(255, 255, 255, 0.5) !important;
  background: rgba(255, 255, 255, 0.5) !important;
  background-image: none !important;
  border-radius: 10px !important;
}
/* Panel base visible para toda la vista de formatos */
div.block-container {
  background-color: rgba(255, 255, 255, 0.5) !important;
  background: rgba(255, 255, 255, 0.5) !important;
  background-image: none !important;
  border-radius: 10px !important;
}
[data-testid="stMain"] [data-testid="stMainBlockContainer"] > div.stVerticalBlock[data-testid="stVerticalBlock"] {
  background-color: rgba(255, 255, 255, 0.5) !important;
  background: rgba(255, 255, 255, 0.5) !important;
  background-image: none !important;
}
[data-testid="stMain"] [data-testid="stMainBlockContainer"] > div.stVerticalBlock[data-testid="stVerticalBlock"] > div {
  background-color: rgba(255, 255, 255, 0.5) !important;
  background: rgba(255, 255, 255, 0.5) !important;
  background-image: none !important;
}
/* Fallback por clase para builds donde cambian data-testid en ancestros
   o se insertan wrappers entre block-container y stVerticalBlock */
div.block-container div.stVerticalBlock[data-testid="stVerticalBlock"],
div.block-container div.stVerticalBlock[data-testid="stVerticalBlock"] > div {
  background-color: rgba(255, 255, 255, 0.5) !important;
  background: rgba(255, 255, 255, 0.5) !important;
  background-image: none !important;
}
/* Regla de alta especificidad para ganarle a estilos dinámicos de Emotion */
section[data-testid="stMain"] div[data-testid="stMainBlockContainer"] div[data-testid="stVerticalBlock"][class*="st-emotion-cache"],
section[data-testid="stMain"] div[data-testid="stMainBlockContainer"] div[data-testid="stVerticalBlock"][class*="st-emotion-cache"] > div[class*="st-emotion-cache"] {
  background-color: rgba(255, 255, 255, 0.5) !important;
  background: rgba(255, 255, 255, 0.5) !important;
  background-image: none !important;
}
[data-testid="stHorizontalBlock"] { flex-wrap: nowrap !important; background-color: rgba(255, 255, 255, 0.5) !important; }
[data-testid="stColumn"] { min-width: 0 !important; }
details[data-testid="stExpander"] > summary,
[data-testid="stExpander"] summary {
  background-color: rgba(237, 237, 237, 0.73) !important;
}

/* ── Menú formatos (paleta referencia) ── */
.rf-menu-hero {
  margin-bottom: 1.25rem;
  padding: 1.25rem 1.5rem;
  background: rgba(255, 255, 255, 0.82);
  border: 1px solid #E5E7EB;
  border-radius: 8px;
}
.rf-menu-hero-title {
  font-size: 24px; font-weight: 700; color: #111827;
  letter-spacing: -0.02em; line-height: 1.2;
}
.rf-menu-hero-sub {
  font-size: 14px; font-weight: 400; color: #6B7280; margin-top: 0.35rem;
  line-height: 1.5; max-width: 42rem;
}
.rf-menu-toolbar {
  display: flex; align-items: center; gap: 1rem; flex-wrap: wrap;
  margin-bottom: 1.25rem;
}
.rf-menu-tile-wrap {
  background: rgba(255, 255, 255, 0.82);
  border: 1px solid #E5E7EB;
  border-radius: 8px;
  overflow: hidden;
  box-shadow: none;
  transition: box-shadow 0.2s ease, border-color 0.2s ease;
}
.rf-menu-tile-wrap:hover {
  box-shadow: 0 4px 14px rgba(17, 24, 39, 0.06);
  border-color: #D1D5DB;
}
.rf-menu-tile--calibracion  { border-left: 4px solid #059669; }
.rf-menu-tile--losa         { border-left: 4px solid #3B82F6; }
.rf-menu-tile--fertiductos  { border-left: 4px solid #8B5CF6; }
.rf-menu-tile--presiones    { border-left: 4px solid #F97316; }
.rf-menu-tile-body {
  padding: 1.1rem 1.1rem 0.75rem;
}
.rf-menu-tile-icon {
  width: 44px; height: 44px; border-radius: 8px;
  background: #F3F4F6; border: 1px solid #E5E7EB;
  display: flex; align-items: center; justify-content: center;
  font-size: 22px; line-height: 1; margin-bottom: 0.65rem;
}
.rf-menu-tile-title {
  font-size: 16px; font-weight: 700; color: #111827;
  letter-spacing: -0.01em; line-height: 1.35; margin: 0 0 0.35rem;
}
.rf-menu-tile-desc {
  font-size: 14px; font-weight: 400; color: #6B7280; line-height: 1.45; margin: 0;
}
.rf-menu-tile-btn > [data-testid="stButton"] > button {
  background: #FFFFFF !important;
  color: #111827 !important;
  border: none !important;
  border-top: 1px solid #E5E7EB !important;
  border-radius: 0 !important;
  font-size: 14px !important;
  font-weight: 500 !important;
  min-height: 2.75rem !important;
  padding: 0.5rem 1rem !important;
  transition: background 0.15s ease, color 0.15s ease !important;
  box-shadow: none !important;
}
.rf-menu-tile-btn > [data-testid="stButton"] > button:hover {
  background: #F9FAFB !important;
  color: #111827 !important;
}
.rf-menu-tile-btn > [data-testid="stButton"] > button p {
  color: #111827 !important;
  font-size: 14px !important;
  font-weight: 500 !important;
}
.rf-menu-tile-btn > [data-testid="stButton"] > button:disabled {
  opacity: 0.5 !important;
}
.rf-menu-home > [data-testid="stButton"] > button {
  background: #FFFFFF !important;
  border: 1px solid #E5E7EB !important;
  border-radius: 8px !important;
  font-size: 14px !important; font-weight: 500 !important;
  color: #6B7280 !important; min-height: 0 !important;
}
.rf-menu-home > [data-testid="stButton"] > button:hover {
  background: #F9FAFB !important; color: #111827 !important; border-color: #D1D5DB !important;
}
.rf-menu-home > [data-testid="stButton"] > button p {
  color: inherit !important; font-size: 14px !important;
}
.rf-atras > [data-testid="stButton"] > button {
  background: #FFFFFF !important;
  border: 1px solid #E5E7EB !important;
  border-radius: 8px !important;
  font-size: 14px !important; font-weight: 500 !important;
  color: #6B7280 !important; min-height: 0 !important;
  box-shadow: none !important;
}
.rf-atras > [data-testid="stButton"] > button:hover {
  background: #F9FAFB !important; border-color: #D1D5DB !important; color: #111827 !important;
}
.rf-atras > [data-testid="stButton"] > button p { font-size: 14px !important; }

/* ── Page head (misma escala tipográfica que el menú) ── */
.rf-page-head {
  display: flex; align-items: flex-end;
  justify-content: space-between; gap: 1.25rem;
  margin-bottom: 1.25rem;
  background-color: rgba(255, 255, 255, 0.82);
  border-style: solid;
  border-width: 1px;
  border-color: rgba(255, 255, 255, 1);
}
.rf-eyebrow {
  font-size: 12px; font-weight: 600; letter-spacing: 0.06em;
  text-transform: uppercase; color: #6B7280; margin-bottom: 0.25rem;
}
.rf-page-title {
  font-size: 20px; font-weight: 700; color: #111827;
  letter-spacing: -0.02em; line-height: 1.25;
  vertical-align: top;
}
.rf-page-sub { font-size: 14px; font-weight: 400; color: #6B7280; margin-top: 0.25rem; }

/* ── Métricas: planas, sin gradientes ── */
.rf-metric {
  background: rgba(255, 255, 255, 0.82); border: 1px solid #e5e7eb;
  border-radius: 8px; padding: 1rem 1.1rem;
  position: relative; overflow: hidden;
  transition: border-color .15s ease;
  box-shadow: none;
}
.rf-metric:hover { border-color: #d1d5db; }
.rf-metric-top {
  display: flex; align-items: flex-start;
  justify-content: space-between; margin-bottom: 0.5rem;
}
.rf-metric-label {
  font-size: 12px; font-weight: 600; text-transform: uppercase;
  letter-spacing: 0.05em; color: #6B7280;
}
.rf-metric-icon {
  width: 28px; height: 28px; border-radius: 6px;
  display: flex; align-items: center; justify-content: center;
  font-size: 13px; flex-shrink: 0;
}
.rf-metric-val {
  font-size: 28px; font-weight: 700; line-height: 1.15;
  letter-spacing: -0.02em; color: #111827;
}
.rf-metric-footer {
  display: flex; align-items: center; gap: 0.35rem;
  margin-top: 0.65rem; font-size: 12px; font-weight: 400; color: #6B7280;
}
.rf-chip {
  display: inline-flex; align-items: center;
  font-size: 0.625rem; font-weight: 600;
  padding: 0.15rem 0.45rem; border-radius: 4px;
}
.rf-metric-accent { display: none; }
.ic-green { background: #f0fdf4; } .ic-gold { background: #fffbeb; }
.ic-violet { background: #f5f3ff; } .ic-rose { background: #fff1f2; }
.v-green { color: #059669; } .v-gold { color: #b45309; }
.v-violet { color: #6d28d9; } .v-rose { color: #be123c; }
.chip-green { background: #ecfdf5; color: #059669; }
.chip-gold  { background: #fffbeb; color: #b45309; }
.chip-violet{ background: #f5f3ff; color: #6d28d9; }
.chip-rose  { background: #fff1f2; color: #be123c; }
.ma-green, .ma-gold, .ma-violet, .ma-rose { height: 2px; background: #e5e7eb; }

/* ── Calibración: métricas (alineadas al login — esmeralda) ── */
.ic-calib-prime { background: rgba(240, 253, 244, 0.95) !important; }
.v-calib-prime { color: #047857 !important; }
.chip-calib-prime {
  background: #ecfdf5 !important;
  color: #047857 !important;
  border: 1px solid #a7f3d0 !important;
}
.chip-calib-muted {
  background: #f1f5f9 !important;
  color: #64748b !important;
  border: 1px solid #e2e8f0 !important;
}
.chip-calib-warn {
  background: #fffbeb !important;
  color: #b45309 !important;
  border: 1px solid #fde68a !important;
}
.chip-calib-accent {
  background: #ecfdf5 !important;
  color: #065f46 !important;
  border: 1px solid #6ee7b7 !important;
}
.ma-calib { height: 2px !important; background: linear-gradient(90deg, transparent, #a7f3d0, transparent) !important; }

@keyframes rf_calib_grad_move {
  0%, 100% { background-position: 0% 50%; }
  50% { background-position: 100% 50%; }
}

.rf-metrics-grid.rf-metrics--calib .rf-metric {
  background: #ffffff !important;
  border: 1px solid rgba(52, 211, 153, 0.22) !important;
  border-radius: 14px !important;
  box-shadow:
    0 0 0 1px rgba(255, 255, 255, 0.06) inset,
    0 4px 24px rgba(0, 0, 0, 0.12),
    0 12px 40px rgba(0, 0, 0, 0.18) !important;
}
.rf-metrics-grid.rf-metrics--calib .rf-metric:hover {
  border-color: rgba(52, 211, 153, 0.45) !important;
}

/* Cabecera tipo tarjeta login (gradiente + cuerpo blanco) */
.rf-calib-page-head.rf-page-head {
  padding: 0 !important;
  margin-bottom: 1.1rem !important;
  border: none !important;
  border-radius: 18px !important;
  overflow: hidden !important;
  background: #ffffff !important;
  box-shadow:
    0 0 0 1px rgba(52, 211, 153, 0.18),
    0 20px 56px rgba(0, 0, 0, 0.35),
    0 8px 24px rgba(0, 0, 0, 0.2) !important;
}
.rf-calib-head-hero {
  display: flex;
  align-items: flex-start;
  gap: 1rem;
  padding: 1.35rem 1.5rem 1.25rem;
  background: linear-gradient(135deg, #022c22 0%, #065f46 45%, #059669 78%, #34d399 100%);
  background-size: 220% 220%;
  animation: rf_calib_grad_move 10s ease-in-out infinite;
  position: relative;
}
.rf-calib-head-hero::after {
  content: "";
  position: absolute;
  bottom: 0;
  left: 0;
  right: 0;
  height: 2px;
  background: linear-gradient(
    90deg,
    transparent,
    rgba(110, 231, 183, 0.45) 22%,
    rgba(167, 243, 208, 0.85) 50%,
    rgba(110, 231, 183, 0.45) 78%,
    transparent
  );
}
.rf-calib-head-icon {
  width: 48px;
  height: 48px;
  border-radius: 14px;
  flex-shrink: 0;
  background: rgba(255, 255, 255, 0.14);
  border: 1px solid rgba(255, 255, 255, 0.22);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 1.45rem;
  line-height: 1;
  backdrop-filter: blur(8px);
}
.rf-calib-eyebrow {
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  color: rgba(167, 243, 208, 0.72);
  margin-bottom: 0.35rem;
}
.rf-calib-title {
  font-size: 1.35rem;
  font-weight: 800;
  letter-spacing: -0.02em;
  color: #ffffff;
  line-height: 1.2;
  margin: 0;
}
.rf-calib-sub {
  font-size: 0.8125rem;
  font-weight: 500;
  color: rgba(241, 245, 249, 0.88);
  margin-top: 0.4rem;
  line-height: 1.45;
}

/* ── Paneles y tablas ── */
.rf-panel {
  background: rgba(255, 255, 255, 0.82); border: 1px solid #e5e7eb;
  border-radius: 8px; overflow: hidden;
  box-shadow: none; margin-bottom: 0.75rem;
}
.rf-panel-head {
  padding: 0.75rem 1rem; border-bottom: 1px solid #e5e7eb;
  display: flex; align-items: center; justify-content: space-between; gap: 0.75rem;
}
.rf-panel-title {
  font-size: 14px; font-weight: 600; color: #111827;
}
.rf-panel-footer {
  padding: 0.65rem 1rem; border-top: 1px solid #e5e7eb;
  display: flex; align-items: center; justify-content: space-between;
  background: #F9FAFB;
}
.rf-footer-info { font-size: 12px; font-weight: 400; color: #6B7280; }
.rf-footer-info b { color: #111827; font-weight: 600; }

.rf-table { width: 100%; border-collapse: collapse; }
.rf-table thead tr { background: #fafafa; border-bottom: 1px solid #e5e7eb; }
.rf-table th {
  padding: 0.5rem 0.75rem; text-align: left;
  font-size: 11px; font-weight: 600; letter-spacing: 0.05em;
  text-transform: uppercase; color: #6B7280;
}
.rf-table tbody tr { border-bottom: 1px solid #f3f4f6; transition: background .1s; }
.rf-table tbody tr:last-child { border-bottom: none; }
.rf-table tbody tr:hover { background: #fafafa; }
.rf-table tbody tr.rf-tr-active { background: #f9fafb; }
.rf-table td { padding: 0.65rem 0.75rem; font-size: 14px; font-weight: 400; color: #374151; vertical-align: middle; }
.rf-td-main { font-weight: 700; color: #111827 !important; }
.rf-td-sub { font-size: 12px; font-weight: 400; color: #6B7280; margin-top: 0.125rem; }

/* — Lista de registros: cabecera unificada + tarjeta + acciones debajo (ancho completo) — */
.rf-panel-body-inner { padding: 0 12px 12px; background: rgba(255, 255, 255, 0.82); }
.rf-list-head-unified {
  display: flex;
  gap: 10px;
  align-items: stretch;
  margin-bottom: 10px;
}
.rf-list-head-cells {
  display: grid;
  gap: 0;
  align-items: center;
  flex: 1;
  min-width: 0;
  padding: 8px 12px;
  background: #f3f4f6;
  border: 1px solid #e5e7eb;
  border-radius: 8px;
}
.rf-hcell {
  font-size: 10px;
  font-weight: 600;
  letter-spacing: 0.05em;
  text-transform: uppercase;
  color: #6b7280;
}
.rf-list-head-actions-wrap {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 200px;
  min-width: 200px;
  max-width: 200px;
  flex-shrink: 0;
  padding: 8px 10px;
  background: #f3f4f6;
  border: 1px solid #e5e7eb;
  border-radius: 8px;
  font-size: 10px;
  font-weight: 600;
  letter-spacing: 0.05em;
  text-transform: uppercase;
  color: #6b7280;
}
.rf-record-card {
  background: #ffffff;
  border: 1px solid #e5e7eb;
  border-radius: 10px 10px 0 0;
  margin-bottom: 0;
  overflow: hidden;
  transition: border-color 0.15s ease, box-shadow 0.15s ease;
}
.rf-record-card--active {
  border-color: #2563eb;
  box-shadow: 0 0 0 2px rgba(37, 99, 235, 0.22);
  background: linear-gradient(180deg, #ffffff 0%, #f8fafc 100%);
}
.rf-record-grid {
  display: grid;
  align-items: stretch;
  min-height: 56px;
}
.rf-record-cell {
  padding: 11px 14px;
  border-right: 1px solid #f3f4f6;
  display: flex;
  flex-direction: column;
  justify-content: center;
}
.rf-record-cell:last-child { border-right: none; }
.rf-record-cell--extra {
  font-size: 13px;
  font-weight: 600;
  color: #374151;
  line-height: 1.4;
}

.rf-act-btn > [data-testid="stButton"] > button {
  width: 100% !important;
  min-width: 4.5rem !important;
  height: auto !important;
  min-height: 38px !important;
  border-radius: 8px !important;
  border: 1px solid #e5e7eb !important;
  background: #ffffff !important;
  color: #4b5563 !important;
  font-size: 12px !important;
  font-weight: 600 !important;
  padding: 8px 10px !important;
  box-shadow: none !important;
  white-space: nowrap !important;
}
.rf-act-btn > [data-testid="stButton"] > button p {
  font-size: 12px !important;
  font-weight: 600 !important;
  color: #4b5563 !important;
  white-space: nowrap !important;
  line-height: 1.2 !important;
}
.rf-act-btn > [data-testid="stButton"] > button:hover {
  background: #f9fafb !important;
  border-color: #d1d5db !important;
  color: #111827 !important;
}
/* Botón de acción seleccionado (último clic) — azul */
.rf-act-btn.rf-act-selected > [data-testid="stButton"] > button,
.rf-act-btn.rf-act-selected > [data-testid="stButton"] > button p {
  background: #eff6ff !important;
  border-color: #2563eb !important;
  color: #1d4ed8 !important;
}
.rf-act-ok > [data-testid="stButton"] > button,
.rf-act-ok > [data-testid="stButton"] > button p {
  background: #f0fdf4 !important;
  border-color: #bbf7d0 !important;
  color: #059669 !important;
}
.rf-act-ok.rf-act-selected > [data-testid="stButton"] > button,
.rf-act-ok.rf-act-selected > [data-testid="stButton"] > button p {
  background: #eff6ff !important;
  border-color: #2563eb !important;
  color: #1d4ed8 !important;
}
.rf-act-pdf > [data-testid="stButton"] > button:hover {
  background: #eff6ff !important;
  border-color: #bfdbfe !important;
  color: #1d4ed8 !important;
}
.rf-act-pdf > [data-testid="stButton"] > button:hover p { color: #1d4ed8 !important; }
.rf-act-lock > [data-testid="stButton"] > button {
  opacity: 0.45 !important;
  cursor: not-allowed !important;
}

.sbadge {
  display: inline-flex; align-items: center; gap: 0.25rem;
  font-size: 0.6875rem; font-weight: 600;
  padding: 0.2rem 0.5rem; border-radius: 4px;
}
.sdot { width: 4px; height: 4px; border-radius: 50%; flex-shrink: 0; }
.sb-aprov { background: #f0fdf4; color: #059669; border: 1px solid #bbf7d0; }
.sb-aprov .sdot { background: #10b981; }
.sb-en-rango { background: #ecfdf5; color: #047857; border: 1px solid #a7f3d0; }
.sb-en-rango .sdot { background: #34d399; }
.sb-pend  { background: #fffbeb; color: #b45309; border: 1px solid #fde68a; }
.sb-pend  .sdot { background: #f59e0b; }
.sb-rech  { background: #fff1f2; color: #be123c; border: 1px solid #fecdd3; }
.sb-rech  .sdot { background: #f43f5e; }

.ico-btn > [data-testid="stButton"] > button {
  width: 30px !important; height: 30px !important; min-height: 0 !important;
  border-radius: 8px !important; border: 1px solid #E5E7EB !important;
  background: #FFFFFF !important; color: #6B7280 !important;
  font-size: 12px !important; padding: 0 !important;
  display: flex !important; align-items: center !important;
  justify-content: center !important; line-height: 1 !important;
  transition: border-color .12s, color .12s, background .12s !important;
  box-shadow: none !important;
}
.ico-btn > [data-testid="stButton"] > button p {
  font-size: 12px !important; color: #6B7280 !important;
  line-height: 1 !important; padding: 0 !important;
}
.ico-btn > [data-testid="stButton"] > button:hover {
  background: #f9fafb !important; color: #374151 !important;
  border-color: #d1d5db !important;
}
.ico-btn-ver > [data-testid="stButton"] > button:hover { background: #f0fdf4 !important; color: #059669 !important; border-color: #bbf7d0 !important; }
.ico-btn-ver > [data-testid="stButton"] > button:hover p { color: #059669 !important; }
.ico-btn-active > [data-testid="stButton"] > button { background: #f0fdf4 !important; color: #059669 !important; border-color: #86efac !important; }
.ico-btn-active > [data-testid="stButton"] > button p { color: #059669 !important; }
.ico-btn-aprov > [data-testid="stButton"] > button:hover { background: #f0fdf4 !important; color: #059669 !important; border-color: #bbf7d0 !important; }
.ico-btn-aprov > [data-testid="stButton"] > button:hover p { color: #059669 !important; }
.ico-btn-done > [data-testid="stButton"] > button { background: #f0fdf4 !important; color: #059669 !important; border-color: #bbf7d0 !important; cursor: default !important; }
.ico-btn-done > [data-testid="stButton"] > button p { color: #059669 !important; }
.ico-btn-pdf > [data-testid="stButton"] > button:hover { background: #eff6ff !important; color: #1d4ed8 !important; border-color: #bfdbfe !important; }
.ico-btn-pdf > [data-testid="stButton"] > button:hover p { color: #1d4ed8 !important; }
.ico-btn-lock > [data-testid="stButton"] > button { opacity: .4 !important; cursor: not-allowed !important; }

.rf-sig-box {
  background: #fafafa; border: 1px solid #e5e7eb;
  border-radius: 8px; padding: 1rem 1.1rem; margin-bottom: 0.75rem;
}
.rf-sig-title {
  font-size: 0.6875rem; font-weight: 600; color: #6b7280;
  margin-bottom: 0.75rem; letter-spacing: 0.05em; text-transform: uppercase;
}
.rf-approved-badge {
  display: inline-flex; align-items: center; gap: 0.35rem;
  background: #f0fdf4; color: #059669;
  border: 1px solid #bbf7d0;
  border-radius: 6px; padding: 0.25rem 0.6rem;
  font-size: 0.6875rem; font-weight: 600;
}

.rf-badge-pend  { display:inline-flex;align-items:center;gap:4px;background:#fffbeb;color:#b45309;border:1px solid #fde68a;border-radius:4px;padding:2px 8px;font-size:10px;font-weight:600; }
.rf-badge-aprov { display:inline-flex;align-items:center;gap:4px;background:#f0fdf4;color:#059669;border:1px solid #bbf7d0;border-radius:4px;padding:2px 8px;font-size:10px;font-weight:600; }
.rf-badge-rech  { display:inline-flex;align-items:center;gap:4px;background:#fff1f2;color:#be123c;border:1px solid #fecdd3;border-radius:4px;padding:2px 8px;font-size:10px;font-weight:600; }

.rf-section-title {
  font-size: 12px; font-weight: 600; letter-spacing: 0.06em;
  text-transform: uppercase; color: #6B7280; margin: 0 0 0.65rem;
  display: flex; align-items: center; gap: 0.5rem;
}
.rf-section-title::after { content:''; flex:1; height:1px; background:#e5e7eb; }

/* ── Calibración: panel + tabla (tarjeta blanca sobre verde, acentos esmeralda) ── */
.rf-panel.rf-calib-panel {
  background: #ffffff !important;
  border: 1px solid rgba(52, 211, 153, 0.22) !important;
  border-radius: 18px !important;
  box-shadow:
    0 0 0 1px rgba(255, 255, 255, 0.04) inset,
    0 16px 48px rgba(0, 0, 0, 0.22),
    0 6px 20px rgba(0, 0, 0, 0.12) !important;
  overflow: hidden;
}
.rf-calib-panel .rf-panel-head {
  background: linear-gradient(180deg, #f8fafc 0%, #ffffff 100%) !important;
  border-bottom: 1px solid rgba(52, 211, 153, 0.15) !important;
}
.rf-calib-panel .rf-panel-title {
  color: #022c22 !important;
  font-weight: 800 !important;
  letter-spacing: -0.02em !important;
}
.rf-calib-panel .rf-panel-body-inner {
  background: #ffffff !important;
  padding: 0 16px 16px !important;
}

.rf-cal-head-grid {
  display: grid;
  grid-template-columns: minmax(128px, 2.12fr) minmax(64px, 0.66fr) minmax(86px, 0.98fr) minmax(40px, 0.46fr) minmax(72px, 0.72fr) minmax(88px, 0.96fr) minmax(76px, 0.58fr);
  column-gap: 0.5rem;
  row-gap: 0;
  align-items: center;
  padding: 0;
  margin: 0;
  font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
}
.rf-cal-premium-head.rf-cal-head-grid {
  padding: 0.72rem 1.15rem;
  background: linear-gradient(135deg, #022c22 0%, #065f46 48%, #059669 88%, #10b981 100%);
  background-size: 200% 200%;
  animation: rf_calib_grad_move 12s ease-in-out infinite;
  color: #ecfdf5;
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  border: none;
  border-radius: 14px 14px 0 0;
  box-shadow: inset 0 -1px 0 rgba(255, 255, 255, 0.08);
}
.rf-cal-premium-head .rf-cal-head-ver {
  text-align: center;
  grid-column: 7;
  color: rgba(167, 243, 208, 0.95);
  letter-spacing: 0.14em;
}
/* Una “fila” = horizontalBlock de Streamlit; el padding nativo infla mucho el alto */
[data-testid="element-container"]:has([data-testid="stHorizontalBlock"] .rf-cal-btn-ver) {
  margin-top: 0 !important;
  margin-bottom: 0 !important;
}
[data-testid="stHorizontalBlock"]:has(.rf-cal-btn-ver) {
  gap: 0.35rem !important;
  align-items: center !important;
  padding: 0.2rem 1.1rem !important;
  margin: 0 !important;
  border-bottom: 1px solid #e2e8f0;
  border-left: 3px solid transparent;
  box-sizing: border-box;
  font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
  transition: background 0.14s ease, border-color 0.14s ease;
}
[data-testid="stVerticalBlockBorderWrapper"]
  [data-testid="element-container"]:nth-child(n + 3):nth-child(odd)
  [data-testid="stHorizontalBlock"]:has(.rf-cal-btn-ver) {
  background: #fafafa !important;
}
[data-testid="stHorizontalBlock"]:has(.rf-cal-btn-ver):hover {
  background: #f0fdf4 !important;
  border-left-color: #059669 !important;
}
[data-testid="stHorizontalBlock"]:has(.rf-cal-btn-ver) > div[data-testid="column"] {
  padding-top: 0 !important;
  padding-bottom: 0 !important;
  min-height: 0 !important;
}
[data-testid="stHorizontalBlock"]:has(.rf-cal-btn-ver) [data-testid="stVerticalBlock"] {
  gap: 0 !important;
}
[data-testid="stHorizontalBlock"]:has(.rf-cal-btn-ver) [data-testid="stMarkdownContainer"] {
  margin-bottom: 0 !important;
}
[data-testid="stHorizontalBlock"]:has(.rf-cal-btn-ver) [data-testid="stMarkdownContainer"] p {
  margin: 0 !important;
  padding: 0 !important;
  line-height: 1.28 !important;
}
[data-testid="stHorizontalBlock"]:has(.rf-cal-btn-ver) .rf-cal-pill {
  margin-top: 0 !important;
}
.rf-cal-cell-main {
  font-weight: 600;
  font-size: 13px;
  color: #0f172a;
  line-height: 1.28;
  letter-spacing: -0.014em;
  padding: 0;
}
.rf-cal-cell-mono {
  font-family: ui-monospace, "Cascadia Code", "Segoe UI Mono", monospace;
  font-size: 12px;
  color: #475569;
  font-weight: 600;
  padding: 0;
  font-variant-numeric: tabular-nums;
}
.rf-cal-cell {
  font-size: 12.5px;
  color: #64748b;
  padding: 0;
  font-weight: 500;
}
.rf-cal-cell-num {
  font-size: 13px;
  font-weight: 700;
  color: #047857;
  padding: 0;
  font-variant-numeric: tabular-nums;
}
.rf-cal-pill {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 10px;
  font-weight: 700;
  padding: 0.2rem 0.5rem;
  border-radius: 999px;
  letter-spacing: 0.03em;
  margin: 0;
  white-space: nowrap;
  box-shadow: 0 1px 2px rgba(15, 23, 42, 0.05);
}
.rf-cal-pill--ok { background: #f1f5f9; color: #334155; border: 1px solid #cbd5e1; }
.rf-cal-pill--vb { background: #e0f2fe; color: #075985; border: 1px solid #7dd3fc; }
.rf-cal-pill--good { background: #ecfdf5; color: #065f46; border: 1px solid #6ee7b7; }
.rf-cal-pill--bad { background: #fff1f2; color: #be123c; border: 1px solid #fecdd3; }
.rf-cal-pill--pend { background: #fffbeb; color: #b45309; border: 1px solid #fde68a; }
.rf-cal-btn-ver [data-testid="stButton"] > button,
.rf-cal-btn-ver [data-testid="stButton"] button[kind="primary"],
.rf-cal-btn-ver [data-testid="stButton"] button[kind="secondary"] {
  background: linear-gradient(135deg, #065f46 0%, #059669 50%, #34d399 100%) !important;
  background-color: #059669 !important;
  color: #ffffff !important;
  border: 1px solid rgba(6, 95, 70, 0.45) !important;
  font-weight: 700 !important;
  font-size: 10px !important;
  letter-spacing: 0.08em !important;
  text-transform: uppercase !important;
  border-radius: 10px !important;
  min-height: 1.45rem !important;
  padding-top: 0.12rem !important;
  padding-bottom: 0.12rem !important;
  box-shadow: 0 2px 12px rgba(5, 150, 105, 0.35), inset 0 1px 0 rgba(255, 255, 255, 0.2) !important;
  font-family: 'Inter', -apple-system, sans-serif !important;
}
.rf-cal-btn-ver [data-testid="stButton"] > button:hover,
.rf-cal-btn-ver [data-testid="stButton"] button:hover {
  background: linear-gradient(135deg, #047857 0%, #10b981 55%, #6ee7b7 100%) !important;
  border-color: #065f46 !important;
  color: #ffffff !important;
}
.rf-cal-btn-ver [data-testid="stButton"] > button p,
.rf-cal-btn-ver [data-testid="stButton"] button p {
  color: #ffffff !important;
  font-weight: 700 !important;
  font-size: 10px !important;
  letter-spacing: 0.08em !important;
}
.rf-cal-btn-ver [data-testid="stButton"] > button:hover p {
  color: #ffffff !important;
}
.rf-cal-premium-footer {
  background: linear-gradient(180deg, #ffffff 0%, #f8fafc 100%) !important;
  border-top: 1px solid rgba(52, 211, 153, 0.18) !important;
}
.rf-cal-premium-footer .rf-footer-info { font-size: 11px; color: #64748b; }
.rf-cal-premium-footer .rf-footer-info b { color: #022c22; }

/* Atrás + filtros: lectura sobre fondo verde oscuro */
.rf-atras > [data-testid="stButton"] > button {
  box-shadow: 0 4px 18px rgba(0, 0, 0, 0.2) !important;
  border-color: rgba(255, 255, 255, 0.35) !important;
  background: rgba(255, 255, 255, 0.98) !important;
}
[data-testid="stSelectbox"] [data-baseweb="select"] > div {
  border-radius: 10px !important;
}
[data-testid="stSelectbox"] [data-baseweb="select"]:focus-within > div {
  border-color: #059669 !important;
  box-shadow: 0 0 0 3px rgba(5, 150, 105, 0.14) !important;
}
[data-testid="stExpander"] details {
  border-radius: 12px !important;
  border: 1px solid rgba(52, 211, 153, 0.28) !important;
  background: rgba(255, 255, 255, 0.97) !important;
  box-shadow: 0 4px 20px rgba(0, 0, 0, 0.12) !important;
}

@media (max-width:700px) {
  [data-testid="stHorizontalBlock"] { flex-wrap: wrap !important; background-color: rgba(255, 255, 255, 0.5) !important; }
  [data-testid="stColumn"] { min-width: 120px !important; }
  .rf-list-head-unified { flex-direction: column; }
  .rf-list-head-actions-wrap {
    width: 100% !important; max-width: none !important; min-height: 40px;
  }
}
</style>
"""


# ── Helpers ───────────────────────────────────────────────────────────────────

def _badge(estado: str) -> str:
    if estado == "aprobado":
        return '<span class="sbadge sb-aprov"><span class="sdot"></span>Aprobado</span>'
    if estado == "rechazado":
        return '<span class="sbadge sb-rech"><span class="sdot"></span>Fuera rango</span>'
    return '<span class="sbadge sb-pend"><span class="sdot"></span>Pendiente</span>'


def _badge_vb(estado: str, vb_aprobado: bool) -> str:
    if vb_aprobado:
        return '<span class="sbadge sb-aprov"><span class="sdot"></span>VB Supervisor</span>'
    return _badge(estado)


def _calibracion_ultima_prueba_row(grp: pd.DataFrame) -> pd.Series:
    """Última prueba del grupo (orden por columna [Prueba] ascendente)."""
    if grp.empty:
        return grp.iloc[0]
    g = grp.copy()
    if "prueba" in g.columns:
        g["_p_ord"] = pd.to_numeric(g["prueba"], errors="coerce")
        g = g.sort_values(by=["_p_ord", "prueba"], ascending=[True, True], na_position="last")
    return g.iloc[-1]


def _badge_tecnico_calibracion(estado: str) -> str:
    """Estado técnico por margen (sin usar la palabra «Aprobado»)."""
    if estado == "aprobado":
        return '<span class="sbadge sb-en-rango"><span class="sdot"></span>En rango</span>'
    if estado == "rechazado":
        return '<span class="sbadge sb-rech"><span class="sdot"></span>Fuera de rango</span>'
    return '<span class="sbadge sb-pend"><span class="sdot"></span>Sin margen</span>'


def _badge_calibracion_lista(estado_tecnico_ultima: str, rec_id: str) -> str:
    """
    «Aprobado» solo si hay VB guardado y firma del supervisor en ese VB.
    Sin firma: «VB sin firma». Sin VB: estado técnico según última prueba.
    """
    aprob = st.session_state.get("rf_aprobaciones", {}).get(rec_id)
    firma_en_vb = isinstance(aprob, dict) and bool(aprob.get("firma_b64"))
    en_vb = rec_id in st.session_state.get("rf_aprobaciones", {})
    if en_vb and firma_en_vb:
        return '<span class="sbadge sb-aprov"><span class="sdot"></span>Aprobado</span>'
    if en_vb and not firma_en_vb:
        return '<span class="sbadge sb-pend"><span class="sdot"></span>VB sin firma</span>'
    return _badge_tecnico_calibracion(estado_tecnico_ultima)


def _calibracion_celda_fc_margen(grp: pd.DataFrame) -> str:
    """FC y margen de error siempre de la última prueba del grupo."""
    r_last = _calibracion_ultima_prueba_row(grp)
    fc_esc = html_module.escape(str(r_last.get("fc_serie", "—")))
    if "margen_error" not in grp.columns:
        return f"{fc_esc}<br><small style='color:#6B7280'>—</small>"
    err = pd.to_numeric(r_last.get("margen_error"), errors="coerce")
    sub = f"{float(err):+.2f}%" if pd.notna(err) else "—"
    parts = [html_module.escape(sub)]
    if len(grp) > 1:
        parts.append(html_module.escape(" · última prueba"))
    sub_html = "".join(parts)
    return f"{fc_esc}<br><small style='color:#6B7280'>{sub_html}</small>"


def _fmt_date(val) -> str:
    try:
        return pd.Timestamp(val).strftime("%d/%m/%Y")
    except Exception:
        return str(val)


def _sig_path(username: str) -> Path:
    return _SIGS_DIR / f"{username}.png"


def _load_firma_b64(username: str) -> str | None:
    p = _sig_path(username)
    if p.exists():
        data = base64.b64encode(p.read_bytes()).decode()
        return f"data:image/png;base64,{data}"
    return None


def _save_firma(username: str, file_bytes: bytes) -> str:
    _sig_path(username).write_bytes(file_bytes)
    data = base64.b64encode(file_bytes).decode()
    return f"data:image/png;base64,{data}"


def _initials(name: str) -> str:
    parts = name.split()
    if len(parts) >= 2:
        return (parts[0][0] + parts[-1][0]).upper()
    return name[:2].upper() if name else "?"


def _load_aprobaciones_persistidas(username: str) -> dict:
    """Carga VB persistidos por usuario para calibración."""
    if not _APROBACIONES_DB.exists():
        return {}
    try:
        raw = json.loads(_APROBACIONES_DB.read_text(encoding="utf-8"))
        data = raw.get(username, {})
        if isinstance(data, dict):
            return data
    except Exception:
        pass
    return {}


def _save_aprobaciones_persistidas(username: str, aprobaciones: dict) -> None:
    """Guarda VB persistidos por usuario en JSON local."""
    try:
        payload = {}
        if _APROBACIONES_DB.exists():
            payload = json.loads(_APROBACIONES_DB.read_text(encoding="utf-8"))
            if not isinstance(payload, dict):
                payload = {}
        payload[username] = aprobaciones
        _APROBACIONES_DB.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    except Exception:
        # No romper la UI si falla persistencia local.
        return


def _is_signed_approval(val) -> bool:
    """Aprobado real: existe VB con firma."""
    return isinstance(val, dict) and bool(val.get("firma_b64"))


def _calibracion_rec_id_from_row(row: pd.Series) -> str:
    """ID estable del registro agrupado (fundo-parcela-fc-fecha)."""
    fondo = row.get("fundo", "")
    parcela = row.get("parcela", "")
    fc = row.get("fc_serie", "")
    f = pd.to_datetime(row.get("fecha"), errors="coerce")
    fecha_key = f.date() if pd.notna(f) else row.get("fecha", "")
    return f"{fondo}__{parcela}__{fc}__{fecha_key}"


def _calibracion_row_key_suffix(rec_id: str) -> str:
    """Sufijo corto y seguro para keys de widgets (evita colisiones entre páginas)."""
    return hashlib.sha256(rec_id.encode("utf-8")).hexdigest()[:18]


def _calibracion_estado_pill_class(estado_txt: str) -> str:
    t = estado_txt.strip().lower()
    if t == "aprobado":
        return "ok"
    if "vb" in t:
        return "vb"
    if "fuera" in t:
        return "bad"
    if "rango" in t:
        return "good"
    return "pend"


# ── Topbar + Page head ────────────────────────────────────────────────────────

def _render_page_head(
    fmt_info: dict,
    total: int,
    *,
    extra_head_class: str = "",
    variant: str = "default",
) -> None:
    if variant == "calib":
        label = html_module.escape(str(fmt_info.get("label", "—")))
        icon = html_module.escape(str(fmt_info.get("icon", "📋")))
        st.markdown(f"""
    <div class="rf-page-head rf-calib-page-head">
      <div class="rf-calib-head-hero">
        <div class="rf-calib-head-icon" aria-hidden="true">{icon}</div>
        <div class="rf-calib-head-text">
          <div class="rf-calib-eyebrow">Formato de mantenimiento</div>
          <div class="rf-calib-title">{label}</div>
          <div class="rf-calib-sub">{total} registros · datos en tiempo real · CSOL_DIGIPROY</div>
        </div>
      </div>
    </div>
    """, unsafe_allow_html=True)
        return
    head_cls = "rf-page-head" + (f" {extra_head_class}" if extra_head_class else "")
    st.markdown(f"""
    <div class="{head_cls}">
      <div>
        <div class="rf-eyebrow">Formato de mantenimiento</div>
        <div class="rf-page-title">{fmt_info['label']}</div>
        <div class="rf-page-sub">{total} registros · datos en tiempo real · CSOL_DIGIPROY</div>
      </div>
    </div>
    """, unsafe_allow_html=True)


# ── Métricas ──────────────────────────────────────────────────────────────────

def _metrics_html(cards: list[dict], *, grid_extra_class: str = "") -> str:
    """
    cards = [
      {"label": str, "val": int, "chip_label": str, "chip_cls": str,
       "val_cls": str, "icon": str, "icon_cls": str, "accent_cls": str,
       "bar_pct": int|None, "bar_detail": str|None, "bar_color": str|None}
    ]
    """
    grid_cls = "rf-metrics-grid" + (f" {grid_extra_class}" if grid_extra_class else "")
    cols = " ".join([f"""
    <div class="rf-metric">
      <div class="rf-metric-top">
        <div class="rf-metric-label">{c['label']}</div>
        <div class="rf-metric-icon {c['icon_cls']}">{c['icon']}</div>
      </div>
      <div class="rf-metric-val {c['val_cls']}">{c['val']}</div>
      {"" if c.get("bar_pct") is None else f'''
      <div style="margin:0.5rem 0 0.15rem;">
        <div style="display:flex;justify-content:space-between;font-size:0.625rem;color:#9ca3af;margin-bottom:0.25rem;">
          <span>{c.get("bar_detail","")}</span><span>{c["bar_pct"]}%</span>
        </div>
        <div style="height:3px;background:#f1f5f9;border-radius:2px;overflow:hidden;">
          <div style="width:{min(c["bar_pct"],100)}%;height:100%;border-radius:2px;background:{c.get("bar_color", "#10B981")};"></div>
        </div>
      </div>
      '''}
      <div class="rf-metric-footer">
        <span class="rf-chip {c['chip_cls']}">{c['chip_label']}</span>
        <span>{c.get('footer_txt','')}</span>
      </div>
    </div>
    """ for c in cards])
    return f"""
    <style>
    .rf-metrics-grid {{
      display:grid; grid-template-columns:repeat(4,1fr); gap:12px; margin-bottom:20px;
    }}
    @media(max-width:900px){{.rf-metrics-grid{{grid-template-columns:1fr 1fr;}}}}
    </style>
    <div class="{grid_cls}">{cols}</div>
    """


# ── Firma section ─────────────────────────────────────────────────────────────

def _render_firma_section(username: str, display_name: str) -> None:
    firma_actual = _load_firma_b64(username)
    titulo = f"Firma de aprobación · {'cargada' if firma_actual else 'pendiente'}"
    with st.expander(titulo, expanded=False):
        st.markdown('<div class="rf-sig-box">', unsafe_allow_html=True)
        st.markdown('<div class="rf-sig-title">Firma · VB supervisor</div>', unsafe_allow_html=True)
        col_prev, col_up = st.columns([1, 1.2], gap="large")
        with col_prev:
            if firma_actual:
                st.image(firma_actual, width=200)
                st.markdown(f'<span class="rf-approved-badge">✔ &nbsp;{display_name}</span>', unsafe_allow_html=True)
            else:
                st.markdown("""<div style="height:80px;border:1px dashed #e5e7eb;border-radius:8px;
                  display:flex;align-items:center;justify-content:center;
                  background:#fafafa;color:#9ca3af;font-size:0.75rem;">Sin firma</div>""",
                    unsafe_allow_html=True)
        with col_up:
            uploaded = st.file_uploader("Firma", type=["png"],
                                        key="rf_firma_upload", label_visibility="collapsed")
            if uploaded is not None:
                new_b64 = _save_firma(username, uploaded.read())
                st.session_state["rf_firma_b64"] = new_b64
                st.success("Firma guardada.")
                st.rerun()
        st.markdown("</div>", unsafe_allow_html=True)


# ── Sin datos / placeholder ───────────────────────────────────────────────────

def _no_data_banner(fmt: dict, error: str = "") -> None:
    msg = "Sin registros en el período seleccionado."
    if error:
        msg = "La tabla de base de datos aún no está configurada para este formato."
    st.markdown(f"""
    <div style="display:flex;flex-direction:column;align-items:center;justify-content:center;
      min-height:260px;border-radius:8px;margin-top:8px;
      background:#ffffff;border:1px solid #e5e7eb;">
      <div style="text-align:center;padding:0 28px;">
        <div style="font-size:2rem;margin-bottom:12px;opacity:.35;">{fmt['icon']}</div>
        <div style="font-size:0.9375rem;font-weight:600;color:#111827;margin-bottom:6px;">{fmt['label']}</div>
        <div style="font-size:0.8125rem;color:#6b7280;line-height:1.6;max-width:320px;">{msg}</div>
        <div style="margin-top:1.25rem;font-size:0.6875rem;font-weight:500;color:#9ca3af;">
          Sin datos en el período
        </div>
      </div>
    </div>
    """, unsafe_allow_html=True)


def _view_placeholder() -> None:
    st.markdown("""
    <div style="display:flex;flex-direction:column;align-items:center;justify-content:center;
      min-height:260px;border-radius:8px;margin-top:0;
      background:#ffffff;border:1px solid #e5e7eb;">
      <div style="text-align:center;padding:0 28px;">
        <div style="width:48px;height:48px;border-radius:8px;margin:0 auto 14px;
          background:#f9fafb;border:1px solid #e5e7eb;
          display:flex;align-items:center;justify-content:center;font-size:20px;color:#9ca3af;">◇</div>
        <div style="font-size:0.875rem;font-weight:600;color:#111827;margin-bottom:6px;">
          Vista previa</div>
        <div style="font-size:0.8125rem;color:#6b7280;line-height:1.6;max-width:240px;">
          Selecciona un registro en la lista para ver el detalle.
        </div>
      </div>
    </div>""", unsafe_allow_html=True)


def _render_calibracion_color_table(grupo_activo: pd.DataFrame, rec_id: str) -> None:
    """Panel visual para calibración: resumen + tabla colorida de pruebas."""
    if grupo_activo.empty:
        _view_placeholder()
        return

    r0 = grupo_activo.iloc[0]
    g = grupo_activo.copy()
    if "prueba" in g.columns:
        g["_p_ord"] = pd.to_numeric(g["prueba"], errors="coerce")
        g = g.sort_values(by=["_p_ord", "prueba"], ascending=[True, True], na_position="last")
    else:
        g["_p_ord"] = range(1, len(g) + 1)

    ultima = _calibracion_ultima_prueba_row(g)
    estado_ultima = str(ultima.get("estado", "pendiente")).strip().lower()
    err_last = pd.to_numeric(ultima.get("margen_error"), errors="coerce")
    err_txt = f"{float(err_last):+.2f}%" if pd.notna(err_last) else "—"
    badge_html = _badge_calibracion_lista(estado_ultima, rec_id)

    head_html = f"""
    <style>
      .rf-calx-wrap {{
        border: 1px solid #dbeafe;
        background: linear-gradient(180deg, #eff6ff 0%, #f8fafc 42%, #ffffff 100%);
        border-radius: 14px;
        padding: 14px;
        margin-top: 2px;
      }}
      .rf-calx-head {{
        display: grid;
        grid-template-columns: 1.5fr 1fr 1fr;
        gap: 10px;
        margin-bottom: 12px;
      }}
      .rf-calx-card {{
        border: 1px solid #bfdbfe;
        background: #ffffff;
        border-radius: 12px;
        padding: 10px 12px;
      }}
      .rf-calx-k {{
        font-size: 0.68rem;
        text-transform: uppercase;
        letter-spacing: 0.04em;
        color: #64748b;
        margin-bottom: 4px;
      }}
      .rf-calx-v {{
        font-size: 0.9rem;
        font-weight: 700;
        color: #0f172a;
      }}
      .rf-calx-table {{
        width: 100%;
        border-collapse: collapse;
        background: #ffffff;
        border: 1px solid #e2e8f0;
        border-radius: 10px;
        overflow: hidden;
      }}
      .rf-calx-table th {{
        background: #1d4ed8;
        color: #ffffff;
        text-align: left;
        padding: 8px 10px;
        font-size: 0.72rem;
        letter-spacing: 0.03em;
        text-transform: uppercase;
      }}
      .rf-calx-table td {{
        border-top: 1px solid #e5e7eb;
        padding: 8px 10px;
        font-size: 0.78rem;
        color: #1f2937;
      }}
      .rf-calx-table tr:nth-child(even) td {{ background: #f8fafc; }}
      .rf-calx-err-ok {{ color: #059669; font-weight: 700; }}
      .rf-calx-err-bad {{ color: #dc2626; font-weight: 700; }}
      .rf-calx-err-na {{ color: #6b7280; }}
    </style>
    <div class="rf-calx-wrap">
      <div class="rf-calx-head">
        <div class="rf-calx-card">
          <div class="rf-calx-k">Registro</div>
          <div class="rf-calx-v">{html_module.escape(str(r0.get("fundo","—")))} · {html_module.escape(str(r0.get("parcela","—")))}</div>
        </div>
        <div class="rf-calx-card">
          <div class="rf-calx-k">Fecha / FC</div>
          <div class="rf-calx-v">{_fmt_date(r0.get("fecha"))} · {html_module.escape(str(r0.get("fc_serie","—")))}</div>
        </div>
        <div class="rf-calx-card">
          <div class="rf-calx-k">Estado último</div>
          <div class="rf-calx-v">{badge_html}</div>
        </div>
      </div>
      <div style="margin-bottom:10px;display:flex;justify-content:space-between;align-items:center;">
        <span style="font-size:0.74rem;color:#475569;">Último margen: <b>{html_module.escape(err_txt)}</b></span>
        <span style="font-size:0.72rem;color:#64748b;">Pruebas: <b>{len(g)}</b></span>
      </div>
      <table class="rf-calx-table">
        <thead>
          <tr>
            <th>#</th><th>Prueba</th><th>Margen error</th><th>Estado</th><th>Responsable</th><th>Observación</th>
          </tr>
        </thead>
        <tbody>
    """

    rows_html = ""
    for i, (_, row) in enumerate(g.iterrows(), start=1):
        pr = row.get("prueba", i)
        err = pd.to_numeric(row.get("margen_error"), errors="coerce")
        if pd.isna(err):
            err_class = "rf-calx-err-na"
            err_value = "—"
        else:
            err_class = "rf-calx-err-ok" if abs(float(err)) <= 5.0 else "rf-calx-err-bad"
            err_value = f"{float(err):+.2f}%"
        est = str(row.get("estado", "pendiente")).strip().lower()
        rows_html += (
            "<tr>"
            f"<td>{i}</td>"
            f"<td>{html_module.escape(str(pr))}</td>"
            f"<td><span class='{err_class}'>{html_module.escape(err_value)}</span></td>"
            f"<td>{_badge(est)}</td>"
            f"<td>{html_module.escape(str(row.get('responsable', '—')))}</td>"
            f"<td>{html_module.escape(str(row.get('observacion', '—')))}</td>"
            "</tr>"
        )

    st.markdown(head_html + rows_html + "</tbody></table></div>", unsafe_allow_html=True)


# ── Lista de registros: cabecera + tarjeta ancho completo + acciones debajo ───

def _rf_grid_cols_css(n_extra: int) -> str:
    """Columnas CSS grid: registro | *extras | estado."""
    ne = max(n_extra, 1)
    parts = ["minmax(0,1.9fr)"] + ["minmax(0,1fr)"] * ne + ["minmax(0,1.05fr)"]
    return " ".join(parts)


def _render_record_list_header(column_labels: list[str]) -> None:
    """
    column_labels: [título columna principal, …columnas extra…, estado].
    Debe coincidir con la fila: 1 bloque principal + len(labels)-2 extras + badge.
    """
    if len(column_labels) < 3:
        column_labels = list(column_labels) + ["—"] * (3 - len(column_labels))
    n_extra = len(column_labels) - 2
    tpl = _rf_grid_cols_css(n_extra)
    spans = "".join(
        f'<span class="rf-hcell">{html_module.escape(str(lbl))}</span>'
        for lbl in column_labels
    )
    st.markdown(
        f'<div class="rf-list-head-unified">'
        f'<div class="rf-list-head-cells" style="grid-template-columns:{tpl};">{spans}</div>'
        f'<div class="rf-list-head-actions-wrap">Acciones</div>'
        f"</div>",
        unsafe_allow_html=True,
    )


# ── Fila de registro: tarjeta única + acciones horizontales ───────────────────

def _render_record_row(
    primary: str, sub: str, extra_cells: list[str], badge_html: str,
    activo: bool,
    prefix: str, rec_id: str,
    aprobado: bool, puede_aprobar: bool,
    aprob_key: str, view_key: str,
) -> None:
    """Tarjeta a ancho completo; debajo, Ver / Aprobar / PDF. Acción reciente resaltada en azul."""
    uik = f"{prefix}ui_act"
    if uik not in st.session_state:
        st.session_state[uik] = {}
    last_act = st.session_state[uik].get(rec_id)

    n_extra = len(extra_cells)
    tpl = _rf_grid_cols_css(n_extra)
    card_cls = "rf-record-card rf-record-card--active" if activo else "rf-record-card"

    extras_html = "".join(
        f'<div class="rf-record-cell rf-record-cell--extra">{cell}</div>'
        for cell in extra_cells
    )
    inner = (
        f'<div class="{card_cls}"><div class="rf-record-grid" style="grid-template-columns:{tpl};">'
        f'<div class="rf-record-cell">'
        f'<div class="rf-td-main">{primary}</div>'
        f'<div class="rf-td-sub">{sub}</div></div>'
        f"{extras_html}"
        f'<div class="rf-record-cell">{badge_html}</div></div></div>'
    )

    ver_sel = (last_act == "ver") or (last_act is None and activo)
    ap_sel = last_act == "aprobar"
    pdf_sel = last_act == "pdf"

    st.markdown(inner, unsafe_allow_html=True)
    b1, b2, b3 = st.columns([1, 1, 1], gap="medium")
    with b1:
        vcls = "rf-act-btn rf-act-ver" + (" rf-act-selected" if ver_sel else "")
        st.markdown(f'<div class="{vcls}">', unsafe_allow_html=True)
        if st.button("Ver", key=f"{prefix}ver_{rec_id}", use_container_width=True):
            st.session_state[view_key] = rec_id
            st.session_state[uik][rec_id] = "ver"
            if prefix == "rf_":
                st.session_state["rf_modal_rec_id"] = rec_id
                st.session_state["rf_modal_open"] = True
            st.rerun()
        st.markdown("</div>", unsafe_allow_html=True)
    with b2:
        firma_actual = st.session_state.get("rf_firma_b64")
        can_sign_approve = puede_aprobar and (prefix != "rf_" or bool(firma_actual))
        if aprobado:
            ok_cls = "rf-act-btn rf-act-ok rf-act-selected"
            st.markdown(f'<div class="{ok_cls}">', unsafe_allow_html=True)
            st.button("VB", key=f"{prefix}apb_{rec_id}", disabled=True, use_container_width=True)
            st.markdown("</div>", unsafe_allow_html=True)
        elif can_sign_approve:
            acls = "rf-act-btn rf-act-aprob" + (" rf-act-selected" if ap_sel else "")
            st.markdown(f'<div class="{acls}">', unsafe_allow_html=True)
            if st.button("Aprobar", key=f"{prefix}apb_{rec_id}", use_container_width=True):
                if prefix == "rf_":
                    st.session_state[view_key] = rec_id
                    st.session_state[uik][rec_id] = "aprobar"
                    st.session_state["rf_modal_rec_id"] = rec_id
                    st.session_state["rf_modal_open"] = True
                else:
                    user = st.session_state.get("user", {})
                    st.session_state[aprob_key][rec_id] = {
                        "firma_b64": firma_actual,
                        "supervisor": user.get("name", "") or user.get("username", ""),
                    }
                    if prefix == "rf_":
                        username = user.get("username", "anonimo")
                        _save_aprobaciones_persistidas(username, st.session_state.get(aprob_key, {}))
                    st.session_state[view_key] = rec_id
                    st.session_state[uik][rec_id] = "aprobar"
                st.rerun()
            st.markdown("</div>", unsafe_allow_html=True)
        else:
            st.markdown('<div class="rf-act-btn rf-act-lock">', unsafe_allow_html=True)
            st.button("Aprobar", key=f"{prefix}apb_{rec_id}", disabled=True, use_container_width=True)
            st.markdown("</div>", unsafe_allow_html=True)
    with b3:
        pcls = "rf-act-btn rf-act-pdf" + (" rf-act-selected" if pdf_sel else "")
        st.markdown(f'<div class="{pcls}">', unsafe_allow_html=True)
        if st.button("PDF", key=f"{prefix}pdf_{rec_id}", use_container_width=True):
            if prefix == "rf_":
                st.session_state[view_key] = rec_id
                st.session_state[uik][rec_id] = "pdf"
                st.session_state["rf_modal_rec_id"] = rec_id
                st.session_state["rf_modal_open"] = True
            else:
                st.session_state[uik][rec_id] = "pdf"
            st.rerun()
        st.markdown("</div>", unsafe_allow_html=True)
    st.markdown(
        '<div style="height:2px;margin-bottom:10px" aria-hidden="true"></div>',
        unsafe_allow_html=True,
    )


@st.dialog("Vista previa PDF", width="large")
def _render_calibracion_pdf_modal(
    rec_id: str,
    grp: pd.DataFrame,
    user: dict,
    aprob_key: str = "rf_aprobaciones",
) -> None:
    """Modal con vista previa y acciones de aprobación/descarga."""
    _ks_md = _calibracion_row_key_suffix(rec_id)
    aprobacion = st.session_state[aprob_key].get(rec_id, {})
    html_doc = build_formato_html(
        grp,
        firma_supervisor=aprobacion.get("firma_b64") if isinstance(aprobacion, dict) else None,
        nombre_supervisor=aprobacion.get("supervisor", "") if isinstance(aprobacion, dict) else "",
    )

    r = grp.iloc[0]
    st.caption(
        f'{r.get("fundo","—")} · {r.get("parcela","—")} · {_fmt_date(r.get("fecha"))}'
    )
    _components.html(html_doc, height=900, scrolling=True)

    c1, c2, c3 = st.columns([1, 1, 1], gap="small")
    with c1:
        aprobado = _is_signed_approval(st.session_state[aprob_key].get(rec_id))
        firma_actual = st.session_state.get("rf_firma_b64")
        puede_aprobar = user.get("role") in ("admin", "supervisor")
        can_sign_approve = puede_aprobar and bool(firma_actual)
        _md_apb_key = f"rf_md_apb_{_ks_md}"
        _md_dis_key = f"rf_md_dis_{_ks_md}"
        if aprobado:
            st.button("VB", disabled=True, use_container_width=True, key=f"rf_md_ok_{_ks_md}")
        elif can_sign_approve:
            if st.button("Aprobar", use_container_width=True, key=_md_apb_key):
                st.session_state[aprob_key][rec_id] = {
                    "firma_b64": firma_actual,
                    "supervisor": user.get("name", "") or user.get("username", ""),
                }
                username = user.get("username", "anonimo")
                _save_aprobaciones_persistidas(username, st.session_state.get(aprob_key, {}))
                st.rerun()
        else:
            st.button("Aprobar", disabled=True, use_container_width=True, key=_md_dis_key)

    with c2:
        pdf_cache_key = f"rf_pdf_blob_{rec_id}"
        if pdf_cache_key not in st.session_state:
            with st.spinner("Preparando PDF…"):
                st.session_state[pdf_cache_key] = html_to_pdf_bytes(html_doc)
        st.download_button(
            "⬇ Descargar PDF",
            data=st.session_state[pdf_cache_key],
            file_name=f'calibracion_{r.get("fundo","x")}_{str(r.get("fecha",""))[:10]}.pdf',
            mime="application/pdf",
            key=f"rf_md_dl_{_ks_md}",
            use_container_width=True,
        )

    with c3:
        if st.button("Cerrar", key=f"rf_md_close_{_ks_md}", use_container_width=True):
            st.session_state["rf_modal_open"] = False
            st.session_state["rf_modal_rec_id"] = None
            st.rerun()


# ── Paginación ────────────────────────────────────────────────────────────────

def _pag_controls(
    pag_key: str,
    pagina_actual: int,
    n_paginas: int,
    n_total: int,
    prefix: str,
    *,
    extra_footer_class: str = "",
) -> None:
    """Footer de paginación tipo referencia HTML."""
    foot_cls = "rf-panel-footer" + (f" {extra_footer_class}" if extra_footer_class else "")
    st.markdown(f"""
    <div class="{foot_cls}">
      <div class="rf-footer-info">
        Mostrando <b>{min(pagina_actual * 10, n_total)}</b> de <b>{n_total}</b> registros
      </div>
    </div>
    """, unsafe_allow_html=True)
    p1, p2, p3 = st.columns([1, 6, 1])
    with p1:
        if st.button("‹", key=f"{prefix}pg_prev", disabled=pagina_actual <= 1,
                     use_container_width=True):
            st.session_state[pag_key] = pagina_actual - 1
            st.rerun()
    with p2:
        st.markdown(
            f'<div style="text-align:center;font-size:12px;font-weight:400;color:#6B7280;padding-top:6px;">'
            f'Pág. {pagina_actual} / {n_paginas}</div>',
            unsafe_allow_html=True,
        )
    with p3:
        if st.button("›", key=f"{prefix}pg_next", disabled=pagina_actual >= n_paginas,
                     use_container_width=True):
            st.session_state[pag_key] = pagina_actual + 1
            st.rerun()


# ══════════════════════════════════════════════════════════════════════════════
#  Menú de formatos (pantalla inicial del módulo)
# ══════════════════════════════════════════════════════════════════════════════

def _show_riego_menu() -> None:
    st.markdown("""
    <div class="rf-menu-hero">
      <div class="rf-menu-hero-title">Formatos de riego</div>
      <div class="rf-menu-hero-sub">
        Revisa registros, métricas y aprobaciones por formato. Conexión CSOL_DIGIPROY.
      </div>
    </div>
    """, unsafe_allow_html=True)

    h1, _ = st.columns([1, 4])
    with h1:
        st.markdown('<div class="rf-menu-home">', unsafe_allow_html=True)
        if st.button("← Inicio", key="rf_menu_home", use_container_width=True):
            st.session_state["current_page"] = "home"
            st.rerun()
        st.markdown("</div>", unsafe_allow_html=True)

    st.markdown("<div style='height:4px'></div>", unsafe_allow_html=True)
    cols = st.columns(4, gap="medium")
    for col, fmt in zip(cols, _FORMATOS):
        k = fmt["key"]
        desc = fmt.get("menu_desc", "")
        with col:
            st.markdown(
                f'<div class="rf-menu-tile-wrap rf-menu-tile--{k}">'
                f'<div class="rf-menu-tile-body">'
                f'<div class="rf-menu-tile-icon">{fmt["icon"]}</div>'
                f'<p class="rf-menu-tile-title">{fmt["label"]}</p>'
                f'<p class="rf-menu-tile-desc">{desc}</p>'
                f"</div>",
                unsafe_allow_html=True,
            )
            st.markdown('<div class="rf-menu-tile-btn">', unsafe_allow_html=True)
            if st.button("Abrir →", key=f"rf_menu_pick_{k}", use_container_width=True):
                st.session_state["rf_formato_activo"] = k
                st.session_state["rf_vista"] = "formato"
                st.rerun()
            st.markdown("</div></div>", unsafe_allow_html=True)


# ══════════════════════════════════════════════════════════════════════════════
#  Página principal
# ══════════════════════════════════════════════════════════════════════════════

def show_riego_formatos() -> None:
    if "rf_formato_activo" not in st.session_state:
        st.session_state["rf_formato_activo"] = "calibracion"
    if "rf_vista" not in st.session_state:
        st.session_state["rf_vista"] = "menu"

    _calib_neutral = (
        st.session_state["rf_vista"] != "menu"
        and st.session_state["rf_formato_activo"] == "calibracion"
    )
    if _calib_neutral:
        st.markdown(MSAAS_RIEGO_CALIB_NEUTRAL_SHELL_CSS, unsafe_allow_html=True)
    else:
        st.markdown(MSAAS_DASHBOARD_PAGE_SHELL_CSS, unsafe_allow_html=True)
        st.markdown(MSAAS_DASHBOARD_BG_OVERLAY_HTML, unsafe_allow_html=True)
    st.markdown(_CSS, unsafe_allow_html=True)

    user         = st.session_state.get("user", {})
    username     = user.get("username", "anonimo")
    display_name = user.get("name", username)
    if "rf_firma_b64" not in st.session_state:
        st.session_state["rf_firma_b64"] = _load_firma_b64(username)
    if ("rf_aprobaciones" not in st.session_state or
            st.session_state.get("rf_aprobaciones_owner") != username):
        st.session_state["rf_aprobaciones"] = _load_aprobaciones_persistidas(username)
        st.session_state["rf_aprobaciones_owner"] = username

    if st.session_state["rf_vista"] == "menu":
        _show_riego_menu()
        return

    fmt_activo = st.session_state["rf_formato_activo"]
    fmt_info   = next((f for f in _FORMATOS if f["key"] == fmt_activo), _FORMATOS[0])

    b1, _ = st.columns([1, 5], gap="small")
    with b1:
        st.markdown('<div class="rf-atras">', unsafe_allow_html=True)
        if st.button("← Atrás", key="rf_atras_menu", use_container_width=True):
            st.session_state["rf_vista"] = "menu"
            st.rerun()
        st.markdown("</div>", unsafe_allow_html=True)

    if fmt_activo == "calibracion":
        _show_calibracion(user, username, display_name, fmt_info)
    elif fmt_activo == "losa":
        _show_losa(user, fmt_info)
    elif fmt_activo == "fertiductos":
        _show_fertiductos(user, fmt_info)
    elif fmt_activo == "presiones":
        _show_presiones(user, fmt_info)


# ══════════════════════════════════════════════════════════════════════════════
#  Calibración de Fertímetros
# ══════════════════════════════════════════════════════════════════════════════

def _render_calib_classic_operaciones(
    user: dict,
    username: str,
    display_name: str,
    fmt_info: dict,
    df: pd.DataFrame,
) -> None:
    """Filtros, tabla con Ver/Aprobar/PDF, paginación y tabla completa (Streamlit)."""
    fundos = ["Todos"] + sorted(df["fundo"].dropna().unique().tolist())
    estados = ["Todos", "aprobado", "rechazado", "pendiente"]
    f1, f2, f3 = st.columns(3)
    with f1:
        sel_fundo = st.selectbox("Fundo", fundos, key="rf_fundo")
    with f2:
        sel_estado = st.selectbox("Estado", estados, key="rf_estado")
    with f3:
        sel_dias = st.selectbox(
            "Período",
            [7, 15, 30, 60, 90],
            index=2,
            key="rf_dias",
            format_func=lambda x: f"Últimos {x} días",
        )
    if sel_dias != 30:
        with st.spinner("Actualizando…"):
            df = cargar_calibraciones(dias=sel_dias)
        if df.empty:
            st.warning("Sin datos para ese período.")
            return

    vista = df.copy()
    if sel_fundo != "Todos":
        vista = vista[vista["fundo"] == sel_fundo]
    if sel_estado != "Todos":
        vista = vista[vista["estado"] == sel_estado]

    vista_grp = vista.copy()
    vista_grp["_fk"] = pd.to_datetime(vista_grp["fecha"], errors="coerce").dt.date
    grupos: list[tuple[str, pd.DataFrame]] = []
    for key, grp in vista_grp.groupby(
        ["fundo", "parcela", "fc_serie", "_fk"], sort=False, dropna=False
    ):
        rec_id = _calibracion_rec_id_from_row(grp.iloc[0])
        grupos.append((rec_id, grp.drop(columns=["_fk"])))

    if not grupos:
        st.info("No hay registros para los filtros seleccionados.")
        return

    if "rf_view_key" not in st.session_state:
        st.session_state["rf_view_key"] = None
    if "rf_pagina" not in st.session_state:
        st.session_state["rf_pagina"] = 1
    if "rf_modal_open" not in st.session_state:
        st.session_state["rf_modal_open"] = False
    if "rf_modal_rec_id" not in st.session_state:
        st.session_state["rf_modal_rec_id"] = None

    _por_pagina = 10
    n_total = len(grupos)
    n_paginas = max(1, -(-n_total // _por_pagina))
    pagina_actual = max(1, min(st.session_state["rf_pagina"], n_paginas))
    inicio = (pagina_actual - 1) * _por_pagina
    grupos_pagina = grupos[inicio : inicio + _por_pagina]

    st.markdown(
        f"""
    <div class="rf-panel rf-calib-panel">
      <div class="rf-panel-head">
        <div class="rf-panel-title">Registros</div>
        <span style="font-size:12px;font-weight:500;color:#64748b;">{n_total} total</span>
      </div>
      <div class="rf-panel-body-inner">
    """,
        unsafe_allow_html=True,
    )

    _pad_l, _cal_main, _pad_r = st.columns([0.12, 0.76, 0.12], gap="medium")
    with _cal_main:
        with st.container(border=True):
            st.markdown(
                """
                <div class="rf-cal-head-grid rf-cal-premium-head">
                  <span>Registro</span><span>FC Serie</span><span>Fecha</span><span>Pruebas</span>
                  <span>Margen (últ.)</span><span>Estado</span><span class="rf-cal-head-ver">Ver</span>
                </div>
                """,
                unsafe_allow_html=True,
            )

            for idx, (rec_id, grp) in enumerate(grupos_pagina):
                r = grp.iloc[0]
                r_ult = _calibracion_ultima_prueba_row(grp)
                estado_ult = str(r_ult.get("estado", "pendiente")).strip().lower()
                err = pd.to_numeric(r_ult.get("margen_error"), errors="coerce")
                err_txt = "—" if pd.isna(err) else f"{float(err):+.2f}%"

                firmado = _is_signed_approval(st.session_state["rf_aprobaciones"].get(rec_id))
                en_vb = rec_id in st.session_state.get("rf_aprobaciones", {})
                if firmado:
                    estado_txt = "Aprobado"
                elif en_vb:
                    estado_txt = "VB sin firma"
                elif estado_ult == "aprobado":
                    estado_txt = "En rango"
                elif estado_ult == "rechazado":
                    estado_txt = "Fuera de rango"
                else:
                    estado_txt = "Pendiente"

                ks = _calibracion_row_key_suffix(rec_id)
                pill_cls = _calibracion_estado_pill_class(estado_txt)
                col0, col1, col2, col3, col4, col5, col6 = st.columns(
                    [2.12, 0.66, 0.98, 0.46, 0.72, 0.96, 0.58],
                    gap="xxsmall",
                    vertical_alignment="top",
                )
                with col0:
                    st.markdown(
                        f"<div class='rf-cal-cell-main'>{html_module.escape(str(r.get('fundo', '—')))} · "
                        f"{html_module.escape(str(r.get('parcela', '—')))}</div>",
                        unsafe_allow_html=True,
                    )
                with col1:
                    st.markdown(
                        f"<div class='rf-cal-cell-mono'>{html_module.escape(str(r.get('fc_serie', '—')))}</div>",
                        unsafe_allow_html=True,
                    )
                with col2:
                    st.markdown(
                        f"<div class='rf-cal-cell'>{html_module.escape(_fmt_date(r.get('fecha')))}</div>",
                        unsafe_allow_html=True,
                    )
                with col3:
                    st.markdown(f"<div class='rf-cal-cell-num'>{len(grp)}</div>", unsafe_allow_html=True)
                with col4:
                    st.markdown(
                        f"<div class='rf-cal-cell-mono'>{html_module.escape(err_txt)}</div>",
                        unsafe_allow_html=True,
                    )
                with col5:
                    st.markdown(
                        f"<span class='rf-cal-pill rf-cal-pill--{pill_cls}'>{html_module.escape(estado_txt)}</span>",
                        unsafe_allow_html=True,
                    )
                with col6:
                    st.markdown('<div class="rf-cal-btn-ver">', unsafe_allow_html=True)
                    if st.button(
                        "Ver",
                        key=f"rf_cv_ver_{ks}",
                        type="primary",
                        use_container_width=True,
                        help="Vista previa, aprobar y descargar PDF",
                    ):
                        st.session_state["rf_view_key"] = rec_id
                        st.session_state["rf_modal_rec_id"] = rec_id
                        st.session_state["rf_modal_open"] = True
                        st.rerun()
                    st.markdown("</div>", unsafe_allow_html=True)

            _pag_controls(
                "rf_pagina",
                pagina_actual,
                n_paginas,
                n_total,
                "rf_",
                extra_footer_class="rf-cal-premium-footer",
            )

    st.markdown("</div></div>", unsafe_allow_html=True)

    if st.session_state.get("rf_modal_open") and st.session_state.get("rf_modal_rec_id"):
        rec_modal = st.session_state.get("rf_modal_rec_id")
        grupo_modal = next((grp for rid, grp in grupos if rid == rec_modal), None)
        if grupo_modal is not None:
            _render_calibracion_pdf_modal(rec_modal, grupo_modal, user)
        else:
            st.session_state["rf_modal_open"] = False
            st.session_state["rf_modal_rec_id"] = None

    with st.expander("Tabla completa"):
        cols_show = [
            c
            for c in [
                "fundo",
                "parcela",
                "fc_serie",
                "fecha",
                "responsable",
                "margen_error",
                "estado",
                "fertiducto",
                "solucion",
                "observacion",
            ]
            if c in vista.columns
        ]
        sub_df = vista[cols_show]
        try:
            styled = sub_df.style.set_table_styles(
                [
                    {
                        "selector": "th",
                        "props": [
                            ("background-color", "#065f46"),
                            ("color", "#ecfdf5"),
                            ("font-weight", "700"),
                            ("border", "1px solid #047857"),
                            ("padding", "8px 10px"),
                        ],
                    },
                    {
                        "selector": "td",
                        "props": [
                            ("background-color", "#ffffff"),
                            ("border", "1px solid #e2e8f0"),
                            ("padding", "6px 10px"),
                        ],
                    },
                ]
            )
            st.dataframe(styled, use_container_width=True, hide_index=True)
        except Exception:
            st.dataframe(sub_df, use_container_width=True, hide_index=True)


def _show_calibracion(user: dict, username: str, display_name: str, fmt_info: dict) -> None:
    with st.spinner("Conectando a la base de datos…"):
        df = cargar_calibraciones(dias=30)

    error = df.attrs.get("error", "")
    rec_ids: set[str] = set()
    if not df.empty:
        rec_ids = {_calibracion_rec_id_from_row(row) for _, row in df.iterrows()}
    total = len(rec_ids)
    aprov_map = st.session_state.get("rf_aprobaciones", {})
    aprobados = sum(1 for rec_id in rec_ids if _is_signed_approval(aprov_map.get(rec_id)))
    pendientes = max(total - aprobados, 0)
    # Indicador técnico por registro agrupado: alguna prueba fuera de rango.
    fuera_rango = 0
    if not df.empty:
        vista_kpi = df.copy()
        vista_kpi["_fk"] = pd.to_datetime(vista_kpi["fecha"], errors="coerce").dt.date
        for _, grp in vista_kpi.groupby(["fundo", "parcela", "fc_serie", "_fk"], sort=False, dropna=False):
            grp_clean = grp.drop(columns=["_fk"])
            estados_grp = grp_clean["estado"].astype(str).str.strip().str.lower() if "estado" in grp_clean.columns else pd.Series(dtype=str)
            if (estados_grp == "rechazado").any():
                fuera_rango += 1
    efic_pct = round(aprobados / total * 100) if total else 0

    _render_page_head(fmt_info, total, variant="calib")

    # Métricas
    st.markdown(_metrics_html([
        {"label": "Eficiencia global", "val": f"{efic_pct}%",
         "chip_label": f"✅ {aprobados} aprobados", "chip_cls": "chip-calib-prime",
         "val_cls": "v-calib-prime", "icon": "📊", "icon_cls": "ic-calib-prime",
         "accent_cls": "ma-calib", "bar_pct": efic_pct, "bar_detail": "Progreso mensual",
         "bar_color": "#059669",
         "footer_txt": ""},
        {"label": "Aprobados", "val": aprobados,
         "chip_label": "VB + firma", "chip_cls": "chip-calib-prime",
         "val_cls": "v-calib-prime", "icon": "✅", "icon_cls": "ic-calib-prime",
         "accent_cls": "ma-calib", "footer_txt": "registros"},
        {"label": "Pendientes", "val": pendientes,
         "chip_label": "Sin firma", "chip_cls": "chip-calib-warn",
         "val_cls": "v-gold", "icon": "⏳", "icon_cls": "ic-gold",
         "accent_cls": "ma-calib", "footer_txt": "registros"},
        {"label": "Total registros", "val": total,
         "chip_label": f"+ {fuera_rango} fuera de rango", "chip_cls": "chip-calib-accent",
         "val_cls": "v-violet", "icon": "📋", "icon_cls": "ic-violet",
         "accent_cls": "ma-calib", "footer_txt": "en período"},
    ], grid_extra_class="rf-metrics--calib"), unsafe_allow_html=True)

    # Firma
    if user.get("role") in ("admin", "supervisor"):
        _render_firma_section(username, display_name)

    if df.attrs.get("error"):
        st.error(f"Error de conexión: {df.attrs['error']}")
        return
    if df.empty:
        _no_data_banner(fmt_info, error)
        return

    _render_calib_classic_operaciones(user, username, display_name, fmt_info, df)


# ══════════════════════════════════════════════════════════════════════════════
#  Evaluación de Losa de Filtrados
# ══════════════════════════════════════════════════════════════════════════════

def _show_losa(user: dict, fmt_info: dict) -> None:
    for k, v in [("losa_aprobaciones",{}),("losa_view_key",None),("losa_pagina",1)]:
        if k not in st.session_state:
            st.session_state[k] = v

    with st.spinner("Conectando a la base de datos…"):
        df = cargar_losa_filtrados(dias=30)
    error = df.attrs.get("error","")
    total    = len(df) if not df.empty else 0
    buenos   = int((df["estado_general"]=="bueno").sum())       if not df.empty and "estado_general" in df.columns else 0
    regulares= int((df["estado_general"]=="regular").sum())     if not df.empty and "estado_general" in df.columns else 0
    defic    = int((df["estado_general"]=="deficiente").sum())  if not df.empty and "estado_general" in df.columns else 0

    _render_page_head(fmt_info, total)
    st.markdown(_metrics_html([
        {"label":"Total registros","val":total,"chip_label":"período actual","chip_cls":"chip-green",
         "val_cls":"v-green","icon":"📋","icon_cls":"ic-green","accent_cls":"ma-green","footer_txt":"evaluaciones"},
        {"label":"Estado Bueno","val":buenos,"chip_label":"Óptimo","chip_cls":"chip-green",
         "val_cls":"v-green","icon":"✅","icon_cls":"ic-green","accent_cls":"ma-green","footer_txt":"registros"},
        {"label":"Estado Regular","val":regulares,"chip_label":"Revisión","chip_cls":"chip-gold",
         "val_cls":"v-gold","icon":"⚠️","icon_cls":"ic-gold","accent_cls":"ma-gold","footer_txt":"registros"},
        {"label":"Deficiente","val":defic,"chip_label":"Urgente","chip_cls":"chip-rose",
         "val_cls":"v-rose","icon":"🔴","icon_cls":"ic-rose","accent_cls":"ma-rose","footer_txt":"registros"},
    ]), unsafe_allow_html=True)

    if df.empty:
        _no_data_banner(fmt_info, error)
        return

    _generic_format_view(df=df, user=user, fmt_info=fmt_info,
        prefix="losa_", view_key="losa_view_key",
        aprob_key="losa_aprobaciones", pag_key="losa_pagina",
        fundo_sel_key="losa_fundo", estado_sel_key="losa_estado",
        dias_key="losa_dias", estado_col="estado_general",
        estados_opts=["Todos","bueno","regular","deficiente"],
        row_fn=_losa_row, preview_fn=_losa_html_preview,
        table_headers=["Registro","Tipo Filtro","Estado"],
    )


def _losa_row(r) -> tuple[str,str,list[str],str]:
    est = str(r.get("estado_general","—"))
    badge_cls = {"bueno":"sb-aprov","regular":"sb-pend","deficiente":"sb-rech"}.get(est,"sb-pend")
    badge = f'<span class="sbadge {badge_cls}"><span class="sdot"></span>{est.capitalize()}</span>'
    return (
        f"{r.get('fundo','—')} · {r.get('parcela','—')}",
        f"{_fmt_date(r.get('fecha'))} · ΔP {r.get('delta_presion','—')} bar",
        [str(r.get("tipo_filtro","—"))],
        badge,
    )


def _losa_html_preview(row, aprobado: bool) -> None:
    ap_html = ('<div style="background:#f0fdf4;color:#059669;border:1px solid #bbf7d0;'
               'border-radius:6px;padding:8px 12px;font-size:0.75rem;font-weight:600;margin-top:12px;">'
               'Aprobado por supervisor</div>' if aprobado else "")
    est = str(row.get("estado_general","—"))
    html = _detail_html_template(
        icon="🔬", title="Evaluación de Losa de Filtrados",
        fundo=row.get("fundo","—"), fecha=_fmt_date(row.get("fecha")),
        header_color="#0b6e4f",
        fields=[
            ("Fundo / Sub-fundo", row.get("fundo","—")),
            ("Parcela", row.get("parcela","—")),
            ("Fecha", _fmt_date(row.get("fecha"))),
            ("Responsable", row.get("responsable","—")),
            ("Tipo de Filtro", row.get("tipo_filtro","—")),
            ("Estado del Filtro", row.get("estado_filtro","—")),
            ("Presión Entrada (bar)", row.get("presion_entrada","—")),
            ("Presión Salida (bar)", row.get("presion_salida","—")),
            ("ΔP Diferencial (bar)", row.get("delta_presion","—")),
            ("Estado General", est.capitalize()),
            ("Observación", row.get("observacion","Sin observaciones.")),
        ],
        ap_html=ap_html,
    )
    _components.html(html, height=540, scrolling=True)


# ══════════════════════════════════════════════════════════════════════════════
#  Evaluación de Fertiductos
# ══════════════════════════════════════════════════════════════════════════════

def _show_fertiductos(user: dict, fmt_info: dict) -> None:
    for k, v in [("ferti_aprobaciones",{}),("ferti_view_key",None),("ferti_pagina",1)]:
        if k not in st.session_state:
            st.session_state[k] = v

    with st.spinner("Conectando a la base de datos…"):
        df = cargar_fertiductos(dias=30)
    error = df.attrs.get("error","")
    total    = len(df) if not df.empty else 0
    buenos   = int((df["estado_fisico"]=="bueno").sum())   if not df.empty and "estado_fisico" in df.columns else 0
    regulares= int((df["estado_fisico"]=="regular").sum()) if not df.empty and "estado_fisico" in df.columns else 0
    malos    = int((df["estado_fisico"]=="malo").sum())    if not df.empty and "estado_fisico" in df.columns else 0

    _render_page_head(fmt_info, total)
    st.markdown(_metrics_html([
        {"label":"Total registros","val":total,"chip_label":"período actual","chip_cls":"chip-green",
         "val_cls":"v-green","icon":"📋","icon_cls":"ic-green","accent_cls":"ma-green","footer_txt":"líneas"},
        {"label":"Estado Bueno","val":buenos,"chip_label":"Sin fugas","chip_cls":"chip-green",
         "val_cls":"v-green","icon":"✅","icon_cls":"ic-green","accent_cls":"ma-green","footer_txt":"registros"},
        {"label":"Estado Regular","val":regulares,"chip_label":"Revisión","chip_cls":"chip-gold",
         "val_cls":"v-gold","icon":"⚠️","icon_cls":"ic-gold","accent_cls":"ma-gold","footer_txt":"registros"},
        {"label":"Estado Malo","val":malos,"chip_label":"Intervención","chip_cls":"chip-rose",
         "val_cls":"v-rose","icon":"🔴","icon_cls":"ic-rose","accent_cls":"ma-rose","footer_txt":"registros"},
    ]), unsafe_allow_html=True)

    if df.empty:
        _no_data_banner(fmt_info, error)
        return

    _generic_format_view(df=df, user=user, fmt_info=fmt_info,
        prefix="ferti_", view_key="ferti_view_key",
        aprob_key="ferti_aprobaciones", pag_key="ferti_pagina",
        fundo_sel_key="ferti_fundo", estado_sel_key="ferti_estado",
        dias_key="ferti_dias", estado_col="estado_fisico",
        estados_opts=["Todos","bueno","regular","malo"],
        row_fn=_ferti_row, preview_fn=_ferti_html_preview,
        table_headers=["Registro","Fertiducto","Estado"],
    )


def _ferti_row(r) -> tuple[str,str,list[str],str]:
    est = str(r.get("estado_fisico","—"))
    badge_cls = {"bueno":"sb-aprov","regular":"sb-pend","malo":"sb-rech"}.get(est,"sb-pend")
    badge = f'<span class="sbadge {badge_cls}"><span class="sdot"></span>{est.capitalize()}</span>'
    fugas = str(r.get("fugas","—")).lower() in ("si","sí","yes","1","true")
    fuga_badge = ' <span class="sbadge sb-rech" style="font-size:9px;padding:1px 6px;">⚠ Fuga</span>' if fugas else ""
    return (
        f"{r.get('fundo','—')} · {r.get('parcela','—')}",
        f"{_fmt_date(r.get('fecha'))} · {r.get('responsable','—')}",
        [f"{r.get('fertiducto','—')}{fuga_badge}"],
        badge,
    )


def _ferti_html_preview(row, aprobado: bool) -> None:
    ap_html = ('<div style="background:#f0fdf4;color:#059669;border:1px solid #bbf7d0;'
               'border-radius:6px;padding:8px 12px;font-size:0.75rem;font-weight:600;margin-top:12px;">'
               'Aprobado por supervisor</div>' if aprobado else "")
    html = _detail_html_template(
        icon="📐", title="Evaluación de Línea de Fertiductos",
        fundo=row.get("fundo","—"), fecha=_fmt_date(row.get("fecha")),
        header_color="#0a6894",
        fields=[
            ("Fundo / Sub-fundo", row.get("fundo","—")),
            ("Parcela", row.get("parcela","—")),
            ("Fertiducto", row.get("fertiducto","—")),
            ("Fecha", _fmt_date(row.get("fecha"))),
            ("Responsable", row.get("responsable","—")),
            ("Estado Físico", str(row.get("estado_fisico","—")).capitalize()),
            ("Presión Entrada (bar)", row.get("presion_entrada","—")),
            ("Presión Salida (bar)", row.get("presion_salida","—")),
            ("Caudal Real (m³/hr)", row.get("caudal_real","—")),
            ("Caudal Nominal (m³/hr)", row.get("caudal_nominal","—")),
            ("Fugas detectadas", row.get("fugas","—")),
            ("Observación", row.get("observacion","Sin observaciones.")),
        ],
        ap_html=ap_html,
    )
    _components.html(html, height=560, scrolling=True)


# ══════════════════════════════════════════════════════════════════════════════
#  Regulación de Presiones
# ══════════════════════════════════════════════════════════════════════════════

def _show_presiones(user: dict, fmt_info: dict) -> None:
    for k, v in [("pres_aprobaciones",{}),("pres_view_key",None),("pres_pagina",1)]:
        if k not in st.session_state:
            st.session_state[k] = v

    with st.spinner("Conectando a la base de datos…"):
        df = cargar_regulacion_presiones(dias=30)
    error = df.attrs.get("error","")
    total    = len(df) if not df.empty else 0
    correctos= int((df["estado"]=="correcto").sum()) if not df.empty and "estado" in df.columns else 0
    altos    = int((df["estado"]=="alto").sum())     if not df.empty and "estado" in df.columns else 0
    bajos    = int((df["estado"]=="bajo").sum())     if not df.empty and "estado" in df.columns else 0

    _render_page_head(fmt_info, total)
    st.markdown(_metrics_html([
        {"label":"Total registros","val":total,"chip_label":"período actual","chip_cls":"chip-green",
         "val_cls":"v-green","icon":"📋","icon_cls":"ic-green","accent_cls":"ma-green","footer_txt":"mediciones"},
        {"label":"Presión Correcta","val":correctos,"chip_label":"En rango","chip_cls":"chip-green",
         "val_cls":"v-green","icon":"✅","icon_cls":"ic-green","accent_cls":"ma-green","footer_txt":"puntos"},
        {"label":"Presión Alta","val":altos,"chip_label":"Revisar","chip_cls":"chip-gold",
         "val_cls":"v-gold","icon":"⬆️","icon_cls":"ic-gold","accent_cls":"ma-gold","footer_txt":"puntos"},
        {"label":"Presión Baja","val":bajos,"chip_label":"Urgente","chip_cls":"chip-rose",
         "val_cls":"v-rose","icon":"⬇️","icon_cls":"ic-rose","accent_cls":"ma-rose","footer_txt":"puntos"},
    ]), unsafe_allow_html=True)

    if df.empty:
        _no_data_banner(fmt_info, error)
        return

    _generic_format_view(df=df, user=user, fmt_info=fmt_info,
        prefix="pres_", view_key="pres_view_key",
        aprob_key="pres_aprobaciones", pag_key="pres_pagina",
        fundo_sel_key="pres_fundo", estado_sel_key="pres_estado",
        dias_key="pres_dias", estado_col="estado",
        estados_opts=["Todos","correcto","alto","bajo"],
        row_fn=_pres_row, preview_fn=_pres_html_preview,
        table_headers=["Registro","Cabezal","Estado"],
    )


def _pres_row(r) -> tuple[str,str,list[str],str]:
    est = str(r.get("estado","—"))
    badge_cls = {"correcto":"sb-aprov","alto":"sb-pend","bajo":"sb-rech"}.get(est,"sb-pend")
    badge = f'<span class="sbadge {badge_cls}"><span class="sdot"></span>{est.capitalize()}</span>'
    diff  = r.get("diferencia_pct",None)
    diff_txt = f"{float(diff):+.1f}%" if diff is not None and str(diff) not in ("nan","—","") else "—"
    return (
        f"{r.get('fundo','—')} · {r.get('parcela','—')}",
        f"{_fmt_date(r.get('fecha'))} · Δ {diff_txt}",
        [str(r.get("cabezal","—"))],
        badge,
    )


def _pres_html_preview(row, aprobado: bool) -> None:
    ap_html = ('<div style="background:#f0fdf4;color:#059669;border:1px solid #bbf7d0;'
               'border-radius:6px;padding:8px 12px;font-size:0.75rem;font-weight:600;margin-top:12px;">'
               'Aprobado por supervisor</div>' if aprobado else "")
    diff = row.get("diferencia_pct",None)
    diff_txt = f"{float(diff):+.1f}%" if diff is not None and str(diff) not in ("nan","—","") else "—"
    html = _detail_html_template(
        icon="🎛️", title="Regulación de Presiones",
        fundo=row.get("fundo","—"), fecha=_fmt_date(row.get("fecha")),
        header_color="#4c37a8",
        fields=[
            ("Fundo / Sub-fundo", row.get("fundo","—")),
            ("Parcela", row.get("parcela","—")),
            ("Cabezal", row.get("cabezal","—")),
            ("Punto de Medición", row.get("punto_medicion","—")),
            ("Fecha", _fmt_date(row.get("fecha"))),
            ("Responsable", row.get("responsable","—")),
            ("Presión Requerida (bar)", row.get("presion_requerida","—")),
            ("Presión Real (bar)", row.get("presion_real","—")),
            ("Diferencia %", diff_txt),
            ("Estado", str(row.get("estado","—")).capitalize()),
            ("Ajuste Realizado", row.get("ajuste_realizado","—")),
            ("Observación", row.get("observacion","Sin observaciones.")),
        ],
        ap_html=ap_html,
    )
    _components.html(html, height=580, scrolling=True)


# ══════════════════════════════════════════════════════════════════════════════
#  Vista genérica (Losa / Fertiductos / Presiones)
# ══════════════════════════════════════════════════════════════════════════════

def _generic_format_view(
    df, user, fmt_info,
    prefix, view_key, aprob_key, pag_key,
    fundo_sel_key, estado_sel_key, dias_key,
    estado_col, estados_opts,
    row_fn, preview_fn,
    table_headers,
) -> None:
    fundos = ["Todos"] + sorted(df["fundo"].dropna().unique().tolist())
    f1, f2, f3 = st.columns(3)
    with f1:
        sel_fundo  = st.selectbox("Fundo", fundos, key=fundo_sel_key)
    with f2:
        sel_estado = st.selectbox("Estado", estados_opts, key=estado_sel_key)
    with f3:
        sel_dias = st.selectbox("Período", [7,15,30,60,90], index=2, key=dias_key,
                                format_func=lambda x: f"Últimos {x} días")

    vista = df.copy()
    if sel_fundo  != "Todos": vista = vista[vista["fundo"] == sel_fundo]
    if sel_estado != "Todos" and estado_col in vista.columns:
        vista = vista[vista[estado_col] == sel_estado]

    if vista.empty:
        st.info("No hay registros para los filtros seleccionados.")
        return

    grupos = [(str(i), row) for i, row in vista.iterrows()]
    n_total   = len(grupos)
    n_paginas = max(1, -(-n_total // 10))
    pagina_actual = max(1, min(st.session_state[pag_key], n_paginas))
    grupos_pagina = grupos[(pagina_actual-1)*10 : pagina_actual*10]

    col_list, col_view = st.columns([0.55, 1], gap="medium")

    with col_list:
        st.markdown(f"""
        <div class="rf-panel">
          <div class="rf-panel-head">
            <div class="rf-panel-title">Registros</div>
            <span style="font-size:12px;font-weight:400;color:#6B7280;">{n_total} total</span>
          </div>
          <div class="rf-panel-body-inner">
        """, unsafe_allow_html=True)

        _render_record_list_header(list(table_headers))

        for rec_id, row in grupos_pagina:
            primary, sub, extras, badge = row_fn(row)
            aprobado = rec_id in st.session_state[aprob_key]
            activo   = st.session_state[view_key] == rec_id
            puede_aprobar = user.get("role") in ("admin","supervisor")
            _render_record_row(
                primary=primary, sub=sub, extra_cells=extras, badge_html=badge,
                activo=activo, prefix=prefix, rec_id=rec_id,
                aprobado=aprobado, puede_aprobar=puede_aprobar,
                aprob_key=aprob_key, view_key=view_key,
            )

        _pag_controls(pag_key, pagina_actual, n_paginas, n_total, prefix)

        st.markdown("</div></div>", unsafe_allow_html=True)

    with col_view:
        row_activo = None
        for rec_id, row in grupos:
            if rec_id == st.session_state.get(view_key):
                row_activo = row
                break
        if row_activo is not None:
            ap = st.session_state[aprob_key].get(st.session_state[view_key], False)
            vb = (' <span style="background:#f0fdf4;color:#059669;border:1px solid #bbf7d0;'
                  'border-radius:4px;padding:2px 8px;font-size:10px;font-weight:600;">VB</span>'
                  if ap else "")
            st.markdown(
                f'<p class="rf-section-title">Vista previa · {row_activo.get("fundo","—")}{vb}</p>',
                unsafe_allow_html=True,
            )
            preview_fn(row_activo, ap)
        else:
            _view_placeholder()

    with st.expander("Tabla completa"):
        st.dataframe(vista, use_container_width=True, hide_index=True)


# ══════════════════════════════════════════════════════════════════════════════
#  Plantilla HTML para vista detalle (estilo referencia)
# ══════════════════════════════════════════════════════════════════════════════

def _detail_html_template(icon: str, title: str, fundo: str, fecha: str,
                           header_color: str, fields: list[tuple[str,str]],
                           ap_html: str) -> str:
    rows_html = ""
    for i in range(0, len(fields), 2):
        pair = fields[i:i+2]
        cells = "".join(f"""
        <div style="background:#fafafa;border:1px solid #e5e7eb;border-radius:6px;padding:9px 11px;">
          <div style="font-size:0.625rem;font-weight:600;letter-spacing:0.04em;text-transform:uppercase;
                      color:#9ca3af;margin-bottom:2px;">{lbl}</div>
          <div style="font-size:0.8125rem;font-weight:500;color:#111827;">{val if val else '—'}</div>
        </div>
        """ for lbl, val in pair)
        rows_html += f'<div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-bottom:8px;">{cells}</div>'

    return f"""<!DOCTYPE html><html><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
<style>
*{{box-sizing:border-box;margin:0;padding:0;font-family:'Inter',sans-serif;}}
body{{padding:12px;background:#f5f6f8;}}
.card{{background:#fff;border:1px solid #e5e7eb;border-radius:8px;overflow:hidden;
  border-left:3px solid {header_color};}}
.card-header{{background:#fafafa;padding:14px 16px;border-bottom:1px solid #e5e7eb;color:#111827;}}
.card-icon{{font-size:16px;margin-bottom:4px;opacity:.85;}}
.card-title{{font-size:0.9375rem;font-weight:600;letter-spacing:-0.02em;}}
.card-sub{{font-size:0.6875rem;color:#6b7280;margin-top:4px;}}
.card-body{{padding:14px 16px;}}
.section-label{{font-size:0.625rem;font-weight:600;letter-spacing:0.06em;text-transform:uppercase;
  color:#9ca3af;margin:12px 0 8px;padding-bottom:4px;border-bottom:1px solid #e5e7eb;}}
</style></head><body>
<div class="card">
  <div class="card-header">
    <div class="card-icon">{icon}</div>
    <div class="card-title">{title}</div>
    <div class="card-sub">{fundo} · {fecha}</div>
  </div>
  <div class="card-body">
    <div class="section-label">Detalle</div>
    {rows_html}
    {ap_html}
  </div>
</div>
</body></html>"""
