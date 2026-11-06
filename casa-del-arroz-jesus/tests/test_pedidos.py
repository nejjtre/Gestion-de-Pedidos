"""RF-04, RF-05, RF-06, RN-02, RN-03, RN-05 y RNF-07."""
import re
import uuid
from decimal import Decimal

from app.extensions import db
from app.models import EventoBitacora, Pedido, Producto

from conftest import crear_pedido_api, nuevo_cliente, producto


def test_RF05_registra_pedido_con_numero_fecha_hora_tipo_y_total(personal):
    c = nuevo_cliente()
    r = crear_pedido_api(personal, c.id_cliente, [('FID-T01', 2), ('ACE-V01', 1)])
    assert r.status_code == 201
    datos = r.get_json()
    assert re.fullmatch(r'P-\d{4}-\d{5}', datos['numero'])
    p = db.session.get(Pedido, datos['id'])
    assert p.estado == 'registrado' and p.creado_en is not None and p.tipo == 'minorista'
    assert datos['total'] == '17.60'  # 2 × 4.90 + 7.80
    assert datos['numero'] in personal.get(f'/clientes/{c.id_cliente}').get_data(as_text=True)


def test_RN02_sin_cliente_no_se_guarda(personal):
    items = [{'id_producto': producto('FID-T01').id_producto, 'cantidad': 1}]
    r = personal.post('/api/pedidos', json={'items': items})
    assert r.status_code == 400 and r.get_json()['error'] == 'Seleccione un cliente.'
    assert Pedido.query.count() == 0
    r = personal.get('/pedidos/nuevo', follow_redirects=True)
    assert 'Seleccione un cliente.' in r.get_data(as_text=True)


def test_RN02_cliente_general(personal):
    r = personal.get('/pedidos/nuevo?general=1')
    assert r.status_code == 200 and 'Cliente general' in r.get_data(as_text=True)


def test_pedido_sin_productos_o_cantidad_invalida(personal):
    c = nuevo_cliente()
    assert personal.post('/api/pedidos', json={'cliente': c.id_cliente, 'items': []}).status_code == 400
    r = crear_pedido_api(personal, c.id_cliente, [('FID-T01', 0)])
    assert r.status_code == 400 and 'mayor que cero' in r.get_json()['error']


def test_RF06_busqueda_de_productos_por_nombre_o_codigo(personal):
    nombres = {p['nombre'] for p in personal.get('/api/productos?q=arroz').get_json()}
    assert nombres == {'Arroz extra saco 50 kg', 'Arroz superior bolsa 5 kg', 'Arroz extra por kilo'}
    assert [p['codigo'] for p in personal.get('/api/productos?q=LEC-E40').get_json()] == ['LEC-E40']


def test_RN03_nueve_productos_distintos_es_minorista_y_diez_es_mayorista(personal):
    c = nuevo_cliente()
    sin_sacos = [p.codigo for p in Producto.query.filter_by(es_saco=False).order_by(Producto.codigo).all()]
    assert len(sin_sacos) >= 10
    r9 = crear_pedido_api(personal, c.id_cliente, [(cod, 1) for cod in sin_sacos[:9]]).get_json()
    r10 = crear_pedido_api(personal, c.id_cliente, [(cod, 1) for cod in sin_sacos[:10]]).get_json()
    assert r9['tipo'] == 'minorista' and r10['tipo'] == 'mayorista'
    p10 = db.session.get(Pedido, r10['id'])
    assert all(d.precio_unitario == d.producto.precio_mayorista for d in p10.detalles)


def test_RN03_un_saco_completo_vuelve_mayorista(personal):
    c = nuevo_cliente()
    r = crear_pedido_api(personal, c.id_cliente, [('ARR-E50', 1)]).get_json()
    assert r['tipo'] == 'mayorista' and r['total'] == '185.00'
    medio = crear_pedido_api(personal, c.id_cliente, [('ARR-E50', 0.5)]).get_json()
    assert medio['tipo'] == 'minorista'  # medio saco no es "saco completo"


def test_RN05_total_es_suma_de_cantidad_por_precio(personal, app):
    c = nuevo_cliente()
    db.session.add_all([
        Producto(codigo='T-450', nombre='Prueba 4.50', categoria='Abarrotes', unidad_venta='unidad', ubicacion='mostrador',
                 precio_minorista=Decimal('4.50'), precio_mayorista=Decimal('4.00')),
        Producto(codigo='T-1000', nombre='Prueba 10.00', categoria='Abarrotes', unidad_venta='unidad', ubicacion='mostrador',
                 precio_minorista=Decimal('10.00'), precio_mayorista=Decimal('9.00'))])
    db.session.commit()
    r = crear_pedido_api(personal, c.id_cliente, [('T-450', 2), ('T-1000', 1)]).get_json()
    assert r['total'] == '19.00'


def test_RF04_repetir_copia_productos_y_cantidades_editables(personal):
    c = nuevo_cliente()
    origen = crear_pedido_api(personal, c.id_cliente, [('ARR-E50', 2), ('ACE-V01', 12), ('LEC-E40', 24)]).get_json()
    html = personal.get(f'/pedidos/nuevo?cliente={c.id_cliente}&repetir={origen["id"]}').get_data(as_text=True)
    assert f'Se cargó el pedido {origen["numero"]}' in html
    assert '"cantidad": 12.0' in html and '"cantidad": 24.0' in html
    nuevo = crear_pedido_api(personal, c.id_cliente, [('ARR-E50', 2), ('ACE-V01', 10)], origen=origen['id']).get_json()
    p = db.session.get(Pedido, nuevo['id'])
    assert p.id_pedido_origen == origen['id']
    assert EventoBitacora.query.filter_by(tipo_evento='pedido_repetido', id_pedido=p.id_pedido).count() == 1


def test_RF04_producto_no_disponible_se_omite_y_se_avisa(personal):
    c = nuevo_cliente()
    origen = crear_pedido_api(personal, c.id_cliente, [('ARR-E50', 2), ('SAL-B01', 1)]).get_json()
    sal = producto('SAL-B01')
    sal.activo = False
    db.session.commit()
    html = personal.get(f'/pedidos/nuevo?cliente={c.id_cliente}&repetir={origen["id"]}').get_data(as_text=True)
    assert '1 producto(s) no disponible(s): Sal de mesa 1 kg' in html
    r = crear_pedido_api(personal, c.id_cliente, [('SAL-B01', 1)])
    assert r.status_code == 400


def test_RNF07_reenviar_el_mismo_pedido_no_lo_duplica(personal):
    c = nuevo_cliente()
    clave = str(uuid.uuid4())
    r1 = crear_pedido_api(personal, c.id_cliente, [('FID-T01', 1)], uuid=clave)
    r2 = crear_pedido_api(personal, c.id_cliente, [('FID-T01', 1)], uuid=clave)
    assert r1.status_code == 201 and r2.status_code == 200
    assert r1.get_json()['id'] == r2.get_json()['id'] and r2.get_json()['creado'] is False
    assert Pedido.query.count() == 1


def test_precio_registrado_no_cambia_si_luego_cambia_el_precio(propietario):
    c = nuevo_cliente()
    r = crear_pedido_api(propietario, c.id_cliente, [('ACE-V01', 1)]).get_json()
    aceite = producto('ACE-V01')
    propietario.post(f'/productos/{aceite.id_producto}/editar', data={
        'codigo': 'ACE-V01', 'nombre': aceite.nombre, 'categoria': 'Aceites', 'unidad_venta': 'botella 1 L',
        'ubicacion': 'mostrador', 'precio_minorista': '8.20', 'precio_mayorista': '7.50'})
    assert db.session.get(Pedido, r['id']).total == Decimal('7.80')
