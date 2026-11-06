"""Usuarios y capacitación del personal (RF-14, RNF-03, IUS). Gestión: solo propietario."""
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from .auth import solo_propietario
from .bitacora import leer_fecha
from ..extensions import db
from ..models import Capacitacion, Usuario, ahora
from ..services import ReglaNegocioError
from ..services import usuarios as srv

bp = Blueprint('usuarios', __name__, url_prefix='/usuarios')


def _pantalla(errores=None, datos=None, errores_cap=None, datos_cap=None, codigo=200):
    usuarios = Usuario.query.order_by(Usuario.rol.desc(), Usuario.nombre).all()
    capacitaciones = Capacitacion.query.order_by(Capacitacion.fecha.desc()).limit(50).all()
    return render_template('usuarios/index.html', usuarios=usuarios, capacitaciones=capacitaciones,
                           errores=errores or {}, datos=datos or {'rol': 'personal'},
                           errores_cap=errores_cap or {}, datos_cap=datos_cap or {'fecha': ahora().date().isoformat()},
                           ahora=ahora()), codigo


@bp.route('/')
@solo_propietario
def index():
    return _pantalla()


@bp.route('/nuevo', methods=['POST'])
@solo_propietario
def nuevo():
    datos = request.form.to_dict()
    try:
        usuario = srv.crear_usuario(current_user, datos.get('nombre'), datos.get('usuario'), datos.get('clave'),
                                    datos.get('rol'))
    except ReglaNegocioError as e:
        datos.pop('clave', None)
        return _pantalla(errores=e.datos.get('errores'), datos=datos, codigo=422)
    flash(f'Usuario creado: {usuario.usuario}. Entréguele la contraseña en persona.', 'ok')
    return redirect(url_for('usuarios.index'))


@bp.route('/<int:id_usuario>/clave', methods=['POST'])
@solo_propietario
def clave(id_usuario):
    usuario = db.session.get(Usuario, id_usuario) or abort(404)
    try:
        srv.restablecer_clave(current_user, usuario, request.form.get('clave', ''))
        flash(f'Contraseña de {usuario.usuario} cambiada y cuenta desbloqueada.', 'ok')
    except ReglaNegocioError as e:
        flash(e.mensaje, 'error')
    return redirect(url_for('usuarios.index'))


@bp.route('/<int:id_usuario>/estado', methods=['POST'])
@solo_propietario
def estado(id_usuario):
    usuario = db.session.get(Usuario, id_usuario) or abort(404)
    try:
        srv.cambiar_activo(current_user, usuario, request.form.get('activo') == '1')
        flash(f'{usuario.usuario}: {"activo" if usuario.activo else "desactivado"}.', 'ok')
    except ReglaNegocioError as e:
        flash(e.mensaje, 'error')
    return redirect(url_for('usuarios.index'))


@bp.route('/capacitacion', methods=['POST'])
@solo_propietario
def capacitacion():
    datos = request.form.to_dict()
    try:
        srv.registrar_capacitacion(current_user, datos.get('id_usuario', ''), leer_fecha(datos.get('fecha')),
                                   datos.get('duracion_min'), datos.get('tema'), datos.get('acta_ref'))
    except ReglaNegocioError as e:
        return _pantalla(errores_cap=e.datos.get('errores'), datos_cap=datos, codigo=422)
    flash('Capacitación registrada.', 'ok')
    return redirect(url_for('usuarios.index'))


@bp.route('/mi-clave', methods=['GET', 'POST'])
@login_required
def mi_clave():
    error = None
    if request.method == 'POST':
        if not current_user.verificar_clave(request.form.get('actual', '')):
            error = 'La contraseña actual no es correcta.'
        elif request.form.get('nueva') != request.form.get('repetir'):
            error = 'Las contraseñas nuevas no coinciden.'
        else:
            try:
                srv.restablecer_clave(current_user, current_user, request.form.get('nueva', ''))
            except ReglaNegocioError as e:
                error = e.mensaje
            else:
                flash('Contraseña actualizada.', 'ok')
                return redirect(url_for('inicio.inicio'))
    return render_template('usuarios/mi_clave.html', error=error), (422 if error else 200)
