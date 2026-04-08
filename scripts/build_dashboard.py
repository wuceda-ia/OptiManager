#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Genera dist/dashboard.html. Ejecutar desde la raíz del repo: python scripts/build_dashboard.py"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from mantenimiento_saas.export.build_static import main

if __name__ == "__main__":
    raise SystemExit(main())
