"""Productos y precios (HU-09, RF-11). Ver: todos. Registrar y cambiar precios: solo propietario (RN-04)."""
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from .auth import solo_propietario
from ..extensions import db
from ..models import CATEGORIAS, Producto
from ..services import ReglaNegocioError
from ..services import productos as srv

bp = Blueprint('productos', __name__, url_prefix='/productos')


@bp.route('/')
@login_required
def lista():
    categoria = request.args.get('categoria') or None
    texto = request.args.get('q', '')
    ver_inactivos = current_user.es_propietario and request.args.get('inactivos') == '1'
    productos = srv.buscar(texto, categoria, solo_activos=not ver_inactivos, limite=1000)
    return render_template('productos/lista.html', productos=productos, categorias=CATEGORIAS,
                           categoria=categoria, texto=texto, ver_inactivos=ver_inactivos)


@bp.route('/nuevo', methods=['GET', 'POST'])
@solo_propietario
def nuevo():
    datos, errores = {'ubicacion': 'mostrador', 'categoria': 'Abarrotes'}, {}
    if request.method == 'POST':
        datos = request.form.to_dict()
        try:
            producto = srv.guardar(current_user, datos)
        except ReglaNegocioError as e:
            errores = e.datos.get('errores', {})
        else:
            flash(f'Producto registrado: {producto.nombre}.', 'ok')
            return redirect(url_for('productos.lista'))
    return render_template('productos/formulario.html', datos=datos, errores=errores, producto=None,
                           categorias=CATEGORIAS), (422 if errores else 200)


@bp.route('/<int:id_producto>/editar', methods=['GET', 'POST'])
@solo_propietario
def editar(id_producto):
    producto = db.session.get(Producto, id_producto) or abort(404)
    datos = {c: getattr(producto, c) for c in ('codigo', 'nombre', 'categoria', 'unidad_venta', 'ubicacion',
                                                'es_saco', 'precio_minorista', 'precio_mayorista')}
    errores = {}
    if request.method == 'POST':
        datos = request.form.to_dict()
        try:
            srv.guardar(current_user, datos, producto)
        except ReglaNegocioError as e:
            errores = e.datos.get('errores', {})
        else:
            flash('Cambios guardados. El cambio de precio quedó en la bitácora.', 'ok')
            return redirect(url_for('productos.lista'))
    return render_template('productos/formulario.html', datos=datos, errores=errores, producto=producto,
                           categorias=CATEGORIAS), (422 if errores else 200)


@bp.route('/<int:id_producto>/estado', methods=['POST'])
@solo_propietario
def estado(id_producto):
    producto = db.session.get(Producto, id_producto) or abort(404)
    activo = request.form.get('activo') == '1'
    srv.cambiar_estado(current_user, producto, activo)
    flash(f'{producto.nombre}: {"disponible" if activo else "no disponible"}.', 'ok')
    return redirect(url_for('productos.lista', inactivos='1' if not activo else None))
