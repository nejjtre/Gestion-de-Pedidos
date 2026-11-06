"""Respaldo diario de la base de datos (RNF-04).

Uso:
    python scripts/respaldo.py

Programarlo todos los días (ver README, sección "Respaldo automático"):
    Windows:  schtasks /create /sc daily /st 21:30 /tn "Respaldo Casa del Arroz" ^
              /tr "C:\\casa-del-arroz-jesus\\.venv\\Scripts\\python.exe C:\\casa-del-arroz-jesus\\scripts\\respaldo.py"
    Linux:    30 21 * * * cd /opt/casa-del-arroz-jesus && .venv/bin/python scripts/respaldo.py

Usa el usuario de MySQL de solo respaldo (BACKUP_DB_USER) definido en .env. La contraseña se pasa
por variable de entorno, no en la línea de comandos. Conserva los últimos BACKUP_DIAS días.
"""
import gzip
import os
import shutil
import subprocess
import sys
from datetime import datetime, timedelta

from dotenv import load_dotenv

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
load_dotenv(os.path.join(RAIZ, '.env'))


def buscar_programa(variable, nombres):
    ruta = os.getenv(variable)
    if ruta:
        return ruta
    for nombre in nombres:
        encontrado = shutil.which(nombre)
        if encontrado:
            return encontrado
    raise SystemExit(f'No se encontró {nombres[0]}. Indique la ruta en {variable} dentro de .env.')


def carpeta_respaldos():
    carpeta = os.getenv('BACKUP_DIR', 'respaldos')
    if not os.path.isabs(carpeta):
        carpeta = os.path.join(RAIZ, carpeta)
    os.makedirs(carpeta, exist_ok=True)
    return carpeta


def limpiar_antiguos(carpeta, dias):
    limite = datetime.now() - timedelta(days=dias)
    for nombre in os.listdir(carpeta):
        ruta = os.path.join(carpeta, nombre)
        if nombre.startswith('gestion_clientes_') and datetime.fromtimestamp(os.path.getmtime(ruta)) < limite:
            os.remove(ruta)


def respaldar_sqlite(url, carpeta, marca):
    origen = url.replace('sqlite:///', '', 1)
    if not os.path.isabs(origen):
        origen = os.path.join(RAIZ, 'instance', origen) if not os.path.exists(origen) else origen
    destino = os.path.join(carpeta, f'gestion_clientes_{marca}.sqlite')
    shutil.copy2(origen, destino)
    return destino


def respaldar_mysql(carpeta, marca):
    mysqldump = buscar_programa('MYSQLDUMP_PATH', ['mysqldump', 'mariadb-dump'])
    base = os.getenv('DB_NAME', 'gestion_clientes')
    entorno = dict(os.environ, MYSQL_PWD=os.getenv('BACKUP_DB_PASSWORD', ''))
    comando = [mysqldump, f'--host={os.getenv("DB_HOST", "127.0.0.1")}', f'--port={os.getenv("DB_PORT", "3306")}',
               f'--user={os.getenv("BACKUP_DB_USER", "casa_arroz_respaldo")}', '--single-transaction',
               '--no-tablespaces', '--skip-triggers', '--default-character-set=utf8mb4', '--hex-blob', base]
    destino = os.path.join(carpeta, f'gestion_clientes_{marca}.sql.gz')
    proceso = subprocess.Popen(comando, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=entorno)
    with gzip.open(destino, 'wb') as salida:
        shutil.copyfileobj(proceso.stdout, salida)
    error = proceso.stderr.read().decode('utf-8', 'replace')
    if proceso.wait() != 0:
        os.remove(destino)
        raise SystemExit(f'El respaldo falló: {error.strip()}')
    with gzip.open(destino, 'rt', encoding='utf-8', errors='replace') as f:
        contenido = f.read()
    if 'Dump completed' not in contenido or 'CREATE TABLE `pedido`' not in contenido:
        raise SystemExit('El archivo de respaldo está incompleto.')
    return destino


def main():
    carpeta = carpeta_respaldos()
    marca = datetime.now().strftime('%Y-%m-%d_%H%M')
    url = os.getenv('DATABASE_URL', '')
    destino = respaldar_sqlite(url, carpeta, marca) if url.startswith('sqlite') else respaldar_mysql(carpeta, marca)
    limpiar_antiguos(carpeta, int(os.getenv('BACKUP_DIAS', '30')))
    print(f'Respaldo creado: {destino} ({os.path.getsize(destino) / 1024:.1f} KB)')


if __name__ == '__main__':
    sys.exit(main())
