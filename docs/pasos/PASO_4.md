# Paso 4 · Reintentos con tenacity

## Qué se ha hecho
| Archivo | Cambio |
|---|---|
| `dominio/excepciones.py` | `ErrorProveedor` gana la propiedad `reintentable`. |
| `dominio/modelos.py` | `ModeloLLM` reintenta con `tenacity.Retrying`; nuevos parámetros `reintentos`, `espera`, `al_reintentar`. |
| `tests/dominio/test_reintentos.py` | 12 pruebas nuevas (sin esperas reales). |
| `tests/dominio/test_modelo_llm.py` | Ahora usa `wait_none()` para no esperar de verdad. |

## Qué se reintenta y qué no
| Situación | ¿Reintenta? |
|---|---|
| 429 (límite de peticiones) | Sí |
| 5xx (fallo del servidor) | Sí |
| Corte de conexión o timeout (sin respuesta) | Sí |
| 400, 401, 403, 404 (error tuyo: JSON, clave, permisos) | **No** (reintentar no lo arregla) |
| 200 con JSON mal formado | No |
| Petición inválida (Paso 2) | No: ni siquiera se envía |

La guía original reintentaba **cualquier** `HTTPStatusError`, incluidos los 400/401; aquí solo lo que tiene sentido.

## Cómo funciona
- Hasta **5 intentos** (`stop_after_attempt`) con espera exponencial de 1 a 10 s (`wait_exponential`).
- Si se agotan, se relanza el **último `ErrorProveedor`** (`reraise=True`), con su código, no un `RetryError` genérico.
- `al_reintentar(intento, error)` es opcional: el dominio no imprime, pero la capa de presentación podrá mostrar
  «reintentando…» (se conectará en el Paso 7).
- La validación del Paso 2 ocurre **antes** del bucle: una petición inválida nunca cuenta como intento.

## Cómo probarlo
```bash
pip install -r requirements.txt
pytest tests/dominio/test_reintentos.py -v     # 12 en verde, sin internet y sin esperas
pytest                                          # todo el proyecto en verde
```
Prueba manual opcional (simula un servidor caído): pon `LLM_API_URL=http://localhost:9` en `.env` y ejecuta
`python probar_llm.py`. Debe tardar unos 15 s (1+2+4+8 s de espera) y acabar con
`ERROR (ErrorProveedor): Error de red al contactar con la API (ConnectError)`.
Restaura la URL original después.

## Resultado esperado
- 429 que se recupera al 3.er intento → devuelve el texto; el cliente falso cuenta 3 llamadas.
- 429 permanente → 5 llamadas y `ErrorProveedor` con `status_code == 429`.
- 401 → 1 sola llamada.
