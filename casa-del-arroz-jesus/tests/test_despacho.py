"""RF-07, RF-08, RF-09, RF-10, RM-01 y anulación (RN-04)."""
from app.extensions import db
from app.models import Cliente, EventoBitacora, Pedido

from conftest import crear_pedido_api, nuevo_cliente


def _pedido(http, lineas=(('ARR-E50', 2), ('AZU-R50', 1), ('ACE-V01', 12), ('FID-T01', 6), ('LEC-E40', 24))):
    c = Cliente.query.filter_by(telefono='964215778').first() or nuevo_cliente()
    return db.session.get(Pedido, crear_pedido_api(http, c.id_cliente, list(lineas)).get_json()['id'])


def test_RF07_resumen_agrupado_por_ubicacion_e_inicio_de_consolidacion(personal):
    p = _pedido(personal)
    html = personal.get(f'/pedidos/{p.id_pedido}').get_data(as_text=True)
    assert 'Recoger en Almacén' in html and 'Recoger en Mostrador' in html
    assert html.index('Azúcar rubia saco 50 kg') < html.index('Recoger en Mostrador') < html.index('Leche evaporada')
    personal.post(f'/pedidos/{p.id_pedido}/consolidar')
    db.session.refresh(p)
    assert p.estado == 'en_consolidacion' and p.inicio_consolidacion_en >= p.creado_en
    assert EventoBitacora.query.filter_by(tipo_evento='consolidacion_iniciada', id_pedido=p.id_pedido).count() == 1


def test_HU06_pedido_anulado_no_registra_consolidacion(propietario):
    p = _pedido(propietario)
    propietario.post(f'/pedidos/{p.id_pedido}/anular')
    r = propietario.post(f'/pedidos/{p.id_pedido}/consolidar', follow_redirects=True)
    db.session.refresh(p)
    assert 'Pedido anulado' in r.get_data(as_text=True)
    assert p.estado == 'anulado' and p.inicio_consolidacion_en is None


def test_RF08_con_faltante_pide_confirmacion_y_no_entrega(personal):
    p = _pedido(personal)
    personal.post(f'/pedidos/{p.id_pedido}/consolidar')
    marcados = [d.id_producto for d in p.detalles][:-1]
    r = personal.post(f'/pedidos/{p.id_pedido}/verificar', data={'verificado': marcados, 'accion': 'entregar'})
    assert r.status_code == 409 and 'Faltan 1 producto(s).' in r.get_data(as_text=True)
    db.session.refresh(p)
    assert p.estado == 'en_consolidacion' and p.entregado_en is None
    r = personal.post(f'/pedidos/{p.id_pedido}/verificar', data={'verificado': marcados, 'accion': 'entregar', 'confirmar': '1'})
    db.session.refresh(p)
    assert r.status_code == 302 and p.estado == 'entregado' and p.con_faltantes is True


def test_RF08_marcar_producto_por_api(personal):
    p = _pedido(personal)
    personal.post(f'/pedidos/{p.id_pedido}/consolidar')
    d = p.detalles[0]
    r = personal.post(f'/api/pedidos/{p.id_pedido}/items/{d.id_producto}', json={'verificado': True})
    assert r.get_json() == {'ok': True, 'faltan': 4, 'total': 5}
    db.session.refresh(d)
    assert d.verificado is True


def test_RF09_RM01_entrega_completa_con_cuatro_marcas_crecientes(personal):
    p = _pedido(personal)
    personal.post(f'/pedidos/{p.id_pedido}/consolidar')
    todos = [d.id_producto for d in p.detalles]
    r = personal.post(f'/pedidos/{p.id_pedido}/verificar', data={'verificado': todos, 'accion': 'entregar'})
    assert r.status_code == 302
    db.session.refresh(p)
    assert p.estado == 'entregado' and p.con_faltantes is False
    assert p.creado_en <= p.inicio_consolidacion_en <= p.verificado_en <= p.entregado_en
    tipos = [e.tipo_evento for e in EventoBitacora.query.filter_by(id_pedido=p.id_pedido).order_by(EventoBitacora.id_evento)]
    assert tipos == ['pedido_registrado', 'consolidacion_iniciada', 'pedido_verificado', 'pedido_entregado']


def test_solo_verificar_y_entregar_despues(personal):
    p = _pedido(personal, [('FID-T01', 1)])
    personal.post(f'/pedidos/{p.id_pedido}/consolidar')
    personal.post(f'/pedidos/{p.id_pedido}/verificar', data={'verificado': [p.detalles[0].id_producto], 'accion': 'verificar'})
    db.session.refresh(p)
    assert p.estado == 'verificado' and p.entregado_en is None
    personal.post(f'/pedidos/{p.id_pedido}/verificar', data={'accion': 'entregar'})
    db.session.refresh(p)
    assert p.estado == 'entregado' and p.detalles[0].verificado is True


def test_RF10_pedidos_en_curso_con_su_estado(personal):
    assert 'No hay pedidos en curso.' in personal.get('/pedidos/en-curso').get_data(as_text=True)
    a, b, c = _pedido(personal, [('FID-T01', 1)]), _pedido(personal, [('ACE-V01', 1)]), _pedido(personal, [('SAL-B01', 1)])
    personal.post(f'/pedidos/{b.id_pedido}/consolidar')
    html = personal.get('/pedidos/en-curso').get_data(as_text=True)
    assert all(x.numero in html for x in (a, b, c))
    assert 'En consolidación' in html and 'Registrado' in html
    html = personal.get('/pedidos/en-curso?estado=en_consolidacion').get_data(as_text=True)
    assert b.numero in html and a.numero not in html


def test_RN04_personal_no_puede_anular(personal):
    p = _pedido(personal, [('FID-T01', 1)])
    html = personal.get(f'/pedidos/{p.id_pedido}').get_data(as_text=True)
    assert 'Anular pedido' not in html
    assert personal.post(f'/pedidos/{p.id_pedido}/anular').status_code == 403
    db.session.refresh(p)
    assert p.estado == 'registrado'


def test_no_se_anula_un_pedido_entregado(propietario):
    p = _pedido(propietario, [('FID-T01', 1)])
    propietario.post(f'/pedidos/{p.id_pedido}/consolidar')
    propietario.post(f'/pedidos/{p.id_pedido}/verificar', data={'verificado': [p.detalles[0].id_producto]})
    r = propietario.post(f'/pedidos/{p.id_pedido}/anular', follow_redirects=True)
    assert 'No se puede anular un pedido entregado.' in r.get_data(as_text=True)
