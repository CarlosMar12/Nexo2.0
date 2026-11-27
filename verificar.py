"""Comprueba que tu instalación de NEXO está lista.

  python verificar.py          -> revisa Python, paquetes, Tkinter, .env y .gitignore
  python verificar.py --llm    -> además hace DOS peticiones reales mínimas al LLM (gasta unos pocos tokens):
                                  una de texto y otra para comprobar que el modelo sabe usar herramientas
"""
import importlib.util
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
OK, AVISO, ERROR = "ok", "aviso", "error"
ICONO = {OK: "✔", AVISO: "⚠", ERROR: "✘"}


# Python 3.10 o superior (obligatorio).
def comprobar_python(version=None):
    v = version or sys.version_info
    texto = f"Python {v[0]}.{v[1]}.{v[2]}"
    if (v[0], v[1]) >= (3, 10):
        return OK, f"{texto} (se necesita 3.10 o superior)"
    return ERROR, f"{texto}: se necesita 3.10 o superior"


# ¿Se puede importar el paquete? `obligatorio` decide si su ausencia es error o solo aviso.
def comprobar_paquete(modulo, pip, obligatorio=True, para=""):
    if importlib.util.find_spec(modulo) is not None:
        return OK, f"{pip} instalado"
    gravedad = ERROR if obligatorio else AVISO
    return gravedad, f"{pip} NO instalado{(' (' + para + ')') if para else ''} → pip install {pip}"


# Tkinter es opcional: solo hace falta para `python main.py --gui`.
def comprobar_tkinter():
    if importlib.util.find_spec("tkinter") is not None:
        return OK, "Tkinter disponible (ventana gráfica)"
    return AVISO, "Tkinter NO disponible: solo afecta a --gui → Ubuntu/WSL: sudo apt install python3-tk"


# `.env` debe estar en .gitignore para que la clave no se suba a GitHub.
def comprobar_gitignore(raiz=RAIZ):
    ruta = Path(raiz) / ".gitignore"
    if ruta.exists() and ".env" in [l.strip() for l in ruta.read_text(encoding="utf-8").splitlines()]:
        return OK, ".env está en .gitignore (la clave no se subirá a GitHub)"
    return ERROR, ".env NO está en .gitignore → añade una línea con .env"


# Lee la configuración del LLM sin mostrar la clave completa. Opcional: sin clave todo menos `llm` funciona.
def comprobar_clave():
    try:
        from configuracion import Configuracion
        from dominio.excepciones import ErrorConfiguracion, FaltaClave
    except ImportError:
        return AVISO, "No se puede leer .env hasta instalar python-dotenv"
    try:
        c = Configuracion.cargar()
    except FaltaClave as e:
        return AVISO, f"{e} (sin clave, el modelo llm no estará disponible; el resto funciona)"
    except ErrorConfiguracion as e:
        return ERROR, f"Configuración inválida en .env: {e}"
    esfuerzo = f", razonamiento {c.reasoning_effort}" if c.reasoning_effort else ""
    return OK, (f"Clave encontrada ({c.clave_enmascarada()}), modelo {c.modelo}, "
                f"máx. {c.max_tokens} tokens{esfuerzo}")


# Las skills de la carpeta skills/ deben poder leerse (un archivo mal escrito se omite, pero conviene saberlo).
def comprobar_skills(carpeta=None):
    from persistencia.repositorio_skills import RepositorioSkills
    repositorio = RepositorioSkills(Path(carpeta) if carpeta else RAIZ / "skills")
    catalogo = repositorio.cargar()
    if repositorio.avisos:
        return AVISO, "Skills omitidas: " + "; ".join(repositorio.avisos)
    if not len(catalogo):
        return AVISO, "No hay skills en la carpeta skills/ (el modelo llm funciona igual, sin ellas)"
    return OK, f"{len(catalogo)} skills cargadas: {', '.join(catalogo.nombres())}"


# Qué hacer según el código HTTP que devolvió el proveedor (el mensaje del error no incluye la clave).
def pista_para(error):
    codigo = getattr(error, "status_code", None)
    if codigo is None:
        return "No hubo respuesta: revisa tu conexión a internet, el proxy/firewall y que LLM_API_URL sea correcta."
    pistas = {
        400: "La API rechazó la petición: revisa LLM_MODELO, LLM_REASONING_EFFORT (low/medium/high) y LLM_CAMPO_LIMITE.",
        401: "La clave no es válida o fue revocada: crea otra en https://console.groq.com/keys y cópiala en .env "
             "(sin comillas ni espacios).",
        403: "Acceso denegado: tu cuenta u organización no puede usar ese modelo o esa red. Mira https://console.groq.com/settings/limits",
        404: "No se encontró: LLM_API_URL debe acabar en /chat/completions y LLM_MODELO debe existir (openai/gpt-oss-120b).",
        413: "La petición es demasiado grande para tu límite de tokens por minuto: baja LLM_MAX_TOKENS.",
        429: "Límite de uso alcanzado (peticiones o tokens por minuto/día): espera un poco o mira tus límites en "
             "https://console.groq.com/settings/limits",
    }
    if codigo in pistas:
        return pistas[codigo]
    return "Fallo del servidor del proveedor: suele ser temporal, vuelve a intentarlo en unos minutos." if codigo >= 500 else ""


# Petición real mínima para confirmar que la clave, la URL y el saldo funcionan.
def comprobar_llm():
    try:
        from configuracion import Configuracion
        from dominio.excepciones import ErrorAgente
        from dominio.mensaje import Conversacion, Mensaje
        from dominio.modelos import ModeloLLM
        c = Configuracion.cargar()
        conversacion = Conversacion()
        conversacion.agregar(Mensaje("usuario", "Responde solo con la palabra: ok"))
        modelo = ModeloLLM(c.api_key, c.url, c.modelo, **c.opciones_modelo(), temperature=0)
        texto = modelo.responder(conversacion, []).texto.strip()
    except ImportError as e:
        return ERROR, f"Faltan dependencias para probar el LLM ({e})"
    except ErrorAgente as e:
        pista = pista_para(e)
        return ERROR, f"El LLM falló: {type(e).__name__}: {e}" + (f"\n     → {pista}" if pista else "")
    uso = modelo.ultimo_uso
    return OK, f"El LLM respondió «{texto}» ({uso.tokens_entrada} tokens de entrada + {uso.tokens_salida} de salida)"


# Petición real con una herramienta: ¿el modelo la pide en vez de calcular de cabeza? Nunca es un ERROR por sí solo
# (que no use herramientas no rompe NEXO), salvo que la API falle.
def comprobar_herramientas_llm():
    try:
        from configuracion import Configuracion
        from dominio.excepciones import ErrorAgente
        from dominio.herramientas import Calculadora
        from dominio.mensaje import Conversacion, Mensaje
        from dominio.modelos import ModeloLLM
        from servicios.instrucciones import construir_instrucciones
        c = Configuracion.cargar()
        if not c.herramientas:
            return AVISO, "LLM_HERRAMIENTAS=no: el modelo llm no recibe herramientas ni skills (no se prueba)"
        conversacion = Conversacion()
        conversacion.agregar(Mensaje("usuario", "¿Cuánto es 123 * 45?"))
        modelo = ModeloLLM(c.api_key, c.url, c.modelo, **c.opciones_modelo(), temperature=0,
                           instrucciones=construir_instrucciones())
        respuesta = modelo.responder(conversacion, [Calculadora()])
    except ImportError as e:
        return ERROR, f"Faltan dependencias para probar el LLM ({e})"
    except ErrorAgente as e:
        pista = pista_para(e)
        return ERROR, f"La prueba de herramientas falló: {type(e).__name__}: {e}" + (f"\n     → {pista}" if pista else "")
    if respuesta.es_llamada_herramienta():
        return OK, f"El LLM sabe usar herramientas: pidió {respuesta.herramienta}({respuesta.argumentos})"
    return AVISO, ("El LLM respondió sin usar la calculadora. Puede pasar de vez en cuando; si se repite, "
                   "prueba otro LLM_MODELO o pon LLM_HERRAMIENTAS=no en .env")


# Ejecuta todas las comprobaciones, las imprime y devuelve el código de salida (1 si hay algún error).
def main(argumentos):
    pruebas = [
        comprobar_python(),
        comprobar_paquete("pytest", "pytest", obligatorio=False, para="solo para las pruebas"),
        comprobar_paquete("dotenv", "python-dotenv"),
        comprobar_paquete("httpx", "httpx", obligatorio=False, para="necesario para el modelo llm"),
        comprobar_paquete("tenacity", "tenacity", obligatorio=False, para="necesario para el modelo llm"),
        comprobar_tkinter(),
        comprobar_gitignore(),
        comprobar_clave(),
        comprobar_skills(),
    ]
    if "--llm" in argumentos:
        pruebas.append(comprobar_llm())
        pruebas.append(comprobar_herramientas_llm())
    print("NEXO · verificación de la instalación\n")
    for estado, texto in pruebas:
        print(f" {ICONO[estado]} {texto}")
    errores = sum(1 for e, _ in pruebas if e == ERROR)
    avisos = sum(1 for e, _ in pruebas if e == AVISO)
    print(f"\n{len(pruebas) - errores - avisos} correctas · {avisos} avisos · {errores} errores")
    if errores:
        print("Arregla los errores (✘) y vuelve a ejecutar python verificar.py")
    elif avisos:
        print("Los avisos (⚠) no impiden usar NEXO; solo limitan alguna función opcional.")
    else:
        print("Todo listo. Prueba: python main.py")
    return 1 if errores else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
