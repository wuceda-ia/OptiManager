# -*- coding: utf-8 -*-
from mantenimiento_saas.config import get_meta_pct

META_PCT = get_meta_pct()

CHART = dict(
    template="plotly_white",
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="#ffffff",
    font=dict(family="Trebuchet MS, sans-serif", size=12, color="#334155"),
    margin=dict(l=52, r=52, t=56, b=44),
)
COL_PROG = "#94a3b8"
COL_EJEC = "#2563eb"
COL_LINE = "#0d9488"
COL_ACCENT = "#4f46e5"
COL_GAUGE_TOTAL = "#1e293b"
COL_GAUGE_CRIT = "#2563eb"
COL_GAUGE_NCRIT = "#7c3aed"

PLOTLY_CONFIG = {
    "displayModeBar": True,
    "displaylogo": False,
    "modeBarButtonsToRemove": ["lasso2d", "select2d"],
    "toImageButtonOptions": {"format": "png", "filename": "dashboard_mantenimiento"},
}
