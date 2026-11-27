# Paso 10 · Versión web con robot animado

## Qué se ha hecho
| Archivo | Qué es |
|---|---|
| `presentacion/servidor_web.py` | `ServidorWeb`: servidor HTTP local con la **biblioteca estándar** (sin Flask ni dependencias nuevas). |
| `presentacion/web/index.html` | La página: robot en SVG, conversación, desplegable de modelo, botón de nueva conversación. |
| `presentacion/web/estilo.css` | Estilos, animaciones del robot, modo oscuro, `prefers-reduced-motion` y diseño para móvil. |
| `presentacion/web/nexo.js` | Lógica pura (estados del robot, máquina de escribir, lectura de líneas) + la aplicación del navegador. |
| `main.py` | `python main.py --web [--puerto N] [--no-abrir]`. |
| Tests | `test_servidor_web.py` (21), `test_nexo_js.py` + `nexo.test.js` (10 en JS), `test_web_navegador.py` (12, opcionales). |
| `docs/img/web_*.png` | Capturas reales de la interfaz (Chromium sin cabeza). |

## Cómo funciona
- **Mismo `Agente`** que la consola y la ventana: no se ha tocado el dominio ni los servicios (la E/S sigue solo en `presentacion/`).
- **Streaming:** `POST /api/chat` responde con NDJSON (un evento JSON por línea: `trozo`, `herramienta`, `reintento`, `uso`, `estadisticas`, `fin`/`error`).
  El agente corre en un hilo y el servidor reenvía cada trozo en cuanto llega; el navegador lo va escribiendo con el mismo efecto de máquina de escribir
  (`MaquinaChat` reescrita en JS con el mismo comportamiento que la de Python).
- **Robot:** SVG con CSS; el estado (`reposo`/`pensando`/`hablando`) es un atributo `data-estado` que enciende cada animación.
- **Otros endpoints:** `GET /api/estado`, `POST /api/modelo`, `POST /api/nueva`. Solo una conversación a la vez (`409` si ya está respondiendo).

## Seguridad (importante)
No tiene contraseña y con `llm` gasta tu saldo, así que: solo escucha en `127.0.0.1`/`localhost` (el constructor rechaza otras direcciones),
comprueba `Host` (frena el *DNS rebinding*) y `Origin`/`Sec-Fetch-Site` en los POST (frena que otra web mande peticiones),
exige `Content-Type: application/json`, limita el cuerpo (20 kB) y el mensaje (2 000 caracteres), sirve solo 4 archivos de una lista fija
(sin recorrer carpetas) y envía una política CSP sin scripts en línea. El texto del modelo se pinta con `textContent`, nunca como HTML.

## Errores encontrados y corregidos al probarlo
1. **Carrera del candado:** `/api/modelo` y `/api/nueva` soltaban el candado *después* de responder, y una petición inmediata del navegador podía recibir un `409` falso.
2. **Desborde en móvil:** la cuadrícula `1fr` crecía más que la pantalla (390 px) y aparecía desplazamiento horizontal; ahora usa `minmax(0, 1fr)` y un lateral compacto.
3. **Ligadura de la fuente:** «12 x 8» se veía «12 × 8»; desactivada.

## Cómo probarlo
```bash
python main.py --web                         # abre http://127.0.0.1:8000 (Ctrl+C para parar)
pytest tests/presentacion/test_servidor_web.py -v      # servidor con peticiones HTTP reales (sin internet)
node tests/presentacion/nexo.test.js                    # lógica JavaScript (si tienes node)
# opcional, navegador real:
pip install playwright && playwright install chromium
pytest tests/presentacion/test_web_navegador.py -v
```

## Resultado esperado
- Terminal: `NEXO web en http://127.0.0.1:8000  (Ctrl+C para parar)`.
- Navegador: página con el robot sonriendo («Listo»). Al escribir `hola`: «Pensando.» (cejas, burbujas, antena naranja) → «Hablando» (boca, ondas, antena verde) → «Listo»,
  con el texto escribiéndose letra a letra. Con `2 + 2` aparece además `🔧 calculadora(...)`. Ver las capturas en `docs/img/` y en la guía (apartado 3.4).
- Sin clave, `llm` aparece como «llm (sin clave)» y al elegirlo sale un aviso rojo.

## Qué NO he podido comprobar
Solo se ha probado en Chromium (sin cabeza); no en Firefox, Safari ni en un móvil real. Tampoco con el LLM real (sin red ni clave): el streaming se probó con
un cliente falso que emite el mismo formato SSE. Tkinter sigue sin haberse visto (apartado aparte).
