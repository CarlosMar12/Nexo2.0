import math
from datetime import datetime
import re
import unicodedata

from dominio.excepciones import ArgumentosInvalidos


# Convierte un argumento en número (acepta coma decimal) o lanza ArgumentosInvalidos.
def _como_numero(valor, nombre):
    if valor is None:
        raise ArgumentosInvalidos(f"Falta el argumento '{nombre}'")
    try:
        numero = float(str(valor).replace(",", "."))
    except ValueError as e:
        raise ArgumentosInvalidos(f"'{nombre}' no es un número: {valor!r}") from e
    if not math.isfinite(numero):
        raise ArgumentosInvalidos(f"'{nombre}' no es un número válido: {valor!r}")
    return numero


# Muestra el número sin decimales si es entero (4.0 -> "4").
def _formatear(numero):
    if numero == int(numero):
        return str(int(numero))
    return str(round(numero, 10))


# Pasa el texto a minúsculas y le quita las tildes.
def _normalizar(texto):
    sin_tildes = unicodedata.normalize("NFD", texto.lower())
    return "".join(c for c in sin_tildes if unicodedata.category(c) != "Mn")


class Herramienta:
    """Clase base de todas las herramientas que puede usar el agente.

    `parametros` es el esquema JSON de los argumentos de `ejecutar()`: es lo que lee el modelo llm
    para saber qué datos tiene que enviar (function calling). Sin parámetros, la herramienta no recibe nada."""

    SIN_PARAMETROS = {"type": "object", "properties": {}}

    # Guarda el nombre, la descripción y el esquema JSON de los argumentos.
    def __init__(self, nombre, descripcion, parametros=None):
        self.nombre = nombre
        self.descripcion = descripcion
        self.parametros = parametros if parametros is not None else dict(self.SIN_PARAMETROS)

    # Descripción de la herramienta en el formato de function calling de la API (compatible con OpenAI).
    def esquema(self) -> dict:
        return {"type": "function",
                "function": {"name": self.nombre, "description": self.descripcion, "parameters": self.parametros}}

    # Método abstracto: cada herramienta hija lo implementa.
    def ejecutar(self, **kwargs) -> str:
        raise NotImplementedError("Cada herramienta debe implementar ejecutar()")

    # Texto con el que se muestra la herramienta en /herramientas.
    def __str__(self):
        return f"🔧 {self.nombre}: {self.descripcion}"


class Calculadora(Herramienta):
    OPERACIONES = ("+", "-", "*", "/")

    # Crea la calculadora con su nombre y descripción.
    def __init__(self):
        super().__init__("calculadora", "Operaciones aritméticas (+ - * /) entre dos números", {
            "type": "object",
            "properties": {
                "a": {"type": "number", "description": "Primer número"},
                "b": {"type": "number", "description": "Segundo número"},
                "operacion": {"type": "string", "enum": list(self.OPERACIONES), "description": "Operación a realizar"},
            },
            "required": ["a", "b", "operacion"],
        })

    # Hace la operación entre a y b y devuelve un texto como "2 + 3 = 5".
    def ejecutar(self, **kwargs) -> str:
        a = _como_numero(kwargs.get("a"), "a")
        b = _como_numero(kwargs.get("b"), "b")
        operacion = kwargs.get("operacion")
        if operacion not in self.OPERACIONES:
            raise ArgumentosInvalidos(
                f"Operación no válida: {operacion!r}. Usa una de: + - * /"
            )
        if operacion == "+":
            resultado = a + b
        elif operacion == "-":
            resultado = a - b
        elif operacion == "*":
            resultado = a * b
        else:
            if b == 0:
                raise ArgumentosInvalidos("No se puede dividir entre 0")
            resultado = a / b
        return f"{_formatear(a)} {operacion} {_formatear(b)} = {_formatear(resultado)}"


class ConversorMoneda(Herramienta):
    TASAS_A_EUR = {"EUR": 1.0, "USD": 0.92, "GBP": 1.17, "JPY": 0.0062}

    # Crea el conversor con su nombre y descripción.
    def __init__(self):
        monedas = list(self.TASAS_A_EUR)
        super().__init__("conversor_moneda", "Convierte cantidades entre EUR, USD, GBP y JPY", {
            "type": "object",
            "properties": {
                "cantidad": {"type": "number", "description": "Cantidad a convertir"},
                "origen": {"type": "string", "enum": monedas, "description": "Moneda de la cantidad"},
                "destino": {"type": "string", "enum": monedas, "description": "Moneda a la que convertir"},
            },
            "required": ["cantidad", "origen", "destino"],
        })

    # Convierte la cantidad de la moneda de origen a la de destino, pasando por euros.
    def ejecutar(self, **kwargs) -> str:
        cantidad = _como_numero(kwargs.get("cantidad"), "cantidad")
        monedas = []
        for campo in ("origen", "destino"):
            valor = kwargs.get(campo)
            if valor is None:
                raise ArgumentosInvalidos(f"Falta el argumento '{campo}'")
            moneda = str(valor).upper()
            if moneda not in self.TASAS_A_EUR:
                raise ArgumentosInvalidos(
                    f"Moneda no soportada: {valor!r}. Disponibles: {', '.join(self.TASAS_A_EUR)}"
                )
            monedas.append(moneda)
        origen, destino = monedas
        resultado = cantidad * self.TASAS_A_EUR[origen] / self.TASAS_A_EUR[destino]
        return f"{_formatear(cantidad)} {origen} = {resultado:.2f} {destino}"


class BuscadorFAQ(Herramienta):
    FAQ = {
        "envio envios enviar plazo dias tarda tardan": "Los envíos tardan 24-48 h en península y 3-5 días en islas.",
        "devolucion devoluciones devolver garantia": "Tienes 30 días para devolver el producto sin dar explicaciones.",
        "horario horarios atencion abierto": "Atendemos de lunes a viernes de 9:00 a 18:00.",
        "pago pagos pagar tarjeta bizum paypal": "Aceptamos tarjeta, Bizum y PayPal.",
    }

    # Crea el buscador con su nombre y descripción.
    def __init__(self):
        super().__init__("buscador_faq", "Busca la respuesta en las preguntas frecuentes de TechNova "
                         "(envíos, devoluciones, horario de atención y formas de pago)", {
            "type": "object",
            "properties": {"pregunta": {"type": "string", "description": "La pregunta del cliente, con sus palabras"}},
            "required": ["pregunta"],
        })

    # Devuelve la respuesta de la FAQ que más palabras comparte con la pregunta.
    def ejecutar(self, **kwargs) -> str:
        pregunta = kwargs.get("pregunta")
        if not isinstance(pregunta, str) or not pregunta.strip():
            raise ArgumentosInvalidos("Falta el argumento 'pregunta'")
        palabras = set(re.findall(r"\w+", _normalizar(pregunta)))
        mejor, mejor_puntos = None, 0
        for claves, respuesta in self.FAQ.items():
            puntos = len(palabras & set(claves.split()))
            if puntos > mejor_puntos:
                mejor, mejor_puntos = respuesta, puntos
        return mejor if mejor is not None else "No encontrado"


class Reloj(Herramienta):
    DIAS = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")
    MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
             "septiembre", "octubre", "noviembre", "diciembre")

    # `ahora` permite inyectar una hora falsa en los tests; por defecto usa el reloj y la zona horaria del equipo.
    def __init__(self, ahora=None):
        super().__init__("reloj", "Dice la hora y la fecha actuales")
        self._ahora = ahora or (lambda: datetime.now().astimezone())

    # Devuelve una frase completa, p. ej. "Son las 20:39 del viernes 27 de noviembre de 2026."
    def ejecutar(self, **kwargs) -> str:
        t = self._ahora()
        verbo = "Es la" if t.hour % 12 == 1 else "Son las"
        return f"{verbo} {t:%H:%M} del {self.DIAS[t.weekday()]} {t.day} de {self.MESES[t.month - 1]} de {t.year}."
