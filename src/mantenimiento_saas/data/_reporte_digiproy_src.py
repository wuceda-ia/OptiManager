"""
reporte_digiproy.py  v4
═══════════════════════════════════════════════════════════════
Reporte diario — Actividades Digiproy (Mantenimiento de Riego)
wuceda — Camposol S.A.

FLUJO:
  1. Conecta a Azure SQL (CSOL_DIGIPROY)
  2. Carga incremental por ventana deslizante (VENTANA_DIAS=14):
       - Primera vez: descarga TODO el historial de la BD
       - Siguientes veces: solo últimos 28 días por fechaSincronizacion
       - Fusión por codigoHistoricoEvaluacion:
           · Registro modificado  → reemplaza fila en Excel
           · Registro nuevo       → agrega al historial
           · Fuera de ventana     → intacto, no se toca
  3. Replica lógica del Power Query: normaliza grupos 1-8,
     filtros y JOIN con tabla de usuarios
  4. Escribe historial completo actualizado en Excel (hoja Digiproy)
  5. Genera reporte de los últimos 9 días
  6. Guarda digiproy_correo.html en Informes/ (vista) y un .eml estándar RFC 822 listo
     para abrir/enviar desde cualquier cliente (Outlook, Thunderbird, etc.).
     Outlook automático solo si DIGIPROY_ENVIAR_OUTLOOK=1.
  7. Teams (tarjeta adaptativa)

Si la BD no está disponible, usa los datos existentes del Excel.
═══════════════════════════════════════════════════════════════
"""

import sys
import os
import getpass

# ── Forzar UTF-8 en stdout/stderr al correr desde pipeline ──────────
# Evita UnicodeEncodeError con tildes/emojis en Windows (cp1252).
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

import time
import tempfile
import atexit

# ══════════════════════════════════════════════════════════════
#  MUTEX GLOBAL — archivo de bloqueo compartido entre todos
#  los scripts que usan Outlook
# ══════════════════════════════════════════════════════════════
# Todos los scripts que envían correo por Outlook deben usar
# las mismas funciones _adquirir_lock_outlook() y
# _liberar_lock_outlook(), apuntando al mismo archivo lock.
# Así se turnan automáticamente sin importar cuántos scripts
# haya ni en qué orden se ejecuten.
#
# El archivo lock se crea en %TEMP% (ej: C:\Users\wuceda\AppData\Local\Temp)
# bajo el nombre: outlook_envio.lock
#
# _ESPERA_MAX_SEG : tiempo máximo de espera por el lock (default: 10 min)
# _INTERVALO_SEG  : frecuencia de reintento si el lock está ocupado

_LOCK_FILE      = os.path.join(tempfile.gettempdir(), "outlook_envio.lock")
_ESPERA_MAX_SEG = 600   # 10 minutos
_INTERVALO_SEG  = 10    # revisar cada 10 segundos
_lock_fd        = None  # descriptor global del archivo lock


def _adquirir_lock_outlook():
    """
    Espera hasta que ningún otro script esté usando Outlook,
    luego adquiere el lock escribiendo el PID en el archivo.
    Si el lock no se puede adquirir en _ESPERA_MAX_SEG segundos,
    continúa de todas formas con una advertencia.
    """
    global _lock_fd
    import msvcrt  # Solo disponible en Windows

    t_inicio = time.time()
    primer_intento = True

    while True:
        try:
            fd = open(_LOCK_FILE, "w")
            msvcrt.locking(fd.fileno(), msvcrt.LK_NBLCK, 1)
            # Lock adquirido — guardar descriptor para liberarlo después
            _lock_fd = fd
            _lock_fd.write(str(os.getpid()))
            _lock_fd.flush()
            return
        except OSError:
            # Otro proceso tiene el lock
            transcurrido = int(time.time() - t_inicio)
            if primer_intento:
                print(f"\n    🔒 Otro script está usando Outlook. Esperando turno...")
                print(f"       (máximo {_ESPERA_MAX_SEG // 60} minutos de espera)\n")
                primer_intento = False
            if transcurrido >= _ESPERA_MAX_SEG:
                print(f"    ⚠️  Timeout esperando lock de Outlook ({_ESPERA_MAX_SEG}s).")
                print(f"    Continuando de todas formas — puede haber solapamiento.\n")
                try:
                    fd.close()
                except Exception:
                    pass
                return
            print(f"    ⏳  Esperando... ({transcurrido}s transcurridos)")
            try:
                fd.close()
            except Exception:
                pass
            time.sleep(_INTERVALO_SEG)
        except Exception as e:
            # Error inesperado — continuar sin bloqueo
            print(f"    ⚠️  No se pudo adquirir lock de Outlook: {e}. Continuando...")
            return


def _liberar_lock_outlook():
    """
    Libera el lock de Outlook para que otro script pueda usarlo.
    Se llama automáticamente al terminar (vía atexit) aunque el script falle.
    """
    global _lock_fd
    import msvcrt
    if _lock_fd:
        try:
            msvcrt.locking(_lock_fd.fileno(), msvcrt.LK_UNLCK, 1)
            _lock_fd.close()
        except Exception:
            pass
        _lock_fd = None
    try:
        if os.path.exists(_LOCK_FILE):
            os.remove(_LOCK_FILE)
    except Exception:
        pass


# Registrar liberación automática del lock al terminar el proceso
atexit.register(_liberar_lock_outlook)

import pandas as pd
import numpy as np
import holidays
from datetime import datetime, timedelta
import win32com.client
import requests
import json

# ══════════════════════════════════════════════════════════════
#  CONFIGURACIÓN
# ══════════════════════════════════════════════════════════════

DB_HOST      = "csolbdprd.public.5f82c723813c.database.windows.net"
DB_PORT      = 3342
DB_USER      = "CON_PE_CSA_WUCEDA"
DB_PASS      = "3bo9B5iI21&_"
DB_NAME      = "CSOL_DIGIPROY"
DB_TABLE     = "dbo.N2_AUTO_PE_REGISTRO_DE_ACTIVIDADES_RIEGO"
MESES_FILTRO = 3   # usado solo para el reporte de asistencia (últimos N días)
# NOTA: la extracción a BD trae TODO el historial sin filtro de fecha

EXCEL_PATH = (
    r"C:\Users\wuceda\Camposol S.A\Control y Servicios Agrícolas - Riego"
    r"\Costos Riego\12. Mtto de riego\Actividades ejecutadas\Actividades_digiproy.xlsx"
)

DESTINATARIOS_EMAIL = [
    "wuceda@camposol.com",
    "nhorna@camposol.com",
    "mespinoza@camposol.com",
    "rvillanueva@camposol.com",
    "djimenezc@camposol.com",
]

TEAMS_WEBHOOK_URL = (
    "https://camposolsa.webhook.office.com/webhookb2/"
    "09b4d967-2000-4a39-8f2f-5d3d74e677fd@c884cc42-5b21-4072-8b7a-a63d0a6f5d79/"
    "IncomingWebhook/1f6c0bfb648e48c09341bf4bbc156eac/"
    "3925d384-62b5-48f9-a3db-4c6a934009b7/"
    "V2Aekbq1y5iRNkspNSVERFtVNVmCK9dTasnEaVFnmRmnM1"
)

DIAS_ANALISIS = 9

# Mismo nombre que consume ejecutar_sap1.py al marcar ✓ el HTML en el panel Informes.
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DIGIPROY_CORREO_HTML = "digiproy_correo.html"

# ══════════════════════════════════════════════════════════════
#  PASO 1 — CONEXIÓN Y EXTRACCIÓN
# ══════════════════════════════════════════════════════════════

def conectar_bd():
    try:
        import pymssql
        return pymssql.connect(
            server=DB_HOST, port=DB_PORT,
            user=DB_USER, password=DB_PASS,
            database=DB_NAME, timeout=60, login_timeout=20,
        )
    except ImportError:
        raise ImportError("Ejecutar: pip install pymssql")


# Ventana de días hacia atrás que se consulta en cada ejecución.
# Cubre usuarios que registran tarde. Todo lo anterior queda
# intacto en el Excel sin volver a descargarlo.
VENTANA_DIAS = 14   # 4 semanas


def _excel_tiene_historial() -> bool:
    """True si el Excel existe y tiene datos en la hoja Digiproy."""
    if not os.path.exists(EXCEL_PATH):
        return False
    try:
        df_check = pd.read_excel(EXCEL_PATH, sheet_name="Digiproy", nrows=1)
        return len(df_check) > 0
    except Exception:
        return False


def extraer_tabla_raw(conn):
    """
    Estrategia de carga por ventana deslizante + codigoHistoricoEvaluacion:

      Primera vez (Excel sin datos):
        → Descarga TODO el historial de la BD (sin filtro)

      Siguientes veces:
        → Descarga solo los últimos VENTANA_DIAS días por fechaSincronizacion
        → La fusión posterior usa codigoHistoricoEvaluacion para:
            - Reemplazar registros modificados
            - Agregar registros nuevos
        → El historial anterior a la ventana queda intacto en el Excel
          sin necesidad de volver a descargarlo

    Así se capturan usuarios tardíos (hasta 4 semanas de retraso)
    sin bajar todo el historial en cada ejecución.
    """
    if not _excel_tiene_historial():
        query = f"SELECT * FROM {DB_TABLE}"
        print(f"    Primera carga — descargando historial completo de la BD...")
    else:
        fecha_ventana = (datetime.now() - timedelta(days=VENTANA_DIAS)).strftime("%Y-%m-%d")
        query = (
            f"SELECT * FROM {DB_TABLE} "
            f"WHERE TRY_CAST(fechaSincronizacion AS DATE) >= '{fecha_ventana}'"
        )
        print(f"    Ventana de {VENTANA_DIAS} días — desde: {fecha_ventana}")

    df = pd.read_sql(query, conn)
    print(f"    Filas obtenidas de BD: {len(df):,}")
    return df


def extraer_usuarios(conn):
    """Busca la tabla de usuarios en la BD. Si no existe, lee la hoja Usuario del Excel."""
    candidatas = [
        "dbo.N2_AUTO_PE_USUARIOS_RIEGO",
        "dbo.PE_USUARIOS",
        "dbo.USUARIOS",
    ]
    for tabla in candidatas:
        try:
            df = pd.read_sql(f"SELECT * FROM {tabla}", conn)
            print(f"    Tabla usuarios: {tabla} ({len(df)} filas)")
            return df
        except Exception:
            continue

    # Fallback: leer hoja Usuario del Excel local
    print("    Tabla de usuarios no hallada en BD — leyendo hoja Usuario del Excel...")
    try:
        if os.path.exists(EXCEL_PATH):
            df_u = pd.read_excel(EXCEL_PATH, sheet_name="Usuario")
            print(f"    Hoja Usuario del Excel: {len(df_u)} filas")
            return df_u
    except Exception as e:
        print(f"    No se pudo leer hoja Usuario del Excel: {e}")
    return None

# ══════════════════════════════════════════════════════════════
#  PASO 2 — TRANSFORMACIÓN (replica Power Query completo)
# ══════════════════════════════════════════════════════════════

def _get(row, campo):
    if campo not in row.index:
        return None
    v = row[campo]
    if v is None:
        return None
    if isinstance(v, float) and np.isnan(v):
        return None
    return v

def _get_first(row, candidatos):
    for c in candidatos:
        v = _get(row, c)
        if _ok(v):
            return v
    return None

def _ok(v):
    if v is None: return False
    return str(v).strip() not in ("", "0")


# Configuración de grupos 1-6
GRUPOS_16 = {
    "1": {"tipo":"Preventiva", "act":"ActividadesPreventivas",
          "etapa":"Etapasistema", "ceco":"PEP/CECO",
          "obs_d":[], "obs_u":[]},
    "2": {"tipo":"Riego", "act":"ActividadesRiego",
          "etapa":"EtapaSistema", "ceco":"Pec-Ceco",
          "obs_d":[], "obs_u":[]},
    "3": {"tipo":"Riego", "act":"ActividadesRiego",
          "etapa":"EtapaSistema", "ceco":"Pec-Ceco",
          "obs_d":[], "obs_u":[]},
    "4": {"tipo":"Riego", "act":"ActividadesRiego",
          "etapa":"EtapaSistema", "ceco":"Pec-Ceco",
          "obs_d":["Observacion2","Observacion3","Observacion5"], "obs_u":[]},
    "5": {"tipo":"Riego", "act":"ActividadesRiego",
          "etapa":"EtapaSistema", "ceco":"Pec-Ceco",
          "obs_d":["Observaciones5"], "obs_u":[]},
    "6": {"tipo":"Riego", "act":"ActividadesRiego",
          "etapa":"EtapaSistema", "ceco":"Pec-Ceco",
          "obs_d":["Observaciones6"], "obs_u":[]},
}

COLS_BASE = [
    "Equipo", "Semana", "Fecha", "fechaRegistro", "fechaSincronizacion",
    "usuario", "apellidosNombres", "codigoHistoricoEvaluacion",
]


def _expandir_grupo16(row, num, sep, cfg):
    p    = f"{num}{sep}"
    ceco = cfg["ceco"].replace("-", sep)
    actividad = _get(row, f"{p}{cfg['act']}")
    etapa     = _get(row, f"{p}{cfg['etapa']}")
    ceco_val  = _get(row, f"{p}{ceco}")
    obs_cols  = cfg["obs_d"] if sep == "-" else cfg["obs_u"]
    obs_val   = _get_first(row, obs_cols) if obs_cols else None

    out = []
    for n in range(1, 9):
        ns   = str(n)
        dest = _get(row, f"{p}Destino{ns}")
        hora = _get_first(row, [
            f"{p}Destino{ns}{sep}Horas", f"{p}Destino{ns}{sep}Hora",
            f"{p}Destino{ns}-Horas", f"{p}Destino{ns}-Hora",
            f"{p}Destino{ns}_Horas", f"{p}Destino{ns}_Hora",
        ])
        est  = _get_first(row, [
            f"{p}Destino{ns}{sep}Estatus",
            f"{p}Destino{ns}-Estatus",
            f"{p}Destino{ns}_Estatus",
        ])
        if _ok(dest) or _ok(hora):
            out.append({
                "EtapaSistema": etapa, "PEP_CECO": ceco_val,
                "Actividad": actividad, "Destino": dest,
                "Horas": hora, "Estatus": est,
                "ObsLoteRtu": None, "TipoRotura": None,
                "Diametro": None, "Observaciones": obs_val,
            })
    return out


def _expandir_grupo78(row, num, sep, n_items):
    p   = f"{num}{sep}"
    out = []
    for n in range(1, n_items + 1):
        ns = str(n)
        if num == "7":
            act = _get(row, f"{p}ActividadesCorrectivas{ns}")
        else:
            act = _get_first(row, [f"{p}ActividadesdeMejora{ns}", f"{p}ActivicadesdeMejora{ns}"])

        etapa = _get(row, f"{p}EtapaSistema{ns}")

        if num == "7" and n == 1:
            ceco = _get_first(row, [f"7{sep}CECO1", "7-CECO1", "7_CECO1"])
        elif sep == "-":
            ceco = _get(row, f"{num}-Pec-Ceco{ns}")
        else:
            ceco = _get(row, f"{num}_Pec_Ceco{ns}")

        dest = _get(row, f"{p}Destino{ns}")
        hora = _get(row, f"{p}DestinoHora{ns}")
        est  = _get(row, f"{p}DestinoEstatus{ns}")
        obs  = _get(row, f"{num}{sep}Obs.Lote{sep}Rtu{ns}") if num == "7" else None

        if num == "7":
            trot = _get_first(row,
                [f"7{sep}TipoRotura{ns}", f"7-TipoRotura{ns}", f"7_TipoRotura{ns}"]
                if n == 1 else
                [f"7{sep}TipodeRotura{ns}", f"7-TipodeRotura{ns}", f"7_TipodeRotura{ns}"])
            diam = _get(row, f"{p}Diametro{ns}")
        else:
            trot, diam = None, None

        obs_grp = None
        if n == 1:
            obs_grp = (
                _get_first(row, ["7-Observacion", "7_Observacion", "Observacion1"])
                if num == "7" else _get(row, "Observacion8")
            )

        if _ok(dest) or _ok(hora) or _ok(act):
            out.append({
                "EtapaSistema": etapa, "PEP_CECO": ceco,
                "Actividad": act, "Destino": dest,
                "Horas": hora, "Estatus": est,
                "ObsLoteRtu": obs, "TipoRotura": trot,
                "Diametro": diam, "Observaciones": obs_grp,
            })
    return out


def transformar_datos(df_raw, df_usuarios):
    print("    Normalizando filas...")
    df_raw["Fecha"] = pd.to_datetime(df_raw["Fecha"], errors="coerce")

    filas = []
    for _, fila in df_raw.iterrows():
        base = {c: _get(fila, c) for c in COLS_BASE}
        subs = []
        for num, cfg in GRUPOS_16.items():
            for sep in ["-", "_"]:
                subs.extend(_expandir_grupo16(fila, num, sep, cfg))
        for sep in ["-", "_"]:
            subs.extend(_expandir_grupo78(fila, "7", sep, 5))
            subs.extend(_expandir_grupo78(fila, "8", sep, 3))
        for sub in subs:
            filas.append({**base, **sub})

    if not filas:
        print("    ⚠️ Sin filas normalizadas.")
        return pd.DataFrame()

    df = pd.DataFrame(filas)

    # Filtros (replica Power Query pasos 8-finales)
    df = df[df["Equipo"] == "Mantenimiento de Riego"].copy()
    df["Horas"] = pd.to_numeric(df["Horas"], errors="coerce")
    df = df[df["Horas"] > 0].copy()

    # Deduplicar
    cols_combo = [c for c in df.columns if c in [
        "Equipo","Semana","Fecha","fechaRegistro","fechaSincronizacion",
        "usuario","apellidosNombres","codigoHistoricoEvaluacion",
        "EtapaSistema","PEP_CECO","Actividad","Destino",
        "Horas","Estatus","ObsLoteRtu","TipoRotura","Diametro","Observaciones"
    ]]
    df = df.drop_duplicates(subset=cols_combo)

    # JOIN con usuarios → Supervisores + Fundo
    if df_usuarios is not None and len(df_usuarios) > 0:
        col_cod = next((c for c in df_usuarios.columns if c.upper() == "CODIGO"), None)
        col_sup = next((c for c in df_usuarios.columns if "SUPERVIS" in c.upper()), None)
        col_fnd = next((c for c in df_usuarios.columns if "FUNDO" in c.upper()), None)
        if col_cod and col_sup and col_fnd:
            du = df_usuarios[[col_cod, col_sup, col_fnd]].copy()
            du.columns = ["CODIGO", "Supervisores", "Fundo"]
            du["CODIGO"] = du["CODIGO"].astype(str)
            df["usuario"] = df["usuario"].astype(str)
            df = df.merge(du, left_on="usuario", right_on="CODIGO", how="left")
            df.drop(columns=["CODIGO"], inplace=True, errors="ignore")
    else:
        df["Supervisores"] = None
        df["Fundo"]        = None

    # JOIN con Clase Actividad → ClaseActividad + Criticidad
    df = join_clase_actividad(df)

    # JOIN con Equipo → FND (Col B de la hoja Equipo, cruzado por Destino)
    df = join_equipo(df)

    # JOIN con Calendario → SemanaCalendario + AnioCalendario
    df = join_calendario(df)

    df["Sem"] = df["Semana"]

    # ── Normalizar strings nulos para no perder "sin destino" / "sin actividad" ──
    # join_equipo hace .astype(str) sobre Destino, lo que convierte NaN→"nan"/"None".
    # Sin esta normalización, .isna() en construir_reporte() no los detecta.
    _NULL_STRS = {"none", "nan", "nat", "", "0"}
    for _col in ["Destino", "Actividad", "EtapaSistema", "PEP_CECO"]:
        if _col in df.columns:
            df[_col] = df[_col].apply(
                lambda v: None if (v is None or str(v).strip().lower() in _NULL_STRS) else v
            )

    # Reordenar columnas
    orden = [
        "Equipo","Semana","Fecha","fechaRegistro","fechaSincronizacion",
        "usuario","apellidosNombres","EtapaSistema","PEP_CECO","Actividad",
        "ClaseActividad","Criticidad","Destino","FND","Horas","Estatus","ObsLoteRtu","TipoRotura",
        "Diametro","Observaciones","codigoHistoricoEvaluacion","Supervisores","Fundo","Sem",
        "SemanaCalendario","AnioCalendario",
    ]
    df = df[[c for c in orden if c in df.columns]]

    # ── Agregar columna de conteo normalizado ────────────────
    df = calcular_conteo_actividades(df)

    print(f"    Filas normalizadas: {len(df):,}")
    return df


def join_clase_actividad(df: pd.DataFrame) -> pd.DataFrame:
    """
    Lee la hoja 'Clase Actividad' del Excel y agrega:
      - Col B → ClaseActividad
      - Col C → Criticidad
    Hace LEFT JOIN por nombre de Actividad (col A).
    """
    try:
        if not os.path.exists(EXCEL_PATH):
            df["ClaseActividad"] = None
            df["Criticidad"]     = None
            return df

        dc = pd.read_excel(EXCEL_PATH, sheet_name="Clase Actividad", header=0)

        # Col A = Actividad, Col B = Clase, Col C = Criticidad
        col_act   = dc.columns[0]
        col_clase = dc.columns[1]
        col_crit  = dc.columns[2] if len(dc.columns) >= 3 else None

        cols_leer = [col_act, col_clase]
        if col_crit:
            cols_leer.append(col_crit)

        dc = dc[cols_leer].copy()

        if col_crit:
            dc.columns = ["_ActKey", "ClaseActividad", "Criticidad"]
        else:
            dc.columns = ["_ActKey", "ClaseActividad"]
            dc["Criticidad"] = None

        dc["_ActKey"] = dc["_ActKey"].astype(str).str.strip()
        dc = dc.drop_duplicates(subset=["_ActKey"])

        df["_ActKey"] = df["Actividad"].astype(str).str.strip()
        df = df.merge(dc, on="_ActKey", how="left")
        df.drop(columns=["_ActKey"], inplace=True, errors="ignore")
        print(f"    JOIN ClaseActividad+Criticidad: {dc.shape[0]} actividades cargadas.")
    except Exception as e:
        print(f"    ⚠️ No se pudo cargar hoja 'Clase Actividad': {e}")
        df["ClaseActividad"] = None
        df["Criticidad"]     = None

    return df


def join_equipo(df: pd.DataFrame) -> pd.DataFrame:
    """
    Lee la hoja 'Equipo' del Excel y agrega la columna FND:
      - Col A → clave de cruce (se compara con Destino)
      - Col B → FND (valor que se devuelve)
    Hace LEFT JOIN por Destino (strip + upper para evitar errores de espacio/case).
    """
    try:
        if not os.path.exists(EXCEL_PATH):
            df["FND"] = None
            return df

        de = pd.read_excel(EXCEL_PATH, sheet_name="Equipo", header=0)

        if de.shape[1] < 2:
            print("    ⚠️ Hoja 'Equipo' tiene menos de 2 columnas — FND no asignado.")
            df["FND"] = None
            return df

        # Col A = clave (Destino), Col B = FND
        col_key = de.columns[0]
        col_fnd = de.columns[1]

        de = de[[col_key, col_fnd]].copy()
        de.columns = ["_DestinoKey", "FND"]
        de["_DestinoKey"] = de["_DestinoKey"].astype(str).str.strip().str.upper()
        de = de.drop_duplicates(subset=["_DestinoKey"])

        # Convertir a string para el JOIN, pero SOLO en filas con Destino válido.
        # Si usamos .astype(str) directo, los NaN se vuelven "nan"/"None" (string)
        # y luego .isna() falla → los registros sin destino desaparecen del reporte.
        df["_DestinoKey"] = df["Destino"].apply(
            lambda v: str(v).strip().upper()
            if (v is not None and not (isinstance(v, float) and np.isnan(v)) and str(v).strip() not in ("", "None", "nan", "NaN"))
            else "__SIN_DESTINO__"
        )

        # Eliminar FND anterior si ya existía (evita duplicar columna en re-ejecuciones)
        df.drop(columns=["FND"], inplace=True, errors="ignore")

        df = df.merge(de, on="_DestinoKey", how="left")
        df.drop(columns=["_DestinoKey"], inplace=True, errors="ignore")

        n_resueltos = df["FND"].notna().sum()
        print(f"    JOIN Equipo→FND: {de.shape[0]} destinos cargados — {n_resueltos}/{len(df)} filas asignadas.")

    except Exception as e:
        print(f"    ⚠️ No se pudo cargar hoja 'Equipo': {e}")
        df["FND"] = None

    return df


def join_calendario(df: pd.DataFrame) -> pd.DataFrame:
    """
    Lee la hoja 'Calendario' del Excel y rellena SemanaCalendario y AnioCalendario
    haciendo LEFT JOIN por Fecha — SOLO para filas que tengan esos campos vacios.
    Asi los registros historicos que ya los tienen correctos no se tocan,
    y los nuevos que llegan con NaN quedan correctamente asignados.
    """
    try:
        if not os.path.exists(EXCEL_PATH):
            if "SemanaCalendario" not in df.columns:
                df["SemanaCalendario"] = None
            if "AnioCalendario" not in df.columns:
                df["AnioCalendario"] = None
            return df

        cal = pd.read_excel(EXCEL_PATH, sheet_name="Calendario", header=0)

        # Detectar columna de fecha
        col_fecha = next(
            (c for c in cal.columns if "FECHA" in str(c).upper() or "DATE" in str(c).upper()),
            cal.columns[0]
        )
        # Detectar columna semana
        col_sem = next(
            (c for c in cal.columns if "SEMANA" in str(c).upper() or "WEEK" in str(c).upper()),
            None
        )
        # Detectar columna año
        col_anio = next(
            (c for c in cal.columns
             if "AÑO" in str(c).upper() or "ANO" in str(c).upper() or "YEAR" in str(c).upper()),
            None
        )

        if not col_sem or not col_anio:
            print(f"    ⚠️ No se encontraron columnas Semana/Año en el Calendario.")
            if "SemanaCalendario" not in df.columns:
                df["SemanaCalendario"] = None
            if "AnioCalendario" not in df.columns:
                df["AnioCalendario"] = None
            return df

        # Construir mapa fecha → semana/año
        cal_filtrado = cal[[col_fecha, col_sem, col_anio]].copy()
        cal_filtrado.columns = ["_FechaKey", "_SemCal", "_AnioCal"]
        cal_filtrado["_FechaKey"] = pd.to_datetime(cal_filtrado["_FechaKey"], errors="coerce").dt.date
        cal_filtrado = cal_filtrado.dropna(subset=["_FechaKey"]).drop_duplicates(subset=["_FechaKey"])
        sem_map  = cal_filtrado.set_index("_FechaKey")["_SemCal"].to_dict()
        anio_map = cal_filtrado.set_index("_FechaKey")["_AnioCal"].to_dict()

        # Asegurar que las columnas existen
        if "SemanaCalendario" not in df.columns:
            df["SemanaCalendario"] = None
        if "AnioCalendario" not in df.columns:
            df["AnioCalendario"] = None

        # Solo rellenar filas con NaN — nunca sobreescribir valores existentes
        fechas = pd.to_datetime(df["Fecha"], errors="coerce").dt.date
        mask_vacio = df["SemanaCalendario"].isna() | df["AnioCalendario"].isna()
        n_vacios = mask_vacio.sum()

        if n_vacios > 0:
            df.loc[mask_vacio, "SemanaCalendario"] = fechas[mask_vacio].map(sem_map)
            df.loc[mask_vacio, "AnioCalendario"]   = fechas[mask_vacio].map(anio_map)
            n_resueltos = df.loc[mask_vacio, "SemanaCalendario"].notna().sum()
            n_aun_vacios = mask_vacio.sum() - n_resueltos
            print(f"    JOIN Calendario: {n_vacios} filas vacias — {n_resueltos} resueltas"
                  + (f" — {n_aun_vacios} sin fecha en Calendario ⚠️" if n_aun_vacios else " ✅"))
        else:
            print(f"    JOIN Calendario: todas las filas ya tienen SemanaCalendario ✅")

        # Convertir a entero
        for col in ["SemanaCalendario", "AnioCalendario"]:
            df[col] = pd.to_numeric(df[col], errors="coerce")
            mask_ok = df[col].notna()
            df.loc[mask_ok, col] = df.loc[mask_ok, col].astype(int)

        n_ok = df["SemanaCalendario"].notna().sum()
        print(f"    Total con SemanaCalendario asignado: {n_ok}/{len(df)} filas")

    except Exception as e:
        print(f"    ⚠️ No se pudo cargar hoja 'Calendario': {e}")
        if "SemanaCalendario" not in df.columns:
            df["SemanaCalendario"] = None
        if "AnioCalendario" not in df.columns:
            df["AnioCalendario"] = None

    return df


def calcular_conteo_actividades(df: pd.DataFrame) -> pd.DataFrame:
    """
    Agrega columna 'ConteoActividad':
    - Clave de agrupación: Actividad + Destino + EtapaSistema + Mes
    - Si esa combinación aparece en N días distintos en el mes → cada fila vale 1/N
    - Suma por mes de la clave siempre = 1 (una sola ocurrencia por mes)
    - Filas con datos incompletos (sin Actividad, Destino o EtapaSistema) → 0
    """
    df = df.copy()
    df["_Mes"] = pd.to_datetime(df["Fecha"], errors="coerce").dt.to_period("M")
    df["_Fecha_dia"] = pd.to_datetime(df["Fecha"], errors="coerce").dt.date

    # Claves necesarias
    claves = ["Actividad", "Destino", "EtapaSistema", "_Mes"]
    cols_req = ["Actividad", "Destino", "EtapaSistema"]

    # Contar días únicos por combinación Actividad+Destino+EtapaSistema+Mes
    dias_unicos = (
        df.dropna(subset=cols_req)
        .groupby(claves)["_Fecha_dia"]
        .nunique()
        .reset_index()
        .rename(columns={"_Fecha_dia": "_DiasUnicos"})
    )

    df = df.merge(dias_unicos, on=claves, how="left")

    # ConteoActividad = 1 / días únicos (redondeado a 4 decimales)
    # Filas con datos incompletos o sin días = 0
    mask_ok = (
        df["Actividad"].notna() &
        df["Destino"].notna() &
        df["EtapaSistema"].notna() &
        df["_DiasUnicos"].notna() &
        (df["_DiasUnicos"] > 0)
    )
    df["ConteoActividad"] = 0.0
    df.loc[mask_ok, "ConteoActividad"] = (1 / df.loc[mask_ok, "_DiasUnicos"]).round(4)

    # Limpiar columnas temporales
    df.drop(columns=["_Mes", "_Fecha_dia", "_DiasUnicos"], inplace=True, errors="ignore")

    return df

# ══════════════════════════════════════════════════════════════
#  PASO 3 — ACTUALIZAR EXCEL
# ══════════════════════════════════════════════════════════════

def _fusionar_con_historial(df_ventana: pd.DataFrame) -> pd.DataFrame:
    """
    Fusiona los registros de la ventana (últimos VENTANA_DIAS días)
    con el historial completo guardado en el Excel.

    Usa codigoHistoricoEvaluacion como clave de identidad:
      - Registro en ventana YA existe en historial → reemplazar (modificado)
      - Registro en ventana NO existe en historial → agregar (nuevo)
      - Registros fuera de la ventana → se quedan intactos en el historial

    Primera carga: df_ventana ya contiene todo → simplemente guarda.
    """
    ID_COL = "codigoHistoricoEvaluacion"

    # Primera carga: no hay historial previo
    if not _excel_tiene_historial():
        print(f"    Primera carga: {len(df_ventana):,} filas guardadas.")
        return df_ventana

    # Cargar historial existente
    try:
        df_hist = pd.read_excel(EXCEL_PATH, sheet_name="Digiproy")
        print(f"    Historial en Excel    : {len(df_hist):,} filas")
    except Exception as e:
        print(f"    No se pudo leer historial ({e}) — usando solo ventana.")
        return df_ventana

    # Sin registros en la ventana → devolver historial sin cambios
    if df_ventana.empty:
        print(f"    Sin registros nuevos en la ventana de {VENTANA_DIAS} días.")
        return df_hist

    # Sin columna ID → fallback: reemplazar todo (seguro pero lento)
    if ID_COL not in df_hist.columns or ID_COL not in df_ventana.columns:
        print(f"    ⚠ Sin columna '{ID_COL}' — reemplazando historial completo.")
        return df_ventana

    # Normalizar IDs
    df_hist["_id"]    = df_hist[ID_COL].astype(str).str.strip()
    df_ventana["_id"] = df_ventana[ID_COL].astype(str).str.strip()

    ids_ventana = set(df_ventana["_id"].unique())

    # Separar historial: filas fuera de la ventana (intocables) vs dentro
    df_fuera_ventana = df_hist[~df_hist["_id"].isin(ids_ventana)].copy()
    df_en_historial  = df_hist[ df_hist["_id"].isin(ids_ventana)].copy()

    n_modificados = len(df_en_historial)   # estaban y fueron reemplazados
    n_nuevos      = len(df_ventana) - n_modificados  # no estaban

    print(f"    Registros modificados (reemplazados) : {n_modificados:,}")
    print(f"    Registros nuevos (agregados)         : {max(0, n_nuevos):,}")
    print(f"    Registros fuera de ventana (intactos): {len(df_fuera_ventana):,}")

    # Combinar: historial intocable + ventana actualizada
    df_total = pd.concat([df_fuera_ventana, df_ventana], ignore_index=True)
    df_total.drop(columns=["_id"], inplace=True, errors="ignore")

    # Ordenar por Fecha para mantener cronología natural
    if "Fecha" in df_total.columns:
        df_total["Fecha"] = pd.to_datetime(df_total["Fecha"], errors="coerce")
        df_total = df_total.sort_values("Fecha", na_position="last").reset_index(drop=True)

    print(f"    Total historial tras fusión          : {len(df_total):,} filas")
    return df_total


def actualizar_excel(df_nuevos, df_usuarios):
    """
    Fusiona los registros nuevos/modificados con el historial existente
    y guarda el resultado completo en la hoja Digiproy.
    """
    from openpyxl import load_workbook
    from openpyxl.styles import Font, PatternFill, Alignment

    # Fusionar con historial existente
    df = _fusionar_con_historial(df_nuevos)

    # Re-aplicar Calendario sobre el historial completo fusionado.
    # Los registros historicos con SemanaCalendario=NaN quedan corregidos
    # aqui antes de guardarse. Solo se tocan filas con NaN.
    print("    Verificando SemanaCalendario en historial completo...")
    df = join_calendario(df)


    if not os.path.exists(EXCEL_PATH):
        raise FileNotFoundError(f"Excel no encontrado:\n{EXCEL_PATH}")

    wb = load_workbook(EXCEL_PATH)

    # Reemplazar hoja Digiproy con el historial completo fusionado
    if "Digiproy" in wb.sheetnames:
        del wb["Digiproy"]
    ws = wb.create_sheet("Digiproy", 0)

    hdr_fill = PatternFill("solid", fgColor="1A5276")
    hdr_font = Font(bold=True, color="FFFFFF", name="Calibri", size=11)

    for ci, col in enumerate(df.columns, 1):
        c = ws.cell(row=1, column=ci, value=col)
        c.fill, c.font = hdr_fill, hdr_font
        c.alignment = Alignment(horizontal="center")

    for ri, row_data in enumerate(df.itertuples(index=False), 2):
        for ci, val in enumerate(row_data, 1):
            cell = ws.cell(row=ri, column=ci)
            if isinstance(val, pd.Timestamp):
                cell.value = val.to_pydatetime()
            elif isinstance(val, float) and np.isnan(val):
                cell.value = None
            else:
                cell.value = val

    anchos = {"apellidosNombres":30,"Actividad":35,"Destino":20,
              "Observaciones":30,"codigoHistoricoEvaluacion":35,
              "ConteoActividad":16,"ClaseActividad":22,
              "Criticidad":14,"SemanaCalendario":14,"AnioCalendario":12}

    col_colores = {
        "ConteoActividad":  "2E7D32",
        "ClaseActividad":   "1565C0",
        "Criticidad":       "6A1B9A",
        "FND":              "00695C",
        "SemanaCalendario": "E65100",
        "AnioCalendario":   "E65100",
    }

    col_conteo_idx = None
    for ci, col in enumerate(df.columns, 1):
        ws.column_dimensions[ws.cell(row=1,column=ci).column_letter].width = anchos.get(col, 15)
        if col in col_colores:
            ws.cell(row=1, column=ci).fill = PatternFill("solid", fgColor=col_colores[col])
        if col == "ConteoActividad":
            col_conteo_idx = ci

    if col_conteo_idx:
        for ri in range(2, len(df) + 2):
            ws.cell(row=ri, column=col_conteo_idx).number_format = "0.0000"

    # Actualizar hoja Usuario si viene de BD
    if df_usuarios is not None and len(df_usuarios) > 0:
        if "Usuario" in wb.sheetnames:
            del wb["Usuario"]
        ws_u = wb.create_sheet("Usuario")
        for ci, col in enumerate(df_usuarios.columns, 1):
            c = ws_u.cell(row=1, column=ci, value=col)
            c.fill, c.font = hdr_fill, hdr_font
        for ri, rd in enumerate(df_usuarios.itertuples(index=False), 2):
            for ci, val in enumerate(rd, 1):
                ws_u.cell(row=ri, column=ci, value=val)

    wb.save(EXCEL_PATH)
    print(f"    Excel guardado: {len(df):,} filas totales en hoja Digiproy.")

# ══════════════════════════════════════════════════════════════
#  PASO 4 — REPORTE (últimos 7 días)
# ══════════════════════════════════════════════════════════════

# Frusol 1 y Frusol 2 comparten turno SOLO en días de descanso:
# sábados, domingos Y feriados peruanos (aunque caigan en lun–vie).
# En esos días basta con que UNO de los dos registre para que ambos sean válidos.
GRUPOS_FUNDO_FINDE = [
    {"FRUSOL 1", "FRUSOL 2"},
]

def _es_descanso(dia) -> bool:
    """True si el día es sábado, domingo o feriado oficial del Perú."""
    import holidays as hol
    if dia.weekday() in (5, 6):   # sábado=5, domingo=6
        return True
    pe = hol.Peru(years=dia.year)
    return dia in pe


def _grupo_fundo(fundo: str):
    """Retorna el set del grupo si el fundo pertenece a uno, o None."""
    if not fundo or fundo == "—":
        return None
    fu = fundo.strip().upper()
    for grp in GRUPOS_FUNDO_FINDE:
        if fu in grp:
            return grp
    return None


def _dias_lab(ini, fin):
    total, d = 0, ini
    while d <= fin:
        if d.weekday() != 6: total += 1
        d += timedelta(days=1)
    return total


def construir_reporte(df):
    import holidays as hol

    df["Fecha"] = pd.to_datetime(df["Fecha"], errors="coerce")
    hoy        = datetime.now().date()
    es_domingo = hoy.weekday() == 6
    inicio     = hoy - timedelta(days=DIAS_ANALISIS - 1)

    # Días a mostrar: todos los 9 días incluyendo domingos
    dias_semana = [inicio + timedelta(days=i) for i in range(DIAS_ANALISIS)]

    # Pre-calcular si cada día es descanso (sáb/dom/feriado)
    feriados_pe = hol.Peru(years={d.year for d in dias_semana})
    es_descanso_dia = {d: (_es_descanso(d) or d in feriados_pe) for d in dias_semana}

    df7 = df[(df["Fecha"].dt.date >= inicio) & (df["Fecha"].dt.date <= hoy)].copy()

    # ── Normalización defensiva: cualquier string nulo → NaN real ──────────
    # Protege contra datos leídos del Excel donde NaN se guardó como "nan"/"None".
    _NULL_STRS = {"none", "nan", "nat", "", "0"}
    for _col in ["Destino", "Actividad"]:
        if _col in df7.columns:
            df7[_col] = df7[_col].apply(
                lambda v: None if (v is None or str(v).strip().lower() in _NULL_STRS) else v
            )

    # ── Base histórica: TODOS los colaboradores conocidos (para % correcto) ──
    base_hist = (df[["Supervisores","apellidosNombres","Fundo"]]
                 .drop_duplicates().dropna(subset=["apellidosNombres"]).reset_index(drop=True))

    # ── Base para la tabla pivot: agrupar por Supervisor + Fundo (suma horas) ──
    base_pivot = (df7[["Supervisores","Fundo"]]
                  .drop_duplicates().dropna(subset=["Fundo"]).reset_index(drop=True))

    # ── Pivot: horas por (Supervisores+Fundo) x dia ──────────
    df7["_FundoKey"] = df7["Supervisores"].fillna("—") + "|||" + df7["Fundo"].fillna("—")
    horas_dia = (df7.groupby(["_FundoKey", df7["Fecha"].dt.date])["Horas"]
                 .sum().reset_index())
    horas_dia.columns = ["_FundoKey", "dia", "Horas"]
    pivot_horas = (horas_dia.pivot(index="_FundoKey", columns="dia", values="Horas")
                   if len(horas_dia) > 0 else pd.DataFrame())

    # ── Sin destino: conteo y detalle ────────────────────────
    df_sin_dest = df7[df7["Destino"].isna()].copy()
    sin_dest = (df_sin_dest.groupby("apellidosNombres").size()
                .reset_index(name="Sin_Destino"))
    sin_destino_detalle = (
        df_sin_dest[["apellidosNombres","Supervisores","Fundo","Fecha","Actividad","Horas","Estatus"]]
        .sort_values(["Supervisores","apellidosNombres","Fecha"])
        .reset_index(drop=True)
    ) if len(df_sin_dest) > 0 else pd.DataFrame()

    # ── Sin actividad: registros con Destino pero Actividad vacía ──
    mask_sin_act = (df7["Actividad"].isna() | (df7["Actividad"].astype(str).str.strip() == ""))
    df_sin_act = df7[mask_sin_act].copy()
    sin_actividad_detalle = (
        df_sin_act[["apellidosNombres","Supervisores","Fundo","Fecha","Destino","Horas","Estatus"]]
        .sort_values(["Supervisores","apellidosNombres","Fecha"])
        .reset_index(drop=True)
    ) if len(df_sin_act) > 0 else pd.DataFrame()

    # ── Quiénes registraron por día (para lógica de rojo por celda) ──
    con_reg_por_dia = {}
    fundos_con_reg_por_dia = {}
    for dia in dias_semana:
        df_dia = df7[df7["Fecha"].dt.date == dia]
        con_reg_por_dia[dia] = set(df_dia["apellidosNombres"].dropna().unique())
        fundos_con_reg_por_dia[dia] = set(
            df_dia["Fundo"].dropna().str.strip().str.upper().unique()
        )

    con_reg_semana = set(df7["apellidosNombres"].dropna().unique())

    # ── Construir filas de la tabla pivot (agrupado por Supervisor+Fundo) ──
    filas_pivot = []
    dias_laborales = [d for d in dias_semana if d.weekday() < 5 and d not in feriados_pe]

    for _, row in base_pivot.iterrows():
        sup       = row["Supervisores"] if pd.notna(row["Supervisores"]) else "—"
        fundo     = row["Fundo"]
        fundo_str = str(fundo).strip() if pd.notna(fundo) else "—"
        fundo_key = sup + "|||" + fundo_str
        grp       = _grupo_fundo(fundo_str)

        # Horas y rojo POR DÍA (usando clave Supervisor+Fundo)
        horas_por_dia = {}
        rojo_por_dia  = {}

        for dia in dias_semana:
            # Valor de horas sumado para este fundo ese día
            val = None
            if len(pivot_horas) > 0 and fundo_key in pivot_horas.index and dia in pivot_horas.columns:
                v = pivot_horas.loc[fundo_key, dia]
                val = round(float(v), 1) if pd.notna(v) and v > 0 else None
            horas_por_dia[dia] = val

            # ¿Marcar rojo este día?
            if val is not None:
                # Tiene horas → nunca rojo
                rojo_por_dia[dia] = False
                continue

            # Hoy nunca se marca rojo (pueden estar en curso)
            if dia == hoy:
                rojo_por_dia[dia] = False
                continue

            es_descanso = es_descanso_dia.get(dia, False)  # sáb, dom o feriado PE

            if es_descanso:
                if grp:
                    # Frusol 1/2 en descanso (sáb/dom/feriado):
                    # rojo solo si NINGUNO del par registró
                    par_registro = bool(grp & fundos_con_reg_por_dia[dia])
                    rojo_por_dia[dia] = not par_registro
                else:
                    # Resto de fundos en día de descanso → NO se marca rojo
                    rojo_por_dia[dia] = False
            else:
                # Día laborable normal → rojo si no hay horas
                rojo_por_dia[dia] = True

        # ¿Rojo global para la semana?
        # Se usa dias_semana completo porque rojo_por_dia ya aplica
        # las reglas correctas por día (incluyendo feriados para Frusol).
        marcar_rojo_semana = any(rojo_por_dia.get(d, False) for d in dias_semana)

        filas_pivot.append({
            "Supervisores":  sup,
            "Fundo":         fundo_str,
            "horas_por_dia": horas_por_dia,
            "rojo_por_dia":  rojo_por_dia,
            "marcar_rojo":   marcar_rojo_semana,
        })

    filas_pivot.sort(key=lambda x: (x["Supervisores"], x["Fundo"]))

    # ── Totales por día ───────────────────────────────────────
    totales_dia = {}
    for dia in dias_semana:
        total = df7[df7["Fecha"].dt.date == dia]["Horas"].sum()
        totales_dia[dia] = round(total, 1) if total > 0 else None

    total_rojos = sum(1 for f in filas_pivot if f["marcar_rojo"])

    return {
        "hoy": hoy, "inicio": inicio, "es_domingo": es_domingo,
        "dias_semana": dias_semana,
        "es_descanso_dia": es_descanso_dia,
        "dias_laborables": _dias_lab(inicio, hoy),
        "filas_pivot": filas_pivot,
        "totales_dia": totales_dia,
        "total_base": len(base_hist),          # histórico completo → % correcto
        "total_activos": len(con_reg_semana),   # solo activos en 7 días
        "total_sin_reg": total_rojos if not es_domingo else 0,
        "total_registros_7d": len(df7),
        "sin_destino_detalle": sin_destino_detalle,
        "sin_actividad_detalle": sin_actividad_detalle,
        "fundos_con_reg_por_dia": fundos_con_reg_por_dia,  # {dia: set(fundos que registraron)}
    }

# ══════════════════════════════════════════════════════════════
#  PASO 5 — FORMATOS DE MENSAJE
# ══════════════════════════════════════════════════════════════

DIAS_ES = ["Lunes","Martes","Miércoles","Jueves","Viernes","Sábado","Domingo"]


def formato_html_outlook(r, bd_ok):
    hoy_str    = r["hoy"].strftime("%d/%m/%Y")
    ini_str    = r["inicio"].strftime("%d/%m/%Y")
    pct        = round(r["total_activos"] / r["total_base"] * 100, 1) if r["total_base"] else 0
    dia_nombre = DIAS_ES[r["hoy"].weekday()]
    bd_badge   = "Datos actualizados desde BD" if bd_ok else "Datos del Excel existente"
    dias       = r["dias_semana"]

    def sec_head_badge(h2_text, count, warn=False, ok_zero=False):
        """Cabecera 100% inline — compatible Outlook/Word."""
        if warn:
            hdr_bg   = "#ffebee"
            h2_color = "#b71c1c"
            border_b = "#e57373"
            cnt_bg   = "#c62828"
        elif ok_zero:
            hdr_bg   = "#e8f5e9"
            h2_color = "#1b5e20"
            border_b = "#a5d6a7"
            cnt_bg   = "#2e7d32"
        else:
            hdr_bg   = "#e8f2e9"
            h2_color = "#2d4a2f"
            border_b = "#b8d0ba"
            cnt_bg   = "#3d6b41"
        cnt_html = (
            f'<table role="presentation" cellpadding="0" cellspacing="0" border="0" '
            f'style="border-collapse:collapse;display:inline-table;mso-table-lspace:0pt;mso-table-rspace:0pt">'
            f'<tr><td bgcolor="{cnt_bg}" align="center" valign="middle" '
            f'style="background:{cnt_bg};color:#ffffff;font-size:9px;line-height:1;font-weight:700;'
            'padding:2px 6px;border-radius:3px;text-align:center;white-space:nowrap;'
            f"mso-line-height-rule:exactly;font-family:'Segoe UI',Arial,sans-serif\">{count}</td></tr></table>"
        )
        return (
            f'<!--[if mso]><table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"><tr>'
            f'<td bgcolor="{hdr_bg}"><![endif]-->'
            f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" '
            f'bgcolor="{hdr_bg}" '
            f'style="border-collapse:collapse;background:{hdr_bg};border-bottom:2px solid {border_b}">'
            f'<tr>'
            f'<td valign="middle" style="padding:8px 12px;background:{hdr_bg}">'
            f'<h2 style="font-size:12px;font-weight:700;color:{h2_color};text-transform:uppercase;'
            'letter-spacing:.5px;margin:0;line-height:1.3;'
            f"font-family:'Segoe UI',Roboto,Arial,sans-serif\">{h2_text}</h2></td>"
            f'<td valign="middle" align="right" style="padding:8px 12px;background:{hdr_bg};width:1%;white-space:nowrap">'
            f'{cnt_html}</td>'
            f'</tr></table>'
            f'<!--[if mso]></td></tr></table><![endif]-->'
        )
    # Sin @import: Outlook y muchos clientes bloquean fuentes externas; stack del sistema.
    CSS = """<style>
*{box-sizing:border-box}
body{margin:0;padding:0;-webkit-text-size-adjust:100%;
  font-family:'Segoe UI',Roboto,'Helvetica Neue',Arial,sans-serif;
  background:#dfe6e0;color:#1a2e1c;font-size:14px;line-height:1.55}
.email-outer{width:100%;background:#dfe6e0;padding:20px 12px}
.email-card{max-width:940px;margin:0 auto;background:#f4f7f4;border-radius:14px;
  overflow:hidden;box-shadow:0 4px 24px rgba(26,46,28,.12),0 1px 3px rgba(0,0,0,.08);
  border:1px solid #c5d4c7}

/* HEADER */
.hdr{background:linear-gradient(145deg,#2d4a2f 0%,#1e3320 100%);padding:22px 26px 20px;
  position:relative}
.hdr::after{content:'';position:absolute;bottom:0;left:0;right:0;height:4px;
  background:linear-gradient(90deg,#5d8a62,#3d5c40,#5d8a62);opacity:.85}
.hdr-inner{display:table;width:100%}
.hdr-l,.hdr-r{display:table-cell;vertical-align:middle}
.hdr-r{text-align:right;white-space:nowrap;padding-left:12px}
.hdr h1{color:#fff;font-size:19px;font-weight:700;letter-spacing:-.3px;line-height:1.25;margin:0}
.hdr .sub{color:#b8d4ba;font-size:12px;margin-top:6px}
.hdr-r .day{color:#fff;font-size:16px;font-weight:600}
.hdr-r .period{color:#a8c5aa;font-size:11px;margin-top:4px}
.hdr-sub{background:rgba(45,74,47,.92);padding:10px 26px;margin:0;
  display:flex;align-items:center;gap:14px;flex-wrap:wrap;border-top:1px solid rgba(255,255,255,.08)}
.badge{display:inline-flex;align-items:center;gap:4px;padding:2px 7px;border-radius:6px;
  font-size:9px;font-weight:600}
.badge-ok{background:#c8e6c9;color:#1b5e20}
.badge-off{background:#fff9c4;color:#f57f17}
.badge-dot{width:6px;height:6px;border-radius:50%;display:inline-block;flex-shrink:0}
.badge-ok .badge-dot{background:#2e7d32}
.badge-off .badge-dot{background:#f57f17}

/* SECTION tarjetas */
.sec{margin:0 0 18px;background:#fff;border-radius:12px;overflow:hidden;
  box-shadow:0 2px 12px rgba(26,46,28,.07);border:1px solid #dce8de}
.sec-head{background:linear-gradient(180deg,#f3faf3 0%,#e8f2e9 100%);
  padding:8px 12px;border-bottom:1px solid #b8d0ba}
.sec-head table{width:100%;border-collapse:collapse}
.sec-head h2{font-size:12px;font-weight:700;color:#2d4a2f;text-transform:uppercase;
  letter-spacing:.5px;margin:0;line-height:1.3}
.sec-head .cnt{font-size:9px;line-height:1;font-weight:700;border-radius:3px;white-space:nowrap;
  text-align:center;vertical-align:middle;background:#3d6b41;color:#fff}
.sec-head .cnt-warn{background:#c62828;color:#fff}
.sec-head .cnt-ok{background:#2e7d32;color:#fff}

/* Contenedor pivot: no estira celdas en pantallas anchas; scroll suave en móvil */
.tbl-wrap{margin:0;overflow-x:auto;-webkit-overflow-scrolling:touch;
  border-radius:0 0 12px 12px;background:#fafdfb}
.tbl-wrap-inner{min-width:0;display:inline-block;vertical-align:top;width:100%;max-width:100%}
.tbl{width:100%;max-width:100%;border-collapse:separate;border-spacing:0;
  font-size:12px;table-layout:fixed}
.tbl thead th{background:#2d4a2f;color:#fff;padding:11px 8px;font-weight:600;
  font-size:11px;text-align:center;border-right:1px solid rgba(255,255,255,.1);
  line-height:1.35}
.tbl thead th.th-name{text-align:left;width:30%;max-width:200px;padding:11px 14px}
.tbl thead th.th-day{width:56px;min-width:52px;padding:11px 5px}
.tbl thead th.th-feriado{background:#1a3320}
.tbl tr.tr-sup{background:#3f6142}
.tbl tr.tr-sup td{color:#fff;font-weight:600;padding:9px 16px;font-size:11.5px;
  border-bottom:1px solid rgba(255,255,255,.12)}
.tbl tr.tr-col td,.tbl tr.tr-rojo td{padding:9px 8px;border-bottom:1px solid #eaeef0}
.tbl tr.tr-col:nth-child(even) td{background:#fafcfb}
.tbl tr.tr-rojo:nth-child(even) td{background:#fff8f8}
.tbl tr.tr-col:hover td{background:#eef6ef !important}
.tbl tr.tr-rojo:hover td{background:#ffeaea !important}
.td-name{padding:9px 12px 9px 16px !important;text-align:left;word-break:break-word;
  font-weight:500;color:#263238}
.td-ok{background:#e8f5e9 !important;color:#1b5e20;font-weight:700;text-align:center;
  font-family:Consolas,'Segoe UI Mono',monospace;font-size:12px}
.td-rojo{background:#ffcdd2 !important}
.td-desc{background:#f5f6f5 !important;color:#9aaa9c;text-align:center;font-size:11px}
.tbl tfoot td{background:linear-gradient(180deg,#2d4a2f,#243d27);color:#fff;font-weight:700;
  padding:11px 8px;text-align:center;font-family:Consolas,'Segoe UI Mono',monospace;font-size:12px;
  border-top:2px solid #5d8a62}
.tbl tfoot td.td-lbl{text-align:left;padding:11px 16px;letter-spacing:.4px;
  font-family:'Segoe UI',Roboto,Arial,sans-serif;font-weight:700}
.note{padding:12px 18px;font-size:11px;color:#4a6350;background:#f4faf4;
  border-top:1px solid #dce8de;line-height:1.5}

/* Tablas detalle — ancho contenido, legibles */
.dtbl-wrap{overflow-x:auto;-webkit-overflow-scrolling:touch;padding:0 0 4px;
  border-radius:0 0 12px 12px;background:#fff}
.dtbl{border-collapse:separate;border-spacing:0;font-size:12px;
  width:100%;max-width:100%;min-width:520px}
.dtbl thead th{background:#5d4037;color:#fff;padding:11px 14px;font-size:11px;
  font-weight:600;text-align:left;border-bottom:2px solid #3e2723;white-space:nowrap}
.dtbl thead th:first-child{border-radius:0}
.dtbl tbody td{padding:10px 14px;border-bottom:1px solid #efebe9;vertical-align:middle;
  color:#333}
.dtbl tbody tr:nth-child(even) td{background:#faf8f7}
.dtbl tbody tr:hover td{background:#ffebee !important}
.dtbl-act thead th{background:#455a64;border-bottom-color:#263238}
.dtbl-act tbody td{border-bottom-color:#eceff1}
.dtbl-act tbody tr:nth-child(even) td{background:#f7fafc}
.dtbl-act tbody tr:hover td{background:#eceff1 !important}
.pill{border-radius:4px;padding:1px 6px;font-size:9px;font-weight:700;display:inline-block;line-height:1.2}
.pill-p{background:#fff3e0;color:#e65100}
.pill-f{background:#e8f5e9;color:#2e7d32}
.empty-box{padding:28px 20px;text-align:center;color:#78909c;font-size:13px;
  background:linear-gradient(180deg,#fafafa,#f5f5f5);font-style:italic;border-top:1px solid #eee}

.sec-head-warn{background:linear-gradient(180deg,#ffebee 0%,#ffcdd2 35%);border-bottom-color:#e57373}
.sec-head-warn h2{color:#b71c1c}

.footer{text-align:center;font-size:11px;color:#546e54;margin:20px 8px 8px;
  padding-top:14px;border-top:1px solid #c5d4c7;line-height:1.5}
.dom-alert{background:#fffde7;border:1px solid #e6ee9c;border-left:5px solid #c0ca33;
  padding:12px 16px;border-radius:10px;font-size:13px;margin:0 0 16px;color:#33691e;
  box-shadow:0 1px 4px rgba(0,0,0,.06)}
</style>"""

    # ── Encabezados días ──────────────────────────────────────
    th_dias = ""
    for dia in dias:
        es_desc = r["es_descanso_dia"].get(dia, False)
        cls = "th-feriado" if es_desc else ""
        mark = " ★" if (es_desc and dia.weekday() not in (5,6)) else ""
        th_dias += f'<th class="th-day {cls}">{DIAS_ES[dia.weekday()][:3]}{mark}<br><span style="font-weight:400;opacity:.75;font-size:9px">{dia.strftime("%d/%m")}</span></th>'

    # ── Filas pivot ───────────────────────────────────────────
    filas_html = ""
    sup_actual = None
    n_cols = 1 + len(dias)

    for f in r["filas_pivot"]:
        if f["Supervisores"] != sup_actual:
            sup_actual = f["Supervisores"]
            filas_html += f'<tr class="tr-sup"><td colspan="{n_cols}">▸ {sup_actual}</td></tr>'

        tiene_rojo = any(f["rojo_por_dia"].get(d, False) for d in dias)
        icono  = "●" if tiene_rojo else "○"
        ic_col = "color:#c62828" if tiene_rojo else "color:#4e7451"
        tr_cls = "tr-rojo" if tiene_rojo else "tr-col"

        celdas = ""
        for dia in dias:
            horas   = f["horas_por_dia"].get(dia)
            es_rojo = f["rojo_por_dia"].get(dia, False)
            es_desc = r["es_descanso_dia"].get(dia, False)
            if horas is not None:
                celdas += f'<td class="td-ok">{horas}</td>'
            elif es_rojo:
                celdas += '<td class="td-rojo"></td>'
            else:
                celdas += f'<td class="td-desc">{"·" if es_desc else ""}</td>'

        filas_html += f'<tr class="{tr_cls}"><td class="td-name"><span style="{ic_col};margin-right:6px">{icono}</span>{f["Fundo"]}</td>{celdas}</tr>'

    # Totales
    tot_cells = ""
    for dia in dias:
        t = r["totales_dia"].get(dia)
        tot_cells += f'<td>{t if t else "—"}</td>'

    colgroup_pivot = '<colgroup><col class="col-fundo" style="width:32%">'
    for _ in dias:
        colgroup_pivot += '<col class="col-day" style="width:7.5%">'
    colgroup_pivot += "</colgroup>"

    tabla_pivot = f"""<!--[if mso]><table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"><tr><td><![endif]-->
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="border-collapse:collapse;margin:0 0 18px;border:1px solid #c5d4c7;font-family:'Segoe UI',Arial,sans-serif"><tr><td style="padding:0">
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"
    style="border-collapse:collapse;background:#2d4a2f;border-bottom:2px solid #5d8a62">
    <tr>
      <td style="padding:10px 14px;color:#fff;font-size:12px;font-weight:700;
                 text-transform:uppercase;letter-spacing:.5px;
                 font-family:'Segoe UI',Arial,sans-serif;line-height:1.3">
        📊 HORAS REGISTRADAS POR FUNDO — ÚLTIMOS 9 DÍAS
      </td>
    </tr>
  </table>
  <div class="tbl-wrap">
    <div class="tbl-wrap-inner">
  <table class="tbl" role="presentation">
    {colgroup_pivot}
    <thead><tr>
      <th class="th-name">Fundo</th>{th_dias}
    </tr></thead>
    <tbody>{filas_html}</tbody>
    <tfoot><tr>
      <td class="td-lbl">▸ TOTAL HORAS</td>{tot_cells}
    </tr></tfoot>
  </table>
    </div>
  </div>
  </td></tr>
  <tr><td bgcolor="#f4faf4" style="background:#f4faf4;padding:10px 18px;font-size:11px;color:#4a6350;border-top:1px solid #dce8de;line-height:1.5;font-family:'Segoe UI',Arial,sans-serif">
    ★ Feriado nacional Perú &nbsp;·&nbsp;
    <span style="color:#c62828">●</span> Sin registro &nbsp;·&nbsp;
    <span style="color:#4e7451">○</span> Registró &nbsp;·&nbsp;
    Frusol 1/2 comparten turno solo en sábados y feriados &mdash; lunes a viernes ambos deben registrar.
  </td></tr>
</table>
<!--[if mso]></td></tr></table><![endif]-->"""

    # ── Tabla sin destino ─────────────────────────────────────
    sd_det = r.get("sin_destino_detalle", pd.DataFrame())
    cnt_sd = len(sd_det)
    if cnt_sd > 0:
        rows_sd = ""
        for _, row in sd_det.iterrows():
            tag = '<span style="border-radius:3px;padding:2px 6px;font-size:9px;font-weight:700;display:inline-block;line-height:1.3;background:#fff3e0;color:#e65100">Parcial</span>' if row.get("Estatus") == "Parcial" \
                  else '<span style="border-radius:3px;padding:2px 6px;font-size:9px;font-weight:700;display:inline-block;line-height:1.3;background:#e8f5e9;color:#2e7d32">Final</span>'
            act_val = str(row.get("Actividad","")) if pd.notna(row.get("Actividad","")) else '<span style="color:#bbb;font-style:italic">—</span>'
            rows_sd += f"""<tr>
  <td style="padding:9px 12px;border-bottom:1px solid #efebe9;vertical-align:middle;color:#333;font-size:12px;font-family:'Segoe UI',Arial,sans-serif"><strong>{row['apellidosNombres']}</strong></td>
  <td style="color:#555">{row.get('Supervisores','—')}</td>
  <td style="color:#555">{row.get('Fundo','—')}</td>
  <td>{act_val}</td>
  <td style="text-align:center;color:#666;font-family:'JetBrains Mono',monospace">{row['Fecha'].strftime('%d/%m/%Y') if pd.notna(row['Fecha']) else '—'}</td>
  <td style="text-align:center;font-family:'JetBrains Mono',monospace">{round(float(row['Horas']),1) if pd.notna(row.get('Horas')) else '—'} h</td>
  <td style="text-align:center">{tag}</td>
</tr>"""
        TH_SD = ("background:#5d4037;color:#ffffff;padding:9px 12px;font-size:11px;font-weight:600;"
                  "text-align:left;border-bottom:2px solid #3e2723;white-space:nowrap;"
                  "font-family:'Segoe UI',Arial,sans-serif")
        TH_SD_C = TH_SD + ";text-align:center"
        tabla_sd = (
            '<!--[if mso]><table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"><tr><td><![endif]-->'
            + f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" '
            f'style="border-collapse:collapse;margin:0 0 18px;border:1px solid #dce8de;font-family:\'Segoe UI\',Arial,sans-serif">'
            f'<tr><td colspan="7" style="padding:0">{sec_head_badge("⚠ Actividades sin destino asignado", cnt_sd, warn=True)}</td></tr>'
            f'<tr>'
            f'<td style="{TH_SD}">Colaborador</td>'
            f'<td style="{TH_SD}">Supervisor</td>'
            f'<td style="{TH_SD}">Fundo</td>'
            f'<td style="{TH_SD}">Actividad</td>'
            f'<td style="{TH_SD_C}">Fecha</td>'
            f'<td style="{TH_SD_C}">Horas</td>'
            f'<td style="{TH_SD_C}">Estado</td>'
            f'</tr>'
            f'{rows_sd}'
            f'</table>'
            '<!--[if mso]></td></tr></table><![endif]-->'
        )
    else:
        tabla_sd = (
            '<!--[if mso]><table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"><tr><td><![endif]-->'
            + f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" '
            f'style="border-collapse:collapse;margin:0 0 18px;border:1px solid #dce8de;font-family:\'Segoe UI\',Arial,sans-serif">'
            f'<tr><td style="padding:0">{sec_head_badge("✓ Actividades sin destino", 0, warn=False, ok_zero=True)}</td></tr>'
            f'<tr><td bgcolor="#fafafa" style="background:#fafafa;padding:24px 20px;text-align:center;'
            f'color:#78909c;font-size:13px;font-style:italic;border-top:1px solid #eeeeee;'
            f'font-family:\'Segoe UI\',Arial,sans-serif">'
            f'No hay actividades sin destino en los últimos 9 días.</td></tr>'
            f'</table>'
            '<!--[if mso]></td></tr></table><![endif]-->'
        )

    # ── Tabla sin actividad ───────────────────────────────────
    sa_det = r.get("sin_actividad_detalle", pd.DataFrame())
    cnt_sa = len(sa_det)
    if cnt_sa > 0:
        rows_sa = ""
        for _, row in sa_det.iterrows():
            tag = '<span style="border-radius:3px;padding:2px 6px;font-size:9px;font-weight:700;display:inline-block;line-height:1.3;background:#fff3e0;color:#e65100">Parcial</span>' if row.get("Estatus") == "Parcial" \
                  else '<span style="border-radius:3px;padding:2px 6px;font-size:9px;font-weight:700;display:inline-block;line-height:1.3;background:#e8f5e9;color:#2e7d32">Final</span>'
            dest_val = str(row.get("Destino","")) if pd.notna(row.get("Destino")) else '<span style="color:#bbb;font-style:italic">Sin destino</span>'
            rows_sa += f"""<tr>
  <td style="padding:9px 12px;border-bottom:1px solid #efebe9;vertical-align:middle;color:#333;font-size:12px;font-weight:700"><strong>{row['apellidosNombres']}</strong></td>
  <td style="padding:9px 12px;border-bottom:1px solid #efebe9;vertical-align:middle;color:#333;font-size:12px;color:#555">{row.get('Supervisores','—')}</td>
  <td style="padding:9px 12px;border-bottom:1px solid #efebe9;vertical-align:middle;color:#333;font-size:12px;color:#555">{row.get('Fundo','—')}</td>
  <td style="padding:9px 12px;border-bottom:1px solid #efebe9;vertical-align:middle;color:#333;font-size:12px;font-weight:500">{dest_val}</td>
  <td style="padding:9px 12px;border-bottom:1px solid #efebe9;vertical-align:middle;color:#333;font-size:12px;text-align:center;color:#666">{row['Fecha'].strftime('%d/%m/%Y') if pd.notna(row['Fecha']) else '—'}</td>
  <td style="padding:9px 12px;border-bottom:1px solid #efebe9;vertical-align:middle;color:#333;font-size:12px;text-align:center">{round(float(row['Horas']),1) if pd.notna(row.get('Horas')) else '—'} h</td>
  <td style="padding:9px 12px;border-bottom:1px solid #efebe9;vertical-align:middle;color:#333;font-size:12px;text-align:center">{tag}</td>
</tr>"""
        TH_SA = ("background:#455a64;color:#ffffff;padding:9px 12px;font-size:11px;font-weight:600;"
                  "text-align:left;border-bottom:2px solid #263238;white-space:nowrap;"
                  "font-family:'Segoe UI',Arial,sans-serif")
        TH_SA_C = TH_SA + ";text-align:center"
        tabla_sa = (
            '<!--[if mso]><table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"><tr><td><![endif]-->'
            + f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" '
            f'style="border-collapse:collapse;margin:0 0 18px;border:1px solid #dce8de;font-family:\'Segoe UI\',Arial,sans-serif">'
            f'<tr><td colspan="7" style="padding:0">{sec_head_badge("⚠ Horas registradas sin actividad", cnt_sa, warn=True)}</td></tr>'
            f'<tr>'
            f'<td style="{TH_SA}">Colaborador</td>'
            f'<td style="{TH_SA}">Supervisor</td>'
            f'<td style="{TH_SA}">Fundo</td>'
            f'<td style="{TH_SA}">Destino</td>'
            f'<td style="{TH_SA_C}">Fecha</td>'
            f'<td style="{TH_SA_C}">Horas</td>'
            f'<td style="{TH_SA_C}">Estado</td>'
            f'</tr>'
            f'{rows_sa}'
            f'</table>'
            '<!--[if mso]></td></tr></table><![endif]-->'
        )
    else:
        tabla_sa = (
            '<!--[if mso]><table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"><tr><td><![endif]-->'
            + f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" '
            f'style="border-collapse:collapse;margin:0 0 18px;border:1px solid #dce8de;font-family:\'Segoe UI\',Arial,sans-serif">'
            f'<tr><td style="padding:0">{sec_head_badge("✓ Horas sin actividad", 0, warn=False, ok_zero=True)}</td></tr>'
            f'<tr><td bgcolor="#fafafa" style="background:#fafafa;padding:24px 20px;text-align:center;'
            f'color:#78909c;font-size:13px;font-style:italic;border-top:1px solid #eeeeee;'
            f'font-family:\'Segoe UI\',Arial,sans-serif">'
            f'No hay horas sin actividad asignada en los últimos 9 días.</td></tr>'
            f'</table>'
            '<!--[if mso]></td></tr></table><![endif]-->'
        )

    _DOM_HDR = (
        "<!--[if mso]><table role=\"presentation\" width=\"100%\" cellpadding=\"0\" cellspacing=\"0\" border=\"0\"><tr>"
        "<td bgcolor=\"#fffde7\" style=\"padding:12px 16px;border:1px solid #e6ee9c;border-left:5px solid #c0ca33\"><![endif]-->"
        "<table role=\"presentation\" width=\"100%\" cellpadding=\"0\" cellspacing=\"0\" border=\"0\" "
        "bgcolor=\"#fffde7\" style=\"border-collapse:collapse;background:#fffde7;"
        "border:1px solid #e6ee9c;border-left:5px solid #c0ca33;margin:0 0 16px\">"
        "<tr><td style=\"padding:12px 16px;color:#33691e;font-size:13px;background:#fffde7;\">"
        "&#x1F4C5; <strong>Hoy es domingo.</strong> No se registran colaboradores como ausentes."
        "</td></tr></table>"
        "<!--[if mso]></td></tr></table><![endif]-->"
    )
    dom_nota = _DOM_HDR if r["es_domingo"] else ""

    return f"""<!DOCTYPE html>
<html lang="es"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="x-apple-disable-message-reformatting">
<title>Reporte Digiproy — {hoy_str}</title>
{CSS}</head>
<body>
<table class="email-outer" role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="background:#dfe6e0;padding:20px 12px">
<tr><td align="center">
  <div class="email-card" style="max-width:940px;margin:0 auto;text-align:left">

<!--[if mso]><table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"><tr><td bgcolor="#2d4a2f"><![endif]-->
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"
  style="border-collapse:collapse;background:#2d4a2f;
         background:linear-gradient(145deg,#2d4a2f 0%,#1e3320 100%)">
  <tr>
    <td style="padding:22px 26px 18px">
      <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"
        style="border-collapse:collapse">
        <tr>
          <td valign="middle" style="padding:0">
            <h1 style="color:#ffffff;font-size:19px;font-weight:700;letter-spacing:-.3px;
                       line-height:1.25;margin:0;
                       font-family:'Segoe UI',Roboto,'Helvetica Neue',Arial,sans-serif">
              Reporte Diario &mdash; Actividades Digiproy
            </h1>
            <div style="color:#b8d4ba;font-size:12px;margin-top:6px;
                        font-family:'Segoe UI',Roboto,'Helvetica Neue',Arial,sans-serif">
              Mantenimiento de Riego &middot; Camposol S.A.
            </div>
          </td>
          <td valign="middle" align="right" style="padding:0 0 0 12px;white-space:nowrap">
            <div style="color:#ffffff;font-size:16px;font-weight:600;text-align:right;
                        font-family:'Segoe UI',Roboto,'Helvetica Neue',Arial,sans-serif">
              {dia_nombre} {hoy_str}
            </div>
            <div style="color:#a8c5aa;font-size:11px;margin-top:4px;text-align:right;
                        font-family:'Segoe UI',Roboto,'Helvetica Neue',Arial,sans-serif">
              Ventana: {ini_str} &rarr; {hoy_str}
            </div>
          </td>
        </tr>
      </table>
    </td>
  </tr>
  <tr>
    <td bgcolor="#253d27" style="background:#253d27;padding:8px 26px;
                                  border-top:1px solid rgba(255,255,255,.10)">
      <table role="presentation" cellpadding="0" cellspacing="0" border="0"
        style="border-collapse:collapse">
        <tr>
          <td bgcolor="{'#c8e6c9' if bd_ok else '#fff9c4'}"
              style="background:{'#c8e6c9' if bd_ok else '#fff9c4'};
                     color:{'#1b5e20' if bd_ok else '#f57f17'};
                     font-size:9px;font-weight:600;padding:3px 8px;border-radius:5px;
                     white-space:nowrap;
                     font-family:'Segoe UI',Roboto,'Helvetica Neue',Arial,sans-serif">
            <span style="display:inline-block;width:6px;height:6px;border-radius:50%;
                         background:{'#2e7d32' if bd_ok else '#f57f17'};
                         margin-right:4px;vertical-align:middle"></span>{bd_badge}
          </td>
        </tr>
      </table>
    </td>
  </tr>
</table>
<!--[if mso]></td></tr></table><![endif]-->

<div style="padding:16px 18px 4px">
{dom_nota}
{tabla_pivot}
{tabla_sd}
{tabla_sa}
</div>

<div class="footer">
  Generado automáticamente · {getpass.getuser()} · {datetime.now().strftime("%d/%m/%Y %H:%M")}
</div>

  </div>
</td></tr>
</table>
</body></html>"""


def formato_teams(r, bd_ok):
    hoy_str  = r["hoy"].strftime("%d/%m/%Y")
    ini_str  = r["inicio"].strftime("%d/%m/%Y")
    dias     = r["dias_semana"]
    bd_dot   = "🟢" if bd_ok else "🟡"
    bd_lbl   = "BD actualizada" if bd_ok else "Excel existente"

    # ── Construir lista de faltantes ──────────────────────────
    # Agrupar: supervisor → { nombre: {fundo, dias_rojos} }
    faltantes_por_sup = {}
    for f in r["filas_pivot"]:
        dias_rojos = [d for d in dias if f["rojo_por_dia"].get(d, False)]
        if not dias_rojos:
            continue
        sup   = f["Supervisores"] if f["Supervisores"] not in ("—", None, "") else "Sin supervisor"
        fundo = f["Fundo"]        if f["Fundo"]        not in ("—", None, "") else "—"
        if sup not in faltantes_por_sup:
            faltantes_por_sup[sup] = []
        faltantes_por_sup[sup].append({
            "nombre": fundo,
            "fundo":  fundo,
            "dias":   dias_rojos,
        })

    total_faltantes = sum(len(v) for v in faltantes_por_sup.values())

    sd_det = r.get("sin_destino_detalle", pd.DataFrame())
    sa_det = r.get("sin_actividad_detalle", pd.DataFrame())
    n_sd, n_sa = len(sd_det), len(sa_det)

    # ══════════════════════════════════════════════════════════
    #  BODY
    # ══════════════════════════════════════════════════════════
    body = []

    # ── HEADER verde oscuro ───────────────────────────────────
    body.append({
        "type": "Container",
        "style": "accent",
        "bleed": True,
        "items": [{
            "type": "ColumnSet",
            "columns": [
                {
                    "type": "Column", "width": "stretch",
                    "items": [
                        {"type": "TextBlock",
                         "text": "📋  Reporte Diario — Actividades Digiproy",
                         "weight": "Bolder", "size": "Medium",
                         "color": "Dark", "wrap": True},
                        {"type": "TextBlock",
                         "text": "Mantenimiento de Riego · Camposol S.A.",
                         "size": "Small", "color": "Dark",
                         "isSubtle": True, "wrap": True, "spacing": "None"}
                    ]
                },
                {
                    "type": "Column", "width": "auto",
                    "items": [
                        {"type": "TextBlock", "text": hoy_str,
                         "weight": "Bolder", "color": "Dark",
                         "horizontalAlignment": "Right"},
                        {"type": "TextBlock", "text": f"{bd_dot} {bd_lbl}",
                         "size": "Small", "color": "Dark", "isSubtle": True,
                         "horizontalAlignment": "Right", "spacing": "None"}
                    ]
                }
            ]
        }]
    })

    # ── PERIODO ───────────────────────────────────────────────
    body.append({
        "type": "TextBlock",
        "text": f"📅  {ini_str}  →  {hoy_str}   ·   {r['dias_laborables']} días laborables",
        "size": "Small", "isSubtle": True, "wrap": True, "spacing": "Medium"
    })

    # ── BLOQUE PRINCIPAL ──────────────────────────────────────
    if r["es_domingo"]:
        body.append({
            "type": "TextBlock",
            "text": "📅  Hoy es domingo — no se registran ausencias.",
            "color": "Good", "wrap": True,
            "separator": True, "spacing": "Medium"
        })

    elif not faltantes_por_sup:
        # Todos registraron
        body.append({"type": "Container", "style": "good",
                     "spacing": "Medium", "separator": True,
                     "items": [{"type": "TextBlock",
                                "text": "✅  Todos los colaboradores registraron esta semana.",
                                "weight": "Bolder", "color": "Dark", "size": "Small"}]})
    else:
        # Título sección — fondo verde oscuro texto blanco
        body.append({
            "type": "Container",
            "style": "accent",
            "spacing": "Medium", "separator": True,
            "items": [{
                "type": "TextBlock",
                "text": f"COLABORADORES SIN REGISTRO  —  {total_faltantes} persona(s)",
                "weight": "Bolder", "color": "Dark", "size": "Small"
            }]
        })

        # Por cada supervisor
        for sup, colabs in sorted(faltantes_por_sup.items()):

            # Cabecera supervisor — fondo verde medio
            body.append({
                "type": "Container",
                "style": "emphasis",
                "spacing": "Small",
                "items": [{
                    "type": "TextBlock",
                    "text": f"👤  {sup}",
                    "weight": "Bolder",
                    "size": "Small",
                    "color": "Default",
                    "wrap": True
                }]
            })

            # Por cada colaborador
            for colab in sorted(colabs, key=lambda x: x["nombre"]):
                # Fundo como subtítulo
                body.append({
                    "type": "TextBlock",
                    "text": f"🌿  {colab['fundo']}",
                    "size": "Small",
                    "color": "Good",
                    "weight": "Bolder",
                    "spacing": "Small",
                    "wrap": False
                })

                # Una línea por día faltante
                for dia in colab["dias"]:
                    dia_nombre = DIAS_ES[dia.weekday()]
                    fecha_str  = dia.strftime("%d/%m")
                    body.append({
                        "type": "ColumnSet",
                        "spacing": "None",
                        "columns": [
                            {
                                "type": "Column", "width": "stretch",
                                "items": [{
                                    "type": "TextBlock",
                                    "text": f"  🔴  {colab['nombre']}",
                                    "size": "Small",
                                    "weight": "Bolder",
                                    "color": "Attention",
                                    "wrap": True,
                                    "spacing": "None"
                                }]
                            },
                            {
                                "type": "Column", "width": "auto",
                                "items": [{
                                    "type": "TextBlock",
                                    "text": f"{dia_nombre}  {fecha_str}",
                                    "size": "Small",
                                    "fontType": "Monospace",
                                    "isSubtle": True,
                                    "horizontalAlignment": "Right",
                                    "spacing": "None"
                                }]
                            }
                        ]
                    })

    # ── ALERTAS CALIDAD ───────────────────────────────────────
    alertas = []
    if n_sd > 0:
        alertas.append(f"⚠️  {n_sd} actividad(es) sin destino")
    if n_sa > 0:
        alertas.append(f"⚠️  {n_sa} registro(s) sin actividad")
    if alertas:
        body.append({
            "type": "Container", "style": "warning",
            "spacing": "Medium", "separator": True,
            "items": [{"type": "TextBlock",
                       "text": "  ·  ".join(alertas),
                       "size": "Small", "wrap": True, "weight": "Bolder"}]
        })

    # ── NOTA FRUSOL ───────────────────────────────────────────
    body.append({
        "type": "TextBlock",
        "text": "ℹ️  Frusol 1/2 comparten turno solo en sábados y feriados.",
        "isSubtle": True, "size": "Small", "wrap": True,
        "separator": True, "spacing": "Small"
    })

    return {
        "type": "message",
        "attachments": [{
            "contentType": "application/vnd.microsoft.card.adaptive",
            "content": {
                "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
                "type": "AdaptiveCard",
                "version": "1.5",
                "body": body,
            }
        }]
    }


    hoy_str  = r["hoy"].strftime("%d/%m/%Y")
    ini_str  = r["inicio"].strftime("%d/%m/%Y")
    dias     = r["dias_semana"]
    bd_dot   = "🟢" if bd_ok else "🟡"
    bd_lbl   = "BD actualizada" if bd_ok else "Excel existente"

    # ── Construir lista: colaborador + días que faltó ─────────
    # { nombre: [lista de fechas rojas] }
    faltantes = {}
    for f in r["filas_pivot"]:
        dias_rojos = [d for d in dias if f["rojo_por_dia"].get(d, False)]
        if dias_rojos:
            nombre = f["Fundo"]
            fundo  = f["Fundo"] if f["Fundo"] != "—" else ""
            sup    = f["Supervisores"] if f["Supervisores"] != "—" else ""
            faltantes[nombre] = {
                "dias": dias_rojos,
                "fundo": fundo,
                "sup": sup,
            }

    # Ordenar por supervisor → nombre
    faltantes_sorted = sorted(
        faltantes.items(),
        key=lambda x: (x[1]["sup"], x[0])
    )

    # ── Alertas calidad de datos ──────────────────────────────
    sd_det = r.get("sin_destino_detalle", pd.DataFrame())
    sa_det = r.get("sin_actividad_detalle", pd.DataFrame())
    n_sd, n_sa = len(sd_det), len(sa_det)

    # ══════════════════════════════════════════════════════════
    #  BODY
    # ══════════════════════════════════════════════════════════
    body = []

    # ── HEADER ────────────────────────────────────────────────
    hdr_style = "attention" if faltantes else "good"
    body.append({
        "type": "Container",
        "style": hdr_style,
        "bleed": True,
        "items": [{
            "type": "ColumnSet",
            "columns": [
                {
                    "type": "Column", "width": "stretch",
                    "items": [
                        {"type": "TextBlock",
                         "text": "📋  Reporte Diario — Actividades Digiproy",
                         "weight": "Bolder", "size": "Medium",
                         "color": "Dark", "wrap": True},
                        {"type": "TextBlock",
                         "text": "Mantenimiento de Riego · Camposol S.A.",
                         "size": "Small", "color": "Dark",
                         "isSubtle": True, "wrap": True, "spacing": "None"}
                    ]
                },
                {
                    "type": "Column", "width": "auto",
                    "items": [
                        {"type": "TextBlock", "text": hoy_str,
                         "weight": "Bolder", "color": "Dark",
                         "horizontalAlignment": "Right"},
                        {"type": "TextBlock", "text": f"{bd_dot} {bd_lbl}",
                         "size": "Small", "color": "Dark", "isSubtle": True,
                         "horizontalAlignment": "Right", "spacing": "None"}
                    ]
                }
            ]
        }]
    })

    # ── PERIODO ───────────────────────────────────────────────
    body.append({
        "type": "TextBlock",
        "text": f"📅  {ini_str}  →  {hoy_str}   ·   {r['dias_laborables']} días laborables",
        "size": "Small", "isSubtle": True, "wrap": True, "spacing": "Medium"
    })

    # ── LISTA DE FALTANTES ────────────────────────────────────
    if r["es_domingo"]:
        body.append({
            "type": "TextBlock",
            "text": "📅  Hoy es domingo — no se registran ausencias.",
            "color": "Good", "wrap": True,
            "separator": True, "spacing": "Medium"
        })
    elif not faltantes:
        body.append({
            "type": "Container", "style": "good",
            "spacing": "Medium", "separator": True,
            "items": [{
                "type": "TextBlock",
                "text": "✅  Todos los colaboradores registraron esta semana.",
                "weight": "Bolder", "color": "Dark", "size": "Small"
            }]
        })
    else:
        # Título sección
        body.append({
            "type": "Container",
            "style": "attention",
            "spacing": "Medium",
            "separator": True,
            "items": [{
                "type": "TextBlock",
                "text": f"⛔  COLABORADORES SIN REGISTRO — {len(faltantes)} persona(s)",
                "weight": "Bolder", "color": "Dark", "size": "Small"
            }]
        })

        # Una fila por cada día faltante de cada colaborador
        facts = []
        sup_anterior = None
        for nombre, datos in faltantes_sorted:
            # Separador de supervisor
            if datos["sup"] and datos["sup"] != sup_anterior:
                sup_anterior = datos["sup"]
                facts.append({
                    "title": f"── {datos['sup']} ──",
                    "value": " "
                })

            for dia in datos["dias"]:
                dia_nombre = DIAS_ES[dia.weekday()]
                fecha_str  = dia.strftime("%d/%m")
                fundo_txt  = f"  ({datos['fundo']})" if datos["fundo"] else ""
                facts.append({
                    "title": f"{nombre}{fundo_txt}",
                    "value": f"{dia_nombre}  {fecha_str}"
                })

        body.append({
            "type": "FactSet",
            "facts": facts,
            "spacing": "Small"
        })

    # ── ALERTAS CALIDAD ───────────────────────────────────────
    alertas = []
    if n_sd > 0:
        alertas.append(f"⚠️  {n_sd} actividad(es) sin destino")
    if n_sa > 0:
        alertas.append(f"⚠️  {n_sa} registro(s) sin actividad")
    if alertas:
        body.append({
            "type": "Container", "style": "warning",
            "spacing": "Medium", "separator": True,
            "items": [{"type": "TextBlock",
                       "text": "  ·  ".join(alertas),
                       "size": "Small", "wrap": True, "weight": "Bolder"}]
        })

    # ── NOTA FRUSOL ───────────────────────────────────────────
    body.append({
        "type": "TextBlock",
        "text": "ℹ️  Frusol 1/2 comparten turno solo en sábados y feriados.",
        "isSubtle": True, "size": "Small", "wrap": True,
        "separator": True, "spacing": "Small"
    })

    return {
        "type": "message",
        "attachments": [{
            "contentType": "application/vnd.microsoft.card.adaptive",
            "content": {
                "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
                "type": "AdaptiveCard",
                "version": "1.5",
                "body": body,
            }
        }]
    }


    hoy_str   = r["hoy"].strftime("%d/%m/%Y")
    ini_str   = r["inicio"].strftime("%d/%m/%Y")
    dias      = r["dias_semana"]
    hay_rojos = r["total_sin_reg"] > 0 and not r["es_domingo"]
    bd_dot    = "🟢" if bd_ok else "🟡"
    bd_lbl    = "BD actualizada" if bd_ok else "Excel existente"

    # ── Días de la semana para encabezado ─────────────────────
    dias_headers = []
    for d in dias:
        es_desc = r["es_descanso_dia"].get(d, False)
        mark    = "★" if (es_desc and d.weekday() not in (5, 6)) else ""
        nombre  = DIAS_ES[d.weekday()][:3] + mark
        dias_headers.append(f"{nombre}\n{d.strftime('%d/%m')}")

    # ── Construir filas de la tabla ───────────────────────────
    # Cada fila = [Colaborador, Lun, Mar, Mié, Jue, Vie, Sáb, SinDest]
    rows_data = []  # lista de (cells, es_rojo, es_sup, es_fundo)

    sup_actual   = None
    fundo_actual = None

    for f in r["filas_pivot"]:
        # Separador de supervisor
        if f["Supervisores"] != sup_actual:
            sup_actual   = f["Supervisores"]
            fundo_actual = None
            rows_data.append(("sup", sup_actual))

        # Separador de fundo
        if f["Fundo"] != fundo_actual:
            fundo_actual = f["Fundo"]
            rows_data.append(("fundo", fundo_actual))

        # Fila del colaborador
        tiene_rojo = any(f["rojo_por_dia"].get(d, False) for d in dias)
        celdas_dia = []
        for d in dias:
            horas   = f["horas_por_dia"].get(d)
            es_rojo = f["rojo_por_dia"].get(d, False)
            es_desc = r["es_descanso_dia"].get(d, False)
            if horas is not None:
                celdas_dia.append(("ok", str(horas)))
            elif es_rojo:
                celdas_dia.append(("rojo", "✗"))
            else:
                celdas_dia.append(("desc", "·" if es_desc else ""))

        sd = 0  # Sin_Destino ya no aplica por fundo
        rows_data.append(("col", f["Fundo"], celdas_dia, tiene_rojo, sd))

    # Fila de totales
    tots = []
    for d in dias:
        t = r["totales_dia"].get(d)
        tots.append(str(t) if t else "—")
    rows_data.append(("total", tots))

    # ── Convertir a celdas Adaptive Card Table ────────────────
    def make_cell(text, is_header=False, bold=False, color=None,
                  bg=None, mono=False, center=False, subtle=False):
        tb = {
            "type": "TextBlock",
            "text": str(text),
            "wrap": False,
            "size": "Small",
        }
        if bold or is_header:
            tb["weight"] = "Bolder"
        if color:
            tb["color"] = color
        if mono:
            tb["fontType"] = "Monospace"
        if center or is_header:
            tb["horizontalAlignment"] = "Center"
        if subtle:
            tb["isSubtle"] = True
        cell = {"type": "TableCell", "items": [tb]}
        if bg:
            cell["style"] = bg
        return cell

    # Fila encabezado
    header_cells = [make_cell("Colaborador", is_header=True)]
    for d_label in dias_headers:
        header_cells.append(make_cell(d_label, is_header=True))

    table_rows = [{
        "type": "TableRow",
        "cells": header_cells,
        "style": "emphasis"
    }]

    n_dias = len(dias)

    for row in rows_data:
        kind = row[0]

        if kind == "sup":
            cells = [make_cell(f"▸  {row[1]}", bold=True, color="Light", bg="accent")]
            for _ in range(n_dias):
                cells.append({"type": "TableCell", "items": [], "style": "accent"})
            table_rows.append({"type": "TableRow", "cells": cells, "style": "accent"})

        elif kind == "fundo":
            cells = [make_cell(f"  🌿  {row[1]}", bold=True, color="Good", subtle=False)]
            for _ in range(n_dias):
                cells.append({"type": "TableCell", "items": []})
            table_rows.append({"type": "TableRow", "cells": cells})

        elif kind == "col":
            _, nombre, celdas_dia, tiene_rojo, sd = row
            icono  = "●" if tiene_rojo else "○"
            ic_col = "Attention" if tiene_rojo else "Good"
            row_style = "attention" if tiene_rojo else "default"

            cells = [{
                "type": "TableCell",
                "items": [{
                    "type": "TextBlock",
                    "text": f"{icono}  {nombre}",
                    "size": "Small",
                    "color": ic_col if tiene_rojo else "Default",
                    "weight": "Bolder" if tiene_rojo else "Default",
                    "wrap": False
                }]
            }]

            for tipo, val in celdas_dia:
                if tipo == "ok":
                    cells.append({
                        "type": "TableCell", "style": "good",
                        "items": [{
                            "type": "TextBlock", "text": val,
                            "size": "Small", "weight": "Bolder",
                            "color": "Good", "fontType": "Monospace",
                            "horizontalAlignment": "Center", "wrap": False
                        }]
                    })
                elif tipo == "rojo":
                    cells.append({
                        "type": "TableCell", "style": "attention",
                        "items": [{
                            "type": "TextBlock", "text": "✗",
                            "size": "Small", "color": "Attention",
                            "horizontalAlignment": "Center", "wrap": False
                        }]
                    })
                else:  # desc
                    cells.append({
                        "type": "TableCell",
                        "items": [{
                            "type": "TextBlock", "text": val or " ",
                            "size": "Small", "isSubtle": True,
                            "horizontalAlignment": "Center", "wrap": False
                        }]
                    })

            table_rows.append({"type": "TableRow", "cells": cells})

        elif kind == "total":
            _, tots = row
            cells = [make_cell("▸  TOTAL HORAS", bold=True, color="Light", bg="accent")]
            for t in tots:
                cells.append({
                    "type": "TableCell", "style": "accent",
                    "items": [{"type":"TextBlock","text":t,
                               "size":"Small","weight":"Bolder","color":"Dark",
                               "fontType":"Monospace","horizontalAlignment":"Center",
                               "wrap":False}]
                })
            table_rows.append({"type":"TableRow","cells":cells,"style":"accent"})

    # Anchos de columna: nombre ancho, días medianos
    col_widths = [180] + [52] * n_dias

    # ── BODY FINAL ────────────────────────────────────────────
    body = []

    # Header
    body.append({
        "type": "Container",
        "style": "accent",
        "bleed": True,
        "items": [{
            "type": "ColumnSet",
            "columns": [
                {
                    "type": "Column", "width": "stretch",
                    "items": [
                        {"type":"TextBlock","text":"📋  Reporte Diario — Digiproy",
                         "weight":"Bolder","size":"Medium","color":"Dark","wrap":True},
                        {"type":"TextBlock","text":"Mantenimiento de Riego · Camposol S.A.",
                         "size":"Small","color":"Dark","isSubtle":True,
                         "wrap":True,"spacing":"None"}
                    ]
                },
                {
                    "type": "Column", "width": "auto",
                    "items": [
                        {"type":"TextBlock","text":hoy_str,
                         "weight":"Bolder","color":"Dark",
                         "horizontalAlignment":"Right"},
                        {"type":"TextBlock","text":f"{bd_dot} {bd_lbl}",
                         "size":"Small","color":"Dark","isSubtle":True,
                         "horizontalAlignment":"Right","spacing":"None"}
                    ]
                }
            ]
        }]
    })

    # Periodo y días
    body.append({
        "type": "Container",
        "style": "emphasis",
        "bleed": False,
        "spacing": "None",
        "items": [
            {"type":"TextBlock",
             "text":f"📅  {ini_str}  →  {hoy_str}   ·   {r['dias_laborables']} días laborables",
             "size":"Small","isSubtle":True,"wrap":True,"spacing":"Small"},
            {"type":"TextBlock","text":"  ·  ".join(
                f"{DIAS_ES[d.weekday()][:3]} {d.strftime('%d/%m')}" for d in dias
             ),"size":"Small","isSubtle":True,"wrap":True,
             "fontType":"Monospace","spacing":"None"}
        ]
    })

    # Tabla pivot
    body.append({
        "type": "TextBlock",
        "text": "⏱  Horas registradas por fundo — últimos 9 días",
        "weight": "Bolder", "size": "Small",
        "separator": True, "spacing": "Medium"
    })
    body.append({
        "type": "Table",
        "gridStyle": "default",
        "firstRowAsHeader": True,
        "showGridLines": True,
        "columns": [{"width": w} for w in col_widths],
        "rows": table_rows,
        "spacing": "Small"
    })

    # Leyenda
    body.append({
        "type": "TextBlock",
        "text": "● Sin registro   ○ Registró   ✗ Faltó ese día   · Descanso/feriado   ★ Feriado Perú",
        "size": "Small", "isSubtle": True, "wrap": True, "spacing": "Small"
    })

    # Alertas calidad
    alertas = []
    sd_det = r.get("sin_destino_detalle", pd.DataFrame())
    sa_det = r.get("sin_actividad_detalle", pd.DataFrame())
    if len(sd_det) > 0:
        alertas.append(f"⚠️  {len(sd_det)} actividad(es) sin destino")
    if len(sa_det) > 0:
        alertas.append(f"⚠️  {len(sa_det)} registro(s) sin actividad")
    if alertas:
        body.append({
            "type": "Container", "style": "warning",
            "spacing": "Small", "separator": True,
            "items": [{"type":"TextBlock","text":"  ·  ".join(alertas),
                       "size":"Small","wrap":True,"weight":"Bolder"}]
        })

    # Nota frusol
    body.append({
        "type": "TextBlock",
        "text": "ℹ️  Frusol 1/2 comparten turno solo en sábados y feriados.",
        "isSubtle": True, "size": "Small", "wrap": True,
        "separator": True, "spacing": "Small"
    })

    return {
        "type": "message",
        "attachments": [{
            "contentType": "application/vnd.microsoft.card.adaptive",
            "content": {
                "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
                "type": "AdaptiveCard",
                "version": "1.5",
                "body": body,
                "msteams": {"width": "Full"}
            }
        }]
    }


    hoy_str  = r["hoy"].strftime("%d/%m/%Y")
    ini_str  = r["inicio"].strftime("%d/%m/%Y")
    pct      = round(r["total_activos"] / r["total_base"] * 100, 1) if r["total_base"] else 0
    dias     = r["dias_semana"]
    hay_rojos = r["total_sin_reg"] > 0 and not r["es_domingo"]

    pct_color  = "Good" if pct >= 80 else "Warning" if pct >= 50 else "Attention"
    hdr_style  = "attention" if hay_rojos else "good"

    # ── Días de la semana ─────────────────────────────────────
    dias_items = []
    for d in dias:
        es_desc = r["es_descanso_dia"].get(d, False)
        mark = " ★" if (es_desc and d.weekday() not in (5, 6)) else ""
        dias_items.append(f"{DIAS_ES[d.weekday()][:3]}{mark} {d.strftime('%d/%m')}")
    dias_str = "  ·  ".join(dias_items)

    # ── Resumen por supervisor ────────────────────────────────
    sup_dict = {}
    for f in r["filas_pivot"]:
        sup = f["Supervisores"] if f["Supervisores"] != "—" else "Sin supervisor"
        if sup not in sup_dict:
            sup_dict[sup] = {"activos": 0, "rojos": 0, "total": 0}
        sup_dict[sup]["total"] += 1
        if f["registro_semana"]:
            sup_dict[sup]["activos"] += 1
        if f["marcar_rojo"]:
            sup_dict[sup]["rojos"] += 1

    # ── Colaboradores sin registro agrupados por supervisor ───
    rojos_por_sup = {}
    for f in r["filas_pivot"]:
        if not f["marcar_rojo"]:
            continue
        sup   = f["Supervisores"] if f["Supervisores"] != "—" else "Sin supervisor"
        fundo = f["Fundo"]        if f["Fundo"]        != "—" else ""
        if sup not in rojos_por_sup:
            rojos_por_sup[sup] = []
        label = f["Fundo"]
        rojos_por_sup[sup].append(label)

    # ── Alertas de calidad de datos ───────────────────────────
    sd_det = r.get("sin_destino_detalle", pd.DataFrame())
    sa_det = r.get("sin_actividad_detalle", pd.DataFrame())
    n_sd, n_sa = len(sd_det), len(sa_det)

    # ══════════════════════════════════════════════════════════
    #  CONSTRUIR BODY
    # ══════════════════════════════════════════════════════════
    body = []

    # ── HEADER ────────────────────────────────────────────────
    bd_dot  = "🟢" if bd_ok else "🟡"
    bd_lbl  = "BD actualizada" if bd_ok else "Excel existente"
    body.append({
        "type": "Container",
        "style": hdr_style,
        "bleed": True,
        "items": [{
            "type": "ColumnSet",
            "columns": [
                {
                    "type": "Column", "width": "stretch",
                    "items": [
                        {"type":"TextBlock","text":"📋 Reporte Diario — Actividades Digiproy",
                         "weight":"Bolder","size":"Medium","color":"Dark","wrap":True},
                        {"type":"TextBlock","text":"Mantenimiento de Riego · Camposol S.A.",
                         "size":"Small","color":"Dark","isSubtle":True,"wrap":True,"spacing":"None"}
                    ]
                },
                {
                    "type": "Column", "width": "auto",
                    "items": [
                        {"type":"TextBlock","text":hoy_str,"weight":"Bolder",
                         "color":"Dark","horizontalAlignment":"Right"},
                        {"type":"TextBlock","text":f"{bd_dot} {bd_lbl}",
                         "size":"Small","color":"Dark","isSubtle":True,
                         "horizontalAlignment":"Right","spacing":"None"}
                    ]
                }
            ]
        }]
    })

    # ── PERIODO ───────────────────────────────────────────────
    body.append({
        "type": "Container",
        "style": "emphasis",
        "items": [{
            "type": "ColumnSet", "columns": [
                {"type":"Column","width":"auto","items":[{
                    "type":"TextBlock","text":"📅","size":"Small","color":"Accent"
                }]},
                {"type":"Column","width":"stretch","items":[{
                    "type":"TextBlock",
                    "text":f"{ini_str}  →  {hoy_str}   ·   {r['dias_laborables']} días laborables",
                    "size":"Small","isSubtle":True,"wrap":True
                }]}
            ]
        },{
            "type":"TextBlock","text":dias_str,
            "size":"Small","isSubtle":True,"wrap":True,
            "spacing":"None","fontType":"Monospace"
        }],
        "spacing": "Small", "bleed": False
    })

    # ── MÉTRICAS 3 columnas ───────────────────────────────────
    body.append({
        "type": "ColumnSet",
        "spacing": "Medium",
        "separator": True,
        "columns": [
            {
                "type":"Column","width":"stretch",
                "style":"emphasis",
                "items":[
                    {"type":"TextBlock","text":f"{r['total_activos']}/{r['total_base']}",
                     "weight":"Bolder","size":"ExtraLarge","horizontalAlignment":"Center"},
                    {"type":"TextBlock","text":"ACTIVOS",
                     "size":"Small","isSubtle":True,"horizontalAlignment":"Center","spacing":"None"}
                ]
            },
            {
                "type":"Column","width":"stretch",
                "style": "attention" if hay_rojos else "good",
                "items":[
                    {"type":"TextBlock","text":str(r["total_sin_reg"]),
                     "weight":"Bolder","size":"ExtraLarge",
                     "color":"Dark","horizontalAlignment":"Center"},
                    {"type":"TextBlock",
                     "text":"SIN REGISTRO" if not r["es_domingo"] else "DOMINGO ✓",
                     "size":"Small","color":"Dark","isSubtle":True,
                     "horizontalAlignment":"Center","spacing":"None"}
                ]
            },
            {
                "type":"Column","width":"stretch",
                "style":"emphasis",
                "items":[
                    {"type":"TextBlock","text":f"{pct}%",
                     "weight":"Bolder","size":"ExtraLarge",
                     "color":pct_color,"horizontalAlignment":"Center"},
                    {"type":"TextBlock","text":"COBERTURA",
                     "size":"Small","isSubtle":True,"horizontalAlignment":"Center","spacing":"None"}
                ]
            }
        ]
    })

    # ── RESUMEN POR SUPERVISOR ────────────────────────────────
    body.append({
        "type":"TextBlock","text":"👥  Por Supervisor",
        "weight":"Bolder","separator":True,"spacing":"Medium"
    })

    for sup, d in sup_dict.items():
        ok    = d["activos"] == d["total"]
        icono = "✅" if ok else "⚠️"
        col_estado = "Good" if ok else "Attention"
        body.append({
            "type":"ColumnSet","spacing":"Small",
            "columns":[
                {"type":"Column","width":"auto","items":[{
                    "type":"TextBlock","text":icono,"size":"Small"
                }]},
                {"type":"Column","width":"stretch","items":[{
                    "type":"TextBlock","text":sup,
                    "weight":"Bolder","size":"Small","wrap":True
                }]},
                {"type":"Column","width":"auto","items":[{
                    "type":"TextBlock",
                    "text":f"{d['activos']}/{d['total']}",
                    "size":"Small","weight":"Bolder","color":col_estado,
                    "horizontalAlignment":"Right"
                },{
                    "type":"TextBlock",
                    "text":f"{d['rojos']} sin reg." if d["rojos"] > 0 else "Completo",
                    "size":"Small","color":col_estado,
                    "horizontalAlignment":"Right","spacing":"None","isSubtle":True
                }]}
            ]
        })

    # ── SIN REGISTRO (detalle por supervisor) ─────────────────
    if rojos_por_sup and not r["es_domingo"]:
        body.append({
            "type":"Container","style":"attention","spacing":"Medium","separator":True,
            "items":[{
                "type":"TextBlock",
                "text":f"⛔  Sin registro esta semana — {r['total_sin_reg']} colaborador(es)",
                "weight":"Bolder","color":"Dark","size":"Small"
            }]
        })
        for sup, nombres in rojos_por_sup.items():
            # Encabezado del supervisor
            body.append({
                "type":"TextBlock","text":f"▸ {sup}",
                "weight":"Bolder","size":"Small","spacing":"Small","color":"Attention"
            })
            # Nombres en columnas de 2
            pairs = [nombres[i:i+2] for i in range(0, len(nombres), 2)]
            for par in pairs:
                cols = []
                for nombre in par:
                    cols.append({
                        "type":"Column","width":"stretch","items":[{
                            "type":"TextBlock",
                            "text":f"🔴  {nombre}",
                            "size":"Small","wrap":True,"spacing":"None"
                        }]
                    })
                if len(cols) == 1:
                    cols.append({"type":"Column","width":"stretch","items":[]})
                body.append({"type":"ColumnSet","columns":cols,"spacing":"None"})

    elif r["es_domingo"]:
        body.append({
            "type":"TextBlock",
            "text":"📅  Hoy es domingo — no se registran ausencias.",
            "color":"Good","wrap":True,"separator":True,"spacing":"Medium","isSubtle":True
        })
    else:
        body.append({
            "type":"Container","style":"good","spacing":"Medium","separator":True,
            "items":[{
                "type":"TextBlock",
                "text":"✅  Todos los colaboradores registraron esta semana.",
                "weight":"Bolder","color":"Dark","size":"Small"
            }]
        })

    # ── ALERTAS CALIDAD DE DATOS ──────────────────────────────
    alertas_txt = []
    if n_sd > 0:
        alertas_txt.append(f"⚠️  {n_sd} actividad(es) sin destino")
    if n_sa > 0:
        alertas_txt.append(f"⚠️  {n_sa} registro(s) sin actividad")

    if alertas_txt:
        body.append({
            "type":"Container","style":"warning",
            "spacing":"Medium","separator":True,
            "items":[{
                "type":"TextBlock",
                "text":"  ·  ".join(alertas_txt),
                "size":"Small","wrap":True,"weight":"Bolder"
            }]
        })

    # ── NOTA FRUSOL ───────────────────────────────────────────
    body.append({
        "type":"TextBlock",
        "text":"ℹ️  Frusol 1/2 comparten turno solo en sábados, domingo y feriados. Lun–Vie ambos deben registrar.",
        "isSubtle":True,"size":"Small","wrap":True,"separator":True,"spacing":"Medium"
    })

    return {
        "type": "message",
        "attachments": [{
            "contentType": "application/vnd.microsoft.card.adaptive",
            "content": {
                "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
                "type": "AdaptiveCard",
                "version": "1.5",
                "body": body,
            }
        }]
    }


    hoy_str = r["hoy"].strftime("%d/%m/%Y")
    ini_str = r["inicio"].strftime("%d/%m/%Y")
    pct     = round(r["total_activos"] / r["total_base"] * 100, 1) if r["total_base"] else 0
    bd_txt  = "BD actualizada ●" if bd_ok else "Excel existente ○"
    dias    = r["dias_semana"]

    # Color del encabezado según estado
    hay_rojos = r["total_sin_reg"] > 0 and not r["es_domingo"]

    # ── Resumen por supervisor (FactSet) ──────────────────────
    facts_sup = []
    sup_dict  = {}
    for f in r["filas_pivot"]:
        sup = f["Supervisores"]
        if sup not in sup_dict:
            sup_dict[sup] = {"activos": 0, "rojos": 0, "total": 0, "fundos": set()}
        sup_dict[sup]["total"] += 1
        sup_dict[sup]["fundos"].add(f["Fundo"])
        if f["registro_semana"]:
            sup_dict[sup]["activos"] += 1
        if f["marcar_rojo"]:
            sup_dict[sup]["rojos"] += 1

    for sup, d in sup_dict.items():
        estado = f"⚠ {d['rojos']} sin registro" if d["rojos"] > 0 else "✓ Completo"
        facts_sup.append({
            "title": sup,
            "value": f"{d['activos']}/{d['total']} activos  ·  {estado}"
        })

    # ── Colaboradores sin registro ────────────────────────────
    rojos = [f for f in r["filas_pivot"] if f["marcar_rojo"]]
    facts_rojos = []
    for f in rojos:
        facts_rojos.append({
            "title": f["Fundo"],
            "value": f["Supervisores"] if f["Supervisores"] != "—" else "Sin supervisor"
        })

    # ── Actividades sin destino ───────────────────────────────
    sd_det = r.get("sin_destino_detalle", pd.DataFrame())
    sa_det = r.get("sin_actividad_detalle", pd.DataFrame())
    n_sd = len(sd_det)
    n_sa = len(sa_det)

    # ── Días de la semana como texto ─────────────────────────
    dias_str = " · ".join(
        f"{DIAS_ES[d.weekday()][:3]} {d.strftime('%d/%m')}"
        + (" ★" if r["es_descanso_dia"].get(d) and d.weekday() not in (5,6) else "")
        for d in dias
    )

    # ── Construir body de la tarjeta ─────────────────────────
    body = []

    # Cabecera con color de fondo según estado
    header_style = "attention" if hay_rojos else "good"
    body.append({
        "type": "Container",
        "style": header_style,
        "bleed": True,
        "items": [
            {
                "type": "ColumnSet",
                "columns": [
                    {
                        "type": "Column", "width": "stretch",
                        "items": [{
                            "type": "TextBlock",
                            "text": "Reporte Diario — Digiproy",
                            "weight": "Bolder", "size": "Medium",
                            "color": "Dark", "wrap": True
                        }, {
                            "type": "TextBlock",
                            "text": "Mantenimiento de Riego · Camposol S.A.",
                            "size": "Small", "color": "Dark",
                            "isSubtle": True, "wrap": True, "spacing": "None"
                        }]
                    },
                    {
                        "type": "Column", "width": "auto",
                        "items": [{
                            "type": "TextBlock",
                            "text": hoy_str,
                            "weight": "Bolder", "color": "Dark",
                            "horizontalAlignment": "Right"
                        }, {
                            "type": "TextBlock",
                            "text": bd_txt,
                            "size": "Small", "color": "Dark",
                            "isSubtle": True, "horizontalAlignment": "Right",
                            "spacing": "None"
                        }]
                    }
                ]
            }
        ]
    })

    # Periodo y días
    body.append({
        "type": "TextBlock",
        "text": f"📅 {ini_str} → {hoy_str}",
        "isSubtle": True, "size": "Small", "wrap": True, "spacing": "Medium"
    })
    body.append({
        "type": "TextBlock",
        "text": dias_str,
        "isSubtle": True, "size": "Small", "wrap": True, "spacing": "None",
        "fontType": "Monospace"
    })

    # Métricas rápidas
    pct_color = "Good" if pct >= 80 else "Warning" if pct >= 50 else "Attention"
    body.append({
        "type": "ColumnSet",
        "separator": True,
        "spacing": "Medium",
        "columns": [
            {
                "type": "Column", "width": "stretch",
                "style": "emphasis",
                "items": [{
                    "type": "TextBlock",
                    "text": f"{r['total_activos']}/{r['total_base']}",
                    "weight": "Bolder", "size": "ExtraLarge",
                    "horizontalAlignment": "Center"
                }, {
                    "type": "TextBlock",
                    "text": "ACTIVOS",
                    "size": "Small", "isSubtle": True,
                    "horizontalAlignment": "Center", "spacing": "None"
                }]
            },
            {
                "type": "Column", "width": "stretch",
                "style": "attention" if hay_rojos else "good",
                "items": [{
                    "type": "TextBlock",
                    "text": str(r["total_sin_reg"]),
                    "weight": "Bolder", "size": "ExtraLarge",
                    "color": "Dark", "horizontalAlignment": "Center"
                }, {
                    "type": "TextBlock",
                    "text": "SIN REGISTRO",
                    "size": "Small", "color": "Dark", "isSubtle": True,
                    "horizontalAlignment": "Center", "spacing": "None"
                }]
            },
            {
                "type": "Column", "width": "stretch",
                "style": "emphasis",
                "items": [{
                    "type": "TextBlock",
                    "text": f"{pct}%",
                    "weight": "Bolder", "size": "ExtraLarge",
                    "color": pct_color, "horizontalAlignment": "Center"
                }, {
                    "type": "TextBlock",
                    "text": "COBERTURA",
                    "size": "Small", "isSubtle": True,
                    "horizontalAlignment": "Center", "spacing": "None"
                }]
            }
        ]
    })

    # Por supervisor
    body.append({
        "type": "TextBlock",
        "text": "👥 Por Supervisor",
        "weight": "Bolder", "separator": True, "spacing": "Medium"
    })
    body.append({
        "type": "FactSet",
        "facts": facts_sup,
        "spacing": "Small"
    })

    # Sin registro
    if rojos and not r["es_domingo"]:
        body.append({
            "type": "Container",
            "style": "attention",
            "spacing": "Medium",
            "separator": True,
            "items": [{
                "type": "TextBlock",
                "text": f"⚠ Sin registro esta semana ({len(rojos)})",
                "weight": "Bolder", "color": "Dark", "size": "Small"
            }]
        })
        body.append({
            "type": "FactSet",
            "facts": facts_rojos,
            "spacing": "Small"
        })
    elif r["es_domingo"]:
        body.append({
            "type": "TextBlock",
            "text": "📅 Hoy es domingo — sin ausencias.",
            "isSubtle": True, "wrap": True, "separator": True, "spacing": "Medium"
        })
    else:
        body.append({
            "type": "TextBlock",
            "text": "✓ Todos los colaboradores registraron esta semana.",
            "color": "Good", "wrap": True, "separator": True, "spacing": "Medium"
        })

    # Alertas sin destino / sin actividad
    alertas = []
    if n_sd > 0:
        alertas.append(f"⚠ {n_sd} actividad(es) sin destino asignado")
    if n_sa > 0:
        alertas.append(f"⚠ {n_sa} registro(s) sin actividad asignada")
    if alertas:
        body.append({
            "type": "Container",
            "style": "warning",
            "spacing": "Medium",
            "separator": True,
            "items": [{
                "type": "TextBlock",
                "text": "  ·  ".join(alertas),
                "size": "Small", "wrap": True, "weight": "Bolder"
            }]
        })

    # Nota Frusol
    body.append({
        "type": "TextBlock",
        "text": "ℹ Frusol 1/2 comparten turno solo en sábados y feriados.",
        "isSubtle": True, "size": "Small", "wrap": True,
        "separator": True, "spacing": "Small"
    })

    return {
        "type": "message",
        "attachments": [{
            "contentType": "application/vnd.microsoft.card.adaptive",
            "content": {
                "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
                "type": "AdaptiveCard",
                "version": "1.5",
                "body": body,
            }
        }]
    }


# ══════════════════════════════════════════════════════════════
#  PASO 6 — ENVÍO
# ══════════════════════════════════════════════════════════════


def guardar_correo_eml(html: str, asunto: str, ruta_eml: str) -> bool:
    """
    Guarda el mensaje como .eml estándar RFC 822 (multipart/alternative).
    Compatible con Outlook, Thunderbird, Apple Mail y cualquier cliente de correo.
    No requiere COM ni Outlook instalado — funciona siempre.
    """
    try:
        from email.mime.multipart import MIMEMultipart
        from email.mime.text import MIMEText
        from email.utils import formatdate

        plain = (
            "Reporte Diario — Actividades Digiproy\n"
            "Mantenimiento de Riego · Camposol S.A.\n\n"
            "Este correo contiene formato HTML. "
            "Por favor ábralo en un cliente compatible.\n"
        )

        eml = MIMEMultipart("alternative")
        eml["Subject"]      = asunto
        eml["To"]           = "; ".join(DESTINATARIOS_EMAIL)
        eml["Date"]         = formatdate(localtime=True)
        eml["MIME-Version"] = "1.0"
        eml["X-Mailer"]     = "Digiproy Report Generator"

        eml.attach(MIMEText(plain, "plain", "utf-8"))
        eml.attach(MIMEText(html,  "html",  "utf-8"))  # html al final = preferido

        ap = os.path.abspath(ruta_eml)
        os.makedirs(os.path.dirname(ap), exist_ok=True)
        with open(ap, "w", encoding="utf-8") as f:
            f.write(eml.as_string())
        return True
    except Exception as e:
        print(f"    ⚠️  No se pudo guardar correo .eml: {e}")
        return False


def enviar_outlook_eml_archivo(ruta_eml: str) -> bool:
    """
    Envía un .eml ya guardado abriendo el archivo en Outlook via COM.
    Outlook puede abrir .eml directamente con Session.OpenSharedItem.
    """
    print("    🔒 Esperando turno para usar Outlook...")
    _adquirir_lock_outlook()
    print("    🟢 Lock adquirido — enviando correo (.eml)...")
    try:
        try:
            outlook = win32com.client.GetActiveObject("Outlook.Application")
        except Exception:
            outlook = win32com.client.Dispatch("Outlook.Application")
        mail = outlook.Session.OpenSharedItem(os.path.abspath(ruta_eml))
        mail.Send()
        print("    ✅ Correo Outlook enviado (desde .eml).")
        return True
    except Exception as e:
        print(f"    ❌ Error Outlook: {e}")
        return False
    finally:
        _liberar_lock_outlook()
        print("    🔓 Lock liberado.")


def enviar_outlook(html, asunto):
    """
    Envía correo via Outlook COM (solo si main() lo invoca: DIGIPROY_ENVIAR_OUTLOOK=1).
    Lock global + GetActiveObject, si no Dispatch.
    """
    print("    🔒 Esperando turno para usar Outlook...")
    _adquirir_lock_outlook()
    print("    🟢 Lock adquirido — enviando correo...")
    try:
        try:
            outlook = win32com.client.GetActiveObject("Outlook.Application")
        except Exception:
            outlook = win32com.client.Dispatch("Outlook.Application")
        mail = outlook.CreateItem(0)
        try:
            mail.BodyFormat = win32com.client.constants.olFormatHTML
        except Exception:
            mail.BodyFormat = 2
        mail.Subject = asunto
        mail.HTMLBody = html
        mail.To = "; ".join(DESTINATARIOS_EMAIL)
        try:
            mail.Recipients.ResolveAll()
        except Exception:
            pass
        mail.Send()
        print("    ✅ Correo Outlook enviado.")
    except Exception as e:
        print(f"    ❌ Error Outlook: {e}")
    finally:
        _liberar_lock_outlook()
        print("    🔓 Lock liberado.")


def enviar_teams(payload):
    try:
        resp = requests.post(
            TEAMS_WEBHOOK_URL,
            data=json.dumps(payload),
            headers={"Content-Type":"application/json"},
            timeout=15,
        )
        if resp.status_code in (200, 202):
            print("    ✅ Mensaje Teams enviado.")
        else:
            print(f"    ❌ Teams respondió {resp.status_code}: {resp.text}")
    except Exception as e:
        print(f"    ❌ Error Teams: {e}")

# ══════════════════════════════════════════════════════════════
#  MAIN
# ══════════════════════════════════════════════════════════════

def main():
    t0 = datetime.now()
    sep = "═" * 55
    print(f"\n{sep}\n  Reporte Digiproy v3 — {t0:%Y-%m-%d %H:%M}\n{sep}")

    bd_ok       = False
    df_digiproy = None
    df_usuarios = None

    # ── 1. Actualizar desde BD ──────────────────────────────
    print("\n[1/4] Conectando a Azure SQL...")
    try:
        conn = conectar_bd()
        print("  Conexión exitosa.")

        print("\n[2/4] Extrayendo y transformando datos...")
        df_raw      = extraer_tabla_raw(conn)
        df_usuarios = extraer_usuarios(conn)
        conn.close()

        df_digiproy = transformar_datos(df_raw, df_usuarios)

        print("\n[3/4] Escribiendo Excel actualizado...")
        actualizar_excel(df_digiproy, df_usuarios)
        bd_ok = True

    except Exception as e:
        print(f"  ⚠️ No se pudo actualizar desde BD: {e}")
        print("  Usando datos existentes del Excel...")

    # ── 2. Leer Excel (si no se actualizó) ──────────────────
    if df_digiproy is None or len(df_digiproy) == 0:
        print("\n[2/4] Leyendo Excel existente...")
        if not os.path.exists(EXCEL_PATH):
            print(f"  ❌ Excel no encontrado:\n  {EXCEL_PATH}")
            sys.exit(1)
        df_digiproy = pd.read_excel(EXCEL_PATH, sheet_name="Digiproy")
        print(f"  Filas leídas: {len(df_digiproy):,}")

        # ── Normalizar strings nulos que el Excel pudo haber guardado ──
        # Cuando pandas escribe/lee NaN como texto puede quedar "nan"/"None".
        # Esto haría que .isna() falle en construir_reporte() y se pierdan alertas.
        _NULL_STRS = {"none", "nan", "nat", "", "0"}
        for _col in ["Destino", "Actividad", "EtapaSistema", "PEP_CECO"]:
            if _col in df_digiproy.columns:
                df_digiproy[_col] = df_digiproy[_col].apply(
                    lambda v: None if (v is None or str(v).strip().lower() in _NULL_STRS) else v
                )

        # Recalcular ConteoActividad si no existe o está vacía
        if "ConteoActividad" not in df_digiproy.columns or df_digiproy["ConteoActividad"].isna().all():
            print("  Calculando ConteoActividad...")
            df_digiproy = calcular_conteo_actividades(df_digiproy)

        # Si ClaseActividad/Criticidad no existen o están vacías
        clase_vacia = "ClaseActividad" not in df_digiproy.columns or df_digiproy["ClaseActividad"].isna().all()
        crit_vacia  = "Criticidad"      not in df_digiproy.columns or df_digiproy["Criticidad"].isna().all()
        if clase_vacia or crit_vacia:
            print("  ClaseActividad/Criticidad vacías — cruzando con hoja 'Clase Actividad'...")
            df_digiproy = join_clase_actividad(df_digiproy)

        # Si SemanaCalendario/AnioCalendario no existen o están vacías
        sem_vacia  = "SemanaCalendario" not in df_digiproy.columns or df_digiproy["SemanaCalendario"].isna().all()
        anio_vacio = "AnioCalendario"   not in df_digiproy.columns or df_digiproy["AnioCalendario"].isna().all()
        if sem_vacia or anio_vacio:
            print("  SemanaCalendario/AnioCalendario vacíos — cruzando con hoja 'Calendario'...")
            df_digiproy = join_calendario(df_digiproy)

        # Si FND no existe o está vacía, cruzar con hoja Equipo por Destino
        fnd_vacia = "FND" not in df_digiproy.columns or df_digiproy["FND"].isna().all()
        if fnd_vacia:
            print("  FND vacía — cruzando con hoja 'Equipo'...")
            df_digiproy = join_equipo(df_digiproy)

        # Si Supervisores/Fundo están vacíos, hacer JOIN con hoja Usuario
        sup_vacio = df_digiproy["Supervisores"].isna().all() if "Supervisores" in df_digiproy.columns else True
        fnd_vacio = df_digiproy["Fundo"].isna().all()       if "Fundo"        in df_digiproy.columns else True
        if sup_vacio or fnd_vacio:
            print("  Supervisores/Fundo vacíos — cruzando con hoja Usuario...")
            try:
                du = pd.read_excel(EXCEL_PATH, sheet_name="Usuario")
                col_cod = next((c for c in du.columns if c.upper() == "CODIGO"), None)
                col_sup = next((c for c in du.columns if "SUPERVIS" in c.upper()), None)
                col_fnd = next((c for c in du.columns if "FUNDO"    in c.upper()), None)
                if col_cod and col_sup and col_fnd:
                    du = du[[col_cod, col_sup, col_fnd]].copy()
                    du.columns = ["CODIGO", "Supervisores", "Fundo"]
                    du["CODIGO"] = du["CODIGO"].astype(str)
                    df_digiproy["usuario"] = df_digiproy["usuario"].astype(str)
                    df_digiproy.drop(columns=["Supervisores","Fundo"], inplace=True, errors="ignore")
                    df_digiproy = df_digiproy.merge(du, left_on="usuario", right_on="CODIGO", how="left")
                    df_digiproy.drop(columns=["CODIGO"], inplace=True, errors="ignore")
                    print(f"  JOIN con hoja Usuario aplicado — {du.shape[0]} registros de usuarios.")
            except Exception as e:
                print(f"  No se pudo cruzar con hoja Usuario: {e}")

    # ── 3. Generar reporte ───────────────────────────────────
    print("\n[3/4] Construyendo reporte de los últimos 9 días...")
    r     = construir_reporte(df_digiproy)
    sin_n = r["total_sin_reg"]
    es_dom = r["es_domingo"]

    asunto = f"⚠️ Reporte de Actividades - Digiproy"

    # ── 4. Enviar ────────────────────────────────────────────
    print("\n[4/4] Enviando notificaciones...")
    html_correo = formato_html_outlook(r, bd_ok)
    _informes = os.path.join(SCRIPT_DIR, "Informes")
    os.makedirs(_informes, exist_ok=True)
    _html_path = os.path.join(_informes, DIGIPROY_CORREO_HTML)
    try:
        with open(_html_path, "w", encoding="utf-8") as _hf:
            _hf.write(html_correo)
        print(f"    📄 HTML vista guardado: Informes/{DIGIPROY_CORREO_HTML} (no aparece en bandeja)")
    except Exception as _hex:
        print(f"    ⚠️ No se pudo guardar {DIGIPROY_CORREO_HTML}: {_hex}")

    ok_eml = False
    _ruta_eml = os.path.join(_informes, "digiproy_correo.eml")
    # Eliminar .eml anteriores para que siempre quede solo el más reciente
    try:
        for _old_eml in os.listdir(_informes):
            if _old_eml.endswith(".eml"):
                try:
                    os.remove(os.path.join(_informes, _old_eml))
                except OSError:
                    pass
    except OSError:
        pass
    if guardar_correo_eml(html_correo, asunto, _ruta_eml):
        ok_eml = True
        print(f"    📧 Correo listo (.eml) para el panel: {os.path.basename(_ruta_eml)}")
    else:
        print("    ℹ️  Sin .eml: reintente o defina DIGIPROY_ENVIAR_OUTLOOK=1 para envío directo.")

    try:
        _meta_path = os.path.join(_informes, "digiproy_mail_ultimo.json")
        with open(_meta_path, "w", encoding="utf-8") as _mf:
            json.dump(
                {
                    "updated_at": datetime.now().isoformat(timespec="seconds"),
                    "to": "; ".join(DESTINATARIOS_EMAIL),
                    "cc": "",
                    "subject": asunto,
                },
                _mf,
                ensure_ascii=False,
                indent=2,
            )
        print(f"    📧 Meta correo guardada: Informes/digiproy_mail_ultimo.json (relleno Para / Cc / Asunto en el panel)")
    except Exception as _mex:
        print(f"    ⚠️ No se pudo guardar digiproy_mail_ultimo.json: {_mex}")

    _env_outlook = os.environ.get("DIGIPROY_ENVIAR_OUTLOOK", "").strip().lower()
    if _env_outlook in ("1", "true", "yes", "on", "si", "sí"):
        if ok_eml and os.path.isfile(_ruta_eml):
            if enviar_outlook_eml_archivo(_ruta_eml):
                try:
                    os.remove(_ruta_eml)
                    print("    📭 .eml eliminado tras envío automático.")
                except OSError as _ux:
                    print(f"    ⚠️  No se pudo eliminar .eml: {_ux}")
        else:
            enviar_outlook(html_correo, asunto)
    else:
        print(
            "    ℹ️  Outlook: no envío automático. En el panel «Informes» abra el .eml y envíe, "
            "o defina DIGIPROY_ENVIAR_OUTLOOK=1."
        )
    _env_teams = os.environ.get("DIGIPROY_ENVIAR_TEAMS", "").strip().lower()
    if _env_teams in ("1", "true", "yes", "on", "si", "sí"):
        enviar_teams(formato_teams(r, bd_ok))
    else:
        print(
            "    ℹ️  Teams: envío desactivado por defecto. "
            "Defina DIGIPROY_ENVIAR_TEAMS=1 para reactivar el webhook."
        )

    secs = (datetime.now() - t0).seconds
    print(f"\n{sep}")
    print(f"  {'✅ BD actualizada' if bd_ok else '⚠️ Datos del Excel existente'}")
    print(f"  Registros 7d: {r['total_registros_7d']} | Sin registro: {sin_n} | Cobertura: {round(r['total_activos']/r['total_base']*100,1) if r['total_base'] else 0}%")
    print(f"  Tiempo total: {secs}s")
    print(f"{sep}\n")


if __name__ == "__main__":
    main()