# -*- coding: utf-8 -*-
"""Cookie de sesión (evita token en la URL). Compartido entre login y logout."""
from __future__ import annotations

import streamlit as st

SESSION_COOKIE_NAME = "msaas_session"
_COOKIE_MANAGER_KEY = "mantenimiento_saas_cm_v1"


def session_cookie_manager():
    """Una sola instancia por ejecución del script (evita claves duplicadas).

    CookieManager usa un widget interno; conviene no crear varias instancias
    con la misma `key` en la misma corrida. La `key` es fija para que, tras
    F5, el mismo componente vuelva a leer `document.cookie` de forma coherente.
    """
    cached = st.session_state.get("_msaas_cookie_manager")
    if cached is not None:
        return cached

    from extra_streamlit_components import CookieManager

    cm = CookieManager(key=_COOKIE_MANAGER_KEY)
    st.session_state["_msaas_cookie_manager"] = cm
    return cm


def clear_cookie_manager_cache() -> None:
    """Tras logout, permitir reubicar el componente limpio si hace falta."""
    st.session_state.pop("_msaas_cookie_manager", None)
