import math
from dataclasses import dataclass


# Estima los tokens de un texto con la misma regla que Conversacion: nº de palabras × 1,3.
def estimar_tokens(texto) -> int:
    return math.ceil(len(texto.split()) * 1.3)


@dataclass(frozen=True)
class UsoLLM:
    """Tokens gastados en una petición. `estimado` es True si el proveedor no los informó y se calcularon."""

    tokens_entrada: int
    tokens_salida: int
    estimado: bool = False

    @property
    def total(self) -> int:
        return self.tokens_entrada + self.tokens_salida


@dataclass(frozen=True)
class Tarifa:
    """Precio por cada 1000 tokens. Por defecto solo cobra la salida a 0,008 € (fórmula del material);
    pon los precios reales de tu proveedor para un coste fiel."""

    precio_entrada_1k: float = 0.0
    precio_salida_1k: float = 0.008
    moneda: str = "EUR"

    # Coste de un uso: entrada y salida por su precio cada una.
    def coste(self, uso: UsoLLM) -> float:
        return round((uso.tokens_entrada * self.precio_entrada_1k
                      + uso.tokens_salida * self.precio_salida_1k) / 1000, 6)
