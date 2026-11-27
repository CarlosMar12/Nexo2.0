# Paso 5 · Streaming real (SSE)

## Qué se ha hecho
| Archivo | Cambio |
|---|---|
| `dominio/modelos.py` | `ModeloLLM(..., al_fragmento=función)` activa el streaming: añade `"stream": true`, lee las líneas SSE y entrega cada trozo. |
| `dominio/excepciones.py` | `ErrorProveedor(..., reintentable=None)` permite forzar si se reintenta o no. |
| `probar_llm.py` | Ahora escribe la respuesta en vivo (o `--sin-stream`). |
| `tests/dominio/test_streaming.py` | 12 pruebas con un servidor SSE falso. |

## Diferencias con la guía original
- **No hay `print` en el dominio** (lo prohíbe `test_arquitectura.py`): el modelo llama a `al_fragmento(texto)` y quien
  lo construye decide qué hacer (la consola imprimirá en el Paso 7).
- **Streaming de verdad:** `httpx.post` descarga todo antes de devolver nada; aquí se usa `cliente.stream(...)` + `iter_lines()`.
- **SSE bien leído:** cada línea es `data: {json}` y termina con `data: [DONE]`; la guía hacía `json.loads` de la línea
  entera y habría fallado. Se ignoran líneas vacías, comentarios (`:`), el trozo inicial con solo el rol y el final con
  `choices: []`.
- **Reintentos coherentes:** se reintenta si el fallo ocurre al abrir la conexión (429, 5xx, red) o antes de recibir texto.
  Si se corta **a mitad** de la respuesta NO se reintenta, para no repetir trozos que el usuario ya vio.
- Un `{"error": ...}` dentro del stream o un fragmento que no es JSON dan `ErrorProveedor` sin reintento.

## Cómo probarlo
```bash
pytest tests/dominio/test_streaming.py -v        # 12 en verde, sin internet
pytest                                            # todo el proyecto en verde
python probar_llm.py "Cuéntame algo largo sobre los tokens"   # REAL: el texto debe aparecer poco a poco
python probar_llm.py --sin-stream "Lo mismo"                  # aparece de golpe tras una espera
```

## Resultado esperado
- Con streaming las palabras van saliendo en la consola mientras el modelo genera (primer texto en ~1 s).
- Sin streaming no aparece nada hasta que termina y entonces sale todo junto.
- El texto final es el mismo en ambos modos.
- Los tokens y el coste aún no se registran (Paso 6).
