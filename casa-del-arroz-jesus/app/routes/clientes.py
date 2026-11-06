"""Clientes: buscar (HU-02), registrar (HU-01), ficha e historial (HU-03), editar y eliminar datos."""
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from .auth import solo_propietario
from ..extensions import db
from ..models import Cliente, Pedido
from ..services import ReglaNegocioError
from ..services import clientes as srv
from ..services.bitacora import registrar

bp = Blueprint('clientes', __name__, url_prefix='/clientes')


def _cliente_o_404(id_cliente):
    cliente = db.session.get(Cliente, id_cliente)
    if cliente is None or cliente.es_cliente_general:
        abort(404)
    return cliente


@bp.route('/')
@login_required
def buscar():
    texto = request.args.get('q', '').strip()
    resultados = srv.buscar(texto) if texto else []
    return render_template('clientes/buscar.html', texto=texto, resultados=resultados,
                           minimo=srv.MIN_CARACTERES_BUSQUEDA, general=srv.cliente_general())


@bp.route('/nuevo', methods=['GET', 'POST'])
@login_required
def nuevo():
    datos, errores, duplicado = {'tipo': 'minorista'}, {}, None
    if request.method == 'GET' and request.args.get('q'):
        valor = request.args['q'].strip()
        datos['telefono' if valor.replace(' ', '').isdigit() else 'nombre'] = valor
    if request.method == 'POST':
        datos = request.form.to_dict()
        try:
            cliente = srv.registrar_cliente(current_user, datos)
        except ReglaNegocioError as e:
            errores, duplicado = e.datos.get('errores', {}), e.datos.get('duplicado')
        else:
            flash(f'Cliente registrado: {cliente.nombre} ({cliente.codigo}).', 'ok')
            if request.form.get('siguiente') == 'pedido':
                return redirect(url_for('pedidos.nuevo', cliente=cliente.id_cliente))
            return redirect(url_for('clientes.ficha', id_cliente=cliente.id_cliente))
    return render_template('clientes/formulario.html', datos=datos, errores=errores, duplicado=duplicado,
                           cliente=None), (422 if errores else 200)


@bp.route('/<int:id_cliente>')
@login_required
def ficha(id_cliente):
    cliente = _cliente_o_404(id_cliente)
    pedidos = (cliente.pedidos.filter(Pedido.estado != 'anulado')
               .order_by(Pedido.creado_en.desc()).limit(10).all())  # RF-03: últimos 10
    total_pedidos = cliente.pedidos.filter(Pedido.estado != 'anulado').count()
    if not cliente.eliminado_en:
        registrar('historial_abierto', current_user, cliente=cliente)  # RM-02 / IGC-04
        db.session.commit()
    habitual = pedidos[0] if pedidos else None
    promedio = (sum((p.total for p in pedidos[:5]), 0) / len(pedidos[:5])) if pedidos else 0
    return render_template('clientes/ficha.html', cliente=cliente, pedidos=pedidos, habitual=habitual,
                           total_pedidos=total_pedidos, promedio=promedio)


@bp.route('/<int:id_cliente>/editar', methods=['GET', 'POST'])
@login_required
def editar(id_cliente):
    cliente = _cliente_o_404(id_cliente)
    if cliente.eliminado_en:
        abort(404)
    datos = {c: getattr(cliente, c) or '' for c in ('nombre', 'telefono', 'documento', 'referencia', 'tipo')}
    errores, duplicado = {}, None
    if request.method == 'POST':
        datos = request.form.to_dict()
        try:
            srv.actualizar_cliente(current_user, cliente, datos)
        except ReglaNegocioError as e:
            errores, duplicado = e.datos.get('errores', {}), e.datos.get('duplicado')
        else:
            flash('Datos actualizados.', 'ok')
            return redirect(url_for('clientes.ficha', id_cliente=cliente.id_cliente))
    return render_template('clientes/formulario.html', datos=datos, errores=errores, duplicado=duplicado,
                           cliente=cliente), (422 if errores else 200)


@bp.route('/<int:id_cliente>/eliminar', methods=['POST'])
@solo_propietario
def eliminar(id_cliente):
    cliente = _cliente_o_404(id_cliente)
    try:
        srv.eliminar_datos_cliente(current_user, cliente)
    except ReglaNegocioError as e:
        flash(e.mensaje, 'error')
    else:
        flash(f'Se borraron los datos personales de {cliente.codigo}. Sus pedidos se conservan sin nombre.', 'ok')
    return redirect(url_for('clientes.buscar'))
