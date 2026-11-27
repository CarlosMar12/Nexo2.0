# Paso 12 · Personajes por modelo, voz de mago, modo admin y `/presentate` (web)

## Qué se ha hecho
| Pieza | Qué es |
|---|---|
| **Robot azul** (`reglas`) | El robot de siempre, ahora de un azul más claro (`--robot`). |
| **Piedra hueca** (`eco`) | Una roca con un hueco por el que habla. Al *hablar*, del hueco salen anillos azules que se agrandan y se desvanecen (el eco); al *pensar* tiembla y suelta polvo. |
| **Mago** (`llm`) | Sombrero, barba, túnica y bastón con un orbe. *Pensando*: el orbe late, giran chispas y mira hacia arriba. *Hablando*: mueve la boca bajo el bigote y el orbe brilla. |
| **Color del mago** | Con **temperatura 0 es blanco** y con **1 es gris**, y entre medias se mezcla de forma continua (`colorMago()` en `nexo.js`). |
| **Voz de mago** | La del navegador (`speechSynthesis`): voz española, a ser posible masculina, con tono muy grave (`pitch 0.35`) y lenta (`rate 0.82`), frase a frase. Botón «🔊 Voz del mago» para silenciarla (se recuerda). Solo con el modelo `llm`. |
| **Modo admin** | **3 clics seguidos sobre el personaje** abren (o cierran) un panel con: barra de **temperatura** (0–1), **máx. tokens** (16–8192) y **reasoning effort** (`(no enviar)`, `low`, `medium`, `high`). Los cambios se aplican al soltar y valen para el siguiente mensaje. |
| **`/presentate`** | Con el modelo `llm`, el mago se presenta y cuenta lo que puede hacer **con prosa al estilo de Tolkien**. Funciona en la web y en la consola. |
| Archivos | `index.html` (3 figuras + panel), `estilo.css`, `nexo.js`, `servidor_web.py` (`POST /api/ajustes`), `servicios/comandos_llm.py` (el prompt de `/presentate`), `chat_consola.py`. |

## Cómo funciona `/presentate`
El mensaje que ves en la pantalla es `/presentate`, pero al LLM se le envía una instrucción más larga (`PROMPT_PRESENTACION`):
que se presente como NEXO con voz de anciano mago, que escriba como lo haría Tolkien (prosa épica y solemne, en español, sin copiar frases de sus libros),
que mencione lo que de verdad hace (responder y explicar, resumir y redactar, traducir, ayudar con código, ordenar ideas, conversar) **y sus límites**
(no consulta internet; puede equivocarse; el conversor usa cambios de ejemplo). Desde el [Paso 14](PASO_14.md) también cuenta que usa herramientas (calculadora, conversor, FAQ, reloj) y skills. Así la presentación no promete lo que NEXO no hace.
Con `reglas` o `eco` el comando solo avisa de que es del mago y no llama a nadie.

## Qué deberías ver
1. `python main.py --web` → robot azul. Desplegable `eco` → piedra. Desplegable `llm` → mago (y aparece «🔊 Voz del mago: sí»).
2. Escribe `/presentate` con `llm`: un discurso de unas 120–180 palabras en tono épico. El mago mueve la boca mientras **suena** la voz, aunque el texto ya esté escrito.
3. Haz **3 clics rápidos** sobre el mago → aparece el panel «🔧 Modo admin» y una nota `🔓 Modo admin activado`.
4. Arrastra la barra de temperatura: el mago pasa de blanco (0) a gris (1). Suelta → `✔ Aplicado: temperatura …`.
5. Pon `max tokens` en 640 y `reasoning effort` en `low`; envía un mensaje: la petición a la API lleva esos valores. Con `(no enviar)` el campo `reasoning_effort` desaparece de la petición.
6. 3 clics otra vez (o «Cerrar modo admin») → el panel se oculta. Los ajustes **se conservan** aunque cambies de modelo.

![Los tres personajes y sus estados: reposo, pensando y hablando](../img/web_personajes.png)

![El mago con el panel de modo admin abierto](../img/web_admin_mago.png)

## Seguridad y límites del modo admin
- **No es una contraseña.** Los 3 clics solo ocultan los controles; cualquiera que use tu página puede abrirlos. Por eso el **servidor valida todo**
  (`validar_ajustes`): temperatura entre 0 y 1, `max_tokens` entero entre 16 y 8192, esfuerzo vacío/`low`/`medium`/`high`, y rechaza cualquier otro campo.
  El tope de 8192 evita que un clic gaste mucho saldo. La página sigue siendo solo local (127.0.0.1) y los POST comprueban `Origin` y `Content-Type` como el resto.
- Los ajustes viven **en la memoria del servidor**: al reiniciar `python main.py --web` vuelven a los valores del `.env`.
- Sin clave en `.env` el panel se abre, pero está desactivado y lo explica.
- La temperatura de la barra llega a 1 (no a 2, que es lo máximo que admite la API): así 0 = blanco y 1 = gris encajan con el rango.

## Cómo probarlo
```bash
pytest tests/presentacion/test_admin_y_presentate.py tests/servicios/test_comandos_llm.py -v   # servidor y comando, sin internet
node tests/presentacion/nexo.test.js                                                          # color del mago, 3 clics, frases de la voz
pytest tests/presentacion/test_web_personajes.py -v    # navegador real (necesita Playwright + Chromium; si no, se omite)
```

## Lo que NO está comprobado (honestidad)
- **La voz no se ha podido oír.** En el entorno de pruebas no hay audio: se verificó que la página llama a la síntesis de voz con tono grave, ritmo lento, español y la voz elegida
  (con una síntesis simulada). **No suena como Gandalf**: la voz depende de las voces instaladas en tu sistema (Windows, macOS, Android, Chrome…), y un navegador no puede imitar a un actor concreto.
  Si suena poco grave, instala una voz masculina en español en tu sistema operativo; los valores `pitch` y `rate` están en `nexo.js` (`voz.decir`).
- Cada navegador pronuncia a su manera; no se ha probado en Firefox ni Safari, y algunos no aplican bien `pitch`.
- Los personajes solo existen en la **versión web**: la ventana de Tkinter conserva el robot de siempre.
- El texto que escribe el LLM en `/presentate` lo decide el modelo: puede salir menos «tolkieniano» o más corto de lo pedido. Prueba `LLM_REASONING_EFFORT=medium` o sube la temperatura si sale demasiado plano.
- Con el panel admin abierto en un móvil el lateral crece y el chat queda pequeño (no hay desbordes); se usa mejor con el panel cerrado.
