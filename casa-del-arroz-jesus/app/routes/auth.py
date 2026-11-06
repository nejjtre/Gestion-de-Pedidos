"""Inicio y cierre de sesión (RF-14, HU-10) y control por rol (RN-04, RNF-06)."""
from functools import wraps
from urllib.parse import urlparse

from flask import Blueprint, abort, flash, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required, login_user, logout_user

from ..services import usuarios as srv

bp = Blueprint('auth', __name__)


def solo_propietario(vista):
    @wraps(vista)
    @login_required
    def envuelta(*args, **kwargs):
        if not current_user.es_propietario:
            abort(403)
        return vista(*args, **kwargs)
    return envuelta


def _destino_seguro(destino):
    if not destino:
        return None
    partes = urlparse(destino)
    return destino if not partes.netloc and not partes.scheme and destino.startswith('/') else None


@bp.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('inicio.inicio'))
    error, nombre_usuario = None, ''
    if request.method == 'POST':
        nombre_usuario = request.form.get('usuario', '')
        usuario, error = srv.autenticar(nombre_usuario, request.form.get('clave', ''))
        if usuario is not None:
            session.clear()
            login_user(usuario)
            session.permanent = True
            return redirect(_destino_seguro(request.args.get('next')) or url_for('inicio.inicio'))
    return render_template('login.html', error=error, nombre_usuario=nombre_usuario), (401 if error else 200)


@bp.route('/logout', methods=['POST'])
@login_required
def logout():
    srv.cerrar_sesion(current_user)
    logout_user()
    session.clear()
    flash('Sesión cerrada.', 'info')
    return redirect(url_for('auth.login'))
