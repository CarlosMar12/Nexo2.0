import time

from dominio.excepciones import ErrorAgente


class Comparador:
    """Hace las mismas preguntas a varios agentes (cada uno con su modelo) y guarda lo que ocurre en listas."""

    PREGUNTAS = (
        "Hola, ¿quién eres?",
        "¿Cuánto es 12 x 8?",
        "Convierte 100 USD a EUR",
        "¿Cuánto tarda el envío de un pedido?",
        "¿Cómo puedo devolver un producto?",
        "¿Cuál es el horario de atención?",
        "¿Qué métodos de pago aceptáis?",
        "Explica en una frase qué es un token en un LLM",
        "Recomiéndame un portátil para programar",
        "¿Cuánto es 15 / 0?",
    )

    # Recibe un diccionario {nombre: Agente}.
    def __init__(self, agentes):
        self._agentes = dict(agentes)

    # Ejecuta todas las preguntas con todos los agentes; devuelve (preguntas, resultados por nombre).
    # Cada pregunta empieza en conversación nueva y un error de un modelo no corta la comparación.
    def ejecutar(self, preguntas=None):
        preguntas = list(preguntas or self.PREGUNTAS)
        resultados = {nombre: {"respuestas": [], "milisegundos": [], "tokens_entrada": [],
                               "tokens_salida": [], "errores": []} for nombre in self._agentes}
        for pregunta in preguntas:
            for nombre, agente in self._agentes.items():
                agente.nueva_conversacion()
                inicio = time.perf_counter()
                try:
                    texto, error = agente.procesar(pregunta), False
                except ErrorAgente as e:
                    texto, error = f"ERROR: {e}", True
                datos = resultados[nombre]
                datos["respuestas"].append(texto)
                datos["milisegundos"].append(round((time.perf_counter() - inicio) * 1000, 1))
                datos["errores"].append(error)
                uso = getattr(agente.modelo, "ultimo_uso", None)
                datos["tokens_entrada"].append(uso.tokens_entrada if uso else None)
                datos["tokens_salida"].append(uso.tokens_salida if uso else None)
        return preguntas, resultados
