# -*- coding: utf-8 -*-
"""
Gráficos HTML/Canvas/JS incrustados con st.components.v1.html().
Diseño: menta (#a7f3d0 / #6ee7b7) + durazno (#fecaca / #fca5a5).
Fiel al archivo avance_plan_menta_durazno.html.
"""
from __future__ import annotations


def _fmt(n: float) -> str:
    """Formatea jornales con punto como separador de miles."""
    return f"{int(round(n)):,}".replace(",", ".")


def _dim_overlay(dimmed: bool) -> str:
    """Overlay semitransparente para el efecto de opacado cuando otro filtro está activo."""
    opacity = "1" if dimmed else "0"
    return (
        f'<div style="position:absolute;inset:0;border-radius:18px;z-index:99;'
        f'pointer-events:none;background:rgba(255,255,255,0.62);'
        f'backdrop-filter:blur(1.5px);-webkit-backdrop-filter:blur(1.5px);'
        f'transition:opacity .45s ease;opacity:{opacity};"></div>'
    )


def html_gauge_donut(
    pct_total: float,
    pct_crit: float,
    pct_ncrit: float,
    plan_crit: float,
    ejec_crit: float,
    plan_ncrit: float,
    ejec_ncrit: float,
    meta: float = 40.0,
    dimmed: bool = False,
) -> str:
    """
    Donut concéntrico Canvas + JS.
    Anillo exterior → Críticas    (menta  #a7f3d0 → #6ee7b7)
    Anillo interior → No Críticas (durazno #fecaca → #fca5a5)

    Usar con: st.components.v1.html(html_gauge_donut(...), height=530)
    """
    pt_s  = f"{pct_total:.1f}"
    pc_s  = f"{pct_crit:.1f}"
    pn_s  = f"{pct_ncrit:.1f}"
    plc_s = _fmt(plan_crit)
    ec_s  = _fmt(ejec_crit)
    pln_s = _fmt(plan_ncrit)
    en_s  = _fmt(ejec_ncrit)
    m_s   = str(int(meta))

    if pct_total >= meta:
        badge_html = f'<div class="badge badge-trophy">🏆 {int(meta)}%</div>'
    else:
        badge_html = (
            f'<div class="badge badge-goal">'
            f'<span class="badge-icon">🎯</span> Meta {int(meta)}%'
            f'</div>'
        )

    return f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<style>
*{{box-sizing:border-box;margin:0;padding:0}}
html,body{{background:transparent;height:100%;width:100%;}}
body{{
  display:flex;align-items:stretch;justify-content:center;
  padding:4px 4px;
  font-family:'Trebuchet MS',sans-serif;
  height:100%;
}}
.wrap{{
  background:#ffffff;
  border:1px solid rgba(110,231,183,0.35);
  border-radius:18px;
  padding:10px 12px 8px;
  width:100%;
  max-width:420px;
  box-shadow:0 2px 16px rgba(0,80,40,0.06);
  display:flex;
  flex-direction:column;
  position:relative;
  flex:1;
}}
.header{{display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;flex-wrap:wrap;gap:4px}}
.title{{
  font-size:11px;font-weight:600;letter-spacing:0.13em;
  text-transform:uppercase;color:#065f46;
}}

/* ── Badge animado ──────────────────────────────── */
@keyframes trophy-pulse {{
  0%,100% {{ transform:scale(1);   box-shadow:0 0 0   0   rgba(251,191,36,.55),0 0 0 0 rgba(251,191,36,.30); }}
  50%      {{ transform:scale(1.06);box-shadow:0 0 10px 4px rgba(251,191,36,.45),0 0 22px 8px rgba(251,191,36,.18); }}
}}
@keyframes trophy-shine {{
  0%   {{ background-position:200% center; }}
  100% {{ background-position:-200% center; }}
}}
@keyframes target-bounce {{
  0%,100% {{ transform:translateY(0);   }}
  40%      {{ transform:translateY(-4px); }}
  70%      {{ transform:translateY(-2px); }}
}}
@keyframes target-glow {{
  0%,100% {{ box-shadow:0 0 0 0 rgba(110,231,183,.50); }}
  50%      {{ box-shadow:0 0 8px 3px rgba(110,231,183,.35); }}
}}

.badge{{
  font-family:'Trebuchet MS',sans-serif;
  font-size:11px;font-weight:700;
  border-radius:18px;padding:4px 10px;
  letter-spacing:0.03em;
  display:inline-flex;align-items:center;gap:4px;
  white-space:nowrap;
  position:relative;overflow:hidden;
}}
.badge-trophy{{
  color:#92400e;
  background:linear-gradient(90deg,#fef3c7,#fde68a,#fef3c7,#fde68a);
  background-size:300% auto;
  border:1.5px solid #f59e0b;
  animation:trophy-pulse 2s ease-in-out infinite,
            trophy-shine 3s linear infinite;
}}
.badge-goal{{
  color:#065f46;
  background:rgba(110,231,183,0.18);
  border:1.5px solid rgba(110,231,183,0.55);
  animation:target-glow 2.4s ease-in-out infinite;
}}
.badge-goal .badge-icon{{
  display:inline-block;
  animation:target-bounce 1.8s ease-in-out infinite;
}}
.canvas-wrap{{
  position:relative;
  width:min(100%, 185px);
  height:min(100%, 185px);
  margin:0 auto 6px;
  align-self:center;
  flex-shrink:0;
}}
.canvas-wrap canvas{{
  position:absolute;top:0;left:0;width:100%;height:100%;
}}
.center-info{{
  position:absolute;top:50%;left:50%;
  transform:translate(-50%,-50%);
  text-align:center;pointer-events:none;
  width:60%;
}}
.center-pct{{
  font-size:clamp(22px,6cqi,34px);font-weight:600;color:#1a2e1a;line-height:1;
  font-family:'Trebuchet MS',sans-serif;font-variant-numeric:tabular-nums;
}}
.center-lbl{{
  font-size:clamp(8px,2.2cqi,10px);color:#6b9e80;margin-top:5px;letter-spacing:0.05em;
}}
.legend{{display:flex;flex-direction:row;gap:6px;margin-top:8px;flex-wrap:wrap;}}
.legend-item{{
  display:flex;flex-direction:column;gap:3px;
  padding:6px 10px;border-radius:8px;
  background:#f7fdfb;border:1px solid rgba(110,231,183,0.22);
  cursor:pointer;flex:1;min-width:0;
  transition:box-shadow .18s,transform .15s;
}}
.legend-item:hover,.legend-item.active{{
  box-shadow:0 2px 8px rgba(0,80,40,0.08);transform:translateY(-1px);
}}
.legend-top{{display:flex;align-items:center;gap:5px;}}
.legend-dot{{width:8px;height:8px;border-radius:50%;flex-shrink:0}}
.legend-name{{font-size:11px;color:#2d4a3e;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;}}
.legend-nums{{font-size:9px;color:#6b9e80;font-weight:500;padding-left:13px;}}
</style>
</head>
<body>
<div class="wrap">
  {_dim_overlay(dimmed)}
  <div class="header">
    <div class="title">Avance del Plan</div>
    {badge_html}
  </div>

  <div class="canvas-wrap" id="cwrap">
    <canvas id="gc"></canvas>
    <div class="center-info">
      <div class="center-pct" id="cpct">{int(round(pct_total))}%</div>
      <div class="center-lbl" id="clbl">avance general</div>
    </div>
  </div>

  <div class="legend" id="legend"></div>
</div>

<script>
const TOTAL = {pct_total};
const META  = {meta};

const segments = [
  {{
    label:'Críticas',
    pct:{pct_crit},
    programado:'{plc_s}',
    ejecutado:'{ec_s}',
    r:88, thick:15,
    c1:'#a7f3d0', c2:'#6ee7b7',
    dot:'#6ee7b7',
    pctColor:'#065f46',
    execTextColor:'#065f46',
  }},
  {{
    label:'No críticas',
    pct:{pct_ncrit},
    programado:'{pln_s}',
    ejecutado:'{en_s}',
    r:64, thick:15,
    c1:'#bfdbfe', c2:'#93c5fd',
    dot:'#93c5fd',
    pctColor:'#1e40af',
    execTextColor:'#1e40af',
  }},
];

// ── Leyenda ──────────────────────────────────────────────────────────────────
const legendEl = document.getElementById('legend');
segments.forEach((s, idx) => {{
  const el = document.createElement('div');
  el.className = 'legend-item';
  el.dataset.idx = idx;
  el.innerHTML = `
    <div class="legend-top">
      <span class="legend-dot" style="background:${{s.dot}};"></span>
      <span class="legend-name">Actividades ${{s.label}}</span>
    </div>
    <div class="legend-nums">Prog. ${{s.programado}} · Ejec. ${{s.ejecutado}}</div>`;
  legendEl.appendChild(el);
}});

// ── Canvas responsive ─────────────────────────────────────────────────────────
const canvas = document.getElementById('gc');
const ctx    = canvas.getContext('2d');
const ORIG   = 220;   // tamaño de diseño base
let   SIZE   = ORIG;
let   hoveredIdx = -1;

// Radios y grosores en unidades del diseño base (220px)
const BASE_R     = [88, 64];
const BASE_THICK = 18;

function resize() {{
  const wrap = document.getElementById('cwrap');
  const px   = Math.round(wrap.getBoundingClientRect().width);
  SIZE = px > 0 ? px : ORIG;
  const dpr  = window.devicePixelRatio || 1;
  canvas.width  = SIZE * dpr;
  canvas.height = SIZE * dpr;
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  draw(hoveredIdx);
}}

function draw(hovIdx) {{
  const sc = SIZE / ORIG;
  const cx = SIZE / 2, cy = SIZE / 2;
  ctx.clearRect(0, 0, SIZE, SIZE);

  segments.forEach((seg, i) => {{
    const r = BASE_R[i] * sc;
    const tBase = BASE_THICK * sc;
    const t = hovIdx === i ? tBase + 3 * sc : tBase;
    const fillAngle = -Math.PI/2 + (seg.pct/100)*2*Math.PI;

    ctx.beginPath();
    ctx.arc(cx, cy, r, 0, 2*Math.PI);
    ctx.strokeStyle = 'rgba(0,0,0,0.06)';
    ctx.lineWidth = t;
    ctx.lineCap = 'butt';
    ctx.stroke();

    const g = ctx.createLinearGradient(cx-r, cy-r, cx+r, cy+r);
    g.addColorStop(0, seg.c1);
    g.addColorStop(1, seg.c2);
    ctx.beginPath();
    ctx.arc(cx, cy, r, -Math.PI/2, fillAngle, false);
    ctx.strokeStyle = g;
    ctx.lineWidth = t;
    ctx.lineCap = 'round';
    ctx.stroke();

    if (seg.pct > 0.5) {{
      const endX = cx + r * Math.cos(fillAngle);
      const endY = cy + r * Math.sin(fillAngle);
      const mR = t/2 + 5*sc;
      const mg = ctx.createRadialGradient(endX-mR*0.3, endY-mR*0.3, 0, endX, endY, mR);
      mg.addColorStop(0, seg.c1);
      mg.addColorStop(1, seg.c2);
      ctx.beginPath();
      ctx.arc(endX, endY, mR, 0, 2*Math.PI);
      ctx.fillStyle = mg;
      ctx.fill();
      ctx.font = `500 ${{Math.round(9*sc)}}px "Trebuchet MS", sans-serif`;
      ctx.fillStyle = i === 0 ? '#065f46' : '#1e40af';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText(Math.round(seg.pct)+'%', endX, endY);
    }}
  }});
}}

// Observar cambios de tamaño del contenedor
if (window.ResizeObserver) {{
  new ResizeObserver(resize).observe(document.getElementById('cwrap'));
}} else {{
  window.addEventListener('resize', resize);
}}
resize();

// ── Hover ─────────────────────────────────────────────────────────────────────
canvas.addEventListener('mousemove', e => {{
  const sc   = SIZE / ORIG;
  const rect = canvas.getBoundingClientRect();
  const dx   = (e.clientX - rect.left)  * (SIZE / rect.width)  - SIZE/2;
  const dy   = (e.clientY - rect.top)   * (SIZE / rect.height) - SIZE/2;
  const dist = Math.sqrt(dx*dx + dy*dy);
  let found = -1;
  segments.forEach((seg, i) => {{
    const r = BASE_R[i] * sc, t = BASE_THICK * sc;
    if (dist >= r - t/2 - 6*sc && dist <= r + t/2 + 6*sc) found = i;
  }});
  hoveredIdx = found;
  draw(found);
  document.querySelectorAll('.legend-item').forEach((el,i) =>
    el.classList.toggle('active', i === found));
  if (found >= 0) {{
    const s = segments[found];
    document.getElementById('cpct').textContent = Math.round(s.pct)+'%';
    document.getElementById('cpct').style.color = s.pctColor;
    document.getElementById('clbl').textContent = 'actividades '+s.label.toLowerCase();
    canvas.style.cursor = 'pointer';
  }} else {{
    document.getElementById('cpct').textContent = Math.round(TOTAL)+'%';
    document.getElementById('cpct').style.color = '#1a2e1a';
    document.getElementById('clbl').textContent = 'avance general';
    canvas.style.cursor = 'default';
  }}
}});

canvas.addEventListener('mouseleave', () => {{
  hoveredIdx = -1;
  draw(-1);
  document.getElementById('cpct').textContent = Math.round(TOTAL)+'%';
  document.getElementById('cpct').style.color = '#1a2e1a';
  document.getElementById('clbl').textContent = 'avance general';
  document.querySelectorAll('.legend-item').forEach(el => el.classList.remove('active'));
}});
</script>
</body>
</html>"""


def html_supervisores_vertical(
    supervisores: list[str],
    programado: list[float],
    ejecutado: list[float],
    pct: list[float],
    meta: float = 90.0,
    dimmed: bool = False,
    dim_zeros: bool = False,
) -> str:
    """
    Gráfico de barras verticales (bullet) por supervisor.
    Paleta menta cuando pct >= meta, rojo pastel cuando < meta.
    Usar con: st.components.v1.html(html_supervisores_vertical(...), height=420)
    """
    import json

    meta_i = int(meta)

    # Datos serializados para JS
    data_js = json.dumps([
        {
            "name": s,
            "prog": round(float(p), 2),
            "ejec": round(float(e), 2),
            "pct":  round(float(pc), 1),
        }
        for s, p, e, pc in zip(supervisores, programado, ejecutado, pct)
    ])

    total_prog = sum(float(p) for p in programado)
    total_ejec = sum(float(e) for e in ejecutado)
    pct_avg    = round(100 * total_ejec / total_prog, 1) if total_prog > 0 else 0.0
    bajo_meta  = sum(1 for pc in pct if float(pc) < meta)

    return f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<style>
*{{box-sizing:border-box;margin:0;padding:0}}
html,body{{background:transparent;width:100%;height:100%;}}
body{{font-family:'Trebuchet MS',sans-serif;padding:4px 4px;
      height:100%;display:flex;align-items:stretch;}}
.card{{
  background:#ffffff;border:1px solid rgba(110,231,183,0.35);
  border-radius:18px;padding:10px 12px 8px;width:100%;
  box-shadow:0 2px 16px rgba(0,80,40,0.06);
  display:flex;flex-direction:column;position:relative;
}}
.hdr{{display:flex;justify-content:space-between;align-items:flex-start;
      margin-bottom:6px;flex-wrap:wrap;gap:4px;}}
.hdr-title{{font-size:11px;font-weight:600;letter-spacing:.13em;
            text-transform:uppercase;color:#065f46;}}
.hdr-sub{{font-size:9.5px;color:#6b9e80;margin-top:1px;}}
.legend{{display:flex;gap:10px;align-items:center;flex-wrap:wrap;}}
.leg{{display:flex;align-items:center;gap:4px;font-size:9.5px;color:#4a6e5e;}}
.leg-dot{{width:7px;height:7px;border-radius:50%;}}
.chart-wrap{{position:relative;flex:1;min-height:80px;}}
</style>
</head>
<body>
<div class="card">
  {_dim_overlay(dimmed)}
  <div class="hdr">
    <div>
      <div class="hdr-title">Cumplimiento por Supervisor</div>
    </div>
    <div class="legend">
      <div class="leg">
        <div class="leg-dot" style="background:rgba(110,231,183,0.5);border:1.5px solid #6ee7b7;"></div>
        Programado
      </div>
      <div class="leg">
        <div class="leg-dot" style="background:#047857;"></div>
        Ejecutado
      </div>
      <div class="leg">
        <span style="font-size:11px;">🏆</span>
        Meta ≥ {meta_i}%
      </div>
    </div>
  </div>
  <div class="chart-wrap">
    <svg id="main-svg" width="100%" style="overflow:visible;display:block;"></svg>
  </div>
</div>

<script>
const DATA      = {data_js};
const META      = {meta};
const DIM_ZEROS = {'true' if dim_zeros else 'false'};

function fmtN(n) {{
  return Math.round(n).toString().replace(/\\B(?=(\\d{{3}})+(?!\\d))/g, '.');
}}
function pctColor(p) {{ return p >= META ? '#065f46' : '#dc2626'; }}

function render() {{
  const svg  = document.getElementById('main-svg');
  const W    = svg.parentElement.getBoundingClientRect().width || 480;
  const Hbox = svg.parentElement.getBoundingClientRect().height || 260;

  const n      = DATA.length;
  const pl = 10, pr = 10, pt = 44, pb = 48;
  const chartW = W - pl - pr;
  const chartH = Math.max(60, Hbox - pt - pb - 4);
  const H      = pt + chartH + pb;

  // ── Dimensiones de barras agrupadas ─────────────────────────────────
  const colW     = chartW / n;
  const pairW    = colW * 0.64;
  const innerGap = 0;
  const bW       = pairW / 2;
  const rr       = 2;

  const maxV = Math.max(...DATA.map(d => Math.max(d.prog, d.ejec))) * 1.08 || 1;
  const yS   = v => pt + chartH - (v / maxV) * chartH;
  const bY   = pt + chartH;

  svg.setAttribute('viewBox', `0 0 ${{W}} ${{H}}`);
  svg.setAttribute('height', H);

  // ── Defs ──────────────────────────────────────────────────────────────
  let defs = '<defs>';
  DATA.forEach((d, i) => {{
    const mint = d.pct >= META;
    const cx   = pl + i * colW + colW / 2;
    const pX   = cx - pairW / 2;
    const eX   = pX + bW + innerGap;

    // Prog gradient (mint si cumple, rojo si no)
    defs += `<linearGradient id="pg${{i}}" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="${{mint ? 'rgba(167,243,208,0.70)' : 'rgba(252,165,165,0.60)'}}"/>
      <stop offset="100%" stop-color="${{mint ? 'rgba(110,231,183,0.40)' : 'rgba(248,113,113,0.35)'}}"/>
    </linearGradient>`;
    // Ejec gradient
    defs += `<linearGradient id="eg${{i}}" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="${{mint ? '#6ee7b7' : '#fca5a5'}}"/>
      <stop offset="100%" stop-color="${{mint ? '#34d399' : '#f87171'}}"/>
    </linearGradient>`;
    // ClipPaths individuales
    defs += `<clipPath id="cp${{i}}"><rect x="${{pX}}"  y="0" width="${{bW}}" height="${{chartH+pt+4}}"/></clipPath>`;
    defs += `<clipPath id="ce${{i}}"><rect x="${{eX}}"  y="0" width="${{bW}}" height="${{chartH+pt+4}}"/></clipPath>`;
  }});
  defs += '</defs>';

  // ── Baseline ──────────────────────────────────────────────────────────
  let out = defs;
  out += `<line x1="${{pl}}" y1="${{bY}}" x2="${{W-pr}}" y2="${{bY}}"
    stroke="rgba(110,231,183,0.30)" stroke-width="1.5" stroke-linecap="round"/>`;

  DATA.forEach((d, i) => {{
    const cx   = pl + i * colW + colW / 2;
    const pX   = cx - pairW / 2;
    const eX   = pX + bW + innerGap;
    const pCx  = pX + bW / 2;
    const eCx  = eX + bW / 2;
    const mint = d.pct >= META;

    const pY    = yS(d.prog);
    const eY    = d.ejec > 0 ? yS(d.ejec) : bY;
    const progH = bY - pY;
    const ejecH = bY - eY;

    // Opacidad individual según dim_zeros
    const grpOpacity = (DIM_ZEROS && d.prog === 0) ? '0.22' : '1';
    out += `<g opacity="${{grpOpacity}}">`;

    // ── Barra Programado ──────────────────────────────────────────────
    out += `<rect x="${{pX}}" y="${{pY}}" width="${{bW}}" height="${{progH}}" rx="${{rr}}"
      fill="url(#pg${{i}})" stroke="${{mint ? 'rgba(110,231,183,0.50)' : 'rgba(248,113,113,0.45)'}}" stroke-width="1"
      clip-path="url(#cp${{i}})"/>`;

    out += `<text x="${{pCx}}" y="${{pY - 5}}" text-anchor="middle"
      font-size="10" fill="${{mint ? '#6b9e80' : '#f87171'}}" font-weight="600"
      font-family="Trebuchet MS,sans-serif">${{fmtN(d.prog)}}</text>`;

    // ── Barra Ejecutado ───────────────────────────────────────────────
    if (d.ejec > 0) {{
      out += `<rect x="${{eX}}" y="${{eY}}" width="${{bW}}" height="${{ejecH}}" rx="${{rr}}"
        fill="url(#eg${{i}})" clip-path="url(#ce${{i}})"/>`;
      out += `<line x1="${{eX + bW*0.2}}" y1="${{eY+1.5}}" x2="${{eX + bW*0.8}}" y2="${{eY+1.5}}"
        stroke="rgba(255,255,255,0.50)" stroke-width="1.5" stroke-linecap="round"/>`;
    }}

    out += `<text x="${{eCx}}" y="${{eY - 5}}" text-anchor="middle"
      font-size="10" font-weight="600" fill="${{mint ? '#34d399' : '#dc2626'}}"
      font-family="Trebuchet MS,sans-serif">${{fmtN(d.ejec)}}</text>`;

    // ── % en fila fija al tope del área
    out += `<text x="${{cx}}" y="${{pt - 6}}" text-anchor="middle"
      font-size="13" font-weight="700" fill="${{pctColor(d.pct)}}"
      font-family="Trebuchet MS,sans-serif">${{Math.round(d.pct)}}%</text>`;

    // ── Nombre supervisor ─────────────────────────────────────────────
    const parts = d.name.split(' ');
    out += `<text x="${{cx}}" y="${{bY + 18}}" text-anchor="middle"
      font-size="12" font-weight="700" fill="#065f46"
      font-family="Trebuchet MS,sans-serif">${{parts[0] || ''}}</text>`;
    if (parts.length > 1) {{
      out += `<text x="${{cx}}" y="${{bY + 31}}" text-anchor="middle"
        font-size="10" fill="#6b9e80"
        font-family="Trebuchet MS,sans-serif">${{parts.slice(1).join(' ')}}</text>`;
    }}

    out += `</g>`;
  }});

  svg.innerHTML = out;
}}

if (window.ResizeObserver) {{
  new ResizeObserver(render).observe(document.getElementById('main-svg').parentElement);
}} else {{
  window.addEventListener('resize', render);
}}
render();
</script>
</body>
</html>"""


# ── Paleta de colores naturales por cultivo ────────────────────────────────
_CULTIVO_PALETTE = {
    "pitahaya": {"main": "#fb7185", "mid": "#fda4af", "light": "#fff1f2", "text": "#be123c"},
    "palto":    {"main": "#34d399", "mid": "#6ee7b7", "light": "#ecfdf5", "text": "#065f46"},
    "arandano": {"main": "#a78bfa", "mid": "#c4b5fd", "light": "#f5f3ff", "text": "#5b21b6"},
    "citricos": {"main": "#fb923c", "mid": "#fdba74", "light": "#fff7ed", "text": "#9a3412"},
    "default":  {"main": "#67e8f9", "mid": "#a5f3fc", "light": "#ecfeff", "text": "#0e7490"},
}

def _cult_palette(name: str) -> dict:
    import unicodedata
    n = unicodedata.normalize("NFD", name.lower())
    n = "".join(c for c in n if unicodedata.category(c) != "Mn")
    for k, v in _CULTIVO_PALETTE.items():
        if k != "default" and k in n:
            return v
    return _CULTIVO_PALETTE["default"]


def html_cultivos_bars(
    cultivos: list[str],
    pct: list[float],
    programado: list[float],
    ejecutado: list[float],
    dimmed: bool = False,
    dim_zeros: bool = False,
) -> str:
    """
    Barras horizontales con colores naturales de cada fruta. Sin meta, solo % avance.
    Usar con: st.components.v1.html(html_cultivos_bars(...), height=480)
    """
    import json

    total_prog = sum(float(p) for p in programado)
    total_ejec = sum(float(e) for e in ejecutado)
    pct_avg    = round(100 * total_ejec / total_prog, 1) if total_prog > 0 else 0.0
    max_pct    = max((float(p) for p in pct), default=1) or 1

    data_js = json.dumps([
        {
            "name":  c,
            "pct":   round(float(p), 1),
            "prog":  round(float(pr), 1),
            "ejec":  round(float(e), 1),
            "main":  _cult_palette(c)["main"],
            "mid":   _cult_palette(c)["mid"],
            "light": _cult_palette(c)["light"],
            "text":  _cult_palette(c)["text"],
        }
        for c, p, pr, e in zip(cultivos, pct, programado, ejecutado)
    ])

    return f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<style>
*{{box-sizing:border-box;margin:0;padding:0}}
html,body{{background:transparent;width:100%;height:100%;}}
body{{font-family:'Trebuchet MS',sans-serif;padding:4px 4px;
      height:100%;display:flex;align-items:stretch;}}
.card{{
  background:#fff;border:1px solid rgba(110,231,183,0.35);
  border-radius:18px;padding:10px 12px 8px;width:100%;
  box-shadow:0 2px 16px rgba(0,80,40,0.06);
  display:flex;flex-direction:column;position:relative;
}}
.hdr-title{{font-size:11px;font-weight:600;letter-spacing:.13em;
  text-transform:uppercase;color:#065f46;margin-bottom:6px;}}
.bars{{display:flex;flex-direction:column;gap:22px;flex:1;justify-content:center;}}
.bar-row{{display:flex;flex-direction:column;gap:5px;}}
/* Fila superior: punto + nombre (izq) | % grande (der) */
.bar-meta{{display:flex;align-items:baseline;justify-content:space-between;gap:6px;}}
.bar-name{{display:flex;align-items:center;gap:6px;
  font-size:12px;font-weight:700;color:#1a2e22;white-space:nowrap;}}
.bar-dot{{width:10px;height:10px;border-radius:50%;flex-shrink:0;}}
.bar-pct{{font-size:16px;font-weight:800;line-height:1;flex-shrink:0;}}
/* Barra */
.bar-track{{width:100%;height:10px;border-radius:99px;overflow:hidden;}}
.bar-fill{{height:100%;border-radius:99px;width:0%;
           transition:width .9s cubic-bezier(.16,1,.3,1);
           position:relative;overflow:hidden;}}
.bar-fill::after{{
  content:'';position:absolute;top:0;left:-40%;width:28%;height:100%;
  background:rgba(255,255,255,0.30);transform:skewX(-18deg);
  animation:barShine 2.8s ease-in-out infinite;
}}
/* Sub-etiqueta prog/ejec debajo de la barra */
.bar-nums{{display:flex;justify-content:space-between;
  font-size:8.5px;color:#9bb8a8;}}
@keyframes barShine{{0%{{left:-40%}} 55%,100%{{left:115%}}}}
</style>
</head>
<body>
<div class="card">
  {_dim_overlay(dimmed)}
  <div class="hdr-title">Avance por Cultivo</div>
  <div class="bars" id="bars-container"></div>
</div>
<script>
const DATA    = {data_js};
const MAX_PCT   = {max_pct};
const DIM_ZEROS = {'true' if dim_zeros else 'false'};

function fmtN(n) {{
  return Math.round(n).toString().replace(/\\B(?=(\\d{{3}})+(?!\\d))/g, '.');
}}

function buildBars() {{
  const c = document.getElementById('bars-container');
  c.innerHTML = '';
  DATA.forEach((d, idx) => {{
    const barW = Math.min((d.pct / MAX_PCT) * 100, 100).toFixed(2);
    const row  = document.createElement('div');
    if (DIM_ZEROS && d.prog === 0) row.style.opacity = '0.22';
    row.className = 'bar-row';
    row.innerHTML = `
      <div class="bar-meta">
        <div class="bar-name">
          <div class="bar-dot"
            style="background:${{d.mid}};box-shadow:0 0 0 3px ${{d.light}};"></div>
          ${{d.name}}
          <span style="font-size:9.5px;font-weight:600;color:#6b9e80;margin-left:5px;white-space:nowrap;">
            Prog. ${{fmtN(d.prog)}} · Ejec. ${{fmtN(d.ejec)}}
          </span>
        </div>
        <div class="bar-pct" style="color:${{d.text}}">${{Math.round(d.pct)}}%</div>
      </div>
      <div class="bar-track" style="background:${{d.light}}">
        <div class="bar-fill" id="bf${{idx}}"
          style="background:linear-gradient(90deg,${{d.mid}},${{d.main}})"></div>
      </div>`;
    c.appendChild(row);
    requestAnimationFrame(() => requestAnimationFrame(() => {{
      const el = document.getElementById('bf' + idx);
      if (el) el.style.width = barW + '%';
    }}));
  }});
}}
buildBars();
</script>
</body>
</html>"""


def html_fundos_ranking(
    fundos: list[str],
    pct: list[float],
    programado: list[float],
    ejecutado: list[float],
    meta: float = 90.0,
    dimmed: bool = False,
    dim_zeros: bool = False,
) -> str:
    """
    Ranking horizontal de fundos ordenado de mayor a menor.
    Verde si pct >= meta, rojo si pct < meta.
    Counts (Prog./Ejec.) inline junto al nombre del fundo.
    La zona de filas es scrolleable si hay muchos fundos.
    """
    import json

    data = sorted(
        [
            {
                "name": f,
                "pct":  round(float(p), 1),
                "prog": int(round(float(pr))),
                "ejec": int(round(float(e))),
            }
            for f, p, pr, e in zip(fundos, pct, programado, ejecutado)
        ],
        key=lambda x: x["pct"],
        reverse=True,
    )
    data_js = json.dumps(data)
    meta_i  = int(meta)
    max_pct = max((d["pct"] for d in data), default=1) or 1

    return f"""<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8">
<style>
*{{box-sizing:border-box;margin:0;padding:0;}}
html,body{{background:transparent;height:100%;font-family:'Trebuchet MS',sans-serif;}}
body{{padding:4px;display:flex;align-items:stretch;}}
.card{{
  background:#fff;border:1px solid rgba(110,231,183,.38);
  border-radius:18px;padding:12px 16px 10px;width:100%;
  box-shadow:0 2px 14px rgba(0,80,40,.06);
  display:flex;flex-direction:column;overflow:hidden;
  position:relative;
}}
.hdr{{
  display:flex;justify-content:space-between;align-items:center;
  margin-bottom:10px;flex-shrink:0;
}}
.title{{font-size:11px;font-weight:700;letter-spacing:.12em;
        text-transform:uppercase;color:#065f46;}}
.meta-badge{{display:none;}}
/* zona scrolleable */
.rows{{
  display:flex;flex-direction:column;gap:0;
  overflow-y:auto;flex:1;
  scrollbar-width:thin;
  scrollbar-color:rgba(110,231,183,.4) transparent;
}}
.rows::-webkit-scrollbar{{width:4px;}}
.rows::-webkit-scrollbar-track{{background:transparent;}}
.rows::-webkit-scrollbar-thumb{{background:rgba(110,231,183,.4);border-radius:99px;}}
/* cada fila */
.row{{
  display:grid;grid-template-columns:1fr auto;
  gap:8px;align-items:center;
  padding:11px 0;
  border-bottom:1px solid rgba(110,231,183,.12);
}}
.row:last-child{{border-bottom:none;}}
.left{{display:flex;flex-direction:column;gap:5px;}}
/* nombre + counts inline */
.name-line{{display:flex;align-items:baseline;gap:6px;flex-wrap:wrap;}}
.name{{font-size:11px;font-weight:700;color:#1a2e22;white-space:nowrap;}}
.counts{{
  font-size:8.5px;font-weight:600;
  color:#6b9e80;white-space:nowrap;
}}
/* barra */
.bar-bg{{height:10px;border-radius:99px;overflow:hidden;position:relative;}}
.bar-fill{{
  height:100%;border-radius:99px;width:0;
  transition:width .8s cubic-bezier(.16,1,.3,1);
  position:relative;overflow:hidden;
}}
.bar-fill::after{{
  content:'';position:absolute;top:0;left:-35%;width:25%;height:100%;
  background:rgba(255,255,255,.32);transform:skewX(-15deg);
  animation:shine 2.8s ease-in-out infinite;
}}
@keyframes shine{{0%{{left:-35%}}60%,100%{{left:110%}}}}
/* % derecha */
.pct-lbl{{font-size:14px;font-weight:800;line-height:1;text-align:right;min-width:38px;}}
</style></head>
<body>
<div class="card">
  {_dim_overlay(dimmed)}
  <div class="hdr">
    <div class="title">Fundos · Cumplimiento</div>
    <div class="meta-badge">Meta {meta_i}%</div>
  </div>
  <div class="rows" id="rows"></div>
</div>
<script>
const DATA      = {data_js};
const META      = {meta};
const MAX_PCT   = {max_pct};
const DIM_ZEROS = {'true' if dim_zeros else 'false'};

function fmtN(n){{return n.toString().replace(/\\B(?=(\\d{{3}})+(?!\\d))/g,'.');}}

const rows = document.getElementById('rows');
DATA.forEach((d, idx) => {{
  const mint   = d.pct >= META;
  const barPct = Math.min((d.pct / MAX_PCT) * 100, 100).toFixed(1);
  const pctCol = mint ? '#065f46' : '#dc2626';
  const bgCol  = mint ? 'rgba(167,243,208,.18)' : 'rgba(252,165,165,.15)';
  const grad   = mint
    ? 'linear-gradient(90deg,#a7f3d0,#34d399)'
    : 'linear-gradient(90deg,#fca5a5,#ef4444)';

  const row = document.createElement('div');
  row.className = 'row';
  if (DIM_ZEROS && d.prog === 0) row.style.opacity = '0.22';
  row.innerHTML = `
    <div class="left">
      <div class="name-line">
        <span class="name">${{d.name}}</span>
        <span class="counts">Prog. ${{fmtN(d.prog)}} · Ejec. ${{fmtN(d.ejec)}}</span>
      </div>
      <div class="bar-bg" style="background:${{bgCol}}">
        <div class="bar-fill" id="bf${{idx}}" style="background:${{grad}}"></div>
      </div>
    </div>
    <div class="pct-lbl" style="color:${{pctCol}}">${{Math.round(d.pct)}}%</div>`;
  rows.appendChild(row);

  requestAnimationFrame(() => requestAnimationFrame(() => {{
    const el = document.getElementById('bf' + idx);
    if (el) el.style.width = barPct + '%';
  }}));
}});
</script>
</body></html>"""
