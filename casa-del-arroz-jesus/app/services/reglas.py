"""Reglas del negocio (RN-03 y RN-05).

RN-03: si el pedido tiene 10 productos o más (productos distintos), o al menos un saco completo,
       es mayorista y se aplica el precio por mayor; si no, es minorista.
RN-05: total del pedido = Σ (cantidad × precio unitario según el tipo de pedido).
"""
from decimal import ROUND_HALF_UP, Decimal

CENTIMO = Decimal('0.01')


def redondear(valor):
    return Decimal(valor).quantize(CENTIMO, rounding=ROUND_HALF_UP)


def tiene_saco_completo(lineas):
    """lineas: lista de (producto, cantidad). Un saco completo es una cantidad >= 1 de un producto 'saco'."""
    return any(p.es_saco and Decimal(c) >= 1 for p, c in lineas)


def clasificar(lineas, umbral=10):
    """Devuelve (tipo, motivo) según RN-03."""
    if tiene_saco_completo(lineas):
        return 'mayorista', 'incluye saco completo'
    distintos = len({p.id_producto for p, _ in lineas})
    if distintos >= umbral:
        return 'mayorista', f'{distintos} productos distintos'
    return 'minorista', 'precio regular'


def total(lineas, tipo):
    """RN-05 con los precios vigentes del producto según el tipo de pedido."""
    suma = sum((Decimal(c) * p.precio_para(tipo) for p, c in lineas), Decimal('0'))
    return redondear(suma)
