"""Pedidos: registro (RF-05), repetición (RF-04), consolidación (RF-07), verificación (RF-08),
entrega (RF-09), anulación (RN-04) y marcas de tiempo del servidor (RM-01)."""
import uuid as uuidlib
from decimal import Decimal, InvalidOperation

from flask import current_app
from sqlalchemy.exc import IntegrityError

from . import ReglaNegocioError
from .bitacora import registrar
from .reglas import clasificar, redondear, total
from ..extensions import db
from ..models import Cliente, DetallePedido, Pedido, Producto, ahora

CANTIDAD_MAXIMA = Decimal('9999')


def _uuid_valido(valor):
    if not valor:
        return None
    try:
        return str(uuidlib.UUID(str(valor)))
    except ValueError:
        raise ReglaNegocioError('Identificador de pedido no válido.')


def leer_lineas(items):
    """items: [{'id_producto': 1, 'cantidad': 2}, ...] -> [(Producto, Decimal)]."""
    if not items:
        raise ReglaNegocioError('Agregue al menos un producto al pedido.')
    cantidades = {}
    for item in items:
        try:
            id_producto = int(item['id_producto'])
            cantidad = Decimal(str(item['cantidad'])).quantize(Decimal('0.01'))
        except (KeyError, TypeError, ValueError, InvalidOperation):
            raise ReglaNegocioError('Hay una cantidad que no es válida.')
        if cantidad <= 0:
            raise ReglaNegocioError('La cantidad debe ser mayor que cero.')
        cantidades[id_producto] = cantidades.get(id_producto, Decimal('0')) + cantidad
        if cantidades[id_producto] > CANTIDAD_MAXIMA:
            raise ReglaNegocioError('La cantidad es demasiado alta.')
    productos = {p.id_producto: p for p in Producto.query.filter(Producto.id_producto.in_(cantidades)).all()}
    no_disponibles = [i for i in cantidades if i not in productos or not productos[i].activo]
    if no_disponibles:
        raise ReglaNegocioError(f'{len(no_disponibles)} producto(s) ya no están disponibles. Actualice el pedido.')
    return [(productos[i], c) for i, c in cantidades.items()]


def crear_pedido(usuario, id_cliente, items, id_origen=None, uuid_cliente=None):
    """Registra el pedido. Devuelve (pedido, creado). Si el uuid ya existe, devuelve el pedido existente (RNF-07)."""
    uuid_cliente = _uuid_valido(uuid_cliente)
    if uuid_cliente:
        existente = Pedido.query.filter_by(uuid_cliente=uuid_cliente).first()
        if existente is not None:
            return existente, False

    # RN-02: todo pedido pertenece a un cliente o al "Cliente general"
    cliente = None
    if id_cliente not in (None, ''):
        try:
            cliente = db.session.get(Cliente, int(id_cliente))
        except (TypeError, ValueError):
            cliente = None
    if cliente is None or cliente.eliminado_en is not None:
        raise ReglaNegocioError('Seleccione un cliente.')

    lineas = leer_lineas(items)
    tipo, motivo = clasificar(lineas, current_app.config['UMBRAL_MAYORISTA_PRODUCTOS'])  # RN-03

    origen = None
    if id_origen not in (None, ''):
        try:
            origen = db.session.get(Pedido, int(id_origen))
        except (TypeError, ValueError):
            origen = None
        if origen is not None and origen.id_cliente != cliente.id_cliente:
            origen = None

    momento = ahora()
    pedido = Pedido(numero='T' + uuidlib.uuid4().hex[:11], uuid_cliente=uuid_cliente, cliente=cliente,
                    id_usuario=usuario.id_usuario, origen=origen, tipo=tipo, estado='registrado', creado_en=momento)
    for producto, cantidad in lineas:
        pedido.detalles.append(DetallePedido(producto=producto, cantidad=cantidad,
                                             precio_unitario=producto.precio_para(tipo)))
    db.session.add(pedido)
    try:
        db.session.flush()
        pedido.numero = f'P-{momento.year}-{pedido.id_pedido:05d}'
        registrar('pedido_registrado', usuario, cliente=cliente, pedido=pedido, momento=momento,
                  detalle=f'{len(lineas)} producto(s) · {tipo} ({motivo}) · total S/ {total(lineas, tipo)}')
        if origen is not None:
            registrar('pedido_repetido', usuario, cliente=cliente, pedido=pedido, momento=momento,
                      detalle=f'repetido desde {origen.numero}')
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        if uuid_cliente:
            existente = Pedido.query.filter_by(uuid_cliente=uuid_cliente).first()
            if existente is not None:
                return existente, False
        raise
    return pedido, True


def datos_para_repetir(pedido_origen):
    """RF-04: productos y cantidades del pedido anterior; omite los que ya no están disponibles."""
    items, omitidos = [], []
    for d in pedido_origen.detalles:
        if d.producto.activo:
            items.append({'id_producto': d.id_producto, 'cantidad': float(d.cantidad)})
        else:
            omitidos.append(d.producto.nombre)
    return items, omitidos


def _exigir_no_anulado(pedido):
    if pedido.estado == 'anulado':
        raise ReglaNegocioError('Pedido anulado.', codigo=409)


def iniciar_consolidacion(usuario, pedido):
    """RF-07 / RM-01: registra la hora de inicio de la consolidación."""
    _exigir_no_anulado(pedido)
    if pedido.estado == 'registrado':
        pedido.estado = 'en_consolidacion'
        pedido.inicio_consolidacion_en = ahora()
        registrar('consolidacion_iniciada', usuario, cliente=pedido.cliente, pedido=pedido,
                  momento=pedido.inicio_consolidacion_en, detalle=resumen_ubicaciones_texto(pedido))
        db.session.commit()
    return pedido


def agrupar_por_ubicacion(pedido):
    """RF-07: productos agrupados por almacén y mostrador."""
    grupos = {'Almacén': [], 'Mostrador': []}
    for d in sorted(pedido.detalles, key=lambda x: x.producto.nombre):
        grupos[d.producto.ubicacion_texto].append(d)
    return grupos


def resumen_ubicaciones_texto(pedido):
    g = agrupar_por_ubicacion(pedido)
    return f'Almacén {len(g["Almacén"])} · Mostrador {len(g["Mostrador"])}'


def marcar_item(usuario, pedido, id_producto, verificado):
    """RF-08: marca o desmarca un producto como verificado."""
    _exigir_no_anulado(pedido)
    if pedido.estado == 'registrado':
        iniciar_consolidacion(usuario, pedido)
    if pedido.estado != 'en_consolidacion':
        raise ReglaNegocioError('Este pedido ya fue verificado.', codigo=409)
    detalle = next((d for d in pedido.detalles if d.id_producto == int(id_producto)), None)
    if detalle is None:
        raise ReglaNegocioError('El producto no pertenece al pedido.', codigo=404)
    detalle.verificado = bool(verificado)
    db.session.commit()
    return detalle


def fijar_marcas(usuario, pedido, ids_verificados):
    """RF-08: guarda de una vez las marcas enviadas desde el formulario de verificación."""
    _exigir_no_anulado(pedido)
    if pedido.estado == 'registrado':
        iniciar_consolidacion(usuario, pedido)
    if pedido.estado != 'en_consolidacion':
        return pedido
    marcados = {int(i) for i in ids_verificados if str(i).isdigit()}
    for d in pedido.detalles:
        d.verificado = d.id_producto in marcados
    db.session.commit()
    return pedido


def faltantes(pedido):
    return [d for d in pedido.detalles if not d.verificado]


def _verificar(usuario, pedido, confirmar_faltantes):
    falta = faltantes(pedido)
    if falta and not confirmar_faltantes:
        raise ReglaNegocioError(f'Faltan {len(falta)} producto(s).', codigo=409,
                                faltantes=[d.producto.nombre for d in falta])
    pedido.estado = 'verificado'
    pedido.verificado_en = ahora()
    pedido.con_faltantes = bool(falta)
    hechos = len(pedido.detalles) - len(falta)
    registrar('pedido_verificado', usuario, cliente=pedido.cliente, pedido=pedido, momento=pedido.verificado_en,
              detalle=f'{hechos} de {len(pedido.detalles)} verificados' + (' · con faltantes confirmados' if falta else ''))


def verificar(usuario, pedido, confirmar_faltantes=False):
    """RF-08: cierra la verificación. Con faltantes exige confirmación."""
    _exigir_no_anulado(pedido)
    if pedido.estado == 'registrado':
        raise ReglaNegocioError('Inicie la consolidación antes de verificar.', codigo=409)
    if pedido.estado == 'en_consolidacion':
        _verificar(usuario, pedido, confirmar_faltantes)
        db.session.commit()
    return pedido


def entregar(usuario, pedido, confirmar_faltantes=False):
    """RF-09 / RM-01: registra la entrega y cambia el estado a "Entregado"."""
    _exigir_no_anulado(pedido)
    if pedido.estado == 'entregado':
        return pedido
    if pedido.estado == 'registrado':
        raise ReglaNegocioError('Inicie la consolidación antes de entregar.', codigo=409)
    if pedido.estado == 'en_consolidacion':
        _verificar(usuario, pedido, confirmar_faltantes)
    pedido.estado = 'entregado'
    pedido.entregado_en = ahora()
    registrar('pedido_entregado', usuario, cliente=pedido.cliente, pedido=pedido, momento=pedido.entregado_en,
              detalle='Con faltantes' if pedido.con_faltantes else 'Sin faltantes')
    db.session.commit()
    return pedido


def anular(usuario, pedido):
    """RN-04: solo el propietario puede anular pedidos."""
    if not usuario.es_propietario:
        raise ReglaNegocioError('Solo el propietario puede anular pedidos.', codigo=403)
    if pedido.estado == 'entregado':
        raise ReglaNegocioError('No se puede anular un pedido entregado.', codigo=409)
    if pedido.estado != 'anulado':
        pedido.estado = 'anulado'
        pedido.anulado_en = ahora()
        registrar('pedido_anulado', usuario, cliente=pedido.cliente, pedido=pedido, momento=pedido.anulado_en)
        db.session.commit()
    return pedido


def total_pedido(pedido):
    return redondear(pedido.total)
