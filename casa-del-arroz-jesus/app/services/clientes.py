"""Clientes: registro (RF-01), búsqueda (RF-02), único registro (RN-01) y borrado de datos (Ley 29733)."""
import re

from sqlalchemy import or_

from . import ReglaNegocioError
from .bitacora import registrar
from ..extensions import db
from ..models import TIPOS, Cliente, ahora

MIN_CARACTERES_BUSQUEDA = 3


def _limpiar(texto):
    return re.sub(r'\s+', ' ', (texto or '').strip())


def _solo_digitos(texto):
    return re.sub(r'\D', '', texto or '')


def validar_datos(datos, cliente_actual=None):
    """Valida y normaliza los datos del formulario. Devuelve (limpios, errores, duplicado)."""
    errores = {}
    nombre = _limpiar(datos.get('nombre'))
    telefono = _solo_digitos(datos.get('telefono'))
    documento = _solo_digitos(datos.get('documento')) or None
    referencia = _limpiar(datos.get('referencia')) or None
    tipo = (datos.get('tipo') or 'minorista').strip().lower()
    consentimiento = str(datos.get('consentimiento', '')).lower() in ('1', 'on', 'true', 'si', 'sí')

    if len(nombre) < 3:
        errores['nombre'] = 'Ingrese el nombre y apellido del cliente.'
    elif len(nombre) > 100:
        errores['nombre'] = 'El nombre no debe pasar de 100 caracteres.'
    if not telefono:
        errores['telefono'] = 'Ingrese el teléfono o celular.'
    elif not 6 <= len(telefono) <= 15:
        errores['telefono'] = 'El teléfono debe tener entre 6 y 15 dígitos.'
    if documento and len(documento) not in (8, 11):
        errores['documento'] = 'El DNI tiene 8 dígitos y el RUC 11.'
    if referencia and len(referencia) > 120:
        errores['referencia'] = 'La referencia no debe pasar de 120 caracteres.'
    if tipo not in TIPOS:
        errores['tipo'] = 'Elija minorista o mayorista.'
    if cliente_actual is None and not consentimiento:
        errores['consentimiento'] = 'Falta la autorización del cliente. Sin ella no se puede guardar el registro.'

    # RN-01: un solo registro por teléfono o documento
    duplicado = None
    condiciones = []
    if telefono and 'telefono' not in errores:
        condiciones.append(Cliente.telefono == telefono)
    if documento and 'documento' not in errores:
        condiciones.append(Cliente.documento == documento)
    if condiciones:
        consulta = Cliente.query.filter(or_(*condiciones))
        if cliente_actual is not None:
            consulta = consulta.filter(Cliente.id_cliente != cliente_actual.id_cliente)
        duplicado = consulta.first()
        if duplicado is not None:
            campo = 'telefono' if duplicado.telefono == telefono else 'documento'
            errores[campo] = f'Ya existe un cliente con ese {"teléfono" if campo == "telefono" else "documento"}: {duplicado.nombre}.'

    limpios = dict(nombre=nombre, telefono=telefono or None, documento=documento,
                   referencia=referencia, tipo=tipo, consentimiento=consentimiento)
    return limpios, errores, duplicado


def registrar_cliente(usuario, datos):
    limpios, errores, duplicado = validar_datos(datos)
    if errores:
        raise ReglaNegocioError('Revise los datos marcados.', errores=errores, duplicado=duplicado)
    momento = ahora()
    cliente = Cliente(nombre=limpios['nombre'], telefono=limpios['telefono'], documento=limpios['documento'],
                      referencia=limpios['referencia'], tipo=limpios['tipo'], consentimiento_datos=True,
                      fecha_consentimiento=momento, creado_en=momento, creado_por=usuario.id_usuario)
    db.session.add(cliente)
    db.session.flush()
    registrar('cliente_registrado', usuario, cliente=cliente, detalle=f'{cliente.codigo} · {cliente.tipo} · con consentimiento')
    db.session.commit()
    return cliente


def actualizar_cliente(usuario, cliente, datos):
    if cliente.es_cliente_general or cliente.eliminado_en:
        raise ReglaNegocioError('Este registro no se puede editar.')
    limpios, errores, duplicado = validar_datos(datos, cliente_actual=cliente)
    if errores:
        raise ReglaNegocioError('Revise los datos marcados.', errores=errores, duplicado=duplicado)
    for campo in ('nombre', 'telefono', 'documento', 'referencia', 'tipo'):
        setattr(cliente, campo, limpios[campo])
    registrar('cliente_actualizado', usuario, cliente=cliente, detalle=cliente.codigo)
    db.session.commit()
    return cliente


def eliminar_datos_cliente(usuario, cliente):
    """Borra los datos personales a pedido del titular (Ley 29733). Solo el propietario (RNF-06).

    El registro se conserva anonimizado para no romper el historial de pedidos ni los indicadores.
    """
    if not usuario.es_propietario:
        raise ReglaNegocioError('Solo el propietario puede eliminar clientes.', codigo=403)
    if cliente.es_cliente_general:
        raise ReglaNegocioError('El "Cliente general" no se puede eliminar.')
    if cliente.eliminado_en:
        return cliente
    cliente.nombre = 'Cliente eliminado'
    cliente.telefono = None
    cliente.documento = None
    cliente.referencia = None
    cliente.consentimiento_datos = False
    cliente.eliminado_en = ahora()
    registrar('cliente_eliminado', usuario, cliente=cliente, detalle=f'{cliente.codigo} · datos personales borrados')
    db.session.commit()
    return cliente


def buscar(texto, limite=20):
    """RF-02: coincidencias por nombre, referencia o teléfono desde el tercer carácter."""
    texto = _limpiar(texto)
    if len(texto) < MIN_CARACTERES_BUSQUEDA:
        return []
    patron = f'%{texto}%'
    condiciones = [Cliente.nombre.ilike(patron), Cliente.referencia.ilike(patron)]
    digitos = _solo_digitos(texto)
    if len(digitos) >= MIN_CARACTERES_BUSQUEDA:
        condiciones.append(Cliente.telefono.like(f'%{digitos}%'))
        condiciones.append(Cliente.documento.like(f'%{digitos}%'))
    return (Cliente.query
            .filter(Cliente.es_cliente_general.is_(False), Cliente.eliminado_en.is_(None), or_(*condiciones))
            .order_by(Cliente.nombre).limit(limite).all())


def cliente_general():
    return Cliente.query.filter_by(es_cliente_general=True).first()
