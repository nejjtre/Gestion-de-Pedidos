"""API JSON que usan las pantallas (búsqueda en vivo, carrito, verificación y cola sin conexión)."""
import time

from flask import Blueprint, jsonify, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import text

from ..extensions import db
from ..models import Pedido
from ..services import ReglaNegocioError
from ..services import clientes as srv_clientes
from ..services import pedidos as srv_pedidos
from ..services import productos as srv_productos
from ..services.reglas import redondear

bp = Blueprint('api', __name__, url_prefix='/api')


def _error(e):
    cuerpo = {'ok': False, 'error': e.mensaje}
    if e.datos.get('faltantes'):
        cuerpo['faltantes'] = e.datos['faltantes']
    if e.datos.get('errores'):
        cuerpo['errores'] = e.datos['errores']
    return jsonify(cuerpo), e.codigo


@bp.route('/estado')
def estado():
    """Comprueba la conexión con la base de datos (útil al instalar)."""
    inicio = time.perf_counter()
    try:
        db.session.execute(text('SELECT 1'))
        ok = True
    except Exception:  # noqa: BLE001 - se informa sin detalles internos
        ok = False
    return jsonify({'ok': ok, 'base_de_datos': 'conectada' if ok else 'sin conexión',
                    'ms': round((time.perf_counter() - inicio) * 1000, 1)}), (200 if ok else 503)


@bp.route('/clientes')
@login_required
def clientes():
    """RF-02 / RNF-01."""
    resultados = srv_clientes.buscar(request.args.get('q', ''))
    return jsonify([{
        'id': c.id_cliente, 'codigo': c.codigo, 'nombre': c.nombre, 'telefono': c.telefono or '',
        'referencia': c.referencia or '', 'tipo': c.tipo,
        'ficha': url_for('clientes.ficha', id_cliente=c.id_cliente),
        'pedido': url_for('pedidos.nuevo', cliente=c.id_cliente),
    } for c in resultados])


@bp.route('/productos')
@login_required
def productos():
    """RF-06 / RNF-01."""
    return jsonify([p.a_dict() for p in srv_productos.buscar(request.args.get('q', ''), request.args.get('categoria'))])


@bp.route('/pedidos', methods=['POST'])
@login_required
def crear_pedido():
    """RF-05. El campo uuid evita duplicados si el pedido se reenvía tras perder la conexión (RNF-07)."""
    datos = request.get_json(silent=True) or {}
    try:
        pedido, creado = srv_pedidos.crear_pedido(current_user, datos.get('cliente'), datos.get('items'),
                                                  datos.get('origen'), datos.get('uuid'))
    except ReglaNegocioError as e:
        return _error(e)
    return jsonify({'ok': True, 'creado': creado, 'id': pedido.id_pedido, 'numero': pedido.numero,
                    'tipo': pedido.tipo, 'total': str(redondear(pedido.total)),
                    'creado_en': pedido.creado_en.isoformat(timespec='milliseconds'),
                    'resumen': url_for('pedidos.resumen', id_pedido=pedido.id_pedido)}), (201 if creado else 200)


@bp.route('/pedidos/<int:id_pedido>/items/<int:id_producto>', methods=['POST'])
@login_required
def marcar(id_pedido, id_producto):
    """RF-08: guarda la marca de un producto al momento."""
    pedido = db.session.get(Pedido, id_pedido)
    if pedido is None:
        return jsonify({'ok': False, 'error': 'Pedido no encontrado.'}), 404
    datos = request.get_json(silent=True) or {}
    try:
        srv_pedidos.marcar_item(current_user, pedido, id_producto, bool(datos.get('verificado')))
    except ReglaNegocioError as e:
        return _error(e)
    falta = srv_pedidos.faltantes(pedido)
    return jsonify({'ok': True, 'faltan': len(falta), 'total': len(pedido.detalles)})
