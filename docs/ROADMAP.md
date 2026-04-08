# Roadmap producto (borrador)

1. **v0.2** — Autenticación básica (Streamlit secrets / SSO), registro de tenant.
2. **v0.3** — Ingesta por API o carga de archivo con versionado; auditoría de quién subió datos.
3. **v0.4** — Modelo multi-empresa: `org_id` en todas las consultas; aislamiento de datos.
4. **v1.0** — Backend FastAPI + PostgreSQL; front opcional separado del prototipo Streamlit.

Este repositorio concentra hoy la **lógica de negocio** en `mantenimiento_saas.data` para poder reutilizarla en API o workers.
