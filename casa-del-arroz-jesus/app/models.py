"""Modelos de datos: reflejan database/01_esquema.sql (versión 1.1, 3FN)."""
from datetime import datetime
from decimal import Decimal

import bcrypt
from flask import current_app, has_app_context
from flask_login import UserMixin
from sqlalchemy import BigInteger, CheckConstraint, DateTime, Integer
from sqlalchemy.dialects import mysql

from .extensions import db

# DATETIME(3) en MySQL/MariaDB (milisegundos para RM-01); DateTime normal en SQLite
DT3 = DateTime().with_variant(mysql.DATETIME(fsp=3), 'mysql', 'mariadb')
ID_EVENTO = BigInteger().with_variant(Integer, 'sqlite')

ROLES = ('propietario', 'personal')
TIPOS = ('minorista', 'mayorista')
UBICACIONES = ('almacen', 'mostrador')
ESTADOS = ('registrado', 'en_consolidacion', 'verificado', 'entregado', 'anulado')
ESTADOS_EN_CURSO = ('registrado', 'en_consolidacion', 'verificado')
ETIQUETA_ESTADO = {
    'registrado': 'Registrado',
    'en_consolidacion': 'En consolidación',
    'verificado': 'Verificado',
    'entregado': 'Entregado',
    'anulado': 'Anulado',
}
TIPOS_EVENTO = (
    'inicio_sesion', 'cierre_sesion', 'acceso_fallido', 'actividad',
    'cliente_registrado', 'cliente_actualizado', 'cliente_eliminado', 'historial_abierto',
    'pedido_registrado', 'pedido_repetido', 'consolidacion_iniciada', 'pedido_verificado',
    'pedido_entregado', 'pedido_anulado', 'producto_registrado', 'precio_actualizado',
    'usuario_creado', 'capacitacion_registrada', 'exportacion',
)
CATEGORIAS = ('Arroz', 'Azúcar', 'Aceites', 'Abarrotes', 'Lácteos')


def ahora():
    """Hora del servidor (RM-01). El servidor debe estar en la zona horaria America/Lima."""
    return datetime.now()


class Usuario(UserMixin, db.Model):
    __tablename__ = 'usuario'
    id_usuario = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(80), nullable=False)
    usuario = db.Column(db.String(30), nullable=False, unique=True)
    password_hash = db.Column(db.String(255), nullable=False)
    rol = db.Column(db.Enum(*ROLES, name='rol'), nullable=False, default='personal')
    activo = db.Column(db.Boolean, nullable=False, default=True)
    intentos_fallidos = db.Column(db.SmallInteger, nullable=False, default=0)
    bloqueado_hasta = db.Column(db.DateTime, nullable=True)
    creado_en = db.Column(db.DateTime, nullable=False, default=ahora)

    def get_id(self):
        return str(self.id_usuario)

    @property
    def is_active(self):
        return bool(self.activo)

    @property
    def es_propietario(self):
        return self.rol == 'propietario'

    @property
    def iniciales(self):
        partes = [p for p in self.nombre.split() if p]
        return ''.join(p[0] for p in partes[:2]).upper() or 'US'

    # RNF-06: la contraseña se guarda solo como hash bcrypt
    def fijar_clave(self, clave):
        self.password_hash = bcrypt.hashpw(clave.encode('utf-8'), bcrypt.gensalt(rounds=current_app.config.get('BCRYPT_ROUNDS', 12) if has_app_context() else 12)).decode('ascii')

    def verificar_clave(self, clave):
        try:
            return bcrypt.checkpw(clave.encode('utf-8'), self.password_hash.encode('ascii'))
        except ValueError:
            return False


class Cliente(db.Model):
    __tablename__ = 'cliente'
    id_cliente = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(100), nullable=False, index=True)
    documento = db.Column(db.String(12), nullable=True, unique=True)
    referencia = db.Column(db.String(120), nullable=True, index=True)
    telefono = db.Column(db.String(15), nullable=True, unique=True)
    tipo = db.Column(db.Enum(*TIPOS, name='tipo_cliente'), nullable=False, default='minorista')
    es_cliente_general = db.Column(db.Boolean, nullable=False, default=False)
    consentimiento_datos = db.Column(db.Boolean, nullable=False, default=False)
    fecha_consentimiento = db.Column(db.DateTime, nullable=True)
    creado_en = db.Column(db.DateTime, nullable=False, default=ahora)
    creado_por = db.Column(db.Integer, db.ForeignKey('usuario.id_usuario'), nullable=False)
    eliminado_en = db.Column(db.DateTime, nullable=True)

    __table_args__ = (
        CheckConstraint('es_cliente_general OR eliminado_en IS NOT NULL OR documento IS NOT NULL '
                        'OR telefono IS NOT NULL OR referencia IS NOT NULL', name='ck_cliente_contacto'),
        CheckConstraint('es_cliente_general OR eliminado_en IS NOT NULL OR consentimiento_datos',
                        name='ck_cliente_consentimiento'),
    )

    pedidos = db.relationship('Pedido', back_populates='cliente', lazy='dynamic')

    @property
    def codigo(self):
        """Código anónimo usado en exportaciones (sin datos personales)."""
        return f'C-{self.id_cliente:04d}'

    @property
    def iniciales(self):
        partes = [p for p in self.nombre.split() if p]
        return ''.join(p[0] for p in partes[:2]).upper() or 'CL'


class Producto(db.Model):
    __tablename__ = 'producto'
    id_producto = db.Column(db.Integer, primary_key=True)
    codigo = db.Column(db.String(20), nullable=False, unique=True)
    nombre = db.Column(db.String(100), nullable=False, index=True)
    categoria = db.Column(db.String(30), nullable=False, default='Abarrotes')
    unidad_venta = db.Column(db.String(20), nullable=False)
    es_saco = db.Column(db.Boolean, nullable=False, default=False)
    ubicacion = db.Column(db.Enum(*UBICACIONES, name='ubicacion'), nullable=False)
    precio_minorista = db.Column(db.Numeric(10, 2), nullable=False)
    precio_mayorista = db.Column(db.Numeric(10, 2), nullable=False)
    activo = db.Column(db.Boolean, nullable=False, default=True)

    __table_args__ = (
        CheckConstraint('precio_minorista > 0 AND precio_mayorista > 0 AND precio_mayorista <= precio_minorista',
                        name='ck_precios'),
    )

    def precio_para(self, tipo):
        return Decimal(self.precio_mayorista if tipo == 'mayorista' else self.precio_minorista)

    @property
    def ubicacion_texto(self):
        return 'Almacén' if self.ubicacion == 'almacen' else 'Mostrador'

    @property
    def icono(self):
        if self.es_saco:
            return 'saco'
        if self.categoria == 'Aceites':
            return 'botella'
        if 'lata' in (self.unidad_venta or '').lower():
            return 'lata'
        return 'paquete'

    def a_dict(self):
        return {
            'id': self.id_producto, 'codigo': self.codigo, 'nombre': self.nombre, 'icono': self.icono,
            'categoria': self.categoria, 'unidad': self.unidad_venta, 'es_saco': bool(self.es_saco),
            'ubicacion': self.ubicacion_texto,
            'precio_minorista': float(self.precio_minorista), 'precio_mayorista': float(self.precio_mayorista),
        }


class Pedido(db.Model):
    __tablename__ = 'pedido'
    id_pedido = db.Column(db.Integer, primary_key=True)
    numero = db.Column(db.String(12), nullable=False, unique=True)
    uuid_cliente = db.Column(db.String(36), nullable=True, unique=True)
    id_cliente = db.Column(db.Integer, db.ForeignKey('cliente.id_cliente'), nullable=False)
    id_usuario = db.Column(db.Integer, db.ForeignKey('usuario.id_usuario'), nullable=False)
    id_pedido_origen = db.Column(db.Integer, db.ForeignKey('pedido.id_pedido'), nullable=True)
    tipo = db.Column(db.Enum(*TIPOS, name='tipo_pedido'), nullable=False)
    estado = db.Column(db.Enum(*ESTADOS, name='estado_pedido'), nullable=False, default='registrado', index=True)
    con_faltantes = db.Column(db.Boolean, nullable=False, default=False)
    creado_en = db.Column(DT3, nullable=False, default=ahora)
    inicio_consolidacion_en = db.Column(DT3, nullable=True)
    verificado_en = db.Column(DT3, nullable=True)
    entregado_en = db.Column(DT3, nullable=True)
    anulado_en = db.Column(DT3, nullable=True)

    __table_args__ = (
        CheckConstraint('(inicio_consolidacion_en IS NULL OR inicio_consolidacion_en >= creado_en) '
                        'AND (verificado_en IS NULL OR verificado_en >= inicio_consolidacion_en) '
                        'AND (entregado_en IS NULL OR entregado_en >= verificado_en)', name='ck_marcas_tiempo'),
        db.Index('ix_pedido_cliente_fecha', 'id_cliente', 'creado_en'),
    )

    cliente = db.relationship('Cliente', back_populates='pedidos')
    usuario = db.relationship('Usuario')
    origen = db.relationship('Pedido', remote_side=[id_pedido])
    detalles = db.relationship('DetallePedido', back_populates='pedido', cascade='all, delete-orphan',
                               order_by='DetallePedido.id_producto')

    @property
    def total(self):
        """RN-05: total = Σ (cantidad × precio unitario según el tipo de pedido)."""
        return sum((Decimal(d.cantidad) * Decimal(d.precio_unitario) for d in self.detalles), Decimal('0.00'))

    @property
    def unidades(self):
        return sum((Decimal(d.cantidad) for d in self.detalles), Decimal('0'))

    @property
    def etiqueta_estado(self):
        return ETIQUETA_ESTADO[self.estado]

    @property
    def en_curso(self):
        return self.estado in ESTADOS_EN_CURSO


class DetallePedido(db.Model):
    __tablename__ = 'detalle_pedido'
    id_pedido = db.Column(db.Integer, db.ForeignKey('pedido.id_pedido', ondelete='CASCADE'), primary_key=True)
    id_producto = db.Column(db.Integer, db.ForeignKey('producto.id_producto'), primary_key=True)
    cantidad = db.Column(db.Numeric(10, 2), nullable=False)
    precio_unitario = db.Column(db.Numeric(10, 2), nullable=False)
    verificado = db.Column(db.Boolean, nullable=False, default=False)

    __table_args__ = (CheckConstraint('cantidad > 0 AND precio_unitario > 0', name='ck_cantidad'),)

    pedido = db.relationship('Pedido', back_populates='detalles')
    producto = db.relationship('Producto')

    @property
    def subtotal(self):
        return Decimal(self.cantidad) * Decimal(self.precio_unitario)


class EventoBitacora(db.Model):
    __tablename__ = 'evento_bitacora'
    id_evento = db.Column(ID_EVENTO, primary_key=True, autoincrement=True)
    id_usuario = db.Column(db.Integer, db.ForeignKey('usuario.id_usuario'), nullable=False)
    tipo_evento = db.Column(db.Enum(*TIPOS_EVENTO, name='tipo_evento'), nullable=False)
    id_cliente = db.Column(db.Integer, db.ForeignKey('cliente.id_cliente'), nullable=True)
    id_pedido = db.Column(db.Integer, db.ForeignKey('pedido.id_pedido'), nullable=True)
    ocurrido_en = db.Column(DT3, nullable=False, default=ahora, index=True)
    detalle = db.Column(db.String(255), nullable=True)

    __table_args__ = (db.Index('ix_evento_usuario_fecha', 'id_usuario', 'ocurrido_en'),)

    usuario = db.relationship('Usuario')
    cliente = db.relationship('Cliente')
    pedido = db.relationship('Pedido')


class Capacitacion(db.Model):
    __tablename__ = 'capacitacion'
    id_capacitacion = db.Column(db.Integer, primary_key=True)
    id_usuario = db.Column(db.Integer, db.ForeignKey('usuario.id_usuario'), nullable=False)
    fecha = db.Column(db.Date, nullable=False)
    duracion_min = db.Column(db.SmallInteger, nullable=False)
    tema = db.Column(db.String(120), nullable=False)
    acta_ref = db.Column(db.String(30), nullable=True)

    __table_args__ = (CheckConstraint('duracion_min BETWEEN 1 AND 480', name='ck_duracion'),)

    usuario = db.relationship('Usuario')
