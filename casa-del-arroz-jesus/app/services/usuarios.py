"""Usuarios, autenticación con bloqueo (RF-14, RNF-06) y capacitación del personal (RNF-03)."""
import re
from datetime import timedelta

import bcrypt
from flask import current_app

from . import ReglaNegocioError
from .bitacora import registrar
from ..extensions import db
from ..models import ROLES, Capacitacion, Usuario, ahora

MENSAJE_INVALIDO = 'Usuario o contraseña incorrectos'
# Hash de relleno: se compara aunque el usuario no exista para no revelar qué usuarios existen
_HASH_RELLENO = bcrypt.hashpw(b'relleno', bcrypt.gensalt(rounds=12))


def autenticar(nombre_usuario, clave):
    """Devuelve (usuario, mensaje_error)."""
    nombre_usuario = (nombre_usuario or '').strip().lower()
    clave = clave or ''
    usuario = Usuario.query.filter_by(usuario=nombre_usuario).first()
    if usuario is None or not usuario.activo:
        bcrypt.checkpw(clave.encode('utf-8'), _HASH_RELLENO)
        return None, MENSAJE_INVALIDO

    momento = ahora()
    if usuario.bloqueado_hasta and usuario.bloqueado_hasta > momento:
        minutos = max(1, int((usuario.bloqueado_hasta - momento).total_seconds() // 60) + 1)
        return None, f'Cuenta bloqueada por intentos fallidos. Intente de nuevo en {minutos} minuto(s) o pida al propietario que la desbloquee.'

    if usuario.verificar_clave(clave):
        usuario.intentos_fallidos = 0
        usuario.bloqueado_hasta = None
        registrar('inicio_sesion', usuario, momento=momento)
        db.session.commit()
        return usuario, None

    usuario.intentos_fallidos = (usuario.intentos_fallidos or 0) + 1
    detalle = f'intento {usuario.intentos_fallidos}'
    mensaje = MENSAJE_INVALIDO
    if usuario.intentos_fallidos >= current_app.config['MAX_INTENTOS_FALLIDOS']:
        usuario.bloqueado_hasta = momento + timedelta(minutes=current_app.config['MINUTOS_BLOQUEO'])
        usuario.intentos_fallidos = 0
        detalle += ' · cuenta bloqueada'
        mensaje = (f'{MENSAJE_INVALIDO}. La cuenta quedó bloqueada {current_app.config["MINUTOS_BLOQUEO"]} minutos '
                   f'por seguridad.')
    registrar('acceso_fallido', usuario, momento=momento, detalle=detalle)
    db.session.commit()
    return None, mensaje


def cerrar_sesion(usuario):
    registrar('cierre_sesion', usuario)
    db.session.commit()


def validar_clave(clave):
    if len(clave or '') < 8:
        return 'La contraseña debe tener al menos 8 caracteres.'
    if not re.search(r'[A-Za-z]', clave) or not re.search(r'\d', clave):
        return 'La contraseña debe combinar letras y números.'
    return None


def crear_usuario(actor, nombre, nombre_usuario, clave, rol, registrar_evento=True):
    errores = {}
    nombre = re.sub(r'\s+', ' ', (nombre or '').strip())
    nombre_usuario = (nombre_usuario or '').strip().lower()
    if actor is not None and not actor.es_propietario:
        raise ReglaNegocioError('Solo el propietario puede crear usuarios.', codigo=403)
    if len(nombre) < 3:
        errores['nombre'] = 'Ingrese el nombre completo.'
    if not re.fullmatch(r'[a-z0-9._]{3,30}', nombre_usuario):
        errores['usuario'] = 'Use de 3 a 30 letras minúsculas, números, punto o guion bajo.'
    elif Usuario.query.filter_by(usuario=nombre_usuario).first() is not None:
        errores['usuario'] = 'Ese usuario ya existe.'
    error_clave = validar_clave(clave)
    if error_clave:
        errores['clave'] = error_clave
    if rol not in ROLES:
        errores['rol'] = 'Elija un rol.'
    if errores:
        raise ReglaNegocioError('Revise los datos marcados.', errores=errores)
    usuario = Usuario(nombre=nombre, usuario=nombre_usuario, rol=rol, activo=True, creado_en=ahora())
    usuario.fijar_clave(clave)
    db.session.add(usuario)
    db.session.flush()
    if registrar_evento and actor is not None:
        registrar('usuario_creado', actor, detalle=f'{usuario.usuario} ({usuario.rol})')
    db.session.commit()
    return usuario


def restablecer_clave(actor, usuario, clave_nueva):
    if not actor.es_propietario and actor.id_usuario != usuario.id_usuario:
        raise ReglaNegocioError('No tiene permiso para cambiar esta contraseña.', codigo=403)
    error = validar_clave(clave_nueva)
    if error:
        raise ReglaNegocioError(error, errores={'clave': error})
    usuario.fijar_clave(clave_nueva)
    usuario.intentos_fallidos = 0
    usuario.bloqueado_hasta = None
    db.session.commit()


def cambiar_activo(actor, usuario, activo):
    if not actor.es_propietario:
        raise ReglaNegocioError('Solo el propietario puede activar o desactivar usuarios.', codigo=403)
    if usuario.id_usuario == actor.id_usuario and not activo:
        raise ReglaNegocioError('No puede desactivar su propio usuario.')
    usuario.activo = bool(activo)
    if activo:
        usuario.bloqueado_hasta = None
        usuario.intentos_fallidos = 0
    db.session.commit()


def registrar_capacitacion(actor, id_usuario, fecha, duracion_min, tema, acta_ref=None):
    if not actor.es_propietario:
        raise ReglaNegocioError('Solo el propietario registra capacitaciones.', codigo=403)
    errores = {}
    usuario = db.session.get(Usuario, int(id_usuario)) if str(id_usuario).isdigit() else None
    if usuario is None:
        errores['id_usuario'] = 'Elija al trabajador.'
    try:
        duracion = int(duracion_min)
        if not 1 <= duracion <= 480:
            raise ValueError
    except (TypeError, ValueError):
        errores['duracion_min'] = 'La duración debe estar entre 1 y 480 minutos.'
        duracion = None
    tema = (tema or '').strip()
    if len(tema) < 3:
        errores['tema'] = 'Ingrese el tema de la capacitación.'
    if fecha is None:
        errores['fecha'] = 'Ingrese la fecha.'
    if errores:
        raise ReglaNegocioError('Revise los datos marcados.', errores=errores)
    cap = Capacitacion(id_usuario=usuario.id_usuario, fecha=fecha, duracion_min=duracion, tema=tema[:120],
                       acta_ref=(acta_ref or '').strip()[:30] or None)
    db.session.add(cap)
    registrar('capacitacion_registrada', actor, detalle=f'{usuario.usuario} · {duracion} min · {tema[:80]}')
    db.session.commit()
    return cap
