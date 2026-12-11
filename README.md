# Gestor de eventos con MongoDB

Aplicación de consola en Python que carga los archivos locales `eventos.json` e `invitados.json` y trabaja con MongoDB. El código consulta/lista y filtra eventos e invitados, permite verificar el acceso de una persona a un evento y calcula un resumen de los eventos con más participantes. La base configurada se llama `gestor_db`, con colecciones `eventos` e `invitados`.

## Requisitos y ejecución

Se necesita Python, MongoDB en ejecución y el paquete PyMongo. La conexión predeterminada apunta a MongoDB local en `localhost:27017`.

```bash
python -m venv .venv
# Linux/macOS
source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install pymongo
python app.py
```

Ejecuta el comando desde la raíz para que el programa encuentre los JSON de entrada. Al iniciar, la aplicación prepara la base y presenta el menú interactivo. Si usas otra instancia MongoDB, ajusta la configuración de conexión en `app.py` sin guardar credenciales en el repositorio.

## Archivos

- `app.py`: conexión, carga inicial, consultas y menú de consola.
- `eventos.json`, `invitados.json`: fuentes de datos de ejemplo/entrada; evita publicar información personal real en estos archivos.
