"""Configuración leída del archivo .env (ver .env.example).

Las credenciales nunca se escriben en el código: se leen de variables de entorno.
"""
import os
from urllib.parse import quote_plus

from dotenv import load_dotenv

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
load_dotenv(os.path.join(BASE_DIR, '.env'))


def _bool(nombre, defecto=False):
    valor = os.getenv(nombre)
    if valor is None:
        return defecto
    return valor.strip().lower() in ('1', 'true', 'si', 'sí', 'yes', 'on')


def url_base_de_datos():
    """Arma la URL de conexión.

    Si existe DATABASE_URL se usa tal cual (útil para SQLite de prueba).
    Si no, se arma la conexión a MySQL con DB_HOST, DB_PORT, DB_NAME, DB_USER y DB_PASSWORD.
    La contraseña se codifica para admitir símbolos como # o @.
    """
    url = os.getenv('DATABASE_URL')
    if url:
        return url
    host = os.getenv('DB_HOST', '127.0.0.1')
    puerto = os.getenv('DB_PORT', '3306')
    nombre = os.getenv('DB_NAME', 'gestion_clientes')
    usuario = os.getenv('DB_USER', 'casa_arroz_app')
    clave = quote_plus(os.getenv('DB_PASSWORD', ''))
    return f'mysql+pymysql://{usuario}:{clave}@{host}:{puerto}/{nombre}?charset=utf8mb4'


class Config:
    SECRET_KEY = os.getenv('SECRET_KEY') or 'solo-para-desarrollo-cambie-esta-clave'
    SQLALCHEMY_DATABASE_URI = url_base_de_datos()
    SQLALCHEMY_ENGINE_OPTIONS = {'pool_pre_ping': True, 'pool_recycle': 280}
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Sesión y cookies (RNF-06)
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'
    SESSION_COOKIE_SECURE = _bool('SESSION_COOKIE_SECURE', False)  # True cuando se use HTTPS
    REMEMBER_COOKIE_HTTPONLY = True
    PERMANENT_SESSION_LIFETIME = int(os.getenv('SESION_HORAS', '10')) * 3600
    WTF_CSRF_TIME_LIMIT = None  # el token dura lo que dura la sesión

    # Reglas del negocio (RN-03): umbral de productos distintos para pedido mayorista
    UMBRAL_MAYORISTA_PRODUCTOS = int(os.getenv('UMBRAL_MAYORISTA_PRODUCTOS', '10'))

    # Seguridad de acceso (RF-14)
    MAX_INTENTOS_FALLIDOS = int(os.getenv('MAX_INTENTOS_FALLIDOS', '5'))
    MINUTOS_BLOQUEO = int(os.getenv('MINUTOS_BLOQUEO', '15'))

    # Bitácora de actividad (RM-02, IUS-06): un evento "actividad" como máximo cada N segundos
    SEGUNDOS_ENTRE_ACTIVIDAD = int(os.getenv('SEGUNDOS_ENTRE_ACTIVIDAD', '60'))

    BCRYPT_ROUNDS = 12

    NOMBRE_COMERCIO = 'La Casa del Arroz Jesús'
    LEMA = 'De la chacra a la olla'
    VERSION = '1.1.0'


class ConfigPruebas(Config):
    TESTING = True
    # Por defecto SQLite en memoria; para probar en MySQL use una base VACÍA de pruebas, por ejemplo:
    # PRUEBAS_DATABASE_URL=mysql+pymysql://root:clave@127.0.0.1/gestion_clientes_prueba
    SQLALCHEMY_DATABASE_URI = os.getenv('PRUEBAS_DATABASE_URL', 'sqlite://')
    SQLALCHEMY_ENGINE_OPTIONS = {}
    WTF_CSRF_ENABLED = False
    SECRET_KEY = 'pruebas'
    SEGUNDOS_ENTRE_ACTIVIDAD = 0
    BCRYPT_ROUNDS = 4  # solo para que las pruebas corran rápido
