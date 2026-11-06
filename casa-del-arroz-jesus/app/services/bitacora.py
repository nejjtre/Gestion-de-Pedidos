"""Bitácora de eventos (RM-02): usuario, acción, cliente o pedido, fecha y hora."""
from ..extensions import db
from ..models import EventoBitacora, ahora


def registrar(tipo, usuario, cliente=None, pedido=None, detalle=None, momento=None):
    """Agrega un evento a la sesión de base de datos (se guarda con el commit de la operación)."""
    evento = EventoBitacora(
        id_usuario=usuario.id_usuario if hasattr(usuario, 'id_usuario') else usuario,
        tipo_evento=tipo,
        id_cliente=cliente.id_cliente if cliente is not None else None,
        id_pedido=pedido.id_pedido if pedido is not None else None,
        ocurrido_en=momento or ahora(),
        detalle=(detalle or '')[:255] or None,
    )
    db.session.add(evento)
    return evento
