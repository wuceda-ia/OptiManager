# -*- coding: utf-8 -*-
"""Resumen del dashboard Excel (cumplimiento) serializado para React."""
from __future__ import annotations

import datetime
from typing import Any

from mantenimiento_saas.data import (
    CULTIVOS_ORDEN,
    FUNDOS_ORDEN,
    MES_ES,
    SUPERVISORES_ORDEN,
    available_weeks,
    available_years,
    avance_plan_stats,
    cultivo_avance,
    find_excel,
    fundo_ranking,
    load_base,
    mensual,
    prepare_frame,
    supervisor_metrics,
    _jornales_column,
    _norm_txt,
)
from mantenimiento_saas.config import get_meta_pct

from mantenimiento_saas.api.jsonutil import records_from_dataframe


def build_dashboard_summary(
    año: int,
    mes_nombre: str | None,
    semana: int | None,
    supervisor: str | None,
    cultivo_label: str | None,
    fundo: str | None,
) -> dict[str, Any]:
    xlsx = find_excel()
    df_raw = load_base(xlsx)
    jcol = _jornales_column(df_raw)
    semana_actual = datetime.date.today().isocalendar()[1]
    semana_max = semana_actual if semana is None else None
    d = prepare_frame(df_raw, int(año), semana, semana_max=semana_max)

    mes_idx: int | None = None
    if mes_nombre and mes_nombre != "Todos":
        meses_disp = [m.capitalize() for m in MES_ES]
        if mes_nombre in meses_disp:
            mes_idx = meses_disp.index(mes_nombre) + 1

    if mes_idx is not None:
        d = d.loc[d["_mes_i"] == mes_idx]

    if supervisor and supervisor != "Todos":
        d = d.loc[d["_sup_k"] == _norm_txt(supervisor)]

    if cultivo_label and cultivo_label != "Todos":
        _, cult_key = next(c for c in CULTIVOS_ORDEN if c[0] == cultivo_label)
        d = d.loc[d["_cultivo_k"] == cult_key]

    if fundo and fundo != "Todos":
        d = d.loc[d["_fundo_k"] == _norm_txt(fundo)]

    stats = avance_plan_stats(d, jcol)
    df_cult = cultivo_avance(d, jcol)
    df_sup = supervisor_metrics(d, jcol)
    df_fundo = fundo_ranking(d, jcol).sort_values("Pct", ascending=False)
    df_mensual = mensual(d, jcol)

    return {
        "meta_pct": float(get_meta_pct()),
        "source": xlsx.name,
        "stats": {
            "pct_total": float(stats["pct_total"]),
            "pct_critico": float(stats["pct_critico"]),
            "pct_no_critico": float(stats["pct_no_critico"]),
            "plan_total": float(stats["plan_total"]),
            "ejec_total": float(stats["ejec_total"]),
            "plan_critico": float(stats["plan_critico"]),
            "ejec_critico": float(stats["ejec_critico"]),
            "plan_no_critico": float(stats["plan_no_critico"]),
            "ejec_no_critico": float(stats["ejec_no_critico"]),
        },
        "cultivos": records_from_dataframe(df_cult),
        "supervisores": records_from_dataframe(df_sup),
        "fundos": records_from_dataframe(df_fundo),
        "mensual": records_from_dataframe(df_mensual),
        "filtros": {
            "años": [int(y) for y in available_years(df_raw)],
            "meses": ["Todos"] + [m.capitalize() for m in MES_ES],
            "semanas_por_año": [int(w) for w in available_weeks(prepare_frame(df_raw, int(año), None))],
            "supervisores": ["Todos"] + list(SUPERVISORES_ORDEN),
            "cultivos": ["Todos"] + [c[0] for c in CULTIVOS_ORDEN],
            "fundos": ["Todos"] + list(FUNDOS_ORDEN),
        },
    }


def default_año() -> int:
    return datetime.date.today().year
