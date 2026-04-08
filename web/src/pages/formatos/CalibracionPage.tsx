import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";
import {
  apiCalibraciones,
  apiCalibracionAprobar,
  apiCalibracionFormatoHtmlPost,
  apiCalibracionFormatoPdfPost,
  type CalibracionAprobacionMeta,
  type CalibracionFormatoBody,
} from "../../api";
import { useAuth } from "../../auth/AuthContext";
import "./CalibracionPage.css";

const LS_FIRMA = "msaas_calib_firma_data_uri";
const LS_NOMBRE = "msaas_calib_nombre_supervisor";

type Row = Record<string, string | number | null | undefined>;

type GrupoCalib = {
  recId: string;
  fundo: string;
  parcela: string;
  fc_serie: string;
  fecha: string;
  nPruebas: number;
  margenUlt: string;
  estadoLabel: string;
};

/** Misma clave que Streamlit/Python: fundo__parcela__fc_serie__YYYY-MM-DD */
function calibracionRecId(fundo: string, parcela: string, fc_serie: string, fecha: string): string {
  const d = (fecha || "").slice(0, 10);
  return `${fundo}__${parcela}__${fc_serie}__${d}`;
}

function fechaDateKey(v: string | number | null | undefined): string {
  if (v === null || v === undefined) return "";
  const s = String(v);
  const m = s.match(/^(\d{4}-\d{2}-\d{2})/);
  return m ? m[1] : s.slice(0, 10);
}

function strCell(v: unknown): string {
  if (v === null || v === undefined) return "";
  return String(v);
}

function pickUltimaPrueba(g: Row[]): Row {
  const scored = g.map((row) => ({
    row,
    p: Number(row.prueba),
  }));
  const valid = scored.filter((x) => !Number.isNaN(x.p));
  if (valid.length === 0) return g[g.length - 1];
  valid.sort((a, b) => a.p - b.p);
  return valid[valid.length - 1].row;
}

function groupCalibraciones(rows: Row[]): GrupoCalib[] {
  const map = new Map<string, Row[]>();
  for (const row of rows) {
    const fk = fechaDateKey(row.fecha as string);
    const fundo = strCell(row.fundo);
    const parcela = strCell(row.parcela);
    const fc = strCell(row.fc_serie);
    const key = `${fundo}\t${parcela}\t${fc}\t${fk}`;
    const arr = map.get(key) ?? [];
    arr.push(row);
    map.set(key, arr);
  }
  const out: GrupoCalib[] = [];
  for (const [, g] of map) {
    const r0 = g[0];
    const ult = pickUltimaPrueba(g);
    const err = ult.margen_error;
    let margenUlt = "—";
    if (err !== null && err !== undefined && err !== "") {
      const n = Number(err);
      if (!Number.isNaN(n)) margenUlt = `${n >= 0 ? "+" : ""}${n.toFixed(2)}%`;
    }
    const estadoRaw = strCell(ult.estado).toLowerCase();
    let estadoLabel = "Pendiente";
    if (estadoRaw === "aprobado") estadoLabel = "En rango";
    else if (estadoRaw === "rechazado") estadoLabel = "Fuera de rango";
    const fundo = strCell(r0.fundo);
    const parcela = strCell(r0.parcela);
    const fc_serie = strCell(r0.fc_serie);
    const fecha = fechaDateKey(r0.fecha);
    out.push({
      recId: calibracionRecId(fundo, parcela, fc_serie, fecha),
      fundo,
      parcela,
      fc_serie,
      fecha,
      nPruebas: g.length,
      margenUlt,
      estadoLabel,
    });
  }
  out.sort((a, b) => (a.fecha < b.fecha ? 1 : a.fecha > b.fecha ? -1 : 0));
  return out;
}

function estadoPillClass(label: string): string {
  const t = label.toLowerCase();
  if (t === "en rango") return "calib-pill--ok";
  if (t === "fuera de rango") return "calib-pill--bad";
  return "calib-pill--pend";
}

function vbFormatoPill(meta: CalibracionAprobacionMeta | undefined): { label: string; cls: string } {
  if (!meta) return { label: "Pendiente", cls: "calib-pill--vb-pend" };
  if (meta.con_firma) return { label: "Aprobado", cls: "calib-pill--vb-ok" };
  return { label: "VB sin firma", cls: "calib-pill--vb-warn" };
}

function fmtDateDisplay(fecha: string): string {
  if (!fecha || fecha.length < 10) return "—";
  const [y, m, d] = fecha.slice(0, 10).split("-");
  return `${d}/${m}/${y}`;
}

const ESTADO_FILTRO_OPTS = [
  { value: "Todos", label: "Todos" },
  { value: "aprobado", label: "En rango" },
  { value: "rechazado", label: "Fuera de rango" },
  { value: "pendiente", label: "Pendiente" },
] as const;

function applyCalibFilters(
  rows: Row[],
  opts: {
    fecha: string;
    fundo: string;
    parcelaFertiducto: string;
    fcSerie: string;
    estado: string;
  },
): Row[] {
  return rows.filter((row) => {
    if (opts.fecha && fechaDateKey(row.fecha) !== opts.fecha) return false;
    if (opts.fundo !== "Todos" && strCell(row.fundo) !== opts.fundo) return false;
    if (opts.parcelaFertiducto !== "Todos") {
      const p = strCell(row.parcela);
      const fd = strCell(row.fertiducto);
      if (p !== opts.parcelaFertiducto && fd !== opts.parcelaFertiducto) return false;
    }
    if (opts.fcSerie !== "Todos" && strCell(row.fc_serie) !== opts.fcSerie) return false;
    if (opts.estado !== "Todos" && strCell(row.estado).toLowerCase() !== opts.estado) return false;
    return true;
  });
}

function sortedUnique(vals: Iterable<string>): string[] {
  return [...new Set([...vals].filter(Boolean))].sort((a, b) => a.localeCompare(b, "es"));
}

function formatoBody(
  g: GrupoCalib,
  dias: number,
  firmaDataUri: string | null,
  nombreSupervisor: string,
  incluirVb: boolean,
): CalibracionFormatoBody {
  return {
    dias,
    fundo: g.fundo,
    parcela: g.parcela,
    fc_serie: g.fc_serie,
    fecha: g.fecha,
    firma_supervisor: incluirVb ? firmaDataUri || null : null,
    nombre_supervisor: incluirVb ? nombreSupervisor : "",
    incluir_vb: incluirVb,
  };
}

type ModalProps = {
  dias: number;
  g: GrupoCalib;
  firmaDataUri: string | null;
  nombreSupervisor: string;
  vbServidor?: CalibracionAprobacionMeta;
  onVbPersistido: (meta: CalibracionAprobacionMeta) => void;
  onClose: () => void;
};

function CalibFormatoModal({
  dias,
  g,
  firmaDataUri,
  nombreSupervisor,
  vbServidor,
  onVbPersistido,
  onClose,
}: ModalProps) {
  const { user } = useAuth();
  const [vbAplicado, setVbAplicado] = useState(() => Boolean(vbServidor));
  const [aprobando, setAprobando] = useState(false);
  const [previewHtml, setPreviewHtml] = useState<string | null>(null);
  const [previewErr, setPreviewErr] = useState("");
  const [previewLoading, setPreviewLoading] = useState(true);
  const gRef = useRef(g);
  gRef.current = g;
  const grupoId = g.recId;

  useEffect(() => {
    if (vbServidor) setVbAplicado(true);
  }, [vbServidor]);

  useEffect(() => {
    const prev = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.body.style.overflow = prev;
    };
  }, []);

  useEffect(() => {
    const h = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, [onClose]);

  useEffect(() => {
    let cancel = false;
    setPreviewLoading(true);
    setPreviewErr("");
    setPreviewHtml(null);

    void (async () => {
      try {
        const html = await apiCalibracionFormatoHtmlPost(
          formatoBody(gRef.current, dias, firmaDataUri, nombreSupervisor, vbAplicado),
        );
        if (cancel) return;
        if (!html || html.trim().length < 80) {
          setPreviewErr("El servidor devolvió un HTML vacío o incompleto.");
          return;
        }
        setPreviewHtml(html);
      } catch (e) {
        if (!cancel) setPreviewErr(e instanceof Error ? e.message : "Error al cargar la vista previa");
      } finally {
        if (!cancel) setPreviewLoading(false);
      }
    })();

    return () => {
      cancel = true;
    };
  }, [dias, grupoId, firmaDataUri, nombreSupervisor, vbAplicado]);

  const onAprobar = async () => {
    setAprobando(true);
    try {
      await apiCalibracionAprobar({
        fundo: g.fundo,
        parcela: g.parcela,
        fc_serie: g.fc_serie,
        fecha: g.fecha,
        supervisor: nombreSupervisor,
        firma_supervisor: firmaDataUri || null,
      });
      setVbAplicado(true);
      const sup =
        nombreSupervisor.trim() ||
        (user?.name || "").trim() ||
        (user?.username || "").trim() ||
        "";
      onVbPersistido({
        supervisor: sup,
        con_firma: Boolean(firmaDataUri),
      });
    } catch (e) {
      window.alert(e instanceof Error ? e.message : "No se pudo guardar la aprobación");
    } finally {
      setAprobando(false);
    }
  };

  const download = async (kind: "html" | "pdf") => {
    const body = formatoBody(g, dias, firmaDataUri, nombreSupervisor, vbAplicado);
    try {
      if (kind === "html") {
        const html = await apiCalibracionFormatoHtmlPost(body);
        const blob = new Blob([html], { type: "text/html;charset=utf-8" });
        const base = `calibracion_${g.fundo}_${g.fecha}`.replace(/[^\w.\-]+/g, "_").slice(0, 120);
        const a = document.createElement("a");
        a.href = URL.createObjectURL(blob);
        a.download = `${base}.html`;
        a.click();
        URL.revokeObjectURL(a.href);
      } else {
        const blob = await apiCalibracionFormatoPdfPost(body);
        const base = `calibracion_${g.fundo}_${g.fecha}`.replace(/[^\w.\-]+/g, "_").slice(0, 120);
        const a = document.createElement("a");
        a.href = URL.createObjectURL(blob);
        a.download = `${base}.pdf`;
        a.click();
        URL.revokeObjectURL(a.href);
      }
    } catch (e) {
      window.alert(
        kind === "pdf"
          ? `No se pudo generar el PDF.\n${e instanceof Error ? e.message : ""}`
          : `No se pudo descargar el HTML.\n${e instanceof Error ? e.message : ""}`,
      );
    }
  };

  const openHtmlTab = async () => {
    try {
      const html = await apiCalibracionFormatoHtmlPost(formatoBody(g, dias, firmaDataUri, nombreSupervisor, vbAplicado));
      const w = window.open("", "_blank");
      if (w) {
        w.document.open();
        w.document.write(html);
        w.document.close();
        return;
      }
      const blob = new Blob([html], { type: "text/html;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      window.open(url, "_blank", "noopener,noreferrer");
      window.setTimeout(() => URL.revokeObjectURL(url), 120_000);
    } catch (e) {
      window.alert(e instanceof Error ? e.message : "Error al abrir HTML");
    }
  };

  return (
    <div className="calib-modal-overlay" onClick={onClose} role="presentation">
      <div
        className="calib-modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby="calib-modal-title"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="calib-modal-bar">
          <h2 id="calib-modal-title" className="calib-modal-title">
            Formato de calibración
          </h2>
          <p className="calib-modal-sub">
            {g.fundo} · {g.parcela} · {fmtDateDisplay(g.fecha)}
          </p>
          <div className="calib-modal-actions">
            <button type="button" className="calib-btn-ghost" onClick={() => void openHtmlTab()}>
              Abrir HTML
            </button>
            <button type="button" className="calib-btn-ghost" onClick={() => void download("html")}>
              Descargar HTML
            </button>
            <button
              type="button"
              className="calib-btn-aprobar"
              onClick={() => void onAprobar()}
              disabled={aprobando}
            >
              {aprobando ? "Guardando…" : "APROBAR"}
            </button>
            {vbAplicado && (
              <span className="calib-vb-badge" title="V.B. en vista previa y descargas">
                V.B. en documento
              </span>
            )}
            <button type="button" className="calib-btn-primary" onClick={() => void download("pdf")}>
              Descargar PDF
            </button>
            <button type="button" className="calib-btn-close" onClick={onClose} aria-label="Cerrar">
              ×
            </button>
          </div>
          <p className="calib-modal-vb-hint">
            <strong>APROBAR</strong> guarda la aprobación en disco (mismo archivo que usa Streamlit), actualiza la columna
            «VB formato» y aplica firma y nombre en vista previa y descargas. Sin pulsarlo, el formato va sin V.B.
          </p>
        </div>
        <div className="calib-modal-frame">
          {previewLoading && <div className="calib-preview-loading">Cargando vista previa…</div>}
          {previewErr && <div className="calib-preview-err">{previewErr}</div>}
          {!previewLoading && !previewErr && previewHtml !== null && (
            <iframe
              title="Formato de calibración"
              srcDoc={previewHtml}
              className="calib-modal-iframe"
            />
          )}
        </div>
      </div>
    </div>
  );
}

const MAX_FIRMA_BYTES = 1_800_000;

export default function CalibracionPage() {
  const { user } = useAuth();
  const [dias, setDias] = useState(30);
  const [rows, setRows] = useState<Row[]>([]);
  const [err, setErr] = useState("");
  const [loading, setLoading] = useState(false);
  const [preview, setPreview] = useState<GrupoCalib | null>(null);
  const [aprobMap, setAprobMap] = useState<Record<string, CalibracionAprobacionMeta>>({});

  const [filtroFecha, setFiltroFecha] = useState("");
  const [filtroFundo, setFiltroFundo] = useState("Todos");
  const [filtroParcelaFd, setFiltroParcelaFd] = useState("Todos");
  const [filtroFc, setFiltroFc] = useState("Todos");
  const [filtroEstado, setFiltroEstado] = useState("Todos");

  const [firmaDataUri, setFirmaDataUri] = useState<string | null>(() => localStorage.getItem(LS_FIRMA));
  const [nombreSupervisor, setNombreSupervisor] = useState(() => localStorage.getItem(LS_NOMBRE) ?? "");
  const [firmaPanelExpanded, setFirmaPanelExpanded] = useState(true);

  useEffect(() => {
    if (localStorage.getItem(LS_NOMBRE) === null && user?.name) {
      setNombreSupervisor(user.name);
    }
  }, [user?.name]);

  useEffect(() => {
    if (firmaDataUri) localStorage.setItem(LS_FIRMA, firmaDataUri);
    else localStorage.removeItem(LS_FIRMA);
  }, [firmaDataUri]);

  useEffect(() => {
    localStorage.setItem(LS_NOMBRE, nombreSupervisor);
  }, [nombreSupervisor]);

  const opcionesFundo = useMemo(() => ["Todos", ...sortedUnique(rows.map((r) => strCell(r.fundo)))], [rows]);

  const opcionesParcelaFd = useMemo(() => {
    const set = new Set<string>();
    for (const r of rows) {
      const p = strCell(r.parcela);
      const fd = strCell(r.fertiducto);
      if (p) set.add(p);
      if (fd) set.add(fd);
    }
    return ["Todos", ...[...set].sort((a, b) => a.localeCompare(b, "es"))];
  }, [rows]);

  const opcionesFc = useMemo(() => ["Todos", ...sortedUnique(rows.map((r) => strCell(r.fc_serie)))], [rows]);

  const filteredRows = useMemo(
    () =>
      applyCalibFilters(rows, {
        fecha: filtroFecha,
        fundo: filtroFundo,
        parcelaFertiducto: filtroParcelaFd,
        fcSerie: filtroFc,
        estado: filtroEstado,
      }),
    [rows, filtroFecha, filtroFundo, filtroParcelaFd, filtroFc, filtroEstado],
  );

  const grupos = useMemo(() => groupCalibraciones(filteredRows), [filteredRows]);

  const load = useCallback(async () => {
    setLoading(true);
    setErr("");
    try {
      const j = await apiCalibraciones(dias);
      setRows(j.rows as Row[]);
      setAprobMap((j.aprobaciones as Record<string, CalibracionAprobacionMeta>) ?? {});
      if (j.error) setErr(j.error);
    } catch {
      setErr("No autorizado o error de red");
      setRows([]);
      setAprobMap({});
    } finally {
      setLoading(false);
    }
  }, [dias]);

  useEffect(() => {
    void load();
  }, [load]);

  const onFirmaFile = (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0];
    e.target.value = "";
    if (!f) return;
    if (f.size > MAX_FIRMA_BYTES) {
      window.alert("La imagen es demasiado grande (máx. ~1,8 MB).");
      return;
    }
    if (!/^image\/(png|jpeg|jpg|gif|webp)$/i.test(f.type)) {
      window.alert("Use PNG, JPEG, GIF o WebP.");
      return;
    }
    const reader = new FileReader();
    reader.onload = () => {
      const data = reader.result;
      if (typeof data === "string" && data.startsWith("data:image/")) setFirmaDataUri(data);
    };
    reader.readAsDataURL(f);
  };

  const clearFirma = () => setFirmaDataUri(null);

  const openPreview = (g: GrupoCalib) => setPreview(g);

  const shown = grupos.slice(0, 500);

  return (
    <div className="calib">
      <div className="calib-head">
        <Link className="calib-back" to="/formatos">
          ← Formatos
        </Link>
        <h1>Calibración de fertímetros</h1>
        <p>Datos desde Python / SQL (misma lógica que el panel Streamlit). Cada fila es una sesión de calibración.</p>
      </div>

      <div className="calib-toolbar calib-toolbar--filters">
        <label>
          Período
          <select value={dias} onChange={(e) => setDias(Number(e.target.value))} disabled={loading}>
            {[7, 15, 30, 60, 90].map((d) => (
              <option key={d} value={d}>
                Últimos {d} días
              </option>
            ))}
          </select>
        </label>
        <label>
          Fecha
          <input
            type="date"
            value={filtroFecha}
            onChange={(e) => setFiltroFecha(e.target.value)}
            disabled={loading}
          />
        </label>
        <label>
          Fundo o sub fundo
          <select value={filtroFundo} onChange={(e) => setFiltroFundo(e.target.value)} disabled={loading}>
            {opcionesFundo.map((o) => (
              <option key={o} value={o}>
                {o}
              </option>
            ))}
          </select>
        </label>
        <label>
          Parcela o fertiducto
          <select value={filtroParcelaFd} onChange={(e) => setFiltroParcelaFd(e.target.value)} disabled={loading}>
            {opcionesParcelaFd.map((o) => (
              <option key={o} value={o}>
                {o}
              </option>
            ))}
          </select>
        </label>
        <label>
          FC serie
          <select value={filtroFc} onChange={(e) => setFiltroFc(e.target.value)} disabled={loading}>
            {opcionesFc.map((o) => (
              <option key={o} value={o}>
                {o}
              </option>
            ))}
          </select>
        </label>
        <label>
          Estado
          <select value={filtroEstado} onChange={(e) => setFiltroEstado(e.target.value)} disabled={loading}>
            {ESTADO_FILTRO_OPTS.map((o) => (
              <option key={o.value} value={o.value}>
                {o.label}
              </option>
            ))}
          </select>
        </label>
        <button type="button" className="calib-btn" onClick={() => void load()} disabled={loading}>
          {loading ? "Cargando…" : "Actualizar"}
        </button>
      </div>

      <div
        className={
          firmaPanelExpanded ? "calib-firma-panel calib-firma-panel--open" : "calib-firma-panel calib-firma-panel--collapsed"
        }
      >
        <button
          type="button"
          className="calib-firma-toggle"
          onClick={() => setFirmaPanelExpanded((v) => !v)}
          aria-expanded={firmaPanelExpanded}
          aria-controls="calib-firma-panel-body"
          id="calib-firma-panel-heading"
          title={firmaPanelExpanded ? "Contraer" : "Expandir"}
        >
          <span className="calib-firma-chevron" aria-hidden>
            <span
              className={
                firmaPanelExpanded
                  ? "calib-firma-chevron-mark calib-firma-chevron-mark--down"
                  : "calib-firma-chevron-mark calib-firma-chevron-mark--right"
              }
            />
          </span>
          <span className="calib-firma-heading-text">Firma y nombre para V.B. (supervisor)</span>
        </button>
        {firmaPanelExpanded && (
          <div id="calib-firma-panel-body" role="region" aria-labelledby="calib-firma-panel-heading">
            <p className="calib-firma-desc">
              Se guardan en este navegador. Solo se incrustan en el formato después de pulsar <strong>APROBAR</strong> en
              el modal de cada registro.
            </p>
            <div className="calib-firma-grid">
              <label className="calib-firma-field">
                Nombre en el formato
                <input
                  type="text"
                  value={nombreSupervisor}
                  onChange={(e) => setNombreSupervisor(e.target.value)}
                  placeholder="Ej. Juan Pérez"
                  maxLength={240}
                  autoComplete="name"
                />
              </label>
              <label className="calib-firma-field">
                Imagen de firma
                <input type="file" accept="image/png,image/jpeg,image/jpg,image/gif,image/webp" onChange={onFirmaFile} />
              </label>
              <div className="calib-firma-preview-wrap">
                {firmaDataUri ? (
                  <>
                    <img src={firmaDataUri} alt="Vista previa firma" className="calib-firma-thumb" />
                    <button type="button" className="calib-firma-clear" onClick={clearFirma}>
                      Quitar imagen
                    </button>
                  </>
                ) : (
                  <span className="calib-firma-placeholder">Sin imagen</span>
                )}
              </div>
            </div>
          </div>
        )}
      </div>

      {err && <div className="calib-warn">{err}</div>}

      <div className="calib-table-wrap">
        <table>
          <thead>
            <tr>
              <th>Registro</th>
              <th>FC serie</th>
              <th>Fecha</th>
              <th>Pruebas</th>
              <th>Margen (últ.)</th>
              <th>Estado</th>
              <th>VB formato</th>
              <th>Acciones</th>
            </tr>
          </thead>
          <tbody>
            {shown.map((g) => (
              <tr
                key={g.recId}
                className="calib-row-click"
                onClick={() => openPreview(g)}
              >
                <td>
                  <span className="calib-cell-main">
                    {g.fundo || "—"} · {g.parcela || "—"}
                  </span>
                </td>
                <td className="calib-cell-mono">{g.fc_serie || "—"}</td>
                <td>{fmtDateDisplay(g.fecha)}</td>
                <td className="calib-cell-num">{g.nPruebas}</td>
                <td className="calib-cell-mono">{g.margenUlt}</td>
                <td>
                  <span className={`calib-pill ${estadoPillClass(g.estadoLabel)}`}>{g.estadoLabel}</span>
                </td>
                <td>
                  {(() => {
                    const vb = vbFormatoPill(aprobMap[g.recId]);
                    return <span className={`calib-pill ${vb.cls}`}>{vb.label}</span>;
                  })()}
                </td>
                <td className="calib-actions" onClick={(e) => e.stopPropagation()}>
                  <button type="button" className="calib-mini" onClick={() => openPreview(g)}>
                    Ver
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {grupos.length > 500 && (
        <p className="calib-note">Mostrando 500 de {grupos.length} sesiones.</p>
      )}
      <p className="calib-hint">
        Pulse una fila o <strong>Ver</strong> para la vista previa. Use <strong>APROBAR</strong> en el modal para aplicar
        firma y nombre al documento antes de descargar.
      </p>

      {preview && (
        <CalibFormatoModal
          key={preview.recId}
          dias={dias}
          g={preview}
          firmaDataUri={firmaDataUri}
          nombreSupervisor={nombreSupervisor}
          vbServidor={aprobMap[preview.recId]}
          onVbPersistido={(meta) => setAprobMap((m) => ({ ...m, [preview.recId]: meta }))}
          onClose={() => setPreview(null)}
        />
      )}
    </div>
  );
}
