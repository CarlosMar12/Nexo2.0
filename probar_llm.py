"""Prueba manual (usa tu clave real).

  python probar_llm.py "¿Qué es un token?"                 -> con streaming (se va escribiendo)
  python probar_llm.py --sin-stream "¿Qué es un token?"    -> espera y muestra todo de golpe
"""
import sys

from configuracion import Configuracion
from dominio.excepciones import ErrorAgente
from dominio.mensaje import Conversacion, Mensaje
from dominio.modelos import ModeloLLM
from rutas import DATOS
from persistencia.registro_uso_llm import RegistroUsoLLM

if __name__ == "__main__":
    args = sys.argv[1:]
    con_stream = "--sin-stream" not in args
    pregunta = " ".join(a for a in args if a != "--sin-stream") or "Explica en dos frases qué es un token en un LLM."
    try:
        cfg = Configuracion.cargar()
        registro = RegistroUsoLLM(DATOS / "uso_llm.csv", cfg.tarifa())
        modelo = ModeloLLM(
            cfg.api_key, cfg.url, cfg.modelo, **cfg.opciones_modelo(),
            al_fragmento=(lambda t: print(t, end="", flush=True)) if con_stream else None,
            registro_uso=registro,
            al_reintentar=lambda n, e: print(f"\n[reintento tras el intento {n}: {e}]", file=sys.stderr),
        )
        conversacion = Conversacion()
        conversacion.agregar(Mensaje("usuario", pregunta))
        respuesta = modelo.responder(conversacion, [])
        print() if con_stream else print(respuesta.texto)
        uso = modelo.ultimo_uso
        print(f"[tokens: {uso.tokens_entrada} entrada + {uso.tokens_salida} salida"
              f"{' (estimados)' if uso.estimado else ''} | acumulado: {registro.resumen()}]")
        if modelo.ultimo_error_registro:
            print(f"[aviso: {modelo.ultimo_error_registro}]")
    except ErrorAgente as e:
        print(f"\nERROR ({type(e).__name__}): {e}")
