"""RF-14, RNF-06, RN-04 y protecciones web (CSRF, cabeceras)."""
from datetime import timedelta

from app import create_app
from app.config import ConfigPruebas
from app.extensions import db
from app.models import EventoBitacora, Usuario, ahora

from conftest import CLAVE_PROPIETARIO, entrar, nuevo_cliente


def test_RF14_credenciales_validas_entran_segun_rol(cliente_http):
    r = entrar(cliente_http)
    assert r.status_code == 302 and r.headers['Location'] == '/'
    html = cliente_http.get('/').get_data(as_text=True)
    assert 'Bitácora y exportación' in html and 'Usuarios' in html


def test_RF14_personal_no_ve_opciones_del_propietario(personal):
    html = personal.get('/').get_data(as_text=True)
    assert 'Bitácora y exportación' not in html
    assert personal.get('/bitacora/').status_code == 403
    assert personal.get('/usuarios/').status_code == 403


def test_RF14_credenciales_invalidas(cliente_http):
    r = entrar(cliente_http, 'propietario', 'equivocada1')
    assert r.status_code == 401 and 'Usuario o contraseña incorrectos' in r.get_data(as_text=True)
    r = entrar(cliente_http, 'no_existe', 'x')
    assert r.status_code == 401 and 'Usuario o contraseña incorrectos' in r.get_data(as_text=True)
    assert cliente_http.get('/').status_code == 302  # sigue sin sesión


def test_RF14_bloqueo_tras_cinco_intentos(cliente_http, app):
    for _ in range(5):
        r = entrar(cliente_http, 'propietario', 'equivocada1')
    assert 'bloqueada' in r.get_data(as_text=True)
    r = entrar(cliente_http)  # contraseña correcta, pero bloqueada
    assert r.status_code == 401 and 'Cuenta bloqueada' in r.get_data(as_text=True)
    u = Usuario.query.filter_by(usuario='propietario').one()
    u.bloqueado_hasta = ahora() - timedelta(seconds=1)
    db.session.commit()
    assert entrar(cliente_http).status_code == 302
    assert EventoBitacora.query.filter_by(tipo_evento='acceso_fallido').count() == 5


def test_RNF06_contrasenas_cifradas(app):
    for u in Usuario.query.all():
        assert u.password_hash.startswith('$2b$') and CLAVE_PROPIETARIO not in u.password_hash


def test_RNF06_personal_no_ve_ni_puede_eliminar_clientes(personal):
    c = nuevo_cliente()
    assert 'Eliminar datos' not in personal.get(f'/clientes/{c.id_cliente}/editar').get_data(as_text=True)
    assert personal.post(f'/clientes/{c.id_cliente}/eliminar').status_code == 403


def test_propietario_crea_usuario_con_clave_segura(propietario):
    r = propietario.post('/usuarios/nuevo', data={'nombre': 'Ana Ruiz', 'usuario': 'ana', 'clave': 'corta', 'rol': 'personal'})
    assert r.status_code == 422
    r = propietario.post('/usuarios/nuevo', data={'nombre': 'Ana Ruiz', 'usuario': 'ana', 'clave': 'Clave2027x', 'rol': 'personal'})
    assert r.status_code == 302
    assert Usuario.query.filter_by(usuario='ana').one().verificar_clave('Clave2027x')


def test_capacitacion_registrada(propietario):
    u = Usuario.query.filter_by(usuario='atencion').one()
    r = propietario.post('/usuarios/capacitacion', data={'id_usuario': u.id_usuario, 'fecha': '2027-03-06',
                                                         'duracion_min': '55', 'tema': 'Registrar y repetir pedidos'})
    assert r.status_code == 302
    assert EventoBitacora.query.filter_by(tipo_evento='capacitacion_registrada').count() == 1


def test_csrf_activo_en_produccion():
    class ConCSRF(ConfigPruebas):
        WTF_CSRF_ENABLED = True
    app = create_app(ConCSRF)
    with app.app_context():
        db.create_all()
        r = app.test_client().post('/login', data={'usuario': 'x', 'clave': 'y'})
        assert r.status_code == 400 and 'Formulario vencido' in r.get_data(as_text=True)
        db.drop_all()


def test_cabeceras_de_seguridad(cliente_http):
    r = cliente_http.get('/login')
    assert r.headers['X-Frame-Options'] == 'DENY'
    assert "script-src 'self'" in r.headers['Content-Security-Policy']


def test_redireccion_externa_bloqueada(cliente_http):
    r = cliente_http.post('/login?next=https://malicioso.example/', data={'usuario': 'propietario', 'clave': CLAVE_PROPIETARIO})
    assert r.headers['Location'] == '/'


def test_cerrar_sesion_registra_evento(propietario):
    propietario.post('/logout')
    assert EventoBitacora.query.filter_by(tipo_evento='cierre_sesion').count() == 1
    assert propietario.get('/').status_code == 302


def test_api_sin_sesion_responde_json_401(cliente_http):
    r = cliente_http.post('/api/pedidos', json={})
    assert r.status_code == 401 and r.get_json()['ok'] is False
