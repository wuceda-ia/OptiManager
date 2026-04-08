# -*- coding: utf-8 -*-
"""Autenticación: bcrypt (preferido) y compatibilidad con SHA-256 legado."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import bcrypt

_USERS_FILE = Path(__file__).parent / "users.json"


def _load_users() -> list[dict]:
    with open(_USERS_FILE, encoding="utf-8") as f:
        return json.load(f)["users"]


def _save_users(users: list[dict]) -> None:
    data = {"users": users}
    _USERS_FILE.write_text(
        json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8"
    )


def _hash_bcrypt(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("ascii")


def _verify_password(password: str, stored: str) -> bool:
    s = (stored or "").strip()
    if s.startswith("$2"):
        try:
            return bcrypt.checkpw(password.encode("utf-8"), s.encode("ascii"))
        except (ValueError, TypeError):
            return False
    return hashlib.sha256(password.encode("utf-8")).hexdigest() == s.lower()


def _upgrade_to_bcrypt(username: str, plain_password: str) -> None:
    users = _load_users()
    for u in users:
        if u["username"].lower() == username.strip().lower():
            h = u.get("password_hash", "")
            if isinstance(h, str) and h.startswith("$2"):
                return
            u["password_hash"] = _hash_bcrypt(plain_password)
            _save_users(users)
            return


def check_login(username: str, password: str) -> dict | None:
    """Devuelve el usuario si las credenciales son correctas, None si no."""
    users = _load_users()
    for u in users:
        if u["username"].lower() != username.strip().lower():
            continue
        if not u.get("active", True):
            return None
        if not _verify_password(password, u["password_hash"]):
            return None
        h = u.get("password_hash", "")
        if isinstance(h, str) and not h.startswith("$2"):
            _upgrade_to_bcrypt(u["username"], password)
        return u
    return None


def get_user(username: str) -> dict | None:
    """Retorna datos del usuario por username."""
    users = _load_users()
    for u in users:
        if u["username"].lower() == username.lower():
            return u
    return None


def logout(st) -> None:  # noqa: ANN001
    """Limpia el estado de sesión."""
    for key in ("authenticated", "user"):
        st.session_state.pop(key, None)
