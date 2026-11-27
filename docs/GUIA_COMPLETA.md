# NEXO · Guía completa: instalar, probar y qué deberías ver

Esta guía reúne todo en un único sitio. Está pensada para seguirla **en orden**, de arriba abajo.
Cada apartado dice **qué hacer**, **cómo comprobarlo** y **qué deberías ver**.

> **Cómo leer los resultados de ejemplo.** Los bloques marcados **«salida real»** los he obtenido ejecutando el proyecto.
> Los marcados **«formato esperado»** muestran cómo debería verse, pero dependen de tu clave, tu proveedor o tu pantalla y **yo no
> he podido ejecutarlos** (no tuve acceso a internet, a una clave ni a una pantalla). Si algo difiere, mira el apartado 8.

---

## 0. Qué es NEXO y qué incluye

NEXO es un asistente de TechNova construido por capas (dominio → servicios → persistencia → presentación). Tiene **tres modelos**
intercambiables y **tres formas de usarlo**:

| Modelos | Qué hace | ¿Necesita clave/internet? |
|---|---|---|
| `reglas` | Responde con reglas y usa las herramientas (calculadora, conversor, FAQ) | No |
| `eco` | Repite lo que dices | No |
| `llm` | Envía la conversación a un LLM real (streaming, reintentos, validación, registro de tokens y coste) | **Sí** |

| Formas de usarlo | Comando |
|---|---|
| Consola | `python main.py` |
| Ventana de escritorio con robot animado | `python main.py --gui` |
| **Interfaz web** en el navegador, con robot animado (sin instalar nada más) | `python main.py --web` |
| Comparar reglas vs LLM con 10 preguntas | `python comparar_modelos.py` |

**Todo lo que no es `llm` funciona sin clave ni internet.** Empieza por ahí.

---

## 1. Requisitos

| Requisito | Detalle |
|---|---|
| Python | 3.10 o superior (`python --version`) |
| Paquetes | `pytest`, `python-dotenv`, `httpx`, `tenacity` (todos en `requirements.txt`) |
| Tkinter | Solo para `--gui`. Viene con Python en Windows y macOS; en Ubuntu/WSL: `sudo apt install python3-tk` |
| Navegador | Solo para `--web` (cualquiera moderno; la interfaz web no necesita instalar nada más) |
| Clave de API | Solo para el modelo `llm` (con saldo en tu proveedor) |

---

## 2. Instalación paso a paso

### 2.1 Descomprime el proyecto
Descomprime `NEXO_proyecto_completo.zip` y abre una terminal **dentro de la carpeta `NEXO`** (donde está `main.py`).

### 2.2 Crea un entorno virtual
| Sistema | Comandos |
|---|---|
| Linux / WSL / macOS | `python3 -m venv .venv` y luego `source .venv/bin/activate` |
| Windows (PowerShell) | `python -m venv .venv` y luego `.venv\Scripts\Activate.ps1` |
| Windows (cmd) | `python -m venv .venv` y luego `.venv\Scripts\activate.bat` |

Verás `(.venv)` al principio de la línea de la terminal.
En PowerShell, si dice que la ejecución de scripts está deshabilitada: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

### 2.3 Instala las dependencias
```bash
pip install -r requirements.txt
```
Debe terminar con `Successfully installed ...` (pytest, python-dotenv, httpx, tenacity y sus dependencias).

### 2.4 (Solo si quieres la ventana) Tkinter
```bash
python -c "import tkinter; print('Tkinter OK')"     # debe imprimir: Tkinter OK
```
Si da `ModuleNotFoundError`: Ubuntu/WSL → `sudo apt install python3-tk`.
**WSL:** para que se abra la ventana necesitas WSLg (Windows 11) o un servidor X. Si no, usa el Python de Windows.

### 2.5 Verifica la instalación
```bash
python verificar.py
```
**Formato esperado cuando todo está bien** (con clave configurada):
```text
NEXO · verificación de la instalación

 ✔ Python 3.12.3 (se necesita 3.10 o superior)
 ✔ pytest instalado
 ✔ python-dotenv instalado
 ✔ httpx instalado
 ✔ tenacity instalado
 ✔ Tkinter disponible (ventana gráfica)
 ✔ .env está en .gitignore (la clave no se subirá a GitHub)
 ✔ Clave encontrada (gsk...abcd), modelo openai/gpt-oss-120b, máx. 1024 tokens, razonamiento low

8 correctas · 0 avisos · 0 errores
Todo listo. Prueba: python main.py
```
**Salida real** en una máquina a medio instalar y sin clave (así se ven los avisos; no impiden usar lo que sí está listo):
```text
 ✔ Python 3.12.3 (se necesita 3.10 o superior)
 ⚠ pytest NO instalado (solo para las pruebas) → pip install pytest
 ✔ python-dotenv instalado
 ⚠ httpx NO instalado (necesario para el modelo llm) → pip install httpx
 ⚠ tenacity NO instalado (necesario para el modelo llm) → pip install tenacity
 ⚠ Tkinter NO disponible: solo afecta a --gui → Ubuntu/WSL: sudo apt install python3-tk
 ✔ .env está en .gitignore (la clave no se subirá a GitHub)
 ⚠ Falta LLM_API_KEY. Copia .env.example como .env y escribe tu clave. (sin clave, el modelo llm no estará disponible; el resto funciona)

3 correctas · 5 avisos · 0 errores
```
- ✔ = bien · ⚠ = aviso (limita algo opcional) · ✘ = error (hay que arreglarlo; el programa sale con código 1).

---

## 3. Probar SIN clave (debe funcionar ya)

### 3.1 Pruebas automáticas
```bash
pytest
```
**Qué debes ver:** una línea final del estilo `NNN passed in X.XXs`, **sin** `failed` ni `error`. Son más de 200 pruebas
(las 65 del proyecto original más las nuevas del Tema 2); el número exacto no importa, lo importante es **0 fallos**.
Si no tienes `node` o Playwright aparecerá también `N skipped` (omitidas): **no es un fallo**, solo son las pruebas opcionales de la interfaz web.
Ninguna usa internet ni gasta dinero (usan clientes HTTP falsos y un servidor local).
Si `pytest` no se reconoce: `python -m pytest`.

Comprobación de entrega de la guía del Tema 2 (también vale con pytest):
```bash
python -m unittest tests.test_aceptacion_llm -v
```
Debe mostrar 5 pruebas en `ok` y terminar en `OK`.

### 3.2 Consola
```bash
python main.py
```
**Salida real** (lo que escribes va detrás de `tú > `; aquí lo he enviado por tubería, por eso no se ve eco de lo tecleado):
```text
╭──────────────────────────────────────╮
│ 🤖 NEXO · asistente de TechNova      │
│ Escribe /herramientas o /salir       │
╰──────────────────────────────────────╯
tú > hola
NEXO > ¡Hola! Soy NEXO, ¿en qué te ayudo?
tú > cuánto es 12 x 8
🔧 calculadora(a=12, b=8, operacion='*')
NEXO > El resultado es 12 * 8 = 96. ¿Necesitas algo más?
tú > convierte 100 USD a EUR
🔧 conversor_moneda(cantidad=100, origen='USD', destino='EUR')
NEXO > 100 USD = 92.00 EUR.
tú > cuánto tarda el envío
🔧 buscador_faq(pregunta='cuanto tarda el envio')
NEXO > Según nuestra información: Los envíos tardan 24-48 h en península y 3-5 días en islas.
tú > /modelo eco
✔ Modelo cambiado a ModeloEco
tú > hola eco
NEXO > Has dicho: hola eco
tú > /modelo llm
⚠ El modelo llm no está disponible: copia .env.example como .env y escribe tu LLM_API_KEY.
tú > /stats
📊 Ejecuciones de herramientas: 1
  - calculadora: 1 usos, 0 fallos
🧠 LLM: 0 peticiones · 0 tokens de entrada · 0 de salida · coste 0.000000 EUR
tú > /salir
👋 ¡Hasta pronto!
```
(Los números de `/stats` dependen de tu historial en `datos/uso.csv`.)

| Comando del chat | Qué hace |
|---|---|
| `/herramientas` | Lista las herramientas |
| `/modelo eco`, `/modelo reglas`, `/modelo llm` | Cambia de modelo en caliente |
| `/stats` | Resumen de uso de herramientas y del LLM |
| `/guardar` | Guarda la conversación en `datos/conversaciones/` |
| `/salir` | Termina |

La primera vez se crea sola la carpeta `datos/`.

### 3.3 Ventana gráfica (robot animado)
```bash
python main.py --gui
```
**Esquema de cómo debería verse** (no es una captura: yo no pude abrir la ventana; colores y proporciones pueden variar):
```text
┌───────────────────────────────────────────────────────────────┐
│ NEXO · asistente de TechNova                            ─ □ ✕ │
├───────────────┬───────────────────────────────────────────────┤
│   .—[●]—.     │ Escribe un mensaje y pulsa Enter. Prueba …    │
│  ( o   o )    │ tú: 2 + 2                                     │
│  (  ───  )    │ NEXO: El resultado es 2 + 2 = 4. ¿Necesitas…  │
│   robot       │ 🔧 calculadora(a=2, b=2, operacion='+')       │
│    Listo      │                                               │
│               │                                               │
│ Modelo        │                                               │
│ [reglas    ▾] │                                               │
│ [Nueva conv.] │                                               │
│ LLM: …        ├──────────────────────────────────┬────────────┤
│               │ [ escribe aquí…                ] │  [ Enviar ]│
└───────────────┴──────────────────────────────────┴────────────┘
```
| Estado del robot | Cuándo | Qué se ve |
|---|---|---|
| **Listo** | Esperando | Flota suavemente, parpadea cada ~3 s, sonríe, antena gris |
| **Pensando…** | Desde que envías hasta la primera letra | Pupilas girando, cejas, boca «o», antena naranja que parpadea, burbujas que aparecen una a una |
| **Hablando** | Mientras se escribe la respuesta | Boca que se abre y cierra, ondas de sonido a los lados, antena verde |

Prueba en la ventana:
1. Escribe `hola` y Enter → el robot piensa un instante, luego habla y el texto se escribe letra a letra.
2. Escribe `2 + 2` → aparece debajo `🔧 calculadora(...)`.
3. Mientras NEXO responde, el campo de texto y los botones están desactivados; se reactivan al terminar.
4. Desplegable → `eco` → nota gris «✔ Modelo cambiado a ModeloEco».
5. Desplegable → `llm` sin clave → aviso en gris y el desplegable vuelve al modelo anterior.

Si no abre: mira el apartado 8 (Tkinter / pantalla).

### 3.4 Versión web (en el navegador)
```bash
python main.py --web                       # arranca y abre http://127.0.0.1:8000 en tu navegador
python main.py --web --puerto 8081         # otro puerto si el 8000 está ocupado
python main.py --web --no-abrir            # no abre el navegador; entra tú a la dirección que imprime
```
En la terminal verás `NEXO web en http://127.0.0.1:8000  (Ctrl+C para parar)`. La página es la misma interfaz que la de escritorio
(robot animado, conversación, desplegable de modelo, botón de nueva conversación), pero **no usa Tkinter ni instala nada**:
el servidor es de la biblioteca estándar de Python. Para pararlo, `Ctrl+C` en la terminal.

**Capturas reales** (hechas con un Chromium sin cabeza; en las dos del robot, la respuesta la da un modelo de demostración lento
para poder fotografiar los estados, no el LLM real). Son anteriores al cambio de color: el robot actual es más azul (apartado 5.7):

![Conversación con herramientas: el robot en reposo («Listo»), con la sonrisa y la antena gris](img/web_conversacion.png)

![Pensando: pupilas girando, cejas, boca «o», antena naranja y burbujas de pensamiento; controles desactivados](img/web_pensando.png)

![Hablando: boca que se abre y cierra, ondas de sonido, antena verde, y el texto escribiéndose letra a letra](img/web_hablando.png)

![En un móvil: el robot pasa a una fila compacta y todo cabe en una pantalla](img/web_movil.png)

Prueba en el navegador:
1. Escribe `hola` y Enter → el robot **piensa** un instante, luego **habla** y el texto se escribe letra a letra; después vuelve a «Listo».
2. Escribe `2 + 2` → debajo de la respuesta aparece `🔧 calculadora(...)`.
3. Mientras NEXO responde, el campo de texto, «Enviar», el desplegable y «Nueva conversación» están desactivados.
4. Desplegable → `llm` sin clave → aviso en rojo y el desplegable vuelve a `reglas`. (La opción se muestra como «llm (sin clave)».)
5. «Nueva conversación» → se vacía la pantalla.
6. Recarga la página con una conversación empezada → te avisa de que la conversación anterior sigue en memoria del servidor.

**Seguridad (por qué solo funciona en tu ordenador).** El servidor no tiene contraseña y, con el modelo `llm`, gasta tu saldo. Por eso:
solo escucha en `127.0.0.1`/`localhost` (no se puede cambiar a otra dirección), rechaza peticiones cuyo `Host` u `Origin` no sean los suyos
(frena que otra web abierta en tu navegador le mande mensajes), exige JSON, limita el tamaño de los mensajes (2 000 caracteres) y
aplica una política CSP sin scripts en línea. El texto del modelo se muestra siempre como texto, nunca como HTML.
**No lo expongas a internet ni a tu red local** (por ejemplo con túneles): no está pensado para eso.

**WSL:** abre en el navegador de Windows `http://localhost:8000` (WSL 2 reenvía `localhost`).

### 3.5 Comparador sin clave
```bash
python comparar_modelos.py
```
**Salida real:** `ERROR (ErrorConfiguracion): Falta LLM_API_KEY. Copia .env.example como .env y escribe tu clave.` (sale con error claro; no rompe nada).

---

## 4. Conectar con Groq (`openai/gpt-oss-120b`)

### 4.1 Consigue la clave
1. Entra en <https://console.groq.com> y crea una cuenta (o inicia sesión).
2. Ve a <https://console.groq.com/keys> → **Create API Key** → ponle un nombre (p. ej. `nexo`) → copia la clave (`gsk_...`).
   **Solo se muestra una vez**: si la pierdes, crea otra.
3. El plan gratuito basta para probar, pero tiene límites de peticiones y tokens por minuto y por día: míralos en <https://console.groq.com/settings/limits>.

### 4.2 Crea el `.env`
```bash
cp .env.example .env        # Windows cmd: copy .env.example .env
```
Abre `.env` y pega tu clave (sin comillas ni espacios). El resto ya viene preparado para Groq:
```text
LLM_API_KEY=gsk_...tu-clave-real...
LLM_API_URL=https://api.groq.com/openai/v1/chat/completions
LLM_MODELO=openai/gpt-oss-120b
LLM_MAX_TOKENS=1024
LLM_REASONING_EFFORT=low
LLM_HERRAMIENTAS=si
NEXO_LIMITE_CONVERSACION=2000
LLM_PRECIO_ENTRADA_1K=0.00015
LLM_PRECIO_SALIDA_1K=0.0006
LLM_MONEDA=USD
```
- **`LLM_MAX_TOKENS` importa:** `gpt-oss-120b` es un modelo de *razonamiento*: «piensa» antes de contestar y ese pensamiento cuenta como salida.
  Con el límite antiguo de 150 tokens puede gastarlo todo pensando y devolver una respuesta vacía (NEXO lo detecta y te dice que lo subas).
- **`LLM_REASONING_EFFORT`:** `low` (rápido y barato), `medium` o `high`. NEXO también pide no recibir el pensamiento (`include_reasoning: false`);
  los tokens se gastan igual. Déjalo vacío si cambias a un modelo que no sea de razonamiento.
- **`LLM_HERRAMIENTAS`:** `si` (por defecto) deja que el modelo use la calculadora, el reloj, la FAQ y las skills; `no` lo convierte en un chat simple (útil si tu modelo da error 400 con herramientas).
- **`NEXO_LIMITE_CONVERSACION`:** tokens (estimados) que guarda una conversación antes de resumir lo antiguo (2000 por defecto; las skills ocupan ~150 cada una).
- **Precios:** son orientativos (0,15 $ / 0,60 $ por millón de tokens de entrada / salida); verifícalos en <https://groq.com/pricing>.
- Para otro proveedor compatible con OpenAI cambia `LLM_API_URL`, `LLM_MODELO` y `LLM_CAMPO_LIMITE=max_tokens`. **No lo he probado.**
- **Seguridad:** `.env` está en `.gitignore`, no lo subas ni lo compartas. Si se filtra una clave, bórrala en la consola de Groq y crea otra.

### 4.3 Comprueba la configuración
```bash
python configuracion.py
```
| Situación | Salida |
|---|---|
| Sin `.env` o con la clave de ejemplo | `ERROR de configuración: Falta LLM_API_KEY. Copia .env.example como .env y escribe tu clave.` |
| Clave puesta | `OK -> clave gsk...abcd \| modelo openai/gpt-oss-120b \| url https://api.groq.com/openai/v1/chat/completions` y debajo `max_tokens 1024 \| reasoning_effort low` |
| Valor inválido (p. ej. `LLM_MAX_TOKENS=abc`) | `ERROR de configuración: LLM_MAX_TOKENS debe ser un número (recibido: 'abc')` |

(La clave sale siempre enmascarada: solo los 3 primeros y los 4 últimos caracteres.)

### 4.4 Petición real mínima
```bash
python verificar.py --llm
```
**Formato esperado:** una línea más, `✔ El LLM respondió «ok» (N tokens de entrada + M de salida)`.
Si falla verás `✘ El LLM falló: ErrorProveedor: ...` con el código HTTP y una línea `→` con qué hacer (ver también el apartado 8):
```text
 ✘ El LLM falló: ErrorProveedor: La API respondió con el código 401: ...
     → La clave no es válida o fue revocada: crea otra en https://console.groq.com/keys y cópiala en .env (sin comillas ni espacios).
```

---

## 5. Probar CON clave

### 5.1 Streaming desde un script
```bash
python probar_llm.py "Cuéntame algo largo sobre los tokens"
```
**Formato esperado:** el texto va apareciendo **poco a poco** (el primer trozo en torno a 1 segundo) y al final una línea:
```text
[tokens: 28 entrada + 61 salida | acumulado: {'peticiones': 1, 'tokens_entrada': 28, 'tokens_salida': 61, 'coste': 0.000488}]
```
`python probar_llm.py --sin-stream "..."` espera y muestra todo de golpe (mismo texto final).

### 5.2 Chat con el LLM
```text
tú > /modelo llm
✔ Modelo cambiado a ModeloLLM (respuesta en streaming; usa herramientas y skills)
tú > Explica en una frase qué es un token
NEXO > Un token es un fragmento de texto (palabra o parte de ella) que el modelo procesa…   ← aparece poco a poco
   🧮 28 tokens de entrada + 34 de salida
tú > /stats
🧠 LLM: 1 peticiones · 28 tokens de entrada · 34 de salida · coste 0.000025 USD
```
*(Formato esperado; los números y el texto serán distintos.)* Si hay un fallo temporal verás `⏳ Fallo temporal (...); reintentando…`
y luego la respuesta normal.

### 5.3 Registro de tokens y coste
Tras unas preguntas existe `datos/uso_llm.csv`:
```text
fecha,modelo,pregunta,tokens_entrada,tokens_salida,estimado,coste
2026-11-18T10:15:02,openai/gpt-oss-120b,¿Qué es un token?,28,61,False,0.000041
```
- `estimado=False` → los tokens los informó la API; `True` → los calculó NEXO.
- `coste = (entrada × LLM_PRECIO_ENTRADA_1K + salida × LLM_PRECIO_SALIDA_1K) / 1000`. Con los valores de `.env.example` (0,15 $ y 0,60 $ por millón de
  tokens) el ejemplo de arriba cuesta 0,000041 $. **Esos precios son orientativos: compruébalos en <https://groq.com/pricing>.** Sin precios en `.env`
  se usa la tarifa de la guía del curso (solo salida, 0,008 €/1000).
- Con un modelo de razonamiento, `tokens_salida` **incluye los tokens de «pensamiento»** aunque no se muestren, así que será mayor que las palabras que ves.
- `datos/uso.csv` (herramientas) y `datos/uso_llm.csv` (LLM) son archivos distintos a propósito.

### 5.4 Comparación reglas vs LLM
```bash
python comparar_modelos.py
```
Imprime una tabla (pregunta | reglas | LLM), la media de milisegundos por modelo y guarda `datos/comparacion.csv`.
**La columna de las reglas es salida real:**

| # | Pregunta | ModeloReglas (real) |
|---|---|---|
| 1 | Hola, ¿quién eres? | ¡Hola! Soy NEXO, ¿en qué te ayudo? |
| 2 | ¿Cuánto es 12 x 8? | El resultado es 12 * 8 = 96. ¿Necesitas algo más? |
| 3 | Convierte 100 USD a EUR | 100 USD = 92.00 EUR. |
| 4 | ¿Cuánto tarda el envío de un pedido? | Según nuestra información: Los envíos tardan 24-48 h en península y 3-5 días en islas. |
| 5 | ¿Cómo puedo devolver un producto? | Según nuestra información: Tienes 30 días para devolver el producto sin dar explicaciones. |
| 6 | ¿Cuál es el horario de atención? | Según nuestra información: Atendemos de lunes a viernes de 9:00 a 18:00. |
| 7 | ¿Qué métodos de pago aceptáis? | Según nuestra información: Aceptamos tarjeta, Bizum y PayPal. |
| 8 | Explica en una frase qué es un token en un LLM | No estoy seguro, ¿puedes reformularlo? |
| 9 | Recomiéndame un portátil para programar | No estoy seguro, ¿puedes reformularlo? |
| 10 | ¿Cuánto es 15 / 0? | No he podido completar la operación. Error: No se puede dividir entre 0 |

La columna del LLM **no la conozco**: la generarás tú. Lo previsible por el diseño (no por haberlo medido): el LLM responderá a la 8 y la 9, tardará más,
gastará tokens y **decidirá él** si usa la calculadora (ahora tiene herramientas: Paso 14), así que las preguntas 2 y 10 son donde más puede variar de una ejecución a otra.
Con eso rellenas `docs/CONCLUSIONES.md`.

### 5.5 Ventana de escritorio con el LLM
`python main.py --gui` → desplegable `llm` → pregunta algo largo: el robot **piensa** mientras espera, **habla** al llegar los trozos y debajo
aparece `🧮 tokens`; en el lateral se actualiza `LLM: N peticiones … coste …`.

### 5.6 Web con el LLM
`python main.py --web` → desplegable `llm` → pregunta algo largo. Igual que en la ventana: el robot **piensa** mientras espera, **habla** al llegar los
trozos (que aparecen en cuanto el servidor los recibe) y debajo se muestra `🧮 tokens`; en el lateral se actualiza
`LLM: N peticiones · … tokens · coste …`. Si la API falla un momento verás `⏳ Fallo temporal (...); reintentando…`.

### 5.7 Personajes, voz de mago, modo admin y `/presentate` (web)
En la web cada modelo tiene su personaje: **robot azul** (`reglas`), **piedra hueca** que hace eco (`eco`) y **mago** (`llm`).
En la captura: fila 1, robot y piedra; filas 2 y 3, el mago con temperatura 0, 0,5 y 1 (cada uno en reposo · pensando · hablando):

![Los tres personajes y sus estados](img/web_personajes.png)

1. Desplegable `llm`: aparece el mago y el botón **🔊 Voz del mago: sí**. Escribe `/presentate` → el mago se presenta con prosa al estilo de Tolkien
   y **habla** con voz grave y lenta (la del navegador; la animación de hablar dura mientras suena la voz).
2. Haz **3 clics seguidos sobre el personaje** → panel **🔧 Modo admin**: barra de **temperatura** (0 = mago blanco, 1 = mago gris),
   **máx. tokens** y **reasoning effort**. Al soltar verás `✔ Aplicado: …`; valen para el siguiente mensaje. 3 clics más (o «Cerrar modo admin») lo ocultan.

![El mago con el panel de modo admin](img/web_admin_mago.png)

Con `reglas` o `eco`, `/presentate` solo avisa de que es del mago. En la consola (`python main.py`) también existe `/presentate` con `/modelo llm`.
**El modo admin no es una contraseña** (cualquiera puede hacer los 3 clics); el servidor valida los valores. Detalles y límites: [PASO_12](pasos/PASO_12.md).

---

## 6. Resumen: comando → qué debes ver

| Comando | Debes ver | ¿Clave? |
|---|---|---|
| `python verificar.py` | Lista con ✔/⚠/✘ y `N correctas · N avisos · 0 errores` | No |
| `pytest` | `NNN passed`, 0 failed | No |
| `python -m unittest tests.test_aceptacion_llm` | 5 tests `ok` → `OK` | No |
| `python main.py` | Cartel `🤖 NEXO` y prompt `tú >`; `hola` → saludo | No |
| `python main.py --gui` | Ventana con robot, chat, desplegable de modelo | No |
| `python main.py --web` | `NEXO web en http://127.0.0.1:8000`; en el navegador, página con robot, chat y desplegable | No |
| `python configuracion.py` | `ERROR…` sin clave / `OK -> clave gsk...abcd` con clave | Para el OK |
| `python verificar.py --llm` | `✔ El LLM respondió «ok»…` | **Sí** |
| `python probar_llm.py "..."` | Texto que aparece poco a poco + línea de tokens | **Sí** |
| `/modelo llm` en el chat | Respuesta en streaming + `🧮 tokens` | **Sí** |
| `python comparar_modelos.py` | Tabla de 10 preguntas + `datos/comparacion.csv` | **Sí** |

---

## 7. Qué comprueban las pruebas automáticas

| Grupo | Qué garantiza |
|---|---|
| `test_arquitectura.py` | El dominio y los servicios no usan `print`/`input` (la E/S vive en `presentacion/`) |
| `test_configuracion.py` | Falta de clave, clave de ejemplo, clave enmascarada |
| `dominio/test_validacion.py` | Mensajes vacíos, primer rol `usuario`, `max_tokens > 0`, `0 ≤ temperature ≤ 2` |
| `dominio/test_modelo_llm.py` | Petición y cabecera correctas, traducción de roles, errores HTTP sin filtrar la clave |
| `dominio/test_reintentos.py` | 429/5xx/red se reintentan (5 intentos); 400/401 no |
| `dominio/test_streaming.py` | Lectura SSE (`data:`/`[DONE]`), sin duplicar texto si se corta |
| `dominio/test_uso.py`, `test_registro_modelo.py`, `persistencia/test_registro_uso_llm.py` | Tokens reales o estimados, coste, CSV, resumen |
| `presentacion/test_chat_llm.py`, `servicios/test_comparador.py`, `test_main_llm.py` | `/modelo llm`, comparación de 10 preguntas, arranque con/sin clave |
| `presentacion/test_maquina_chat.py`, `test_avatar.py`, `test_chat_tkinter.py` | Estados del robot, dibujo dentro del lienzo, ventana (con Tkinter simulado) |
| `presentacion/test_servidor_web.py` | Servidor web con peticiones HTTP reales: streaming, errores, `409` si está ocupado, rechazo de `Host`/`Origin` ajenos |
| `presentacion/test_nexo_js.py` (+ `nexo.test.js`) | La lógica JavaScript del robot y del texto que se escribe (necesita `node`; si no está, se omite) |
| `presentacion/test_web_navegador.py`, `test_web_personajes.py` | **Opcional**: la página en un Chromium real (estados del robot, streaming, XSS, móvil, personajes por modelo, color del mago, 3 clics, voz simulada, `/presentate`). Necesita `pip install playwright` y `playwright install chromium`; si no, se omiten |
| `presentacion/test_admin_y_presentate.py`, `servicios/test_comandos_llm.py` | `POST /api/ajustes` (valida y aplica temperatura, max tokens y reasoning effort) y `/presentate` (envía el prompt al LLM; sin llm solo avisa) |
| `test_aceptacion_llm.py` | Las 3 comprobaciones de la guía + coste + que no hay claves en el repositorio |
| `test_verificar.py` | El script de verificación |

---

## 8. Problemas frecuentes

| Síntoma | Causa probable | Solución |
|---|---|---|
| `ModuleNotFoundError: dotenv` (o `httpx`, `tenacity`) | No instalaste las dependencias, o el entorno virtual no está activo | Activa `.venv` y `pip install -r requirements.txt` |
| `pytest: command not found` | Entorno sin pytest | `python -m pytest` o `pip install pytest` |
| `Falta LLM_API_KEY` | No hay `.env`, o sigue con la clave de ejemplo | `cp .env.example .env` y pon tu clave; el `.env` debe estar en la carpeta donde está `main.py` |
| `ErrorProveedor ... código 401` | Clave incorrecta o revocada | Crea otra en <https://console.groq.com/keys>; revisa `LLM_API_KEY` (sin comillas ni espacios) |
| `ErrorProveedor ... código 429` tras ~15 s | Límite de peticiones/tokens por minuto o por día (plan gratuito). NEXO reintentó 5 veces | Espera un poco, baja `LLM_MAX_TOKENS`/`LLM_REASONING_EFFORT` o mira <https://console.groq.com/settings/limits> |
| `ErrorProveedor ... código 413` | Una sola petición supera tu límite de tokens por minuto | Baja `LLM_MAX_TOKENS` o abre `/nueva` (conversación más corta) |
| `ErrorProveedor ... código 400` o `404` | Modelo inexistente, URL incorrecta o valor de `LLM_REASONING_EFFORT` / `LLM_CAMPO_LIMITE` que el modelo no acepta | `LLM_API_URL` debe acabar en `/chat/completions`, `LLM_MODELO=openai/gpt-oss-120b`; si usas otro modelo deja `LLM_REASONING_EFFORT` vacío |
| `Error de red al contactar con la API` | Sin internet, firewall o proxy | Comprueba la conexión; en WSL revisa la red |
| `El modelo agotó el límite de N tokens sin llegar a responder` | El modelo de razonamiento gastó todo pensando | Sube `LLM_MAX_TOKENS` (p. ej. 2048) o pon `LLM_REASONING_EFFORT=low` |
| Respuesta cortada a mitad | `LLM_MAX_TOKENS` bajo | Súbelo en `.env` |
| `Configuración inválida en .env` al arrancar | Un valor opcional está mal escrito | Mira el nombre de la variable en el mensaje; `python verificar.py` lo repite |
| `estimado=True` en el CSV | Tu proveedor no informa de tokens en streaming | Normal; los valores son aproximados |
| `Falta Tkinter` | Tkinter no instalado | Ubuntu/WSL: `sudo apt install python3-tk` |
| `PermissionError: ... 'datos'` | Una versión anterior guardaba `datos/` en la carpeta desde donde lanzabas el script (p. ej. una sin permiso de escritura) | Ya corregido: `datos/` va siempre dentro de la carpeta del proyecto (`rutas.py`). Comprueba que tienes permiso de escritura en esa carpeta |
| El mago no suena o la voz no es grave | El navegador no tiene voz en español, o el sistema está en silencio | Comprueba el botón «🔊 Voz del mago: sí» y el volumen; instala una voz masculina en español en tu sistema; ajusta `pitch`/`rate` en `nexo.js` |
| El panel admin no aparece | Hacen falta 3 clics **seguidos** (menos de 0,7 s entre ellos) sobre el dibujo | Repite los clics más rápido |
| `No se pudo abrir la ventana: no display name…` | WSL sin pantalla | Windows 11 con WSLg actualizado (`wsl --update`) o ejecuta con el Python de Windows |
| La ventana abre pero el robot se ve raro o muy rápido | No he podido verla | Ajusta constantes: `AvatarRobot` (colores), `MaquinaChat(velocidad=…)`, `VentanaChat.MS_FOTOGRAMA` |
| `No se pudo abrir el puerto 8000: Address already in use` | Otro programa (o otro NEXO) usa ese puerto | `python main.py --web --puerto 8081` |
| El navegador dice «no se puede conectar» | El servidor no está en marcha o es otro puerto | Mira la terminal: debe mostrar `NEXO web en http://127.0.0.1:PUERTO` |
| La página responde `Host no permitido` (403) | Entraste por otro nombre o IP (p. ej. la IP de tu red) | Usa `http://127.0.0.1:PUERTO` o `http://localhost:PUERTO` |
| `NEXO está respondiendo; espera a que termine` (409) | Hay otra pestaña con un mensaje en curso | Espera a que acabe; el servidor atiende una conversación a la vez |
| El texto de la web tarda en escribirse con la pestaña en segundo plano | Los navegadores frenan las animaciones de pestañas ocultas | Normal: al volver a la pestaña termina de escribirse |
| `--web` no abre el navegador (WSL, servidor sin pantalla) | No hay navegador por defecto | Abre tú la dirección que imprime la terminal o usa `--no-abrir` |
| `git status` muestra `.env` | `.gitignore` incompleto | Debe contener la línea `.env` (`python verificar.py` lo comprueba) |

---

## 9. Mapa del proyecto

```text
NEXO/
├─ main.py                  ÚNICO sitio donde se unen las piezas (consola o --gui)
├─ configuracion.py         Lee .env (clave, URL, modelo); nunca imprime la clave completa
├─ verificar.py             Comprueba la instalación (--llm = petición real)
├─ probar_llm.py            Prueba rápida del LLM con streaming
├─ comparar_modelos.py      10 preguntas a ModeloReglas y ModeloLLM → datos/comparacion.csv
├─ .env.example             Plantilla SIN clave real (la que sí se sube a Git)
├─ requirements.txt  .gitignore  pytest.ini  README.md
├─ dominio/                 Lógica pura (sin E/S)
│   ├─ mensaje.py  herramientas.py  excepciones.py
│   ├─ skills.py            Skill, CatalogoSkills y la herramienta usar_skill
│   ├─ modelos.py           ModeloEco, ModeloReglas y ModeloLLM
│   ├─ validacion.py        validar_peticion(...)
│   └─ uso.py               UsoLLM, Tarifa, estimar_tokens
├─ servicios/
│   ├─ agente.py            Bucle modelo ↔ herramientas
│   ├─ instrucciones.py     Mensaje de sistema del modelo llm (quién es NEXO + lista de skills)
│   └─ comparador.py        Mismas preguntas a varios agentes
├─ persistencia/
│   ├─ repositorio_conversaciones.py   /guardar
│   ├─ registro_uso.py                 datos/uso.csv (herramientas)
│   ├─ registro_uso_llm.py             datos/uso_llm.csv (tokens y coste)
│   └─ repositorio_skills.py           lee skills/*.md
├─ presentacion/
│   ├─ chat_consola.py      Consola
│   ├─ chat_tkinter.py      Ventana de escritorio
│   ├─ servidor_web.py      Servidor web local (biblioteca estándar)
│   ├─ web/                 index.html · estilo.css · nexo.js (robot SVG animado)
│   ├─ avatar.py            Robot dibujado con formas
│   └─ maquina_chat.py      Estados del robot + efecto máquina de escribir (versión Tkinter)
├─ skills/                  Guías (.md) que el modelo llm carga con usar_skill; añade las tuyas
├─ tests/                   Pruebas (espejo de las carpetas anteriores)
├─ datos/                   Se crea sola; NO se sube a Git
└─ docs/                    Esta guía, CONCLUSIONES.md, diagrama y pasos/PASO_1 … PASO_14
```
Regla de capas: `dominio` no depende de nadie; la E/S (`print`, `input`, ventanas) solo está en `presentacion/` y en los scripts de la raíz.

---

## 10. Documentación paso a paso (cómo se construyó)

Cada paso se puede entender y probar por separado. Todos tienen su archivo en `docs/pasos/` con *qué se hizo*, *cómo probarlo* y *resultado esperado*.

| Paso | Qué añade | Prueba rápida de ese paso |
|---|---|---|
| [1](pasos/PASO_1.md) | Entorno: `.env`, `.gitignore`, `configuracion.py` | `python configuracion.py` |
| [2](pasos/PASO_2.md) | Validación de la petición | `pytest tests/dominio/test_validacion.py` |
| [3](pasos/PASO_3.md) | `ModeloLLM` básico (sin streaming) | `pytest tests/dominio/test_modelo_llm.py` · `python probar_llm.py --sin-stream` |
| [4](pasos/PASO_4.md) | Reintentos con `tenacity` | `pytest tests/dominio/test_reintentos.py` |
| [5](pasos/PASO_5.md) | Streaming real (SSE) | `pytest tests/dominio/test_streaming.py` · `python probar_llm.py` |
| [6](pasos/PASO_6.md) | Registro de tokens y coste | `pytest tests/persistencia/test_registro_uso_llm.py` · mirar `datos/uso_llm.csv` |
| [7](pasos/PASO_7.md) | Integración en el chat y comparación | `/modelo llm` · `python comparar_modelos.py` |
| [8](pasos/PASO_8.md) | Pruebas de entrega, README y conclusiones | `python -m unittest tests.test_aceptacion_llm` |
| [9](pasos/PASO_9.md) | Ventana Tkinter con robot animado | `python main.py --gui` |
| [10](pasos/PASO_10.md) | Versión web con robot animado | `python main.py --web` · `pytest tests/presentacion/test_servidor_web.py` |
| [11](pasos/PASO_11.md) | Conectar con Groq (`openai/gpt-oss-120b`) | `python verificar.py --llm` |
| [12](pasos/PASO_12.md) | Personajes por modelo, voz de mago, modo admin y `/presentate` | `python main.py --web` · `pytest tests/presentacion/test_web_personajes.py` |
| [13](pasos/PASO_13.md) | Añadir una herramienta (el reloj) | `python main.py` → «qué hora es» |
| [14](pasos/PASO_14.md) | El modelo llm usa herramientas y skills (function calling) | `python verificar.py --llm` · `pytest tests/dominio/test_llm_herramientas.py` |

---

## 11. Límites conocidos (honestidad)

- El modelo `llm` usa herramientas y skills (*function calling*), pero **eso tampoco se ha probado contra Groq real** (solo con clientes falsos que imitan su formato): empieza por `python verificar.py --llm`. El modelo decide si usa una herramienta; puede no hacerlo. Más límites en [PASO_14](pasos/PASO_14.md).
- **Nunca se ha ejecutado contra una API real** durante la construcción (sin red ni clave); todo se probó con clientes falsos.
  La primera ejecución real es tuya (`python verificar.py --llm`). Lo de Groq está escrito según su documentación, **sin comprobarlo con su servidor**:
  el campo `max_completion_tokens`, `reasoning_effort`, `include_reasoning: false` y la lectura del uso de tokens (`usage` y el antiguo `x_groq.usage`). Si Groq rechaza alguno, el apartado 8 dice qué variable cambiar.
- Las pruebas se verificaron con sustitutos mínimos de `pytest` y `tenacity`; ejecuta el `pytest` real.
- La ventana de escritorio (Tkinter) **no se ha visto** funcionando; la lógica sí está probada.
- **La voz del mago nunca se ha oído** (sin audio en el entorno de pruebas): solo se verificó que la página la pide con tono grave, ritmo lento y voz española. No imita a ningún actor; depende de las voces de tu sistema. Los personajes (robot, piedra, mago) y el modo admin solo existen en la web, no en la ventana de Tkinter.
- La interfaz **web** sí se ha probado en un Chromium real (pruebas y capturas del apartado 3.4), pero **no** en Firefox, Safari ni en un móvil físico, ni con el LLM real. Atiende una conversación a la vez y no tiene contraseña: solo para uso local.
- Solo he podido ejecutar el proyecto con **Python 3.12**; el mínimo 3.10 es una estimación (no uso sintaxis más nueva), no una comprobación.
- Los precios de `.env.example` son orientativos (de terceros, no de Groq directamente): verifícalos. Sin precios en `.env` la tarifa es la de la guía del curso (solo salida, 0,008 €/1000).
- Los límites del plan gratuito de Groq cambian: consúltalos en tu consola; NEXO no los conoce, solo reacciona a los `429`/`413`.
- `docs/CONCLUSIONES.md` está rellenado con la primera ejecución (LLM sin herramientas, datos en `docs/evidencias/`); queda pendiente la segunda ejecución con las herramientas del Paso 14.
- Falta el **ejercicio 6** de la guía (cuaderno del Tema 2: BPE, softmax, top-k/p): no lo he visto y no está hecho.
- `docs/diagrama_clases_NEXO.drawio` es el diagrama editable del Nivel 3; `docs/diagrama_clases.png` y el bloque Mermaid del README incluyen también el Tema 2 y el Paso 14.

---

## 12. Checklist antes de subir a GitHub

- [ ] `python verificar.py` → 0 errores
- [ ] `pytest` → 0 failed
- [ ] `python -m unittest tests.test_aceptacion_llm` → OK
- [ ] `python main.py --web` → la página carga y `hola` obtiene respuesta
- [ ] `git status` → no aparecen `.env` ni `datos/`
- [ ] Pegado en el README **una salida real** del chat con `llm` (sustituye el ejemplo de formato)
- [ ] `docs/CONCLUSIONES.md` rellenado con tus números
- [ ] Revisada la sección «Uso de la IA» del README (cuéntalo tal como lo has usado tú)
