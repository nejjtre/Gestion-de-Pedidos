"""Inicio del día: resumen de pedidos y accesos rápidos."""
from datetime import datetime, time, timedelta

from flask import Blueprint, render_template
from flask_login import login_required

from ..models import ESTADOS_EN_CURSO, Cliente, Pedido, ahora

bp = Blueprint('inicio', __name__)

DIAS = ['lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado', 'domingo']


def _saludo(momento):
    if momento.hour < 12:
        return 'Buenos días'
    if momento.hour < 19:
        return 'Buenas tardes'
    return 'Buenas noches'


@bp.route('/')
@login_required
def inicio():
    momento = ahora()
    ini = datetime.combine(momento.date(), time.min)
    fin = ini + timedelta(days=1)
    en_curso = Pedido.query.filter(Pedido.estado.in_(ESTADOS_EN_CURSO)).all()
    hoy = Pedido.query.filter(Pedido.creado_en >= ini, Pedido.creado_en < fin, Pedido.estado != 'anulado').all()
    datos = {
        'en_curso': len(en_curso),
        'en_consolidacion': sum(1 for p in en_curso if p.estado == 'en_consolidacion'),
        'entregados': Pedido.query.filter(Pedido.estado == 'entregado', Pedido.entregado_en >= ini,
                                          Pedido.entregado_en < fin).count(),
        'clientes_nuevos': Cliente.query.filter(Cliente.es_cliente_general.is_(False), Cliente.creado_en >= ini,
                                                Cliente.creado_en < fin).count(),
        'mayoristas': sum(1 for p in hoy if p.tipo == 'mayorista'),
        'pedidos_hoy': len(hoy),
    }
    ultimos = Pedido.query.order_by(Pedido.creado_en.desc()).limit(6).all()
    return render_template('inicio.html', datos=datos, ultimos=ultimos, saludo=_saludo(momento),
                           dia=DIAS[momento.weekday()], momento=momento)
