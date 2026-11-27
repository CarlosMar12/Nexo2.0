class ErrorAgente(Exception):
    """Excepción base de NEXO."""


class HerramientaNoEncontrada(ErrorAgente):
    """El modelo ha pedido una herramienta que el agente no tiene."""


class ArgumentosInvalidos(ErrorAgente):
    """Los argumentos recibidos por una herramienta no son válidos."""


class LimiteContextoSuperado(ErrorAgente):
    """La conversación supera el límite de tokens permitido."""


class ErrorPersistencia(ErrorAgente):
    """Fallo al guardar o leer datos en disco (JSON/CSV)."""


class ErrorConfiguracion(ErrorAgente):
    """Falta o es inválida la configuración (por ejemplo, la clave de la API)."""


class FaltaClave(ErrorConfiguracion):
    """No hay clave de API en .env (sin ella el modelo llm no está disponible, pero NEXO sí funciona)."""


class PeticionInvalida(ErrorAgente):
    """La petición al LLM no es válida (mensajes, max_tokens o temperature)."""


class ErrorProveedor(ErrorAgente):
    """La API del LLM devolvió un error (código HTTP) o una respuesta ilegible."""

    # Guarda el código HTTP (None si no hubo respuesta, p. ej. un corte de red).
    # `reintentable` fuerza True/False; si es None se decide por el código.
    def __init__(self, mensaje, status_code=None, reintentable=None):
        super().__init__(mensaje)
        self.status_code = status_code
        self._reintentable = reintentable

    # True si merece la pena reintentar: sin respuesta (red), 429 (límite) o 5xx (fallo del servidor).
    @property
    def reintentable(self) -> bool:
        if self._reintentable is not None:
            return self._reintentable
        return self.status_code is None or self.status_code == 429 or self.status_code >= 500
