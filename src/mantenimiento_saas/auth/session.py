# -*- coding: utf-8 -*-
"""
Persistencia de sesión en disco.
Token aleatorio firmado con HMAC-SHA256; expira a las 24 horas.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import time
from pathlib import Path

from mantenimiento_saas.config import get_session_signing_secret

_SESSIONS_FILE = Path(__file__).parent / "sessions.json"
SESSION_TTL_SECONDS = 86_400  # 24 horas (cookie + entrada en disco)
_TTL_SECONDS = SESSION_TTL_SECONDS


def _load() -> dict:
    if _SESSIONS_FILE.exists():
        try:
            return json.loads(_SESSIONS_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}


def _save(data: dict) -> None:
    _SESSIONS_FILE.write_text(
        json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8"
    )


def _sign(token: str) -> str:
    secret = get_session_signing_secret().encode("utf-8")
    return hmac.new(secret, token.encode("utf-8"), hashlib.sha256).hexdigest()


def create_session(user: dict) -> str:
    """Crea y persiste una sesión. Devuelve el token."""
    token = secrets.token_hex(20)
    sig = _sign(token)
    entry = {
        "username": user["username"],
        "name": user["name"],
        "role": user["role"],
        "expires": time.time() + _TTL_SECONDS,
        "sig": sig,
    }
    sessions = _load()
    sessions = {k: v for k, v in sessions.items() if v["expires"] > time.time()}
    sessions[token] = entry
    _save(sessions)
    return token


def validate_session(token: str) -> dict | None:
    """Valida un token. Devuelve el dict de usuario o None si expiró/inválido."""
    if not token:
        return None
    sessions = _load()
    entry = sessions.get(token)
    if not entry:
        return None
    if entry["expires"] < time.time():
        sessions.pop(token, None)
        _save(sessions)
        return None
    expected = _sign(token)
    stored = entry.get("sig") or ""
    if len(stored) != len(expected):
        return None
    if not hmac.compare_digest(stored, expected):
        return None
    return {
        "username": entry["username"],
        "name": entry["name"],
        "role": entry["role"],
    }


def delete_session(token: str) -> None:
    """Elimina la sesión (logout)."""
    sessions = _load()
    sessions.pop(token, None)
    _save(sessions)
