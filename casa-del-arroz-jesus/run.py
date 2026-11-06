"""Punto de entrada.

Desarrollo:   flask --app run run --debug
Producción:   waitress-serve --listen=0.0.0.0:8000 run:app   (Windows o Linux)
"""
from app import create_app

app = create_app()

if __name__ == '__main__':
    app.run(host='127.0.0.1', port=5000)
