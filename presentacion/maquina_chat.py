"""Lógica de la animación del chat, sin Tkinter: estado del avatar y efecto «máquina de escribir»."""

REPOSO, PENSANDO, HABLANDO = "reposo", "pensando", "hablando"


class MaquinaChat:
    """Decide en qué estado está el avatar y cuánto texto se revela en cada fotograma.

    reposo -> (usuario envía) pensando -> (empieza a salir texto) hablando -> (se agota el texto) reposo
    """

    # velocidad = caracteres mínimos que se revelan por fotograma.
    def __init__(self, velocidad=2):
        self._velocidad = velocidad
        self.estado = REPOSO
        self._pendiente = ""      # texto recibido que aún no se ha mostrado
        self._turno_activo = False  # True desde que se envía la pregunta hasta que acaba la respuesta
        self._ha_hablado = False

    # True mientras haya un turno en marcha o texto por mostrar.
    @property
    def ocupado(self) -> bool:
        return self._turno_activo or bool(self._pendiente)

    # Empieza un turno: el avatar pasa a «pensando».
    def iniciar_turno(self):
        self._pendiente = ""
        self._turno_activo = True
        self._ha_hablado = False
        self.estado = PENSANDO

    # Añade texto recibido (un trozo del streaming o la respuesta completa).
    def recibir_texto(self, texto):
        self._pendiente += texto

    # Avisa de que ya no llegará más texto en este turno.
    def terminar_turno(self):
        self._turno_activo = False

    # Corta el turno (error): devuelve el texto que quedaba sin mostrar y vuelve a reposo.
    def vaciar(self) -> str:
        resto, self._pendiente = self._pendiente, ""
        self._turno_activo = False
        self.estado = REPOSO
        return resto

    # Un fotograma: devuelve los caracteres que toca mostrar ahora y actualiza el estado.
    # Si se acumula mucho texto va más deprisa para no quedarse atrás.
    def avanzar(self) -> str:
        if self._pendiente:
            n = max(self._velocidad, len(self._pendiente) // 15)
            salida, self._pendiente = self._pendiente[:n], self._pendiente[n:]
            self._ha_hablado = True
            self.estado = HABLANDO
            return salida
        if not self._turno_activo:
            self.estado = REPOSO
        elif not self._ha_hablado:
            self.estado = PENSANDO
        return ""
