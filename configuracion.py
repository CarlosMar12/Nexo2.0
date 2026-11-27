"""Lee la configuración del LLM desde variables de entorno (.env). Nunca imprime la clave."""
import os

from dotenv import load_dotenv

from dominio.excepciones import ErrorConfiguracion, FaltaClave
from dominio.modelos import ModeloLLM
from dominio.uso import Tarifa


class Configuracion:
    """Datos para conectar con el proveedor del LLM (por defecto Groq con openai/gpt-oss-120b)."""

    URL_POR_DEFECTO = "https://api.groq.com/openai/v1/chat/completions"
    MODELO_POR_DEFECTO = "openai/gpt-oss-120b"
    # gpt-oss piensa antes de responder y ese pensamiento cuenta como salida: 150 tokens no bastan.
    MAX_TOKENS_POR_DEFECTO = 1024
    CAMPO_LIMITE_POR_DEFECTO = "max_completion_tokens"  # el nombre que documenta Groq (max_tokens está obsoleto)
    SI = ("si", "sí", "true", "1", "on", "yes")
    NO = ("no", "false", "0", "off")
    MARCADOR = "pon_aqui_tu_clave"  # valor de .env.example: no es una clave real

    # Guarda clave, URL, modelo y los ajustes opcionales (todos con valor por defecto).
    def __init__(self, api_key, url, modelo, max_tokens=MAX_TOKENS_POR_DEFECTO, reasoning_effort=None,
                 campo_limite=CAMPO_LIMITE_POR_DEFECTO, precio_entrada_1k=None, precio_salida_1k=None,
                 moneda=None, herramientas=True):
        self.api_key = api_key
        self.url = url
        self.modelo = modelo
        self.max_tokens = max_tokens
        self.reasoning_effort = reasoning_effort
        self.campo_limite = campo_limite
        self.precio_entrada_1k = precio_entrada_1k
        self.precio_salida_1k = precio_salida_1k
        self.moneda = moneda
        self.herramientas = herramientas  # False: el modelo llm no recibe herramientas ni skills (chat simple)

    # Clave enmascarada para poder mostrarla sin filtrarla (gsk_...abcd).
    def clave_enmascarada(self) -> str:
        return f"{self.api_key[:3]}...{self.api_key[-4:]}"

    # Argumentos opcionales de ModeloLLM que vienen de la configuración (se usan con **).
    def opciones_modelo(self) -> dict:
        return {"max_tokens": self.max_tokens, "reasoning_effort": self.reasoning_effort,
                "campo_limite": self.campo_limite, "usar_herramientas": self.herramientas}

    # Tarifa con los precios del .env; lo que no se indique usa el valor por defecto de Tarifa.
    def tarifa(self) -> Tarifa:
        base = Tarifa()
        return Tarifa(
            precio_entrada_1k=base.precio_entrada_1k if self.precio_entrada_1k is None else self.precio_entrada_1k,
            precio_salida_1k=base.precio_salida_1k if self.precio_salida_1k is None else self.precio_salida_1k,
            moneda=self.moneda or base.moneda,
        )

    # Texto de una variable de entorno (None si no existe o está vacía).
    @staticmethod
    def _texto(nombre):
        return (os.getenv(nombre) or "").strip() or None

    # Variable numérica opcional: None si no existe; ErrorConfiguracion si no es un número válido.
    @classmethod
    def _numero(cls, nombre, tipo, minimo):
        valor = cls._texto(nombre)
        if valor is None:
            return None
        try:
            numero = tipo(valor.replace(",", ".") if tipo is float else valor)
        except ValueError:
            raise ErrorConfiguracion(f"{nombre} debe ser un número (recibido: {valor!r})") from None
        if numero < minimo:
            raise ErrorConfiguracion(f"{nombre} debe ser como mínimo {minimo} (recibido: {valor})")
        return numero

    # LLM_HERRAMIENTAS: si/no (vacío = sí). Cualquier otra cosa es un error para que no pase desapercibida.
    @classmethod
    def _herramientas(cls):
        valor = cls._texto("LLM_HERRAMIENTAS")
        if valor is None or valor.lower() in cls.SI:
            return True
        if valor.lower() in cls.NO:
            return False
        raise ErrorConfiguracion(f"LLM_HERRAMIENTAS debe ser si o no (recibido: {valor!r})")

    # Carga el .env (si existe) y devuelve la configuración.
    # Lanza FaltaClave si no hay clave y ErrorConfiguracion si algún valor es inválido.
    @classmethod
    def cargar(cls):
        load_dotenv()
        clave = (os.getenv("LLM_API_KEY") or "").strip()
        if not clave or clave == cls.MARCADOR:
            raise FaltaClave("Falta LLM_API_KEY. Copia .env.example como .env y escribe tu clave.")
        if len(clave) < 8:
            raise ErrorConfiguracion("LLM_API_KEY parece demasiado corta para ser válida.")

        esfuerzo = cls._texto("LLM_REASONING_EFFORT")
        if esfuerzo is not None:
            esfuerzo = esfuerzo.lower()
            if esfuerzo not in ModeloLLM.ESFUERZOS:
                raise ErrorConfiguracion(
                    f"LLM_REASONING_EFFORT debe ser low, medium o high (recibido: {esfuerzo!r}). "
                    "Déjalo vacío si tu modelo no es de razonamiento."
                )
        campo = cls._texto("LLM_CAMPO_LIMITE") or cls.CAMPO_LIMITE_POR_DEFECTO
        if campo not in ModeloLLM.CAMPOS_LIMITE:
            raise ErrorConfiguracion(f"LLM_CAMPO_LIMITE debe ser max_tokens o max_completion_tokens (recibido: {campo!r})")

        return cls(
            clave,
            cls._texto("LLM_API_URL") or cls.URL_POR_DEFECTO,
            cls._texto("LLM_MODELO") or cls.MODELO_POR_DEFECTO,
            max_tokens=cls._numero("LLM_MAX_TOKENS", int, 1) or cls.MAX_TOKENS_POR_DEFECTO,
            reasoning_effort=esfuerzo,
            campo_limite=campo,
            precio_entrada_1k=cls._numero("LLM_PRECIO_ENTRADA_1K", float, 0),
            precio_salida_1k=cls._numero("LLM_PRECIO_SALIDA_1K", float, 0),
            moneda=(cls._texto("LLM_MONEDA") or "").upper() or None,
            herramientas=cls._herramientas(),
        )


# Máximo de tokens (estimados) que guarda una conversación: variable NEXO_LIMITE_CONVERSACION del .env.
# Con function calling las instrucciones de una skill (~150 tokens) también ocupan sitio, por eso el valor por defecto es holgado.
LIMITE_CONVERSACION_POR_DEFECTO = 2000


def limite_conversacion():
    load_dotenv()
    valor = (os.getenv("NEXO_LIMITE_CONVERSACION") or "").strip()
    if not valor:
        return LIMITE_CONVERSACION_POR_DEFECTO
    try:
        limite = int(valor)
    except ValueError:
        raise ErrorConfiguracion(f"NEXO_LIMITE_CONVERSACION debe ser un número entero (recibido: {valor!r})") from None
    if limite < 100:
        raise ErrorConfiguracion(f"NEXO_LIMITE_CONVERSACION debe ser como mínimo 100 (recibido: {valor})")
    return limite


# Comprobación manual del Paso 1: python configuracion.py
if __name__ == "__main__":
    try:
        c = Configuracion.cargar()
        print(f"OK -> clave {c.clave_enmascarada()} | modelo {c.modelo} | url {c.url}")
        print(f"      max_tokens {c.max_tokens} | reasoning_effort {c.reasoning_effort or '(no se envía)'}")
        print(f"      herramientas y skills: {'sí' if c.herramientas else 'no'}")
    except ErrorConfiguracion as e:
        print(f"ERROR de configuración: {e}")
