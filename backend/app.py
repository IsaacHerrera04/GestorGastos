from flask import Flask, jsonify, request
import psycopg2
from psycopg2.extras import RealDictCursor
from dotenv import load_dotenv
import os
from pathlib import Path

from backend.utils import hasher, verify_psw, tokenJWT, login_requerido

load_dotenv(Path(__file__).parent / '.env')  # Carga el .env que está junto a este archivo

def db_connection():
    conn = psycopg2.connect(
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        host=os.getenv("DB_HOST"),
        port=os.getenv("DB_PORT"),
        database=os.getenv("DB_NAME"),
    )
    return conn

app = Flask(__name__)

@app.route('/auth/register', methods=['POST'])
def register():
    data = request.get_json(silent=True) or {}
    name = data.get('name')
    email = data.get('email')
    password = data.get('password')

    if not email or not password or not name:
        return jsonify({'error': 'Email, password, and name are required'}), 400
    elif len(password) < 6:
        return jsonify({'error': 'Password must be at least 6 characters long'}), 400

    conn = db_connection()
    cursor = conn.cursor(cursor_factory=RealDictCursor)

    cursor.execute("select * from usuarios where email = %s", (email,))
    existing_user = cursor.fetchone()

    if existing_user:
        return jsonify({'error': 'User already exists'}), 409

    hashed_password = hasher(password)

    cursor.execute("INSERT INTO usuarios (nombre,email,contraseña) VALUES (%s, %s, %s)", (name, email, hashed_password))
    conn.commit() #Guarda los cambios en la base de datos
    cursor.close() #Cierra el cursor de la base de datos
    conn.close()   #Cierra la conexión a la base de datos

    return jsonify({'mensaje': 'Usuario registrado exitosamente'}), 201


@app.route('/auth/login',methods=['POST'])
def login():
    data = request.get_json(silent=True) or {}
    email=data.get("email")
    password = data.get('password')

    if not email or not password:
        return jsonify({'Error': 'Email and password are required'}),400
    
    conn = db_connection()
    cursor = conn.cursor(cursor_factory = RealDictCursor)
    
    cursor.execute("select * from usuarios where email = %s", (email,))
    user = cursor.fetchone()

    if not user:
        cursor.close()
        conn.close()
        return jsonify({'Error': 'User not found'}), 401
    if not verify_psw(password, user['contraseña']):
        cursor.close()
        conn.close()
        return jsonify({'Error': 'Invalid password'}), 401
    
    jwt_token = tokenJWT(user['id'])
    cursor.close()
    conn.close()
    
    return jsonify({'token': jwt_token}), 200

@app.route('/auth/me', methods=['GET'])
@login_requerido
def me(user_id):        
    conn = db_connection()
    cursor = conn.cursor(cursor_factory=RealDictCursor)

    cursor.execute("select nombre,email,created_at from usuarios where id = %s", (user_id,))
    user = cursor.fetchone() 
    cursor.close()
    conn.close()
    if not user:
        return jsonify({'error': 'User not found'}), 404
    return jsonify(user), 200