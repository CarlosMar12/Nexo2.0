"""Compara ModeloReglas y ModeloLLM con 10 preguntas (usa tu clave real): python comparar_modelos.py"""
import csv
import sys

from configuracion import Configuracion
from dominio.excepciones import ErrorAgente
from dominio.herramientas import BuscadorFAQ, Calculadora, ConversorMoneda, Reloj
from dominio.modelos import ModeloLLM, ModeloReglas
from rutas import DATOS
from persistencia.registro_uso_llm import RegistroUsoLLM, texto_seguro_csv
from servicios.agente import Agente
from servicios.instrucciones import construir_instrucciones
from servicios.comparador import Comparador

SALIDA = DATOS / "comparacion.csv"


# Una línea de la tabla: pregunta y la respuesta de cada modelo, recortadas para que quepan.
def _recortar(texto, n=58):
    texto = " ".join(str(texto).split())
    return texto if len(texto) <= n else texto[: n - 1] + "…"


if __name__ == "__main__":
    try:
        cfg = Configuracion.cargar()
    except ErrorAgente as e:
        sys.exit(f"ERROR ({type(e).__name__}): {e}")

    # Los dos agentes tienen las MISMAS herramientas: el LLM decide por sí mismo cuándo usarlas (function calling).
    # Con LLM_HERRAMIENTAS=no en .env el LLM responde solo con texto.
    herramientas = [Calculadora(), ConversorMoneda(), BuscadorFAQ(), Reloj()]
    registro_llm = RegistroUsoLLM(DATOS / "uso_llm.csv", cfg.tarifa())
    llm = ModeloLLM(cfg.api_key, cfg.url, cfg.modelo, **cfg.opciones_modelo(), registro_uso=registro_llm,  # sin streaming: se mide el total
                    instrucciones=construir_instrucciones() if cfg.herramientas else None)
    comparador = Comparador({"reglas": Agente(ModeloReglas(), herramientas),
                             "llm": Agente(llm, herramientas, max_iteraciones=6)})
    preguntas, res = comparador.ejecutar()

    print(f"{'#':>2} {'Pregunta':<40} | {'Reglas':<58} | LLM")
    for i, p in enumerate(preguntas):
        print(f"{i + 1:>2} {_recortar(p, 40):<40} | {_recortar(res['reglas']['respuestas'][i]):<58} | "
              f"{_recortar(res['llm']['respuestas'][i])}")

    guardado = True
    try:
        SALIDA.parent.mkdir(parents=True, exist_ok=True)
        with open(SALIDA, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["pregunta", "respuesta_reglas", "ms_reglas", "respuesta_llm", "ms_llm",
                        "tokens_entrada_llm", "tokens_salida_llm", "error_reglas", "error_llm"])
            for i, p in enumerate(preguntas):
                r, l = res["reglas"], res["llm"]
                w.writerow([p, texto_seguro_csv(r["respuestas"][i]), r["milisegundos"][i],
                            texto_seguro_csv(l["respuestas"][i]), l["milisegundos"][i],
                            l["tokens_entrada"][i], l["tokens_salida"][i], r["errores"][i], l["errores"][i]])
    except OSError as e:  # la comparación ya se hizo (y gastó tokens): no la perdemos por no poder escribir el CSV
        guardado = False
        print(f"\n⚠ No se pudo guardar {SALIDA}: {e}\n  Comprueba que tienes permiso de escritura en la carpeta del proyecto.")

    for nombre, d in res.items():
        media = sum(d["milisegundos"]) / len(d["milisegundos"])
        print(f"\n{nombre}: {media:.1f} ms de media · {sum(d['errores'])} errores de {len(preguntas)}")
    print(f"LLM acumulado (uso_llm.csv): {registro_llm.resumen()}")
    if guardado:
        print(f"Detalle guardado en {SALIDA}")
