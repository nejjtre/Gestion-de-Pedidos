"""Indicadores de la variable independiente (instrumentos IGC, IGP e IUS) calculados desde la bitácora.

La variable dependiente (tiempos de registro y de consolidación-despacho) se mide con CRONÓMETRO
(ADR-04). Las marcas del sistema (RM-01) solo sirven para verificar esa medición en una submuestra.
"""
from collections import defaultdict
from datetime import datetime, time, timedelta

from ..models import Cliente, EventoBitacora, Pedido, Usuario

# Franjas de observación definidas para el estudio (sábados y domingo por la mañana)
FRANJAS = [
    ('08:00–10:00', time(8, 0), time(10, 0)),
    ('16:00–18:00', time(16, 0), time(18, 0)),
    ('19:00–21:00', time(19, 0), time(21, 0)),
]


def _rango_dia(dia):
    inicio = datetime.combine(dia, time.min)
    return inicio, inicio + timedelta(days=1)


def calcular(dia):
    ini, fin = _rango_dia(dia)

    igc01 = Cliente.query.filter(Cliente.es_cliente_general.is_(False),
                                 Cliente.creado_en >= ini, Cliente.creado_en < fin).count()

    aperturas = EventoBitacora.query.filter(EventoBitacora.tipo_evento == 'historial_abierto',
                                            EventoBitacora.ocurrido_en >= ini, EventoBitacora.ocurrido_en < fin).all()
    igc04 = len({(e.id_cliente, int(e.ocurrido_en.timestamp() // 300)) for e in aperturas})

    pedidos_dia = Pedido.query.filter(Pedido.creado_en >= ini, Pedido.creado_en < fin).all()
    igc06 = sum(1 for p in pedidos_dia if p.id_pedido_origen is not None)
    registrados = sum(1 for p in pedidos_dia if p.estado != 'anulado')

    entregados = Pedido.query.filter(Pedido.estado == 'entregado',
                                     Pedido.entregado_en >= ini, Pedido.entregado_en < fin).all()
    franjas = []
    for etiqueta, h_ini, h_fin in FRANJAS:
        a, b = datetime.combine(dia, h_ini), datetime.combine(dia, h_fin)
        franjas.append({'franja': etiqueta, 'igp02': sum(1 for p in entregados if a <= p.entregado_en <= b)})

    consolidados = Pedido.query.filter(Pedido.inicio_consolidacion_en >= ini, Pedido.inicio_consolidacion_en < fin).all()
    por_tipo = {'minorista': 0, 'mayorista': 0}
    for p in consolidados:
        por_tipo[p.tipo] += 1

    # IUS-06: suma de intervalos < 10 min entre eventos consecutivos del mismo usuario
    eventos = (EventoBitacora.query.filter(EventoBitacora.ocurrido_en >= ini, EventoBitacora.ocurrido_en < fin)
               .order_by(EventoBitacora.id_usuario, EventoBitacora.ocurrido_en).all())
    segundos = defaultdict(float)
    anterior = {}
    for e in eventos:
        previo = anterior.get(e.id_usuario)
        if previo is not None:
            dif = (e.ocurrido_en - previo).total_seconds()
            if dif < 600:
                segundos[e.id_usuario] += dif
        anterior[e.id_usuario] = e.ocurrido_en
    nombres = {u.id_usuario: u.usuario for u in Usuario.query.all()}
    ius06 = [{'usuario': nombres.get(i, i), 'minutos': round(s / 60, 1)} for i, s in sorted(segundos.items())]

    # Verificación de O2 (no reemplaza al cronómetro)
    tiempos = defaultdict(list)
    for p in entregados:
        if p.inicio_consolidacion_en:
            tiempos[p.tipo].append((p.entregado_en - p.inicio_consolidacion_en).total_seconds() / 60)
    verificacion = {t: {'n': len(v), 'promedio_min': round(sum(v) / len(v), 2)} for t, v in tiempos.items() if v}

    return {
        'dia': dia, 'igc01': igc01, 'igc04': igc04, 'igc06': igc06,
        'pedidos_registrados': registrados, 'entregados': len(entregados),
        'franjas': franjas, 'consolidados': por_tipo, 'ius06': ius06, 'verificacion_o2': verificacion,
    }
