import os
from flask import Flask, request, jsonify, g
from flask_cors import CORS
import mysql.connector
from mysql.connector import pooling
import datetime
import sys

# --- CONFIGURACIÓN DE BASE DE DATOS (DINÁMICA) ---
DB_CONFIG = {
    'host': os.environ.get('DB_HOST', 'localhost'),
    'user': os.environ.get('DB_USER', 'root'),
    'password': os.environ.get('DB_PASSWORD', ''),
    'database': os.environ.get('DB_NAME', 'Datos_api'),
    'port': int(os.environ.get('DB_PORT', 3306))
}

app = Flask(__name__)
CORS(app)

# Crear pool de conexiones
try:
    db_pool = mysql.connector.pooling.MySQLConnectionPool(
        pool_name="mypool",
        pool_size=5,
        **DB_CONFIG
    )
    print(f"Conectado a BD: {DB_CONFIG['host']} -> {DB_CONFIG['database']}")
except mysql.connector.Error as err:
    print(f"ERROR CRITICO BD: {err}")

def get_db():
    if 'db' not in g:
        g.db = db_pool.get_connection()
    return g.db

@app.teardown_appcontext
def close_db(exception):
    db = g.pop('db', None)
    if db is not None:
        db.close()

# --- AUTO-REPARACIÓN ---
def check_and_create_table():
    try:
        conn = mysql.connector.connect(**DB_CONFIG)
        cursor = conn.cursor()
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
            tiempo_hhmmss VARCHAR(20),
            tiempo_milis BIGINT,
            estadoActividad VARCHAR(100),
            estado VARCHAR(100)
        )
        """
        cursor.execute(sql_create)
        conn.commit()
        cursor.close()
        conn.close()
        print("Tablas verificadas.")
    except Exception as e:
        print(f"Nota: No se pudo verificar tablas (normal si la BD es nueva o remota): {e}")

if __name__ == '__main__':
    check_and_create_table()

# --- UTILIDADES ---
def get_utc5_now():
    return datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=5)

def timestamp_to_mysql(ts):
    if not ts: return None
    try:
        return datetime.datetime.fromtimestamp(int(ts) / 1000.0).strftime('%Y-%m-%d %H:%M:%S')
    except: return None

# --- ENDPOINTS ---
@app.route('/maquinas', methods=['GET'])
def get_maquinas():
    cursor = None 
    try:
        db = get_db()
        cursor = db.cursor(dictionary=True)
        cursor.execute("SELECT codigo, nombre FROM maquinas WHERE activo = TRUE ORDER BY codigo ASC")
        return jsonify(cursor.fetchall()), 200
    except Exception as e: return jsonify({"error": str(e)}), 500
    finally:
        if cursor: cursor.close()

@app.route('/operadores', methods=['GET'])
def get_operadores():
    cursor = None
    try:
        db = get_db()
        cursor = db.cursor(dictionary=True)
        cursor.execute("SELECT codigo, nombre FROM operadores WHERE activo = TRUE ORDER BY nombre ASC")
        return jsonify(cursor.fetchall()), 200
    except Exception as e: return jsonify({"error": str(e)}), 500
    finally:
        if cursor: cursor.close()

@app.route('/send', methods=['POST'])
def send():
    cursor = None
    
    data = request.get_json() or {}
    uuid = data.get('uuid')
    estado_actividad = data.get('estadoActividad')
    
    if not uuid: return jsonify({"status": "error", "message": "Falta UUID"}), 400
    print(f"--> RECIBIDO: {estado_actividad}")

    try:
        db = get_db()
        cursor = db.cursor()
        cursor.execute("SELECT id FROM registros WHERE uuid = %s", (uuid,))
        existe = cursor.fetchone()

        def val_str(k): v = data.get(k); return str(v) if v is not None else ""
        def val_int(k): v = data.get(k); return int(v) if v is not None else 0

        now_utc5 = get_utc5_now()
        fecha_act = now_utc5.strftime('%Y-%m-%d')
        hora_act = now_utc5.strftime('%H:%M:%S')
        
        fecha_inicio_app = timestamp_to_mysql(data.get('fecha'))

        if estado_actividad == "EN_PROCESO":
            if existe: return jsonify({"status": "error", "message": "Ya existe"}), 409

            sql = """INSERT INTO registros (
                uuid, codigoMaquina, nombreMaquina, orden, codigoOperador, nombreOperador, actividad, 
                cicloRegulado, modo, observaciones, fecha_inicio, hora_inicio, tiempo_hhmmss, tiempo_milis, 
                estadoActividad, estado
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, '00:00:00', 0, %s, 'PENDIENTE')"""
            vals = (uuid, val_str('codigoMaquina'), val_str('nombreMaquina'), val_str('orden'),
                    val_str('codigoOperador'), val_str('nombreOperador'), val_str('actividad'),
                    "", "", "", fecha_act, hora_act, estado_actividad)
            cursor.execute(sql, vals)
            db.commit()
            return jsonify({"status": "success", "message": "Iniciado"}), 201

        elif estado_actividad == "FINALIZADO":
            tiempo_milis = val_int('tiempoTranscurrido')
            seconds = tiempo_milis // 1000
            m, s = divmod(seconds, 60)
            h, m = divmod(m, 60)
            tiempo_str = f"{h:02d}:{m:02d}:{s:02d}"

            if existe:
                sql = """UPDATE registros SET fecha_fin=%s, hora_fin=%s, tiempo_hhmmss=%s, tiempo_milis=%s, 
                    estadoActividad=%s, observaciones=%s, cicloRegulado=%s, modo=%s, estado='FINALIZADO' WHERE uuid=%s"""
                vals = (fecha_act, hora_act, tiempo_str, tiempo_milis, estado_actividad, 
                        val_str('observaciones'), val_str('cicloRegulado'), val_str('modo'), uuid)
                cursor.execute(sql, vals)
                db.commit()
                return jsonify({"status": "success", "message": "Finalizado"}), 200
            else:
                sql = """INSERT INTO registros (
                    uuid, codigoMaquina, nombreMaquina, orden, codigoOperador, nombreOperador, actividad, 
                    cicloRegulado, modo, observaciones, fecha_inicio, hora_inicio, fecha_fin, hora_fin,
                    tiempo_hhmmss, tiempo_milis, estadoActividad, estado
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'FINALIZADO', 'FINALIZADO')"""
                vals = (uuid, val_str('codigoMaquina'), val_str('nombreMaquina'), val_str('orden'),
                        val_str('codigoOperador'), val_str('nombreOperador'), val_str('actividad'),
                        val_str('cicloRegulado'), val_str('modo'), val_str('observaciones'),
                        fecha_act, hora_act, fecha_act, hora_act, tiempo_str, tiempo_milis)
                cursor.execute(sql, vals)
                db.commit()
                return jsonify({"status": "success", "message": "Guardado OK"}), 201

    except Exception as e:
        print(f"Error: {e}")
        return jsonify({"error": str(e)}), 500
    finally:
        if cursor: cursor.close()

@app.route('/data', methods=['GET'])
def get_data():
    return "OK", 200

if __name__ == '__main__':
    from waitress import serve
    # En local usa puerto 8080, en la nube el puerto que asigne Render
    port = int(os.environ.get('PORT', 8080))
    print(f"--- SERVIDOR LISTO EN PUERTO {port} ---")
    serve(app, host='0.0.0.0', port=port)