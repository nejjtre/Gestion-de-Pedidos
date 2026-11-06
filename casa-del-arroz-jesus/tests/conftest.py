"""Datos de prueba comunes. Cada prueba usa una base SQLite en memoria nueva."""
import os
import sys
from decimal import Decimal

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app import create_app  # noqa: E402
from app.cli import CATALOGO  # noqa: E402
from app.config import ConfigPruebas  # noqa: E402
from app.extensions import db  # noqa: E402
from app.models import Cliente, Producto, Usuario, ahora  # noqa: E402

CLAVE_PROPIETARIO = 'Propietario2027'
CLAVE_PERSONAL = 'Atencion2027'


@pytest.fixture()
def app():
    aplicacion = create_app(ConfigPruebas)
    with aplicacion.app_context():
        db.create_all()
        prop = Usuario(nombre='Jesús Propietario', usuario='propietario', rol='propietario')
        prop.fijar_clave(CLAVE_PROPIETARIO)
        pers = Usuario(nombre='Rosa Atención', usuario='atencion', rol='personal')
        pers.fijar_clave(CLAVE_PERSONAL)
        db.session.add_all([prop, pers])
        db.session.flush()
        db.session.add(Cliente(nombre='Cliente general', es_cliente_general=True, creado_por=prop.id_usuario))
        for cod, nom, cat, uni, saco, ubi, pmin, pmay in CATALOGO:
            db.session.add(Producto(codigo=cod, nombre=nom, categoria=cat, unidad_venta=uni, es_saco=saco,
                                    ubicacion=ubi, precio_minorista=Decimal(pmin), precio_mayorista=Decimal(pmay)))
        db.session.commit()
        yield aplicacion
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def cliente_http(app):
    return app.test_client()


def entrar(cliente_http, usuario='propietario', clave=CLAVE_PROPIETARIO):
    return cliente_http.post('/login', data={'usuario': usuario, 'clave': clave})


@pytest.fixture()
def propietario(cliente_http):
    entrar(cliente_http)
    return cliente_http


@pytest.fixture()
def personal(cliente_http):
    entrar(cliente_http, 'atencion', CLAVE_PERSONAL)
    return cliente_http


def producto(codigo):
    return Producto.query.filter_by(codigo=codigo).one()


def nuevo_cliente(nombre='Mariela Ponce', telefono='964215778', **extra):
    prop = Usuario.query.filter_by(usuario='propietario').one()
    c = Cliente(nombre=nombre, telefono=telefono, tipo=extra.get('tipo', 'minorista'), referencia=extra.get('referencia'),
                consentimiento_datos=True, fecha_consentimiento=ahora(), creado_por=prop.id_usuario)
    db.session.add(c)
    db.session.commit()
    return c


def crear_pedido_api(http, id_cliente, lineas, **extra):
    """lineas: [(codigo, cantidad)]"""
    items = [{'id_producto': producto(c).id_producto, 'cantidad': q} for c, q in lineas]
    return http.post('/api/pedidos', json={'cliente': id_cliente, 'items': items, **extra})
