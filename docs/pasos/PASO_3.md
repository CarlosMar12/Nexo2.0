# Paso 3 · ModeloLLM básico (sin streaming)

## Qué se ha hecho
| Archivo | Cambio |
|---|---|
| `dominio/excepciones.py` | Nueva `ErrorProveedor(ErrorAgente)` con atributo `status_code`. |
| `dominio/modelos.py` | Nueva clase `ModeloLLM(Modelo)` (nombre `"llm"`). |
| `probar_llm.py` (raíz) | Script manual para probar con tu clave real. |
| `tests/dominio/test_modelo_llm.py` | 8 pruebas con un cliente HTTP falso (sin red ni dinero). |

## Cómo funciona `ModeloLLM.responder(conversacion, herramientas)`
1. Toma los mensajes de la `Conversacion` y llama a `validar_peticion` (Paso 2): si falla, **no se envía nada**.
2. Traduce los roles: `usuario→user`, `asistente→assistant`, `herramienta→user` (con la etiqueta `[Resultado de herramienta]`).
3. Hace un `POST` con `model`, `messages`, `max_tokens`, `temperature` y la cabecera `Authorization: Bearer <clave>`.
4. Código distinto de 200 → `ErrorProveedor` con el código (la clave nunca aparece en el mensaje).
5. 200 → lee `choices[0].message.content` y devuelve `Respuesta(texto=...)`. Si el JSON no tiene esa forma → `ErrorProveedor`.

Decisiones: hereda de tu `Modelo` (el agente no cambia), recibe la clave por constructor (no lee el entorno),
acepta un `cliente` inyectable para pruebas y solo importa `httpx` la primera vez que hace una petición real.
Todavía **no** usa tus herramientas (no hay function calling), ni streaming, ni reintentos: eso viene después (las herramientas, en el [Paso 14](PASO_14.md)).

## Cómo probarlo
```bash
pytest tests/dominio/test_modelo_llm.py -v     # 8 en verde, sin internet
pytest                                          # todo el proyecto en verde
python probar_llm.py "¿Qué es un token?"        # prueba REAL (necesita .env con clave y saldo)
```

## Resultado esperado
- Con clave válida: una respuesta de texto del modelo, por ejemplo una frase explicando qué es un token.
- Sin `.env`: `ERROR (ErrorConfiguracion): Falta LLM_API_KEY...`
- Clave incorrecta: `ERROR (ErrorProveedor): La API respondió con el código 401...`
- Si recibes 429 o 5xx, por ahora falla a la primera: el Paso 4 añade los reintentos.
