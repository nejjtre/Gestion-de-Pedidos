class ReglaNegocioError(Exception):
    """Error que se muestra tal cual al usuario (mensajes de los criterios de aceptación)."""

    def __init__(self, mensaje, codigo=400, **datos):
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.codigo = codigo
        self.datos = datos
