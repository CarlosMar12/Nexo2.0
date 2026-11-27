# Paso 7 · Integración en `main.py` y comparación con ModeloReglas

## Qué se ha hecho
| Archivo | Cambio |
|---|---|
| `main.py` | `crear_fabrica_llm(registro_llm)`: si hay clave en `.env` crea el `ModeloLLM` bajo demanda; si no, `None`. Sigue arrancando con `ModeloReglas`. |
| `presentacion/chat_consola.py` | Nuevo `/modelo llm` (streaming en vivo, aviso de reintentos, tokens por respuesta) y `/stats` con resumen del LLM. |
| `servicios/comparador.py` | `Comparador`: 10 preguntas a varios agentes; guarda respuestas, tiempos, tokens y errores **en listas**. |
| `comparar_modelos.py` | Ejecuta la comparación ModeloReglas vs ModeloLLM y guarda `datos/comparacion.csv`. |
| `dominio/modelos.py` | `ultimo_uso` se reinicia al empezar cada petición (si falla no queda el uso de la anterior). |
| `persistencia/registro_uso_llm.py` | Propiedad `moneda` y función pública `texto_seguro_csv`. |
| Tests | `test_chat_llm.py` (8), `test_comparador.py` (5), `test_main_llm.py` (2). |

## Decisiones
- **El arranque no cambia:** sin clave, o sin escribir `/modelo llm`, NEXO funciona igual que antes (reglas, sin red).
- **Streaming en la presentación:** el chat pasa al modelo un `al_fragmento` que escribe «NEXO > » y cada trozo; el dominio sigue sin `print`.
  Si el streaming se corta a mitad, la línea se cierra y el error sale en línea nueva.
- **En este paso el LLM aún no usaba tus herramientas** (no había function calling); desde el [Paso 14](PASO_14.md) sí las usa, y la comparación enfrenta
  «reglas + herramientas» contra «LLM + las mismas herramientas».
- **Comparación justa:** cada pregunta empieza en conversación nueva; un error de un modelo (p. ej. un 429) se anota como `ERROR: ...`
  y no corta las demás. El LLM se mide sin streaming para tener el tiempo total.
- `/stats` suma una línea `🧠 LLM: peticiones · tokens · coste`.

## Cómo probarlo
```bash
pytest tests/presentacion/test_chat_llm.py tests/servicios/test_comparador.py tests/test_main_llm.py -v
pytest                                   # todo en verde (incluidos test_main y test_chat_consola de antes)

python main.py                           # sin clave: /modelo llm avisa de que falta LLM_API_KEY
# con .env con clave real:
python main.py
  tú > /modelo llm
  tú > Explica en una frase qué es un token
  tú > /stats
python comparar_modelos.py               # REAL: 10 preguntas a cada modelo
```

## Resultado esperado
Chat con LLM (la respuesta aparece poco a poco):
```
✔ Modelo cambiado a ModeloLLM (respuesta en streaming; usa herramientas y skills)
NEXO > Un token es un fragmento de texto (palabra o parte de ella) que el modelo procesa…
   🧮 28 tokens de entrada + 34 de salida
🧠 LLM: 1 peticiones · 28 tokens de entrada · 34 de salida · coste 0.000272 EUR
```
`comparar_modelos.py` imprime una tabla pregunta | respuesta reglas | respuesta LLM, la media de ms por modelo y
`datos/comparacion.csv`. Lo que deberías ver: las reglas aciertan las 7 primeras (rápidas, 0 tokens) y fallan en la 8 y la 9
(«No estoy seguro…»); el LLM responde todas pero más lento y gastando tokens; en las cuentas (preguntas 2 y 10) decide él si usa la calculadora (en este paso aún no la usaba y podía equivocarse).
Estos resultados son lo que necesitas para las 5 conclusiones del ejercicio 5.
