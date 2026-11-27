# NEXO · asistente de TechNova (Nivel 3: agente pro)

Agente de IA "de juguete" en Python con arquitectura por capas. El agente base solo usa la biblioteca estándar. El modelo LLM real (Tema 2) añade `python-dotenv`, `httpx` y `tenacity`; `pytest` hace falta solo para las pruebas.

## Ejecución

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt   # pytest, python-dotenv, httpx, tenacity
python main.py                    # desde la raíz del proyecto
pytest                            # pruebas
```

## Estructura

| Capa | Archivos |
|---|---|
| Presentación | `presentacion/chat_consola.py`, `chat_tkinter.py`, `avatar.py`, `maquina_chat.py`, `servidor_web.py` y `web/` (página) |
| Servicios | `servicios/agente.py`, `comparador.py` |
| Dominio | `dominio/excepciones.py`, `mensaje.py`, `herramientas.py`, `modelos.py`, `validacion.py`, `uso.py` |
| Persistencia | `persistencia/repositorio_conversaciones.py`, `registro_uso.py`, `registro_uso_llm.py` |
| Conexión | `main.py` (único sitio donde se unen las piezas) y `configuracion.py` (lee `.env`) |

No hay `print()` ni `input()` en `dominio/` ni `servicios/` (lo verifica una prueba).

## Comandos del chat

| Comando | Acción |
|---|---|
| texto normal | Se envía a NEXO |
| `/herramientas` | Lista las herramientas |
| `/modelo eco` · `/modelo reglas` · `/modelo llm` | Cambia de modelo en caliente (`llm` necesita `LLM_API_KEY` en `.env`) |
| `/presentate` | Solo con el modelo `llm`: el mago se presenta y cuenta lo que puede hacer, al estilo de Tolkien (también en la web) |
| `/historial` | Mensajes, roles y tokens estimados |
| `/guardar` | Guarda la conversación actual e informa de su id |
| `/cargar <id>` | Restaura una conversación completa en el agente |
| `/lista` | Conversaciones guardadas |
| `/nueva` | Nueva conversación (con id nuevo; las guardadas no se tocan) |
| `/stats` | Resumen del registro de uso |
| `/salir` | Termina |

Los errores (`ErrorAgente` y derivadas, o cualquier fallo inesperado) se muestran como mensaje y el chat sigue abierto.

## Persistencia JSON

`RepositorioConversaciones(carpeta="datos/conversaciones")` guarda cada conversación en `<id>.json`
(`to_dict()`, UTF-8, escritura atómica) y la reconstruye con `Conversacion.from_dict()` / `Mensaje.from_dict()`,
conservando id, fechas, roles, contenidos y orden. Los ids solo admiten `A-Z a-z 0-9 _ -`, así que no se puede
salir de la carpeta (`../x`). Id inexistente, JSON corrupto o contenido inválido lanzan `ErrorPersistencia`
(subclase de `ErrorAgente`).

## Registro CSV

`RegistroUso("datos/uso.csv")` añade una fila por ejecución de herramienta, éxito o fallo:
`fecha,herramienta,argumentos,exito,milisegundos` (cabecera una sola vez, duración medida con `perf_counter`).
`resumen()` devuelve `{"total", "usos", "fallos"}` (a cero si no hay registros). El agente funciona igual con `registro_uso=None`.

## Retos del Nivel 3

### Reto 4: varias herramientas en una pregunta
«convierte 100 USD a euros y multiplícalo por 3» → `conversor_moneda` → `calculadora` → respuesta:
`Primero, 100 USD = 92.00 EUR; después, 92 * 3 = 276.`

**El agente no se ha modificado.** Su bucle ya permite hasta 3 vueltas. Es `ModeloReglas` quien, al ver el
primer resultado, detecta una segunda operación en la pregunta («multiplícalo por», «divídelo entre»,
«súmale», «réstale») y pide otra herramienta con el número del resultado anterior. Si el primer paso falla,
no encadena.

### Reto 5: tests con `pytest`
La carpeta `tests/` replica la estructura del proyecto:

```
tests/
├── dominio/        test_excepciones · test_mensaje · test_herramientas · test_modelos
├── servicios/      test_agente
├── persistencia/   test_repositorio_conversaciones · test_registro_uso
├── presentacion/   test_chat_consola
├── test_main.py          ← main.py (ciclo real guardar → cerrar → reabrir → cargar)
├── test_arquitectura.py  ← reglas globales: sin print/input en dominio/servicios, sin isinstance en el agente
└── ayudantes.py          ← crear_agente(), ejecutar_chat()
```

El dominio se puede probar sin entrada ni salida porque no tiene `input()` ni `print()`. El chat se prueba
inyectando `entrada`/`salida` en `ChatConsola`.

### Reto 6: resumen automático
Cuando `Conversacion.agregar()` detecta que se superaría el **80 %** del límite de tokens, sustituye los
mensajes antiguos por un único mensaje-resumen (`[Resumen de N mensajes anteriores] Temas: …`) y conserva
intactos los más recientes (hasta 4, o menos si hace falta para bajar del 80 %).
- El resumen recoge las preguntas del usuario y arrastra los temas de resúmenes anteriores, sin anidarlos.
- Ocupa como máximo el 25 % del límite: los temas más antiguos se van descartando.
- Si ni resumiendo cabe el mensaje (por ejemplo, uno enorme), se lanza `LimiteContextoSuperado` y la
  conversación no cambia.
- El chat avisa con `🗜 He resumido los mensajes antiguos…`.
- Se puede desactivar con `Conversacion(resumen_automatico=False)`.

## Tema 2: modelo LLM real

`ModeloLLM` hereda de `Modelo`, así que el agente no cambió. Sin clave, NEXO arranca con `ModeloReglas` como siempre.

### Puesta en marcha
```bash
pip install -r requirements.txt
cp .env.example .env              # edita .env y pon tu clave de Groq (gsk_...) en LLM_API_KEY
python verificar.py               # revisa Python, paquetes, Tkinter, .env y .gitignore
python verificar.py --llm         # además hace UNA petición real a Groq (gasta unos pocos tokens)
python configuracion.py           # OK -> clave gsk...abcd | modelo openai/gpt-oss-120b | url https://api.groq.com/...
python main.py                    # y dentro del chat: /modelo llm
python main.py --gui              # ventana de escritorio con avatar animado (Tkinter)
python main.py --web              # versión web: http://127.0.0.1:8000 (sin dependencias nuevas; --puerto N, --no-abrir)
python probar_llm.py "¿Qué es un token?"   # prueba rápida con streaming
python comparar_modelos.py        # 10 preguntas a ModeloReglas y a ModeloLLM
python -m unittest tests.test_aceptacion_llm   # comprobaciones de entrega (también valen con pytest)
```
La clave vive solo en `.env`, que está en `.gitignore`; `.env.example` no lleva ninguna clave real y una prueba
comprueba que no hay claves `sk-...` ni `gsk_...` en el repositorio. `LLM_API_URL` y `LLM_MODELO` permiten cambiar de proveedor
(cualquier API compatible con `/chat/completions` de OpenAI).

### Conectar con Groq (`openai/gpt-oss-120b`)
1. Crea una cuenta en <https://console.groq.com> y una clave en <https://console.groq.com/keys> (empieza por `gsk_`; solo se muestra una vez).
2. `cp .env.example .env` y pega la clave en `LLM_API_KEY`. `LLM_API_URL` y `LLM_MODELO` ya vienen con los valores de Groq.
3. `python verificar.py --llm` debe terminar con `✔ El LLM respondió «ok» …`. Si falla, el mensaje incluye una pista (401 clave, 404 URL/modelo, 429 límite…).
4. `python main.py` → `/modelo llm`  (o `--gui`, `--web`).

| Variable (`.env`) | Para qué sirve | Valor recomendado |
|---|---|---|
| `LLM_API_KEY` | Tu clave de Groq | `gsk_...` |
| `LLM_API_URL` | Endpoint compatible con OpenAI | `https://api.groq.com/openai/v1/chat/completions` |
| `LLM_MODELO` | Modelo | `openai/gpt-oss-120b` |
| `LLM_MAX_TOKENS` | Límite de salida. **`gpt-oss` es un modelo de razonamiento: piensa antes de responder y ese pensamiento gasta este límite** | `1024` (con 150 puede devolver respuesta vacía) |
| `LLM_REASONING_EFFORT` | Cuánto piensa: `low`, `medium`, `high`. Vacío = no se envía | `low` (más rápido y barato) |
| `LLM_HERRAMIENTAS` | `si`/`no`: que el modelo llm use herramientas y skills (`no` = chat simple) | `si` |
| `NEXO_LIMITE_CONVERSACION` | Tokens (estimados) que guarda una conversación antes de resumir lo antiguo | `2000` |
| `LLM_PRECIO_ENTRADA_1K` · `LLM_PRECIO_SALIDA_1K` · `LLM_MONEDA` | Precios por 1000 tokens para el coste de `uso_llm.csv` | Orientativo: `0.00015` · `0.0006` · `USD` (verifica en <https://groq.com/pricing>) |
| `LLM_CAMPO_LIMITE` | Nombre del campo del límite en la petición (avanzado) | `max_completion_tokens` (o `max_tokens` en otros proveedores) |

Con `LLM_REASONING_EFFORT` NEXO envía `reasoning_effort` y `include_reasoning: false`: el «pensamiento» no se descarga ni se muestra, pero **sí cuenta como tokens de salida**.
Si el modelo agota el límite sin escribir nada, NEXO lanza un error que dice qué subir en vez de enseñar una respuesta vacía.
El plan gratuito tiene límites de peticiones y tokens (por minuto y por día; consúltalos en <https://console.groq.com/settings/limits>):
al superarlos la API responde `429` (NEXO reintenta hasta 5 veces) o `413` si una sola petición es demasiado grande.
**No se ha probado contra el Groq real** (el entorno de desarrollo no tenía red ni clave): la primera comprobación real es `python verificar.py --llm`.

### Cómo funciona
| Pieza | Qué hace |
|---|---|
| `configuracion.py` | Lee `.env` (clave, URL, modelo, `LLM_MAX_TOKENS`, `LLM_REASONING_EFFORT`, precios) y rechaza clave vacía, de ejemplo o corta, o valores inválidos. Nunca imprime la clave completa. |
| `dominio/validacion.py` | Antes de enviar: hay mensajes, ninguno vacío, el primero es del `usuario`, `max_tokens` entero > 0, `0 ≤ temperature ≤ 2`. |
| `ModeloLLM` | `POST` a la API con los roles traducidos (`usuario→user`, `asistente→assistant`, `herramienta→user`). Admite modelos de razonamiento (`reasoning_effort`) y avisa si se agotan los tokens sin responder. |
| Reintentos (`tenacity`) | Hasta 5 intentos con espera exponencial (1–10 s) ante 429, 5xx y cortes de red. **No** reintenta 400/401/403/404. |
| Streaming (SSE) | Con `al_fragmento` pide `stream: true` y entrega cada trozo; la consola los escribe en vivo. Si se corta a mitad no reintenta (evita texto duplicado). |
| `RegistroUsoLLM` | `datos/uso_llm.csv`: `fecha,modelo,pregunta,tokens_entrada,tokens_salida,estimado,coste`. Usa los tokens reales de la API; si no los da, estima y marca `estimado=True`. |
| `Tarifa` | `coste = (entrada·precio_entrada + salida·precio_salida) / 1000`. Sin precios en `.env` solo cobra la salida a 0,008 €/1000 tokens (fórmula del material); `.env.example` trae los precios orientativos de gpt-oss-120b en Groq. |
| `Comparador` | Mismas preguntas a varios agentes; guarda respuestas, tiempos, tokens y errores en listas. |

El `ModeloLLM` **usa herramientas y skills de verdad** (function calling): decide él cuándo llamar a la calculadora, el conversor, la FAQ, el reloj
o a `usar_skill` (guías en `skills/*.md`). Se desactiva con `LLM_HERRAMIENTAS=no`. Detalles, pruebas y límites: [`docs/pasos/PASO_14.md`](docs/pasos/PASO_14.md).
El registro usa `datos/uso_llm.csv`, distinto de `datos/uso.csv` (herramientas) para no mezclar columnas.

> Los archivos que genera NEXO (`datos/uso.csv`, `uso_llm.csv`, `comparacion.csv`, conversaciones) se guardan siempre en `datos/` **dentro de la carpeta del proyecto**, lo lances desde donde lo lances (con la variable `NEXO_DATOS` puedes elegir otra carpeta).

### Personajes, voz de mago, modo admin (versión web)
- Cada modelo tiene su personaje: **robot azul** (`reglas`), **piedra hueca** que hace eco (`eco`) y **mago** (`llm`).
- El mago es **blanco con temperatura 0 y gris con temperatura 1**, y con el modelo `llm` **habla con voz grave y lenta** (la síntesis de voz de tu navegador; botón «🔊 Voz del mago» para silenciarla).
- **3 clics sobre el personaje** abren el **modo admin**: barra de temperatura (0–1), máx. tokens y reasoning effort (`low`/`medium`/`high`). No es una contraseña: el servidor valida los valores.
- Modelo `reglas`: además de calcular, convertir y FAQ, **dice la hora y la fecha** («qué hora es»). Cómo añadir más herramientas: [`docs/pasos/PASO_13.md`](docs/pasos/PASO_13.md).
- Modelo `llm`: elige él mismo las herramientas y carga **skills** (`skills/*.md`: explicar fácil, redactar correos, revisar código, atención al cliente, estilo Tolkien). Cómo crear una: [`docs/pasos/PASO_14.md`](docs/pasos/PASO_14.md).
- `/presentate` (modelo `llm`): presentación en prosa al estilo de Tolkien. Detalles y límites: [`docs/pasos/PASO_12.md`](docs/pasos/PASO_12.md).

### Interfaz gráfica (opcional)
`python main.py --gui` abre una ventana de escritorio con el **mismo** agente: a la izquierda un robot dibujado con formas
(sin imágenes) que **parpadea en reposo, mira alrededor con burbujas mientras piensa y mueve la boca y emite ondas al hablar**;
a la derecha la conversación, donde la respuesta se escribe letra a letra. Hay un desplegable de modelo (`reglas`, `eco`, `llm`)
y un botón de nueva conversación. El agente corre en un hilo aparte para que la ventana no se congele.
Tkinter viene con Python en Windows y macOS; en Ubuntu/WSL: `sudo apt install python3-tk` (en WSL hace falta WSLg/Windows 11).
Código: `presentacion/chat_tkinter.py` (ventana), `avatar.py` (dibujo) y `maquina_chat.py` (estados y máquina de escribir).

### Versión web (opcional)
`python main.py --web` abre una página local (`http://127.0.0.1:8000`) con **la misma interfaz** que la de escritorio: robot SVG que
parpadea en reposo, piensa (cejas, burbujas, antena naranja) y habla (boca y ondas), y la respuesta escrita letra a letra con
streaming real. **No añade dependencias**: el servidor usa solo la biblioteca estándar (`presentacion/servidor_web.py`) y la página
son tres archivos estáticos (`presentacion/web/`). Solo escucha en `127.0.0.1`, valida `Host`/`Origin`, exige JSON y aplica una CSP,
porque no tiene contraseña y con el modelo `llm` gasta saldo: **no lo expongas a internet**. Capturas y detalles en la guía
(`docs/GUIA_COMPLETA.md`, apartado 3.4).

### Ejemplo de salida (formato; sustituye por tu ejecución real)
```text
tú > /modelo llm
✔ Modelo cambiado a ModeloLLM (respuesta en streaming; usa herramientas y skills)
tú > Explica en una frase qué es un token
NEXO > Un token es un fragmento de texto que el modelo procesa…
   🧮 28 tokens de entrada + 34 de salida
tú > /stats
🧠 LLM: 1 peticiones · 28 tokens de entrada · 34 de salida · coste 0.000025 USD
```
#### Salida real de `python comparar_modelos.py` (ejecución propia, LLM **sin** herramientas, antes del Paso 14)
```text
 # Pregunta                                 | Reglas                                                     | LLM
 1 Hola, ¿quién eres?                       | ¡Hola! Soy NEXO, ¿en qué te ayudo?                         | ¡Hola! Soy ChatGPT, un modelo de inteligencia artificial …
 2 ¿Cuánto es 12 x 8?                       | El resultado es 12 * 8 = 96. ¿Necesitas algo más?          | 96.
 3 Convierte 100 USD a EUR                  | 100 USD = 92.00 EUR.                                       | Lo siento, pero no tengo acceso a datos en tiempo real, p…
 4 ¿Cuánto tarda el envío de un pedido?     | Según nuestra información: Los envíos tardan 24-48 h en p… | El tiempo de envío depende de varios factores, como el de…
 5 ¿Cómo puedo devolver un producto?        | Según nuestra información: Tienes 30 días para devolver e… | ¡Claro! A continuación tienes una guía paso a paso para d…
 6 ¿Cuál es el horario de atención?         | Según nuestra información: Atendemos de lunes a viernes d… | ¡Claro! Nuestro horario de atención es de **lunes a viern…
 7 ¿Qué métodos de pago aceptáis?           | Según nuestra información: Aceptamos tarjeta, Bizum y Pay… | ¡Hola! 😊 Aceptamos varios métodos de pago para que elijas…
 8 Explica en una frase qué es un token en… | No estoy seguro, ¿puedes reformularlo?                     | Un token es la unidad básica de texto (palabra, subpalabr…
 9 Recomiéndame un portátil para programar  | No estoy seguro, ¿puedes reformularlo?                     | ¡Claro! Elegir un portátil para programar depende de vari…
10 ¿Cuánto es 15 / 0?                       | No he podido completar la operación. Error: No se puede d… | Dividir cualquier número entre cero no está definido en m…

reglas: 0.3 ms de media · 0 errores de 10
llm: 1042.8 ms de media · 0 errores de 10
```
Los datos de esa ejecución están en [`docs/evidencias/`](docs/evidencias/) (`comparacion_sin_herramientas.csv` y el registro de tokens y coste `uso_llm.csv`).

Con las herramientas del Paso 14 el LLM se presenta como NEXO y consulta la calculadora, el conversor y la FAQ; vuelve a ejecutar el script para obtener esa segunda columna.

**Guía completa (instalar, probar y qué deberías ver): [`docs/GUIA_COMPLETA.md`](docs/GUIA_COMPLETA.md) · en PDF: `docs/GUIA_COMPLETA.pdf`.** Documentación paso a paso: `docs/pasos/PASO_1.md` … `PASO_14.md`. Conclusiones de la comparación: `docs/CONCLUSIONES.md`.

### Uso de la IA en el Tema 2
La integración del LLM (configuración, validación, reintentos, streaming, registro de uso, comparador y sus
pruebas) se generó con Claude siguiendo una guía paso a paso y adaptándola a la arquitectura del proyecto.
Con Claude también se hicieron la versión web (personajes, voz y modo admin), la herramienta `reloj`, el
*function calling* y las skills del modelo llm (Pasos 12 a 14) y la documentación de `docs/`.
Las pruebas se escribieron con clientes HTTP falsos, así que no gastan dinero ni necesitan internet.

## Diagrama de clases

Solo aparecen los métodos públicos principales. Los detalles están en el código de cada clase.

![Diagrama de clases de NEXO](docs/diagrama_clases.png)

(`docs/diagrama_clases_NEXO.drawio` es el diagrama editable del Nivel 3; la imagen de arriba y el bloque Mermaid de abajo incluyen también las clases del Tema 2 y del Paso 14: LLM, herramientas con esquema, skills.)

<details>
<summary>Código Mermaid (GitHub lo dibuja; también se puede pegar en mermaid.live)</summary>

```mermaid
classDiagram
    direction TB

    class ChatConsola {
        +iniciar()
    }
    class Agente {
        +procesar(texto_usuario) str
        +cambiar_modelo(modelo)
        +nueva_conversacion()
    }
    class Conversacion {
        +id : str
        +agregar(mensaje)
        +get_mensajes() list
        +tokens_estimados() int
    }
    class Mensaje {
        +rol : str
        +contenido : str
        +fecha : str
    }
    class Modelo {
        <<abstract>>
        +nombre : str
        +responder(conversacion, herramientas) Respuesta
    }
    class ModeloEco
    class ModeloReglas
    class Respuesta {
        +texto : str
        +herramienta : str
        +argumentos : dict
    }
    class Herramienta {
        <<abstract>>
        +nombre : str
        +descripcion : str
        +ejecutar(**kwargs) str
    }
    class Calculadora
    class ConversorMoneda
    class BuscadorFAQ
    class Reloj
    class RepositorioConversaciones {
        +guardar(conversacion)
        +cargar(id_conv) Conversacion
        +listar() list
    }
    class RegistroUso {
        +registrar(herramienta, argumentos, exito, milisegundos)
        +resumen() dict
    }
    class ErrorAgente {
        <<exception>>
    }
    class HerramientaNoEncontrada
    class ArgumentosInvalidos
    class LimiteContextoSuperado
    class ErrorPersistencia

    ChatConsola --> Agente
    ChatConsola --> RepositorioConversaciones
    ChatConsola ..> ErrorAgente : captura

    Agente *-- Conversacion
    Conversacion *-- Mensaje
    Agente --> Modelo
    Agente o-- Herramienta
    Agente --> RegistroUso

    Modelo <|-- ModeloEco
    Modelo <|-- ModeloReglas
    Modelo ..> Respuesta : devuelve

    Herramienta <|-- Calculadora
    Herramienta <|-- ConversorMoneda
    Herramienta <|-- BuscadorFAQ
    Herramienta <|-- Reloj

    RepositorioConversaciones ..> Conversacion : guarda / carga

    ErrorAgente <|-- HerramientaNoEncontrada
    ErrorAgente <|-- ArgumentosInvalidos
    ErrorAgente <|-- LimiteContextoSuperado
    ErrorAgente <|-- ErrorPersistencia

    %% --- Tema 2: LLM real ---
    class ModeloLLM {
        +responder(conversacion, herramientas) Respuesta
        +ultimo_uso : UsoLLM
    }
    class UsoLLM {
        +tokens_entrada : int
        +tokens_salida : int
        +estimado : bool
    }
    class Tarifa {
        +coste(uso) float
    }
    class RegistroUsoLLM {
        +registrar(modelo, pregunta, uso) float
        +resumen() dict
    }
    class Comparador {
        +ejecutar(preguntas) tuple
    }
    class Configuracion {
        +cargar() Configuracion
    }
    class ErrorProveedor
    class PeticionInvalida
    class ErrorConfiguracion

    %% --- Paso 14: herramientas y skills para el LLM ---
    class UsarSkill {
        +ejecutar(nombre) str
    }
    class Skill {
        +nombre : str
        +descripcion : str
        +instrucciones : str
    }
    class CatalogoSkills {
        +todas() list
        +obtener(nombre) Skill
    }
    class RepositorioSkills {
        +cargar() CatalogoSkills
    }
    Herramienta : +parametros dict
    Herramienta : +esquema() dict
    Mensaje : +llamada dict
    Herramienta <|-- UsarSkill
    UsarSkill --> CatalogoSkills
    CatalogoSkills o-- Skill
    RepositorioSkills ..> CatalogoSkills : crea

    Modelo <|-- ModeloLLM
    ModeloLLM ..> UsoLLM : informa
    ModeloLLM --> RegistroUsoLLM
    RegistroUsoLLM --> Tarifa
    Comparador --> Agente
    ErrorAgente <|-- ErrorProveedor
    ErrorAgente <|-- PeticionInvalida
    ErrorAgente <|-- ErrorConfiguracion
```

</details>

**Cómo leerlo:**
- **Herencia** (`<|--`): las 5 herramientas (calculadora, conversor, FAQ, reloj y `usar_skill`), los 3 modelos (eco, reglas, llm) y las excepciones heredan de su clase base. El agente usa herramientas y modelos a través de la base, sin saber cuál es cuál (polimorfismo).
- **Composición** (`*--`): el `Agente` crea **su** `Conversacion`, y la `Conversacion` está formada por `Mensaje`s.
- **Agregación** (`o--`): el `Agente` usa herramientas que se crean **fuera**, en `main.py`.
- **Asociación** (`-->`): una clase guarda una referencia a otra.
- **Dependencia** (`..>`): una clase devuelve, guarda o captura algo de otra.
- Las capas solo dependen hacia abajo: Presentación → Servicios → Dominio, y Persistencia → Dominio. `main.py` las conecta todas.

## Nivel alcanzado y uso de la IA

- Nivel alcanzado: 3, con los retos 4 (varias herramientas), 5 (pytest) y 6 (resumen automático).
- Tema 2: conexión con un LLM real (Groq, `openai/gpt-oss-120b`) con streaming, reintentos, registro de tokens y coste, y comparación entre `ModeloReglas` y `ModeloLLM` (`docs/CONCLUSIONES.md`). Después se añadió, también con la IA, una versión web, la herramienta `reloj` y que el modelo llm use herramientas y skills (Pasos 12 a 14).
- Pendiente: el ejercicio 6 del cuaderno del Tema 2 (BPE, softmax, top-k/p). No he encontrado el cuaderno, así que de momento no lo subo; cuando lo tenga lo haré y actualizaré este repositorio.
- Uso de la IA (asistente: Claude Code y ChatGPT(pruebas)):
  - El código del proyecto se generó con la IA a partir del enunciado.
  - El diagrama de clases: la IA hizo una primera versión detallada y después, a petición nuestra, una versión simplificada.El cual modificamos despues de hacer el nivel 3 con la IA
  - Los comentarios de una línea encima de cada función los añadió la IA.
  - Utilice otra IA a la que le pase solo el PDF y le dije el nivel alcanzado para hacer pruebas
  - Le pedi a la IA modificaciones despues de hacer tests debido a errores en FAQs sobre todo
  - Para el Tema 2 y lo posterior usé Claude: le pedí los pasos uno a uno, con la explicación de qué hace cada paso y cómo probarlo.
  - Claude generó el código del Tema 2 (configuración, validación, reintentos, streaming, registro de uso y comparador), la versión web con los personajes, la voz y el modo admin, la herramienta `reloj`, el *function calling* y las skills, además de los tests y la documentación (`README.md`, `docs/` y la guía en PDF).
  - Claude no tiene acceso a mi clave ni a la API real: las ejecuciones contra Groq (`verificar.py --llm`, `comparar_modelos.py`) las hice yo, y las conclusiones de `docs/CONCLUSIONES.md` las redactó Claude a partir de los CSV de mi ejecución (`docs/evidencias/`).
  - Claude también revisó este repositorio y subió la limpieza y las correcciones (archivos sobrantes, enlace roto del diagrama).

 


**1. En el Tema 2 conectaréis un LLM real. ¿Qué clase o clases tendréis que crear y cuáles tendréis que modificar? ¿Por qué?**
Supongo que una clase LLM y una clase conexion para que conecte y este dentro de la clase LLM para poder manejar lo que le pidamos a la conexión y odificariamos lo que esta en dominio y el main.py creo

**2. ¿Por qué `get_mensajes()` devuelve una copia de la lista y no la lista original? ¿Qué podría pasar si no?**
Que se corrompa o al tener la lista original que borremos o modifiquemos perdiendo el original

**3. El modelo pide la herramienta, pero quien la ejecuta es el agente. ¿Por qué creéis que las APIs de IA reales funcionan así? (Pensad en la seguridad.)**

Para que el modelo no tenga acceso directo a las herramientas sino que simplemente el agente decida al tener los parametros establecidos y no haga nada que pueda afectar al programa ya que de otras formas podria pasar como cuando el modelo de Amazon se le pidio hacer mas eficiente las bases de datos y borro todo para empezar de cero 

**4. ¿En qué se parece vuestro `BuscadorFAQ` a un sistema RAG? ¿Qué limitaciones tiene buscar por palabras en común?**

Nuestro BuscadorFAQ se parece a un sistema RAG porque busca información en una base de preguntas frecuentes y utiliza la respuesta encontrada para contestar al usuario. La diferencia es que nuestro buscador encuentra coincidencias contando las palabras en común, mientras que un RAG más avanzado puede utilizar embeddings y una base de datos vectorial para encontrar información por significado.

Su principal limitación es que depende de las palabras utilizadas: si el usuario formula una pregunta con sinónimos o palabras diferentes, puede no encontrar la respuesta correcta, aunque la información exista.

**5. Si mañana TechNova quiere el chat en una web con React, ¿qué carpetas del proyecto se quedarían exactamente igual?**

tests presentacion y docs se quedarian igual creo que presentacion persistencia y dominios tendrian que cambiar 

