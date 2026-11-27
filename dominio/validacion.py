from dominio.excepciones import PeticionInvalida
from dominio.mensaje import Conversacion

TEMPERATURA_MIN = 0
TEMPERATURA_MAX = 2


# True si el mensaje es el resumen automático que crea Conversacion al compactar.
def _es_resumen(mensaje) -> bool:
    return mensaje.rol == "asistente" and mensaje.contenido.startswith(Conversacion.PREFIJO_RESUMEN)


# Comprueba la petición antes de enviarla al LLM; lanza PeticionInvalida si algo falla.
def validar_peticion(mensajes, max_tokens, temperature):
    if not mensajes:
        raise PeticionInvalida("La petición no tiene mensajes")
    for i, mensaje in enumerate(mensajes):
        if not mensaje.contenido.strip():
            raise PeticionInvalida(f"El mensaje {i + 1} ({mensaje.rol}) está vacío")

    # El resumen automático puede ir delante; lo que viene después debe empezar por el usuario.
    reales = [m for m in mensajes if not _es_resumen(m)]
    if not reales or reales[0].rol != "usuario":
        raise PeticionInvalida("El primer mensaje debe ser del rol 'usuario'")

    if isinstance(max_tokens, bool) or not isinstance(max_tokens, int) or max_tokens <= 0:
        raise PeticionInvalida(f"max_tokens debe ser un entero > 0 (recibido: {max_tokens!r})")

    if isinstance(temperature, bool) or not isinstance(temperature, (int, float)) \
            or not (TEMPERATURA_MIN <= temperature <= TEMPERATURA_MAX):
        raise PeticionInvalida(
            f"temperature debe estar entre {TEMPERATURA_MIN} y {TEMPERATURA_MAX} (recibido: {temperature!r})"
        )
