# -*- coding: utf-8 -*-
"""
Persistencia de conexión DigiProy por usuario para consumo en API React.

Archivo: <raíz_repo>/signatures/digiproy_connections.json
Estructura:
{
  "usuario1": {"sql_host": "...", "sql_user": "...", "sql_pass": "...", "sql_db": "..."}
}
"""
from __future__ import annotations

import json
from typing import Any

from mantenimiento_saas.config import get_project_root

_DB_PATH = get_project_root() / "signatures" / "digiproy_connections.json"


def _read_all() -> dict[str, Any]:
    if not _DB_PATH.exists():
        return {}
    try:
        raw = json.loads(_DB_PATH.read_text(encoding="utf-8"))
        return raw if isinstance(raw, dict) else {}
    except Exception:
        return {}


def _write_all(data: dict[str, Any]) -> None:
    _DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    _DB_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def _clean(cfg: dict[str, Any]) -> dict[str, str]:
    return {
        "sql_host": str(cfg.get("sql_host") or "").strip(),
        "sql_user": str(cfg.get("sql_user") or "").strip(),
        "sql_pass": str(cfg.get("sql_pass") or "").strip(),
        "sql_db": str(cfg.get("sql_db") or "").strip(),
    }


def get_user_connection(username: str) -> dict[str, str]:
    row = _read_all().get(username, {})
    return _clean(row if isinstance(row, dict) else {})


def get_user_connection_public(username: str) -> dict[str, Any]:
    cfg = get_user_connection(username)
    return {
        "configured": bool(cfg["sql_host"] and cfg["sql_user"] and cfg["sql_db"]),
        "sql_host": cfg["sql_host"],
        "sql_user": cfg["sql_user"],
        "sql_db": cfg["sql_db"],
        "has_password": bool(cfg["sql_pass"]),
    }


def set_user_connection(username: str, *, sql_host: str, sql_user: str, sql_pass: str, sql_db: str) -> None:
    data = _read_all()
    data[username] = _clean(
        {
            "sql_host": sql_host,
            "sql_user": sql_user,
            "sql_pass": sql_pass,
            "sql_db": sql_db,
        }
    )
    _write_all(data)

