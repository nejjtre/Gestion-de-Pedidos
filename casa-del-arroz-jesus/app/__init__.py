"""Sistema de gestión de clientes · La Casa del Arroz Jesús · "De la chacra a la olla"."""
import time as _time
from decimal import Decimal

from flask import Flask, render_template, request, session
from flask_login import current_user

from .config import Config
from .extensions import csrf, db, login_manager
from .models import ETIQUETA_ESTADO, Usuario


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)

    @login_manager.unauthorized_handler
    def sin_sesion():
        from flask import jsonify, redirect, url_for
        if request.path.startswith('/api/'):
            return jsonify({'ok': False, 'error': 'La sesión venció. Inicie sesión de nuevo.'}), 401
        return redirect(url_for('auth.login', next=request.full_path if request.method == 'GET' else None))

    @login_manager.user_loader
    def cargar_usuario(id_usuario):
        usuario = db.session.get(Usuario, int(id_usuario))
        return usuario if usuario is not None and usuario.activo else None

    from .routes.api import bp as api_bp
    from .routes.auth import bp as auth_bp
    from .routes.bitacora import bp as bitacora_bp
    from .routes.clientes import bp as clientes_bp
    from .routes.inicio import bp as inicio_bp
    from .routes.pedidos import bp as pedidos_bp
    from .routes.productos import bp as productos_bp
    from .routes.reportes import bp as reportes_bp
    from .routes.usuarios import bp as usuarios_bp
    for bp in (auth_bp, inicio_bp, clientes_bp, pedidos_bp, productos_bp, bitacora_bp, reportes_bp,
               usuarios_bp, api_bp):
        app.register_blueprint(bp)

    from .cli import registrar_comandos
    registrar_comandos(app)

    _filtros(app)
    _seguridad(app)
    _actividad(app)
    _errores(app)
    return app


def _filtros(app):
    @app.template_filter('soles')
    def soles(valor):
        return f'S/ {Decimal(valor or 0):,.2f}'

    @app.template_filter('cantidad')
    def cantidad(valor):
        valor = Decimal(valor or 0)
        return f'{valor:.0f}' if valor == valor.to_integral() else f'{valor:.2f}'

    @app.template_filter('fecha')
    def fecha(valor):
        return valor.strftime('%d/%m/%Y') if valor else '—'

    @app.template_filter('hora')
    def hora(valor):
        return valor.strftime('%H:%M:%S') if valor else '—'

    @app.template_filter('fecha_hora')
    def fecha_hora(valor):
        return valor.strftime('%d/%m/%Y %H:%M') if valor else '—'

    @app.context_processor
    def contexto():
        return {
            'NOMBRE_COMERCIO': app.config['NOMBRE_COMERCIO'], 'LEMA': app.config['LEMA'],
            'VERSION': app.config['VERSION'], 'ETIQUETA_ESTADO': ETIQUETA_ESTADO,
        }


def _seguridad(app):
    @app.after_request
    def cabeceras(respuesta):
        respuesta.headers.setdefault('X-Content-Type-Options', 'nosniff')
        respuesta.headers.setdefault('X-Frame-Options', 'DENY')
        respuesta.headers.setdefault('Referrer-Policy', 'same-origin')
        respuesta.headers.setdefault(
            'Content-Security-Policy',
            "default-src 'self'; script-src 'self'; img-src 'self' data:; "
            "style-src 'self'; font-src 'self'; "
            "connect-src 'self'; frame-ancestors 'none'; form-action 'self'")
        if request.endpoint and not request.endpoint.startswith('static') and current_user.is_authenticated:
            respuesta.headers.setdefault('Cache-Control', 'no-store')
        return respuesta


def _actividad(app):
    """RM-02 / IUS-06: registra un evento 'actividad' como máximo cada N segundos por sesión."""
    @app.before_request
    def actividad():
        if request.endpoint in (None, 'static') or not current_user.is_authenticated:
            return
        ahora_s = _time.time()
        ultima = session.get('ultima_actividad', 0)
        if ahora_s - ultima >= app.config['SEGUNDOS_ENTRE_ACTIVIDAD']:
            from .services.bitacora import registrar
            registrar('actividad', current_user, detalle=request.path[:120])
            db.session.commit()
            session['ultima_actividad'] = ahora_s


def _errores(app):
    def _pagina(codigo, titulo, mensaje):
        if request.path.startswith('/api/'):
            return {'ok': False, 'error': mensaje}, codigo
        return render_template('errores/error.html', codigo=codigo, titulo=titulo, mensaje=mensaje), codigo

    @app.errorhandler(403)
    def prohibido(_e):
        return _pagina(403, 'Sin permiso', 'Esta opción es solo para el propietario.')

    @app.errorhandler(404)
    def no_encontrado(_e):
        return _pagina(404, 'No encontrado', 'La página o el registro que busca no existe.')

    @app.errorhandler(500)
    def error_interno(_e):
        db.session.rollback()
        return _pagina(500, 'Algo salió mal', 'Ocurrió un error. Intente de nuevo; si continúa, avise al propietario.')

    from flask_wtf.csrf import CSRFError

    @app.errorhandler(CSRFError)
    def csrf_vencido(_e):
        return _pagina(400, 'Formulario vencido', 'La página estuvo abierta mucho tiempo. Recárguela e intente de nuevo.')
