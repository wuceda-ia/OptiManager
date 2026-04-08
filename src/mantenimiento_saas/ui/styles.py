# -*- coding: utf-8 -*-
"""CSS inyectado en la app Streamlit."""

_PAGE_BG   = "#f0f7eb"   # menta muy suave — mismo fondo del gauge de referencia
_CARD_BG   = "#ffffff"
_BORDER    = "rgba(110,231,183,0.30)"
_TITLE_CLR = "#065f46"
_MUTED_CLR = "#4a6e5e"

# ── Mismo fondo que el panel «Cumplimiento de planes…»: base #f0f7eb + overlay animado ──
MSAAS_DASHBOARD_PAGE_SHELL_CSS = f"""
<style>
@keyframes bgShift {{
  0%   {{ background-position: 0% 50%; }}
  50%  {{ background-position: 100% 50%; }}
  100% {{ background-position: 0% 50%; }}
}}
@keyframes orb1 {{
  0%, 100% {{ transform: translate(0, 0) scale(1); opacity: .55; }}
  33%       {{ transform: translate(60px, -40px) scale(1.15); opacity: .40; }}
  66%       {{ transform: translate(-30px, 50px) scale(0.92); opacity: .60; }}
}}
@keyframes orb2 {{
  0%, 100% {{ transform: translate(0, 0) scale(1); opacity: .40; }}
  40%       {{ transform: translate(-70px, 30px) scale(1.1); opacity: .55; }}
  70%       {{ transform: translate(40px, -60px) scale(0.9); opacity: .35; }}
}}
@keyframes orb3 {{
  0%, 100% {{ transform: translate(0, 0) scale(1); opacity: .30; }}
  50%       {{ transform: translate(50px, 50px) scale(1.2); opacity: .45; }}
}}
html, body {{
  height: 100% !important;
  min-height: 100% !important;
  background-color: {_PAGE_BG} !important;
}}
.stApp {{
  background-color: {_PAGE_BG} !important;
}}
.stApp > div,
[data-testid="stAppViewContainer"],
[data-testid="stAppViewContainer"] > div,
[data-testid="stAppViewContainer"] > div > div {{
  background-color: {_PAGE_BG} !important;
}}
section[data-testid="stMain"],
[data-testid="stMain"] > div {{
  background-color: transparent !important;
  position: relative;
  z-index: 1;
}}
.appview-container {{
  background-color: {_PAGE_BG} !important;
}}
[data-testid="stMainBlockContainer"],
.block-container {{
  background-color: transparent !important;
  background: transparent !important;
  background-image: none !important;
}}
</style>
"""

MSAAS_DASHBOARD_BG_OVERLAY_HTML = """
<div id="msaas-bg" style="
    position:fixed; inset:0; z-index:0; pointer-events:none; overflow:hidden;
">
  <div style="
    position:absolute; inset:0;
    background:linear-gradient(135deg,#e8f5e2 0%,#f0f7eb 25%,#d4f0e8 50%,#edf7f2 75%,#e8f5e2 100%);
    background-size:400% 400%;
    animation:bgShift 18s ease infinite;
  "></div>
  <div style="
    position:absolute; top:-120px; left:-120px;
    width:520px; height:520px; border-radius:50%;
    background:radial-gradient(circle,rgba(110,231,183,0.28) 0%,transparent 65%);
    animation:orb1 14s ease-in-out infinite;
  "></div>
  <div style="
    position:absolute; bottom:-100px; right:-100px;
    width:480px; height:480px; border-radius:50%;
    background:radial-gradient(circle,rgba(103,232,249,0.20) 0%,transparent 65%);
    animation:orb2 18s ease-in-out infinite;
  "></div>
  <div style="
    position:absolute; top:40%; left:50%;
    width:360px; height:360px; border-radius:50%;
    background:radial-gradient(circle,rgba(134,239,172,0.16) 0%,transparent 68%);
    animation:orb3 22s ease-in-out infinite;
  "></div>
</div>
"""

# Vista «Calibración» — mismo lenguaje visual que el login (verde corporativo + orbes)
MSAAS_RIEGO_CALIB_NEUTRAL_SHELL_CSS = """
<style>
@keyframes msaas_calib_bgPan {
  0% { background-position: 0% 50%; }
  50% { background-position: 100% 50%; }
  100% { background-position: 0% 50%; }
}
@keyframes msaas_calib_meshFade {
  0%, 100% { opacity: 0.40; }
  50% { opacity: 0.65; }
}
html, body {
  height: 100% !important;
  min-height: 100% !important;
  margin: 0;
}
.stApp {
  min-height: 100vh !important;
  background: linear-gradient(135deg,
    #022c22 0%, #064e3b 20%, #065f46 40%,
    #047857 60%, #059669 80%, #064e3b 100%) !important;
  background-size: 300% 300% !important;
  animation: msaas_calib_bgPan 18s ease-in-out infinite !important;
  position: relative !important;
}
.stApp::before {
  content: "";
  position: fixed;
  inset: 0;
  z-index: 0;
  pointer-events: none;
  background:
    radial-gradient(ellipse 520px 520px at 15% 20%, rgba(52, 211, 153, 0.20) 0%, transparent 65%),
    radial-gradient(ellipse 400px 400px at 85% 80%, rgba(16, 185, 129, 0.16) 0%, transparent 65%),
    radial-gradient(ellipse 260px 260px at 78% 22%, rgba(110, 231, 183, 0.12) 0%, transparent 65%),
    radial-gradient(ellipse 220px 220px at 18% 82%, rgba(167, 243, 208, 0.10) 0%, transparent 65%),
    radial-gradient(rgba(255, 255, 255, 0.045) 1.2px, transparent 1.2px);
  background-size: 100% 100%, 100% 100%, 100% 100%, 100% 100%, 32px 32px;
  animation: msaas_calib_meshFade 7s ease-in-out infinite;
}
.stApp > div,
[data-testid="stAppViewContainer"],
[data-testid="stAppViewContainer"] > div,
[data-testid="stAppViewContainer"] > div > div {
  background-color: transparent !important;
}
section[data-testid="stMain"],
[data-testid="stMain"] > div {
  background-color: transparent !important;
  position: relative;
  z-index: 1;
}
.appview-container {
  background-color: transparent !important;
}
[data-testid="stMainBlockContainer"],
.block-container {
  background-color: transparent !important;
  background: transparent !important;
  background-image: none !important;
  max-width: 1120px !important;
  margin-left: auto !important;
  margin-right: auto !important;
  padding-top: 1.25rem !important;
  padding-bottom: 2rem !important;
}
#msaas-bg {
  display: none !important;
  visibility: hidden !important;
  pointer-events: none !important;
}
</style>
"""


STREAMLIT_CUSTOM_CSS = f"""
<style>
/* ── Keyframes fondo animado ──────────────────────────────────── */
@keyframes bgShift {{
  0%   {{ background-position: 0% 50%; }}
  50%  {{ background-position: 100% 50%; }}
  100% {{ background-position: 0% 50%; }}
}}
@keyframes orb1 {{
  0%, 100% {{ transform: translate(0, 0) scale(1); opacity: .55; }}
  33%       {{ transform: translate(60px, -40px) scale(1.15); opacity: .40; }}
  66%       {{ transform: translate(-30px, 50px) scale(0.92); opacity: .60; }}
}}
@keyframes orb2 {{
  0%, 100% {{ transform: translate(0, 0) scale(1); opacity: .40; }}
  40%       {{ transform: translate(-70px, 30px) scale(1.1); opacity: .55; }}
  70%       {{ transform: translate(40px, -60px) scale(0.9); opacity: .35; }}
}}
@keyframes orb3 {{
  0%, 100% {{ transform: translate(0, 0) scale(1); opacity: .30; }}
  50%       {{ transform: translate(50px, 50px) scale(1.2); opacity: .45; }}
}}

/* ── Fondo global — color sólido, sin animación en React root ─── */
.stApp {{
    background-color: {_PAGE_BG} !important;
    font-family: 'Trebuchet MS', sans-serif !important;
}}
.stApp header {{ background-color: {_PAGE_BG} !important; }}
[data-testid="stAppViewContainer"] {{ background-color: {_PAGE_BG} !important; }}
[data-testid="stMain"] {{ background-color: transparent !important; position: relative; z-index: 1; }}

/* ── Contenedor principal ─────────────────────────────────────── */
div.block-container {{
    padding-top: 1rem !important;
    padding-bottom: 2rem !important;
    max-width: min(1680px, 96vw) !important;
    margin: 0 auto !important;
    background-color: transparent !important;
}}

/* ── Métricas KPI ─────────────────────────────────────────────── */
.stMetric {{
    background: {_CARD_BG} !important;
    padding: 14px 16px !important;
    border-radius: 14px !important;
    border: 1px solid {_BORDER} !important;
    box-shadow: 0 1px 6px rgba(0,80,40,0.06) !important;
}}
.stMetric label {{
    font-size: 0.72rem !important;
    font-weight: 600 !important;
    color: {_MUTED_CLR} !important;
    text-transform: uppercase;
    letter-spacing: .05em;
}}
.stMetric [data-testid="stMetricValue"] {{
    font-family: 'Trebuchet MS', sans-serif !important;
    color: {_TITLE_CLR} !important;
}}

/* ── Tipografía ───────────────────────────────────────────────── */
h1 {{
    font-weight: 700 !important;
    letter-spacing: -0.02em !important;
    color: {_TITLE_CLR} !important;
    font-size: 1.55rem !important;
}}
h3 {{
    color: #1a4a36 !important;
    font-weight: 600 !important;
    border-bottom: 1px solid rgba(110,231,183,0.4);
    padding-bottom: 0.35rem;
    margin-top: 0.25rem !important;
}}
p, .stMarkdown p {{ color: #2d4a3e; }}

/* ── Sidebar ──────────────────────────────────────────────────── */
[data-testid="stSidebar"] {{
    background: linear-gradient(180deg, #e8f5e2, {_PAGE_BG}) !important;
    border-right: 1px solid rgba(110,231,183,0.35) !important;
}}
[data-testid="stSidebar"] .stMarkdown strong {{ color: {_TITLE_CLR}; }}
[data-testid="stSidebar"] label {{ color: {_MUTED_CLR} !important; }}

/* ── Selectbox / widgets ──────────────────────────────────────── */
[data-testid="stSelectbox"] > div > div {{
    background: {_CARD_BG} !important;
    border: 1px solid {_BORDER} !important;
    border-radius: 10px !important;
}}

/* ── Expander ─────────────────────────────────────────────────── */
[data-testid="stExpander"] {{
    background: {_CARD_BG} !important;
    border: 1px solid {_BORDER} !important;
    border-radius: 12px !important;
}}
[data-testid="stExpander"] summary {{
    background-color: rgba(237, 237, 237, 0.73) !important;
    border-style: solid !important;
    border-width: 1px !important;
    border-color: rgba(247, 247, 247, 1) !important;
    text-align: left !important;
}}

section.main > div {{ max-height: none; }}

/* ── Tarjetas SVG vectoriales ─────────────────────────────────── */
.msaas-svg-card {{
    background: {_CARD_BG};
    border: 1px solid {_BORDER};
    border-radius: 16px;
    padding: 16px 18px 18px;
    margin-bottom: 12px;
    box-shadow: 0 2px 12px rgba(0,80,40,0.06);
    overflow: hidden;
}}
.msaas-svg-wrap {{ display: block; width: 100%; }}
.msaas-svg-wrap svg {{
    display: block; width: 100%; height: auto; max-width: 100%;
    font-family: 'Trebuchet MS', sans-serif;
}}

/* ── Responsive — tablet (≤ 900 px) ──────────────────────────── */
@media (max-width: 900px) {{
  div.block-container {{
    padding-left: 0.75rem !important;
    padding-right: 0.75rem !important;
  }}
  h1 {{ font-size: 1.25rem !important; }}
  h3 {{ font-size: 0.95rem !important; }}
  .stMetric {{ padding: 10px 12px !important; }}
  .stMetric label {{ font-size: 0.65rem !important; }}
}}

/* ── Responsive — móvil (≤ 600 px) ───────────────────────────── */
@media (max-width: 600px) {{
  div.block-container {{
    padding-left: 0.5rem !important;
    padding-right: 0.5rem !important;
    padding-top: 0.5rem !important;
  }}
  h1 {{ font-size: 1.05rem !important; letter-spacing: 0 !important; }}
  h3 {{ font-size: 0.85rem !important; }}
  .stMetric {{
    padding: 8px 10px !important;
    border-radius: 10px !important;
  }}
  .stMetric label {{ font-size: 0.58rem !important; }}
  .stMetric [data-testid="stMetricValue"] {{ font-size: 1rem !important; }}
  .msaas-svg-card {{
    padding: 10px 10px 12px !important;
    border-radius: 12px !important;
  }}
  [data-testid="stSidebar"] {{
    min-width: 200px !important;
    max-width: 260px !important;
  }}
}}

/* ── Columnas Streamlit — scroll horizontal evitado ──────────── */
[data-testid="stHorizontalBlock"] {{
    flex-wrap: wrap !important;
    gap: 0.5rem !important;
    background-color: rgba(255, 255, 255, 0.5) !important;
}}
[data-testid="stHorizontalBlock"] > div {{
    min-width: min(260px, 100%) !important;
}}

/* ── iframes de componentes — siempre ancho completo ─────────── */
iframe {{
    max-width: 100% !important;
    width: 100% !important;
}}

/* ── Animación suave al aparecer / re-renderizar ─────────────── */
@keyframes chartFadeIn {{
    from {{ opacity: 0; transform: translateY(6px); }}
    to   {{ opacity: 1; transform: translateY(0);   }}
}}
iframe,
[data-testid="stMetric"],
[data-testid="stHorizontalBlock"] > div {{
    animation: chartFadeIn 0.45s ease both;
}}
</style>
"""
