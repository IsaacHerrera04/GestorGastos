# Gestor de Gastos

API REST para llevar el control de gastos personales. Cada usuario se registra, crea sus propias categorías, anota sus gastos y puede consultar cuánto gastó en el mes y en qué.

Hice este proyecto para practicar Python y aprender cómo funciona una API por dentro: autenticación, consultas SQL y manejo de errores. Por ahora solo es el backend y se prueba con `curl` o Postman.

## Tecnologías

- Python y Flask
- PostgreSQL (con psycopg2, sin ORM)
- JWT para la autenticación
- bcrypt para guardar las contraseñas hasheadas

## Instalación

1. Clonar el repositorio e instalar las dependencias:

```bash
git clone https://github.com/IsaacHerrera04/GestorGastos.git
cd GestorGastos
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

2. Crear una base de datos en PostgreSQL llamada `gestorgastos` con estas tablas:

```sql
CREATE TABLE usuarios (
    id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    nombre VARCHAR(50) NOT NULL,
    email VARCHAR(100) NOT NULL UNIQUE,
    contraseña VARCHAR(255) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE categorias (
    id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    nombre VARCHAR(50) NOT NULL,
    usuario_id INTEGER NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE gastos (
    id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    usuario_id INTEGER NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    descripcion VARCHAR(255) NOT NULL,
    cantidad NUMERIC(10,2) NOT NULL,
    fecha DATE DEFAULT CURRENT_DATE,
    categoria_id INTEGER NOT NULL REFERENCES categorias(id) ON DELETE CASCADE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_categorias_usuario ON categorias (usuario_id);
CREATE INDEX idx_gastos_usuario ON gastos (usuario_id);
CREATE INDEX idx_gastos_fecha ON gastos (fecha);
```

3. Crear el archivo `backend/.env` con los datos de la conexión:

```
SECRET_KEY=una_clave_larga_y_aleatoria
DB_USER=postgres
DB_PASSWORD=tu_contraseña
DB_HOST=localhost
DB_PORT=5432
DB_NAME=gestorgastos
```

Para generar la `SECRET_KEY` se puede usar `python3 -c "import secrets; print(secrets.token_hex(32))"`.

4. Correr el servidor desde la raíz del proyecto:

```bash
flask --app backend.app run --debug
```

La API queda en `http://127.0.0.1:5000`.

## Endpoints

| Método | Ruta | Descripción |
|---|---|---|
| POST | `/auth/register` | Crear una cuenta |
| POST | `/auth/login` | Iniciar sesión, devuelve el token |
| GET | `/auth/me` | Datos del usuario |
| POST | `/categorias` | Crear una categoría |
| GET | `/categorias` | Listar mis categorías |
| PUT | `/categorias/<id>` | Cambiar el nombre de una categoría |
| DELETE | `/categorias/<id>` | Eliminar una categoría y sus gastos |
| POST | `/gastos` | Registrar un gasto |
| GET | `/gastos` | Listar mis gastos |
| GET | `/gastos/<id>` | Ver un gasto |
| PUT | `/gastos/<id>` | Editar un gasto |
| DELETE | `/gastos/<id>` | Eliminar un gasto |
| GET | `/resumen?mes=2026-12` | Total del mes y por categoría |

Excepto el registro y el login, todas las rutas necesitan el header `Authorization: Bearer <token>`. El token dura una hora.

`GET /gastos` acepta los filtros `desde`, `hasta` y `categoria` (el id), y se pueden combinar:

```
/gastos?desde=2026-12-01&hasta=2026-12-31&categoria=1
```

## Ejemplo de uso

Iniciar sesión:

```bash
curl -X POST http://127.0.0.1:5000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email": "yo@ejemplo.com", "password": "secreto123"}'
```

Registrar un gasto con el token que devolvió el login (si no se manda `date`, se usa la fecha de hoy):

```bash
curl -X POST http://127.0.0.1:5000/gastos \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $TOKEN" \
  -d '{"description": "Tacos", "amount": 85.50, "category_id": 1, "date": "2026-12-20"}'
```

Consultar el resumen del mes:

```bash
curl "http://127.0.0.1:5000/resumen?mes=2026-12" -H "Authorization: Bearer $TOKEN"
```

```json
{
  "month": "2026-12",
  "total": 265.5,
  "categories": [
    {"category_id": 2, "category_name": "Entretenimiento", "total": 180.0},
    {"category_id": 1, "category_name": "Comida", "total": 85.5}
  ]
}
```

## Pendientes

- Tests con pytest
- Separar las rutas en Blueprints
- Mejorar las validaciones y el manejo de errores
- Presupuestos mensuales por categoría
