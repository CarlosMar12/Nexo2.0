# Paso 9 · Ventana de escritorio con avatar animado (Tkinter)

## Qué se ha hecho
| Archivo | Qué es |
|---|---|
| `presentacion/maquina_chat.py` | Lógica sin Tkinter: estados `reposo → pensando → hablando → reposo` y efecto «máquina de escribir». |
| `presentacion/avatar.py` | `AvatarRobot`: dibuja el robot en un `Canvas` con formas (no hacen falta imágenes). |
| `presentacion/chat_tkinter.py` | `VentanaChat`: avatar + conversación + entrada + selector de modelo + botón nueva conversación. |
| `main.py` | `python main.py --gui` abre la ventana (sin `--gui` sigue la consola). Si falta Tkinter o pantalla, explica qué hacer. |
| Tests | `test_maquina_chat.py` (8), `test_avatar.py` (9), `test_chat_tkinter.py` (14, con tkinter simulado). |

## Las animaciones
| Estado | Cuándo | Qué se ve |
|---|---|---|
| **Reposo** | Esperando tu mensaje | Flota suavemente, parpadea cada ~3 s, sonrisa, antena gris. Etiqueta «Listo». |
| **Pensando** | Desde que envías hasta que sale la primera letra | Pupilas en círculo, cejas, boca «o», antena naranja que parpadea y burbujas de pensamiento que aparecen de una en una. Etiqueta «Pensando…». |
| **Hablando** | Mientras se escribe la respuesta | Boca que se abre y cierra, ondas de sonido a los lados, antena verde. Etiqueta «Hablando». |

- **Mensaje animado:** la respuesta se escribe a ~60 caracteres por segundo. Con el modelo `llm` los trozos del streaming alimentan el mismo
  efecto; si llega mucho texto de golpe acelera para no quedarse atrás.
- **Sin congelarse:** `agente.procesar` va en un hilo; los avisos pasan por una cola y solo el hilo principal toca Tkinter.
- **Errores:** si la API falla, se muestra lo recibido hasta ese momento y el aviso `⚠ ...` en rojo; la ventana no se cierra.

## Cómo probarlo
```bash
sudo apt install python3-tk        # solo Ubuntu/WSL (en Windows/macOS ya viene con Python)
pytest tests/presentacion -v       # máquina, avatar y ventana (no abren ventanas)
python main.py --gui               # la ventana real
```
En la ventana:
1. Escribe `hola` → el robot piensa un instante y luego habla mientras el texto se escribe.
2. Escribe `2 + 2` → verás debajo `🔧 calculadora(...)`.
3. Elige `llm` en el desplegable (con `.env` y clave) y pregunta algo largo → piensa mientras espera y habla al llegar los trozos; después `🧮 tokens`.
4. Elige `llm` sin clave → aviso de que falta `LLM_API_KEY` y el desplegable vuelve al modelo anterior.

## Resultado esperado
Ventana de 880×560 con el robot a la izquierda (cambia de estado según lo anterior) y la conversación a la derecha; mientras NEXO responde,
el campo de texto y los botones quedan desactivados y se reactivan al terminar.

## Lo que NO he podido comprobar
En mi entorno no hay Tkinter ni pantalla, así que **no he visto la ventana**. Las pruebas comprueban la lógica (estados, texto, hilos, errores)
y que el dibujo solo usa métodos del `Canvas` y no se sale del lienzo, pero no cómo se ve. Es normal que haya que retocar colores, tamaños o velocidades:
están como constantes (`AvatarRobot.CABEZA`…, `MaquinaChat(velocidad=...)`, `VentanaChat.MS_FOTOGRAMA`). Si quieres un avatar con imágenes PNG, bastaría con
cambiar `AvatarRobot.dibujar` por `create_image` de cada estado.

> Añadido al final: `python verificar.py` (y `--llm`) comprueba la instalación completa; ver `docs/GUIA_COMPLETA.md`.
