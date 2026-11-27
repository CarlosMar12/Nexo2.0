# Paso 11 · Conectar con Groq (`openai/gpt-oss-120b`)

## Qué se ha hecho
| Archivo | Cambio |
|---|---|
| `.env.example` | Valores de Groq (URL y modelo) y ajustes opcionales: `LLM_MAX_TOKENS`, `LLM_REASONING_EFFORT`, precios y moneda. |
| `configuracion.py` | Lee y **valida** los ajustes nuevos (número entero ≥ 1, `low/medium/high`, precios ≥ 0). Valores por defecto: Groq, `openai/gpt-oss-120b`, 1024 tokens. Nuevos métodos `opciones_modelo()` y `tarifa()`. |
| `dominio/excepciones.py` | `FaltaClave` (subclase de `ErrorConfiguracion`): «no hay clave» ya no se confunde con «un valor del `.env` está mal». |
| `dominio/modelos.py` | `ModeloLLM` admite `reasoning_effort` y `campo_limite` (`max_tokens` o `max_completion_tokens`); si el modelo gasta todo el límite pensando y no responde, lanza un error que dice qué subir; lee el uso de tokens también en `x_groq.usage`. El pensamiento (`reasoning`) se ignora. |
| `main.py` | `crear_registro_llm()` y `cargar_configuracion_opcional()`: la tarifa sale del `.env`; un valor inválido detiene el arranque con un mensaje claro (sin clave, NEXO sigue funcionando con las reglas). |
| `verificar.py` | `--llm` usa tus ajustes (antes pedía 10 tokens: un modelo de razonamiento no habría respondido) y, si falla, añade una pista según el código HTTP. |
| `probar_llm.py`, `comparar_modelos.py` | Usan los mismos ajustes y la misma tarifa. |
| Tests | 250 en total (≈40 nuevos): configuración, payload de razonamiento, respuesta vacía por límite, `x_groq`, streaming sin pensamiento, pistas de `verificar`. |

## Por qué importa `LLM_MAX_TOKENS`
`openai/gpt-oss-120b` es un modelo de **razonamiento**: antes de contestar genera un «pensamiento» interno, y esos tokens cuentan
como salida. Con los 150 tokens de la guía original podía gastarlos todos pensando y devolver el campo `content` vacío.
Por eso el valor por defecto es 1024 y, si aun así se agota, NEXO avisa en vez de enseñar una respuesta en blanco.
`LLM_REASONING_EFFORT=low` reduce ese pensamiento (más rápido y barato). NEXO envía también `include_reasoning: false` para no descargarlo.

## Qué tienes que hacer tú
1. Cuenta en <https://console.groq.com> → clave en <https://console.groq.com/keys> (`gsk_...`; solo se ve una vez).
2. `cp .env.example .env` y pega la clave en `LLM_API_KEY`.
3. `python configuracion.py` → `OK -> clave gsk...abcd | modelo openai/gpt-oss-120b | url https://api.groq.com/...`
4. `python verificar.py --llm` → `✔ El LLM respondió «ok» (N tokens de entrada + M de salida)`.
5. `python probar_llm.py "¿Qué es un token?"` (streaming) y luego `python main.py` → `/modelo llm`, o `--gui` / `--web`.

## Qué deberías ver si algo falla
| Mensaje | Qué hacer |
|---|---|
| `Falta LLM_API_KEY` | No hay `.env` o sigue la clave de ejemplo. |
| `código 401` | Clave mal copiada o revocada: crea otra. |
| `código 404` / `400` | `LLM_API_URL` debe acabar en `/chat/completions`; `LLM_MODELO=openai/gpt-oss-120b`. |
| `código 429` (tras 5 reintentos) | Límite del plan gratuito: espera o revisa <https://console.groq.com/settings/limits>. |
| `código 413` | Petición demasiado grande para tu límite por minuto: baja `LLM_MAX_TOKENS`. |
| `El modelo agotó el límite de N tokens…` | Sube `LLM_MAX_TOKENS` o usa `LLM_REASONING_EFFORT=low`. |

## Cómo probarlo sin red
```bash
pytest tests/test_configuracion.py tests/dominio/test_modelo_llm.py tests/dominio/test_streaming.py tests/test_verificar.py tests/test_main_llm.py -v
```

## Lo que NO está comprobado
Nada se ha ejecutado contra el servidor real de Groq (no había red ni clave). Está escrito según su documentación:
`max_completion_tokens`, `reasoning_effort` (`low/medium/high`), `include_reasoning: false` y el uso de tokens en `usage`/`x_groq.usage`.
Si Groq rechazara alguno, `verificar.py --llm` te lo dirá con el código HTTP, y puedes quitar el ajuste vacío en `.env`
(`LLM_REASONING_EFFORT=`) o usar `LLM_CAMPO_LIMITE=max_tokens`. Los precios de `.env.example` son orientativos: verifícalos en <https://groq.com/pricing>.
