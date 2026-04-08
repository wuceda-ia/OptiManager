import { FormEvent, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import "./LoginPage.css";

export default function LoginPage() {
  const { login } = useAuth();
  const nav = useNavigate();
  const [user, setUser] = useState("");
  const [pass, setPass] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setErr("");
    setBusy(true);
    try {
      await login(user, pass);
      nav("/");
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : "Error");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="login-page">
      <div className="login-bg" aria-hidden />
      <div className="login-card">
        <div className="login-head">
          <div className="login-logo">🌿</div>
          <div>
            <div className="login-brand">AGRORIEGO SAAS</div>
            <div className="login-sub">Panel de decisión · Mantenimiento</div>
          </div>
        </div>
        <div className="login-body">
          <h1>Iniciar sesión</h1>
          <p className="login-hint">Ingresa tus credenciales (mismas que en el panel anterior).</p>
          <form onSubmit={onSubmit}>
            <label>
              <span>Usuario</span>
              <input
                value={user}
                onChange={(e) => setUser(e.target.value)}
                autoComplete="username"
                required
              />
            </label>
            <label>
              <span>Contraseña</span>
              <input
                type="password"
                value={pass}
                onChange={(e) => setPass(e.target.value)}
                autoComplete="current-password"
                required
              />
            </label>
            {err && <div className="login-err">{err}</div>}
            <button type="submit" disabled={busy} className="login-submit">
              {busy ? "Entrando…" : "Ingresar al panel →"}
            </button>
          </form>
        </div>
        <div className="login-foot">
          <span>© {new Date().getFullYear()} · Acceso restringido</span>
          <span className="login-status">● Sistema React + Python</span>
        </div>
      </div>
    </div>
  );
}
