import { ReactNode } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import "./AppShell.css";

export default function AppShell({ children }: { children: ReactNode }) {
  const { user, logout } = useAuth();
  const nav = useNavigate();

  return (
    <div className="shell">
      <header className="shell-header">
        <div className="shell-brand">
          <Link to="/">🌿 Mantenimiento SaaS</Link>
        </div>
        <nav className="shell-nav">
          <Link to="/">Inicio</Link>
          <Link to="/dashboard">Cumplimiento</Link>
          <Link to="/formatos">Formatos riego</Link>
          <Link to="/config/digiproy">Conexión DigiProy</Link>
        </nav>
        <div className="shell-user">
          <span>
            {user?.name} <small>({user?.role})</small>
          </span>
          <button
            type="button"
            className="shell-out"
            onClick={async () => {
              await logout();
              nav("/login");
            }}
          >
            Salir
          </button>
        </div>
      </header>
      <main className="shell-main">{children}</main>
    </div>
  );
}
