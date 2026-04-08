"""
generar_base_mantenimiento_v5.py
Camposol S.A. — Gestión de Mantenimiento de Riego

ENFOQUE: APPEND (anexar) — NO hay JOIN entre plan y ejecutado.
  - Fila del PLAN    → Fuente="PLAN",      Actividades=1
  - Fila EJECUTADA   → Actividades=1/n con regla híbrida según el **PLAN**:
      • Si en el plan la misma actividad (Fundo+Etapa+Act+Destino) está programada en **más
        de una semana de campaña dentro del mismo Mes** → el ejecutado se cuenta **por semana**
        (1/n semanal; Brecha por **Año+Semana**).
      • Si el plan solo tiene **una** semana en ese mes para esa actividad → ejecutado **por mes**
        (suma mensual = 1; Brecha por **Año+Mes**).
      **VariasSemanasEnMes** = esa clave actividad-mes tiene varias semanas **programadas**.
      El conteo **no** usa la columna ConteoActividad de Digiproy.

Novedades v5 respecto a v4:
  1. Conteo híbrido según semanas programadas en el PLAN (no Digiproy ni semanas solo ejecutadas)
  2. Columna Sin_Plan: marca EJECUTADO sin match en el plan (esfuerzo extra)
  3. Validación de semanas huérfanas: log de semanas ejecutadas sin plan
  4. Caché Parquet: relectura rápida si los archivos fuente no cambiaron
  5. Hoja Resumen: pivot de % cumplimiento por Fundo/Mes en segunda pestaña
  6. Columna Brecha: Actividades PLAN − EJECUTADO por fila del plan
  7. Reintento si Excel de salida está abierto (aviso claro en lugar de error crudo)
  8. Escritura con xlsxwriter (batch, constant_memory) — 5-10x más rápido que openpyxl

KPIs en Power BI (medidas DAX):
  % Cumpl. Actividades = SUM(Actividades) FILTER Fuente=EJECUTADO
                       / SUM(Actividades) FILTER Fuente=PLAN
  (Cumplimiento/Brecha: por semana si el plan multi-semana en ese mes; si no, por mes.)
  Brecha Actividades   = SUM(Prog.Actividades) - SUM(Ejec.Actividades)
  % Cumpl. Jornales    = SUM(Jornales) FILTER EJECUTADO / SUM(Jornales) FILTER PLAN
  Esfuerzo Extra       = SUM(Jornales) WHERE Fuente=EJECUTADO AND Sin_Plan=TRUE

CONFIGURACIÓN: Ajustar rutas en el bloque CONFIG o usar variables de entorno:
  RUTA_PLAN, RUTA_EJEC, RUTA_SALIDA

Ejecutar: python generar_base_mantenimiento_v5.py
"""

import os
import hashlib
import logging
import pandas as pd
import numpy as np
from datetime import datetime
from pathlib import Path
import xlsxwriter

# ── LOGGING ──────────────────────────────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("mantenimiento_v5.log", encoding="utf-8"),
    ],
)
log = logging.getLogger(__name__)

# ── CONFIG ───────────────────────────────────────────────────────────────────

_SCRIPT_DIR   = Path(__file__).resolve().parent          # …\Script\4. Kpi Mtto riego
_COSTOS_RIEGO = _SCRIPT_DIR.parent.parent.parent         # …\Costos Riego  (sube 3 niveles)
_BASE         = _COSTOS_RIEGO / "12. Mtto de riego"

RUTA_PLAN   = Path(os.environ.get("RUTA_PLAN",   str(_BASE / "Planes" / "Planes de Mantenimiento.xlsx")))
RUTA_EJEC   = Path(os.environ.get("RUTA_EJEC",   str(_BASE / "Actividades ejecutadas" / "Actividades_digiproy.xlsx")))
RUTA_SALIDA = Path(os.environ.get("RUTA_SALIDA",
    r"C:\Users\wuceda\Camposol S.A\Control y Servicios Agrícolas - Riego\Mtto. Eléctrico\JGONZA"
    r"\INDICADORES\MTTO DE RIEGO\Planes de Mantenimiento\Base_Gestion_Mantenimiento_v5.xlsx"
))
RUTA_CALENDARIO = Path(os.environ.get("RUTA_CALENDARIO",
    str(_BASE / "Actividades ejecutadas" / "Calendario.xlsx")
))

# Carpeta caché Parquet (junto al script)
RUTA_CACHE = _SCRIPT_DIR / ".cache_mtto"

# ── CONSTANTES ───────────────────────────────────────────────────────────────

HORAS_POR_JORNAL: float = 8.5

MESES = {
    1: "Enero", 2: "Febrero", 3: "Marzo", 4: "Abril",
    5: "Mayo", 6: "Junio", 7: "Julio", 8: "Agosto",
    9: "Septiembre", 10: "Octubre", 11: "Noviembre", 12: "Diciembre",
}

# Columnas finales del Excel de salida
COLUMNAS = [
    # Identificación de origen
    "Fuente",               # "PLAN" o "EJECUTADO"
    # Dimensiones temporales
    "Año", "Semana", "Mes",
    # Dimensiones organizativas
    "Fundo", "Supervisor", "Cultivo",
    # Dimensiones de actividad
    "Etapa del Sistema", "Actividad", "Clase de Actividad", "Criticidad", "Destino",
    # ── COLUMNA de conteo normalizado ───────────────────────────────────
    # PLAN     → Actividades = 1
    # EJECUTADO→ 1/n híbrido: por semana si >1 semana en el mes; si no, por mes (ver docstring).
    "Actividades",
    # ── COLUMNA de jornales ──────────────────────────────────────────────
    # PLAN     → Jornales planificados
    # EJECUTADO→ Horas ejecutadas / 8.5
    "Jornales",
    # Brecha (solo filas PLAN): 1 - SUM(Actividades EJECUTADO mismo grupo)
    # Calculada post-merge para referencia rápida en Excel
    "Brecha",
    # Marca esfuerzo extra: EJECUTADO sin ningún registro PLAN equivalente
    "Sin_Plan",
    # TRUE si el PLAN programó esa actividad en >1 semana dentro del mismo Mes (corte Brecha semanal)
    "VariasSemanasEnMes",
    # Detalle ejecución (solo filas EJECUTADO)
    "Ejec.Fecha", "Ejec.Responsable", "Ejec.N_Registros",
    "Ejec.Diametro", "Ejec.Obs.Lote.Rtu",
    "Ejec.Tipo.Rotura", "Ejec.Observaciones",
]

# Anchos de columna para Excel
ANCHO = {
    "Fuente": 12,
    "Año": 6, "Semana": 7, "Mes": 13,
    "Fundo": 16, "Supervisor": 26, "Cultivo": 14,
    "Etapa del Sistema": 22, "Actividad": 42,
    "Clase de Actividad": 18, "Criticidad": 13, "Destino": 24,
    "Actividades": 14, "Jornales": 14,
    "Brecha": 10, "Sin_Plan": 10, "VariasSemanasEnMes": 12,
    "Ejec.Fecha": 13, "Ejec.Responsable": 28, "Ejec.N_Registros": 13,
    "Ejec.Diametro": 11, "Ejec.Obs.Lote.Rtu": 18,
    "Ejec.Tipo.Rotura": 15, "Ejec.Observaciones": 30,
}

# ── UTILIDADES ────────────────────────────────────────────────────────────────

def _norm(serie: pd.Series) -> pd.Series:
    return serie.astype(str).str.strip().str.upper()


def _norm1(x) -> str:
    s = str(x).strip().upper()
    return "" if s in ("", "NAN", "NONE") else s


def _clave_mes_ejec(fundo, etapa, act, dest, año, mes) -> tuple:
    """Clave canónica Fundo+Etapa+Act+Destino+Año+Mes para cruce PLAN / multi-semana."""
    a = pd.to_numeric(año, errors="coerce")
    a_i = int(a) if pd.notna(a) and int(a) != 0 else 0
    m = str(mes).strip() if mes is not None and pd.notna(mes) else ""
    if m.upper() == "NAN":
        m = ""
    else:
        # Mismo mes con distinta capitalización (plan MESES vs texto Calendario) debe cruzar
        m = m.upper()
    return (_norm1(fundo), _norm1(etapa), _norm1(act), _norm1(dest), a_i, m)


def _plan_multisemana_por_mes(plan: pd.DataFrame) -> tuple[set[tuple], pd.DataFrame]:
    """
    Detecta actividad-mes donde el PLAN tiene más de una Semana de campaña distinta.

    Retorna (conjunto de claves _clave_mes_ejec, subtabla con columna _n_sem_plan).
    """
    CLAVES_MES_PLAN = ["Fundo", "Etapa del Sistema", "Actividad", "Destino", "Año", "Mes"]
    nu = (
        plan.groupby(CLAVES_MES_PLAN, dropna=False)["Semana"]
        .nunique()
        .reset_index(name="_n_sem_plan")
    )
    sel = nu.loc[nu["_n_sem_plan"] > 1].copy()
    keys = {
        _clave_mes_ejec(
            r["Fundo"],
            r["Etapa del Sistema"],
            r["Actividad"],
            r["Destino"],
            r["Año"],
            r["Mes"],
        )
        for _, r in sel.iterrows()
    }
    return keys, sel


def _parse_fechas_es(serie: pd.Series) -> pd.Series:
    """
    Convierte fechas asumiendo formato latino **día/mes/año** en texto y Excel.
    Sin dayfirst=True, pandas suele leer 01/02/2026 como 1-feb-2026 (EE.UU.) en vez de 2-ene-2026.
    """
    return pd.to_datetime(serie, errors="coerce", dayfirst=True)


def _semana_a_mes(años: pd.Series, semanas: pd.Series,
                  mes_map: dict | None = None,
                  fechas: pd.Series | None = None) -> pd.Series:
    """
    Determina el nombre del mes para cada fila.

    Prioridad (EJECUTADO con fechas):
      1. mes_map[fecha] — columna Mes del Calendario.xlsx (clave = fecha).
      2. Mes **civil** de la fecha de ejecución (.month). Evita error clásico: semana de
         **campaña** 6 con jueves ISO en febrero → antes se ponía Febrero aunque la
         actividad fuera en enero.
      3. ISO: jueves de la semana ISO (Año+Semana) — último recurso o PLAN sin fecha.

    PLAN (sin fecha real): solo ISO desde Año+Semana del plan.
    """
    # Si tenemos mes_map y fechas (caso EJECUTADO), usar el mapa del calendario
    if mes_map and fechas is not None:
        result = []
        for fecha, año, sem in zip(fechas, años, semanas):
            if pd.notna(fecha):
                fd = fecha.date() if hasattr(fecha, "date") else fecha
                mes_cal = mes_map.get(fd)
                if mes_cal:
                    result.append(mes_cal)
                    continue
                # Mes civil de la fecha real (no semana ISO de campaña)
                try:
                    if hasattr(fd, "month"):
                        result.append(MESES.get(fd.month, ""))
                    else:
                        result.append(MESES.get(pd.Timestamp(fd).month, ""))
                    continue
                except Exception:
                    pass
            # Sin fecha válida: ISO por semana/año de campaña
            try:
                a = int(año) if pd.notna(año) else 0
                s = int(sem) if pd.notna(sem) else 0
                result.append(
                    MESES.get(datetime.fromisocalendar(a, max(1, s), 4).month, "")
                    if a and s else ""
                )
            except Exception:
                result.append("")
        return pd.Series(result, index=años.index)

    # Caso PLAN (sin fechas reales): derivar mes desde Semana+Año vía ISO
    result = []
    for año, sem in zip(años, semanas):
        try:
            a = int(año) if pd.notna(año) else 0
            s = int(sem) if pd.notna(sem) else 0
            result.append(
                MESES.get(datetime.fromisocalendar(a, max(1, s), 4).month, "")
                if a and s else ""
            )
        except Exception:
            result.append("")
    return pd.Series(result, index=años.index)



# ── CACHÉ PARQUET ─────────────────────────────────────────────────────────────

def _hash_archivo(ruta: Path) -> str:
    """MD5 de los primeros 64 KB + tamaño + mtime — rápido y suficientemente único."""
    h = hashlib.md5()
    stat = ruta.stat()
    h.update(f"{stat.st_size}|{stat.st_mtime}".encode())
    with open(ruta, "rb") as f:
        h.update(f.read(65536))
    return h.hexdigest()


def _cache_leer(nombre: str, ruta_fuente: Path) -> pd.DataFrame | None:
    """Devuelve DataFrame del caché si el archivo fuente no cambió, si no None."""
    import pickle
    RUTA_CACHE.mkdir(exist_ok=True)
    pkl       = RUTA_CACHE / f"{nombre}.pkl"
    hash_file = RUTA_CACHE / f"{nombre}.hash"
    if not pkl.exists() or not hash_file.exists():
        return None
    if hash_file.read_text().strip() == _hash_archivo(ruta_fuente):
        log.info("  📦 Caché válido — omitiendo relectura de %s", ruta_fuente.name)
        with open(pkl, "rb") as f:
            return pickle.load(f)
    return None


def _cache_guardar(nombre: str, ruta_fuente: Path, df: pd.DataFrame) -> None:
    import pickle
    RUTA_CACHE.mkdir(exist_ok=True)
    with open(RUTA_CACHE / f"{nombre}.pkl", "wb") as f:
        pickle.dump(df, f, protocol=pickle.HIGHEST_PROTOCOL)
    (RUTA_CACHE / f"{nombre}.hash").write_text(_hash_archivo(ruta_fuente))
    log.info("  💾 Caché actualizado para %s", nombre)



def _map_clase_criticidad(ruta: Path) -> tuple[dict, dict]:
    try:
        cls = pd.read_excel(ruta, sheet_name="Clase Actividad", header=0)
        cd, cr = {}, {}
        for _, row in cls.iterrows():
            act = str(row.iloc[0]).strip().upper()
            if act and act != "NAN":
                cd[act] = row.iloc[1] if len(row) > 1 and pd.notna(row.iloc[1]) else None
                cr[act] = row.iloc[2] if len(row) > 2 and pd.notna(row.iloc[2]) else None
        return cd, cr
    except Exception:
        return {}, {}


def _map_usuario(ruta: Path) -> tuple[dict, dict]:
    try:
        usr = pd.read_excel(ruta, sheet_name="Usuario", header=0)
        usr.columns = usr.columns.str.strip().str.upper()
        sup, fnd = {}, {}
        for _, row in usr.iterrows():
            cod = str(row.iloc[0]).strip()
            if cod and cod.upper() != "NAN":
                sup[cod] = row.get("SUPERVISORES")
                fnd[cod] = row.get("FUNDO")
        return sup, fnd
    except Exception:
        return {}, {}


def _map_calendario(_ignored: Path = None) -> tuple[dict, dict, dict]:
    """
    Lee el calendario externo (Calendario.xlsx) con data_only=True para obtener
    Semana, Mes y Año calculados por fecha — es la ÚNICA fuente de verdad temporal.

    Columnas esperadas en el calendario: Fecha | Semana | Mes | Año
    Retorna: sem_map, año_map, mes_map  (todos indexados por datetime.date)
    """
    try:
        from openpyxl import load_workbook as _lw
        import datetime as _dt
        wb = _lw(str(RUTA_CALENDARIO), read_only=True, data_only=True)
        ws = wb.active
        sem_map, año_map, mes_map = {}, {}, {}
        header_skipped = False
        for row in ws.iter_rows(values_only=True):
            if not header_skipped:
                header_skipped = True
                continue
            if len(row) < 4:
                continue
            fecha_raw, semana, mes_raw, anio = row[0], row[1], row[2], row[3]
            if fecha_raw is None or semana is None or anio is None:
                continue
            try:
                if isinstance(fecha_raw, _dt.datetime):
                    fd = fecha_raw.date()
                else:
                    fd = pd.to_datetime(fecha_raw, errors="coerce", dayfirst=True)
                    if pd.isna(fd):
                        continue
                    fd = fd.date()
                sem_map[fd] = int(semana)
                año_map[fd] = int(anio)
                # Mes: puede venir como nombre (str) o número (int)
                if mes_raw is not None:
                    mes_str = str(mes_raw).strip()
                    if mes_str and mes_str.upper() != "NAN":
                        mes_map[fd] = mes_str
            except Exception:
                continue
        wb.close()
        log.info("  Calendario externo cargado: %d fechas (%s → %s)",
                 len(sem_map),
                 min(sem_map) if sem_map else "?",
                 max(sem_map) if sem_map else "?")
        if not mes_map:
            log.warning("  ⚠ Calendario sin columna Mes — se derivará el mes desde Semana+Año (ISO)")
        return sem_map, año_map, mes_map
    except Exception as e:
        log.error("  ❌ No se pudo leer Calendario.xlsx: %s", e)
        return {}, {}, {}


def _map_equipo(ruta: Path) -> dict:
    try:
        eq = pd.read_excel(ruta, sheet_name="Equipo", header=0)
        return {
            str(k).strip().upper(): v
            for k, v in eq.set_index(eq.columns[0])[eq.columns[1]].to_dict().items()
            if pd.notna(k) and str(k).strip()
        }
    except Exception:
        return {}


# ── PASO 1: LEER PLAN ─────────────────────────────────────────────────────────

def leer_plan(ruta: Path) -> pd.DataFrame:
    cached = _cache_leer("plan", ruta)
    if cached is not None:
        cultivo_map = cached.groupby(_norm(cached["Destino"]))["Cultivo"].first().to_dict()
        return cached, cultivo_map

    log.info("Leyendo plan: %s", ruta)
    df = pd.read_excel(ruta, sheet_name="Base_Datos")
    log.info("  Plan bruto: %d filas", len(df))

    # Normalizar
    df["Etapa del Sistema"] = _norm(df["Etapa del Sistema"]).replace("FERTIDUCTO", "FERTIDUCTOS")
    df["_fnd"] = _norm(df["Fundo"])
    df["_eta"] = df["Etapa del Sistema"]
    df["_act"] = _norm(df["Actividades"])
    df["_dst"] = _norm(df["Destinos"])
    df["_sem"] = pd.to_numeric(df["Semana"], errors="coerce").fillna(0).astype(int)
    df["_año"] = pd.to_numeric(df["Año"],    errors="coerce").fillna(0).astype(int)

    # Criticidad
    crit = _norm(df.get("Criticidad", pd.Series(dtype=str)))
    crit = crit.replace({"NO CRITICO": "NO CRÍTICO", "NAN": ""})
    df["Criticidad"] = crit.where(crit != "", None)

    # Consolidar duplicados sumando Jornales
    claves = ["_fnd", "_eta", "_act", "_dst", "_sem", "_año"]
    if df.duplicated(subset=claves, keep=False).any():
        cols_suma  = [c for c in ["Jornales", "Conteo"] if c in df.columns]
        cols_first = [c for c in df.columns if c not in claves + cols_suma]
        agg_d = {c: "sum" for c in cols_suma}
        agg_d.update({c: "first" for c in cols_first})
        n0 = len(df)
        df = df.groupby(claves, dropna=False, as_index=False).agg(agg_d).reset_index(drop=True)
        log.warning("  Plan: %d → %d filas (duplicados consolidados sumando Jornales)", n0, len(df))

    # Diccionario Destino → Cultivo
    cultivo_map = df.groupby(_norm(df["Destinos"]))["Cultivo"].first().to_dict()

    # Supervisor: buscar columna por nombre (puede llamarse "Supervisor", "SUPERVISOR", etc.)
    _sup_cols = [c for c in df.columns if "SUPERVIS" in c.upper()]
    _sup_serie = df[_sup_cols[0]] if _sup_cols else pd.Series(np.nan, index=df.index)
    log.info("  Supervisor plan — columna: '%s'", _sup_cols[0] if _sup_cols else "⚠ no encontrada")

    # Clase de Actividad: buscar columna por nombre
    _cls_cols = [c for c in df.columns if "CLASE" in c.upper() and "ACT" in c.upper()]
    _cls_serie = df[_cls_cols[0]] if _cls_cols else pd.Series(np.nan, index=df.index)

    # Construir filas PLAN
    plan = pd.DataFrame({
        "Fuente":             "PLAN",
        "Año":                pd.to_numeric(df["_año"], errors="coerce").replace(0, np.nan),
        "Semana":             pd.to_numeric(df["_sem"], errors="coerce").replace(0, np.nan),
        "Fundo":              df["Fundo"],
        "Supervisor":         _sup_serie,
        "Cultivo":            df.get("Cultivo"),
        "Etapa del Sistema":  df["Etapa del Sistema"],
        "Actividad":          df["Actividades"],
        "Clase de Actividad": _cls_serie,
        "Criticidad":         df["Criticidad"],
        "Destino":            df["Destinos"],
        "Actividades":        1.0,
        "Jornales":           pd.to_numeric(df.get("Jornales"), errors="coerce"),
        "Brecha":             np.nan,   # se calcula en construir_tabla
        "Sin_Plan":           False,
    })

    plan["Mes"] = _semana_a_mes(plan["Año"], plan["Semana"])
    log.info("  Filas PLAN listas: %d", len(plan))
    _cache_guardar("plan", ruta, plan)
    return plan, cultivo_map


# ── PASO 2: LEER EJECUTADO ────────────────────────────────────────────────────

def leer_ejecutado(ruta: Path, cultivo_map: dict, plan: pd.DataFrame) -> pd.DataFrame:
    # NOTA: si los datos siguen incorrectos tras aplicar correcciones al script,
    # elimina la carpeta .cache_mtto para forzar relectura completa.
    cached = _cache_leer("ejec_planmult", ruta)
    if cached is not None:
        return cached

    log.info("Leyendo ejecutado: %s", ruta)
    df = pd.read_excel(ruta, sheet_name="Digiproy")
    df["Fecha"] = _parse_fechas_es(df["Fecha"])
    log.info("  Ejecutado bruto: %d filas", len(df))

    # Hojas auxiliares
    cls_map, crit_map = _map_clase_criticidad(ruta)
    sup_map, fnd_map  = _map_usuario(ruta)
    sem_map, año_map, mes_map = _map_calendario()
    equipo_map        = _map_equipo(ruta)

    # Clase Actividad y Criticidad
    act_up = _norm(df["Actividad"])
    if "ClaseActividad" not in df.columns:
        df["ClaseActividad"] = None
    if "Criticidad" not in df.columns:
        df["Criticidad"] = None
    df.loc[df["ClaseActividad"].isna(), "ClaseActividad"] = act_up[df["ClaseActividad"].isna()].map(cls_map)
    df.loc[df["Criticidad"].isna(),     "Criticidad"]     = act_up[df["Criticidad"].isna()].map(crit_map)

    # Supervisor y Fundo desde hoja Usuario
    cod = df["usuario"].astype(str)
    if "Supervisores" not in df.columns:
        df["Supervisores"] = None
    if "Fundo" not in df.columns:
        df["Fundo"] = None
    df.loc[df["Supervisores"].isna(), "Supervisores"] = cod[df["Supervisores"].isna()].map(sup_map)
    df.loc[df["Fundo"].isna(),        "Fundo"]        = cod[df["Fundo"].isna()].map(fnd_map)

    # Fundo desde hoja Equipo (fuente de verdad por destino)
    dst_up = _norm(df["Destino"])
    fundo_eq = dst_up.map(equipo_map)
    fnd_col = df.get("FND", pd.Series(dtype=object))
    df["Fundo"] = fnd_col.combine_first(fundo_eq).combine_first(df["Fundo"])

    # ── Semana, Año y Mes: SIEMPRE desde Calendario.xlsx (única fuente de verdad) ──
    # Se sobreescribe incondicionalmente cualquier valor que venga del Digiproy,
    # para evitar que datos pre-cargados incorrectos (ej: Semana 6 para 31/1/2026)
    # contaminen el resultado. El Calendario es la única fuente válida.
    fechas = df["Fecha"].dt.date
    df["SemanaCalendario"] = fechas.map(sem_map)   # sobreescritura total
    df["AnioCalendario"]   = fechas.map(año_map)   # sobreescritura total
    df["MesCalendario"]    = fechas.map(mes_map) if mes_map else None

    # Sin mapeo en calendario externo: advertir y excluir
    mask_fs = df["SemanaCalendario"].isna() & df["Fecha"].notna()
    if mask_fs.any():
        fechas_sin_mapa = df.loc[mask_fs, "Fecha"].dt.date.unique()[:5]
        log.warning(
            "  ⚠ %d registros con fecha sin cobertura en Calendario.xlsx — excluidos. "
            "Primeras fechas: %s",
            mask_fs.sum(), list(fechas_sin_mapa)
        )
        df = df[~mask_fs].copy()

    # Semana y Año de campaña — exclusivamente del Calendario
    sem_cal = pd.to_numeric(df["SemanaCalendario"], errors="coerce").fillna(0).astype(int)
    año_cal = pd.to_numeric(df["AnioCalendario"],   errors="coerce").fillna(0).astype(int)
    df["_sem"] = sem_cal
    df["_año"] = año_cal

    # Filtrar sin semana/año
    mask_inv = (df["_sem"] == 0) | (df["_año"] == 0)
    if mask_inv.any():
        log.warning("  ⚠ %d filas sin Semana/Año válido — excluidas", mask_inv.sum())
        df = df[~mask_inv].copy()

    # Normalizar EtapaSistema
    df["EtapaSistema"] = _norm(df["EtapaSistema"]).replace("FERTIDUCTO", "FERTIDUCTOS")

    # Criticidad normalizada
    crit = _norm(df["Criticidad"]).replace({"NO CRITICO": "NO CRÍTICO", "NAN": ""})
    df["Criticidad"] = crit.where(crit != "", None)

    # ── AGRUPACIÓN por semana (preserva todas las fechas individuales) ──
    # No se usa ConteoActividad de Digiproy: la columna Actividades del ejecutado sale solo
    # del reparto 1/n (plan multi-semana → por semana; resto → por mes).
    CLAVES = ["Fundo", "EtapaSistema", "Actividad", "Destino", "_sem", "_año"]
    agg = df.groupby(CLAVES, dropna=False).agg(
        Horas            = ("Horas",             "sum"),
        Fecha            = ("Fecha",             "max"),
        Responsable      = ("apellidosNombres",  "first"),
        Supervisor       = ("Supervisores",      "first"),
        ClaseActividad   = ("ClaseActividad",    "first"),
        Criticidad       = ("Criticidad",        "first"),
        Diametro         = ("Diametro",          "first"),
        ObsLoteRtu       = ("ObsLoteRtu",        "first"),
        TipoRotura       = ("TipoRotura",        "first"),
        Observaciones    = ("Observaciones",     "first"),
        N_Registros      = ("Horas",             "count"),
    ).reset_index()
    log.info("  Actividades ejecutadas: solo normalización 1/n (sin ConteoActividad Digiproy)")

    # ── Agrupación especial: Lectura de caudales / Pozo tubular ────────
    mask_lec = (
        _norm(agg["Actividad"]).str.contains("LECTURA DE CAUDALES", na=False) &
        _norm(agg["Destino"]).str.startswith("POZO TUBULAR", na=False)
    )
    if mask_lec.any():
        lec   = agg[mask_lec].copy().sort_values("Destino")
        resto = agg[~mask_lec].copy()
        CLAVES_LEC = ["Fundo", "EtapaSistema", "Actividad", "_sem", "_año"]
        lec_grp = lec.groupby(CLAVES_LEC, dropna=False).agg(
            Destino          = ("Destino",         "first"),
            Horas            = ("Horas",           "sum"),
            Fecha            = ("Fecha",           "max"),
            Responsable      = ("Responsable",     "first"),
            Supervisor       = ("Supervisor",      "first"),
            ClaseActividad   = ("ClaseActividad",  "first"),
            Criticidad       = ("Criticidad",      "first"),
            Diametro         = ("Diametro",        "first"),
            ObsLoteRtu       = ("ObsLoteRtu",      "first"),
            TipoRotura       = ("TipoRotura",      "first"),
            Observaciones    = ("Observaciones",   "first"),
            N_Registros      = ("N_Registros",     "sum"),
        ).reset_index()
        agg = pd.concat([resto, lec_grp], ignore_index=True)
        log.info("  Lectura de caudales: consolidada por fundo/semana ✅")

    # ── Mes desde el Calendario externo (única fuente de verdad) ────────
    # Si el calendario tiene columna Mes, se usa directo por fecha.
    # Si no, se deriva por ISO desde Semana+Año (fallback).
    agg["_mes_nombre"] = _semana_a_mes(
        pd.to_numeric(agg["_año"], errors="coerce"),
        pd.to_numeric(agg["_sem"], errors="coerce"),
        mes_map=mes_map if mes_map else None,
        fechas=agg["Fecha"] if mes_map else None,
    )

    # ── Conteo híbrido (criterio = PLAN, no ejecutado) ──────────────────
    # Si el plan programó >1 semana en el mismo Mes para esa actividad → 1/n por semana.
    # Si el plan solo tiene 1 semana en ese mes → 1/n por mes.
    plan_multi_keys, det_plan_mult = _plan_multisemana_por_mes(plan)
    CLAVES_MES_AGG = ["Fundo", "EtapaSistema", "Actividad", "Destino", "_año", "_mes_nombre"]
    CLAVES_SEM = ["Fundo", "EtapaSistema", "Actividad", "Destino", "_año", "_sem"]
    clave_filas = [
        _clave_mes_ejec(f, e, a, d, y, m)
        for f, e, a, d, y, m in zip(
            agg["Fundo"],
            agg["EtapaSistema"],
            agg["Actividad"],
            agg["Destino"],
            agg["_año"],
            agg["_mes_nombre"],
        )
    ]
    agg["_multi_semana_en_mes"] = [k in plan_multi_keys for k in clave_filas]
    n_por_sem = agg.groupby(CLAVES_SEM, dropna=False)["_año"].transform("count")
    n_por_mes = agg.groupby(CLAVES_MES_AGG, dropna=False)["_año"].transform("count")
    agg["Actividades_norm"] = np.where(
        agg["_multi_semana_en_mes"],
        (1.0 / n_por_sem).round(6),
        (1.0 / n_por_mes).round(6),
    )
    log.info(
        "  Plan: %d actividad-mes con >1 semana programada → ejecutado 1/n por semana; resto por mes ✅",
        len(plan_multi_keys),
    )
    if len(det_plan_mult) and len(det_plan_mult) <= 40:
        for _, r in det_plan_mult.iterrows():
            act = str(r["Actividad"])
            if len(act) > 50:
                act = act[:50] + "…"
            log.info(
                "    · plan: %s | %s | %s %s → %d semanas programadas",
                r["Fundo"],
                act,
                r["Mes"],
                r["Año"],
                int(r["_n_sem_plan"]),
            )

    # ── Sin_Plan: EJECUTADO sin ningún equivalente en PLAN ─────────────
    plan_keys = set(
        zip(
            _norm(plan["Fundo"].astype(str)),
            _norm(plan["Etapa del Sistema"].astype(str)),
            _norm(plan["Actividad"].astype(str)),
            _norm(plan["Destino"].astype(str)),
        )
    )
    ejec_key = list(zip(
        _norm(agg["Fundo"].astype(str)),
        _norm(agg["EtapaSistema"].astype(str)),
        _norm(agg["Actividad"].astype(str)),
        _norm(agg["Destino"].astype(str)),
    ))
    agg["Sin_Plan"] = [k not in plan_keys for k in ejec_key]
    n_sin_plan = agg["Sin_Plan"].sum()
    if n_sin_plan:
        log.warning("  ⚠ %d filas EJECUTADO sin match en PLAN (esfuerzo extra)", n_sin_plan)

    # ── Validar semanas huérfanas ───────────────────────────────────────
    plan_sem_keys = set(
        zip(
            _norm(plan["Fundo"].astype(str)),
            _norm(plan["Etapa del Sistema"].astype(str)),
            _norm(plan["Actividad"].astype(str)),
            plan["Semana"].fillna(0).astype(int),
            plan["Año"].fillna(0).astype(int),
        )
    )
    ejec_sem_keys = list(zip(
        _norm(agg["Fundo"].astype(str)),
        _norm(agg["EtapaSistema"].astype(str)),
        _norm(agg["Actividad"].astype(str)),
        agg["_sem"].astype(int),
        agg["_año"].astype(int),
    ))
    huerfanas = [k for k in ejec_sem_keys if k not in plan_sem_keys]
    if huerfanas:
        semanas_unicas = sorted(set((k[3], k[4]) for k in huerfanas))
        log.warning(
            "  ⚠ %d filas ejecutadas en semanas sin plan (posible error de digitación): %s",
            len(huerfanas),
            semanas_unicas[:10],
        )

    # ── Construir filas EJECUTADO ───────────────────────────────────────
    ejec = pd.DataFrame({
        "Fuente":             "EJECUTADO",
        "Año":                pd.to_numeric(agg["_año"], errors="coerce").replace(0, np.nan),
        "Semana":             pd.to_numeric(agg["_sem"], errors="coerce").replace(0, np.nan),
        "Fundo":              agg["Fundo"],
        "Supervisor":         agg.get("Supervisor"),
        "Cultivo":            _norm(agg["Destino"]).map(cultivo_map),
        "Etapa del Sistema":  agg["EtapaSistema"],
        "Actividad":          agg["Actividad"],
        "Clase de Actividad": agg.get("ClaseActividad"),
        "Criticidad":         agg.get("Criticidad"),
        "Destino":            agg["Destino"],
        "Actividades":        agg["Actividades_norm"],
        "Jornales":           (pd.to_numeric(agg["Horas"], errors="coerce") / HORAS_POR_JORNAL).round(4),
        "Brecha":             np.nan,                    # solo aplica a PLAN
        "Sin_Plan":           agg["Sin_Plan"],
        "VariasSemanasEnMes": agg["_multi_semana_en_mes"].values,
        "Ejec.Fecha":         agg["Fecha"],
        "Ejec.Responsable":   agg.get("Responsable"),
        "Ejec.N_Registros":   agg.get("N_Registros"),
        "Ejec.Diametro":      agg.get("Diametro"),
        "Ejec.Obs.Lote.Rtu":  agg.get("ObsLoteRtu"),
        "Ejec.Tipo.Rotura":   agg.get("TipoRotura"),
        "Ejec.Observaciones": agg.get("Observaciones"),
    })

    ejec["Mes"] = agg["_mes_nombre"].values
    log.info("  Filas EJECUTADO listas: %d", len(ejec))
    _cache_guardar("ejec_planmult", ruta, ejec)
    return ejec


# ── PASO 3: ANEXAR, CALCULAR BRECHA Y ORDENAR ────────────────────────────────

def construir_tabla(plan: pd.DataFrame, ejec: pd.DataFrame) -> pd.DataFrame:
    # Brecha: si el PLAN programó >1 semana en ese mes → comparar ejecutado por Semana; si no, por Mes.
    CLAVES_SEM = ["Fundo", "Etapa del Sistema", "Actividad", "Destino", "Año", "Semana"]
    CLAVES_MES_PLAN = ["Fundo", "Etapa del Sistema", "Actividad", "Destino", "Año", "Mes"]

    plan_multi_keys, _ = _plan_multisemana_por_mes(plan)

    ejec_claves = [
        _clave_mes_ejec(*t)
        for t in zip(
            ejec["Fundo"],
            ejec["Etapa del Sistema"],
            ejec["Actividad"],
            ejec["Destino"],
            ejec["Año"],
            ejec["Mes"],
        )
    ]
    mask_multi = np.array([k in plan_multi_keys for k in ejec_claves], dtype=bool)

    ejec_sum_sem = (
        ejec.loc[mask_multi]
        .groupby(CLAVES_SEM, dropna=False)["Actividades"]
        .sum()
        .reset_index()
        .rename(columns={"Actividades": "_ejec_sem"})
    )
    ejec_sum_mes = (
        ejec.loc[~mask_multi]
        .groupby(CLAVES_MES_PLAN, dropna=False)["Actividades"]
        .sum()
        .reset_index()
        .rename(columns={"Actividades": "_ejec_mes"})
    )

    semi = plan.merge(ejec_sum_sem, on=CLAVES_SEM, how="left")
    mesi = plan.merge(ejec_sum_mes, on=CLAVES_MES_PLAN, how="left")

    claves_plan = [
        _clave_mes_ejec(*t)
        for t in zip(
            plan["Fundo"],
            plan["Etapa del Sistema"],
            plan["Actividad"],
            plan["Destino"],
            plan["Año"],
            plan["Mes"],
        )
    ]
    usar_sem = np.array([k in plan_multi_keys for k in claves_plan], dtype=bool)

    sum_sem = semi["_ejec_sem"].fillna(0).to_numpy()
    sum_mes = mesi["_ejec_mes"].fillna(0).to_numpy()
    plan_m = plan.copy()
    plan_m["VariasSemanasEnMes"] = usar_sem
    plan_m["Brecha"] = (1.0 - np.where(usar_sem, sum_sem, sum_mes)).round(6)

    n_sin_ejec = (plan_m["Brecha"] == 1.0).sum()
    if n_sin_ejec:
        log.warning("  ⚠ %d actividades PLAN sin ningún registro ejecutado", n_sin_ejec)

    result = pd.concat([plan_m, ejec], ignore_index=True)
    result = result.reindex(columns=COLUMNAS)
    result = result.sort_values(
        ["Año", "Semana", "Fundo", "Etapa del Sistema", "Actividad", "Fuente"],
        na_position="last",
    ).reset_index(drop=True)
    log.info("Tabla final: %d filas (%d PLAN + %d EJECUTADO)",
             len(result),
             (result["Fuente"] == "PLAN").sum(),
             (result["Fuente"] == "EJECUTADO").sum())
    return result


# ── PASO 4: ESCRIBIR EXCEL LIVIANO ───────────────────────────────────────────

def _escribir_hoja_resumen(wb: xlsxwriter.Workbook, df: pd.DataFrame) -> None:
    """
    Hoja Resumen: pivot Supervisor × (EJECUTADO | PLAN) de Suma de Actividades.
    Replica la tabla dinámica de la imagen:
      Filas 1-4 : etiquetas de filtro (Año, Mes, Clase de Actividad, Actividad)
      Fila 6    : encabezado «Suma de Actividades» + «Etiquetas de columna»
      Fila 7    : «Etiquetas de fila» | EJECUTADO | PLAN
      Fila 8+   : un supervisor por fila con sus sumas
      Última    : Total general
    Los valores de filtro muestran el primer valor presente en los datos
    (o «Varios elementos» si hay más de uno).
    """

    # ── Formatos ──────────────────────────────────────────────────────
    FN = "Calibri"
    fmt_lbl = wb.add_format({"bold": True,  "font_name": FN, "font_size": 10})
    fmt_val = wb.add_format({"font_name": FN, "font_size": 10})
    fmt_col_hdr = wb.add_format({
        "bold": True, "font_name": FN, "font_size": 10,
        "bg_color": "#BDD7EE", "border": 1,
        "align": "center", "valign": "vcenter",
    })
    fmt_row_hdr = wb.add_format({
        "bold": True, "font_name": FN, "font_size": 10,
        "bg_color": "#BDD7EE", "border": 1,
    })
    fmt_num = wb.add_format({
        "num_format": "#,##0.00", "font_name": FN, "font_size": 10,
        "border": 1, "align": "right",
    })
    fmt_total_lbl = wb.add_format({
        "bold": True, "font_name": FN, "font_size": 10,
        "bg_color": "#BDD7EE", "border": 1,
    })
    fmt_total_num = wb.add_format({
        "bold": True, "num_format": "#,##0.00", "font_name": FN, "font_size": 10,
        "bg_color": "#BDD7EE", "border": 1, "align": "right",
    })
    fmt_filter_icon = wb.add_format({
        "font_name": FN, "font_size": 10,
        "bg_color": "#D9E1F2", "border": 1, "align": "center",
    })

    ws = wb.add_worksheet("Resumen")
    ws.set_column(0, 0, 26)   # Etiquetas de fila / Supervisor
    ws.set_column(1, 1, 16)   # EJECUTADO
    ws.set_column(2, 2, 16)   # PLAN

    # ── Helper: valor de filtro ───────────────────────────────────────
    def _filtro(serie: pd.Series) -> str:
        vals = serie.dropna().unique()
        vals = [str(v) for v in vals if str(v).strip() and str(v).upper() != "NAN"]
        if len(vals) == 0:
            return "(Todos)"
        if len(vals) == 1:
            return vals[0]
        return "(Varios elementos)"

    # ── Filas 1-4: etiquetas de filtro (0-indexed: rows 0-3) ─────────
    filtros = [
        ("Año",                _filtro(df["Año"].astype(str))),
        ("Mes",                _filtro(df["Mes"])),
        ("Clase de Actividad", _filtro(df["Clase de Actividad"])),
        ("Actividad",          _filtro(df["Actividad"])),
    ]
    for ri, (lbl, val) in enumerate(filtros):
        ws.write(ri, 0, lbl, fmt_lbl)
        ws.write(ri, 1, val, fmt_val)
        ws.write(ri, 2, "", fmt_filter_icon)   # icono de filtro (columna C)
        ws.set_row(ri, 16)

    # ── Fila 5: vacía ─────────────────────────────────────────────────
    ws.set_row(4, 8)

    # ── Fila 6: título pivot ──────────────────────────────────────────
    ws.write(5, 0, "Suma de Actividades", fmt_col_hdr)
    ws.write(5, 1, "Etiquetas de columna", fmt_col_hdr)
    ws.write(5, 2, "", fmt_col_hdr)
    ws.set_row(5, 18)

    # ── Fila 7: encabezados de columna ───────────────────────────────
    ws.write(6, 0, "Etiquetas de fila", fmt_row_hdr)
    ws.write(6, 1, "EJECUTADO",          fmt_col_hdr)
    ws.write(6, 2, "PLAN",               fmt_col_hdr)
    ws.set_row(6, 18)

    # ── Pivot: Supervisor × Fuente ────────────────────────────────────
    pivot = (
        df.groupby(["Supervisor", "Fuente"], dropna=False)["Actividades"]
        .sum()
        .unstack(fill_value=0)
        .reindex(columns=["EJECUTADO", "PLAN"], fill_value=0)
    )
    supervisores = sorted(pivot.index.dropna(), key=lambda x: str(x))

    total_ejec = pivot["EJECUTADO"].sum() if "EJECUTADO" in pivot.columns else 0
    total_plan = pivot["PLAN"].sum()      if "PLAN"      in pivot.columns else 0

    # ── Filas de datos ────────────────────────────────────────────────
    for ri, sup in enumerate(supervisores, 7):
        ejec_v = pivot.loc[sup, "EJECUTADO"] if "EJECUTADO" in pivot.columns else 0
        plan_v = pivot.loc[sup, "PLAN"]      if "PLAN"      in pivot.columns else 0
        ws.write(ri, 0, str(sup),  fmt_row_hdr)
        ws.write(ri, 1, ejec_v,    fmt_num)
        ws.write(ri, 2, plan_v,    fmt_num)
        ws.set_row(ri, 16)

    # ── Total general ─────────────────────────────────────────────────
    ri_total = 7 + len(supervisores)
    ws.write(ri_total, 0, "Total general", fmt_total_lbl)
    ws.write(ri_total, 1, total_ejec,      fmt_total_num)
    ws.write(ri_total, 2, total_plan,      fmt_total_num)
    ws.set_row(ri_total, 18)

    ws.freeze_panes(7, 1)
    log.info("  Hoja Resumen escrita (%d supervisores)", len(supervisores))


def escribir_excel(df: pd.DataFrame, ruta: Path, reintentos: int = 3) -> None:
    """
    Excel liviano optimizado para Power BI — xlsxwriter batch + hoja Resumen.
    Reintenta si el archivo está abierto en Excel (PermissionError).
    """
    import time

    XL_FMT = {
        "Año":              "0",
        "Semana":           "0",
        "Actividades":      "#,##0.000000",
        "Jornales":         "#,##0.00",
        "Brecha":           "#,##0.000000",
        "Ejec.Fecha":       "dd/mm/yyyy",
        "Ejec.N_Registros": "0",
    }

    n_rows = len(df)
    n_cols = len(COLUMNAS)
    ruta.parent.mkdir(parents=True, exist_ok=True)

    # ── Reintento si archivo bloqueado ────────────────────────────────
    for intento in range(1, reintentos + 1):
        try:
            # Prueba rápida de escritura antes de construir el workbook
            if ruta.exists():
                ruta.rename(ruta)   # no mueve, solo verifica acceso
            break
        except (PermissionError, OSError):
            if intento == reintentos:
                raise PermissionError(
                    f"\n❌ El archivo está abierto en Excel, ciérralo y vuelve a ejecutar:\n   {ruta}"
                )
            log.warning(
                "  ⚠ Archivo bloqueado (intento %d/%d) — reintentando en 5s...",
                intento, reintentos,
            )
            time.sleep(5)

    # constant_memory=False para poder escribir la hoja Resumen (necesita datos)
    wb = xlsxwriter.Workbook(str(ruta), {
        "strings_to_numbers": False,
        "strings_to_dates":   False,
        "constant_memory":    False,
        "default_date_format": "dd/mm/yyyy",
    })
    ws = wb.add_worksheet("Base_Mantenimiento")

    # ── Formatos ──────────────────────────────────────────────────────
    fmt_hdr  = wb.add_format({
        "bold": True, "font_name": "Calibri", "font_size": 10,
        "align": "center", "valign": "vcenter", "text_wrap": True,
    })
    fmt_data = wb.add_format({"font_name": "Calibri", "font_size": 9, "valign": "vcenter"})
    fmt_col  = {
        col: wb.add_format({
            "font_name": "Calibri", "font_size": 9,
            "valign": "vcenter", "num_format": fmt_str,
        })
        for col, fmt_str in XL_FMT.items()
    }

    # ── Encabezado ────────────────────────────────────────────────────
    ws.set_row(0, 28)
    for ci, col in enumerate(COLUMNAS):
        ws.write(0, ci, col, fmt_hdr)
        ws.set_column(ci, ci, ANCHO.get(col, 14))

    # ── Datos en batch ────────────────────────────────────────────────
    df = df.copy()
    if "Ejec.Fecha" in df.columns:
        df["Ejec.Fecha"] = _parse_fechas_es(df["Ejec.Fecha"])

    log.info("  Escribiendo %d filas (xlsxwriter batch)...", n_rows)

    col_idx = {col: i for i, col in enumerate(COLUMNAS)}
    for ri, row in enumerate(df.itertuples(index=False), 1):
        if ri % 10_000 == 0:
            log.info("    ... %d/%d", ri, n_rows)
        for ci, col in enumerate(COLUMNAS):
            val = row[ci]
            fmt = fmt_col.get(col, fmt_data)
            if col == "Ejec.Fecha":
                if isinstance(val, pd.Timestamp) and not pd.isna(val):
                    ws.write_datetime(ri, ci, val.to_pydatetime(), fmt)
                else:
                    ws.write_blank(ri, ci, None, fmt_data)
            elif val is None or (isinstance(val, float) and (np.isnan(val) or np.isinf(val))):
                ws.write_blank(ri, ci, None, fmt_data)
            else:
                ws.write(ri, ci, val, fmt)

    ws.freeze_panes(1, 0)
    ws.autofilter(0, 0, n_rows, n_cols - 1)

    # ── Hoja Resumen ─────────────────────────────────────────────────
    _escribir_hoja_resumen(wb, df)

    wb.close()
    log.info("  ✅ Guardado: %s", ruta)



# ── VALIDACIONES ──────────────────────────────────────────────────────────────

def validar_rutas() -> None:
    log.info("Rutas:")
    log.info("  Plan       : %s", RUTA_PLAN)
    log.info("  Ejecutado  : %s", RUTA_EJEC)
    log.info("  Calendario : %s", RUTA_CALENDARIO)
    log.info("  Salida     : %s", RUTA_SALIDA)
    errores = []
    for nombre, ruta in [("Plan", RUTA_PLAN), ("Ejecutado", RUTA_EJEC), ("Calendario", RUTA_CALENDARIO)]:
        if not ruta.exists():
            errores.append(f"  ❌ {nombre} no encontrado: {ruta}")
        else:
            log.info("  ✅ %s encontrado", nombre)
    if errores:
        raise FileNotFoundError("\n".join(errores))


def imprimir_resumen(df: pd.DataFrame) -> None:
    plan_rows = (df["Fuente"] == "PLAN").sum()
    ejec_rows = (df["Fuente"] == "EJECUTADO").sum()

    act_plan = pd.to_numeric(df.loc[df["Fuente"] == "PLAN", "Actividades"], errors="coerce").fillna(0).sum()
    act_ejec = pd.to_numeric(df.loc[df["Fuente"] == "EJECUTADO", "Actividades"], errors="coerce").fillna(0).sum()
    jor_plan = pd.to_numeric(df.loc[df["Fuente"] == "PLAN", "Jornales"], errors="coerce").fillna(0).sum()
    jor_ejec = pd.to_numeric(df.loc[df["Fuente"] == "EJECUTADO", "Jornales"], errors="coerce").fillna(0).sum()
    pct_act  = act_ejec / act_plan * 100 if act_plan else 0
    pct_jorn = jor_ejec / jor_plan * 100 if jor_plan else 0

    sep = "─" * 48
    log.info(sep)
    log.info("  Filas PLAN            : %6d", plan_rows)
    log.info("  Filas EJECUTADO       : %6d", ejec_rows)
    log.info("  Total filas           : %6d", len(df))
    log.info(sep)
    log.info("  Actividades PLAN      : %6d", int(act_plan))
    log.info("  Actividades EJECUTADO : %6d  (%.1f%%)", int(act_ejec), pct_act)
    log.info("  Jornales PLAN         : %9.1f", jor_plan)
    log.info("  Jornales EJECUTADO    : %9.1f  (%.1f%%)", jor_ejec, pct_jorn)
    log.info(sep)


# ── MAIN ──────────────────────────────────────────────────────────────────────

def main() -> None:
    sep = "═" * 60
    t0  = datetime.now()
    log.info(sep)
    log.info("  BASE GESTIÓN MANTENIMIENTO v5 — %s", t0.strftime("%Y-%m-%d %H:%M"))
    log.info("  MODO: APPEND | 1/n híbrido semana-mes | Brecha | Sin_Plan | Caché | Resumen")
    log.info(sep)

    validar_rutas()

    log.info("[1/4] Leyendo plan...")
    plan, cultivo_map = leer_plan(RUTA_PLAN)

    log.info("[2/4] Leyendo ejecutado...")
    ejec = leer_ejecutado(RUTA_EJEC, cultivo_map, plan)

    log.info("[3/4] Construyendo tabla (Brecha + Sin_Plan)...")
    result = construir_tabla(plan, ejec)

    imprimir_resumen(result)

    log.info("[4/4] Escribiendo Excel (Base_Mantenimiento + Resumen)...")
    escribir_excel(result, RUTA_SALIDA)

    elapsed = (datetime.now() - t0).total_seconds()
    log.info(sep)
    log.info("  Completado en %.1fs  |  %d filas totales", elapsed, len(result))
    log.info(sep)


if __name__ == "__main__":
    main()