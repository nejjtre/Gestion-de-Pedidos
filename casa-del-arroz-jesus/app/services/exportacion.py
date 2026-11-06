"""Exportación de la bitácora y de los pedidos (RM-03) y reporte de ventas (RF-12).

Las exportaciones para el estudio no llevan datos personales: el cliente aparece solo con su código
(C-0042). El reporte de ventas es de uso interno del propietario y sí muestra el nombre.
"""
import csv
import io
from datetime import datetime, time, timedelta

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from . import ReglaNegocioError
from .bitacora import registrar
from .reglas import redondear
from ..extensions import db
from ..models import ETIQUETA_ESTADO, EventoBitacora, Pedido

XLSX_MIME = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'


def _rango(desde, hasta):
    if desde is None or hasta is None:
        raise ReglaNegocioError('Ingrese las fechas del periodo.')
    if hasta < desde:
        raise ReglaNegocioError('La fecha final no puede ser anterior a la inicial.')
    return datetime.combine(desde, time.min), datetime.combine(hasta, time.min) + timedelta(days=1)


def _fmt(dt):
    return dt.strftime('%Y-%m-%d %H:%M:%S.') + f'{dt.microsecond // 1000:03d}' if dt else ''


def filas_bitacora(desde, hasta, tipo=None):
    ini, fin = _rango(desde, hasta)
    consulta = EventoBitacora.query.filter(EventoBitacora.ocurrido_en >= ini, EventoBitacora.ocurrido_en < fin)
    if tipo:
        consulta = consulta.filter(EventoBitacora.tipo_evento == tipo)
    cabecera = ['id_evento', 'fecha_hora', 'usuario', 'rol', 'tipo_evento', 'cliente', 'pedido', 'detalle']
    filas = [[e.id_evento, _fmt(e.ocurrido_en), e.usuario.usuario, e.usuario.rol, e.tipo_evento,
              e.cliente.codigo if e.cliente else '', e.pedido.numero if e.pedido else '', e.detalle or '']
             for e in consulta.order_by(EventoBitacora.ocurrido_en, EventoBitacora.id_evento).all()]
    return cabecera, filas


def filas_pedidos(desde, hasta):
    ini, fin = _rango(desde, hasta)
    pedidos = (Pedido.query.filter(Pedido.creado_en >= ini, Pedido.creado_en < fin)
               .order_by(Pedido.creado_en).all())
    cabecera = ['numero', 'cliente', 'tipo', 'estado', 'productos', 'unidades', 'total', 'repetido_de', 'usuario',
                'creado_en', 'inicio_consolidacion_en', 'verificado_en', 'entregado_en',
                'min_consolidacion_despacho_sistema', 'con_faltantes']
    filas = []
    for p in pedidos:
        minutos = ''
        if p.entregado_en and p.inicio_consolidacion_en:
            minutos = round((p.entregado_en - p.inicio_consolidacion_en).total_seconds() / 60, 2)
        filas.append([p.numero, 'Cliente general' if p.cliente.es_cliente_general else p.cliente.codigo,
                      p.tipo, ETIQUETA_ESTADO[p.estado], len(p.detalles), float(p.unidades), float(redondear(p.total)),
                      p.origen.numero if p.origen else '', p.usuario.usuario,
                      _fmt(p.creado_en), _fmt(p.inicio_consolidacion_en), _fmt(p.verificado_en), _fmt(p.entregado_en),
                      minutos, 'sí' if p.con_faltantes else 'no'])
    return cabecera, filas


def _csv(cabecera, filas):
    salida = io.StringIO()
    escritor = csv.writer(salida, delimiter=';', lineterminator='\r\n')  # ';' para Excel en español
    escritor.writerow(cabecera)
    escritor.writerows(filas)
    return ('﻿' + salida.getvalue()).encode('utf-8')  # BOM: Excel reconoce las tildes


def _xlsx(hojas):
    libro = Workbook()
    libro.remove(libro.active)
    for titulo, cabecera, filas in hojas:
        hoja = libro.create_sheet(titulo[:31])
        hoja.append(cabecera)
        for fila in filas:
            hoja.append(fila)
        for celda in hoja[1]:
            celda.font = Font(bold=True, color='FFFFFF')
            celda.fill = PatternFill('solid', fgColor='9A3412')
            celda.alignment = Alignment(vertical='center')
        hoja.freeze_panes = 'A2'
        for i, col in enumerate(cabecera, start=1):
            ancho = max([len(str(col))] + [len(str(f[i - 1])) for f in filas[:300]])
            hoja.column_dimensions[get_column_letter(i)].width = min(60, max(10, ancho + 2))
    salida = io.BytesIO()
    libro.save(salida)
    return salida.getvalue()


def exportar(usuario, conjunto, desde, hasta, formato, tipo_evento=None):
    """Devuelve (contenido, nombre_archivo, mimetype, n_filas). Sin filas -> 'Sin registros en el periodo'."""
    if not usuario.es_propietario:
        raise ReglaNegocioError('Solo el propietario puede exportar.', codigo=403)
    formato = (formato or 'csv').lower()
    if formato not in ('csv', 'xlsx'):
        raise ReglaNegocioError('Elija CSV o XLSX.')
    if conjunto == 'pedidos':
        cabecera, filas = filas_pedidos(desde, hasta)
    elif conjunto == 'bitacora':
        cabecera, filas = filas_bitacora(desde, hasta, tipo_evento)
    else:
        raise ReglaNegocioError('Elija qué exportar: bitácora o pedidos.')
    if not filas:
        raise ReglaNegocioError('Sin registros en el periodo.', codigo=404)
    nombre = f'{conjunto}_{desde:%Y-%m-%d}_a_{hasta:%Y-%m-%d}.{formato}'
    if formato == 'csv':
        contenido, mime = _csv(cabecera, filas), 'text/csv; charset=utf-8'
    else:
        contenido, mime = _xlsx([(conjunto.capitalize(), cabecera, filas)]), XLSX_MIME
    registrar('exportacion', usuario, detalle=f'{nombre} · {len(filas)} filas · sin datos personales')
    db.session.commit()
    return contenido, nombre, mime, len(filas)


def ventas_por_cliente(dia):
    """RF-12: ventas del día agrupadas por cliente (pedidos no anulados)."""
    ini, fin = datetime.combine(dia, time.min), datetime.combine(dia, time.min) + timedelta(days=1)
    pedidos = Pedido.query.filter(Pedido.creado_en >= ini, Pedido.creado_en < fin, Pedido.estado != 'anulado').all()
    resumen = {}
    for p in pedidos:
        fila = resumen.setdefault(p.id_cliente, {'cliente': p.cliente, 'pedidos': 0, 'mayoristas': 0, 'total': 0})
        fila['pedidos'] += 1
        fila['mayoristas'] += 1 if p.tipo == 'mayorista' else 0
        fila['total'] += redondear(p.total)
    filas = sorted(resumen.values(), key=lambda f: f['total'], reverse=True)
    return filas, sum((f['total'] for f in filas), 0), len(pedidos)


def ventas_xlsx(usuario, dia):
    if not usuario.es_propietario:
        raise ReglaNegocioError('Solo el propietario puede descargar el reporte.', codigo=403)
    filas, total, n = ventas_por_cliente(dia)
    if not filas:
        raise ReglaNegocioError('Sin ventas registradas ese día.', codigo=404)
    cabecera = ['codigo', 'cliente', 'tipo_cliente', 'pedidos', 'pedidos_mayoristas', 'total_soles']
    datos = [[f['cliente'].codigo, f['cliente'].nombre, f['cliente'].tipo, f['pedidos'], f['mayoristas'],
              float(f['total'])] for f in filas]
    datos.append(['', 'TOTAL DEL DÍA', '', n, sum(f['mayoristas'] for f in filas), float(total)])
    registrar('exportacion', usuario, detalle=f'ventas_{dia:%Y-%m-%d}.xlsx · {len(filas)} clientes')
    db.session.commit()
    return _xlsx([(f'Ventas {dia:%d-%m-%Y}', cabecera, datos)]), f'ventas_{dia:%Y-%m-%d}.xlsx'
