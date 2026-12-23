from flask import Flask, jsonify, request
import psycopg2
from psycopg2.extras import RealDictCursor
from dotenv import load_dotenv
import os
from pathlib import Path
from datetime import date, datetime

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

# Autenticación

@app.route('/auth/register', methods=['POST'])
def register():
    # Si el body no es JSON válido queda como {} y la validación de abajo responde 400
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

# Categorías: cada usuario tiene las suyas, por eso todas las consultas filtran por usuario_id

@app.route('/categorias', methods=['POST'])
@login_requerido
def crear_categoria(user_id):
    data = request.get_json(silent=True) or {}
    nombre = data.get('name')
    if not nombre:
        return jsonify({'error': 'Name is required'}), 400
    conn = db_connection()
    cursor = conn.cursor(cursor_factory=RealDictCursor)
    cursor.execute("select * from categorias where nombre = %s and usuario_id = %s", (nombre, user_id))
    existing_category = cursor.fetchone()
    if existing_category:
        cursor.close()
        conn.close()
        return jsonify({'error': 'Category already exists'}), 409
    cursor.execute("insert into categorias (nombre, usuario_id) values (%s,%s) returning id, nombre", (nombre, user_id))
    categoria_id = cursor.fetchone()['id']
    conn.commit()
    cursor.close()
    conn.close()
    return jsonify({'id': categoria_id, 'name': nombre}), 201

@app.route('/categorias', methods=['GET'])
@login_requerido
def listar_categorias(user_id):
    conn = db_connection()
    cursor = conn.cursor(cursor_factory=RealDictCursor)
    cursor.execute("select id, nombre as name from categorias where usuario_id = %s order by nombre", (user_id,))
    categorias = cursor.fetchall()
    cursor.close()
    conn.close()
    return jsonify(categorias), 200
    
@app.route('/categorias/<int:id>', methods=['PUT'])
@login_requerido
def editar_categoria(user_id,id):
    data = request.get_json(silent=True) or {}
    nombre = data.get('name')
    if not nombre:
        return jsonify({'error': 'Name is required'}), 400
    conn = db_connection()
    cursor = conn.cursor(cursor_factory=RealDictCursor)
    cursor.execute("update categorias set nombre = %s where id = %s and usuario_id = %s returning id, nombre as name", (nombre, id, user_id))
    updated_category = cursor.fetchone()
    if cursor.rowcount == 0: # No existe o es de otro usuario, en ambos casos se responde 404
            cursor.close()
            conn.close()
            return jsonify({'error': 'Category not found'}), 404
    conn.commit()
    cursor.close()
    conn.close()
    return jsonify(updated_category), 200

@app.route('/categorias/<int:id>', methods=['DELETE'])
@login_requerido
def eliminar_categoria(user_id,id):
    # Al borrar una categoría también se borran sus gastos (ON DELETE CASCADE)
    conn = db_connection()
    cursor = conn.cursor(cursor_factory=RealDictCursor)
    cursor.execute("delete from categorias where id = %s and usuario_id = %s", (id, user_id))
    if cursor.rowcount == 0:
        cursor.close()
        conn.close()
        return jsonify({'error': 'Category not found'}), 404
    conn.commit()
    cursor.close()
    conn.close()
    return '', 204 # Se borró correctamente, no hay contenido que devolver

# Gastos

@app.route('/gastos', methods=['POST'])
@login_requerido
def crear_gasto(user_id):
    data = request.get_json(silent=True) or {}
    description = data.get('description')
    amount = data.get('amount')
    category = data.get('category_id')
    fecha = data.get('date')
    if not description or not amount or not category:
        return jsonify({'error': 'All fields are required'}), 400

    if not isinstance(amount, (int, float)) or amount <= 0:
        return jsonify({'error': 'Amount must be a positive number'}), 400

    if not isinstance(category, int):
        return jsonify({'error': 'Category must be a valid ID'}), 400

    if fecha is None:
        fecha = datetime.now().date()  # Si no se proporciona una fecha, se establece la fecha actual
    else:
        try:
            fecha = date.fromisoformat(fecha)  # Convierte la cadena de fecha en un objeto date
        except (ValueError, TypeError):
            return jsonify({'error': 'Date must be in YYYY-MM-DD format'}), 400

    conn = db_connection()
    cursor = conn.cursor(cursor_factory=RealDictCursor)
    # La llave foránea solo revisa que la categoría exista, no que sea del usuario
    cursor.execute('select * from categorias where id = %s and usuario_id = %s', (category, user_id))
    category_exists = cursor.fetchone()
    if not category_exists:
        cursor.close()
        conn.close()
        return jsonify({'error': 'Category does not exist'}), 400
    cursor.execute('insert into gastos (descripcion, cantidad, categoria_id, fecha, usuario_id) values (%s,%s,%s,%s,%s) returning id, descripcion as description, cantidad as amount, categoria_id as category_id, fecha as date', (description, amount, category, fecha, user_id))
    gasto_id = cursor.fetchone()['id']
    conn.commit()
    cursor.close()
    conn.close()
    return jsonify({'id': gasto_id, 'description': description, 'amount': amount, 'date': fecha.isoformat(), 'category_id': category}), 201


@app.route('/gastos', methods=['GET'])
@login_requerido
def listar_gastos(user_id):
    # Los filtros son opcionales, así que la consulta se arma según los que lleguen.
    # Los valores siempre van en params para evitar inyección SQL.
    query = 'select g.id, g.descripcion as description, g.cantidad as amount, g.fecha as date, g.categoria_id as category_id, c.nombre as category_name from gastos g join categorias c on g.categoria_id = c.id where g.usuario_id = %s'
    params = [user_id]
    desde = request.args.get('desde')
    hasta = request.args.get('hasta')
    categoria = request.args.get('categoria')
    if desde:
        try:
            desde = date.fromisoformat(desde)
        except (ValueError, TypeError):
            return jsonify({'error': 'Date must be in YYYY-MM-DD format'}), 400  
        query += ' and g.fecha >= %s'
        params.append(desde)
    if hasta:
        try:
            hasta = date.fromisoformat(hasta)
        except (ValueError, TypeError):
            return jsonify({'error': 'Date must be in YYYY-MM-DD format'}), 400
        
        query += ' and g.fecha <= %s'
        params.append(hasta)
    if categoria:
        try:
            categoria = int(categoria)  # Los query params siempre llegan como texto
        except ValueError:
            return jsonify({'error': 'Category must be a valid ID'}), 400
        query += ' and g.categoria_id = %s'
        params.append(categoria)
    query += ' order by g.fecha desc, g.id desc'
    conn = db_connection()
    cursor = conn.cursor(cursor_factory=RealDictCursor)
    cursor.execute(query, params)
        
    gastos = cursor.fetchall()
    # La base devuelve date y Decimal, se convierten para que el JSON quede limpio
    for gasto in gastos:
        gasto['date'] = gasto['date'].isoformat() 
        gasto['amount'] = float(gasto['amount'])
    cursor.close()
    conn.close()
    return jsonify(gastos), 200

@app.route('/gastos/<int:id>', methods=['GET'])
@login_requerido
def obtener_gasto(user_id, id):
    conn = db_connection()
    cursor = conn.cursor(cursor_factory=RealDictCursor)
    cursor.execute('select g.id, g.descripcion as description, g.cantidad as amount, g.fecha as date, g.categoria_id as category_id, c.nombre as category_name from gastos g join categorias c on g.categoria_id = c.id where g.usuario_id = %s and g.id = %s', (user_id, id))
    gasto = cursor.fetchone()
    if not gasto:
        cursor.close()
        conn.close()
        return jsonify({'error': 'Expense not found'}), 404
    gasto['date'] = gasto['date'].isoformat() 
    gasto['amount'] = float(gasto['amount'])
    cursor.close()
    conn.close()
    return jsonify(gasto), 200

@app.route('/gastos/<int:id>', methods=['DELETE'])
@login_requerido
def eliminar_gasto(user_id, id):
    conn = db_connection()
    cursor = conn.cursor(cursor_factory=RealDictCursor)
    cursor.execute('delete from gastos where id = %s and usuario_id = %s', (id, user_id))
    if cursor.rowcount == 0:
        cursor.close()
        conn.close()
        return jsonify({'error': 'Expense not found'}), 404
    conn.commit()
    cursor.close()
    conn.close()
    return '', 204

@app.route('/gastos/<int:id>', methods=['PUT'])
@login_requerido
def editar_gasto(user_id,id):
    # PUT reemplaza el gasto completo, por eso aquí la fecha sí es obligatoria
    data = request.get_json(silent=True) or {}
    description = data.get('description')
    amount = data.get('amount')
    category = data.get('category_id')
    fecha = data.get('date')

    if not description or not amount or not category or not fecha:
        return jsonify({"error": "All fields are required"}), 400
    if not isinstance(amount, (int, float)) or amount <= 0:
        return jsonify({"error": "Amount must be a positive number"}), 400
    if not isinstance(category, int):
        return jsonify({"error": "Category must be a valid ID"}), 400
    try:
        fecha = date.fromisoformat(fecha)
    except (ValueError, TypeError):
        return jsonify({"error": "Date must be in YYYY-MM-DD format"}), 400

    conn = db_connection()
    cursor = conn.cursor(cursor_factory=RealDictCursor)
    cursor.execute('select * from gastos where id = %s and usuario_id = %s', (id,user_id))
    gasto = cursor.fetchone()
    if not gasto:
        cursor.close()
        conn.close()
        return jsonify({"error":"Expense not found"}), 404
    cursor.execute('select * from categorias where id = %s and usuario_id = %s', (category,user_id))
    categoryy = cursor.fetchone()
    if not categoryy:
        cursor.close()
        conn.close()
        return jsonify({"error":"Category does not exist"}), 400 
    cursor.execute('update gastos set descripcion = %s, cantidad = %s, categoria_id = %s, fecha = %s where id=%s and usuario_id = %s returning id, descripcion as description, cantidad as amount, categoria_id as category_id, fecha as date', (description,amount,category,fecha,id,user_id))
    updated = cursor.fetchone()
    updated['amount'] = float(updated['amount'])
    updated['date'] = updated['date'].isoformat()
    conn.commit()
    cursor.close()
    conn.close()
    return jsonify(updated), 200
    
# Resumen

@app.route('/resumen', methods=['GET'])
@login_requerido
def resumir_mes(user_id):
    mes = request.args.get('mes')
    if not mes:
        return jsonify({'error': 'Month is required'}), 400
    try:
        mes = date.fromisoformat(mes + '-01')  # Primer día del mes
    except ValueError:
        return jsonify({'error': 'Month must be in YYYY-MM format'}), 400

    conn = db_connection()
    cursor = conn.cursor(cursor_factory=RealDictCursor)
    cursor.execute("select c.id as category_id, c.nombre as category_name, SUM(g.cantidad) as total from gastos g join categorias c on c.id = g.categoria_id where g.usuario_id = %s and g.fecha >= %s and g.fecha < %s + interval '1 month' group by c.id, c.nombre order by total desc", (user_id, mes, mes))
    categorias = cursor.fetchall()
    cursor.close()
    conn.close()

    total = 0
    for categoria in categorias:
        total += categoria['total']  # Se suma como Decimal para no perder precisión
        categoria['total'] = float(categoria['total'])

    return jsonify({'month': mes.strftime('%Y-%m'), 'total': float(total), 'categories': categorias}), 200
