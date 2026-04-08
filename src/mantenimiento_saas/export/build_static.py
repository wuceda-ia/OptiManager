# -*- coding: utf-8 -*-
"""Genera `dist/dashboard.html` con datos del Excel embebidos."""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from mantenimiento_saas.config import get_project_root
from mantenimiento_saas.data import (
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
)


def _round_obj(o):
    if isinstance(o, dict):
        return {k: _round_obj(v) for k, v in o.items()}
    if isinstance(o, list):
        return [_round_obj(x) for x in o]
    if isinstance(o, float):
        return round(o, 2) if abs(o) < 1e12 else o
    return o


def _df_records(df: pd.DataFrame) -> list:
    if df.empty:
        return []
    clean = df.replace({float("nan"): None})
    return json.loads(clean.to_json(orient="records", double_precision=2))


def build_payload() -> dict:
    raw = load_base()
    jcol = _jornales_column(raw)
    ccol = _class_column(raw)
    years = available_years(raw)
    by_year: dict = {}
    for y in years:
        d = prepare_frame(raw, int(y), None)
        stats = avance_plan_stats(d, jcol)
        by_year[str(y)] = {
            "plan": stats,
            "supervisors": _df_records(supervisor_metrics(d, jcol)),
            "cultivos": _df_records(cultivo_avance(d, jcol)),
            "fundos": _df_records(fundo_ranking(d, jcol)),
            "mensual": _df_records(mensual(d, jcol)),
            "etapas": _df_records(etapas_avance(d, jcol)),
            "tabla": _df_records(tabla_fundos_clase(d, jcol, ccol)),
            "rows_filtered": int(len(d)),
        }
    return _round_obj(
        {
            "meta": {
                "source": find_excel().name,
                "built_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
            },
            "years": [str(y) for y in years],
            "byYear": by_year,
        }
    )


def main() -> int:
    root = get_project_root()
    tpl_path = root / "static_export" / "dashboard_template.html"
    out_dir = root / "dist"
    out_path = out_dir / "dashboard.html"
    if not tpl_path.is_file():
        print(f"ERROR: No existe {tpl_path}", file=sys.stderr)
        return 1
    out_dir.mkdir(parents=True, exist_ok=True)
    payload = build_payload()
    json_text = json.dumps(payload, ensure_ascii=False)
    tpl = tpl_path.read_text(encoding="utf-8")
    if "___DASHBOARD_DATA___" not in tpl:
        print("ERROR: Plantilla sin marcador ___DASHBOARD_DATA___", file=sys.stderr)
        return 1
    out = tpl.replace("___DASHBOARD_DATA___", json_text)
    out_path.write_text(out, encoding="utf-8")
    print(f"OK: {out_path} ({len(json_text)} bytes JSON, years {payload['years']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
