# -*- coding: utf-8 -*-
"""
SaaS unificado: FastAPI (auth, datos, JSON) + React (SPA en web/dist).

Producción / todo-en-uno (accesible en la red local con la IP del equipo):
  set PYTHONPATH=src
  cd web && npm run build
  python -m uvicorn mantenimiento_saas.api.main:app --host 0.0.0.0 --port 8000

Desarrollo UI con hot reload:
  Terminal 1: uvicorn --host 0.0.0.0 --port 8000
  Terminal 2: cd web && npm run dev   (host LAN + proxy /api → 8000)

Streamlit sigue disponible como legado: python app.py
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated, Any

import pandas as pd
from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from mantenimiento_saas.auth.auth import check_login
from mantenimiento_saas.auth.session import (
    SESSION_TTL_SECONDS,
    create_session,
    delete_session,
    validate_session,
)
from mantenimiento_saas.config import get_project_root
from mantenimiento_saas.data.home_kpis import fetch_home_kpis
from mantenimiento_saas.data.calibracion_aprobaciones import (
    get_aprobaciones_for_user,
    public_aprobacion_meta,
    set_aprobacion,
)
from mantenimiento_saas.data.digiproy_connection import (
    get_user_connection,
    get_user_connection_public,
    set_user_connection,
)
from mantenimiento_saas.data.service_riego import fetch_calibraciones, slice_calibracion_grupo
from mantenimiento_saas.data.service_riego import test_conexion as test_conexion_digiproy
from mantenimiento_saas.ui.render_calibracion import build_formato_html, html_to_pdf_bytes

from mantenimiento_saas.api.dashboard_summary import build_dashboard_summary, default_año

SESSION_COOKIE = "msaas_session"

_DIST = get_project_root() / "web" / "dist"
_ASSETS = _DIST / "assets"


class LoginBody(BaseModel):
    username: str = Field(..., min_length=1)
    password: str = Field(..., min_length=1)


_MAX_CALIBRACION_FIRMA_URI = 2_800_000


def _validate_firma_data_uri(s: str | None) -> str | None:
    if not s or not isinstance(s, str):
        return None
    t = "".join(s.split())
    if len(t) > _MAX_CALIBRACION_FIRMA_URI:
        raise HTTPException(status_code=400, detail="Firma demasiado grande (máx. ~2 MB)")
    if not t.startswith("data:image/") or ";base64," not in t:
        raise HTTPException(
            status_code=400,
            detail="La firma debe ser imagen en data URI (PNG, JPEG, GIF o WebP en base64)",
        )
    head, _, rest = t.partition(";base64,")
    mime = head.removeprefix("data:image/").split(";")[0].lower()
    if mime not in ("png", "jpeg", "jpg", "gif", "webp"):
        raise HTTPException(status_code=400, detail="Formato de imagen no permitido")
    if len(rest) < 32:
        raise HTTPException(status_code=400, detail="Imagen de firma incompleta")
    return t


class CalibracionFormatoBody(BaseModel):
    dias: int = Field(30, ge=1, le=365)
    fundo: str = Field(..., min_length=1)
    parcela: str = ""
    fc_serie: str = ""
    fecha: str = Field(..., min_length=8)
    firma_supervisor: str | None = None
    nombre_supervisor: str = Field("", max_length=240)
    incluir_vb: bool = False


class CalibracionAprobarBody(BaseModel):
    fundo: str = Field(..., min_length=1)
    parcela: str = ""
    fc_serie: str = ""
    fecha: str = Field(..., min_length=8)
    supervisor: str = Field("", max_length=240)
    firma_supervisor: str | None = None


class DigiProyConnectionBody(BaseModel):
    sql_host: str = Field(..., min_length=1, max_length=240)
    sql_user: str = Field(..., min_length=1, max_length=240)
    sql_pass: str = Field(..., min_length=1, max_length=240)
    sql_db: str = Field(..., min_length=1, max_length=240)


def _html_calibracion_formato(body: CalibracionFormatoBody, user: dict[str, Any]) -> str:
    conn_cfg = get_user_connection(str(user.get("username") or ""))
    df = fetch_calibraciones(dias=body.dias, conn_cfg=conn_cfg)
    grp = slice_calibracion_grupo(
        df,
        fundo=body.fundo,
        parcela=body.parcela,
        fc_serie=body.fc_serie,
        fecha=body.fecha,
    )
    if grp.empty:
        raise HTTPException(status_code=404, detail="Registro no encontrado en el período")
    if not body.incluir_vb:
        return build_formato_html(grp, firma_supervisor=None, nombre_supervisor="")
    firma = _validate_firma_data_uri(body.firma_supervisor)
    nombre = (body.nombre_supervisor or "").strip()[:240]
    if not nombre:
        nombre = str(user.get("name") or user.get("username") or "")
    return build_formato_html(grp, firma_supervisor=firma, nombre_supervisor=nombre)


def _session_user(request: Request) -> dict | None:
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        return None
    return validate_session(token)


def get_current_user(request: Request) -> dict:
    u = _session_user(request)
    if not u:
        raise HTTPException(status_code=401, detail="No autenticado")
    return u


CurrentUser = Annotated[dict, Depends(get_current_user)]

app = FastAPI(
    title="Mantenimiento SaaS",
    version="1.0.0",
    description="API + React. Documentación: /docs",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5173",
        "http://localhost:5173",
        "http://127.0.0.1:8000",
        "http://localhost:8000",
    ],
    # Vite/preview o API desde otra PC en la misma red (IP privada + puerto).
    allow_origin_regex=(
        r"https?://("
        r"192\.168\.\d{1,3}\.\d{1,3}|"
        r"10\.\d{1,3}\.\d{1,3}\.\d{1,3}|"
        r"172\.(1[6-9]|2\d|3[0-1])\.\d{1,3}\.\d{1,3}"
        r")(:\d+)?$"
    ),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _df_calib_records(df: pd.DataFrame) -> tuple[list[dict[str, Any]], str | None]:
    err = df.attrs.get("error")
    if df.empty:
        return [], str(err) if err else None
    raw = df.to_json(orient="records", date_format="iso", default_handler=str)
    return json.loads(raw), str(err) if err else None


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/auth/login")
def api_login(body: LoginBody, response: Response) -> dict[str, Any]:
    user = check_login(body.username, body.password)
    if not user:
        raise HTTPException(status_code=401, detail="Usuario o contraseña incorrectos")
    public = {k: user[k] for k in ("username", "name", "role") if k in user}
    token = create_session(public)
    response.set_cookie(
        key=SESSION_COOKIE,
        value=token,
        max_age=SESSION_TTL_SECONDS,
        httponly=True,
        samesite="lax",
        path="/",
    )
    return {"user": public}


@app.post("/api/auth/logout")
def api_logout(request: Request, response: Response) -> dict[str, bool]:
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        delete_session(token)
    response.delete_cookie(SESSION_COOKIE, path="/")
    return {"ok": True}


@app.get("/api/auth/me")
def api_me(request: Request) -> dict[str, Any]:
    u = _session_user(request)
    if not u:
        raise HTTPException(status_code=401, detail="No autenticado")
    return {"user": u}


@app.get("/api/home/kpis")
def api_home_kpis(_user: CurrentUser) -> dict[str, Any]:
    return fetch_home_kpis()


@app.get("/api/digiproy/connection")
def api_digiproy_connection(_user: CurrentUser) -> dict[str, Any]:
    username = str(_user.get("username") or "")
    return get_user_connection_public(username)


@app.post("/api/digiproy/connection")
def api_digiproy_connection_save(_user: CurrentUser, body: DigiProyConnectionBody) -> dict[str, Any]:
    username = str(_user.get("username") or "")
    set_user_connection(
        username,
        sql_host=body.sql_host,
        sql_user=body.sql_user,
        sql_pass=body.sql_pass,
        sql_db=body.sql_db,
    )
    return {"ok": True}


@app.post("/api/digiproy/connection/test")
def api_digiproy_connection_test(_user: CurrentUser, body: DigiProyConnectionBody) -> dict[str, Any]:
    ok, msg = test_conexion_digiproy(
        {
            "sql_host": body.sql_host,
            "sql_user": body.sql_user,
            "sql_pass": body.sql_pass,
            "sql_db": body.sql_db,
        }
    )
    return {"ok": bool(ok), "message": str(msg)}


@app.get("/api/dashboard/summary")
def api_dashboard_summary(
    _user: CurrentUser,
    year: int = Query(default_factory=default_año),
    mes: str = Query("Todos"),
    semana: int | None = Query(None),
    supervisor: str = Query("Todos"),
    cultivo: str = Query("Todos"),
    fundo: str = Query("Todos"),
) -> dict[str, Any]:
    try:
        return build_dashboard_summary(year, mes, semana, supervisor, cultivo, fundo)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/api/calibraciones")
def api_calibraciones(
    _user: CurrentUser,
    dias: int = Query(30, ge=1, le=365),
) -> JSONResponse:
    conn_cfg = get_user_connection(str(_user.get("username") or ""))
    df = fetch_calibraciones(dias=dias, conn_cfg=conn_cfg)
    rows, error = _df_calib_records(df)
    payload: dict[str, Any] = {"count": len(rows), "dias": dias, "rows": rows}
    if error:
        payload["error"] = error
    user_ap = get_aprobaciones_for_user(str(_user.get("username") or ""))
    payload["aprobaciones"] = {
        k: public_aprobacion_meta(v) for k, v in user_ap.items() if isinstance(v, dict)
    }
    return JSONResponse(content=payload)


@app.post("/api/calibraciones/aprobar")
def api_calibracion_aprobar(_user: CurrentUser, body: CalibracionAprobarBody) -> dict[str, Any]:
    """Persiste V.B. en signatures/aprobaciones_calibracion.json (mismo archivo que Streamlit)."""
    username = str(_user.get("username") or "")
    firma: str | None = None
    if body.firma_supervisor and str(body.firma_supervisor).strip():
        firma = _validate_firma_data_uri(body.firma_supervisor)
    nombre = (body.supervisor or "").strip()[:240]
    if not nombre:
        nombre = str(_user.get("name") or _user.get("username") or "")
    rec_id = set_aprobacion(
        username,
        fundo=body.fundo,
        parcela=body.parcela,
        fc_serie=body.fc_serie,
        fecha=body.fecha,
        supervisor=nombre,
        firma_supervisor=firma,
    )
    return {"ok": True, "rec_id": rec_id}


def _safe_filename_part(s: str, max_len: int = 48) -> str:
    t = "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in str(s).strip())[:max_len]
    return t or "x"


@app.get("/api/calibraciones/formato.html", response_class=HTMLResponse)
def api_calibracion_formato_html_get(
    _user: CurrentUser,
    dias: int = Query(30, ge=1, le=365),
    fundo: str = Query(..., min_length=1),
    parcela: str = Query(""),
    fc_serie: str = Query(""),
    fecha: str = Query(..., min_length=8, description="YYYY-MM-DD"),
) -> HTMLResponse:
    body = CalibracionFormatoBody(
        dias=dias,
        fundo=fundo,
        parcela=parcela,
        fc_serie=fc_serie,
        fecha=fecha,
        firma_supervisor=None,
        nombre_supervisor="",
        incluir_vb=False,
    )
    html = _html_calibracion_formato(body, _user)
    return HTMLResponse(content=html)


@app.post("/api/calibraciones/formato.html", response_class=HTMLResponse)
def api_calibracion_formato_html_post(
    _user: CurrentUser,
    body: CalibracionFormatoBody,
) -> HTMLResponse:
    html = _html_calibracion_formato(body, _user)
    return HTMLResponse(content=html)


@app.get("/api/calibraciones/formato.pdf")
def api_calibracion_formato_pdf_get(
    _user: CurrentUser,
    dias: int = Query(30, ge=1, le=365),
    fundo: str = Query(..., min_length=1),
    parcela: str = Query(""),
    fc_serie: str = Query(""),
    fecha: str = Query(..., min_length=8, description="YYYY-MM-DD"),
) -> Response:
    body = CalibracionFormatoBody(
        dias=dias,
        fundo=fundo,
        parcela=parcela,
        fc_serie=fc_serie,
        fecha=fecha,
        firma_supervisor=None,
        nombre_supervisor="",
        incluir_vb=False,
    )
    html = _html_calibracion_formato(body, _user)
    try:
        pdf_bytes = html_to_pdf_bytes(html)
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail=f"No se pudo generar el PDF (¿Playwright instalado?): {exc}",
        ) from exc
    fn = f"calibracion_{_safe_filename_part(body.fundo)}_{body.fecha[:10]}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{fn}"'},
    )


@app.post("/api/calibraciones/formato.pdf")
def api_calibracion_formato_pdf_post(_user: CurrentUser, body: CalibracionFormatoBody) -> Response:
    html = _html_calibracion_formato(body, _user)
    try:
        pdf_bytes = html_to_pdf_bytes(html)
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail=f"No se pudo generar el PDF (¿Playwright instalado?): {exc}",
        ) from exc
    fn = f"calibracion_{_safe_filename_part(body.fundo)}_{body.fecha[:10]}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{fn}"'},
    )


@app.get("/", response_model=None)
async def spa_index() -> FileResponse | JSONResponse:
    index = _DIST / "index.html"
    if not index.is_file():
        return JSONResponse(
            status_code=503,
            content={
                "detail": "SPA no compilada. Ejecute: cd web && npm run build",
                "docs": "/docs",
                "health": "/health",
            },
        )
    return FileResponse(index)


if _ASSETS.is_dir():
    app.mount("/assets", StaticFiles(directory=str(_ASSETS)), name="assets")


def main() -> None:
    import uvicorn

    uvicorn.run(
        "mantenimiento_saas.api.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
    )


if __name__ == "__main__":
    main()
