"""Comandos de administración:

    flask --app run init-db           crea las tablas (SQLite de prueba o MySQL con un usuario con permisos)
    flask --app run seed              propietario, "Cliente general" y catálogo inicial
    flask --app run seed --demo       además, clientes y pedidos de EJEMPLO para practicar
    flask --app run crear-usuario     crea un usuario (propietario o personal)
    flask --app run indicadores --dia 2027-03-13
    flask --app run probar-conexion
"""
import os
import secrets
from datetime import datetime, timedelta
from decimal import Decimal

import click
from sqlalchemy import text

from .extensions import db
from .models import Cliente, DetallePedido, EventoBitacora, Pedido, Producto, Usuario, ahora
from .services import ReglaNegocioError
from .services import usuarios as srv_usuarios
from .services.reglas import clasificar

CATALOGO = [  # codigo, nombre, categoria, unidad, es_saco, ubicacion, minorista, mayorista
    ('ARR-E50', 'Arroz extra saco 50 kg', 'Arroz', 'saco 50 kg', True, 'almacen', '195.00', '185.00'),
    ('ARR-S05', 'Arroz superior bolsa 5 kg', 'Arroz', 'bolsa 5 kg', False, 'mostrador', '21.50', '20.00'),
    ('ARR-EKG', 'Arroz extra por kilo', 'Arroz', 'kg', False, 'mostrador', '4.20', '3.90'),
    ('AZU-R50', 'Azúcar rubia saco 50 kg', 'Azúcar', 'saco 50 kg', True, 'almacen', '170.00', '160.00'),
    ('AZU-B01', 'Azúcar blanca 1 kg', 'Azúcar', 'bolsa 1 kg', False, 'mostrador', '4.20', '3.90'),
    ('ACE-V01', 'Aceite vegetal 1 L', 'Aceites', 'botella 1 L', False, 'mostrador', '7.80', '7.20'),
    ('ACE-V05', 'Aceite vegetal bidón 5 L', 'Aceites', 'bidón 5 L', False, 'almacen', '36.00', '34.00'),
    ('FID-T01', 'Fideos tallarín 1 kg', 'Abarrotes', 'paquete 1 kg', False, 'mostrador', '4.90', '4.50'),
    ('LEN-B01', 'Lenteja bolsa 1 kg', 'Abarrotes', 'bolsa 1 kg', False, 'mostrador', '7.50', '7.00'),
    ('ATU-L17', 'Atún en lata 170 g', 'Abarrotes', 'lata', False, 'mostrador', '6.50', '6.00'),
    ('SAL-B01', 'Sal de mesa 1 kg', 'Abarrotes', 'bolsa 1 kg', False, 'mostrador', '1.80', '1.60'),
    ('LEC-E40', 'Leche evaporada lata 400 g', 'Lácteos', 'lata', False, 'mostrador', '3.70', '3.40'),
]

CLIENTES_DEMO = [  # nombre, telefono, referencia, tipo
    ('Mariela Ponce', '964215778', 'Puesto 112, Mercado Modelo', 'mayorista'),
    ('Marcos Quispe', '962330415', 'Jr. Dos de Mayo 1180', 'minorista'),
    ('Martín Huamán', '943778102', 'Amarilis, cerca al parque', 'minorista'),
    ('Rosa Tarazona', '962555210', 'Bodega Rosita, Pillco Marca', 'mayorista'),
    ('Julia Cárdenas Ruiz', '962418305', 'Jr. Huallayco 845, Mercado Modelo', 'minorista'),
]


def _propietario():
    return Usuario.query.filter_by(rol='propietario').order_by(Usuario.id_usuario).first()


def registrar_comandos(app):
    @app.cli.command('init-db')
    def init_db():
        """Crea las tablas definidas en los modelos (para MySQL se recomienda database/01_esquema.sql)."""
        db.create_all()
        click.echo('Tablas creadas.')

    @app.cli.command('probar-conexion')
    def probar_conexion():
        """Comprueba la conexión a la base de datos con las credenciales del .env."""
        url = db.engine.url.render_as_string(hide_password=True)
        try:
            version = db.session.execute(text('SELECT VERSION()')).scalar() if db.engine.dialect.name != 'sqlite' \
                else 'SQLite ' + db.session.execute(text('select sqlite_version()')).scalar()
            tablas = db.inspect(db.engine).get_table_names()
        except Exception as e:  # noqa: BLE001
            raise click.ClickException(f'No se pudo conectar a {url}: {e.__class__.__name__}: {e}')
        click.echo(f'Conexión correcta: {url}\nServidor: {version}\nTablas: {", ".join(sorted(tablas)) or "(ninguna)"}')

    @app.cli.command('seed')
    @click.option('--demo', is_flag=True, help='Agrega clientes y pedidos de EJEMPLO.')
    def seed(demo):
        """Datos iniciales: propietario, "Cliente general" y catálogo."""
        propietario = _propietario()
        if propietario is None:
            usuario = os.getenv('ADMIN_USUARIO', 'propietario')
            clave = os.getenv('ADMIN_CLAVE') or click.prompt('Contraseña para el propietario', hide_input=True,
                                                             confirmation_prompt=True)
            try:
                propietario = srv_usuarios.crear_usuario(None, os.getenv('ADMIN_NOMBRE', 'Propietario'), usuario,
                                                         clave, 'propietario', registrar_evento=False)
            except ReglaNegocioError as e:
                raise click.ClickException(f'{e.mensaje} {e.datos.get("errores", "")}')
            click.echo(f'Propietario creado: {propietario.usuario}')
        if Cliente.query.filter_by(es_cliente_general=True).first() is None:
            db.session.add(Cliente(nombre='Cliente general', es_cliente_general=True, tipo='minorista',
                                   creado_por=propietario.id_usuario, creado_en=ahora()))
            click.echo('"Cliente general" creado.')
        nuevos = 0
        for cod, nom, cat, uni, saco, ubi, pmin, pmay in CATALOGO:
            if Producto.query.filter_by(codigo=cod).first() is None:
                db.session.add(Producto(codigo=cod, nombre=nom, categoria=cat, unidad_venta=uni, es_saco=saco,
                                        ubicacion=ubi, precio_minorista=Decimal(pmin), precio_mayorista=Decimal(pmay)))
                nuevos += 1
        db.session.commit()
        click.echo(f'Productos agregados: {nuevos} (precios de EJEMPLO: actualícelos con los reales).')
        if demo:
            _demo(propietario)

    @app.cli.command('crear-usuario')
    @click.option('--nombre', prompt='Nombre completo')
    @click.option('--usuario', prompt='Usuario (minúsculas)')
    @click.option('--rol', type=click.Choice(['propietario', 'personal']), prompt='Rol', default='personal')
    @click.password_option('--clave', prompt='Contraseña')
    def crear_usuario(nombre, usuario, rol, clave):
        try:
            u = srv_usuarios.crear_usuario(None, nombre, usuario, clave, rol, registrar_evento=False)
        except ReglaNegocioError as e:
            raise click.ClickException(f'{e.mensaje} {e.datos.get("errores", "")}')
        click.echo(f'Usuario creado: {u.usuario} ({u.rol})')

    @app.cli.command('indicadores')
    @click.option('--dia', default=None, help='AAAA-MM-DD (por defecto, hoy)')
    def ver_indicadores(dia):
        from .services.indicadores import calcular
        fecha = datetime.strptime(dia, '%Y-%m-%d').date() if dia else ahora().date()
        for clave, valor in calcular(fecha).items():
            click.echo(f'{clave}: {valor}')


def _demo(propietario):
    """Datos de EJEMPLO: clientes ficticios y pedidos en distintos estados para practicar."""
    if Usuario.query.filter_by(usuario='atencion').first() is None:
        clave = os.getenv('DEMO_CLAVE_PERSONAL') or ('Atencion' + secrets.token_hex(3) + '7')
        srv_usuarios.crear_usuario(None, 'Personal de atención', 'atencion', clave, 'personal', registrar_evento=False)
        click.echo(f'Usuario de EJEMPLO: atencion / {clave}')
    if Cliente.query.filter_by(telefono=CLIENTES_DEMO[0][1]).first() is not None:
        click.echo('Los datos de ejemplo ya existen.')
        return
    personal = Usuario.query.filter_by(usuario='atencion').first()
    momento = ahora()
    clientes = []
    for nombre, tel, ref, tipo in CLIENTES_DEMO:
        c = Cliente(nombre=nombre, telefono=tel, referencia=ref, tipo=tipo, consentimiento_datos=True,
                    fecha_consentimiento=momento - timedelta(days=40), creado_en=momento - timedelta(days=40),
                    creado_por=propietario.id_usuario)
        db.session.add(c)
        clientes.append(c)
    general = Cliente.query.filter_by(es_cliente_general=True).first()
    db.session.flush()
    p = {x.codigo: x for x in Producto.query.all()}
    habitual = [('ARR-E50', 2), ('AZU-R50', 1), ('ACE-V01', 12), ('FID-T01', 6), ('LEC-E40', 24)]

    # Historial: los últimos cuatro sábados de Mariela Ponce, ya entregados
    ultimo_sabado = (momento - timedelta(days=(momento.weekday() - 5) % 7 or 7)).replace(hour=8, minute=10, second=0, microsecond=0)
    for semanas in range(4, 0, -1):
        inicio = ultimo_sabado - timedelta(weeks=semanas - 1)
        _pedido(clientes[0], propietario, habitual, p, inicio, 'entregado')
    hoy = momento.replace(second=0, microsecond=0) - timedelta(minutes=40)
    _pedido(clientes[3], personal, [('ARR-E50', 1), ('ACE-V05', 2), ('LEC-E40', 48)], p, hoy, 'entregado')
    _pedido(general, personal, [('ACE-V01', 1)], p, hoy + timedelta(minutes=7), 'entregado')
    _pedido(clientes[2], personal, [('FID-T01', 2), ('ACE-V01', 1)], p, hoy + timedelta(minutes=10), 'verificado')
    _pedido(clientes[1], personal, [('ARR-S05', 1), ('ACE-V01', 1), ('LEC-E40', 3), ('SAL-B01', 1)], p,
            hoy + timedelta(minutes=19), 'en_consolidacion')
    _pedido(general, personal, [('AZU-B01', 2), ('FID-T01', 1), ('ATU-L17', 2)], p, hoy + timedelta(minutes=22), 'registrado')
    db.session.commit()
    click.echo('Clientes y pedidos de EJEMPLO creados (datos ficticios, no son de la tienda).')


def _pedido(cliente, usuario, lineas_cod, productos, creado, estado):
    lineas = [(productos[c], Decimal(q)) for c, q in lineas_cod]
    tipo, _ = clasificar(lineas)
    ped = Pedido(numero='T' + secrets.token_hex(5)[:11], cliente=cliente, id_usuario=usuario.id_usuario, tipo=tipo,
                 estado=estado, creado_en=creado)
    for prod, cant in lineas:
        ped.detalles.append(DetallePedido(producto=prod, cantidad=cant, precio_unitario=prod.precio_para(tipo),
                                          verificado=estado in ('verificado', 'entregado')))
    db.session.add(ped)
    db.session.flush()
    ped.numero = f'P-{creado.year}-{ped.id_pedido:05d}'
    eventos = [('pedido_registrado', creado)]
    if estado != 'registrado':
        ped.inicio_consolidacion_en = creado + timedelta(seconds=25)
        eventos.append(('consolidacion_iniciada', ped.inicio_consolidacion_en))
    if estado in ('verificado', 'entregado'):
        ped.verificado_en = ped.inicio_consolidacion_en + timedelta(minutes=4 if tipo == 'mayorista' else 1)
        eventos.append(('pedido_verificado', ped.verificado_en))
    if estado == 'entregado':
        ped.entregado_en = ped.verificado_en + timedelta(seconds=50)
        eventos.append(('pedido_entregado', ped.entregado_en))
    for tipo_ev, cuando in eventos:
        db.session.add(EventoBitacora(id_usuario=usuario.id_usuario, tipo_evento=tipo_ev, id_cliente=cliente.id_cliente,
                                      id_pedido=ped.id_pedido, ocurrido_en=cuando, detalle='EJEMPLO'))
    return ped
