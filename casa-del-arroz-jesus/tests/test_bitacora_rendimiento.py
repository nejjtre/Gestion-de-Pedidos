"""RM-02, RM-03, indicadores IGC/IGP/IUS y RNF-01 (rendimiento)."""
import csv
import io
import time
from datetime import timedelta
from decimal import Decimal

from openpyxl import load_workbook

from app.extensions import db
from app.models import Cliente, EventoBitacora, Producto, Usuario, ahora
from app.services import indicadores

from conftest import crear_pedido_api, nuevo_cliente


def test_RM02_eventos_principales(propietario):
    propietario.post('/clientes/nuevo', data={'nombre': 'Julia Cárdenas', 'telefono': '962418305', 'consentimiento': '1'})
    c = Cliente.query.filter_by(telefono='962418305').one()
    propietario.get(f'/clientes/{c.id_cliente}')
    p = crear_pedido_api(propietario, c.id_cliente, [('FID-T01', 1)]).get_json()
    propietario.post(f'/pedidos/{p["id"]}/consolidar')
    tipos = {e.tipo_evento for e in EventoBitacora.query.all()}
    assert {'inicio_sesion', 'actividad', 'cliente_registrado', 'historial_abierto', 'pedido_registrado',
            'consolidacion_iniciada'} <= tipos
    assert all(e.id_usuario and e.ocurrido_en for e in EventoBitacora.query.all())


def test_RM03_exporta_bitacora_csv_una_fila_por_evento_sin_datos_personales(propietario):
    c = nuevo_cliente('Mariela Ponce', '964215778')
    propietario.get(f'/clientes/{c.id_cliente}')
    hoy = ahora().date().isoformat()
    r = propietario.post('/bitacora/exportar', data={'desde': hoy, 'hasta': hoy, 'conjunto': 'bitacora', 'formato': 'csv'})
    assert r.status_code == 200 and 'attachment' in r.headers['Content-Disposition']
    texto = r.data.decode('utf-8-sig')
    filas = list(csv.reader(io.StringIO(texto), delimiter=';'))
    assert filas[0] == ['id_evento', 'fecha_hora', 'usuario', 'rol', 'tipo_evento', 'cliente', 'pedido', 'detalle']
    assert len(filas) - 1 == EventoBitacora.query.filter(EventoBitacora.tipo_evento != 'exportacion').count()
    assert 'Mariela' not in texto and '964215778' not in texto and c.codigo in texto


def test_RM03_exporta_pedidos_xlsx_con_marcas_de_tiempo(propietario):
    c = nuevo_cliente()
    crear_pedido_api(propietario, c.id_cliente, [('ARR-E50', 1)])
    hoy = ahora().date().isoformat()
    r = propietario.post('/bitacora/exportar', data={'desde': hoy, 'hasta': hoy, 'conjunto': 'pedidos', 'formato': 'xlsx'})
    hoja = load_workbook(io.BytesIO(r.data)).active
    filas = list(hoja.iter_rows(values_only=True))
    assert 'creado_en' in filas[0] and 'entregado_en' in filas[0] and len(filas) == 2
    assert filas[1][1] == c.codigo and filas[1][2] == 'mayorista'


def test_HU11_periodo_sin_registros(propietario):
    r = propietario.post('/bitacora/exportar', data={'desde': '2020-01-01', 'hasta': '2020-01-07',
                                                     'conjunto': 'bitacora', 'formato': 'csv'}, follow_redirects=True)
    assert 'Sin registros en el periodo.' in r.get_data(as_text=True)
    assert r.mimetype == 'text/html'


def test_indicadores_igc04_cuenta_una_vez_por_cliente_cada_5_minutos(app):
    u = Usuario.query.filter_by(usuario='atencion').one()
    c = nuevo_cliente()
    base = ahora().replace(hour=9, minute=0, second=0, microsecond=0)
    for minutos in (0, 1, 2, 7):  # tres en el mismo bloque de 5 min y uno en otro
        db.session.add(EventoBitacora(id_usuario=u.id_usuario, tipo_evento='historial_abierto', id_cliente=c.id_cliente,
                                      ocurrido_en=base + timedelta(minutes=minutos)))
    db.session.commit()
    ind = indicadores.calcular(base.date())
    assert ind['igc04'] == 2 and ind['igc01'] == 1
    assert ind['ius06'] == [{'usuario': 'atencion', 'minutos': 7.0}]


def test_RNF01_busquedas_responden_en_2_segundos_con_1000_clientes_y_500_productos(personal):
    prop = Usuario.query.filter_by(usuario='propietario').one()
    nombres = ['Mariela', 'Marcos', 'Rosa', 'Julia', 'Martín', 'Lucía', 'Pedro', 'Ana', 'Carlos', 'Elena']
    apellidos = ['Ponce', 'Quispe', 'Tarazona', 'Cárdenas', 'Huamán', 'Rojas', 'Flores', 'Espinoza']
    db.session.bulk_save_objects([
        Cliente(nombre=f'{nombres[i % 10]} {apellidos[i % 8]} {i}', telefono=f'9{i:08d}', consentimiento_datos=True,
                creado_por=prop.id_usuario) for i in range(1000)])
    db.session.bulk_save_objects([
        Producto(codigo=f'P-{i:04d}', nombre=f'Producto de prueba {i}', categoria='Abarrotes', unidad_venta='unidad',
                 ubicacion='mostrador', precio_minorista=Decimal('5.00'), precio_mayorista=Decimal('4.50'))
        for i in range(500)])
    db.session.commit()
    tiempos = []
    for texto in ['Mar', 'Quispe', 'Rosa', '9000001', 'Tarazona 7', 'Luc', 'zzz'] * 6:
        t = time.perf_counter()
        assert personal.get('/api/clientes?q=' + texto).status_code == 200
        tiempos.append(time.perf_counter() - t)
    for texto in ['prueba 4', 'arroz', 'P-03', 'aceite'] * 5:
        t = time.perf_counter()
        assert personal.get('/api/productos?q=' + texto).status_code == 200
        tiempos.append(time.perf_counter() - t)
    tiempos.sort()
    p95 = tiempos[int(len(tiempos) * 0.95) - 1]
    assert p95 <= 2.0, f'p95 = {p95:.3f} s'
