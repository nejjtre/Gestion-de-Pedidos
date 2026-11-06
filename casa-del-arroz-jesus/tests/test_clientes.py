"""RF-01, RF-02, RF-03, RN-01 y borrado de datos (Ley 29733)."""
from app.extensions import db
from app.models import Cliente, EventoBitacora, Pedido

from conftest import crear_pedido_api, nuevo_cliente

DATOS = {'nombre': 'Julia Cárdenas Ruiz', 'telefono': '962 418 305', 'referencia': 'Jr. Huallayco 845',
         'tipo': 'minorista', 'consentimiento': '1'}


def test_RF01_registra_cliente_con_datos_completos_y_aparece_en_busqueda(personal):
    r = personal.post('/clientes/nuevo', data=DATOS)
    assert r.status_code == 302
    c = Cliente.query.filter_by(telefono='962418305').one()
    assert c.nombre == 'Julia Cárdenas Ruiz' and c.consentimiento_datos and c.fecha_consentimiento
    assert any(x['id'] == c.id_cliente for x in personal.get('/api/clientes?q=Julia').get_json())


def test_RF01_sin_campo_obligatorio_no_guarda_y_senala_el_campo(personal):
    r = personal.post('/clientes/nuevo', data={**DATOS, 'telefono': ''})
    assert r.status_code == 422
    assert 'Ingrese el teléfono o celular.' in r.get_data(as_text=True)
    assert Cliente.query.filter_by(nombre='Julia Cárdenas Ruiz').count() == 0


def test_RF01_sin_consentimiento_no_guarda(personal):
    datos = dict(DATOS)
    datos.pop('consentimiento')
    r = personal.post('/clientes/nuevo', data=datos)
    assert r.status_code == 422
    assert 'Falta la autorización del cliente' in r.get_data(as_text=True)
    assert Cliente.query.filter_by(nombre='Julia Cárdenas Ruiz').count() == 0


def test_RN01_telefono_existente_muestra_cliente_y_no_duplica(personal):
    existente = nuevo_cliente('Mariela Ponce', '962418305')
    r = personal.post('/clientes/nuevo', data=DATOS)
    html = r.get_data(as_text=True)
    assert r.status_code == 422
    assert 'Este cliente ya está registrado' in html and existente.codigo in html
    assert Cliente.query.filter_by(telefono='962418305').count() == 1


def test_RN01_documento_existente_no_duplica(personal):
    personal.post('/clientes/nuevo', data={**DATOS, 'documento': '45678912'})
    r = personal.post('/clientes/nuevo', data={**DATOS, 'telefono': '999888777', 'documento': '45678912'})
    assert r.status_code == 422
    assert Cliente.query.filter_by(documento='45678912').count() == 1


def test_RF02_busqueda_desde_tres_caracteres_por_nombre_referencia_y_telefono(personal):
    nuevo_cliente('Mariela Ponce', '964215778', referencia='Puesto 112, Mercado Modelo')
    nuevo_cliente('Marcos Quispe', '962330415')
    nuevo_cliente('Rosa Tarazona', '962555210')
    nombres = {c['nombre'] for c in personal.get('/api/clientes?q=Mar').get_json()}
    assert nombres == {'Mariela Ponce', 'Marcos Quispe'}
    assert personal.get('/api/clientes?q=Ma').get_json() == []
    assert [c['nombre'] for c in personal.get('/api/clientes?q=Modelo').get_json()] == ['Mariela Ponce']
    assert [c['nombre'] for c in personal.get('/api/clientes?q=555210').get_json()] == ['Rosa Tarazona']


def test_HU02_sin_coincidencias_ofrece_registrar(personal):
    html = personal.get('/clientes/?q=Zacarias').get_data(as_text=True)
    assert 'Cliente no encontrado' in html and 'Registrar cliente' in html


def test_RF03_ficha_muestra_ultimos_10_pedidos_del_mas_reciente(personal):
    c = nuevo_cliente()
    for i in range(12):
        assert crear_pedido_api(personal, c.id_cliente, [('FID-T01', i + 1)]).status_code == 201
    html = personal.get(f'/clientes/{c.id_cliente}').get_data(as_text=True)
    numeros = [p.numero for p in Pedido.query.order_by(Pedido.id_pedido).all()]
    assert 'Mostrando 10 de 12' in html
    assert numeros[-1] in html and numeros[2] in html and numeros[1] not in html
    assert html.index(numeros[-1]) < html.index(numeros[2])  # del más reciente al más antiguo


def test_RF03_cliente_sin_pedidos(personal):
    c = nuevo_cliente()
    assert 'Sin compras registradas' in personal.get(f'/clientes/{c.id_cliente}').get_data(as_text=True)


def test_RM02_abrir_historial_registra_evento(personal):
    c = nuevo_cliente()
    personal.get(f'/clientes/{c.id_cliente}')
    e = EventoBitacora.query.filter_by(tipo_evento='historial_abierto').one()
    assert e.id_cliente == c.id_cliente and e.usuario.usuario == 'atencion' and e.ocurrido_en


def test_ley29733_propietario_borra_datos_y_conserva_pedidos(propietario):
    c = nuevo_cliente()
    crear_pedido_api(propietario, c.id_cliente, [('FID-T01', 1)])
    r = propietario.post(f'/clientes/{c.id_cliente}/eliminar')
    assert r.status_code == 302
    db.session.refresh(c)
    assert c.nombre == 'Cliente eliminado' and c.telefono is None and c.eliminado_en is not None
    assert Pedido.query.filter_by(id_cliente=c.id_cliente).count() == 1
    assert propietario.get('/api/clientes?q=Mariela').get_json() == []
