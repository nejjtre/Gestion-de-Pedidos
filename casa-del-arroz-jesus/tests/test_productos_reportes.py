"""RF-11, RN-04 (precios) y RF-12 (reporte de ventas)."""
import io
from decimal import Decimal

from openpyxl import load_workbook

from app.models import EventoBitacora, Producto

from conftest import crear_pedido_api, nuevo_cliente, producto

NUEVO = {'codigo': 'avn-b01', 'nombre': 'Avena bolsa 1 kg', 'categoria': 'Abarrotes', 'unidad_venta': 'bolsa 1 kg',
         'ubicacion': 'mostrador', 'precio_minorista': '6.50', 'precio_mayorista': '6,00'}


def test_RF11_registra_producto_con_ambos_precios_y_aparece_en_busqueda(propietario):
    r = propietario.post('/productos/nuevo', data=NUEVO)
    assert r.status_code == 302
    p = Producto.query.filter_by(codigo='AVN-B01').one()
    assert p.precio_mayorista == Decimal('6.00') and p.ubicacion == 'mostrador'
    assert [x['codigo'] for x in propietario.get('/api/productos?q=avena').get_json()] == ['AVN-B01']
    assert EventoBitacora.query.filter_by(tipo_evento='producto_registrado').count() == 1


def test_HU09_sin_precio_mayorista_no_guarda(propietario):
    r = propietario.post('/productos/nuevo', data={**NUEVO, 'precio_mayorista': ''})
    assert r.status_code == 422 and 'Ingrese el precio mayorista.' in r.get_data(as_text=True)
    assert Producto.query.filter_by(codigo='AVN-B01').count() == 0


def test_mayorista_no_puede_superar_minorista(propietario):
    r = propietario.post('/productos/nuevo', data={**NUEVO, 'precio_mayorista': '7.00'})
    assert 'no puede ser mayor que el minorista' in r.get_data(as_text=True)


def test_cambio_de_precio_queda_en_bitacora(propietario):
    a = producto('ACE-V01')
    propietario.post(f'/productos/{a.id_producto}/editar', data={
        'codigo': 'ACE-V01', 'nombre': a.nombre, 'categoria': 'Aceites', 'unidad_venta': 'botella 1 L',
        'ubicacion': 'mostrador', 'precio_minorista': '8.00', 'precio_mayorista': '7.20'})
    e = EventoBitacora.query.filter_by(tipo_evento='precio_actualizado').one()
    assert 'minorista 7.80 → 8.00' in e.detalle


def test_RN04_personal_no_edita_precios(personal):
    a = producto('ACE-V01')
    html = personal.get('/productos/').get_data(as_text=True)
    assert 'Editar precio' not in html and 'Nuevo producto' not in html
    assert personal.get(f'/productos/{a.id_producto}/editar').status_code == 403
    assert personal.post('/productos/nuevo', data=NUEVO).status_code == 403


def test_RF12_reporte_de_ventas_por_cliente_en_excel(propietario):
    c = nuevo_cliente()
    crear_pedido_api(propietario, c.id_cliente, [('ARR-E50', 1)])
    crear_pedido_api(propietario, c.id_cliente, [('FID-T01', 2)])
    html = propietario.get('/reportes/ventas').get_data(as_text=True)
    assert 'Mariela Ponce' in html and 'S/ 194.80' in html
    r = propietario.get('/reportes/ventas.xlsx')
    assert r.status_code == 200 and r.mimetype.endswith('spreadsheetml.sheet')
    hoja = load_workbook(io.BytesIO(r.data)).active
    filas = list(hoja.iter_rows(values_only=True))
    assert filas[0][:2] == ('codigo', 'cliente') and filas[1][1] == 'Mariela Ponce' and filas[1][3] == 2
    assert filas[-1][1] == 'TOTAL DEL DÍA' and abs(filas[-1][5] - 194.80) < 0.001


def test_RF12_solo_propietario(personal):
    assert personal.get('/reportes/ventas').status_code == 403
