# Paso 6 · Registro de tokens y coste (`datos/uso_llm.csv`)

## Qué se ha hecho
| Archivo | Cambio |
|---|---|
| `dominio/uso.py` | `UsoLLM` (tokens de entrada/salida), `Tarifa` (precio por 1000 tokens) y `estimar_tokens`. |
| `persistencia/registro_uso_llm.py` | `RegistroUsoLLM`: escribe el CSV y calcula `resumen()` (peticiones, tokens, coste). |
| `dominio/modelos.py` | `ModeloLLM(..., registro_uso=..., pedir_uso=True)`; guarda `ultimo_uso` y `ultimo_error_registro`. |
| `probar_llm.py` | Muestra los tokens de la última petición y el acumulado. |
| Tests | `test_uso.py` (4), `test_registro_modelo.py` (10), `test_registro_uso_llm.py` (8). |

## Decisiones (y diferencias con la guía)
- **Archivo aparte:** `datos/uso_llm.csv`. `datos/uso.csv` ya registra herramientas con otras columnas; mezclarlos rompería `RegistroUso`.
- **Columnas:** `fecha, modelo, pregunta, tokens_entrada, tokens_salida, estimado, coste`.
- **Tokens reales, no palabras:** se usa el bloque `usage` de la API (en streaming se pide con `stream_options.include_usage`).
  Si el proveedor no lo da, se **estiman** (palabras × 1,3, igual que `Conversacion`) y la columna `estimado` vale `True`.
- **Pregunta registrada = la última del usuario** (la guía guardaba `mensajes[0]`, la primera de la conversación).
- **Coste:** `(entrada × precio_entrada + salida × precio_salida) / 1000`. Por defecto `Tarifa()` cobra **solo la salida a 0,008 €/1000**,
  que es la fórmula que aparece en tu guía (`tokens_out * 0.008 / 1000`). Para un coste real usa los precios de tu proveedor:
  `Tarifa(precio_entrada_1k=..., precio_salida_1k=...)`.
- **Un fallo al escribir el CSV no pierde la respuesta:** queda en `modelo.ultimo_error_registro`.
- Las preguntas que empiezan por `= + - @` se neutralizan con `'` para que Excel no las ejecute como fórmula.

## Cómo probarlo
```bash
pytest tests/dominio/test_uso.py tests/dominio/test_registro_modelo.py tests/persistencia/test_registro_uso_llm.py -v
pytest                                             # todo en verde
python probar_llm.py "¿Qué es un token?"           # REAL: genera datos/uso_llm.csv
python probar_llm.py "¿Y un embedding?"
cat datos/uso_llm.csv                              # dos filas con tokens y coste
```

## Resultado esperado
Tras las dos ejecuciones reales:
```
fecha,modelo,pregunta,tokens_entrada,tokens_salida,estimado,coste
2026-11-18T10:15:02,openai/gpt-oss-120b,¿Qué es un token?,28,61,False,0.000041
...
```
- `estimado=False` si tu proveedor informa del uso; `True` si lo calculó NEXO.
- `coste` = `tokens_salida × 0,008 / 1000` (p. ej. 61 tokens → 0,000488).
- La última línea que imprime `probar_llm.py` muestra `acumulado: {'peticiones': 2, ..., 'coste': ...}`, que debe coincidir con la suma del CSV.
