"""Restauración de un respaldo (RNF-04).

Comprobar un respaldo SIN tocar la base en uso (recomendado una vez al mes):
    python scripts/restaurar.py respaldos/gestion_clientes_2027-03-13_2130.sql.gz --verificar

Restaurar de verdad (reemplaza los datos actuales; pide confirmación):
    python scripts/restaurar.py respaldos/gestion_clientes_2027-03-13_2130.sql.gz

Necesita un usuario de MySQL con permiso para crear tablas (por ejemplo, root). Se pide al ejecutar.
"""
import argparse
import getpass
import gzip
import os
import shutil
import subprocess
import sys

from dotenv import load_dotenv

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
load_dotenv(os.path.join(RAIZ, '.env'))
TABLAS = ['usuario', 'cliente', 'producto', 'pedido', 'detalle_pedido', 'evento_bitacora', 'capacitacion']


def programa_mysql():
    ruta = os.getenv('MYSQL_PATH') or shutil.which('mysql') or shutil.which('mariadb')
    if not ruta:
        raise SystemExit('No se encontró el cliente mysql. Indique la ruta en MYSQL_PATH dentro de .env.')
    return ruta


def ejecutar(sql, usuario, clave, base=None, entrada=None):
    comando = [programa_mysql(), f'--host={os.getenv("DB_HOST", "127.0.0.1")}', f'--port={os.getenv("DB_PORT", "3306")}',
               f'--user={usuario}', '--default-character-set=utf8mb4', '--batch', '--skip-column-names']
    if base:
        comando.append(base)
    if sql:
        comando += ['-e', sql]
    r = subprocess.run(comando, input=entrada, capture_output=True, env=dict(os.environ, MYSQL_PWD=clave))
    if r.returncode != 0:
        raise SystemExit(r.stderr.decode('utf-8', 'replace').strip())
    return r.stdout.decode('utf-8', 'replace')


def conteos(usuario, clave, base):
    consulta = ' UNION ALL '.join(f"SELECT '{t}', COUNT(*) FROM `{t}`" for t in TABLAS)
    filas = ejecutar(consulta, usuario, clave, base)
    return {t: int(n) for t, n in (linea.split('\t') for linea in filas.strip().splitlines())}


def main():
    parser = argparse.ArgumentParser(description='Restaura un respaldo de gestion_clientes.')
    parser.add_argument('archivo')
    parser.add_argument('--verificar', action='store_true', help='restaura en una base temporal y compara')
    parser.add_argument('--usuario', default=os.getenv('ADMIN_DB_USER', 'root'))
    args = parser.parse_args()
    clave = os.getenv('ADMIN_DB_PASSWORD') or getpass.getpass(f'Contraseña de MySQL para {args.usuario}: ')
    abrir = gzip.open if args.archivo.endswith('.gz') else open
    with abrir(args.archivo, 'rb') as f:
        sql = f.read()

    base_actual = os.getenv('DB_NAME', 'gestion_clientes')
    if args.verificar:
        destino = base_actual + '_verificacion'
        ejecutar(f'DROP DATABASE IF EXISTS `{destino}`; CREATE DATABASE `{destino}` CHARACTER SET utf8mb4 '
                 f'COLLATE utf8mb4_unicode_ci;', args.usuario, clave)
        ejecutar(None, args.usuario, clave, destino, sql)
        restaurado = conteos(args.usuario, clave, destino)
        actual = conteos(args.usuario, clave, base_actual)
        print(f'{"tabla":<18}{"respaldo":>10}{"en uso":>10}')
        for t in TABLAS:
            print(f'{t:<18}{restaurado[t]:>10}{actual[t]:>10}')
        ejecutar(f'DROP DATABASE `{destino}`;', args.usuario, clave)
        print('Verificación correcta: el respaldo se restauró completo en una base temporal (ya eliminada).')
        print('Si el respaldo es de hoy, ambas columnas deben coincidir salvo lo registrado después del respaldo.')
        return 0

    if input(f'Esto REEMPLAZA los datos de "{base_actual}". Escriba RESTAURAR para continuar: ').strip() != 'RESTAURAR':
        print('Cancelado.')
        return 1
    ejecutar(None, args.usuario, clave, base_actual, sql)
    print('Restauración terminada:', conteos(args.usuario, clave, base_actual))
    return 0


if __name__ == '__main__':
    sys.exit(main())
