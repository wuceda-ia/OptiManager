# -*- coding: utf-8 -*-
"""
Conexión a SQL Server (Azure) — CSOL_DIGIPROY
Tabla: dbo.N2_AUTO_PE_CALIBRACION_DE_FERTIMETRO
"""
from __future__ import annotations

import os
from pathlib import Path

import pandas as pd
import streamlit as st

# Cargar .env desde la raíz del proyecto
try:
    from dotenv import load_dotenv
    _ENV = Path(__file__).resolve().parents[3] / ".env"
    load_dotenv(_ENV)
except ImportError:
    pass

_HOST_RAW = os.getenv("SQL_HOST", "")
_USER     = os.getenv("SQL_USER", "")
_PASS     = os.getenv("SQL_PASS", "")
_DB       = os.getenv("SQL_DB",   "")

# Separar host y puerto  (formato: "host,puerto")
if "," in _HOST_RAW:
    _HOST, _PORT = _HOST_RAW.rsplit(",", 1)
    _PORT = int(_PORT.strip())
else:
    _HOST, _PORT = _HOST_RAW, 1433

_TABLA = "dbo.N2_AUTO_PE_CALIBRACION_DE_FERTIMETRO"

# |margen_error| ≤ este % → fila "aprobado"; si no → "rechazado"
MARGEN_UMBRAL_APROBACION_PCT = 5.0

_QUERY = """
    SELECT
        [SubFundo]                        AS fundo,
        [Parcela]                         AS parcela,
        [Fertiducto]                      AS fertiducto,
        [Solucion]                        AS solucion,
        [apellidosNombres]                AS responsable,
        [Fecha]                           AS fecha,
        [FM-Serie]                        AS fm_serie,
        [FM-QNM3/Hr]                      AS fm_caudal,
        [FM-1Pulso]                       AS fm_pulso,
        [FC-Serie]                        AS fc_serie,
        [FC-QNM3/Hr]                      AS fc_caudal,
        [FC-1Pulso]                       AS fc_pulso,
        [Prueba]                          AS prueba,
        [LecturaInicialFertimetroMaster]  AS lect_ini_master,
        [LecturaFinalFertimetroMaster]    AS lect_fin_master,
        [LecturaInicialFertimetroaCalibrar] AS lect_ini_cal,
        [LecturaFinalFertimetroaCalibrar]   AS lect_fin_cal,
        [Master]                          AS master,
        [Fertimetro]                      AS fertimetro,
        [%MargedeError]                   AS margen_error,
        [Observacion]                     AS observacion
    FROM {tabla}
    WHERE CAST([Fecha] AS DATE) >= CAST(DATEADD(day, -{{dias}}, GETDATE()) AS DATE)
    ORDER BY [Fecha] DESC, [Prueba] ASC
""".format(tabla=_TABLA)


def _parse_host_port(host_raw: str) -> tuple[str, int]:
    raw = str(host_raw or "").strip()
    if "," in raw:
        h, p = raw.rsplit(",", 1)
        try:
            return h.strip(), int(p.strip())
        except Exception:
            return h.strip(), 1433
    return raw, 1433


def _cfg_from_env() -> dict[str, str]:
    return {
        "sql_host": _HOST_RAW,
        "sql_user": _USER,
        "sql_pass": _PASS,
        "sql_db": _DB,
    }


def _normalize_cfg(cfg: dict | None) -> dict[str, str]:
    base = _cfg_from_env()
    if isinstance(cfg, dict):
        for k in ("sql_host", "sql_user", "sql_pass", "sql_db"):
            v = cfg.get(k)
            if v is not None and str(v).strip():
                base[k] = str(v).strip()
    return base


def _conectar(cfg: dict | None = None):
    """Abre conexión a SQL Server. Lanza excepción si falla."""
    try:
        import pymssql
    except ImportError as e:
        raise RuntimeError("Instala pymssql: pip install pymssql") from e

    c = _normalize_cfg(cfg)
    host, port = _parse_host_port(c.get("sql_host", ""))

    return pymssql.connect(
        server=host,
        port=port,
        user=c.get("sql_user", ""),
        password=c.get("sql_pass", ""),
        database=c.get("sql_db", ""),
        timeout=30,
        login_timeout=15,
        charset="UTF-8",
    )


def fetch_calibraciones(dias: int = 30, conn_cfg: dict | None = None) -> pd.DataFrame:
    """
    Descarga registros de calibración (sin caché Streamlit).
    Usar desde FastAPI / scripts; en UI usar `cargar_calibraciones`.
    """
    try:
        conn = _conectar(conn_cfg)
        query = _QUERY.replace("{dias}", str(dias))
        cur = conn.cursor(as_dict=True)
        cur.execute(query)
        rows = cur.fetchall()
        conn.close()
        df = pd.DataFrame(rows) if rows else pd.DataFrame()

        df["fecha"] = pd.to_datetime(df["fecha"], errors="coerce")
        df["margen_error"] = pd.to_numeric(df["margen_error"], errors="coerce")

        umbral_pct = 5.0

        def _estado(row):
            e = row.get("margen_error")
            if pd.isna(e):
                return "pendiente"
            return "aprobado" if abs(float(e)) <= umbral_pct else "rechazado"

        df["estado"] = df.apply(_estado, axis=1)
        return df

    except Exception as exc:
        empty = pd.DataFrame()
        empty.attrs["error"] = str(exc)
        return empty


def slice_calibracion_grupo(
    df: pd.DataFrame,
    *,
    fundo: str,
    parcela: str,
    fc_serie: str,
    fecha: str,
) -> pd.DataFrame:
    """
    Filtra filas de una misma sesión de calibración (fundo, parcela, FC-serie y día de fecha).
    `fecha` en formato YYYY-MM-DD (como en la API JSON).
    """
    if df.empty:
        return df
    fdt = pd.to_datetime(fecha, errors="coerce")
    if pd.isna(fdt):
        return pd.DataFrame()
    day = fdt.normalize()
    d = df.copy()
    d["_day"] = pd.to_datetime(d["fecha"], errors="coerce").dt.normalize()
    mask = (
        (d["fundo"].astype(str) == str(fundo))
        & (d["parcela"].astype(str) == str(parcela))
        & (d["fc_serie"].astype(str) == str(fc_serie))
        & (d["_day"] == day)
    )
    return d.loc[mask].drop(columns=["_day"])


@st.cache_data(ttl=300, show_spinner=False)  # caché 5 min — Streamlit
def cargar_calibraciones(dias: int = 30) -> pd.DataFrame:
    """Descarga registros de calibración (con caché en app Streamlit)."""
    return fetch_calibraciones(dias)


def test_conexion(conn_cfg: dict | None = None) -> tuple[bool, str]:
    """Verifica la conexión. Devuelve (ok, mensaje)."""
    try:
        conn = _conectar(conn_cfg)
        cur  = conn.cursor()
        cur.execute("SELECT @@VERSION")
        ver = cur.fetchone()[0]
        conn.close()
        return True, ver.split("\n")[0].strip()
    except Exception as exc:
        return False, str(exc)


# ── Losa de Filtrados ─────────────────────────────────────────────────────────

_QUERY_LOSA = """
    SELECT
        [SubFundo]        AS fundo,
        [Parcela]         AS parcela,
        [Fecha]           AS fecha,
        [apellidosNombres] AS responsable,
        [TipoFiltro]      AS tipo_filtro,
        [EstadoFiltro]    AS estado_filtro,
        [PresionEntrada]  AS presion_entrada,
        [PresionSalida]   AS presion_salida,
        [DeltaPresion]    AS delta_presion,
        [EstadoGeneral]   AS estado_general,
        [Observacion]     AS observacion
    FROM dbo.N2_AUTO_PE_EVALUACION_LOSA_FILTRADOS
    WHERE CAST([Fecha] AS DATE) >= CAST(DATEADD(day, -{dias}, GETDATE()) AS DATE)
    ORDER BY [Fecha] DESC
"""


@st.cache_data(ttl=300, show_spinner=False)
def cargar_losa_filtrados(dias: int = 30) -> pd.DataFrame:
    """Carga evaluaciones de losa de filtrados. Retorna demo si DB no disponible."""
    try:
        conn  = _conectar()
        query = _QUERY_LOSA.replace("{dias}", str(dias))
        cur   = conn.cursor(as_dict=True)
        cur.execute(query)
        rows  = cur.fetchall()
        conn.close()
        df = pd.DataFrame(rows) if rows else pd.DataFrame()
        if not df.empty:
            df["fecha"] = pd.to_datetime(df["fecha"], errors="coerce")
            df["presion_entrada"] = pd.to_numeric(df["presion_entrada"], errors="coerce")
            df["presion_salida"]  = pd.to_numeric(df["presion_salida"],  errors="coerce")
            df["delta_presion"]   = pd.to_numeric(df["delta_presion"],   errors="coerce")
        return df
    except Exception as exc:
        empty = pd.DataFrame()
        empty.attrs["error"] = str(exc)
        empty.attrs["demo"]  = True
        return empty


# ── Fertiductos ───────────────────────────────────────────────────────────────

_QUERY_FERTIDUCTOS = """
    SELECT
        [SubFundo]        AS fundo,
        [Parcela]         AS parcela,
        [Fertiducto]      AS fertiducto,
        [Fecha]           AS fecha,
        [apellidosNombres] AS responsable,
        [EstadoFisico]    AS estado_fisico,
        [PresionEntrada]  AS presion_entrada,
        [PresionSalida]   AS presion_salida,
        [CaudalReal]      AS caudal_real,
        [CaudalNominal]   AS caudal_nominal,
        [Fugas]           AS fugas,
        [Observacion]     AS observacion
    FROM dbo.N2_AUTO_PE_EVALUACION_FERTIDUCTOS
    WHERE CAST([Fecha] AS DATE) >= CAST(DATEADD(day, -{dias}, GETDATE()) AS DATE)
    ORDER BY [Fecha] DESC
"""


@st.cache_data(ttl=300, show_spinner=False)
def cargar_fertiductos(dias: int = 30) -> pd.DataFrame:
    """Carga evaluaciones de línea de fertiductos. Retorna demo si DB no disponible."""
    try:
        conn  = _conectar()
        query = _QUERY_FERTIDUCTOS.replace("{dias}", str(dias))
        cur   = conn.cursor(as_dict=True)
        cur.execute(query)
        rows  = cur.fetchall()
        conn.close()
        df = pd.DataFrame(rows) if rows else pd.DataFrame()
        if not df.empty:
            df["fecha"]          = pd.to_datetime(df["fecha"], errors="coerce")
            df["presion_entrada"] = pd.to_numeric(df["presion_entrada"], errors="coerce")
            df["presion_salida"]  = pd.to_numeric(df["presion_salida"],  errors="coerce")
            df["caudal_real"]     = pd.to_numeric(df["caudal_real"],     errors="coerce")
            df["caudal_nominal"]  = pd.to_numeric(df["caudal_nominal"],  errors="coerce")
        return df
    except Exception as exc:
        empty = pd.DataFrame()
        empty.attrs["error"] = str(exc)
        empty.attrs["demo"]  = True
        return empty


# ── Regulación de Presiones ───────────────────────────────────────────────────

_QUERY_PRESIONES = """
    SELECT
        [SubFundo]          AS fundo,
        [Parcela]           AS parcela,
        [Cabezal]           AS cabezal,
        [Fecha]             AS fecha,
        [apellidosNombres]  AS responsable,
        [PuntoMedicion]     AS punto_medicion,
        [PresionRequerida]  AS presion_requerida,
        [PresionReal]       AS presion_real,
        [DiferenciaPct]     AS diferencia_pct,
        [Estado]            AS estado,
        [AjusteRealizado]   AS ajuste_realizado,
        [Observacion]       AS observacion
    FROM dbo.N2_AUTO_PE_REGULACION_PRESIONES
    WHERE CAST([Fecha] AS DATE) >= CAST(DATEADD(day, -{dias}, GETDATE()) AS DATE)
    ORDER BY [Fecha] DESC
"""


@st.cache_data(ttl=300, show_spinner=False)
def cargar_regulacion_presiones(dias: int = 30) -> pd.DataFrame:
    """Carga registros de regulación de presiones. Retorna demo si DB no disponible."""
    try:
        conn  = _conectar()
        query = _QUERY_PRESIONES.replace("{dias}", str(dias))
        cur   = conn.cursor(as_dict=True)
        cur.execute(query)
        rows  = cur.fetchall()
        conn.close()
        df = pd.DataFrame(rows) if rows else pd.DataFrame()
        if not df.empty:
            df["fecha"]             = pd.to_datetime(df["fecha"], errors="coerce")
            df["presion_requerida"] = pd.to_numeric(df["presion_requerida"], errors="coerce")
            df["presion_real"]      = pd.to_numeric(df["presion_real"],      errors="coerce")
            df["diferencia_pct"]    = pd.to_numeric(df["diferencia_pct"],    errors="coerce")
        return df
    except Exception as exc:
        empty = pd.DataFrame()
        empty.attrs["error"] = str(exc)
        empty.attrs["demo"]  = True
        return empty
