# -*- coding: utf-8 -*-
"""KPIs del home (sin Streamlit) para la API / React."""
from __future__ import annotations

import datetime

from mantenimiento_saas.data import (
    MES_ES,
    avance_plan_stats,
    find_excel,
    load_base,
    mensual,
    prepare_frame,
)
from mantenimiento_saas.data.service import _jornales_column


def fetch_home_kpis() -> dict:
    """Misma lógica que `home_page._load_mant_kpis`, sin caché Streamlit."""
    try:
        path = find_excel()
        raw = load_base(path)
        jcol = _jornales_column(raw)
        año = datetime.date.today().year
        sem = datetime.date.today().isocalendar()[1]
        d = prepare_frame(raw, año, None, semana_max=sem)

        stats = avance_plan_stats(d, jcol)
        df_m = mensual(d, jcol)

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

        mes_actual = datetime.date.today().month
        monthly_pct = monthly_pct[:mes_actual]
        mes_labels = mes_labels[:mes_actual]

        return {
            "pct": round(stats["pct_total"], 1),
            "prog": int(round(stats["plan_total"])),
            "ejec": int(round(stats["ejec_total"])),
            "monthly": monthly_pct,
            "labels": mes_labels,
            "sem": sem,
            "año": año,
            "source": path.name,
        }
    except Exception:
        return {
            "pct": 0.0,
            "prog": 0,
            "ejec": 0,
            "monthly": [],
            "labels": [],
            "sem": 0,
            "año": 0,
            "source": "",
        }
