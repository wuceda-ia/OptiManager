# Instalación en otra PC (Windows)

Esta guía te permite mover y ejecutar el dashboard en otra computadora de forma estable, ya sea en red local o en modo local.

## 1) Requisitos previos

- Windows 10/11
- Python 3.10 o superior
- PowerShell
- (Opcional) Git, si vas a clonar repositorio

Verifica Python:

```powershell
python --version
```

## 2) Copiar el proyecto

Tienes 2 opciones:

- Copiar la carpeta completa del proyecto (`D:\dashboard`) con USB/red.
- Clonar el repo y luego copiar archivos de datos/configuración local.

## 3) Archivos importantes que debes llevar

Como mínimo:

- `data/` (Excel de operación)
- `src/mantenimiento_saas/auth/users.json` (usuarios)

Recomendado para conservar compatibilidad de sesiones:

- `.mantenimiento_session_secret` (raíz del proyecto)

Si no copias ese archivo, no pasa nada grave: solo se invalidan sesiones anteriores y los usuarios deberán volver a iniciar sesión.

## 4) Crear entorno virtual e instalar dependencias

Desde la carpeta del proyecto:

```powershell
cd D:\dashboard
python -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

## 5) Configurar variables de entorno (opcional pero recomendado)

Copia `.env.example` como `.env`:

```powershell
Copy-Item .env.example .env
```

Opciones disponibles:

- `MANTENIMIENTO_DATA_DIR` -> ruta donde están los Excel
- `MANTENIMIENTO_META_PCT` -> meta de cumplimiento
- `MANTENIMIENTO_SESSION_SECRET` -> secreto de firmado de sesión

Notas:

- Si no defines `MANTENIMIENTO_SESSION_SECRET`, la app usa/crea `.mantenimiento_session_secret`.
- Para mover entre PCs sin cortar sesiones, usa el mismo secreto (archivo o variable).

## 6) Ejecutar la aplicación

```powershell
cd D:\dashboard
.venv\Scripts\activate
python -m streamlit run app.py
```

Normalmente abre en:

- `http://localhost:8501`

## 7) Acceso desde otra máquina en red local

La configuración actual usa `0.0.0.0:8501`, por lo que otros equipos de la LAN pueden entrar con:

- `http://IP_DE_TU_PC:8501`

Checklist rápido:

- Ambas PCs en la misma red
- Firewall de Windows permite el puerto `8501`
- No hay otra app usando ese puerto

## 8) Comprobación de funcionamiento

1. Inicia sesión.
2. Verifica que cargue el Excel correcto.
3. Entra a módulo de calibraciones y valida que muestre registros.
4. Cierra sesión e inicia de nuevo para validar persistencia.

## 9) Gestión de usuarios

Para crear o modificar usuarios:

```powershell
cd D:\dashboard
.venv\Scripts\activate
python add_user.py
```

Las contraseñas nuevas quedan en `bcrypt` (más seguro).  
Si hay usuarios antiguos con hash legado, se migran automáticamente a `bcrypt` tras login exitoso.

## 10) Problemas comunes

- **No encuentra Excel**  
  Coloca el `.xlsx` en `data/` o configura `MANTENIMIENTO_DATA_DIR`.

- **Puerto ocupado**  
  Cambia el puerto al ejecutar:
  ```powershell
  python -m streamlit run app.py --server.port 8502
  ```

- **No abre desde otra PC**  
  Revisa firewall y usa IP correcta (`ipconfig`).

- **Sesiones cerradas después de mover proyecto**  
  Copia `.mantenimiento_session_secret` o configura `MANTENIMIENTO_SESSION_SECRET` igual en ambas máquinas.

## 11) Recomendaciones para producción futura

- Usar HTTPS con proxy (Nginx/Caddy).
- No exponer el puerto directamente a internet sin controles.
- Respaldar `data/`, `users.json` y configuración segura.
- Migrar progresivamente de Excel a base de datos cuando escale el uso.

