from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from backend.config import SECRET_KEY

def hasher(password: str) -> str :
    salt = bcrypt.gensalt(rounds=12) # Genera un salt (secuencia de caracteres aleatorios), con un costo de 12
    hashed = bcrypt.hashpw(password.encode('utf-8'), salt) # Hashea la contraseña con el salt generado (ya encodificado en bytes)
    return hashed.decode('utf-8') # Devuelve la contraseña hasheada en formato string (decodificada de bytes a string)


def verify_psw(password: str, hashed_pw: str) -> bool:
    return bcrypt.checkpw(password.encode('utf-8'), hashed_pw.encode('utf-8')) #Compara la contraseña ingresada con la contraseña hasheada


def tokenJWT(user_id : int) -> str:
    #Define que llevará el token JWT: el id del usuario y la fecha de expiración
    payload = {
        'user_id': user_id,
        # 'exp' es un campo estándar de JWT: después de esta hora el token deja de ser válido.
        # Se usa UTC para que no dependa de la zona horaria del servidor.
        'exp': datetime.now(timezone.utc) + timedelta(hours=1)
    }
    #Genera el token JWT con la clave secreta y el algoritmo HS256
    token = jwt.encode(payload, SECRET_KEY, algorithm='HS256')
    return token

def verifyJWT(token: str):
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=['HS256'])
        return payload
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None

from functools import wraps
from flask import request, jsonify

# Decorador para las rutas que necesitan sesión: valida el token y le pasa el user_id a la ruta
def login_requerido(f):
    @wraps(f)  #Preserva la información de la función original (nombre, docstring, etc.) al envolverla con el decorador
    def wrapper(*args, **kwargs):
        auth_header = request.headers.get('Authorization')
        if not auth_header or not auth_header.startswith('Bearer '):
            return jsonify({"error": "Authorization header missing or invalid"}), 401
        tk = auth_header.split("Bearer ")[1] 
        payload = verifyJWT(tk)
        if payload is None:
            return jsonify({"error": "Invalid or expired token"}), 401


        return f(payload['user_id'], *args, **kwargs)
    return wrapper
