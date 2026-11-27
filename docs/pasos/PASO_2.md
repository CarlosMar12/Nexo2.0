# Paso 2 · Validación de la petición

## Qué se ha hecho
| Archivo | Cambio |
|---|---|
| `dominio/excepciones.py` | Nueva `PeticionInvalida(ErrorAgente)`. |
| `dominio/validacion.py` | Función `validar_peticion(mensajes, max_tokens, temperature)`. |
| `tests/dominio/test_validacion.py` | 8 pruebas. |

## Qué comprueba
1. Hay al menos un mensaje y ninguno está vacío o en blanco.
2. El primer mensaje es del rol `usuario` (se ignora el resumen automático que `Conversacion` pone delante al compactar).
3. `max_tokens` es un entero > 0 (se rechazan `True`, decimales y texto).
4. `temperature` es un número entre 0 y 2, ambos incluidos (se rechazan `True`, texto y NaN).

Si algo falla se lanza `PeticionInvalida` con un mensaje claro, **antes** de gastar red o dinero. Se usan tus roles
(`usuario/asistente/herramienta`), no `user/assistant`. No hay `print` (respeta `test_arquitectura.py`).

## Cómo probarlo
```bash
pytest tests/dominio/test_validacion.py -v      # 8 en verde
pytest                                           # todo el proyecto en verde
python -c "from dominio.mensaje import Mensaje; from dominio.validacion import validar_peticion; validar_peticion([Mensaje('usuario','hi')], 0, 0.7)"
```

## Resultado esperado
La última orden termina con `dominio.excepciones.PeticionInvalida: max_tokens debe ser un entero > 0 (recibido: 0)`.
Con `150` y `0.7` no imprime nada (petición válida).
