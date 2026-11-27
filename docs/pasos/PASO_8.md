# Paso 8 · Tests finales, README y conclusiones

## Qué se ha hecho
| Archivo | Cambio |
|---|---|
| `tests/test_aceptacion_llm.py` | 5 comprobaciones de entrega (`unittest`, también las ejecuta `pytest`): (a) mensaje vacío → excepción sin llamar a la red, (b) cada pregunta queda en el CSV, (c) 429 permanente → **exactamente 5 intentos**, (d) coste total = tokens de salida × 0,008 / 1000, (e) la clave no está en el repositorio. |
| `README.md` | Sección «Tema 2: modelo LLM real» (puesta en marcha, piezas, límites, ejemplo, uso de la IA), tablas de estructura y comandos actualizadas, bloque Mermaid con las clases nuevas. Tus respuestas y tu apartado de IA no se han tocado. |
| `docs/CONCLUSIONES.md` | Plantilla de las 5 conclusiones (precisión, velocidad, tokens, facilidad de uso, robustez) con los hechos del diseño y las mediciones de la primera ejecución (LLM sin herramientas); la segunda ejecución, con las herramientas del Paso 14, queda como pendiente. |

## Cómo probarlo
```bash
pip install -r requirements.txt
python -m unittest tests.test_aceptacion_llm -v      # 5 en OK (equivale a la orden de la guía)
pytest                                                # TODO el proyecto en verde
git status                                            # no debe aparecer .env ni datos/
```

## Resultado esperado
- `unittest`: `Ran 5 tests ... OK`.
- `pytest`: sin fallos ni errores.
- `git status`: sin `.env` ni `datos/` (ambos en `.gitignore`).

## Lo que queda para ti
1. Ejecutar `pytest` real y `python comparar_modelos.py` con tu clave.
2. Rellenar `docs/CONCLUSIONES.md` con tus números y pegar en el README una salida real.
3. Ejercicio 6 de la guía (cuaderno del Tema 2: BPE, softmax, top-k/p…): no he visto ese cuaderno y no está hecho.
4. Subir a GitHub: `git add . && git commit && git push` (revisa antes `git status`).
