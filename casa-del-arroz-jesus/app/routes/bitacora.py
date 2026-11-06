"""Bitácora, indicadores y exportación (HU-11, RM-02, RM-03). Solo el propietario."""
from datetime import datetime, time, timedelta

from flask import Blueprint, Response, flash, redirect, render_template, request, url_for
from flask_login import current_user

from .auth import solo_propietario
from ..models import TIPOS_EVENTO, EventoBitacora, ahora
from ..services import ReglaNegocioError
from ..services import exportacion, indicadores

bp = Blueprint('bitacora', __name__, url_prefix='/bitacora')

GRUPOS = {
    'Pedido': ('pedido_registrado', 'pedido_repetido', 'pedido_anulado'),
    'Despacho': ('consolidacion_iniciada', 'pedido_verificado', 'pedido_entregado'),
    'Cliente': ('cliente_registrado', 'cliente_actualizado', 'cliente_eliminado', 'historial_abierto'),
    'Precio': ('producto_registrado', 'precio_actualizado'),
    'Sesión': ('inicio_sesion', 'cierre_sesion', 'acceso_fallido', 'actividad'),
    'Otros': ('usuario_creado', 'capacitacion_registrada', 'exportacion'),
}
GRUPO_DE = {t: g for g, ts in GRUPOS.items() for t in ts}


def leer_fecha(texto, defecto=None):
    try:
        return datetime.strptime(texto, '%Y-%m-%d').date()
    except (TypeError, ValueError):
        return defecto


@bp.route('/')
@solo_propietario
def index():
    hoy = ahora().date()
    desde = leer_fecha(request.args.get('desde'), hoy)
    hasta = leer_fecha(request.args.get('hasta'), hoy)
    if hasta < desde:
        desde, hasta = hasta, desde
    grupo = request.args.get('grupo', 'Todos')
    consulta = EventoBitacora.query.filter(EventoBitacora.ocurrido_en >= datetime.combine(desde, time.min),
                                           EventoBitacora.ocurrido_en < datetime.combine(hasta, time.min) + timedelta(days=1))
    if grupo in GRUPOS:
        consulta = consulta.filter(EventoBitacora.tipo_evento.in_(GRUPOS[grupo]))
    else:
        grupo = 'Todos'
    total = consulta.count()
    eventos = consulta.order_by(EventoBitacora.ocurrido_en.desc(), EventoBitacora.id_evento.desc()).limit(300).all()
    dia_ind = leer_fecha(request.args.get('dia'), hasta)
    return render_template('bitacora/index.html', eventos=eventos, total=total, desde=desde, hasta=hasta,
                           grupo=grupo, grupos=['Todos'] + list(GRUPOS), grupo_de=GRUPO_DE,
                           ind=indicadores.calcular(dia_ind), tipos=TIPOS_EVENTO)


@bp.route('/exportar', methods=['POST'])
@solo_propietario
def exportar():
    desde = leer_fecha(request.form.get('desde'))
    hasta = leer_fecha(request.form.get('hasta'))
    try:
        contenido, nombre, mime, _n = exportacion.exportar(
            current_user, request.form.get('conjunto', 'bitacora'), desde, hasta,
            request.form.get('formato', 'csv'), request.form.get('tipo_evento') or None)
    except ReglaNegocioError as e:
        flash(e.mensaje, 'error')
        return redirect(url_for('bitacora.index', desde=request.form.get('desde'), hasta=request.form.get('hasta')))
    return Response(contenido, mimetype=mime, headers={'Content-Disposition': f'attachment; filename="{nombre}"'})
