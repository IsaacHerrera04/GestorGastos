from dotenv import load_dotenv
from pathlib import Path
import os

load_dotenv(Path(__file__).parent / '.env')  # Carga las variables de entorno desde el archivo .env

SECRET_KEY = os.getenv("SECRET_KEY")  # Obtiene la clave secreta desde las variables de entorno