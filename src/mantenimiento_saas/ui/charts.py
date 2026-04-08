# -*- coding: utf-8 -*-
"""Figuras Plotly reutilizables."""
from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from mantenimiento_saas.ui.plotly_theme import (
    CHART,
    COL_EJEC,
    COL_GAUGE_CRIT,
    COL_GAUGE_NCRIT,
    COL_GAUGE_TOTAL,
    COL_LINE,
    META_PCT,
)


def fig_avance_plan(stats: dict) -> go.Figure:
    fig = make_subplots(
        rows=1,
        cols=3,
        specs=[[{"type": "domain"}, {"type": "domain"}, {"type": "domain"}]],
        horizontal_spacing=0.08,
        subplot_titles=(
            "Avance total del plan",
            "Actividades crÃ­ticas",
            "Actividades no crÃ­ticas",
        ),
    )

    def gauge(col: int, value: float, bar_color: str):
        fig.add_trace(
            go.Indicator(
                mode="gauge+number",
                value=min(round(value, 1), 100),
                number=dict(suffix="%", font=dict(size=26, family="Trebuchet MS, sans-serif")),
                gauge=dict(
                    axis=dict(range=[0, 100], tickwidth=0),
                    bar=dict(color=bar_color),
                    bgcolor="#e2e8f0",
                    borderwidth=0,
                    steps=[
                        dict(range=[0, META_PCT], color="#fee2e2"),
                        dict(range=[META_PCT, 70], color="#fef9c3"),
                        dict(range=[70, 100], color="#dcfce7"),
                    ],
                    threshold=dict(
                        line=dict(color="#7c3aed", width=2),
                        thickness=0.85,
                        value=META_PCT,
                    ),
                ),
            ),
            row=1,
            col=col,
        )

    gauge(1, stats["pct_total"], COL_GAUGE_TOTAL)
    gauge(2, stats["pct_critico"], COL_GAUGE_CRIT)
    gauge(3, stats["pct_no_critico"], COL_GAUGE_NCRIT)

    fig.update_layout(
        height=300,
        **CHART,
        title=dict(
            text="Avance del plan Â· referencia meta "
            + str(int(META_PCT))
            + "% (lÃ­nea violeta en medidores)",
            font=dict(size=14, color="#0f172a"),
            x=0.02,
            xanchor="left",
        ),
    )
    fig.update_annotations(font_size=11, font_color="#64748b")
    return fig


def fig_supervisores(df: pd.DataFrame) -> go.Figure:
    labels = df["Supervisor"].apply(lambda s: " ".join(str(s).split()[:2]))
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(
        go.Bar(
            name="Programado",
            x=labels,
            y=df["Programado"],
            marker=dict(
                color="rgba(148,163,184,0.55)",
                line=dict(color="#64748b", width=1),
                cornerradius=4,
            ),
        ),
        secondary_y=False,
    )
    fig.add_trace(
        go.Bar(
            name="Ejecutado",
            x=labels,
            y=df["Ejecutado"],
            marker=dict(color=COL_EJEC, line=dict(width=0), cornerradius=4),
        ),
        secondary_y=False,
    )
    fig.add_trace(
        go.Scatter(
            name="% Ejecutado",
            x=labels,
            y=df["Pct"],
            mode="lines+markers",
            line=dict(color=COL_LINE, width=3, shape="spline"),
            marker=dict(size=11, color=COL_LINE, line=dict(color="#fff", width=2)),
        ),
        secondary_y=True,
    )
    fig.add_hline(
        y=META_PCT,
        line_dash="dash",
        line_color="#7c3aed",
        line_width=2,
        annotation_text=f"Meta {int(META_PCT)}%",
        annotation_position="top right",
        secondary_y=True,
    )
    fig.update_yaxes(title_text="Jornales", secondary_y=False, gridcolor="#f1f5f9")
    fig.update_yaxes(
        title_text="% ejecutado",
        secondary_y=True,
        range=[0, 105],
        showgrid=False,
        ticksuffix="%",
    )
    fig.update_xaxes(tickangle=-20)
    fig.update_layout(
        barmode="group",
        bargap=0.18,
        height=380,
        legend=dict(orientation="h", yanchor="bottom", y=1.03, x=1, xanchor="right"),
        **CHART,
        title=dict(
            text="Supervisores Â· volumen y % (lÃ­nea) vs meta",
            font=dict(size=14, color="#0f172a"),
            x=0.02,
            xanchor="left",
        ),
    )
    return fig


def fig_cultivos(df: pd.DataFrame) -> go.Figure:
    fig = go.Figure(
        go.Bar(
            x=df["Pct"],
            y=df["Cultivo"],
            orientation="h",
            marker=dict(
                color=df["Pct"],
                colorscale=[[0, "#fecaca"], [0.5, "#fde68a"], [1, "#86efac"]],
                cmin=0,
                cmax=100,
                line=dict(color="#e2e8f0", width=1),
                cornerradius=4,
            ),
            text=[f"{v:.1f} %" for v in df["Pct"]],
            textposition="outside",
            textfont=dict(size=11, family="Trebuchet MS, sans-serif", color="#0f172a"),
        )
    )
    fig.add_vline(
        x=META_PCT,
        line_dash="dash",
        line_color="#7c3aed",
        line_width=2,
        annotation_text=f"Meta {int(META_PCT)}%",
        annotation_position="top",
    )
    fig.update_layout(
        height=300,
        xaxis=dict(
            title="% cumplimiento",
            range=[0, max(105, float(df["Pct"].fillna(0).max()) * 1.12)],
            gridcolor="#f1f5f9",
        ),
        yaxis=dict(title=""),
        **CHART,
        title=dict(
            text="Cultivos Â· semÃ¡foro de cumplimiento",
            font=dict(size=14, color="#0f172a"),
            x=0.02,
            xanchor="left",
        ),
    )
    return fig


def fig_fundos(df: pd.DataFrame) -> go.Figure:
    d = df.sort_values("Pct", ascending=True).copy()
    colors = []
    for v in d["Pct"]:
        if v >= META_PCT:
            colors.append("#059669")
        elif v >= META_PCT * 0.62:
            colors.append("#d97706")
        else:
            colors.append("#dc2626")
    fig = go.Figure(
        go.Bar(
            x=d["Pct"],
            y=d["Fundo"],
            orientation="h",
            marker=dict(color=colors, line=dict(color="#e2e8f0", width=1), cornerradius=4),
            text=[f"{v:.1f} %" for v in d["Pct"]],
            textposition="outside",
            textfont=dict(size=11, family="Trebuchet MS, sans-serif"),
        )
    )
    fig.add_vline(
        x=META_PCT,
        line_dash="dash",
        line_color="#7c3aed",
        line_width=2,
        annotation_text=f"Meta {int(META_PCT)}%",
        annotation_position="top",
    )
    fig.update_layout(
        height=360,
        xaxis=dict(
            title="% cumplimiento (ranking)",
            range=[0, max(105, float(d["Pct"].fillna(0).max()) * 1.12)],
            gridcolor="#f1f5f9",
        ),
        yaxis=dict(title=""),
        **CHART,
        title=dict(
            text="Fundos Â· ranking y brecha vs meta",
            font=dict(size=14, color="#0f172a"),
            x=0.02,
            xanchor="left",
        ),
    )
    return fig


def fig_mensual(df: pd.DataFrame) -> go.Figure:
    mes_c = df["Mes"].astype(str).str.slice(0, 3)
    pct_mes = (df["Ejecutado"] / df["Programado"].replace(0, float("nan")) * 100).fillna(0.0)
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(
        go.Bar(
            name="Programado",
            x=mes_c,
            y=df["Programado"],
            marker=dict(
                color="rgba(148,163,184,0.4)",
                line=dict(color="#94a3b8", width=1),
                cornerradius=3,
            ),
        ),
        secondary_y=False,
    )
    fig.add_trace(
        go.Bar(
            name="Ejecutado",
            x=mes_c,
            y=df["Ejecutado"],
            marker=dict(color=COL_EJEC, line=dict(width=0), cornerradius=3),
        ),
        secondary_y=False,
    )
    fig.add_trace(
        go.Scatter(
            name="% del mes",
            x=mes_c,
            y=pct_mes,
            mode="lines+markers",
            line=dict(color="#7c3aed", width=2.5, shape="spline"),
            marker=dict(size=7, color="#7c3aed", line=dict(color="#fff", width=1)),
            fill="tozeroy",
            fillcolor="rgba(124,58,237,0.12)",
        ),
        secondary_y=True,
    )
    fig.add_hline(
        y=META_PCT,
        line_dash="dot",
        line_color="#64748b",
        line_width=1,
        annotation_text=f"Meta {int(META_PCT)}%",
        annotation_position="bottom right",
        secondary_y=True,
    )
    fig.update_yaxes(title_text="Jornales", secondary_y=False, gridcolor="#f1f5f9")
    fig.update_yaxes(
        title_text="% cumpl. mensual",
        secondary_y=True,
        range=[0, 105],
        showgrid=False,
        ticksuffix="%",
    )
    fig.update_layout(
        barmode="group",
        bargap=0.25,
        height=400,
        xaxis=dict(title="", tickangle=0),
        legend=dict(orientation="h", y=1.06, x=1, xanchor="right"),
        **CHART,
        title=dict(
            text="Mensual Â· volumen + % ejecutado / programado",
            font=dict(size=14, color="#0f172a"),
            x=0.02,
            xanchor="left",
        ),
    )
    return fig


def fig_etapas(df: pd.DataFrame) -> go.Figure:
    fig = go.Figure(
        go.Bar(
            x=df["Pct"],
            y=df["Etapa"],
            orientation="h",
            marker=dict(
                color=df["Pct"],
                colorscale=[[0, "#fecaca"], [0.35, "#fde68a"], [0.65, "#a7f3d0"], [1, "#059669"]],
                cmin=0,
                cmax=100,
                line=dict(color="#e2e8f0", width=1),
                cornerradius=4,
            ),
            text=[f"{v:.1f} %" for v in df["Pct"]],
            textposition="outside",
            textfont=dict(size=10, family="Trebuchet MS, sans-serif"),
        )
    )
    fig.add_vline(
        x=META_PCT,
        line_dash="dash",
        line_color="#7c3aed",
        line_width=2,
        annotation_text=f"Meta {int(META_PCT)}%",
        annotation_position="top",
    )
    fig.update_layout(
        height=max(380, len(df) * 34),
        xaxis=dict(
            title="% cumplimiento por etapa",
            range=[0, max(105, float(df["Pct"].fillna(0).max()) * 1.12)],
            gridcolor="#f1f5f9",
        ),
        yaxis=dict(title="", automargin=True),
        **CHART,
        title=dict(
            text="Etapas del sistema Â· mapa de calor en barra",
            font=dict(size=14, color="#0f172a"),
            x=0.02,
            xanchor="left",
        ),
    )
    return fig

