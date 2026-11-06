"""Productos y precios (RF-11, RF-06). Solo el propietario modifica precios (RN-04)."""
import re
from decimal import Decimal, InvalidOperation

from sqlalchemy import or_

from . import ReglaNegocioError
from .bitacora import registrar
from ..extensions import db
from ..models import CATEGORIAS, UBICACIONES, Producto


def _precio(valor):
    texto = str(valor or '').strip().replace(',', '.')
    if not texto:
        return None
    try:
        return Decimal(texto).quantize(Decimal('0.01'))
    except InvalidOperation:
        return Decimal('-1')


def validar(datos, producto_actual=None):
    errores = {}
    codigo = re.sub(r'\s+', '', (datos.get('codigo') or '').upper())
    nombre = re.sub(r'\s+', ' ', (datos.get('nombre') or '').strip())
    categoria = (datos.get('categoria') or '').strip()
    unidad = (datos.get('unidad_venta') or '').strip()
    ubicacion = (datos.get('ubicacion') or '').strip().lower()
    es_saco = str(datos.get('es_saco', '')).lower() in ('1', 'on', 'true', 'si', 'sí')
    p_min = _precio(datos.get('precio_minorista'))
    p_may = _precio(datos.get('precio_mayorista'))

    if not re.fullmatch(r'[A-Z0-9\-]{2,20}', codigo):
        errores['codigo'] = 'El código debe tener de 2 a 20 letras, números o guiones.'
    else:
        consulta = Producto.query.filter(Producto.codigo == codigo)
        if producto_actual is not None:
            consulta = consulta.filter(Producto.id_producto != producto_actual.id_producto)
        if consulta.first() is not None:
            errores['codigo'] = 'Ya existe un producto con ese código.'
    if len(nombre) < 3:
        errores['nombre'] = 'Ingrese el nombre del producto.'
    if categoria not in CATEGORIAS:
        errores['categoria'] = 'Elija una categoría.'
    if not unidad:
        errores['unidad_venta'] = 'Ingrese la unidad de venta (por ejemplo, saco 50 kg).'
    if ubicacion not in UBICACIONES:
        errores['ubicacion'] = 'Elija almacén o mostrador.'
    if p_min is None:
        errores['precio_minorista'] = 'Ingrese el precio minorista.'
    elif p_min <= 0:
        errores['precio_minorista'] = 'El precio debe ser mayor que cero.'
    if p_may is None:
        errores['precio_mayorista'] = 'Ingrese el precio mayorista.'
    elif p_may <= 0:
        errores['precio_mayorista'] = 'El precio debe ser mayor que cero.'
    elif p_min is not None and p_min > 0 and p_may > p_min:
        errores['precio_mayorista'] = 'El precio mayorista no puede ser mayor que el minorista.'

    limpios = dict(codigo=codigo, nombre=nombre, categoria=categoria, unidad_venta=unidad,
                   ubicacion=ubicacion, es_saco=es_saco, precio_minorista=p_min, precio_mayorista=p_may)
    return limpios, errores


def guardar(usuario, datos, producto=None):
    if not usuario.es_propietario:
        raise ReglaNegocioError('Solo el propietario puede registrar productos o cambiar precios.', codigo=403)
    limpios, errores = validar(datos, producto)
    if errores:
        raise ReglaNegocioError('Revise los datos marcados.', errores=errores)
    if producto is None:
        producto = Producto(**limpios, activo=True)
        db.session.add(producto)
        db.session.flush()
        registrar('producto_registrado', usuario,
                  detalle=f'{producto.codigo} {producto.nombre}: S/ {producto.precio_minorista} / S/ {producto.precio_mayorista}')
    else:
        cambios = []
        for campo, etiqueta in (('precio_minorista', 'minorista'), ('precio_mayorista', 'mayorista')):
            antes = Decimal(getattr(producto, campo))
            if antes != limpios[campo]:
                cambios.append(f'{etiqueta} {antes} → {limpios[campo]}')
        for campo, valor in limpios.items():
            setattr(producto, campo, valor)
        if cambios:
            registrar('precio_actualizado', usuario, detalle=f'{producto.codigo} {producto.nombre}: ' + '; '.join(cambios))
    db.session.commit()
    return producto


def cambiar_estado(usuario, producto, activo):
    if not usuario.es_propietario:
        raise ReglaNegocioError('Solo el propietario puede activar o desactivar productos.', codigo=403)
    producto.activo = bool(activo)
    db.session.commit()
    return producto


def buscar(texto='', categoria=None, solo_activos=True, limite=60):
    """RF-06: búsqueda por nombre o código mientras se escribe."""
    consulta = Producto.query
    if solo_activos:
        consulta = consulta.filter(Producto.activo.is_(True))
    if categoria and categoria in CATEGORIAS:
        consulta = consulta.filter(Producto.categoria == categoria)
    texto = (texto or '').strip()
    if texto:
        patron = f'%{texto}%'
        consulta = consulta.filter(or_(Producto.nombre.ilike(patron), Producto.codigo.ilike(patron)))
    return consulta.order_by(Producto.categoria, Producto.nombre).limit(limite).all()
