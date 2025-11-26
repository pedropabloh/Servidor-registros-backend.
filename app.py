from flask import Flask, request, jsonify, g
from flask_cors import CORS
import mysql.connector
from mysql.connector import pooling
import datetime
import sys

# --- CONFIGURACIÓN DE BASE DE DATOS ---
DB_CONFIG = {
    'host': 'localhost',
    'user': 'root',
    'password': '',  
    'database': 'Datos_api', 
    'port': 3306
}

app = Flask(__name__)
CORS(app)

# Crear un pool de conexiones a MySQL
try:
    db_pool = mysql.connector.pooling.MySQLConnectionPool(
        pool_name="mypool",
        pool_size=5,
        **DB_CONFIG
    )
    print(f"Conectado exitosamente a la base de datos: {DB_CONFIG['database']}")
except mysql.connector.Error as err:
    print(f"ERROR CRITICO: {err}")

def get_db():
    if 'db' not in g:
        g.db = db_pool.get_connection()
    return g.db

@app.teardown_appcontext
def close_db(exception):
    db = g.pop('db', None)
    if db is not None:
        db.close()

# --- AUTO-REPARACIÓN DE TABLA (NUEVA ESTRUCTURA) ---
def check_and_create_table():
    try:
        conn = mysql.connector.connect(**DB_CONFIG)
        cursor = conn.cursor()
        
        # Nueva estructura separando fechas y horas, y formato de tiempo
        sql_create = """
        CREATE TABLE IF NOT EXISTS registros (
            id INT AUTO_INCREMENT PRIMARY KEY,
            uuid VARCHAR(100),
            codigoMaquina VARCHAR(100),
            nombreMaquina VARCHAR(200),
            orden VARCHAR(100),
            codigoOperador VARCHAR(100),
            nombreOperador VARCHAR(200),
            actividad VARCHAR(200),
            cicloRegulado VARCHAR(100),
            modo VARCHAR(100),
            observaciones TEXT,
            
            fecha_inicio DATE,
            hora_inicio TIME,
            
            fecha_fin DATE,
            hora_fin TIME,
            
            tiempo_hhmmss VARCHAR(20), -- Formato hh:mm:ss
            tiempo_milis BIGINT,       -- Mantenemos los milisegundos por si acaso
            
            estadoActividad VARCHAR(100),
            estado VARCHAR(100)
        )
        """
        cursor.execute(sql_create)
        conn.commit()
        print("Verificación de tabla: COMPLETADA (Estructura Separada UTC-5)")
        cursor.close()
        conn.close()
    except Exception as e:
        print(f"ADVERTENCIA tabla: {e}")

check_and_create_table()

# --- UTILIDADES DE FECHA Y HORA UTC-5 ---

def get_utc5_now():
    """Obtiene la fecha y hora actual del sistema ajustada a UTC-5"""
    # Obtenemos UTC actual y restamos 5 horas
    return datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=5)

def millis_to_hhmmss(millis):
    """Convierte milisegundos a formato hh:mm:ss"""
    if millis is None: return "00:00:00"
    try:
        seconds = int(millis) // 1000
        m, s = divmod(seconds, 60)
        h, m = divmod(m, 60)
        return f"{h:02d}:{m:02d}:{s:02d}"
    except:
        return "00:00:00"

# --- ENDPOINTS DE CATÁLOGOS ---

@app.route('/maquinas', methods=['GET'])
def get_maquinas():
    try:
        db = get_db()
        cursor = db.cursor(dictionary=True)
        cursor.execute("SELECT codigo, nombre FROM maquinas WHERE activo = TRUE ORDER BY codigo ASC")
        return jsonify(cursor.fetchall()), 200
    except Exception as e: return jsonify({"error": str(e)}), 500

@app.route('/operadores', methods=['GET'])
def get_operadores():
    try:
        db = get_db()
        cursor = db.cursor(dictionary=True)
        cursor.execute("SELECT codigo, nombre FROM operadores WHERE activo = TRUE ORDER BY nombre ASC")
        return jsonify(cursor.fetchall()), 200
    except Exception as e: return jsonify({"error": str(e)}), 500

# --- ENDPOINT DE REGISTRO ---

@app.route('/send', methods=['POST'])
def send():
    data = request.get_json()
    if not data: return jsonify({"status": "error", "message": "No JSON"}), 400

    uuid = data.get('uuid')
    estado_actividad = data.get('estadoActividad')
    if not uuid: return jsonify({"status": "error", "message": "Falta UUID"}), 400

    print(f"--> RECIBIDO: {estado_actividad} | Ciclo: {data.get('cicloRegulado')}")

    try:
        db = get_db()
        cursor = db.cursor()
        cursor.execute("SELECT id FROM registros WHERE uuid = %s", (uuid,))
        existe = cursor.fetchone()

        # Helpers seguros
        def val_str(key): return str(data.get(key)) if data.get(key) is not None else ""
        def val_int(key): 
            try: return int(data.get(key)) if data.get(key) is not None else 0
            except: return 0

        # Obtenemos la hora exacta del SERVIDOR (UTC-5)
        now_utc5 = get_utc5_now()
        fecha_actual = now_utc5.strftime('%Y-%m-%d')
        hora_actual = now_utc5.strftime('%H:%M:%S')

        if estado_actividad == "EN_PROCESO":
            if existe: return jsonify({"status": "error", "message": "Ya existe"}), 409
            
            sql = """INSERT INTO registros (
                uuid, codigoMaquina, nombreMaquina, orden, codigoOperador, 
                nombreOperador, actividad, cicloRegulado, modo, observaciones, 
                fecha_inicio, hora_inicio, 
                tiempo_hhmmss, tiempo_milis, 
                estadoActividad, estado
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'PENDIENTE')"""
            
            valores = (
                uuid, val_str('codigoMaquina'), val_str('nombreMaquina'), val_str('orden'),
                val_str('codigoOperador'), val_str('nombreOperador'), val_str('actividad'),
                "", "", "", # Ciclo y modo vacíos al inicio
                fecha_actual, hora_actual, # Usamos hora del sistema UTC-5
                "00:00:00", 0,
                estado_actividad
            )
            cursor.execute(sql, valores)
            db.commit()
            print("--> INICIO OK (UTC-5)")
            return jsonify({"status": "success", "message": "Iniciado"}), 201

        elif estado_actividad == "FINALIZADO":
            # Calculamos el formato hh:mm:ss basado en lo que envía la app (cronómetro real)
            tiempo_milis = val_int('tiempoTranscurrido')
            tiempo_str = millis_to_hhmmss(tiempo_milis)
            
            if existe:
                sql = """UPDATE registros SET 
                    fecha_fin = %s,
                    hora_fin = %s,
                    tiempo_hhmmss = %s,
                    tiempo_milis = %s,
                    estadoActividad = %s,
                    observaciones = %s,
                    cicloRegulado = %s,
                    modo = %s,
                    estado = 'FINALIZADO'
                    WHERE uuid = %s"""
                
                valores = (
                    fecha_actual, hora_actual, # Hora sistema UTC-5
                    tiempo_str, tiempo_milis,
                    estado_actividad,
                    val_str('observaciones'), val_str('cicloRegulado'), val_str('modo'),
                    uuid
                )
                cursor.execute(sql, valores)
                db.commit()
                print(f"--> FINALIZADO OK (UTC-5). Duración: {tiempo_str}")
                return jsonify({"status": "success", "message": "Finalizado OK"}), 200
            else:
                # Caso raro: Llega finalizado sin inicio previo (ej: offline severo)
                sql = """INSERT INTO registros (
                    uuid, codigoMaquina, nombreMaquina, orden, codigoOperador, 
                    nombreOperador, actividad, cicloRegulado, modo, observaciones, 
                    fecha_inicio, hora_inicio, 
                    fecha_fin, hora_fin,
                    tiempo_hhmmss, tiempo_milis, 
                    estadoActividad, estado
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'FINALIZADO', 'FINALIZADO')"""
                
                valores = (
                    uuid, val_str('codigoMaquina'), val_str('nombreMaquina'), val_str('orden'),
                    val_str('codigoOperador'), val_str('nombreOperador'), val_str('actividad'),
                    val_str('cicloRegulado'), val_str('modo'), val_str('observaciones'),
                    fecha_actual, hora_actual, # Inicio = Fin (aproximado)
                    fecha_actual, hora_actual,
                    tiempo_str, tiempo_milis
                )
                cursor.execute(sql, valores)
                db.commit()
                return jsonify({"status": "success", "message": "Guardado OK"}), 201

    except Exception as e:
        print(f"!!! ERROR: {e}")
        return jsonify({"status": "error", "message": str(e)}), 500
    finally:
        if cursor: cursor.close()

@app.route('/data', methods=['GET'])
def get_data():
    try:
        db = get_db()
        cursor = db.cursor(dictionary=True)
        cursor.execute("SELECT * FROM registros ORDER BY id DESC")
        rows = cursor.fetchall()
        # Convertir objetos date/time a string para JSON
        for row in rows:
            for key, val in row.items():
                if isinstance(val, (datetime.date, datetime.time, datetime.timedelta)):
                    row[key] = str(val)
        return jsonify(rows), 200
    except Exception as e: return jsonify({"error": str(e)}), 500

if __name__ == '__main__':
    from waitress import serve
    print("--- SERVIDOR UTC-5: FECHA/HORA SEPARADA Y TIEMPO hh:mm:ss ---")
    serve(app, host='0.0.0.0', port=8080)