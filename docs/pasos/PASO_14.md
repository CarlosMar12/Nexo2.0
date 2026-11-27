# Paso 14 — El modelo `llm` usa herramientas y skills de verdad

**Objetivo:** que, con el modelo `llm`, NEXO no solo converse: que **decida él** cuándo usar la calculadora, el conversor, la FAQ o el reloj
(*function calling*), y que pueda cargar **skills** (guías de instrucciones) según lo que le pidas.

## Cómo funciona (un turno completo)
```
tú: "¿qué hora es?"
 1. NEXO → API:  mensajes + mensaje de sistema + esquema JSON de cada herramienta (tools)
 2. API → NEXO:  "quiero llamar a reloj({})"                    (no hay texto, hay una petición)
 3. Agente:      ejecuta Reloj().ejecutar()  →  "Son las 20:45 del viernes 27 de noviembre de 2026."
 4. NEXO → API:  los mismos mensajes + la llamada + el resultado (rol "tool")
 5. API → NEXO:  "Son las 20:45 del viernes."                   (texto final, en streaming)
```
Es el mismo bucle del `Agente` de siempre (modelo → herramienta → modelo); lo nuevo es que `ModeloLLM` ahora **sabe pedir** herramientas.

### Qué cambió en el código
| Pieza | Cambio |
|---|---|
| `Herramienta` | Tiene `parametros` (esquema JSON de sus argumentos) y `esquema()`: es lo que lee el modelo para saber qué enviar |
| `Mensaje` | Un resultado de herramienta guarda su `llamada` (`id`, `nombre`, `argumentos`). La API exige reenviar la llamada junto al resultado. Los JSON antiguos siguen cargando |
| `Respuesta` | Nuevo campo `id_llamada` |
| `ModeloLLM` | Envía `tools`; lee la llamada (con o sin streaming; en streaming los argumentos llegan a trozos y los junta); reconstruye el historial como `assistant(tool_calls)` + `tool`; suma los tokens de todas las vueltas del turno |
| `Agente` | Guarda la llamada en el historial; `max_iteraciones` configurable (`main.py` usa 6) y `limite_tokens` configurable |
| `dominio/skills.py` | `Skill`, `CatalogoSkills` y la herramienta `UsarSkill` (`usar_skill`) |
| `persistencia/repositorio_skills.py` | Lee `skills/*.md` |
| `servicios/instrucciones.py` | Mensaje de sistema: quién es NEXO, cuándo usar herramientas y la lista de skills |

## Skills
Una skill es un archivo en `skills/` con este formato:
```markdown
---
nombre: explicar_facil
descripcion: Explicar un concepto difícil de forma sencilla, con una analogía y un ejemplo
---
Instrucciones completas para el modelo, en lenguaje normal...
```
- El modelo **solo ve el nombre y la descripción** de cada skill (van en el mensaje de sistema). Si tu petición encaja, llama a `usar_skill("explicar_facil")`,
  recibe las instrucciones completas y las sigue. Así puedes tener muchas skills largas sin gastar tokens en todas cada vez.
- **Para crear la tuya:** copia un archivo de `skills/`, cambia `nombre` (letras sin tildes, números y `_`), `descripcion` (escríbela pensando en *cuándo* usarla) y el cuerpo. Reinicia NEXO.
- Un archivo mal escrito no impide arrancar: se omite y NEXO avisa al iniciar (`⚠ Skill omitida: ...`). `python verificar.py` también lo comprueba.
- Incluidas: `atencion_cliente` (usa además la FAQ), `explicar_facil`, `redactar_email`, `revisar_codigo`, `estilo_tolkien`.
- `/skills` (consola) las lista.

## Cómo probarlo
```bash
python verificar.py --llm        # 1.ª petición: texto. 2.ª: ¿el modelo pide la calculadora? Debe decir "El LLM sabe usar herramientas"
python main.py                   # (o --web)
tú > /modelo llm
tú > ¿Qué hora es?                              → 🔧 reloj()        y la hora real de tu ordenador
tú > ¿Cuánto es 123 * 45?                       → 🔧 calculadora(a=123, b=45, operacion='*')   → 5535
tú > ¿Cuánto son 50 dólares en euros?           → 🔧 conversor_moneda(...)   (cambios de ejemplo, NO los reales)
tú > ¿Cuánto tardan los envíos?                 → 🔧 buscador_faq(...)
tú > Explícame qué es una API con una analogía  → 🔧 usar_skill(nombre='explicar_facil')
tú > ¿Quién eres?                               → se presenta como NEXO de TechNova (ya no «ChatGPT»)
```
Las líneas `🔧 ...` salen en la consola y como etiqueta en la web: ahí **ves** que la herramienta la decidió el modelo.
Tests sin internet: `pytest tests/dominio/test_llm_herramientas.py tests/dominio/test_skills.py tests/presentacion/test_web_herramientas_llm.py`.

## Ajustes (`.env`)
| Variable | Qué hace |
|---|---|
| `LLM_HERRAMIENTAS=si` | `no` = el modelo llm vuelve a ser un chat simple (sin herramientas, skills ni mensaje de sistema). Úsalo si tu proveedor o modelo da error 400 con herramientas |
| `NEXO_LIMITE_CONVERSACION=2000` | Tokens (estimados) que guarda una conversación antes de resumir lo antiguo. Antes eran 500, que se quedan cortos: una skill ocupa ~150 |

## Costes y comportamiento que debes saber
- **Gasta más tokens:** cada petición lleva ahora el mensaje de sistema y el esquema de las herramientas, y un turno con herramienta son **dos** peticiones (o más).
  `/stats` y `uso_llm.csv` anotan cada petición; la línea `🧠` del turno muestra la **suma** de sus vueltas.
- Con `LLM_REASONING_EFFORT=low` el modelo piensa poco: normalmente basta, pero si ves que no usa una herramienta cuando debería, prueba `medium`.
- **`comparar_modelos.py` cambia:** ahora el LLM recibe las mismas herramientas que las reglas, así que las preguntas 2 y 10 (12 x 8 y 15 / 0) ya no son «LLM sin calculadora».

## Lo que NO está comprobado (honestidad)
- **Nunca se ha probado contra Groq real** (sin red en el entorno de pruebas): todo se verificó con clientes falsos que imitan el formato de la API
  (`tools`, `tool_calls`, rol `tool`, y trozos de streaming). Lo primero que debes hacer es `python verificar.py --llm`.
- Groq puede devolver un 400 `tool_use_failed` cuando el modelo escribe mal una llamada: NEXO lo reintenta (como un fallo temporal), pero no lo he visto ocurrir.
- Si el modelo pide **varias herramientas a la vez**, NEXO atiende la primera y el modelo pedirá las demás en la siguiente vuelta.
- Si el modelo inventa una herramienta que no existe, el turno acaba con el error `HerramientaNoEncontrada` (el modelo no se entera para corregirse).
- El modelo decide: puede **no** usar una herramienta cuando debería (y calcular mal de cabeza) o usar una skill que no hacía falta. Las descripciones de las herramientas y de las skills son lo que más influye.
- Los cambios del conversor son **de ejemplo** (tasas fijas en el código): el modelo los presenta como si fueran reales salvo que se lo digas.
- Solo la consola y la web usan esto; la ventana de Tkinter también (mismo agente), pero no se ha visto funcionar.
