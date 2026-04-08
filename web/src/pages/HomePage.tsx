import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { apiHomeKpis } from "../api";
import "./HomePage.css";

export default function HomePage() {
  const [k, setK] = useState<{
    pct: number;
    prog: number;
    ejec: number;
    sem: number;
    año: number;
    source: string;
  } | null>(null);
  const [err, setErr] = useState("");

  useEffect(() => {
    apiHomeKpis()
      .then(setK)
      .catch(() => setErr("No se pudieron cargar los KPIs (¿hay Excel en data/?)"));
  }, []);

  return (
    <div className="home">
      <h1 className="home-title">Panel principal</h1>
      <p className="home-sub">
        Nueva aplicación <strong>React + Python</strong>. Los datos se procesan en el servidor; el diseño es
        totalmente controlable aquí.
      </p>

      {err && <div className="home-banner">{err}</div>}

      {k && (
        <div className="home-kpis">
          <div className="home-kpi">
            <span className="kpi-lbl">Cumplimiento (año actual)</span>
            <span className="kpi-val">{k.pct}%</span>
          </div>
          <div className="home-kpi">
            <span className="kpi-lbl">Programado</span>
            <span className="kpi-val">{k.prog.toLocaleString("es-PE")}</span>
          </div>
          <div className="home-kpi">
            <span className="kpi-lbl">Ejecutado</span>
            <span className="kpi-val">{k.ejec.toLocaleString("es-PE")}</span>
          </div>
          <div className="home-kpi muted">
            <span className="kpi-lbl">Semana · Fuente</span>
            <span className="kpi-small">
              S{k.sem} · {k.año} · {k.source || "—"}
            </span>
          </div>
        </div>
      )}

      <div className="home-cards">
        <Link className="home-card" to="/dashboard">
          <span className="card-icon">📊</span>
          <h2>Cumplimiento de planes</h2>
          <p>Filtros por año, mes, semana, supervisor, cultivo y fundo. Mismos cálculos que el panel Excel.</p>
        </Link>
        <Link className="home-card" to="/formatos">
          <span className="card-icon">💧</span>
          <h2>Formatos de riego</h2>
          <p>Calibración, losa, fertiductos y presiones (SQL). Calibración lista; otros módulos en expansión.</p>
        </Link>
      </div>

      <p className="home-legacy">
        El panel Streamlit sigue disponible con <code>python app.py</code> si necesitas una pantalla aún no migrada.
      </p>
    </div>
  );
}
