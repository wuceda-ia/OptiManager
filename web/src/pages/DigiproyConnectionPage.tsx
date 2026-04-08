import { FormEvent, useEffect, useState } from "react";
import {
  apiDigiproyConnectionGet,
  apiDigiproyConnectionSave,
  apiDigiproyConnectionTest,
  type DigiProyConnectionBody,
} from "../api";
import "./DigiproyConnectionPage.css";

type FormState = DigiProyConnectionBody;

const EMPTY_FORM: FormState = {
  sql_host: "",
  sql_user: "",
  sql_pass: "",
  sql_db: "",
};

export default function DigiproyConnectionPage() {
  const [form, setForm] = useState<FormState>(EMPTY_FORM);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [testing, setTesting] = useState(false);
  const [status, setStatus] = useState("");
  const [testMsg, setTestMsg] = useState("");
  const [configured, setConfigured] = useState(false);

  useEffect(() => {
    let cancel = false;
    void (async () => {
      setLoading(true);
      setStatus("");
      try {
        const cfg = await apiDigiproyConnectionGet();
        if (cancel) return;
        setConfigured(Boolean(cfg.configured));
        setForm((prev) => ({
          ...prev,
          sql_host: cfg.sql_host || "",
          sql_user: cfg.sql_user || "",
          sql_db: cfg.sql_db || "",
          sql_pass: "",
        }));
      } catch (e) {
        if (!cancel) setStatus(e instanceof Error ? e.message : "No se pudo cargar la configuración");
      } finally {
        if (!cancel) setLoading(false);
      }
    })();
    return () => {
      cancel = true;
    };
  }, []);

  const onChange = (k: keyof FormState, v: string) => {
    setForm((s) => ({ ...s, [k]: v }));
  };

  const onTest = async () => {
    setTesting(true);
    setTestMsg("");
    try {
      const r = await apiDigiproyConnectionTest(form);
      setTestMsg(r.ok ? `Conexión OK: ${r.message}` : `Conexión fallida: ${r.message}`);
    } catch (e) {
      setTestMsg(e instanceof Error ? e.message : "Error probando conexión");
    } finally {
      setTesting(false);
    }
  };

  const onSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setStatus("");
    try {
      await apiDigiproyConnectionSave(form);
      setConfigured(true);
      setStatus("Credenciales guardadas para tu usuario.");
      setForm((s) => ({ ...s, sql_pass: "" }));
    } catch (err) {
      setStatus(err instanceof Error ? err.message : "No se pudo guardar");
    } finally {
      setSaving(false);
    }
  };

  return (
    <section className="dp-page">
      <header>
        <h1>Conexión DigiProy</h1>
        <p>Configura tu acceso de solo lectura para que los módulos consuman datos desde SQL.</p>
      </header>

      <div className={`dp-badge ${configured ? "ok" : "warn"}`}>
        {configured ? "Configuración detectada para este usuario" : "Aún no hay conexión guardada"}
      </div>

      <form className="dp-form" onSubmit={onSubmit}>
        <label>
          Servidor SQL
          <input
            value={form.sql_host}
            onChange={(e) => onChange("sql_host", e.target.value)}
            placeholder="host,1433"
            required
            disabled={loading || saving}
          />
        </label>
        <label>
          Base de datos
          <input
            value={form.sql_db}
            onChange={(e) => onChange("sql_db", e.target.value)}
            placeholder="CSOL_DIGIPROY"
            required
            disabled={loading || saving}
          />
        </label>
        <label>
          Usuario
          <input
            value={form.sql_user}
            onChange={(e) => onChange("sql_user", e.target.value)}
            required
            disabled={loading || saving}
          />
        </label>
        <label>
          Contraseña
          <input
            type="password"
            value={form.sql_pass}
            onChange={(e) => onChange("sql_pass", e.target.value)}
            required
            disabled={loading || saving}
          />
        </label>

        <div className="dp-actions">
          <button type="button" onClick={onTest} disabled={loading || testing || saving}>
            {testing ? "Probando..." : "Probar conexión"}
          </button>
          <button type="submit" disabled={loading || saving}>
            {saving ? "Guardando..." : "Guardar"}
          </button>
        </div>
      </form>

      {status && <p className="dp-msg">{status}</p>}
      {testMsg && <p className="dp-msg">{testMsg}</p>}
    </section>
  );
}

