# -*- coding: utf-8 -*-
"""
Persistencia local de aprobaciones VB de calibración (mismo JSON que Streamlit).

Archivo: <raíz del repo>/signatures/aprobaciones_calibracion.json
Estructura: { "usuario": { "fundo__parcela__fc__YYYY-MM-DD": { "supervisor", "firma_b64?" } } }
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from mantenimiento_saas.config import get_project_root

_SIGS_DIR = get_project_root() / "signatures"
_DB_PATH = _SIGS_DIR / "aprobaciones_calibracion.json"


def _ensure_dir() -> None:
    _SIGS_DIR.mkdir(parents=True, exist_ok=True)


def _read_all() -> dict[str, Any]:
    if not _DB_PATH.exists():
        return {}
    try:
        raw = json.loads(_DB_PATH.read_text(encoding="utf-8"))
        return raw if isinstance(raw, dict) else {}
    except Exception:
        return {}


def _write_all(data: dict[str, Any]) -> None:
    _ensure_dir()
    _DB_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def build_rec_id(fundo: str, parcela: str, fc_serie: str, fecha: str) -> str:
    """Misma clave que _calibracion_rec_id_from_row en riego_formatos_page."""
    d = (fecha or "").strip()[:10]
    return f"{fundo}__{parcela}__{fc_serie}__{d}"


def get_aprobaciones_for_user(username: str) -> dict[str, dict[str, Any]]:
    data = _read_all()
    u = data.get(username, {})
    return u if isinstance(u, dict) else {}


def public_aprobacion_meta(entry: Any) -> dict[str, Any]:
    """Metadatos para listados (sin enviar la firma base64 completa)."""
    if not isinstance(entry, dict):
        return {"supervisor": "", "con_firma": False}
    return {
        "supervisor": str(entry.get("supervisor") or "")[:240],
        "con_firma": bool(entry.get("firma_b64")),
    }


def set_aprobacion(
    username: str,
    *,
    fundo: str,
    parcela: str,
    fc_serie: str,
    fecha: str,
    supervisor: str,
    firma_supervisor: str | None,
) -> str:
    rec_id = build_rec_id(fundo, parcela, fc_serie, fecha)
    all_u = _read_all()
    user_map = all_u.get(username, {})
    if not isinstance(user_map, dict):
        user_map = {}

    entry: dict[str, Any] = {"supervisor": (supervisor or "").strip()[:240]}
    if firma_supervisor and str(firma_supervisor).strip():
        entry["firma_b64"] = "".join(str(firma_supervisor).split())

    user_map[rec_id] = entry
    all_u[username] = user_map
    _write_all(all_u)
    return rec_id
