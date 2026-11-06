"""Reporte de ventas por día y por cliente, exportable a Excel (RF-12)."""
from flask import Blueprint, Response, flash, redirect, render_template, request, url_for
from flask_login import current_user

from .auth import solo_propietario
from .bitacora import leer_fecha
from ..models import ahora
from ..services import ReglaNegocioError
from ..services import exportacion

bp = Blueprint('reportes', __name__, url_prefix='/reportes')


@bp.route('/ventas')
@solo_propietario
def ventas():
    dia = leer_fecha(request.args.get('dia'), ahora().date())
    filas, total, n = exportacion.ventas_por_cliente(dia)
    return render_template('reportes/ventas.html', dia=dia, filas=filas, total=total, n=n)


@bp.route('/ventas.xlsx')
@solo_propietario
def ventas_xlsx():
    dia = leer_fecha(request.args.get('dia'), ahora().date())
    try:
        contenido, nombre = exportacion.ventas_xlsx(current_user, dia)
    except ReglaNegocioError as e:
        flash(e.mensaje, 'error')
        return redirect(url_for('reportes.ventas', dia=dia.isoformat()))
    return Response(contenido, mimetype=exportacion.XLSX_MIME,
                    headers={'Content-Disposition': f'attachment; filename="{nombre}"'})
