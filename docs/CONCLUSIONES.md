# Conclusiones: ModeloReglas vs ModeloLLM

> **Cómo usar este documento.** Ejecuta `python comparar_modelos.py` con tu clave. Se generan `datos/comparacion.csv`
> (respuestas, milisegundos y tokens por pregunta) y `datos/uso_llm.csv` (tokens y coste). Sustituye cada `[COMPLETAR]`
> por tus números. Lo que **no** lleva marcador es un hecho de cómo está construido el proyecto y no depende de la ejecución.

## Datos de la ejecución
| Dato | ModeloReglas | ModeloLLM |
|---|---|---|
| Preguntas respondidas con sentido (de 10) | [COMPLETAR] | [COMPLETAR] |
| Media de milisegundos por pregunta | [COMPLETAR] | [COMPLETAR] |
| Tokens de entrada / salida totales | 0 / 0 (no usa API) | [COMPLETAR] (`resumen()` de `uso_llm.csv`) |
| Coste total | 0 | [COMPLETAR] |
| Errores de las 10 | [COMPLETAR] | [COMPLETAR] |

## 1. Precisión
Las reglas solo aciertan lo que sus patrones prevén (operaciones, monedas, FAQ, saludos) y responden «No estoy seguro…»
al resto; en las preguntas 8 y 9 de `Comparador.PREGUNTAS` (token y portátil) no hay regla que las cubra.
El LLM puede responder cualquier tema, pero **no usa la calculadora**: en las preguntas 2 y 10 (12 x 8 y 15 / 0)
compara su respuesta con la de las reglas. Resultado observado: [COMPLETAR: ¿acertó la cuenta? ¿cómo trató la división por cero?].

## 2. Velocidad
Las reglas no hacen red: responden en microsegundos/milisegundos. El LLM depende de la red y del proveedor
(y de los reintentos si hay 429/5xx). Medido: reglas [COMPLETAR] ms de media frente a [COMPLETAR] ms del LLM.
El streaming no acorta el tiempo total, pero hace que el primer texto aparezca antes (mejor percepción de velocidad).

## 3. Consumo de tokens
Las reglas gastan 0 tokens y 0 € siempre. El LLM gasta tokens de entrada (toda la conversación) y de salida
(limitada por `LLM_MAX_TOKENS`, 1024 por defecto). Con `openai/gpt-oss-120b` la salida incluye los tokens de «pensamiento».
Medido: [COMPLETAR] tokens en total, coste [COMPLETAR] según los precios de tu `.env`
(sin precios en `.env` solo se cobra la salida a 0,008 €/1000; con los precios reales de Groq el coste cambia).

## 4. Facilidad de uso
Las reglas funcionan al instalar el proyecto: sin clave, sin internet y de forma reproducible. El LLM exige crear
`.env`, conseguir una clave con saldo, proteger esa clave y controlar el gasto. A cambio, no hay que escribir una regla
nueva por cada caso. Valoración propia: [COMPLETAR].

## 5. Robustez
Las reglas son deterministas, pero frágiles ante frases no previstas. El LLM añade fallos externos (límite de
peticiones, caídas, cortes de red), que el proyecto controla con validación previa, reintentos solo donde sirven
(429, 5xx, red), errores propios (`ErrorProveedor`, `PeticionInvalida`) y un registro que no pierde la respuesta si falla
el CSV. Incidencias vistas en tu ejecución: [COMPLETAR: reintentos, errores, respuestas distintas entre ejecuciones].

## Conclusión global
[COMPLETAR: cuándo usarías cada modelo. Pista basada en el diseño: reglas + herramientas para lo exacto y barato
(cálculos, conversión, FAQ); LLM para lenguaje libre; un agente real combina ambos con function calling.]
