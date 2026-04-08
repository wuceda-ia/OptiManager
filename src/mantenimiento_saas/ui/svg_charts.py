# -*- coding: utf-8 -*-
"""
GrÃ¡ficos vectoriales SVG â€” diseÃ±o corporativo v2.

BUG FIX CRÃTICO (v1 â†’ v2):
  Los arcos de gauge usaban sweep=1 (horario en SVG = pasa por abajo).
  CorrecciÃ³n: sweep=0 (anti-horario en SVG = pasa por arriba / 12 o'clock).
  FÃ³rmula correcta de progreso: end = Ï€*(1 - pct/100), sweep=0, large-arc=0.
"""
from __future__ import annotations

import html
import math
from typing import Sequence

import pandas as pd

# â”€â”€ Tokens de diseÃ±o â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
_F   = "'Trebuchet MS',sans-serif"   # fuente sans
_FM  = "'Trebuchet MS',sans-serif"   # fuente mono (nÃºmeros)

_DARK   = "#0f172a"
_MED    = "#334155"
_MUTED  = "#64748b"
_LIGHT  = "#94a3b8"
_TRACK  = "#e2e8f0"
_GRID   = "#f1f5f9"
_PURPLE = "#7c3aed"

# Pares (oscuro, claro) para degradados
_BLU = ("#1e40af", "#60a5fa")
_GRN = ("#15803d", "#4ade80")
_AMB = ("#92400e", "#fbbf24")
_RED = ("#991b1b", "#f87171")
_TEA = ("#0d9488", "#5eead4")   # teal para lÃ­neas de % ejecutado

# â”€â”€ Helpers â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

def _esc(s: object) -> str:
    return html.escape(str(s), quote=True)


def _sid(raw: str, d: str = "x") -> str:
    t = "".join(c for c in str(raw) if c.isalnum() or c in "_-")
    return (t or d)[:20]


def _perf(pct: float, meta: float, primary: bool = False) -> tuple[str, str]:
    """Retorna (color_oscuro, color_claro) segÃºn desempeÃ±o."""
    if primary:
        return _BLU
    if pct >= meta:
        return _GRN
    if pct >= meta * 0.70:
        return _AMB
    return _RED


def _grad_id(pct: float, meta: float, u: str, primary: bool = False) -> str:
    if primary:
        return f"{u}-blu"
    if pct >= meta:
        return f"{u}-grn"
    if pct >= meta * 0.70:
        return f"{u}-amb"
    return f"{u}-red"


# â”€â”€ MatemÃ¡tica de arcos (SVG: y crece hacia abajo) â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
#
#  Un punto en el cÃ­rculo a Ã¡ngulo Î¸ (convenciÃ³n matemÃ¡tica, Î¸ crece anti-horario):
#    x = cx + rÂ·cos(Î¸)
#    y = cy - rÂ·sin(Î¸)   â† menos porque SVG invierte el eje Y
#
#  Gauge semicircular "cuenco hacia abajo" (tipo velocÃ­metro):
#    - Extremo izquierdo: Î¸ = Ï€   â†’ (cx-r, cy)
#    - Extremo derecho:   Î¸ = 0   â†’ (cx+r, cy)
#    - Cima:              Î¸ = Ï€/2 â†’ (cx, cy-r)   â† y menor = mÃ¡s arriba en pantalla
#
#  Para dibujar el arco de izquierda a derecha PASANDO POR LA CIMA:
#    sweep-flag = 0  (anti-horario en SVG = sube hacia las 12)
#
#  Para el arco de progreso (cubre pct% de 180Â°):
#    start = Ï€  (izquierda)
#    end   = Ï€ Â· (1 âˆ’ pct/100)   (avanza desde la izquierda hacia la derecha)
#    large-arc-flag = 0  (siempre < 180Â°)   [1 solo si pct == 100]
#    sweep-flag = 0

def _gauge_arc_d(cx: float, cy: float, r: float, pct: float) -> str:
    """Arco de progreso corregido (sweep=0 â†’ pasa por arriba)."""
    pct = max(0.1, min(100.0, float(pct)))
    a0 = math.pi
    a1 = math.pi * (1.0 - pct / 100.0)
    x0 = cx + r * math.cos(a0)
    y0 = cy - r * math.sin(a0)   # = cy (sin Ï€ = 0)
    x1 = cx + r * math.cos(a1)
    y1 = cy - r * math.sin(a1)
    lg = 1 if pct >= 99.5 else 0
    return f"M{x0:.3f},{y0:.3f} A{r},{r} 0 {lg},0,{x1:.3f},{y1:.3f}"


def _gauge_bg_d(cx: float, cy: float, r: float) -> str:
    """Semiarco de fondo completo 180Â° (sweep=0 â†’ pasa por arriba)."""
    return f"M{cx - r:.3f},{cy:.3f} A{r},{r} 0 1,0,{cx + r:.3f},{cy:.3f}"


def _meta_xy(cx: float, cy: float, r: float, meta: float) -> tuple[float, float]:
    """Coordenadas del marcador de meta sobre el arco (Ã¡ngulo correcto)."""
    a = math.pi * (1.0 - meta / 100.0)
    return cx + r * math.cos(a), cy - r * math.sin(a)


def _grad_defs(u: str) -> list[str]:
    """Cuatro degradados lineales reutilizables con prefijo Ãºnico."""
    return [
        f'<linearGradient id="{u}-blu" x1="0" y1="0" x2="1" y2="0">'
        f'<stop offset="0%" stop-color="{_BLU[0]}"/><stop offset="100%" stop-color="{_BLU[1]}"/></linearGradient>',
        f'<linearGradient id="{u}-grn" x1="0" y1="0" x2="1" y2="0">'
        f'<stop offset="0%" stop-color="{_GRN[0]}"/><stop offset="100%" stop-color="{_GRN[1]}"/></linearGradient>',
        f'<linearGradient id="{u}-amb" x1="0" y1="0" x2="1" y2="0">'
        f'<stop offset="0%" stop-color="{_AMB[0]}"/><stop offset="100%" stop-color="{_AMB[1]}"/></linearGradient>',
        f'<linearGradient id="{u}-red" x1="0" y1="0" x2="1" y2="0">'
        f'<stop offset="0%" stop-color="{_RED[0]}"/><stop offset="100%" stop-color="{_RED[1]}"/></linearGradient>',
        f'<filter id="{u}-sh"><feDropShadow dx="0" dy="2" stdDeviation="3"'
        f' flood-color="{_DARK}" flood-opacity="0.13"/></filter>',
    ]


# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
# 1. GAUGES SEMICIRCULARES
# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•

def svg_plan_gauges(
    pct_total: float,
    pct_crit: float,
    pct_ncrit: float,
    meta: float,
) -> str:
    """Tres medidores semicirculares con arco de progreso correcto."""
    W, H = 760, 250
    r, sw = 84, 13
    cy = 168
    items = [
        (128,  pct_total,  "Plan Total",       True),
        (380,  pct_crit,   "Ãreas CrÃ­ticas",   False),
        (632,  pct_ncrit,  "No CrÃ­ticas",      False),
    ]
    u = "pg"

    out: list[str] = [
        '<div class="msaas-svg-wrap">',
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}"'
        f' width="100%" height="auto" role="img" aria-label="Avance del plan">',
        "<defs>",
        *_grad_defs(u),
        "</defs>",
        # TÃ­tulo
        f'<text x="{W / 2:.1f}" y="22" text-anchor="middle"'
        f' font-family="{_F}" font-size="13" font-weight="700" fill="{_DARK}">'
        f'Avance del plan Â· meta operativa {int(meta)}%</text>',
    ]

    for cx, pct, label, is_primary in items:
        dark, _ = _perf(pct, meta, is_primary)
        gid = _grad_id(pct, meta, u, is_primary)

        # Fondo del gauge
        out.append(
            f'<path d="{_gauge_bg_d(cx, cy, r)}" fill="none"'
            f' stroke="{_TRACK}" stroke-width="{sw}" stroke-linecap="round"/>'
        )
        # Arco de progreso (skip si pct < 0.5)
        if pct >= 0.5:
            out.append(
                f'<path d="{_gauge_arc_d(cx, cy, r, pct)}" fill="none"'
                f' stroke="url(#{gid})" stroke-width="{sw}"'
                f' stroke-linecap="round" filter="url(#{u}-sh)"/>'
            )
        # Marcador de meta (cÃ­rculo blanco con borde pÃºrpura)
        mx, my = _meta_xy(cx, cy, r, meta)
        out.append(
            f'<circle cx="{mx:.2f}" cy="{my:.2f}" r="6"'
            f' fill="#fff" stroke="{_PURPLE}" stroke-width="2.5"/>'
        )
        # NÃºmero de porcentaje (dentro del cuenco del gauge)
        y_num = cy - r * 0.38
        out.append(
            f'<text x="{cx}" y="{y_num:.1f}" text-anchor="middle"'
            f' font-family="{_FM}" font-size="30" font-weight="700" fill="{dark}">'
            f'{pct:.1f}%</text>'
        )
        # Sub-etiqueta
        out.append(
            f'<text x="{cx}" y="{cy + 10:.1f}" text-anchor="middle"'
            f' font-family="{_F}" font-size="11" font-weight="600" fill="{_MUTED}">'
            f'{_esc(label)}</text>'
        )
        # Separador vertical ligero entre gauges
        if cx < 600:
            out.append(
                f'<line x1="{cx + 128}" y1="34" x2="{cx + 128}" y2="{H - 28}"'
                f' stroke="{_TRACK}" stroke-width="1"/>'
            )

    # Leyenda de meta
    lx = W / 2 - 55.0
    ly = H - 14.0
    out += [
        f'<circle cx="{lx:.1f}" cy="{ly:.1f}" r="4.5"'
        f' fill="#fff" stroke="{_PURPLE}" stroke-width="2"/>',
        f'<text x="{lx + 10:.1f}" y="{ly + 4:.1f}"'
        f' font-family="{_F}" font-size="10" fill="{_MUTED}">Meta {int(meta)}%</text>',
    ]

    out.append("</svg></div>")
    return "\n".join(out)


# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
# 2. BARRAS HORIZONTALES CON % vs META
# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•

def svg_horizontal_bars_pct(
    labels: Sequence[str],
    values: Sequence[float],
    title: str,
    meta: float,
    *,
    svg_uid: str = "hb",
    bar_h: int = 24,
    label_w: int = 145,
    chart_w: int = 400,
) -> str:
    """Barras horizontales 0â€“100% con codificaciÃ³n de color por desempeÃ±o."""
    n = len(labels)
    if n == 0:
        return '<div class="msaas-svg-wrap"><svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 60"><text x="200" y="34" text-anchor="middle" font-family="Trebuchet MS,sans-serif" font-size="12" fill="#94a3b8">Sin datos</text></svg></div>'

    PAD_T, PAD_L, PAD_R, PAD_B = 46, 10, 56, 28
    GAP   = 9
    AXIS_H = 20   # espacio para labels de eje X

    h = PAD_T + n * (bar_h + GAP) + AXIS_H + PAD_B
    w = PAD_L + label_w + chart_w + PAD_R
    x0   = PAD_L + label_w          # x inicio de las barras
    meta_x = x0 + (meta / 100.0) * chart_w
    u = _sid(svg_uid, "hb")

    out: list[str] = [
        '<div class="msaas-svg-wrap">',
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}"'
        f' width="100%" height="auto" role="img">',
        "<defs>",
        *_grad_defs(u),
        "</defs>",
        # TÃ­tulo
        f'<text x="{w / 2:.1f}" y="20" text-anchor="middle"'
        f' font-family="{_F}" font-size="13" font-weight="700" fill="{_DARK}">{_esc(title)}</text>',
        # Ticks de eje X (0 / 25 / 50 / 75 / 100)
    ]

    tick_y_top = PAD_T
    tick_y_bot = PAD_T + n * (bar_h + GAP) - GAP
    for tick in (0, 25, 50, 75, 100):
        tx = x0 + (tick / 100.0) * chart_w
        out.append(
            f'<line x1="{tx:.2f}" y1="{tick_y_top - 4}" x2="{tx:.2f}" y2="{tick_y_bot + 4}"'
            f' stroke="{_GRID}" stroke-width="1"/>'
        )
        out.append(
            f'<text x="{tx:.2f}" y="{tick_y_bot + 14}"'
            f' text-anchor="middle" font-family="{_FM}" font-size="8.5" fill="{_LIGHT}">{tick}%</text>'
        )

    # LÃ­nea de meta
    out += [
        f'<line x1="{meta_x:.2f}" y1="{tick_y_top - 4}" x2="{meta_x:.2f}" y2="{tick_y_bot + 4}"'
        f' stroke="{_PURPLE}" stroke-width="1.8" stroke-dasharray="4 3" opacity="0.9"/>',
        f'<text x="{meta_x + 3:.2f}" y="{PAD_T + 10}"'
        f' font-family="{_F}" font-size="9" fill="{_PURPLE}" font-weight="700">Meta {int(meta)}%</text>',
    ]

    for i, (lab, val) in enumerate(zip(labels, values)):
        v   = max(0.0, min(100.0, float(val)))
        y   = PAD_T + i * (bar_h + GAP)
        gid = _grad_id(v, meta, u)
        bw  = (v / 100.0) * chart_w
        dark, _ = _perf(v, meta)

        # Etiqueta izquierda
        out.append(
            f'<text x="{PAD_L + label_w - 7}" y="{y + bar_h * 0.68:.1f}"'
            f' text-anchor="end" font-family="{_F}" font-size="11"'
            f' font-weight="500" fill="{_MED}">{_esc(lab)}</text>'
        )
        # Fondo barra
        out.append(
            f'<rect x="{x0}" y="{y}" width="{chart_w}" height="{bar_h}"'
            f' rx="6" fill="{_GRID}"/>'
        )
        # Barra de valor
        if bw > 1.0:
            out.append(
                f'<rect x="{x0}" y="{y}" width="{bw:.2f}" height="{bar_h}"'
                f' rx="6" fill="url(#{gid})" filter="url(#{u}-sh)"/>'
            )
            # Etiqueta dentro de la barra si hay espacio
            if bw > 36:
                out.append(
                    f'<text x="{x0 + bw - 5:.2f}" y="{y + bar_h * 0.70:.1f}"'
                    f' text-anchor="end" font-family="{_FM}" font-size="10"'
                    f' font-weight="700" fill="#fff">{v:.1f}%</text>'
                )
            else:
                out.append(
                    f'<text x="{x0 + bw + 5:.2f}" y="{y + bar_h * 0.70:.1f}"'
                    f' font-family="{_FM}" font-size="10" font-weight="600" fill="{dark}">{v:.1f}%</text>'
                )
        else:
            out.append(
                f'<text x="{x0 + 5}" y="{y + bar_h * 0.70:.1f}"'
                f' font-family="{_FM}" font-size="10" fill="{_LIGHT}">0.0%</text>'
            )

    out.append("</svg></div>")
    return "\n".join(out)


# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
# 3. SUPERVISORES â€” barras agrupadas + lÃ­nea de %
# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•

def svg_supervisores(df: pd.DataFrame, meta: float, *, svg_uid: str = "sup") -> str:
    """Barras agrupadas Programado/Ejecutado + lÃ­nea teal de % ejecutado."""
    if df.empty:
        return '<div class="msaas-svg-wrap"><svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 60"><text x="200" y="34" text-anchor="middle" font-family="Trebuchet MS,sans-serif" font-size="12" fill="#94a3b8">Sin datos</text></svg></div>'

    labels = [" ".join(str(s).split()[:2]) for s in df["Supervisor"]]
    prog  = df["Programado"].astype(float).tolist()
    ejec  = df["Ejecutado"].astype(float).tolist()
    pcts  = df["Pct"].astype(float).clip(0, 200).tolist()
    n     = len(labels)

    W, H  = 660, 330
    ML, MR, MT, MB = 54, 48, 52, 62
    cw = W - ML - MR
    ch = H - MT - MB
    ymax  = max(max(prog or [0]), max(ejec or [0]), 1) * 1.15

    GAP   = 0.30
    bw    = cw / (n * (2 + GAP) + GAP)
    step  = bw * (2 + GAP)
    u     = _sid(svg_uid, "sup")

    out: list[str] = [
        '<div class="msaas-svg-wrap">',
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}"'
        f' width="100%" height="auto" role="img">',
        "<defs>",
        f'<linearGradient id="{u}-pg" x1="0" y1="1" x2="0" y2="0">'
        f'<stop offset="0%" stop-color="#cbd5e1"/><stop offset="100%" stop-color="#e2e8f0"/></linearGradient>',
        f'<linearGradient id="{u}-ej" x1="0" y1="1" x2="0" y2="0">'
        f'<stop offset="0%" stop-color="{_BLU[0]}"/><stop offset="100%" stop-color="{_BLU[1]}"/></linearGradient>',
        f'<filter id="{u}-sh"><feDropShadow dx="0" dy="1" stdDeviation="2"'
        f' flood-opacity="0.10"/></filter>',
        "</defs>",
        f'<text x="14" y="24" font-family="{_F}" font-size="13"'
        f' font-weight="700" fill="{_DARK}">Supervisores Â· jornales y % ejecutado</text>',
    ]

    # CuadrÃ­cula horizontal (eje Y jornales)
    for i in range(5):
        t  = i / 4
        gv = ymax * t
        gy = MT + ch * (1 - t)
        out += [
            f'<line x1="{ML}" y1="{gy:.2f}" x2="{W - MR}" y2="{gy:.2f}"'
            f' stroke="{_GRID}" stroke-width="1"/>',
            f'<text x="{ML - 5}" y="{gy + 4:.2f}" text-anchor="end"'
            f' font-family="{_FM}" font-size="8.5" fill="{_LIGHT}">{gv:.0f}</text>',
        ]

    # Eje Y derecho â€” % (0, 25, 50, 75, 100)
    for tick in (0, 25, 50, 75, 100):
        gy = MT + ch * (1 - tick / 100)
        out.append(
            f'<text x="{W - MR + 4}" y="{gy + 4:.2f}"'
            f' font-family="{_FM}" font-size="8" fill="{_TEA[0]}">{tick}%</text>'
        )

    # Barras
    x_origin = ML + bw * GAP
    for i in range(n):
        xp = x_origin + i * step
        xe = xp + bw * 1.05
        hp = ch * (prog[i] / ymax)
        he = ch * (ejec[i] / ymax)
        yp = MT + ch - hp
        ye = MT + ch - he

        out += [
            # Barra programado
            f'<rect x="{xp:.2f}" y="{yp:.2f}" width="{bw:.2f}" height="{hp:.2f}"'
            f' rx="4" fill="url(#{u}-pg)" stroke="#94a3b8" stroke-width="0.5"/>',
            # Barra ejecutado
            f'<rect x="{xe:.2f}" y="{ye:.2f}" width="{bw:.2f}" height="{he:.2f}"'
            f' rx="4" fill="url(#{u}-ej)" filter="url(#{u}-sh)"/>',
            # Etiqueta supervisor (rotada)
            f'<text x="{xp + bw:.2f}" y="{H - MB + 14}"'
            f' text-anchor="middle" font-family="{_F}" font-size="9" fill="{_MUTED}"'
            f' transform="rotate(-20 {xp + bw:.2f} {H - MB + 14})">{_esc(labels[i])}</text>',
        ]

    # LÃ­nea de % ejecutado (eje derecho 0-100)
    pts: list[str] = []
    for i in range(n):
        px = x_origin + i * step + bw * 1.025
        py = MT + ch * (1 - min(100.0, max(0.0, pcts[i])) / 100.0)
        pts.append(f"{px:.2f},{py:.2f}")

    if len(pts) > 1:
        out.append(
            f'<polyline points="{" ".join(pts)}" fill="none"'
            f' stroke="{_TEA[0]}" stroke-width="2.5"'
            f' stroke-linecap="round" stroke-linejoin="round"/>'
        )

    for i, pt in enumerate(pts):
        px, py = pt.split(",")
        v = pcts[i]
        dark, _ = _perf(v, meta)
        out += [
            f'<circle cx="{px}" cy="{py}" r="5.5" fill="#fff"'
            f' stroke="{_TEA[0]}" stroke-width="2"/>',
            f'<text x="{px}" y="{float(py) - 8:.1f}" text-anchor="middle"'
            f' font-family="{_FM}" font-size="9" font-weight="700" fill="{dark}">{v:.0f}%</text>',
        ]

    # LÃ­nea de meta
    my_line = MT + ch * (1 - meta / 100.0)
    out += [
        f'<line x1="{ML}" y1="{my_line:.2f}" x2="{W - MR}" y2="{my_line:.2f}"'
        f' stroke="{_PURPLE}" stroke-width="1.5" stroke-dasharray="5 4"/>',
        f'<text x="{W - MR - 2}" y="{my_line - 4:.2f}" text-anchor="end"'
        f' font-family="{_F}" font-size="9" font-weight="700" fill="{_PURPLE}">Meta {int(meta)}%</text>',
    ]

    # Leyenda
    ly = H - MB + 36
    out.append(
        f'<g transform="translate(14,{ly})">'
        f'<rect width="10" height="10" rx="2" fill="url(#{u}-pg)"/>'
        f'<text x="14" y="9" font-family="{_F}" font-size="9" fill="{_MUTED}">Programado</text>'
        f'<rect x="95" width="10" height="10" rx="2" fill="url(#{u}-ej)"/>'
        f'<text x="109" y="9" font-family="{_F}" font-size="9" fill="{_MUTED}">Ejecutado</text>'
        f'<line x1="195" y1="5" x2="212" y2="5" stroke="{_TEA[0]}" stroke-width="2.5"/>'
        f'<text x="216" y="9" font-family="{_F}" font-size="9" fill="{_MUTED}">% ejec.</text>'
        f'<line x1="270" y1="5" x2="287" y2="5" stroke="{_PURPLE}" stroke-width="1.5" stroke-dasharray="4 3"/>'
        f'<text x="291" y="9" font-family="{_F}" font-size="9" fill="{_MUTED}">Meta</text>'
        f'</g>'
    )

    out.append("</svg></div>")
    return "\n".join(out)


# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
# 4. EVOLUCIÃ“N MENSUAL â€” barras + Ã¡rea bajo curva de %
# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•

def svg_mensual(df: pd.DataFrame, meta: float, *, svg_uid: str = "mes") -> str:
    """Barras Programado/Ejecutado por mes + Ã¡rea bajo curva de % mensual."""
    if df.empty:
        return '<div class="msaas-svg-wrap"><svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 60"><text x="200" y="34" text-anchor="middle" font-family="Trebuchet MS,sans-serif" font-size="12" fill="#94a3b8">Sin datos</text></svg></div>'

    mes_labels = [str(m)[:3] for m in df["Mes"]]
    prog = df["Programado"].astype(float).tolist()
    ejec = df["Ejecutado"].astype(float).tolist()
    pcts = [
        min(100.0, 100.0 * e / p) if p > 0 else 0.0
        for p, e in zip(prog, ejec)
    ]
    n = len(mes_labels)

    W, H  = 900, 350
    ML, MR, MT, MB = 58, 50, 52, 70
    cw = W - ML - MR
    ch = H - MT - MB
    ymax  = max(max(prog or [0]), max(ejec or [0]), 1) * 1.10
    col_w = cw / n
    bw    = col_w * 0.30   # ancho de cada barra

    mu = _sid(svg_uid, "mes")

    out: list[str] = [
        '<div class="msaas-svg-wrap">',
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}"'
        f' width="100%" height="auto" role="img">',
        "<defs>",
        f'<linearGradient id="{mu}-pg" x1="0" y1="1" x2="0" y2="0">'
        f'<stop offset="0%" stop-color="#cbd5e1"/><stop offset="100%" stop-color="#e2e8f0"/></linearGradient>',
        f'<linearGradient id="{mu}-ej" x1="0" y1="1" x2="0" y2="0">'
        f'<stop offset="0%" stop-color="{_BLU[0]}"/><stop offset="100%" stop-color="{_BLU[1]}"/></linearGradient>',
        f'<linearGradient id="{mu}-area" x1="0" y1="0" x2="0" y2="1">'
        f'<stop offset="0%" stop-color="{_PURPLE}" stop-opacity="0.28"/>'
        f'<stop offset="100%" stop-color="{_PURPLE}" stop-opacity="0.02"/></linearGradient>',
        f'<filter id="{mu}-sh"><feDropShadow dx="0" dy="1" stdDeviation="1.5" flood-opacity="0.10"/></filter>',
        "</defs>",
        f'<text x="16" y="28" font-family="{_F}" font-size="13"'
        f' font-weight="700" fill="{_DARK}">Avance mensual Â· jornales y % cumplimiento</text>',
    ]

    # CuadrÃ­cula horizontal izquierda (jornales)
    for i in range(5):
        t  = i / 4
        gy = MT + ch * (1 - t)
        out += [
            f'<line x1="{ML}" y1="{gy:.2f}" x2="{W - MR}" y2="{gy:.2f}"'
            f' stroke="{_GRID}" stroke-width="1"/>',
            f'<text x="{ML - 5}" y="{gy + 4:.2f}" text-anchor="end"'
            f' font-family="{_FM}" font-size="8.5" fill="{_LIGHT}">{ymax * t:.0f}</text>',
        ]

    # Eje Y derecho (%)
    for tick in (0, 25, 50, 75, 100):
        gy = MT + ch * (1 - tick / 100.0)
        out.append(
            f'<text x="{W - MR + 4}" y="{gy + 4:.2f}"'
            f' font-family="{_FM}" font-size="8" fill="{_PURPLE}">{tick}%</text>'
        )

    y_base = MT + ch

    # Barras
    for i in range(n):
        cx  = ML + col_w * i + col_w / 2
        xp  = cx - bw * 1.08
        xe  = cx + bw * 0.08
        hp  = ch * (prog[i] / ymax)
        he  = ch * (ejec[i] / ymax)
        # Barra programado
        out.append(
            f'<rect x="{xp:.2f}" y="{y_base - hp:.2f}" width="{bw:.2f}" height="{hp:.2f}"'
            f' rx="3" fill="url(#{mu}-pg)" stroke="#94a3b8" stroke-width="0.5"/>'
        )
        # Barra ejecutado
        out.append(
            f'<rect x="{xe:.2f}" y="{y_base - he:.2f}" width="{bw:.2f}" height="{he:.2f}"'
            f' rx="3" fill="url(#{mu}-ej)" filter="url(#{mu}-sh)"/>'
        )
        # Etiqueta mes
        out.append(
            f'<text x="{cx:.2f}" y="{H - MB + 14}"'
            f' text-anchor="middle" font-family="{_F}" font-size="9.5" fill="{_MUTED}">{_esc(mes_labels[i])}</text>'
        )
        # Valor ejecutado encima de la barra (si hay espacio)
        if he > 14:
            out.append(
                f'<text x="{xe + bw / 2:.2f}" y="{y_base - he - 3:.2f}"'
                f' text-anchor="middle" font-family="{_FM}" font-size="8"'
                f' fill="{_BLU[0]}">{ejec[i]:.0f}</text>'
            )

    # Ãrea bajo curva de %
    area_pts = [f"{ML},{y_base}"]
    line_pts: list[str] = []
    for i in range(n):
        cx = ML + col_w * i + col_w / 2
        py = MT + ch * (1 - min(100.0, pcts[i]) / 100.0)
        line_pts.append(f"{cx:.2f},{py:.2f}")
        area_pts.append(f"{cx:.2f},{py:.2f}")
    area_pts.append(f"{ML + cw},{y_base}")

    out.append(
        f'<polygon points="{" ".join(area_pts)}" fill="url(#{mu}-area)" stroke="none"/>'
    )
    if len(line_pts) > 1:
        out.append(
            f'<polyline points="{" ".join(line_pts)}" fill="none"'
            f' stroke="{_PURPLE}" stroke-width="2.5"'
            f' stroke-linecap="round" stroke-linejoin="round"/>'
        )
    for i, pt in enumerate(line_pts):
        px, py = pt.split(",")
        pct_v  = pcts[i]
        dark, _ = _perf(pct_v, meta)
        out += [
            f'<circle cx="{px}" cy="{py}" r="5" fill="#fff" stroke="{_PURPLE}" stroke-width="2"/>',
            f'<text x="{px}" y="{float(py) - 7:.1f}" text-anchor="middle"'
            f' font-family="{_FM}" font-size="9" font-weight="700" fill="{dark}">{pct_v:.0f}%</text>',
        ]

    # LÃ­nea de meta %
    my_line = MT + ch * (1 - meta / 100.0)
    out += [
        f'<line x1="{ML}" y1="{my_line:.2f}" x2="{W - MR}" y2="{my_line:.2f}"'
        f' stroke="{_PURPLE}" stroke-width="1.2" stroke-dasharray="5 4" opacity="0.65"/>',
        f'<text x="{W - MR - 2}" y="{my_line - 4:.2f}" text-anchor="end"'
        f' font-family="{_F}" font-size="9" font-weight="600" fill="{_PURPLE}">Meta {int(meta)}%</text>',
    ]

    # Leyenda
    ly = H - MB + 34
    out.append(
        f'<g transform="translate(14,{ly})">'
        f'<rect width="10" height="10" rx="2" fill="url(#{mu}-pg)"/>'
        f'<text x="14" y="9" font-family="{_F}" font-size="9" fill="{_MUTED}">Programado</text>'
        f'<rect x="96" width="10" height="10" rx="2" fill="url(#{mu}-ej)"/>'
        f'<text x="110" y="9" font-family="{_F}" font-size="9" fill="{_MUTED}">Ejecutado</text>'
        f'<line x1="196" y1="5" x2="214" y2="5" stroke="{_PURPLE}" stroke-width="2.5"/>'
        f'<circle cx="205" cy="5" r="3.5" fill="#fff" stroke="{_PURPLE}" stroke-width="1.8"/>'
        f'<text x="218" y="9" font-family="{_F}" font-size="9" fill="{_MUTED}">% mensual</text>'
        f'</g>'
    )

    out.append("</svg></div>")
    return "\n".join(out)


# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
# 5. SHOW SVG â€” envuelve en tarjeta CSS
# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•

def show_svg(st, svg_html: str) -> None:
    """Envuelve SVG en tarjeta con clase .msaas-svg-card para CSS."""
    st.markdown(
        f'<div class="msaas-svg-card">{svg_html}</div>',
        unsafe_allow_html=True,
    )

