# -*- coding: utf-8 -*-
"""Menú home — selector de módulos del sistema."""
from __future__ import annotations

import datetime
import json
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as _components

from mantenimiento_saas.ui.login_page import logout_with_cookie
from mantenimiento_saas.data.service import (
    find_excel, load_base, prepare_frame,
    avance_plan_stats, mensual,
)
from mantenimiento_saas.data import MES_ES
from mantenimiento_saas.data.service import _jornales_column


@st.cache_data(ttl=600, show_spinner=False)
def _load_mant_kpis(path_resolved: str, _mtime: float) -> dict:
    """Carga rápida de KPIs acumulados del año actual para la card home."""
    try:
        path = Path(path_resolved)
        raw = load_base(path)
        jcol  = _jornales_column(raw)
        año   = datetime.date.today().year
        sem   = datetime.date.today().isocalendar()[1]
        d     = prepare_frame(raw, año, None, semana_max=sem)

        stats = avance_plan_stats(d, jcol)
        df_m  = mensual(d, jcol)

        # % mensual acumulado (solo meses con datos)
        monthly_pct: list[float] = []
        cum_prog = 0.0
        cum_ejec = 0.0
        mes_labels: list[str] = []
        for i, row in df_m.iterrows():
            cum_prog += row["Programado"]
            cum_ejec += row["Ejecutado"]
            if cum_prog > 0:
                monthly_pct.append(round(100 * cum_ejec / cum_prog, 1))
            else:
                monthly_pct.append(0.0)
            mes_labels.append(MES_ES[i][:3].capitalize())

        # Recortar hasta el mes actual
        mes_actual = datetime.date.today().month
        monthly_pct  = monthly_pct[:mes_actual]
        mes_labels   = mes_labels[:mes_actual]

        return {
            "pct":      round(stats["pct_total"], 1),
            "prog":     int(round(stats["plan_total"])),
            "ejec":     int(round(stats["ejec_total"])),
            "monthly":  monthly_pct,
            "labels":   mes_labels,
            "sem":      sem,
            "año":      año,
        }
    except Exception:
        return {"pct": 0.0, "prog": 0, "ejec": 0,
                "monthly": [], "labels": [], "sem": 0, "año": 0}


def _mini_area_svg(values: list[float], labels: list[str]) -> str:
    """Genera un SVG de área acumulada (sin ejes, minimal)."""
    if not values or max(values) == 0:
        return ""

    W, H = 280, 90
    pad_l, pad_r, pad_t, pad_b = 0, 0, 10, 4
    cw = W - pad_l - pad_r
    ch = H - pad_t - pad_b
    n  = len(values)
    mx = max(values) or 1

    def x(i: int) -> float:
        return pad_l + (i / max(n - 1, 1)) * cw

    def y(v: float) -> float:
        return pad_t + ch - (v / 100) * ch   # eje Y: 0-100%

    # Construir paths
    pts = [(x(i), y(v)) for i, v in enumerate(values)]
    line = "M " + " L ".join(f"{px:.1f},{py:.1f}" for px, py in pts)
    area = (line +
            f" L {pts[-1][0]:.1f},{H} L {pts[0][0]:.1f},{H} Z")

    # Dots en cada punto
    dots = "".join(
        f'<circle cx="{px:.1f}" cy="{py:.1f}" r="3.5" fill="#34d399" stroke="#fff" stroke-width="2"/>'
        for px, py in pts
    )

    # Etiquetas % sobre cada punto
    pct_labels = "".join(
        (
            f'<text x="{px:.1f}" y="{py - 7:.1f}" font-size="11" '
            f'fill="#059669" text-anchor="{"start" if i == 0 else "end" if i == len(pts)-1 else "middle"}" '
            f'font-family="Trebuchet MS" font-weight="700">{values[i]:.0f}%</text>'
        )
        for i, (px, py) in enumerate(pts)
    )

    # Labels de TODOS los meses (debajo)
    lbl_html = ""
    if labels:
        parts = []
        for i, (lbl, (px, _)) in enumerate(zip(labels, pts)):
            anchor = "start" if i == 0 else ("end" if i == len(labels) - 1 else "middle")
            parts.append(
                f'<text x="{px:.1f}" y="{H+13}" font-size="11" fill="#9bb8a8" '
                f'text-anchor="{anchor}" font-family="Trebuchet MS" font-weight="500">{lbl}</text>'
            )
        lbl_html = "".join(parts)

    # viewBox con margen superior para las etiquetas %
    return f"""<svg viewBox="-2 -10 {W+4} {H+28}" width="100%" height="116"
         xmlns="http://www.w3.org/2000/svg" style="overflow:visible;display:block;">
      <defs>
        <linearGradient id="ag" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%"   stop-color="#34d399" stop-opacity=".35"/>
          <stop offset="100%" stop-color="#34d399" stop-opacity=".02"/>
        </linearGradient>
        <linearGradient id="lg" x1="0" y1="0" x2="1" y2="0">
          <stop offset="0%"   stop-color="#a7f3d0"/>
          <stop offset="100%" stop-color="#059669"/>
        </linearGradient>
      </defs>
      <!-- Línea de meta 90% -->
      <line x1="0" y1="{y(90):.1f}" x2="{W}" y2="{y(90):.1f}"
            stroke="rgba(239,68,68,.25)" stroke-width="1"
            stroke-dasharray="4,3"/>
      <!-- Área -->
      <path d="{area}" fill="url(#ag)"/>
      <!-- Línea -->
      <path d="{line}" fill="none" stroke="url(#lg)" stroke-width="2"
            stroke-linecap="round" stroke-linejoin="round"/>
      <!-- Etiquetas % -->
      {pct_labels}
      <!-- Puntos -->
      {dots}
      <!-- Meses -->
      {lbl_html}
    </svg>"""


# ── Módulos disponibles ────────────────────────────────────────────────────────
# status: "active" | "soon" | "beta"
MODULES = [
    {
        "key":   "mantenimiento",
        "icon":  "🔧",
        "title": "Mantenimiento Preventivo",
        "desc":  "",
        "status": "active",
        "color": "#059669",
        "light": "#ecfdf5",
        "border":"#6ee7b7",
    },
    {
        "key":   "riego_formatos",
        "icon":  "📋",
        "title": "Formatos de Riego",
        "desc":  "1. Calibración de fertímetros<br>2. Evaluación de losa de filtrados<br>3. Evaluación de línea de fertiductos<br>4. Regulación de presiones",
        "status": "active",
        "color": "#0284c7",
        "light": "#f0f9ff",
        "border":"#7dd3fc",
    },
]


_CSS = """
<style>
/* ══ Chrome de Streamlit ══ */
[data-testid="stToolbar"],
[data-testid="stDecoration"],
[data-testid="stStatusWidget"],
[data-testid="stHeader"],
header[data-testid="stHeader"],
footer { display:none !important; visibility:hidden !important; height:0 !important; }

/* Sidebar oculto en home — se oculta la flecha de colapso también */
[data-testid="collapsedControl"],
[data-testid="stSidebarCollapsedControl"] {
  display: none !important;
}

/* ══ Reducir padding superior del contenedor principal ══ */
[data-testid="stMainBlockContainer"],
.block-container {
  padding-top: 0.5rem !important;
  padding-bottom: 1rem !important;
}

/* ══ Fondo igual al dashboard ══ */
html, body { height:100% !important; }
.stApp {
  background:
    radial-gradient(ellipse at 0% 0%,   rgba(110,231,183,.22) 0%, transparent 45%),
    radial-gradient(ellipse at 100% 100%, rgba(4,120,87,.20)  0%, transparent 45%),
    linear-gradient(150deg,#e8f5e2 0%,#f0faf5 40%,#d4f0e8 70%,#edf7f2 100%) !important;
}

/* ══ Animaciones ══ */
@keyframes fadeUp  { from{opacity:0;transform:translateY(20px)} to{opacity:1;transform:translateY(0)} }
@keyframes shimmer { 0%{background-position:-200% center} 100%{background-position:200% center} }
@keyframes pulse   { 0%,100%{transform:scale(1)} 50%{transform:scale(1.08)} }

/* ══ Header ══ */
.hm-header {
  background:rgba(255,255,255,.82);
  backdrop-filter:blur(12px);
  border-bottom:1px solid rgba(110,231,183,.35);
  padding:8px 28px;
  display:flex; align-items:center; justify-content:space-between;
  margin-bottom:0;
  border-radius:12px;
}
.hm-header-logo {
  display:flex; align-items:center; gap:11px;
}
.hm-header-icon {
  width:38px; height:38px; border-radius:11px;
  background:linear-gradient(135deg,#34d399,#059669);
  display:flex; align-items:center; justify-content:center;
  font-size:18px;
  box-shadow:0 3px 10px rgba(52,211,153,.30);
}
.hm-header-name {
  font-family:'Trebuchet MS',sans-serif;
  font-size:13px; font-weight:800; letter-spacing:.06em;
  text-transform:uppercase; color:#065f46;
}
.hm-header-sub {
  font-family:'Trebuchet MS',sans-serif;
  font-size:9px; font-weight:500; letter-spacing:.10em;
  color:#6b9e80; margin-top:1px;
}
.hm-header-user {
  display:flex; align-items:center; gap:10px;
}
.hm-header-avatar {
  width:34px; height:34px; border-radius:50%;
  background:linear-gradient(135deg,#a7f3d0,#34d399);
  display:flex; align-items:center; justify-content:center;
  font-size:15px; font-weight:800; color:#065f46;
  font-family:'Trebuchet MS',sans-serif;
}
.hm-header-userinfo { text-align:right; }
.hm-header-username {
  font-family:'Trebuchet MS',sans-serif;
  font-size:11px; font-weight:700; color:#065f46;
}
.hm-header-role {
  font-family:'Trebuchet MS',sans-serif;
  font-size:9px; font-weight:500; letter-spacing:.08em;
  text-transform:uppercase; color:#9bb8a8; margin-top:1px;
}

/* ══ Sección hero ══ */
.hm-hero {
  text-align:center;
  padding:44px 20px 32px;
  animation: fadeUp .5s cubic-bezier(.16,1,.3,1) both;
}
.hm-hero-greeting {
  font-family:'Trebuchet MS',sans-serif;
  font-size:11px; font-weight:700; letter-spacing:.14em;
  text-transform:uppercase; color:#34d399; margin-bottom:8px;
}
.hm-hero-title {
  font-family:'Trebuchet MS',sans-serif;
  font-size:28px; font-weight:800; color:#022c22;
  letter-spacing:-.01em; line-height:1.2; margin-bottom:8px;
}
.hm-hero-sub {
  font-family:'Trebuchet MS',sans-serif;
  font-size:13px; color:#6b8070; line-height:1.55;
}

/* ══ Grid de cards — Streamlit columns ══ */
.mod-card {
  background:#fff;
  border-radius:16px;
  border:1px solid var(--border);
  padding:22px 22px 18px;
  height:100%;
  box-shadow:0 2px 12px rgba(0,0,0,.06), 0 1px 4px rgba(0,0,0,.04);
  transition:transform .2s, box-shadow .2s;
  animation: fadeUp .5s cubic-bezier(.16,1,.3,1) both;
  position:relative; overflow:hidden;
}
.mod-card:hover {
  transform:translateY(-3px);
  box-shadow:0 8px 28px rgba(0,0,0,.10), 0 2px 8px rgba(0,0,0,.06);
}
/* Franja de color lateral */
.mod-card::before {
  content:'';
  position:absolute; top:0; left:0; bottom:0; width:3px;
  background:var(--accent);
  border-radius:16px 0 0 16px;
}

.mod-icon {
  width:46px; height:46px; border-radius:13px;
  background:var(--light);
  border:1px solid var(--border);
  display:flex; align-items:center; justify-content:center;
  font-size:22px; margin-bottom:14px;
}
.mod-title {
  font-family:'Trebuchet MS',sans-serif;
  font-size:13.5px; font-weight:800; color:#022c22;
  margin-bottom:6px; letter-spacing:-.01em;
}
.mod-desc {
  font-family:'Trebuchet MS',sans-serif;
  font-size:11px; color:#64748b; line-height:1.8;
  margin-bottom:14px;
}

/* Badge de estado */
.mod-badge {
  display:inline-flex; align-items:center; gap:5px;
  border-radius:99px; padding:3px 10px;
  font-family:'Trebuchet MS',sans-serif;
  font-size:8.5px; font-weight:700; letter-spacing:.10em;
  text-transform:uppercase; margin-bottom:14px;
}
.mod-badge-active {
  background:rgba(52,211,153,.12);
  border:1px solid rgba(52,211,153,.30);
  color:#059669;
}
.mod-badge-soon {
  background:rgba(100,116,139,.08);
  border:1px solid rgba(100,116,139,.20);
  color:#94a3b8;
}
.mod-badge-dot {
  width:5px; height:5px; border-radius:50%;
  background:currentColor;
}
.mod-badge-active .mod-badge-dot {
  animation: pulse 1.8s ease-in-out infinite;
}

/* Botón del módulo */
.mod-btn-active {
  display:inline-flex; align-items:center; gap:6px;
  background:var(--accent);
  color:#fff !important;
  border:none; border-radius:8px;
  padding:9px 18px;
  font-family:'Trebuchet MS',sans-serif;
  font-size:11px; font-weight:700; letter-spacing:.08em;
  text-transform:uppercase; cursor:pointer;
  box-shadow:0 3px 12px rgba(0,0,0,.15);
  width:100%;
  justify-content:center;
  transition:opacity .15s, transform .15s;
}
.mod-btn-active:hover { opacity:.88; transform:translateY(-1px); }
.mod-btn-soon {
  display:inline-block;
  width:100%; text-align:center;
  background:rgba(100,116,139,.06);
  border:1px solid rgba(100,116,139,.15);
  border-radius:8px; padding:9px 18px;
  font-family:'Trebuchet MS',sans-serif;
  font-size:11px; font-weight:600; letter-spacing:.08em;
  text-transform:uppercase; color:#94a3b8;
}

/* Botones de Streamlit dentro del módulo */
[data-testid="stButton"] > button {
  font-family:'Trebuchet MS',sans-serif !important;
  font-size:11px !important; font-weight:700 !important;
  letter-spacing:.08em !important; text-transform:uppercase !important;
  border-radius:8px !important; height:38px !important;
  width:100% !important;
  transition:transform .15s, box-shadow .15s !important;
}
[data-testid="stButton"] > button:hover {
  transform:translateY(-1px) !important;
}

/* Botón logout */
.btn-logout {
  display:flex; align-items:center; justify-content:center;
  margin-top:-8px;
}
.btn-logout > [data-testid="stButton"],
.btn-logout > [data-testid="stButton"] > div,
.btn-logout [data-baseweb="button"] { margin:0 !important; padding:0 !important; }
.btn-logout > [data-testid="stButton"] > button {
  background:rgba(239,68,68,.08) !important;
  border:1px solid rgba(239,68,68,.25) !important;
  color:#dc2626 !important;
  height:34px !important;
  padding:0 16px !important;
  font-size:10px !important;
  font-weight:700 !important;
  letter-spacing:.05em !important;
  border-radius:8px !important;
}
.btn-logout > [data-testid="stButton"] > button p { color:#dc2626 !important; }
.btn-logout > [data-testid="stButton"] > button:hover {
  background:rgba(239,68,68,.14) !important;
}
</style>
"""


def _module_card_html(m: dict, idx: int) -> str:
    """Card header: icon, badge, title, desc (para módulos sin KPI inline)."""
    delay = idx * 0.06
    badge = (
        '<span class="mod-badge mod-badge-active"><span class="mod-badge-dot"></span>Disponible</span>'
        if m["status"] == "active"
        else '<span class="mod-badge mod-badge-soon"><span class="mod-badge-dot"></span>Próximamente</span>'
    )
    return f"""<div class="mod-card" style="
      --accent:{m['color']};--light:{m['light']};--border:{m['border']};
      animation-delay:{delay:.2f}s;
    ">
      <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:12px;">
        <div class="mod-icon" style="margin-bottom:0;">{m['icon']}</div>
        {badge}
      </div>
      <div class="mod-title">{m['title']}</div>
      <div class="mod-desc">{m['desc']}</div>
    </div>"""


def _mant_full_html(m: dict, kpis: dict) -> str:
    """Card completa de Mantenimiento (header + KPI + gráfico) en un solo iframe."""
    pct    = kpis.get("pct", 0)
    prog   = kpis.get("prog", 0)
    ejec   = kpis.get("ejec", 0)
    sem    = kpis.get("sem", 0)
    año    = kpis.get("año", 0)
    monthly = kpis.get("monthly", [])
    labels  = kpis.get("labels", [])
    svg    = _mini_area_svg(monthly, labels)
    pc     = "#059669" if pct >= 90 else "#dc2626"
    diff   = ejec - prog
    sign   = "+" if diff >= 0 else ""
    diff_c = "#059669" if diff >= 0 else "#dc2626"

    return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8">
<style>
*{{margin:0;padding:0;box-sizing:border-box;}}
html,body{{height:100%;}}
body{{background:#fff;font-family:'Trebuchet MS',sans-serif;
  border:1px solid rgba(52,211,153,.35);border-radius:16px;overflow:hidden;
  display:flex;flex-direction:column;}}
.card-top{{
  background:#fff;
  padding:16px 16px 10px;
  border-bottom:1px solid rgba(52,211,153,.18);
  flex-shrink:0;
}}
.icon-wrap{{
  width:42px;height:42px;border-radius:10px;display:flex;
  align-items:center;justify-content:center;
  background:rgba(52,211,153,.12);font-size:22px;flex-shrink:0;
}}
.badge{{
  display:inline-flex;align-items:center;gap:5px;
  background:rgba(52,211,153,.12);border:1px solid rgba(52,211,153,.3);
  border-radius:20px;padding:3px 8px;font-size:9px;font-weight:600;
  color:#059669;letter-spacing:.04em;text-transform:uppercase;
}}
.badge-dot{{
  width:6px;height:6px;border-radius:50%;background:#34d399;
  animation:pulse 1.8s infinite;
}}
@keyframes pulse{{0%,100%{{opacity:1;}}50%{{opacity:.4;}}}}
.top-row{{display:flex;align-items:center;justify-content:space-between;}}
.title-group{{display:flex;align-items:center;gap:10px;}}
.mod-title{{font-size:14px;font-weight:700;color:#1a2e22;margin:0;}}
.mod-desc{{font-size:11px;color:#6b9e80;line-height:1.5;margin-top:2px;}}
.kpi-area{{padding:12px 16px 6px;background:#fff;flex:1;}}
.pct{{font-size:36px;font-weight:800;line-height:1;color:{pc};}}
.lbl-top{{font-size:9px;font-weight:700;letter-spacing:.10em;
  text-transform:uppercase;color:#6b9e80;}}
.lbl-sub{{font-size:9px;color:#9bb8a8;margin-top:1px;}}
.stats{{display:flex;gap:16px;margin:7px 0 9px;}}
.stat-v{{font-size:10.5px;color:#6b9e80;}}
.meta-note{{font-size:8px;color:#9bb8a8;text-align:right;margin-top:2px;}}
</style></head>
<body>
<div class="card-top">
  <div class="top-row">
    <div class="title-group">
      <div class="icon-wrap">{m['icon']}</div>
      <div class="mod-title">{m['title']}</div>
    </div>
    <span class="badge"><span class="badge-dot"></span>Disponible</span>
  </div>
</div>
<div class="kpi-area">
  <div style="display:flex;align-items:center;gap:14px;margin-bottom:6px;">
    <span class="pct">{int(pct)}%</span>
    <div>
      <div class="lbl-top">Avance acumulado</div>
      <div class="lbl-sub">Sem.{sem} &middot; {año}</div>
    </div>
  </div>
  {svg}
  <div class="meta-note">&#8212;&#8212; Meta 90%</div>
</div>
</body></html>"""


def _riego_full_html(m: dict) -> str:
    """Card de Formatos de Riego — diseño moderno espejado con Mantenimiento."""
    formatos = [
        "Calibración de fertímetros",
        "Evaluación de losa de filtrados",
        "Evaluación de línea de fertiductos",
        "Regulación de presiones",
    ]
    items_html = "".join(
        f"""<div class="fmt-row">
          <span class="fmt-num">{i+1}</span>
          <span class="fmt-lbl">{lbl}</span>
        </div>"""
        for i, lbl in enumerate(formatos)
    )
    return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8">
<style>
*{{margin:0;padding:0;box-sizing:border-box;}}
html,body{{height:100%;}}
body{{
  background:#fff;font-family:'Trebuchet MS',sans-serif;
  border:1px solid rgba(56,189,248,.35);border-radius:16px 16px 0 0;overflow:hidden;
  display:flex;flex-direction:column;
}}
/* ── Header ── */
.card-top{{
  background:#fff;
  padding:16px 16px 10px;
  border-bottom:1px solid rgba(56,189,248,.18);
  flex-shrink:0;
}}
.top-row{{display:flex;align-items:center;justify-content:space-between;}}
.title-group{{display:flex;align-items:center;gap:9px;}}
.icon-wrap{{
  width:42px;height:42px;border-radius:10px;display:flex;
  align-items:center;justify-content:center;
  background:rgba(56,189,248,.12);font-size:22px;flex-shrink:0;
}}
.mod-title{{font-size:13.5px;font-weight:700;color:#0c4a6e;}}
.badge{{
  display:inline-flex;align-items:center;gap:4px;
  background:rgba(56,189,248,.12);border:1px solid rgba(56,189,248,.32);
  border-radius:20px;padding:3px 9px;
  font-size:9px;font-weight:700;color:#0284c7;
  letter-spacing:.05em;text-transform:uppercase;
}}
.badge-dot{{
  width:6px;height:6px;border-radius:50%;background:#38bdf8;
  animation:pulse 1.8s infinite;
}}
@keyframes pulse{{0%,100%{{opacity:1;}}50%{{opacity:.35;}}}}
/* ── KPI row ── */
.kpi-row{{
  display:flex;align-items:stretch;gap:0;
  padding:12px 16px 10px;
  flex:1;
}}
.kpi-left{{
  display:flex;flex-direction:column;justify-content:center;
  padding-right:16px;border-right:1.5px solid rgba(56,189,248,.20);
  min-width:80px;
}}
.kpi-num{{
  font-size:52px;font-weight:800;line-height:1;
  color:#0284c7;
}}
.kpi-lbl{{font-size:8.5px;font-weight:700;letter-spacing:.12em;
  text-transform:uppercase;color:#7db9d8;margin-top:4px;}}
.kpi-sub{{font-size:8px;color:#94a3b8;margin-top:2px;}}
/* ── Formato list ── */
.fmt-list{{flex:1;padding-left:16px;display:flex;flex-direction:column;gap:4px;justify-content:center;}}
.fmt-row{{
  display:flex;align-items:center;gap:9px;
  padding:5px 0;border-bottom:1px solid rgba(56,189,248,.10);
}}
.fmt-row:last-child{{border-bottom:none;}}
.fmt-num{{
  width:18px;height:18px;border-radius:50%;flex-shrink:0;
  background:#0284c7;
  color:#fff;font-size:8.5px;font-weight:700;
  display:flex;align-items:center;justify-content:center;
}}
.fmt-lbl{{font-size:11px;color:#1e3a5f;line-height:1.3;font-weight:500;}}
</style></head>
<body>
<div class="card-top">
  <div class="top-row">
    <div class="title-group">
      <div class="icon-wrap">{m['icon']}</div>
      <div class="mod-title">{m['title']}</div>
    </div>
    <span class="badge"><span class="badge-dot"></span>Disponible</span>
  </div>
</div>
<div class="kpi-row">
  <div class="kpi-left">
    <div class="kpi-num">4</div>
    <div class="kpi-lbl">Formatos</div>
    <div class="kpi-sub">disponibles</div>
  </div>
  <div class="fmt-list">{items_html}</div>
</div>
</body></html>"""


def _kpi_block_html(kpis: dict) -> str:
    """Bloque KPI independiente para la card de Mantenimiento."""
    pct       = kpis.get("pct", 0)
    prog      = kpis.get("prog", 0)
    ejec      = kpis.get("ejec", 0)
    sem       = kpis.get("sem", 0)
    año       = kpis.get("año", 0)
    monthly   = kpis.get("monthly", [])
    labels    = kpis.get("labels", [])
    svg       = _mini_area_svg(monthly, labels)
    pc        = "#059669" if pct >= 90 else "#dc2626"
    diff      = ejec - prog
    sign      = "+" if diff >= 0 else ""
    diff_c    = "#059669" if diff >= 0 else "#dc2626"

    return f"""<!DOCTYPE html>
<html><head><meta charset="utf-8">
<style>
  *{{margin:0;padding:0;box-sizing:border-box;}}
  body{{background:#fff;font-family:'Trebuchet MS',sans-serif;padding:12px 14px 8px;}}
  .pct{{font-size:36px;font-weight:800;line-height:1;color:{pc};}}
  .lbl-top{{font-size:9px;font-weight:700;letter-spacing:.10em;
    text-transform:uppercase;color:#6b9e80;}}
  .lbl-sub{{font-size:9px;color:#9bb8a8;margin-top:1px;}}
  .stats{{display:flex;gap:16px;margin:7px 0 9px;}}
  .stat-v{{font-size:10.5px;color:#6b9e80;}}
  .meta-note{{font-size:8px;color:#9bb8a8;text-align:right;margin-top:3px;}}
</style></head>
<body>
  <div style="display:flex;align-items:flex-end;gap:10px;margin-bottom:2px;">
    <span class="pct">{int(pct)}%</span>
    <div style="padding-bottom:4px;">
      <div class="lbl-top">Avance acumulado</div>
      <div class="lbl-sub">Sem.{sem} &middot; {año}</div>
    </div>
  </div>
  <div class="stats">
    <div class="stat-v"><b style="color:#1a2e22;">{prog:,}</b> Prog.</div>
    <div class="stat-v"><b style="color:#34d399;">{ejec:,}</b> Ejec.</div>
    <div class="stat-v"><b style="color:{diff_c};">{sign}{diff:,}</b> Var.</div>
  </div>
  {svg}
  <div class="meta-note">&#8212;&#8212; Meta 90%</div>
</body></html>"""


def show_home() -> str | None:
    """
    Muestra el menú home.
    Devuelve el key del módulo seleccionado o None.
    """
    user = st.session_state.get("user", {})
    initial = (user.get("name", "U")[0]).upper()

    st.markdown(_CSS, unsafe_allow_html=True)

    # ── Header ────────────────────────────────────────────────────────────────
    hcol_logo, hcol_space, hcol_user = st.columns([2, 3, 2])
    with hcol_logo:
        st.markdown("""
        <div class="hm-header-logo" style="padding:4px 0;">
          <div class="hm-header-icon">🌿</div>
          <div>
            <div class="hm-header-name">AgroRiego SaaS</div>
            <div class="hm-header-sub">Sistema de Gestión</div>
          </div>
        </div>
        """, unsafe_allow_html=True)

    with hcol_user:
        ucol, bcol = st.columns([3, 2])
        with ucol:
            st.markdown(f"""
            <div style="display:flex;align-items:center;gap:10px;justify-content:flex-end;padding:8px 0;">
              <div class="hm-header-userinfo">
                <div class="hm-header-username">{user.get('name','—')}</div>
                <div class="hm-header-role">{user.get('role','').capitalize()}</div>
              </div>
              <div class="hm-header-avatar">{initial}</div>
            </div>
            """, unsafe_allow_html=True)
        with bcol:
            st.markdown('<div class="btn-logout">', unsafe_allow_html=True)
            if st.button("Salir", key="home_logout"):
                logout_with_cookie(st)
                st.rerun()
            st.markdown('</div>', unsafe_allow_html=True)

    st.divider()

    # ── Hero ──────────────────────────────────────────────────────────────────
    hour = __import__("datetime").datetime.now().hour
    greeting = "Buenos días" if hour < 12 else ("Buenas tardes" if hour < 19 else "Buenas noches")

    st.markdown(f"""
    <div class="hm-hero">
      <div class="hm-hero-greeting">{greeting}, {user.get('name','').split()[0]} 👋</div>
      <div class="hm-hero-title">¿Qué módulo deseas revisar hoy?</div>
      <div class="hm-hero-sub">Selecciona un módulo para acceder a sus indicadores y reportes.</div>
    </div>
    """, unsafe_allow_html=True)

    # ── Cargar KPIs de Mantenimiento ─────────────────────────────────────────
    with st.spinner("Cargando módulos…"):
        _p = find_excel()
        kpis = _load_mant_kpis(str(_p.resolve()), _p.stat().st_mtime)

    # ── CSS extra para botones del grid ──────────────────────────────────────
    st.markdown("""
    <style>
    /* Botón activo del módulo */
    div[data-testid="stButton"] > button[kind="secondary"] {
      font-family:'Trebuchet MS',sans-serif !important;
      font-size:11px !important; font-weight:700 !important;
      letter-spacing:.09em !important; text-transform:uppercase !important;
    }
    /* Botón de Mantenimiento — verde destacado */
    .mod-open-btn > div[data-testid="stButton"] > button {
      background:linear-gradient(135deg,#065f46,#059669,#34d399) !important;
      background-size:200% 100% !important;
      color:#fff !important; border:none !important;
      border-radius:10px !important; height:46px !important;
      box-shadow:0 4px 18px rgba(5,150,105,.30) !important;
      transition:transform .15s, box-shadow .15s, background-position .4s !important;
    }
    .mod-open-btn > div[data-testid="stButton"] > button p { color:#fff !important; }
    .mod-open-btn > div[data-testid="stButton"] > button:hover {
      transform:translateY(-2px) !important;
      box-shadow:0 8px 26px rgba(5,150,105,.42) !important;
      background-position:100% 0 !important;
    }
    /* Botón de Mantenimiento */
    .mant-open-btn {
      margin-top: -28px !important;
    }
    .mant-open-btn button {
      background: linear-gradient(135deg,#065f46 0%,#059669 55%,#34d399 100%) !important;
      color: #fff !important;
      border: none !important;
      border-radius: 12px !important;
      height: 48px !important;
      width: 100% !important;
      font-family: 'Trebuchet MS',sans-serif !important;
      font-size: 12.5px !important;
      font-weight: 700 !important;
      letter-spacing: .08em !important;
      text-transform: uppercase !important;
      box-shadow: 0 6px 20px rgba(5,150,105,.35) !important;
      transition: all .22s ease !important;
      cursor: pointer !important;
    }
    .mant-open-btn button * { color:#fff !important; }
    .mant-open-btn button:hover {
      background: linear-gradient(135deg,#047857 0%,#059669 55%,#6ee7b7 100%) !important;
      box-shadow: 0 10px 30px rgba(5,150,105,.50) !important;
      transform: translateY(-2px) !important;
    }
    /* Botón Formatos de Riego */
    .riego-open-btn {
      margin-top: -28px !important;
    }
    .riego-open-btn button {
      background: linear-gradient(135deg,#075985 0%,#0284c7 55%,#38bdf8 100%) !important;
      color: #fff !important;
      border: none !important;
      border-radius: 12px !important;
      height: 48px !important;
      width: 100% !important;
      font-family: 'Trebuchet MS',sans-serif !important;
      font-size: 12.5px !important;
      font-weight: 700 !important;
      letter-spacing: .08em !important;
      text-transform: uppercase !important;
      box-shadow: 0 6px 20px rgba(2,132,199,.30) !important;
      transition: all .22s ease !important;
      cursor: pointer !important;
    }
    .riego-open-btn button * { color:#fff !important; }
    .riego-open-btn button:hover {
      background: linear-gradient(135deg,#0369a1 0%,#0284c7 55%,#7dd3fc 100%) !important;
      box-shadow: 0 10px 28px rgba(2,132,199,.45) !important;
      transform: translateY(-2px) !important;
    }
    /* Botones deshabilitados — aspecto "próximamente" */
    div[data-testid="stButton"] > button:disabled {
      background:rgba(100,116,139,.07) !important;
      border:1px solid rgba(100,116,139,.18) !important;
      color:#94a3b8 !important; border-radius:10px !important;
      height:46px !important;
    }
    div[data-testid="stButton"] > button:disabled p { color:#94a3b8 !important; }
    </style>
    """, unsafe_allow_html=True)

    # ── Fila 1: Cards ─────────────────────────────────────────────────────────
    card_cols = st.columns(len(MODULES), gap="medium")
    for idx, mod in enumerate(MODULES):
        with card_cols[idx]:
            if mod["key"] == "mantenimiento" and kpis:
                _components.html(_mant_full_html(mod, kpis), height=276, scrolling=False)
            elif mod["key"] == "riego_formatos":
                _components.html(_riego_full_html(mod), height=276, scrolling=False)
            else:
                st.markdown(_module_card_html(mod, idx), unsafe_allow_html=True)

    # ── Fila 2: Botones alineados ──────────────────────────────────────────────
    btn_cols = st.columns(len(MODULES), gap="medium")
    for idx, mod in enumerate(MODULES):
        if mod["status"] != "active":
            continue
        with btn_cols[idx]:
            if mod["key"] == "mantenimiento":
                st.markdown('<div class="mant-open-btn">', unsafe_allow_html=True)
                if st.button("Abrir módulo →", key="mod_mantenimiento", use_container_width=True):
                    return "mantenimiento"
                st.markdown('</div>', unsafe_allow_html=True)
            else:
                css_class = f"{mod['key'].replace('_','-')}-open-btn"
                st.markdown(f'<div class="{css_class}">', unsafe_allow_html=True)
                if st.button("Abrir módulo →", key=f"mod_{mod['key']}", use_container_width=True):
                    return mod["key"]
                st.markdown('</div>', unsafe_allow_html=True)

    return None
