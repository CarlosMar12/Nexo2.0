# Paso 13 — Añadir una herramienta nueva (ejemplo: el reloj)

**Objetivo:** que NEXO diga la hora cuando se la pregunten. Sirve de plantilla para cualquier herramienta futura.

## Las 3 piezas
Una herramienta nueva siempre toca tres sitios:

| # | Dónde | Qué se hace |
|---|-------|-------------|
| 1 | `dominio/herramientas.py` | Clase que hereda de `Herramienta` y devuelve un texto en `ejecutar()` |
| 2 | `dominio/modelos.py` (`ModeloReglas`) | Una regla que decide cuándo pedirla: `Respuesta(herramienta="reloj", argumentos={})` |
| 3 | `main.py` | Añadirla a la lista `herramientas = [...]` |

El `Agente` no cambia: busca la herramienta por su nombre y le pasa el resultado al modelo.

## El reloj
- Clase `Reloj`: `ejecutar()` devuelve, por ejemplo, `Son las 20:05 del viernes 27 de noviembre de 2026.` («Es la 01:05…» si es la una).
- Recibe opcionalmente `ahora`, una función que da la hora: los tests le pasan una fecha fija (así no dependen del día en que se ejecutan). Por defecto usa el reloj y la zona horaria **del ordenador donde corre NEXO**.
- Regla en `ModeloReglas` (`PATRON_HORA`): «qué hora es», «la hora», «hora actual», «qué día es», «a qué día estamos», «fecha de hoy». Va **antes** de las FAQ, pero «¿Cuál es el horario de atención?» sigue contestándola el buscador de FAQ.

## Cómo probarlo
```bash
python main.py
tú > qué hora es
🔧 reloj()
NEXO > Son las 20:05 del viernes 27 de noviembre de 2026.
tú > /herramientas        # ahora aparecen cuatro
pytest tests/dominio/test_herramientas.py tests/dominio/test_modelos.py -v
```

## Límites
- **Con el modelo `llm`** la hora también funciona desde el [Paso 14](PASO_14.md): el modelo ve el esquema de `reloj` y decide llamarlo. Para `llm` no hace falta ninguna regla; basta con registrar la herramienta en `main.py` y que tenga buena `descripcion` y `parametros`.
- Las reglas son frases concretas: «dame la hora» funciona, pero cualquier forma rara de preguntarlo no. Esa es justo la limitación que motiva usar un LLM.

## Ideas para seguir practicando
Conversor de unidades, cuenta atrás hasta una fecha, dado/número aleatorio, lista de notas o tareas, temporizador, utilidades de texto (contar palabras, mayúsculas), estado de un pedido (simulado). Con red y API: el tiempo, búsqueda web.
