import { useCallback, useEffect, useState } from "react";
import { apiDashboardSummary } from "../api";
import "./DashboardPage.css";

type Summary = {
  meta_pct: number;
  source: string;
  stats: {
    pct_total: number;
    plan_total: number;
    ejec_total: number;
  };
  supervisores: { Supervisor?: string; Programado?: number; Ejecutado?: number; Pct?: number }[];
  cultivos: { Cultivo?: string; Programado?: number; Ejecutado?: number; Pct?: number }[];
  fundos: { Fundo?: string; Programado?: number; Ejecutado?: number; Pct?: number }[];
  mensual: { Mes?: string; Programado?: number; Ejecutado?: number }[];
  filtros: {
    años: number[];
    meses: string[];
    semanas_por_año: number[];
    supervisores: string[];
    cultivos: string[];
    fundos: string[];
  };
};

export default function DashboardPage() {
  const [data, setData] = useState<Summary | null>(null);
  const [err, setErr] = useState("");
  const [loading, setLoading] = useState(true);

  const [year, setYear] = useState(new Date().getFullYear());
  const [mes, setMes] = useState("Todos");
  const [semana, setSemana] = useState<number | "">("");
  const [supervisor, setSupervisor] = useState("Todos");
  const [cultivo, setCultivo] = useState("Todos");
  const [fundo, setFundo] = useState("Todos");

  const load = useCallback(async () => {
    setLoading(true);
    setErr("");
    try {
      const p = new URLSearchParams();
      p.set("year", String(year));
      p.set("mes", mes);
      if (semana !== "") p.set("semana", String(semana));
      p.set("supervisor", supervisor);
      p.set("cultivo", cultivo);
      p.set("fundo", fundo);
      const j = (await apiDashboardSummary(p)) as Summary;
      setData(j);
      if (!j.filtros?.años?.includes(year) && j.filtros?.años?.length) {
        setYear(j.filtros.años[j.filtros.años.length - 1]);
      }
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Error");
      setData(null);
    } finally {
      setLoading(false);
    }
  }, [year, mes, semana, supervisor, cultivo, fundo]);

  useEffect(() => {
    void load();
  }, [load]);

  const f = data?.filtros;

  return (
    <div className="dash">
      <h1 className="dash-title">Cumplimiento de planes de mantenimiento</h1>
      <p className="dash-sub">Fuente: {data?.source || "…"} · Meta {data?.meta_pct ?? "—"}%</p>

      <div className="dash-filters">
        <label>
          Año
          <select value={year} onChange={(e) => setYear(Number(e.target.value))}>
            {(f?.años ?? [year]).map((y) => (
              <option key={y} value={y}>
                {y}
              </option>
            ))}
          </select>
        </label>
        <label>
          Mes
          <select value={mes} onChange={(e) => setMes(e.target.value)}>
            {(f?.meses ?? ["Todos"]).map((m) => (
              <option key={m} value={m}>
                {m}
              </option>
            ))}
          </select>
        </label>
        <label>
          Semana
          <select
            value={semana === "" ? "" : String(semana)}
            onChange={(e) => setSemana(e.target.value === "" ? "" : Number(e.target.value))}
          >
            <option value="">Todas</option>
            {(f?.semanas_por_año ?? []).map((w) => (
              <option key={w} value={w}>
                {w}
              </option>
            ))}
          </select>
        </label>
        <label>
          Supervisor
          <select value={supervisor} onChange={(e) => setSupervisor(e.target.value)}>
            {(f?.supervisores ?? ["Todos"]).map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </select>
        </label>
        <label>
          Cultivo
          <select value={cultivo} onChange={(e) => setCultivo(e.target.value)}>
            {(f?.cultivos ?? ["Todos"]).map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
        </label>
        <label>
          Fundo
          <select value={fundo} onChange={(e) => setFundo(e.target.value)}>
            {(f?.fundos ?? ["Todos"]).map((x) => (
              <option key={x} value={x}>
                {x}
              </option>
            ))}
          </select>
        </label>
        <button type="button" className="dash-refresh" onClick={() => void load()} disabled={loading}>
          {loading ? "Cargando…" : "Actualizar"}
        </button>
      </div>

      {err && <div className="dash-err">{err}</div>}

      {data && !loading && (
        <>
          <div className="dash-stats">
            <div className="dash-stat main">
              <span className="lbl">Avance</span>
              <span className="val">{Math.round(data.stats.pct_total)}%</span>
            </div>
            <div className="dash-stat">
              <span className="lbl">Programadas</span>
              <span className="val">{Math.round(data.stats.plan_total).toLocaleString("es-PE")}</span>
            </div>
            <div className="dash-stat">
              <span className="lbl">Ejecutadas</span>
              <span className="val green">{Math.round(data.stats.ejec_total).toLocaleString("es-PE")}</span>
            </div>
          </div>

          <div className="dash-grid">
            <section className="dash-panel">
              <h3>Supervisores</h3>
              <table>
                <thead>
                  <tr>
                    <th>Nombre</th>
                    <th>%</th>
                    <th>Prog.</th>
                    <th>Ejec.</th>
                  </tr>
                </thead>
                <tbody>
                  {data.supervisores.map((r, i) => (
                    <tr key={i}>
                      <td>{String(r.Supervisor ?? "—")}</td>
                      <td>{r.Pct != null ? `${Number(r.Pct).toFixed(1)}%` : "—"}</td>
                      <td>{r.Programado != null ? Math.round(Number(r.Programado)) : "—"}</td>
                      <td>{r.Ejecutado != null ? Math.round(Number(r.Ejecutado)) : "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </section>
            <section className="dash-panel">
              <h3>Cultivos</h3>
              <table>
                <thead>
                  <tr>
                    <th>Cultivo</th>
                    <th>%</th>
                  </tr>
                </thead>
                <tbody>
                  {data.cultivos.map((r, i) => (
                    <tr key={i}>
                      <td>{String(r.Cultivo ?? "—")}</td>
                      <td>{r.Pct != null ? `${Number(r.Pct).toFixed(1)}%` : "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </section>
            <section className="dash-panel wide">
              <h3>Fundos</h3>
              <table>
                <thead>
                  <tr>
                    <th>Fundo</th>
                    <th>%</th>
                    <th>Prog.</th>
                    <th>Ejec.</th>
                  </tr>
                </thead>
                <tbody>
                  {data.fundos.map((r, i) => (
                    <tr key={i}>
                      <td>{String(r.Fundo ?? "—")}</td>
                      <td>{r.Pct != null ? `${Number(r.Pct).toFixed(1)}%` : "—"}</td>
                      <td>{r.Programado != null ? Math.round(Number(r.Programado)) : "—"}</td>
                      <td>{r.Ejecutado != null ? Math.round(Number(r.Ejecutado)) : "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </section>
            <section className="dash-panel wide">
              <h3>Mensual (jornales)</h3>
              <table>
                <thead>
                  <tr>
                    <th>Mes</th>
                    <th>Programado</th>
                    <th>Ejecutado</th>
                  </tr>
                </thead>
                <tbody>
                  {data.mensual.map((r, i) => (
                    <tr key={i}>
                      <td>{String(r.Mes ?? "—")}</td>
                      <td>{r.Programado != null ? Math.round(Number(r.Programado)) : "—"}</td>
                      <td>{r.Ejecutado != null ? Math.round(Number(r.Ejecutado)) : "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </section>
          </div>
        </>
      )}
    </div>
  );
}
