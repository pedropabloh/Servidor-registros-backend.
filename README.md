**Microservicio Flask (Registros)**

- **Descripción:** Microservicio Flask que expone `POST /send` y `GET /data`.

- **Archivos principales:**
  - `app.py`: servidor Flask (escucha en `0.0.0.0:5000`).
  - `registros.db`: SQLite con tabla `registros`.
  - `dump_registros.py`: volcado de la tabla `registros` a `dump.json`.

- **Dependencias:**
  - `Flask==3.1.2`
  - `Flask-Cors==4.0.0`

- **Ejecutar localmente (PowerShell):**
```powershell
C:/Users/ADMIN/AppData/Local/Programs/Python/Python314/python.exe c:\Users\ADMIN\Microserver\app.py
```

- **Probar desde PC (PowerShell) — POST ejemplo:**
```powershell
$body = '{"codigoMaquina":"M001","nombreMaquina":"Torno","orden":"O123","codigoOperador":"OP1","nombreOperador":"Ana","actividad":"arranque","cicloRegulado":"S","modo":"auto","observaciones":"ninguna","tiempoTranscurrido":120,"fecha":1700390400,"estado":"PENDIENTE"}'
Invoke-RestMethod -Uri "http://127.0.0.1:5000/send" -Method Post -ContentType "application/json" -Body $body
Invoke-RestMethod -Uri "http://127.0.0.1:5000/data" -Method Get
```

- **Probar desde Android (misma LAN):**
  - Usa la IP del host: `http://<HOST_IP>:5000/send` (ej. `http://192.168.1.12:5000/send`).
  - JSON debe usar los nombres exactos de `Registro.kt`:
    - `codigoMaquina`, `nombreMaquina`, `orden`, `codigoOperador`, `nombreOperador`, `actividad`, `cicloRegulado`, `modo`, `observaciones`, `tiempoTranscurrido`, `fecha`, `estado`

- **Respuesta esperada al POST:**
  - `{"status": "success", "message": "Registro guardado correctamente"}`

- **Abrir puerto en Windows Firewall (requiere admin):**
```powershell
New-NetFirewallRule -DisplayName "Flask 5000" -Direction Inbound -LocalPort 5000 -Protocol TCP -Action Allow
```

- **Volcar DB a JSON:**
```powershell
C:/Users/ADMIN/AppData/Local/Programs/Python/Python314/python.exe c:\Users\ADMIN\Microserver\dump_registros.py
Get-Content c:\Users\ADMIN\Microserver\dump.json -Raw
```

Si quieres que haga el `New-NetFirewallRule` por ti, confírmalo y lo intento (puede pedir elevación/administrador).
# Microservicio Flask - Instrucciones

## 1. Instalar dependencias

Asegúrate de tener Python 3.7+ y pip instalados.

```sh
pip install flask
```

## 2. Ejecutar el servidor

```sh
python app.py
```

El servidor estará disponible en http://0.0.0.0:5000

## 3. Probar los endpoints

### Enviar datos (POST /send)

Ejemplo usando curl (PowerShell):

```sh
curl -X POST http://localhost:5000/send ^
  -H "Content-Type: application/json" ^
  -d "{\"usuario\":\"Juan\",\"evento\":\"login\",\"hora\":\"2025-11-18T07:57:00\"}"
```

### Obtener datos (GET /data)

Ejemplo usando curl:

```sh
curl http://localhost:5000/data
```

También puedes usar Postman para probar ambos endpoints enviando y recibiendo JSON.

---

## Cambios añadidos

- CORS habilitado para permitir peticiones desde la app móvil.
- Validación mínima de payload (`usuario`, `evento`, `hora`).
- Persistencia simple en `data.json` (se guarda cada POST).
- Archivos añadidos: `requirements.txt`, `Dockerfile`, `data.json`.

## Instalación rápida (Windows PowerShell)

```powershell
python -m pip install -r requirements.txt
python app.py
```

## Pruebas (PowerShell - `Invoke-RestMethod`)

POST /send:

```powershell
Invoke-RestMethod -Uri "http://192.168.1.8:5000/send" -Method Post -ContentType "application/json" -Body '{"usuario":"Juan","evento":"login","hora":"2025-11-19T12:00:00"}'
```

GET /data:

```powershell
Invoke-RestMethod -Uri "http://192.168.1.8:5000/data" -Method Get
```

## Docker (opcional)

Construir imagen:

```powershell
docker build -t microservicio-flask:latest .
```

Ejecutar contenedor (mapea puerto 5000):

```powershell
docker run -p 5000:5000 microservicio-flask:latest
```

## Notas

- `data.json` se crea en la misma carpeta y contiene todos los eventos recibidos.
- Si necesitas autenticación, índice de eventos o limpieza, puedo añadir esas mejoras.
