# Mantenimiento SaaS (v0.1)

Producto base para panel de **decisión operativa** en mantenimiento: lectura de Excel (`Base_Mantenimiento`), agregaciones y visualización en **Streamlit**, con export opcional a **HTML estático**.

## Estructura

```
├── app.py                 # Entrada Streamlit
├── pyproject.toml
├── requirements.txt
├── .streamlit/config.toml
├── data/                  # Colocar aquí el .xlsx (recomendado)
├── src/mantenimiento_saas/
│   ├── config.py          # Rutas y variables de entorno
│   ├── data/service.py    # Lógica de negocio + Excel
│   ├── ui/                # Streamlit, estilos, gráficos Plotly
│   └── export/            # Generación HTML embebido
├── static_export/         # Plantilla dashboard_template.html
├── scripts/build_dashboard.py
├── tests/
└── docs/
```

## Uso rápido

```bash
cd D:\dashboard
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python -m streamlit run app.py
```

### API Python + interfaz React (opcional)

El procesamiento de datos sigue en Python (`pandas`, SQL); React muestra la UI y consume JSON.

1. Instalar dependencias de la API: `pip install -r requirements-api.txt` (o `pip install -e ".[api]"`).
2. Arrancar la API (raíz del repo, con `src` en `PYTHONPATH` o venv con el paquete instalado):

   ```bash
   set PYTHONPATH=src
   uvicorn mantenimiento_saas.api.main:app --reload --host 0.0.0.0 --port 8000
   ```

3. En otra terminal, el frontend:

   ```bash
   cd web
   npm install
   npm run dev
   ```

4. En **esta** PC: `http://127.0.0.1:5173`. En **otras PCs de la misma red**: `http://IPv4_DEL_SERVIDOR:5173` (Vite escucha en todas las interfaces y enruta `/api/*` al puerto 8000). Windows: `scripts\iniciar_saas.bat`. Abra el firewall para los puertos 8000 y 5173 si hace falta.

Endpoint de ejemplo: `GET /api/calibraciones?dias=30` (misma lógica que Streamlit, vía `fetch_calibraciones`).

**Producción (solo React, un puerto):** `cd web && npm run build`, luego levante la API con `uvicorn ... --host 0.0.0.0 --port 8000`; el SPA se sirve desde `http://IPv4:8000`. **Streamlit** (`python -m streamlit run app.py`) sigue en el repo como legado opcional, aparte de React.

Variables opcionales: copie `.env.example` a `.env` y ajuste (o defina en el sistema). Ver `mantenimiento_saas/config.py`.

**Despliegue público (Docker + Render, gratis con límites):** `Dockerfile`, `render.yaml`, guía `docs/DEPLOY_PUBLICO.md`.

### Llevar el proyecto a otra PC (misma carpeta)

- Copie la carpeta del proyecto (o clone el repo y restaure datos).
- En la nueva máquina: cree un venv, `pip install -r requirements.txt`.
- Copie **`data/`** (Excel), **`src/mantenimiento_saas/auth/users.json`** y, si quiere mantener sesiones abiertas válidas, el archivo **`.mantenimiento_session_secret`** de la raíz (o defina `MANTENIMIENTO_SESSION_SECRET` en `.env`).
- Tras el primer login con contraseña antigua (SHA-256), el usuario se **re-hashea solo a bcrypt** en `users.json`.
- Guía completa: `docs/INSTALACION_OTRA_PC.md`.

## Exportar HTML (sin servidor)

```bash
python scripts/build_dashboard.py
```

Salida: `dist/dashboard.html` (abrir en el navegador).

## Pruebas

```bash
pip install -e ".[dev]"
pytest
```

## Próximos pasos típicos de SaaS

- Autenticación multi-tenant y almacenamiento por organización (`docs/` roadmap).
- API (FastAPI) y sustituir Excel por base de datos.
- Despliegue: contenedor Docker + CI.
