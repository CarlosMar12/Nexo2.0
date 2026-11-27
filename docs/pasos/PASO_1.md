# Paso 1 · Entorno y clave de la API

## Qué se ha hecho
| Archivo | Cambio |
|---|---|
| `requirements.txt` | Añadidas `python-dotenv`, `httpx` y `tenacity` (junto a `pytest`). |
| `.gitignore` | Añadido `.env` para que la clave nunca llegue a GitHub. |
| `.env.example` | Plantilla **sin clave real** (esta sí se sube a Git). |
| `dominio/excepciones.py` | Nueva `ErrorConfiguracion(ErrorAgente)`. |
| `configuracion.py` (raíz) | Clase `Configuracion`: `load_dotenv()`, lee `LLM_API_KEY`, `LLM_API_URL`, `LLM_MODELO`, rechaza clave vacía/de ejemplo/muy corta y la puede mostrar enmascarada. |
| `tests/test_configuracion.py` | 5 pruebas de la configuración. |

Decisión de arquitectura: la clave se lee **fuera de `dominio/`** y más adelante se inyectará al modelo desde `main.py`
(igual que ya se inyectan herramientas y registro). Así el dominio no depende del entorno y se puede probar sin red.

## Cómo probarlo
```bash
pip install -r requirements.txt
cp .env.example .env          # edita .env y pon tu clave real en LLM_API_KEY
python configuracion.py       # debe mostrar: OK -> clave gsk...abcd | modelo openai/gpt-oss-120b | url https://api.groq.com/...
git status                    # .env NO debe aparecer
git check-ignore -v .env      # debe responder: .gitignore:6:.env
pytest                        # las pruebas anteriores + 5 nuevas en verde
```

## Resultado esperado
| Situación | Salida de `python configuracion.py` |
|---|---|
| Sin `.env` | `ERROR de configuración: Falta LLM_API_KEY...` |
| `.env` copiado sin editar | el mismo error (clave de ejemplo rechazada) |
| `.env` con clave real | `OK -> clave gsk...abcd \| modelo openai/gpt-oss-120b \| url ...` |
