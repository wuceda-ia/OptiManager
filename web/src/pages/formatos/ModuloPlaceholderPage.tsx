import { Link, useParams } from "react-router-dom";
import "./ModuloPlaceholderPage.css";

const LABELS: Record<string, string> = {
  losa: "Evaluación de losa de filtrados",
  fertiductos: "Evaluación de línea de fertiductos",
  presiones: "Regulación de presiones",
};

export default function ModuloPlaceholderPage() {
  const { modulo } = useParams<{ modulo: string }>();
  const title = LABELS[modulo ?? ""] ?? "Módulo";

  return (
    <div className="mod-placeholder">
      <h1>{title}</h1>
      <p>
        Esta pantalla aún se está migrando a React. Puedes usar el panel Streamlit con{" "}
        <code>python app.py</code> → Formatos de riego → {title}.
      </p>
      <Link to="/formatos">← Volver a formatos</Link>
    </div>
  );
}
