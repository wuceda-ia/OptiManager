# -*- coding: utf-8 -*-
"""Aplicación Streamlit principal."""
from __future__ import annotations

import datetime
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as _components
from mantenimiento_saas.ui.login_page import show_login, logout_with_cookie
from mantenimiento_saas.ui.home_page import show_home
from mantenimiento_saas.ui.riego_formatos_page import show_riego_formatos

from mantenimiento_saas.data import (
    CULTIVOS_ORDEN,
    ETAPA_MAP,
    FUNDOS_ORDEN,
    MES_ES,
    SUPERVISORES_ORDEN,
    available_weeks,
    available_years,
    avance_plan_stats,
    cultivo_avance,
    etapas_avance,
    find_excel,
    fundo_ranking,
    load_base,
    mensual,
    prepare_frame,
    supervisor_metrics,
    tabla_fundos_clase,
    _class_column,
    _jornales_column,
    _norm_txt,
)
from mantenimiento_saas.ui.html_charts import html_gauge_donut, html_supervisores_vertical, html_cultivos_bars, html_fundos_ranking
from mantenimiento_saas.ui.plotly_theme import META_PCT
from mantenimiento_saas.ui.styles import MSAAS_DASHBOARD_BG_OVERLAY_HTML, STREAMLIT_CUSTOM_CSS
from mantenimiento_saas.ui.svg_charts import (
    show_svg,
    svg_horizontal_bars_pct,
    svg_mensual,
    svg_supervisores,
)


@st.cache_data(show_spinner=False)
def _load_raw(path_resolved: str, _mtime: float):
    path = Path(path_resolved)
    return load_base(path), str(path.name)


def main() -> None:
    st.set_page_config(
        page_title="Mantenimiento SaaS · Panel",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    # ── Login guard ───────────────────────────────────────────────────────────
    if not show_login():
        st.stop()

    # ── Menú home — navegación entre módulos ──────────────────────────────────
    if "current_page" not in st.session_state:
        st.session_state["current_page"] = "home"

    if st.session_state["current_page"] == "home":
        selected = show_home()
        if selected:
            st.session_state["current_page"] = selected
            if selected == "riego_formatos":
                st.session_state["rf_vista"] = "menu"
            st.rerun()
        st.stop()

    if st.session_state["current_page"] == "riego_formatos":
        show_riego_formatos()
        st.stop()

    # Botón "← Inicio" en sidebar para volver al home
    st.sidebar.markdown("""
    <style>
    .back-btn > [data-testid="stButton"] > button {
      background:rgba(110,231,183,.12) !important;
      border:1px solid rgba(110,231,183,.35) !important;
      color:#065f46 !important; font-weight:700 !important;
      font-family:'Trebuchet MS',sans-serif !important;
      font-size:11px !important; letter-spacing:.06em !important;
    }
    .back-btn > [data-testid="stButton"] > button p { color:#065f46 !important; }
    </style>
    """, unsafe_allow_html=True)
    st.sidebar.markdown('<div class="back-btn">', unsafe_allow_html=True)
    if st.sidebar.button("← Volver al inicio", use_container_width=True):
        st.session_state["current_page"] = "home"
        st.rerun()
    st.sidebar.markdown('</div>', unsafe_allow_html=True)
    st.sidebar.divider()

    st.markdown(STREAMLIT_CUSTOM_CSS, unsafe_allow_html=True)
    st.markdown(MSAAS_DASHBOARD_BG_OVERLAY_HTML, unsafe_allow_html=True)

    _xlsx = find_excel()
    df_raw, src_name = _load_raw(str(_xlsx.resolve()), _xlsx.stat().st_mtime)
    years = available_years(df_raw)
    jcol  = _jornales_column(df_raw)
    ccol  = _class_column(df_raw)

    # ── Sidebar — usuario activo + logout ────────────────────────────────────
    user = st.session_state.get("user", {})
    st.sidebar.markdown(
        f"""
        <div style="
          background:rgba(110,231,183,0.12);border:1px solid rgba(110,231,183,0.35);
          border-radius:12px;padding:10px 14px;margin-bottom:14px;
          font-family:'Trebuchet MS',sans-serif;
        ">
          <div style="font-size:9px;font-weight:700;letter-spacing:.10em;
                      text-transform:uppercase;color:#6b9e80;">Sesión activa</div>
          <div style="font-size:13px;font-weight:700;color:#065f46;margin-top:2px;">
            🌿 {user.get('name','—')}
          </div>
          <div style="font-size:9.5px;color:#9bb8a8;margin-top:1px;">
            {user.get('role','').capitalize()} · @{user.get('username','—')}
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if st.sidebar.button("Cerrar sesión", use_container_width=True):
        logout_with_cookie(st)
        st.rerun()

    st.sidebar.divider()

    # ── Sidebar — filtros en orden ────────────────────────────────────────────
    st.sidebar.header("Filtros")
    st.sidebar.caption(f"Fuente: `{src_name}`")

    # 1. Año
    año = st.sidebar.selectbox("Año", options=years, index=len(years) - 1)
    d_año = prepare_frame(df_raw, int(año), None)

    # 2. Mes
    meses_disp = [m.capitalize() for m in MES_ES]
    mes_opt = st.sidebar.selectbox("Mes", options=["Todos"] + meses_disp, index=0)
    mes_idx = None if mes_opt == "Todos" else meses_disp.index(mes_opt) + 1

    # 3. Semana (dependiente del año)
    weeks = available_weeks(d_año)
    semana_opt = st.sidebar.selectbox(
        "Semana",
        options=["Todas"] + [str(w) for w in weeks],
        index=0,
    )
    semana = None if semana_opt == "Todas" else int(semana_opt)

    # 4. Supervisor
    sup_opt = st.sidebar.selectbox(
        "Supervisor",
        options=["Todos"] + SUPERVISORES_ORDEN,
        index=0,
    )

    # 5. Cultivo
    cult_labels = [label for label, _ in CULTIVOS_ORDEN]
    cult_opt = st.sidebar.selectbox(
        "Cultivo",
        options=["Todos"] + cult_labels,
        index=0,
    )

    # 6. Fundo
    fundo_opt = st.sidebar.selectbox(
        "Fundo",
        options=["Todos"] + FUNDOS_ORDEN,
        index=0,
    )

    # ── Aplicar todos los filtros ─────────────────────────────────────────────
    # Acumula hasta la semana actual cuando no se elige semana específica
    semana_actual = datetime.date.today().isocalendar()[1]
    semana_max    = semana_actual if semana is None else None
    d = prepare_frame(df_raw, int(año), semana, semana_max=semana_max)

    if mes_idx is not None:
        d = d.loc[d["_mes_i"] == mes_idx]

    if sup_opt != "Todos":
        d = d.loc[d["_sup_k"] == _norm_txt(sup_opt)]

    if cult_opt != "Todos":
        _, cult_key = next(c for c in CULTIVOS_ORDEN if c[0] == cult_opt)
        d = d.loc[d["_cultivo_k"] == cult_key]

    if fundo_opt != "Todos":
        d = d.loc[d["_fundo_k"] == _norm_txt(fundo_opt)]

    # ── Efecto dimmed: gauge opacado si hay filtro específico activo ─────────
    _any_specific = (sup_opt != "Todos") or (cult_opt != "Todos") or (fundo_opt != "Todos")

    dim_gauge  = _any_specific   # el gauge es resumen global → siempre se opaca
    dim_zeros  = _any_specific   # dentro de cada chart, items sin data se opagan individualmente

    # ── Resumen de filtros activos ────────────────────────────────────────────
    filtros_activos = [
        f"año **{año}**",
        *([] if mes_opt == "Todos" else [f"mes **{mes_opt}**"]),
        *([] if semana_opt == "Todas" else [f"semana **{semana}**"]),
        *([] if sup_opt == "Todos" else [f"supervisor **{sup_opt.split()[0]}**"]),
        *([] if cult_opt == "Todos" else [f"cultivo **{cult_opt}**"]),
        *([] if fundo_opt == "Todos" else [f"fundo **{fundo_opt}**"]),
    ]

    st.title("CUMPLIMIENTO DE PLANES DE MANTENIMIENTO DE RIEGO")

    # Descripción del período visualizado
    if semana_opt != "Todas":
        periodo_txt = f"semana **{semana}**"
    elif mes_opt != "Todos":
        periodo_txt = f"mes **{mes_opt}**"
    else:
        periodo_txt = f"acumulado semanas **1 – {semana_actual}** · año **{año}**"

    st.caption(f"Actividades preventivas · {periodo_txt}")

    stats    = avance_plan_stats(d, jcol)
    gap_meta = round(META_PCT - stats["pct_total"], 1)
    prog     = int(stats["plan_total"])
    ejec     = int(stats["ejec_total"])
    pct      = stats["pct_total"]
    diff     = ejec - prog
    pct_color  = "#065f46" if pct >= META_PCT else "#dc2626"
    diff_color = "#065f46" if diff >= 0 else "#dc2626"
    diff_sign  = "+" if diff >= 0 else ""
    fmt = lambda n: f"{abs(n):,}".replace(",", ".")

    if semana_opt != "Todas":
        card_title = f"Semana {semana}"
    elif mes_opt != "Todos":
        card_title = f"Avance {mes_opt}"
    else:
        card_title = "Avance acumulado"

    bar_w = min(int(round(pct)), 100)
    _components.html(f"""<!DOCTYPE html>
<html><head><meta charset="utf-8">
<style>
*{{box-sizing:border-box;margin:0;padding:0;}}
html,body{{height:100%;background:transparent;font-family:'Trebuchet MS',sans-serif;}}
body{{padding:4px 2px;display:flex;align-items:stretch;}}

.row{{display:flex;gap:10px;width:100%;}}

/* ── Tarjeta base ── */
.card{{
  background:#fff;
  border:1px solid rgba(110,231,183,.38);
  border-radius:18px;
  padding:14px 18px;
  box-shadow:0 2px 14px rgba(0,80,40,.06);
  display:flex;flex-direction:column;
}}

/* ── Tarjeta principal (% + barra + stats) ── */
.card-main{{
  flex:3;
  background:linear-gradient(135deg,#f4fdf9 0%,#eafaf3 100%);
  border-color:rgba(52,211,153,.45);
}}
.main-top{{display:flex;align-items:center;gap:0;justify-content:space-between;}}
.pct-block{{display:flex;align-items:baseline;gap:4px;}}
.pct-num{{font-size:34px;font-weight:800;line-height:1;color:{pct_color};}}
.pct-sym{{font-size:16px;font-weight:700;color:{pct_color};opacity:.7;}}
.stats-block{{display:flex;gap:20px;}}
.stat{{text-align:right;}}
.stat-val{{font-size:16px;font-weight:700;line-height:1;color:#1a2e22;}}
.stat-val.green{{color:#34d399;}}
.stat-lbl{{font-size:8.5px;font-weight:600;letter-spacing:.06em;text-transform:uppercase;color:#9bb8a8;margin-top:2px;}}
.divider{{width:1px;background:rgba(110,231,183,.3);margin:0 2px;align-self:stretch;}}
/* barra de progreso */
.track{{width:100%;height:6px;background:rgba(110,231,183,.18);border-radius:99px;overflow:hidden;margin-top:10px;}}
.fill{{height:100%;border-radius:99px;background:linear-gradient(90deg,#a7f3d0,{pct_color});width:{bar_w}%;}}
.meta-txt{{font-size:8.5px;color:#9bb8a8;margin-top:5px;}}
.meta-txt b{{font-weight:700;}}
.card-title{{font-size:9px;font-weight:700;letter-spacing:.12em;text-transform:uppercase;color:#6b9e80;margin-bottom:8px;}}

/* ── Tarjeta variación ── */
.card-side{{flex:1;justify-content:center;gap:4px;}}
.var-val{{font-size:28px;font-weight:800;line-height:1;color:{diff_color};}}
.var-lbl{{font-size:8.5px;font-weight:600;letter-spacing:.06em;text-transform:uppercase;color:#9bb8a8;}}
</style></head>
<body>
<div class="row">

  <div class="card card-main">
    <div class="card-title">{card_title}</div>
    <div class="main-top">
      <div class="pct-block">
        <span class="pct-num">{int(round(pct))}</span>
        <span class="pct-sym">%</span>
      </div>
      <div class="stats-block">
        <div class="stat">
          <div class="stat-val">{fmt(prog)}</div>
          <div class="stat-lbl">Programadas</div>
        </div>
        <div class="divider"></div>
        <div class="stat">
          <div class="stat-val green">{fmt(ejec)}</div>
          <div class="stat-lbl">Ejecutadas</div>
        </div>
        <div class="divider"></div>
        <div class="stat">
          <div class="stat-val" style="color:{diff_color};">{diff_sign}{fmt(diff)}</div>
          <div class="stat-lbl">Variación</div>
        </div>
      </div>
    </div>
    <div class="track"><div class="fill"></div></div>
  </div>

  <div class="card card-side">
    <div class="card-title">Variación</div>
    <div class="var-val">{diff_sign}{fmt(diff)}</div>
    <div class="var-lbl">Ejec. vs Prog.</div>
  </div>

  <div class="card card-side" id="extra1">
    <div class="card-title">—</div>
    <div class="var-val" style="color:#9bb8a8;font-size:20px;">—</div>
    <div class="var-lbl">&nbsp;</div>
  </div>

  <div class="card card-side" id="extra2">
    <div class="card-title">—</div>
    <div class="var-val" style="color:#9bb8a8;font-size:20px;">—</div>
    <div class="var-lbl">&nbsp;</div>
  </div>

</div>
</body></html>""", height=118)



    df_cult = cultivo_avance(d, jcol)
    row1_a, row1_b, row1_c = st.columns([1, 1.6, 1])
    with row1_a:
        gauge_html = html_gauge_donut(
            pct_total  = stats["pct_total"],
            pct_crit   = stats["pct_critico"],
            pct_ncrit  = stats["pct_no_critico"],
            plan_crit  = stats["plan_critico"],
            ejec_crit  = stats["ejec_critico"],
            plan_ncrit = stats["plan_no_critico"],
            ejec_ncrit = stats["ejec_no_critico"],
            meta       = META_PCT,
            dimmed     = dim_gauge,
        )
        _components.html(gauge_html, height=310, scrolling=False)
    with row1_b:
        df_sup = supervisor_metrics(d, jcol)
        sup_html = html_supervisores_vertical(
            supervisores = df_sup["Supervisor"].tolist(),
            programado   = df_sup["Programado"].tolist(),
            ejecutado    = df_sup["Ejecutado"].tolist(),
            pct          = df_sup["Pct"].tolist(),
            meta         = META_PCT,
            dim_zeros    = dim_zeros,
        )
        _components.html(sup_html, height=310, scrolling=False)
    with row1_c:
        cult_html = html_cultivos_bars(
            cultivos   = df_cult["Cultivo"].tolist(),
            pct        = df_cult["Pct"].tolist(),
            programado = df_cult["Programado"].tolist(),
            ejecutado  = df_cult["Ejecutado"].tolist(),
            dim_zeros  = dim_zeros,
        )
        _components.html(cult_html, height=310, scrolling=False)

    df_fundo = fundo_ranking(d, jcol).sort_values("Pct", ascending=False)
    fundo_col, _ = st.columns([1, 1])
    with fundo_col:
        fundo_html = html_fundos_ranking(
            df_fundo["Fundo"].tolist(),
            df_fundo["Pct"].tolist(),
            df_fundo["Programado"].tolist(),
            df_fundo["Ejecutado"].tolist(),
            meta      = META_PCT,
            dim_zeros = dim_zeros,
        )
        _components.html(fundo_html, height=380, scrolling=False)

    show_svg(st, svg_mensual(mensual(d, jcol), META_PCT, svg_uid="mes"))

    row4_a, row4_b = st.columns([1, 1])
    df_etapa = etapas_avance(d, jcol)
    with row4_a:
        show_svg(
            st,
            svg_horizontal_bars_pct(
                df_etapa["Etapa"].tolist(),
                df_etapa["Pct"].tolist(),
                "Etapas del sistema · cumplimiento",
                META_PCT,
                svg_uid="etapa",
                label_w=210,
                chart_w=360,
            ),
        )
    with row4_b:
        st.markdown("##### Jornales por semana · detalle por fundo")
        if semana is None:
            st.caption(
                "Vista acumulada del año (todas las semanas): programado y ejecutado por fundo, cumplimiento % y desglose ejecutado en preventivo, correctivo y mejora."
            )
        else:
            st.caption(
                f"Solo semana **{semana}**: mismos indicadores por fundo para la semana seleccionada."
            )
        tbl = tabla_fundos_clase(d, jcol, ccol)
        tbl_disp = tbl.rename(
            columns={
                "Jornales_programados": "Prog.",
                "Jornales_ejecutados": "Ejec.",
                "Cumplimiento_pct": "Cumpl. %",
                "Ejec_Preventivo": "Prev.",
                "Ejec_Correctivo": "Corr.",
                "Ejec_Mejora": "Mej.",
            }
        )
        tbl_disp["Cumpl. %"] = tbl_disp["Cumpl. %"].fillna(0).clip(0, 100)
        st.dataframe(
            tbl_disp,
            width="stretch",
            hide_index=True,
            height=min(520, 48 + len(tbl_disp) * 36),
            column_config={
                "Fundo": st.column_config.TextColumn("Fundo", width="medium"),
                "Prog.": st.column_config.NumberColumn("Jorn. prog.", format="%.2f"),
                "Ejec.": st.column_config.NumberColumn("Jorn. ejec.", format="%.2f"),
                "Cumpl. %": st.column_config.ProgressColumn(
                    "Cumplimiento",
                    min_value=0,
                    max_value=100,
                    format="%.1f%%",
                ),
                "Prev.": st.column_config.NumberColumn("Ejec. preventivo", format="%.2f"),
                "Corr.": st.column_config.NumberColumn("Ejec. correctivo", format="%.2f"),
                "Mej.": st.column_config.NumberColumn("Ejec. mejora", format="%.2f"),
            },
        )

    with st.expander("Notas técnicas"):
        st.markdown(
            f"""
            - **Archivo:** se detecta automáticamente el `.xlsx` en `data/` o en la raíz del proyecto.
            - **Etapas:** agrupación según mapa interno ({len(ETAPA_MAP)} etapas).
            - **Criticidad:** según columna *Criticidad*; el resto va a *otros*.
            - **Visualización:** gráficos generados como **SVG** (`mantenimiento_saas.ui.svg_charts`) para escalado nítido y estilo corporativo.
            """
        )
