import { Link } from "react-router-dom";
import "./FormatosMenuPage.css";

const ITEMS = [
  {
    key: "calibracion",
    title: "Calibración de fertímetros",
    desc: "SQL · márgenes, series FC, tabla y datos.",
    icon: "⚗️",
    to: "/formatos/calibracion",
    ready: true,
  },
  {
    key: "losa",
    title: "Losa de filtrados",
    desc: "En roadmap React. Use Streamlit temporalmente.",
    icon: "🔬",
    to: "/formatos/losa",
    ready: false,
  },
  {
    key: "fertiductos",
    title: "Línea de fertiductos",
    desc: "En roadmap React.",
    icon: "📐",
    to: "/formatos/fertiductos",
    ready: false,
  },
  {
    key: "presiones",
    title: "Regulación de presiones",
    desc: "En roadmap React.",
    icon: "🎛️",
    to: "/formatos/presiones",
    ready: false,
  },
];

export default function FormatosMenuPage() {
  return (
    <div className="fmt-menu">
      <h1>Formatos de riego</h1>
      <p className="fmt-sub">Módulos de campo conectados a CSOL_DIGIPROY.</p>
      <div className="fmt-grid">
        {ITEMS.map((it) => (
          <Link key={it.key} className={`fmt-card ${it.ready ? "ready" : ""}`} to={it.to}>
            <span className="fmt-ico">{it.icon}</span>
            <h2>{it.title}</h2>
            <p>{it.desc}</p>
            {!it.ready && <span className="fmt-badge">Streamlit legacy</span>}
          </Link>
        ))}
      </div>
    </div>
  );
}
