import csv
from datetime import datetime
from pathlib import Path

from dominio.excepciones import ErrorPersistencia
from dominio.uso import Tarifa


# Evita que Excel/Sheets ejecuten como fórmula un texto que empieza por = + - @.
def texto_seguro_csv(texto):
    return "'" + texto if texto[:1] in ("=", "+", "-", "@", "\t", "\r") else texto


class RegistroUsoLLM:
    """Registro CSV de los tokens y el coste de cada petición al LLM (separado de uso.csv, el de herramientas)."""

    COLUMNAS = ["fecha", "modelo", "pregunta", "tokens_entrada", "tokens_salida", "estimado", "coste"]

    # Guarda la ruta del CSV y la tarifa con la que se calcula el coste.
    def __init__(self, ruta="datos/uso_llm.csv", tarifa=None):
        self._ruta = Path(ruta)
        self._tarifa = tarifa or Tarifa()

    # Moneda de la tarifa (para mostrar el coste).
    @property
    def moneda(self):
        return self._tarifa.moneda

    # Añade una fila (y la cabecera si el archivo está vacío); devuelve el coste calculado.
    def registrar(self, modelo, pregunta, uso):
        coste = self._tarifa.coste(uso)
        try:
            self._ruta.parent.mkdir(parents=True, exist_ok=True)
            hay_cabecera = self._ruta.exists() and self._ruta.stat().st_size > 0
            with open(self._ruta, "a", newline="", encoding="utf-8") as f:
                escritor = csv.writer(f)
                if not hay_cabecera:
                    escritor.writerow(self.COLUMNAS)
                escritor.writerow([
                    datetime.now().isoformat(timespec="seconds"),
                    modelo,
                    texto_seguro_csv(pregunta),
                    uso.tokens_entrada,
                    uso.tokens_salida,
                    uso.estimado,
                    f"{coste:.6f}",
                ])
        except OSError as e:
            raise ErrorPersistencia(f"No se pudo escribir el registro de uso del LLM: {e}") from e
        return coste

    # Lee el CSV y suma peticiones, tokens y coste.
    def resumen(self) -> dict:
        resumen = {"peticiones": 0, "tokens_entrada": 0, "tokens_salida": 0, "coste": 0.0}
        if not self._ruta.exists():
            return resumen
        try:
            with open(self._ruta, "r", newline="", encoding="utf-8") as f:
                for fila in csv.DictReader(f):
                    resumen["peticiones"] += 1
                    resumen["tokens_entrada"] += int(fila["tokens_entrada"])
                    resumen["tokens_salida"] += int(fila["tokens_salida"])
                    resumen["coste"] += float(fila["coste"])
        except (OSError, UnicodeDecodeError, csv.Error, KeyError, ValueError) as e:
            raise ErrorPersistencia(f"No se pudo leer el registro de uso del LLM: {e}") from e
        resumen["coste"] = round(resumen["coste"], 6)
        return resumen
