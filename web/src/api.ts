const jsonHeaders = { "Content-Type": "application/json" };

export async function apiLogin(username: string, password: string) {
  const r = await fetch("/api/auth/login", {
    method: "POST",
    headers: jsonHeaders,
    credentials: "include",
    body: JSON.stringify({ username, password }),
  });
  if (!r.ok) {
    const d = await r.json().catch(() => ({}));
    throw new Error((d as { detail?: string }).detail || "Error de acceso");
  }
  return r.json() as Promise<{ user: { username: string; name: string; role: string } }>;
}

export async function apiLogout() {
  await fetch("/api/auth/logout", { method: "POST", credentials: "include" });
}

export async function apiMe() {
  const r = await fetch("/api/auth/me", { credentials: "include" });
  if (!r.ok) return null;
  const d = await r.json();
  return d.user as { username: string; name: string; role: string };
}

export async function apiHomeKpis() {
  const r = await fetch("/api/home/kpis", { credentials: "include" });
  if (!r.ok) throw new Error("No autorizado");
  return r.json() as Promise<{
    pct: number;
    prog: number;
    ejec: number;
    monthly: number[];
    labels: string[];
    sem: number;
    año: number;
    source: string;
  }>;
}

export type DigiProyConnectionBody = {
  sql_host: string;
  sql_user: string;
  sql_pass: string;
  sql_db: string;
};

export async function apiDigiproyConnectionGet() {
  const r = await fetch("/api/digiproy/connection", { credentials: "include" });
  if (!r.ok) throw new Error("No autorizado");
  return r.json() as Promise<{
    configured: boolean;
    sql_host: string;
    sql_user: string;
    sql_db: string;
    has_password: boolean;
  }>;
}

export async function apiDigiproyConnectionSave(body: DigiProyConnectionBody) {
  const r = await fetch("/api/digiproy/connection", {
    method: "POST",
    headers: jsonHeaders,
    credentials: "include",
    body: JSON.stringify(body),
  });
  if (!r.ok) throw new Error(await r.text());
  return r.json() as Promise<{ ok: boolean }>;
}

export async function apiDigiproyConnectionTest(body: DigiProyConnectionBody) {
  const r = await fetch("/api/digiproy/connection/test", {
    method: "POST",
    headers: jsonHeaders,
    credentials: "include",
    body: JSON.stringify(body),
  });
  if (!r.ok) throw new Error(await r.text());
  return r.json() as Promise<{ ok: boolean; message: string }>;
}

export async function apiDashboardSummary(params: URLSearchParams) {
  const r = await fetch(`/api/dashboard/summary?${params.toString()}`, {
    credentials: "include",
  });
  if (!r.ok) throw new Error(await r.text());
  return r.json() as Promise<Record<string, unknown>>;
}

export type CalibracionAprobacionMeta = {
  supervisor: string;
  con_firma: boolean;
};

export async function apiCalibraciones(dias: number) {
  const r = await fetch(`/api/calibraciones?dias=${dias}`, { credentials: "include" });
  if (!r.ok) throw new Error("No autorizado");
  return r.json() as Promise<{
    count: number;
    dias: number;
    rows: Record<string, unknown>[];
    aprobaciones?: Record<string, CalibracionAprobacionMeta>;
    error?: string;
  }>;
}

export type CalibracionAprobarBody = {
  fundo: string;
  parcela: string;
  fc_serie: string;
  fecha: string;
  supervisor: string;
  firma_supervisor?: string | null;
};

export async function apiCalibracionAprobar(body: CalibracionAprobarBody): Promise<{ ok: boolean; rec_id: string }> {
  const r = await fetch("/api/calibraciones/aprobar", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    credentials: "include",
    body: JSON.stringify(body),
  });
  if (!r.ok) {
    const t = await r.text();
    let msg = t.slice(0, 400) || `Error ${r.status}`;
    try {
      const j = JSON.parse(t) as { detail?: unknown };
      if (typeof j.detail === "string") msg = j.detail;
    } catch {
      /* */
    }
    throw new Error(msg);
  }
  return r.json() as Promise<{ ok: boolean; rec_id: string }>;
}

/** Query string para formato HTML/PDF (misma sesión que agrupa Streamlit). */
export function calibracionFormatoQuery(params: {
  dias: number;
  fundo: string;
  parcela: string;
  fc_serie: string;
  fecha: string;
}) {
  const q = new URLSearchParams({
    dias: String(params.dias),
    fundo: params.fundo,
    parcela: params.parcela,
    fc_serie: params.fc_serie,
    fecha: params.fecha,
  });
  return q.toString();
}

export type CalibracionFormatoBody = {
  dias: number;
  fundo: string;
  parcela: string;
  fc_serie: string;
  fecha: string;
  firma_supervisor?: string | null;
  nombre_supervisor?: string;
  /** Solo si es true se incrustan firma y nombre de supervisor (V.B.). */
  incluir_vb?: boolean;
};

export async function apiCalibracionFormatoHtmlPost(body: CalibracionFormatoBody): Promise<string> {
  const r = await fetch("/api/calibraciones/formato.html", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    credentials: "include",
    body: JSON.stringify(body),
  });
  const ct = (r.headers.get("content-type") || "").toLowerCase();
  const text = await r.text();
  if (!r.ok) {
    let msg = text.slice(0, 500) || `Error ${r.status}`;
    try {
      const j = JSON.parse(text) as { detail?: unknown };
      if (typeof j.detail === "string") msg = j.detail;
    } catch {
      /* mantener msg */
    }
    throw new Error(msg);
  }
  if (!ct.includes("text/html")) {
    throw new Error(text.slice(0, 280) || "El servidor no devolvió HTML");
  }
  return text;
}

export async function apiCalibracionFormatoPdfPost(body: CalibracionFormatoBody): Promise<Blob> {
  const r = await fetch("/api/calibraciones/formato.pdf", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    credentials: "include",
    body: JSON.stringify(body),
  });
  if (!r.ok) throw new Error(await r.text());
  return r.blob();
}
