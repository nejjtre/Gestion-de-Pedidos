"""Pedidos: registrar (HU-05), repetir (HU-04), consolidar (HU-06), verificar y entregar (HU-07),
pedidos en curso (HU-08) y anular (RN-04)."""
import uuid

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from .auth import solo_propietario
from ..extensions import db
from ..models import CATEGORIAS, ESTADOS_EN_CURSO, ETIQUETA_ESTADO, Cliente, Pedido, ahora
from ..services import ReglaNegocioError
from ..services import clientes as srv_clientes
from ..services import pedidos as srv
from ..services import productos as srv_productos

bp = Blueprint('pedidos', __name__, url_prefix='/pedidos')


def _pedido_o_404(id_pedido):
    pedido = db.session.get(Pedido, id_pedido)
    if pedido is None:
        abort(404)
    return pedido


@bp.route('/nuevo')
@login_required
def nuevo():
    cliente = None
    if request.args.get('general'):
        cliente = srv_clientes.cliente_general()
    elif request.args.get('cliente', '').isdigit():
        cliente = db.session.get(Cliente, int(request.args['cliente']))
    if cliente is None or cliente.eliminado_en:
        flash('Seleccione un cliente.', 'error')  # RN-02
        return redirect(url_for('clientes.buscar'))

    items, omitidos, origen = [], [], None
    if request.args.get('repetir', '').isdigit():
        origen = db.session.get(Pedido, int(request.args['repetir']))
        if origen is not None and origen.id_cliente == cliente.id_cliente:
            items, omitidos = srv.datos_para_repetir(origen)  # RF-04
        else:
            origen = None
    productos = [p.a_dict() for p in srv_productos.buscar(limite=1000)]
    return render_template('pedidos/nuevo.html', cliente=cliente, origen=origen, omitidos=omitidos,
                           datos_js={'productos': productos, 'items': items, 'cliente': cliente.id_cliente,
                                     'origen': origen.id_pedido if origen else None,
                                     'uuid': str(uuid.uuid4()),
                                     'umbral': current_app.config['UMBRAL_MAYORISTA_PRODUCTOS']},
                           categorias=CATEGORIAS)


@bp.route('/en-curso')
@login_required
def en_curso():
    filtro = request.args.get('estado', 'todos')
    hoy = ahora().replace(hour=0, minute=0, second=0, microsecond=0)
    pedidos = (Pedido.query.filter((Pedido.estado.in_(ESTADOS_EN_CURSO)) |
                                   ((Pedido.estado == 'entregado') & (Pedido.entregado_en >= hoy)))
               .order_by(Pedido.creado_en.desc()).all())
    conteo = {e: sum(1 for p in pedidos if p.estado == e) for e in ('registrado', 'en_consolidacion', 'verificado', 'entregado')}
    if filtro in conteo:
        pedidos = [p for p in pedidos if p.estado == filtro]
    else:
        filtro = 'todos'
    return render_template('pedidos/en_curso.html', pedidos=pedidos, conteo=conteo, filtro=filtro,
                           total=sum(conteo.values()), etiquetas=ETIQUETA_ESTADO)


@bp.route('/<int:id_pedido>')
@login_required
def resumen(id_pedido):
    """RF-07: resumen de consolidación agrupado por ubicación."""
    pedido = _pedido_o_404(id_pedido)
    return render_template('pedidos/consolidacion.html', pedido=pedido, grupos=srv.agrupar_por_ubicacion(pedido))


@bp.route('/<int:id_pedido>/consolidar', methods=['POST'])
@login_required
def consolidar(id_pedido):
    pedido = _pedido_o_404(id_pedido)
    try:
        srv.iniciar_consolidacion(current_user, pedido)
    except ReglaNegocioError as e:
        flash(e.mensaje, 'error')
        return redirect(url_for('pedidos.resumen', id_pedido=id_pedido))
    return redirect(url_for('pedidos.resumen', id_pedido=id_pedido))


@bp.route('/<int:id_pedido>/verificar', methods=['GET', 'POST'])
@login_required
def verificar(id_pedido):
    """RF-08 y RF-09: marcar productos, señalar faltantes y registrar la entrega."""
    pedido = _pedido_o_404(id_pedido)
    if pedido.estado == 'anulado':
        flash('Pedido anulado.', 'error')
        return redirect(url_for('pedidos.resumen', id_pedido=id_pedido))
    pedir_confirmacion, faltan = False, []
    if request.method == 'POST':
        accion = request.form.get('accion', 'entregar')
        confirmar = request.form.get('confirmar') == '1'
        try:
            srv.fijar_marcas(current_user, pedido, request.form.getlist('verificado'))
            if accion == 'verificar':
                srv.verificar(current_user, pedido, confirmar)
                flash(f'{pedido.numero} verificado. Puede entregarlo cuando llegue el cliente.', 'ok')
            else:
                srv.entregar(current_user, pedido, confirmar)
                flash(f'{pedido.numero} entregado a las {pedido.entregado_en:%H:%M}.', 'ok')
            return redirect(url_for('pedidos.en_curso'))
        except ReglaNegocioError as e:
            if e.codigo == 409 and e.datos.get('faltantes'):
                pedir_confirmacion, faltan = True, e.datos['faltantes']
            else:
                flash(e.mensaje, 'error')
    elif pedido.estado == 'registrado':
        flash('Primero inicie la consolidación del pedido.', 'info')
        return redirect(url_for('pedidos.resumen', id_pedido=id_pedido))
    return render_template('pedidos/verificar.html', pedido=pedido, grupos=srv.agrupar_por_ubicacion(pedido),
                           pedir_confirmacion=pedir_confirmacion, faltan=faltan,
                           accion=request.form.get('accion', 'entregar')), (409 if pedir_confirmacion else 200)


@bp.route('/<int:id_pedido>/anular', methods=['POST'])
@solo_propietario
def anular(id_pedido):
    pedido = _pedido_o_404(id_pedido)
    try:
        srv.anular(current_user, pedido)
        flash(f'{pedido.numero} anulado.', 'ok')
    except ReglaNegocioError as e:
        flash(e.mensaje, 'error')
    return redirect(url_for('pedidos.resumen', id_pedido=id_pedido))
