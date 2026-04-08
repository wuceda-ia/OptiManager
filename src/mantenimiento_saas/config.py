# -*- coding: utf-8 -*-
"""Configuración del producto (rutas, variables de entorno)."""
from __future__ import annotations

import os
import secrets
from pathlib import Path

# Paquete: src/mantenimiento_saas/
PACKAGE_ROOT = Path(__file__).resolve().parent
# Repositorio (carpeta que contiene src/, data/, app.py)
PROJECT_ROOT = PACKAGE_ROOT.parent.parent


def get_project_root() -> Path:
    return PROJECT_ROOT


def get_data_dir() -> Path:
    custom = os.environ.get("MANTENIMIENTO_DATA_DIR", "").strip()
    if custom:
        return Path(custom).expanduser().resolve()
    return PROJECT_ROOT / "data"


def get_data_search_roots() -> list[Path]:
    """Orden: carpeta de datos dedicada, luego raíz del repo (compatibilidad)."""
    seen: set[Path] = set()
    out: list[Path] = []
    for p in (get_data_dir(), PROJECT_ROOT):
        try:
            r = p.resolve()
        except OSError:
            continue
        if r not in seen:
            seen.add(r)
            out.append(r)
    return out


def get_meta_pct() -> float:
    """Meta operativa de cumplimiento (%), configurable por entorno."""
    raw = os.environ.get("MANTENIMIENTO_META_PCT", "90").strip()
    try:
        return float(raw.replace(",", "."))
    except ValueError:
        return 40.0


def get_msaas_api_url() -> str:
    """URL base de la API (FastAPI) para iframe React y JSON. Sin barra final."""
    raw = os.environ.get("MSAAS_API_URL", "http://127.0.0.1:8000").strip().rstrip("/")
    return raw or "http://127.0.0.1:8000"


def use_react_calib_embed() -> bool:
    """
    Si es True y la API responde, la página de calibración embebe la tabla React
    dentro del mismo Streamlit (iframe → /ui-calib/).
    Desactivar: MSAAS_REACT_CALIB_EMBED=0
    """
    v = os.environ.get("MSAAS_REACT_CALIB_EMBED", "1").strip().lower()
    return v not in ("0", "false", "no", "off")


def get_session_signing_secret() -> str:
    """
    Secreto para firmar tokens de sesión en disco.
    Orden: variable de entorno → archivo `.mantenimiento_session_secret` en la raíz
    del proyecto (se crea al vuelo). Así al copiar la carpeta a otra laptop las
    sesiones guardadas siguen válidas si va el mismo archivo.
    """
    env = os.environ.get("MANTENIMIENTO_SESSION_SECRET", "").strip()
    if env:
        return env
    path = PROJECT_ROOT / ".mantenimiento_session_secret"
    if path.is_file():
        return path.read_text(encoding="utf-8").strip()
    raw = secrets.token_hex(32)
    path.write_text(raw + "\n", encoding="utf-8")
    return raw
