# Desplegar el SaaS en Internet (gratis con Render)

Yo (el repositorio) incluyo `Dockerfile` y `render.yaml` para que **Render** construya la imagen en la nube: instala dependencias, ejecuta `npm run build` y levanta FastAPI. **No necesitas Node ni Python instalados en el portátil** para desplegar; solo Git y cuenta en GitHub + Render.

## ¿Puedo ir subiendo poco a poco?

Sí. Flujo habitual:

1. Subes cambios a GitHub (`git push`).
2. En Render, si activas **Auto-Deploy**, cada push **vuelve a construir y publicar** la web. Verás el resultado en la URL que te asignen (puede tardar varios minutos en el plan gratis).
3. No hace falta “terminar todo” antes: cada despliegue refleja el estado actual del código. Si algo falla el build, Render muestra el log.

## Pasos resumidos

1. Crea repositorio en **GitHub** y sube este proyecto (sin `.env` con secretos reales; usa variables en Render).
2. Crea cuenta en **Render** y conecta el repo.
3. **New → Blueprint** y selecciona el archivo `render.yaml`, *o* **New → Web Service** con **Docker**, raíz del repo, Dockerfile `./Dockerfile`.
4. En **Environment** del servicio, define al menos:
   - `MANTENIMIENTO_SESSION_SECRET`: cadena larga aleatoria (firma de cookies de sesión).
   - Si usas datos fuera del repo, configura rutas o variables que ya uses en `.env.example`.
5. **Datos/Persistencia (plan gratis):** el disco del contenedor puede **reiniciarse**; no confíes solo en archivos guardados ahí para producción. Valora base de datos gestionada o backups.
6. **SQL corporativo:** si la app lee una base **solo en la intranet**, desde Render en Internet **no habrá acceso** salvo VPN/túnel/aprobar con TI.

## Comprobar

- `GET https://tu-servicio.onrender.com/health` → `{"status":"ok"}`
- Abre la raíz en el navegador: debe cargar el login del React (si `web/dist` se generó bien).

## Límites del plan gratis Render

- El servicio **se duerme** tras inactividad; la primera visita puede tardar ~1 minuto.
- Recursos limitados; si el build de Playwright falla por memoria, revisa los logs o comenta con soporte/plan superior.
