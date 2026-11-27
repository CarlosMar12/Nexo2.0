# Conclusiones: ModeloReglas vs ModeloLLM

> **Origen de los datos.** Primera ejecución de `python comparar_modelos.py` (10 preguntas de `Comparador.PREGUNTAS`) con
> `openai/gpt-oss-120b` en Groq y el LLM **sin herramientas** (versión anterior al Paso 14). Las respuestas completas, los milisegundos
> y los tokens de cada pregunta están en [`docs/evidencias/comparacion_sin_herramientas.csv`](evidencias/comparacion_sin_herramientas.csv)
> y el registro de tokens y coste en [`docs/evidencias/uso_llm.csv`](evidencias/uso_llm.csv) (las 10 últimas filas son esta ejecución).
> Es **una sola ejecución**: no se ha medido cuánto varían los resultados de una vez a otra.

## Datos de la ejecución
| Dato | ModeloReglas | ModeloLLM |
|---|---|---|
| Preguntas respondidas con sentido (de 10) | 8 (la 8 y la 9 responden «No estoy seguro…») | 10 |
| Preguntas 3 a 7 (datos de TechNova) que coinciden con la FAQ y las tasas del proyecto | 5 de 5 | 1 de 5 (solo el plazo de 30 días de la 5) |
| Media de milisegundos por pregunta | 0,28 (de 0,1 a 0,7) | 1042,8 (de 218 a 2426) |
| Tokens de entrada / salida totales | 0 / 0 (no usa API) | 794 / 3548 |
| Coste total | 0 | 0,0022 USD (0,002247 con los precios de `.env.example`: 0,15 y 0,60 USD por millón de tokens) |
| Errores de las 10 | 0 | 0 |

## 1. Precisión
Las reglas solo aciertan lo que sus patrones prevén (operaciones, monedas, FAQ, saludos) y responden «No estoy seguro…» al resto:
fallan, sin inventar nada, en la 8 (qué es un token) y la 9 (recomendar un portátil). Todo lo que sí cubren lo contestan con los datos exactos
del proyecto (`12 * 8 = 96`, `100 USD = 92.00 EUR`, plazos y horario de la FAQ, división entre cero como error controlado).

El LLM contestó las 10, pero **sin herramientas no conoce los datos de TechNova y los rellena con respuestas genéricas**:
- Pregunta 4 (envíos): da una tabla general (estándar 3-7 días, exprés 1-3, internacional 7-21); la FAQ dice 24-48 h en península y 3-5 días en islas.
- Pregunta 6 (horario): acierta lunes a viernes de 9:00 a 18:00 pero **añade sábados de 10:00 a 14:00**, que no figuran en la FAQ.
- Pregunta 7 (pagos): menciona tarjeta, PayPal y Bizum, pero añade American Express, Discover, transferencia bancaria y otros métodos que la FAQ no incluye.
- Pregunta 3 (100 USD a EUR): dice que no tiene datos en tiempo real y estima «≈ 0,90 EUR por USD», no los 92.00 EUR del conversor.
- Pregunta 5 (devoluciones): menciona los 30 días, pero añade requisitos genéricos que no están en la FAQ.
- Pregunta 1: se presenta como «ChatGPT, creado por OpenAI», no como NEXO.

Donde el LLM sí es correcto es en lo que no depende de datos de la empresa: `12 x 8 = 96` (respuesta «96.»), la explicación de qué es un token
y por qué no se puede dividir entre cero, y es el único que da una respuesta útil a la recomendación de portátil. En resumen: **las reglas son exactas pero limitadas;
el LLM es amplio pero, sin acceso a las herramientas, no es fiable con los datos propios.**

## 2. Velocidad
Las reglas no hacen red: 0,28 ms de media. El LLM necesita red y proveedor: 1042,8 ms de media, más de 3000 veces más lento, y con mucha dispersión
(de 218 ms en la pregunta 8 a 2426 ms en la 9). El tiempo crece con la longitud de la respuesta: las dos más lentas (5 y 9, entre 2,3 y 2,4 s) son las que llegaron a 1024 tokens de salida.
El streaming no acorta el tiempo total, pero hace que el primer texto aparezca antes (mejor percepción de velocidad).

## 3. Consumo de tokens
Las reglas gastan 0 tokens y 0 € siempre. El LLM gastó 794 tokens de entrada (unos 80 por pregunta, porque cada una empieza en una conversación nueva)
y 3548 de salida, **4,5 veces más que la entrada**. La salida está dominada por dos preguntas: la 5 y la 9 gastaron cada una 1024 tokens (el límite de `LLM_MAX_TOKENS`), 2048 de los 3548 en total.
Con `openai/gpt-oss-120b` la salida incluye los tokens de «pensamiento», que no se ven pero se pagan. El coste fue de 0,0022 USD: casi nada por 10 preguntas, pero es proporcional al uso y las reglas cuestan 0.

## 4. Facilidad de uso
Las reglas funcionan al instalar el proyecto: sin clave, sin internet y de forma reproducible. El LLM exige crear `.env`, conseguir una clave, protegerla y vigilar el gasto,
y además hay que ajustar parámetros que no son obvios (con un modelo de razonamiento, `LLM_MAX_TOKENS` demasiado bajo puede dejar la respuesta vacía; aquí las respuestas 5 y 9 llegaron al límite de 1024).
A cambio, **no hay que escribir una regla nueva por cada caso**: la pregunta 8 y la 9 se contestaron sin tocar el código. Valoración: para datos cerrados y repetibles son más fáciles las reglas;
para lenguaje libre, el LLM.

## 5. Robustez
En las 10 preguntas no hubo ningún error en ninguno de los dos modelos. Las reglas son deterministas pero frágiles ante frases no previstas, aunque fallan de forma controlada («No estoy seguro…»).
El LLM añade fallos externos (límite de peticiones, caídas, cortes de red), que el proyecto controla con validación previa, reintentos solo donde sirven (429, 5xx, red),
errores propios (`ErrorProveedor`, `PeticionInvalida`) y un registro que no pierde la respuesta si falla el CSV; en esta ejecución no hubo ningún error, y no consta que se activaran reintentos.

Dos hallazgos de la ejecución:
- **Respuestas cortadas sin aviso:** la 5 y la 9 se cortaron en el límite de 1024 tokens (la 5 termina a media frase). El proyecto solo lanza error si la respuesta sale *vacía*; una respuesta cortada pero con texto se entrega como si estuviera completa.
- **Datos inventados sin aviso:** el LLM no marcó como suposición los sábados, los métodos de pago ni los plazos de envío que añadió (preguntas 4, 6 y 7). Un error visible es más fácil de corregir que una respuesta plausible pero falsa.

## Conclusión global
Cada modelo tiene su sitio. **Reglas + herramientas** para lo exacto, barato y repetible (cálculos, conversión, FAQ): cero coste, menos de 1 ms y siempre el dato correcto de la empresa.
**LLM** para lenguaje libre (explicar, recomendar, redactar), a costa de latencia (~1 s), tokens y la posibilidad de equivocarse con datos propios.
La ejecución muestra que el LLM solo no sirve para atender dudas de TechNova (inventó horarios y métodos de pago), y de ahí el Paso 14: darle las mismas herramientas para que consulte la FAQ y el conversor en vez de improvisar.

## Pendiente: segunda ejecución (LLM con herramientas, Paso 14)
Falta repetir `python comparar_modelos.py` con la versión actual, donde el LLM recibe herramientas y un mensaje de sistema, y comparar con esta tabla. Qué se debe comprobar:
- Que en la pregunta 1 ya no se presente como ChatGPT.
- Que en las preguntas 3 a 7 consulte `conversor_moneda` y `buscador_faq` y coincida con las reglas.
- Cuánto suben los tokens y el tiempo (cada herramienta añade una petición, y cada petición lleva el mensaje de sistema y los esquemas de las herramientas).
