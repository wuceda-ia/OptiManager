# -*- coding: utf-8 -*-
"""Agregaciones desde Base_Mantenimiento (Excel)."""
from __future__ import annotations

import re
import unicodedata
from pathlib import Path
from typing import Optional

import pandas as pd

from mantenimiento_saas.config import get_data_search_roots

MES_ES = [
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
]

SUPERVISORES_ORDEN = [
    "Maribel Espinoza",
    "Rolando Villanueva",
    "Daniel Jimenez",
    "Roxana Siccha",
]

CULTIVOS_ORDEN = [
    ("Pitahaya", "PITAHAYA"),
    ("Palto", "PALTO"),
    ("Arándano", "ARANDANO"),
    ("Cítricos", "CITRICOS"),
]

FUNDOS_ORDEN = [
    "Oro Azul",
    "Agromas",
    "Gloria",
    "Mar Verde Ara",
    "Mar Verde Pal",
    "Sincromax",
    "Agricultor",
    "Frusol 1",
    "Frusol 2",
    "San Jose",
    "Yakuy Minka",
]

ETAPA_MAP: dict[str, list[str]] = {
    "Sedimentadores": ["SEDIMENTADORES", "SEDIMENTADOR"],
    "Cortinas / Hidrorellenado": ["CORTINAS/HIDROLLENADO"],
    "Reservorio": ["RESERVORIO"],
    "Fertiducto": ["FERTIDUCTOS"],
    "Campo": ["CAMPO"],
    "Losa de filtrado": ["LOSA DE FILTRADO"],
    "Nivel freático": ["NIVEL FREATICO", "NIVEL FREÁTICO"],
    "Aductor": ["ADUCTOR"],
    "Pozo tubular": ["POZO TUBULAR"],
}


def find_excel(root: Optional[Path] = None) -> Path:
    """Busca .xlsx en `data/` y en la raíz del repo (excluye temporales ~$)."""
    roots = [root] if root is not None else get_data_search_roots()
    for r in roots:
        if r is None or not r.is_dir():
            continue
        candidates = sorted(r.glob("*.xlsx"))
        candidates = [p for p in candidates if not p.name.startswith("~$")]
        for p in candidates:
            low = p.name.lower()
            if "gestion" in low and "mantenimiento" in low:
                return p
        for p in candidates:
            return p
    raise FileNotFoundError(
        "No hay archivo .xlsx. Colóquelo en la carpeta `data/` o en la raíz del proyecto."
    )


def _norm_txt(s) -> str:
    if pd.isna(s):
        return ""
    t = unicodedata.normalize("NFKD", str(s).strip())
    t = "".join(c for c in t if not unicodedata.combining(c))
    t = t.upper().strip()
    return re.sub(r"\s+", " ", t)


def _mes_index(val) -> Optional[int]:
    if pd.isna(val):
        return None
    t = str(val).strip().lower()
    for a, b in zip("áéíóú", "aeiou"):
        t = t.replace(a, b)
    t = re.sub(r"\s+", " ", t)
    try:
        return MES_ES.index(t) + 1
    except ValueError:
        return None


def classify_crit(val) -> str:
    if pd.isna(val):
        return "otros"
    s = _norm_txt(val)
    if "NO CRIT" in s or s.startswith("NO CRIT"):
        return "no_critico"
    if "CRIT" in s:
        return "critico"
    return "otros"


def _ano_column(df: pd.DataFrame) -> str:
    if len(df.columns) >= 2:
        return df.columns[1]
    raise ValueError("DataFrame sin columnas esperadas")


def _class_column(df: pd.DataFrame) -> str:
    for c in df.columns:
        if "clase" in str(c).lower() and "actividad" in str(c).lower():
            return c
    raise ValueError("No se encontró 'Clase de Actividad'")


def _jornales_column(df: pd.DataFrame) -> str:
    """Retorna la columna de conteo principal: Actividades preferido, Jornales como fallback."""
    for c in df.columns:
        if str(c).strip().lower() == "actividades":
            return c
    for c in df.columns:
        if "actividad" in str(c).lower():
            return c
    for c in df.columns:
        if "jornal" in str(c).lower():
            return c
    raise ValueError("No se encontró columna 'Actividades' ni 'Jornales'")


def load_base(path: Optional[Path] = None) -> pd.DataFrame:
    p = path or find_excel()
    return pd.read_excel(p, sheet_name="Base_Mantenimiento", engine="openpyxl")


def _tipo_actividad_column(df: pd.DataFrame) -> Optional[str]:
    for c in df.columns:
        cl = str(c).lower()
        if "clase" in cl and "actividad" in cl:
            return c
        if "tipo" in cl and "actividad" in cl:
            return c
    return None


def prepare_frame(
    df: pd.DataFrame,
    año: int,
    semana: Optional[int] = None,
    semana_max: Optional[int] = None,
) -> pd.DataFrame:
    ano_col = _ano_column(df)
    d = df.loc[df[ano_col] == año].copy()

    if semana is not None:
        d = d.loc[d["Semana"] == semana]
    elif semana_max is not None:
        d = d.loc[d["Semana"] <= semana_max]

    # Filtro permanente: solo actividades PREVENTIVAS
    tipo_col = _tipo_actividad_column(d)
    if tipo_col is not None:
        d = d.loc[d[tipo_col].astype(str).str.upper().str.strip() == "PREVENTIVO"]

    # Excluir actividades que contengan "almacenam" en cualquier columna de texto
    text_cols = d.select_dtypes(include="object").columns
    mask_alm = pd.Series(False, index=d.index)
    for col in text_cols:
        mask_alm |= d[col].astype(str).str.lower().str.contains("almacenam", na=False)
    d = d.loc[~mask_alm]

    d["_crit"] = d["Criticidad"].map(classify_crit)
    d["_mes_i"] = d["Mes"].map(_mes_index)
    d["_fundo_k"] = d["Fundo"].map(lambda x: _norm_txt(x))
    d["_cultivo_k"] = d["Cultivo"].map(lambda x: _norm_txt(x))
    d["_sup_k"] = d["Supervisor"].map(lambda x: _norm_txt(x))
    d["_etapa_k"] = d["Etapa del Sistema"].map(lambda x: _norm_txt(x))
    return d


def _sum_jor(df: pd.DataFrame, mask: pd.Series, jcol: str) -> float:
    m = mask if mask is not None else slice(None)
    return float(df.loc[m, jcol].fillna(0).sum())


def avance_plan_stats(d: pd.DataFrame, jcol: str) -> dict:
    plan = d["Fuente"].astype(str).str.upper().str.strip() == "PLAN"
    ejec = d["Fuente"].astype(str).str.upper().str.strip() == "EJECUTADO"

    tp, te = _sum_jor(d, plan, jcol), _sum_jor(d, ejec, jcol)
    pct_total = (100.0 * te / tp) if tp > 0 else 0.0

    out = {"plan_total": tp, "ejec_total": te, "pct_total": pct_total}

    for key, label in [("critico", "critico"), ("no_critico", "no_critico"), ("otros", "otros")]:
        m_plan = plan & (d["_crit"] == key)
        m_ejec = ejec & (d["_crit"] == key)
        p = _sum_jor(d, m_plan, jcol)
        e = _sum_jor(d, m_ejec, jcol)
        out[f"plan_{label}"] = p
        out[f"ejec_{label}"] = e
        out[f"pct_{label}"] = (100.0 * e / p) if p > 0 else 0.0

    return out


def supervisor_metrics(d: pd.DataFrame, jcol: str) -> pd.DataFrame:
    plan = d["Fuente"].astype(str).str.upper().str.strip() == "PLAN"
    ejec = d["Fuente"].astype(str).str.upper().str.strip() == "EJECUTADO"
    rows = []
    for disp in SUPERVISORES_ORDEN:
        m_sup = d["_sup_k"] == _norm_txt(disp)
        p = _sum_jor(d, plan & m_sup, jcol)
        e = _sum_jor(d, ejec & m_sup, jcol)
        pct = (100.0 * e / p) if p > 0 else 0.0
        rows.append({"Supervisor": disp, "Programado": p, "Ejecutado": e, "Pct": pct})
    return pd.DataFrame(rows)


def cultivo_avance(d: pd.DataFrame, jcol: str) -> pd.DataFrame:
    plan = d["Fuente"].astype(str).str.upper().str.strip() == "PLAN"
    ejec = d["Fuente"].astype(str).str.upper().str.strip() == "EJECUTADO"
    rows = []
    for label, key in CULTIVOS_ORDEN:
        m = d["_cultivo_k"] == key
        p = _sum_jor(d, plan & m, jcol)
        e = _sum_jor(d, ejec & m, jcol)
        pct = (100.0 * e / p) if p > 0 else 0.0
        rows.append({"Cultivo": label, "Pct": pct, "Programado": p, "Ejecutado": e})
    return pd.DataFrame(rows)


def fundo_ranking(d: pd.DataFrame, jcol: str) -> pd.DataFrame:
    plan = d["Fuente"].astype(str).str.upper().str.strip() == "PLAN"
    ejec = d["Fuente"].astype(str).str.upper().str.strip() == "EJECUTADO"
    rows = []
    for label in FUNDOS_ORDEN:
        key = _norm_txt(label)
        m = d["_fundo_k"] == key
        p = _sum_jor(d, plan & m, jcol)
        e = _sum_jor(d, ejec & m, jcol)
        pct = (100.0 * e / p) if p > 0 else 0.0
        rows.append({"Fundo": label, "Pct": pct, "Programado": p, "Ejecutado": e})
    return pd.DataFrame(rows)


def mensual(d: pd.DataFrame, jcol: str) -> pd.DataFrame:
    plan = d["Fuente"].astype(str).str.upper().str.strip() == "PLAN"
    ejec = d["Fuente"].astype(str).str.upper().str.strip() == "EJECUTADO"
    mes_labels = [m.capitalize() for m in MES_ES]
    prog = [0.0] * 12
    ejec_m = [0.0] * 12
    for i in range(1, 13):
        mi = d["_mes_i"] == i
        prog[i - 1] = _sum_jor(d, plan & mi, jcol)
        ejec_m[i - 1] = _sum_jor(d, ejec & mi, jcol)
    return pd.DataFrame({"Mes": mes_labels, "Programado": prog, "Ejecutado": ejec_m})


def etapas_avance(d: pd.DataFrame, jcol: str) -> pd.DataFrame:
    plan = d["Fuente"].astype(str).str.upper().str.strip() == "PLAN"
    ejec = d["Fuente"].astype(str).str.upper().str.strip() == "EJECUTADO"
    rows = []
    for label, keys in ETAPA_MAP.items():
        m = d["_etapa_k"].isin([_norm_txt(k) for k in keys])
        p = _sum_jor(d, plan & m, jcol)
        e = _sum_jor(d, ejec & m, jcol)
        pct = (100.0 * e / p) if p > 0 else 0.0
        rows.append({"Etapa": label, "Pct": pct, "Programado": p, "Ejecutado": e})
    return pd.DataFrame(rows)


def tabla_fundos_clase(d: pd.DataFrame, jcol: str, class_col: str) -> pd.DataFrame:
    plan = d["Fuente"].astype(str).str.upper().str.strip() == "PLAN"
    ejec = d["Fuente"].astype(str).str.upper().str.strip() == "EJECUTADO"

    fundos = sorted(d["_fundo_k"].dropna().unique())
    fundos = [k for k in fundos if k and str(k).strip() and str(k).upper() != "NAN"]
    ordered_keys = [_norm_txt(f) for f in FUNDOS_ORDEN]
    rest = [k for k in fundos if k not in ordered_keys]
    keys = [k for k in ordered_keys if k in fundos] + sorted(rest)

    rows = []
    for fk in keys:
        m_f = d["_fundo_k"] == fk
        p = _sum_jor(d, plan & m_f, jcol)
        e = _sum_jor(d, ejec & m_f, jcol)
        pct = (100.0 * e / p) if p > 0 else 0.0
        known = next((f for f in FUNDOS_ORDEN if _norm_txt(f) == fk), None)
        if known:
            disp_name = known
        elif (d["_fundo_k"] == fk).any():
            disp_name = str(d.loc[d["_fundo_k"] == fk, "Fundo"].iloc[0]).strip()
        else:
            disp_name = fk
        row = {
            "Fundo": disp_name,
            "Jornales_programados": p,
            "Jornales_ejecutados": e,
            "Cumplimiento_pct": pct,
        }
        for clase in ("PREVENTIVO", "CORRECTIVO", "MEJORA"):
            m_c = (
                ejec
                & m_f
                & (d[class_col].astype(str).str.upper().str.strip() == clase)
            )
            row[f"Ejec_{clase.title()}"] = _sum_jor(d, m_c, jcol)
        rows.append(row)
    return pd.DataFrame(rows)


def available_years(df: pd.DataFrame) -> list[int]:
    ano_col = _ano_column(df)
    s = df[ano_col].dropna()
    return sorted(s.astype(int).unique().tolist())


def available_weeks(d: pd.DataFrame) -> list[int]:
    s = d["Semana"].dropna().astype(int).unique().tolist()
    return sorted(s)
