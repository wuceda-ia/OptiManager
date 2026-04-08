# -*- coding: utf-8 -*-
"""Página de login — sesión persistente vía cookie (sin token en la URL)."""
from __future__ import annotations

import streamlit as st

from mantenimiento_saas.auth import check_login
from mantenimiento_saas.auth.session import (
    SESSION_TTL_SECONDS,
    create_session,
    delete_session,
    validate_session,
)
from mantenimiento_saas.ui.session_cookie import (
    SESSION_COOKIE_NAME,
    clear_cookie_manager_cache,
    session_cookie_manager,
)

# Parámetro URL antiguo (se elimina al cargar para no dejar enlaces con token)
_LEGACY_URL_TOKEN = "_s"
_PENDING_KEY = "_msaas_pending_session"
_BOOT_MAX = 2


def _restore_session(cm) -> bool:  # noqa: ANN001
    if st.session_state.get("authenticated"):
        return True

    token = cm.get(SESSION_COOKIE_NAME)
    if not token:
        all_c = cm.get_all(key="restore_ga")
        token = all_c.get(SESSION_COOKIE_NAME) if isinstance(all_c, dict) else None
    if not token:
        return False
    token = str(token).strip()
    user = validate_session(token)
    if user:
        st.session_state["authenticated"] = True
        st.session_state["user"] = user
        st.session_state["session_token"] = token
        return True
    cm.delete(SESSION_COOKIE_NAME, key="del_invalid")
    return False


def _apply_pending_cookie(cm) -> bool:  # noqa: ANN001
    """Escribe cookie fuera del `st.form` (más fiable que set dentro del submit)."""
    pending = st.session_state.pop(_PENDING_KEY, None)
    if not pending:
        return False
    token = pending.get("token")
    user = pending.get("user")
    if not token or not user:
        return False
    cm.set(
        SESSION_COOKIE_NAME,
        token,
        key="set_session_outside_form",
        max_age=float(SESSION_TTL_SECONDS),
        same_site="lax",
    )
    st.session_state["authenticated"] = True
    st.session_state["user"] = user
    st.session_state["session_token"] = token
    st.rerun()
    return True


def logout_with_cookie(st_obj) -> None:  # noqa: ANN001
    """Logout: elimina sesión en servidor y cookie del navegador."""
    token = st_obj.session_state.pop("session_token", None)
    if token:
        delete_session(token)
    try:
        session_cookie_manager().delete(SESSION_COOKIE_NAME, key="logout_del")
    except Exception:
        pass
    st_obj.session_state.pop("authenticated", None)
    st_obj.session_state.pop("user", None)
    st_obj.session_state.pop(_PENDING_KEY, None)
    st_obj.session_state.pop("_msaas_cookie_boot", None)
    clear_cookie_manager_cache()


_CSS = """
<style>
/* ══ Ocultar chrome de Streamlit ══ */
[data-testid="stSidebar"],
[data-testid="stToolbar"],
[data-testid="stDecoration"],
[data-testid="stStatusWidget"],
[data-testid="stHeader"],
header[data-testid="stHeader"],
footer, header { display:none !important; visibility:hidden !important; height:0 !important; }

html, body { height:100% !important; margin:0; }

/* ══ Animaciones de fondo ══ */
@keyframes bgPan {
  0%   { background-position: 0%   50%; }
  50%  { background-position: 100% 50%; }
  100% { background-position: 0%   50%; }
}
@keyframes orb1 {
  0%,100% { transform: translate(0px,   0px)   scale(1);    }
  33%     { transform: translate(60px, -80px)  scale(1.12); }
  66%     { transform: translate(-40px, 50px)  scale(.92);  }
}
@keyframes orb2 {
  0%,100% { transform: translate(0px,  0px)   scale(1);    }
  40%     { transform: translate(-70px, 60px) scale(1.10); }
  70%     { transform: translate(50px, -40px) scale(.94);  }
}
@keyframes orb3 {
  0%,100% { transform: translate(0px, 0px)    scale(1);    }
  50%     { transform: translate(30px, 70px)  scale(1.08); }
}
@keyframes meshFade {
  0%,100% { opacity:.45; }
  50%     { opacity:.70; }
}

/* ══ Fondo — gradiente verde corporativo animado ══ */
.stApp {
  min-height: 100vh !important;
  background:
    linear-gradient(135deg,
      #022c22 0%, #064e3b 20%, #065f46 40%,
      #047857 60%, #059669 80%, #064e3b 100%)
  !important;
  background-size: 300% 300% !important;
  animation: bgPan 18s ease-in-out infinite !important;
  position: relative !important;
}

/* ══ Orbes de luz flotantes ══ */
.stApp::before {
  content: '';
  position: fixed; inset: 0; z-index: 0; pointer-events: none;

  /* Orbe 1 — grande, arriba-izquierda */
  background:
    radial-gradient(ellipse 520px 520px at 15%  20%,
      rgba(52,211,153,.22) 0%, transparent 65%),

    /* Orbe 2 — mediano, abajo-derecha */
    radial-gradient(ellipse 400px 400px at 85%  80%,
      rgba(16,185,129,.18) 0%, transparent 65%),

    /* Orbe 3 — pequeño, centro-derecha */
    radial-gradient(ellipse 260px 260px at 78%  22%,
      rgba(110,231,183,.14) 0%, transparent 65%),

    /* Orbe 4 — pequeño, abajo-izquierda */
    radial-gradient(ellipse 220px 220px at 18%  82%,
      rgba(167,243,208,.12) 0%, transparent 65%),

    /* Malla de puntos */
    radial-gradient(rgba(255,255,255,.055) 1.2px, transparent 1.2px);

  background-size:
    100% 100%, 100% 100%, 100% 100%, 100% 100%,
    32px 32px;

  animation: meshFade 6s ease-in-out infinite;
}

/* ══ Layout general ══ */
.main { padding: 0 !important; position: relative; z-index: 1; }
.main .block-container {
  padding: 0 !important;
  max-width: 100% !important;
}

/* ══ Centrado vertical del row de columnas ══ */
[data-testid="stHorizontalBlock"] {
  min-height: 100vh !important;
  align-items: center !important;
  gap: 0 !important;
}

/* ══ La columna central ES la tarjeta ══ */
[data-testid="stHorizontalBlock"] > div:nth-child(2)
  > [data-testid="stVerticalBlock"] {
  background: #ffffff !important;
  border-radius: 20px !important;
  overflow: hidden !important;
  box-shadow:
    0 0 0 1px rgba(52,211,153,.15),
    0 28px 72px rgba(0,0,0,.45),
    0 6px 20px  rgba(0,0,0,.20) !important;
  gap: 0 !important;
  padding: 0 !important;
}

/* Quitar padding de todos los hijos directos de la columna-tarjeta */
[data-testid="stHorizontalBlock"] > div:nth-child(2)
  > [data-testid="stVerticalBlock"]
  > div {
  padding: 0 !important;
}

/* ══ Animaciones ══ */
@keyframes cardIn {
  from { opacity:0; transform:translateY(24px) scale(.98); }
  to   { opacity:1; transform:translateY(0)    scale(1);   }
}
@keyframes gradMove {
  0%,100% { background-position: 0%   50%; }
  50%     { background-position: 100% 50%; }
}
@keyframes blink {
  0%,100% { opacity:1; } 50% { opacity:.4; }
}

/* ══ Cabecera verde de la tarjeta ══ */
.lhead {
  background:
    linear-gradient(135deg, #022c22 0%, #065f46 45%, #059669 80%, #34d399 100%);
  background-size: 250% 250%;
  animation: gradMove 9s ease-in-out infinite;
  padding: 32px 36px 26px;
  position: relative; overflow: hidden;
}
/* Reflejo de luz arriba-derecha */
.lhead::before {
  content:'';
  position:absolute; top:-50px; right:-50px;
  width:180px; height:180px; border-radius:50%;
  background:radial-gradient(circle, rgba(167,243,208,.18) 0%, transparent 68%);
  pointer-events:none;
}
/* Línea borde inferior */
.lhead::after {
  content:'';
  position:absolute; bottom:0; left:0; right:0; height:1.5px;
  background:linear-gradient(90deg,
    transparent, rgba(110,231,183,.55) 25%,
    rgba(167,243,208,.85) 50%, rgba(110,231,183,.55) 75%,
    transparent);
}

/* Logo */
.lhead-logo {
  display:flex; align-items:center; gap:14px; margin-bottom:20px;
}
.lhead-icon {
  width:48px; height:48px; border-radius:14px; flex-shrink:0;
  background:rgba(255,255,255,.15);
  backdrop-filter:blur(8px);
  border:1px solid rgba(255,255,255,.22);
  display:flex; align-items:center; justify-content:center;
  font-size:24px;
}
.lhead-name {
  font-family:'Trebuchet MS',sans-serif;
  font-size:15px; font-weight:800; letter-spacing:.06em;
  text-transform:uppercase; color:#fff; line-height:1.15;
}
.lhead-sub {
  font-family:'Trebuchet MS',sans-serif;
  font-size:9px; font-weight:500; letter-spacing:.10em;
  color:rgba(167,243,208,.55); margin-top:3px;
}

/* Chips stats */
.lhead-chips { display:flex; gap:8px; }
.lhead-chip {
  background:rgba(255,255,255,.10);
  border:1px solid rgba(255,255,255,.16);
  border-radius:8px; padding:6px 13px;
  font-family:'Trebuchet MS',sans-serif;
  text-align:center;
}
.lhead-chip-val {
  font-size:14px; font-weight:800; color:#fff; line-height:1.1;
}
.lhead-chip-lbl {
  font-size:8px; font-weight:600; letter-spacing:.10em;
  text-transform:uppercase; color:rgba(167,243,208,.55);
  margin-top:2px;
}

/* ══ Cuerpo del formulario ══ */
.lbody {
  padding: 28px 36px 6px;
  background: #fff;
}
.lbody-title {
  font-family:'Trebuchet MS',sans-serif;
  font-size:20px; font-weight:800; color:#0f172a;
  letter-spacing:-.01em; margin-bottom:4px;
}
.lbody-sub {
  font-family:'Trebuchet MS',sans-serif;
  font-size:12px; color:#64748b; line-height:1.55;
  margin-bottom:0;
}

/* ══ Área del form (padding lateral) ══ */
[data-testid="stForm"] {
  border:none !important; padding: 0 36px !important;
  background:transparent !important;
}
[data-testid="stForm"] [data-testid="stVerticalBlock"] { gap:10px !important; }

/* ══ Labels ══ */
[data-testid="stTextInput"] label p,
[data-testid="stTextInput"] label {
  font-family:'Trebuchet MS',sans-serif !important;
  font-size:9.5px !important; font-weight:700 !important;
  letter-spacing:.11em !important;
  text-transform:uppercase !important;
  color:#64748b !important;
}

/* ══ Input container ══ */
[data-testid="stTextInput"] [data-baseweb="input"],
[data-testid="stTextInput"] [data-baseweb="base-input"] {
  background:#f8fafc !important;
  border:1.5px solid #e2e8f0 !important;
  border-radius:10px !important;
  transition:border-color .2s, box-shadow .2s, background .2s !important;
}
[data-testid="stTextInput"] [data-baseweb="input"]:focus-within,
[data-testid="stTextInput"] [data-baseweb="base-input"]:focus-within {
  background:#fff !important;
  border-color:#059669 !important;
  box-shadow:0 0 0 4px rgba(5,150,105,.10) !important;
}

/* ══ Input texto ══ */
[data-testid="stTextInput"] input {
  font-family:'Trebuchet MS',sans-serif !important;
  font-size:14px !important; color:#0f172a !important;
  background:transparent !important;
  border:none !important; box-shadow:none !important;
  height:44px !important; padding:0 14px !important;
  caret-color:#059669 !important;
}
[data-testid="stTextInput"] input::placeholder { color:#94a3b8 !important; }

/* ══ Botón ══ */
[data-testid="stFormSubmitButton"] { margin-top:4px !important; }
[data-testid="stFormSubmitButton"] > button {
  width:100% !important; height:48px !important;
  background:linear-gradient(135deg, #065f46, #059669, #34d399) !important;
  background-size:200% 100% !important;
  background-position:0% 0 !important;
  color:#fff !important; border:none !important;
  border-radius:10px !important;
  font-family:'Trebuchet MS',sans-serif !important;
  font-size:12px !important; font-weight:700 !important;
  letter-spacing:.10em !important;
  text-transform:uppercase !important;
  box-shadow:0 4px 20px rgba(5,150,105,.28), 0 1px 4px rgba(0,0,0,.08) !important;
  transition:transform .15s, box-shadow .15s, background-position .5s !important;
  cursor:pointer !important;
}
[data-testid="stFormSubmitButton"] > button p {
  color:#fff !important;
  font-family:'Trebuchet MS',sans-serif !important;
  font-size:12px !important;
  font-weight:700 !important;
  letter-spacing:.10em !important;
  text-transform:uppercase !important;
}
[data-testid="stFormSubmitButton"] > button:hover {
  transform:translateY(-2px) !important;
  background-position:100% 0 !important;
  box-shadow:0 8px 28px rgba(5,150,105,.40) !important;
}

/* ══ Error ══ */
[data-testid="stAlert"] {
  border-radius:10px !important;
  font-family:'Trebuchet MS',sans-serif !important;
  font-size:12px !important; margin:0 36px 4px !important;
}

/* ══ Footer de la tarjeta ══ */
.lfooter {
  display:flex; align-items:center; justify-content:space-between;
  padding:14px 36px 22px;
  border-top:1px solid #f1f5f9;
  background:#fff;
}
.lfooter-copy {
  font-family:'Trebuchet MS',sans-serif;
  font-size:9.5px; color:#94a3b8; letter-spacing:.04em;
}
.lfooter-status {
  display:flex; align-items:center; gap:6px;
  font-family:'Trebuchet MS',sans-serif;
  font-size:9.5px; font-weight:700; color:#059669;
  letter-spacing:.05em;
}
.lfooter-dot {
  width:7px; height:7px; border-radius:50%;
  background:#34d399;
  animation: blink 2.4s ease-in-out infinite;
}
</style>
"""

_HEAD = """
<div class="lhead">
  <div class="lhead-logo">
    <div class="lhead-icon">🌿</div>
    <div>
      <div class="lhead-name">AgroRiego SaaS</div>
      <div class="lhead-sub">Panel de Decisión · Mantenimiento</div>
    </div>
  </div>
  <div class="lhead-chips">
    <div class="lhead-chip">
      <div class="lhead-chip-val">11</div>
      <div class="lhead-chip-lbl">Fundos</div>
    </div>
    <div class="lhead-chip">
      <div class="lhead-chip-val">4</div>
      <div class="lhead-chip-lbl">Cultivos</div>
    </div>
    <div class="lhead-chip">
      <div class="lhead-chip-val">90%</div>
      <div class="lhead-chip-lbl">Meta</div>
    </div>
  </div>
</div>
"""

_BODY = """
<div class="lbody">
  <div class="lbody-title">Iniciar sesión</div>
  <div class="lbody-sub">Ingresa tus credenciales para acceder al panel.</div>
</div>
"""

_FOOTER = """
<div class="lfooter">
  <div class="lfooter-copy">© 2026 · Acceso restringido</div>
  <div class="lfooter-status">
    <div class="lfooter-dot"></div>
    Sistema activo
  </div>
</div>
"""

_ORBS = """
<style>
.bg-o{position:fixed;border-radius:50%;pointer-events:none;z-index:0;filter:blur(2px);}
.bg-o1{width:620px;height:620px;top:-180px;left:-180px;
  background:radial-gradient(circle,rgba(52,211,153,.18) 0%,transparent 65%);
  animation:orb1 20s ease-in-out infinite;}
.bg-o2{width:500px;height:500px;bottom:-140px;right:-140px;
  background:radial-gradient(circle,rgba(16,185,129,.15) 0%,transparent 65%);
  animation:orb2 26s ease-in-out infinite;}
.bg-o3{width:300px;height:300px;top:40%;right:18%;
  background:radial-gradient(circle,rgba(110,231,183,.12) 0%,transparent 65%);
  animation:orb3 16s ease-in-out infinite;}
</style>
<div class="bg-o bg-o1"></div>
<div class="bg-o bg-o2"></div>
<div class="bg-o bg-o3"></div>
"""


def show_login() -> bool:
    if _LEGACY_URL_TOKEN in st.query_params:
        st.query_params.pop(_LEGACY_URL_TOKEN, None)
        st.rerun()

    cm = session_cookie_manager()

    if _apply_pending_cookie(cm):
        return True

    if st.session_state.get("authenticated"):
        return True

    boot = int(st.session_state.get("_msaas_cookie_boot", 0))
    if boot < _BOOT_MAX:
        st.session_state["_msaas_cookie_boot"] = boot + 1
        cm.get_all(key=f"boot_ga_{boot}")
        st.rerun()

    if _restore_session(cm):
        return True

    st.markdown(_CSS, unsafe_allow_html=True)
    st.markdown(_ORBS, unsafe_allow_html=True)

    _, col, _ = st.columns([1, 0.88, 1])

    with col:
        st.markdown(_HEAD, unsafe_allow_html=True)
        st.markdown(_BODY, unsafe_allow_html=True)

        with st.form("login_form", clear_on_submit=False):
            username = st.text_input("Usuario", placeholder="admin  ·  pruebas")
            password = st.text_input("Contraseña", type="password", placeholder="••••••••")
            submitted = st.form_submit_button("Ingresar al panel →")

            if submitted:
                user = check_login(username.strip(), password)
                if user:
                    token = create_session(user)
                    st.session_state[_PENDING_KEY] = {"token": token, "user": user}
                    st.rerun()
                else:
                    st.error("Usuario o contraseña incorrectos.")

        st.markdown(_FOOTER, unsafe_allow_html=True)

    return False
