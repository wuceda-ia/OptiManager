# -*- coding: utf-8 -*-
"""
Punto de entrada del dashboard.
  python app.py                   → auto-lanza Streamlit
  python -m streamlit run app.py  → forma explícita
  iniciar_dashboard.bat           → forma Windows
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

_SRC = Path(__file__).resolve().parent / "src"
if _SRC.is_dir() and str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

# ── Detección confiable ───────────────────────────────────────────────────────
# Cuando lanzamos el subprocess, ponemos esta variable de entorno.
# Cuando Streamlit ejecuta el script, la variable YA está presente.
_IS_STREAMLIT = os.environ.get("_MSAAS_STREAMLIT") == "1"

if _IS_STREAMLIT:
    from mantenimiento_saas.ui.streamlit_app import main
    main()
elif __name__ == "__main__":
    env = {**os.environ, "_MSAAS_STREAMLIT": "1"}
    raise SystemExit(
        subprocess.call(
            [sys.executable, "-m", "streamlit", "run",
             str(Path(__file__).resolve()), *sys.argv[1:]],
            env=env,
        )
    )
