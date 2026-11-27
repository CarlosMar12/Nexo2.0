import sys

from configuracion import Configuracion, limite_conversacion
from dominio.excepciones import ErrorConfiguracion, FaltaClave
from dominio.herramientas import Calculadora, ConversorMoneda, BuscadorFAQ, Reloj
from dominio.skills import CatalogoSkills, UsarSkill
from dominio.modelos import ModeloLLM, ModeloReglas
from servicios.agente import Agente
from rutas import DATOS, SKILLS
from servicios.instrucciones import construir_instrucciones
from persistencia.repositorio_conversaciones import RepositorioConversaciones
from persistencia.registro_uso import RegistroUso
from persistencia.registro_uso_llm import RegistroUsoLLM
from persistencia.repositorio_skills import RepositorioSkills
from presentacion.chat_consola import ChatConsola


# Lee .env: devuelve la Configuracion, o None si simplemente no hay clave (NEXO funciona sin LLM).
# Un valor inválido (p. ej. LLM_MAX_TOKENS=abc) sí lanza ErrorConfiguracion para que no pase desapercibido.
def cargar_configuracion_opcional():
    try:
        return Configuracion.cargar()
    except FaltaClave:
        return None


# Registro de uso del LLM con la tarifa del .env (si no hay .env, con la tarifa por defecto).
def crear_registro_llm(ruta=DATOS / "uso_llm.csv"):
    cfg = cargar_configuracion_opcional()
    return RegistroUsoLLM(ruta, cfg.tarifa() if cfg else None)


# Lee las skills de la carpeta skills/ (*.md). Devuelve (catálogo, avisos de los archivos que no se pudieron leer).
def cargar_skills(carpeta=SKILLS):
    repositorio = RepositorioSkills(carpeta)
    catalogo = repositorio.cargar()
    return catalogo, repositorio.avisos


# Herramientas del agente: las fijas y, si hay skills, `usar_skill` para que el modelo llm las cargue.
def crear_herramientas(catalogo):
    herramientas = [Calculadora(), ConversorMoneda(), BuscadorFAQ(), Reloj()]
    if len(catalogo):
        herramientas.append(UsarSkill(catalogo))
    return herramientas


# Si hay clave en .env devuelve una función que crea el ModeloLLM; si no, None (y /modelo llm avisará).
# Con `catalogo`, el mensaje de sistema del modelo lista las skills disponibles.
def crear_fabrica_llm(registro_llm, catalogo=None):
    cfg = cargar_configuracion_opcional()
    if cfg is None:
        return None
    instrucciones = construir_instrucciones(catalogo) if cfg.herramientas else None
    return lambda al_fragmento, al_reintentar: ModeloLLM(
        cfg.api_key, cfg.url, cfg.modelo, **cfg.opciones_modelo(), instrucciones=instrucciones,
        registro_uso=registro_llm, al_fragmento=al_fragmento, al_reintentar=al_reintentar,
    )


# Abre la ventana de escritorio (python main.py --gui); explica qué falta si Tkinter o la pantalla no están.
def abrir_ventana(agente, fabrica_llm, registro_llm):
    try:
        from presentacion.chat_tkinter import VentanaChat
    except ImportError:
        sys.exit("Falta Tkinter. En Ubuntu/WSL: sudo apt install python3-tk (en Windows/macOS viene con Python).")
    try:
        ventana = VentanaChat(agente, modelo_llm=fabrica_llm, registro_llm=registro_llm)
    except Exception as e:  # p. ej. TclError si no hay pantalla disponible
        sys.exit(f"No se pudo abrir la ventana: {e}\n(En WSL hace falta WSLg/Windows 11 o un servidor X.)")
    ventana.iniciar()


# Arranca la versión web (python main.py --web [--puerto N] [--no-abrir]) y espera hasta Ctrl+C.
def abrir_web(agente, fabrica_llm, registro_llm, argumentos):
    puerto = 8000
    if "--puerto" in argumentos:
        try:
            puerto = int(argumentos[argumentos.index("--puerto") + 1])
            if not 1024 <= puerto <= 65535:
                raise ValueError
        except (IndexError, ValueError):
            sys.exit("--puerto debe ir seguido de un número entre 1024 y 65535 (por ejemplo --puerto 8081)")
    from presentacion.servidor_web import ServidorWeb
    try:
        servidor = ServidorWeb(agente, fabrica_llm, registro_llm, puerto=puerto)
    except OSError as e:
        sys.exit(f"No se pudo abrir el puerto {puerto}: {e}\nPrueba con otro: python main.py --web --puerto 8081")
    print(f"NEXO web en {servidor.url}  (Ctrl+C para parar)")
    if fabrica_llm is None:
        print("Sin clave en .env: el modelo llm no estará disponible (reglas y eco sí).")
    if "--no-abrir" not in argumentos:
        import webbrowser
        webbrowser.open(servidor.url)
    try:
        servidor.iniciar()
    except KeyboardInterrupt:
        pass
    finally:
        servidor.detener()
        print("\nServidor detenido.")


if __name__ == "__main__":
    catalogo, avisos = cargar_skills()
    for aviso in avisos:
        print(f"⚠ Skill omitida: {aviso}")
    registro = RegistroUso(DATOS / "uso.csv")
    try:
        limite = limite_conversacion()
        registro_llm = crear_registro_llm()
        fabrica_llm = crear_fabrica_llm(registro_llm, catalogo)
    except ErrorConfiguracion as e:
        sys.exit(f"Configuración inválida en .env: {e}\nRevísalo con: python verificar.py")
    # El modelo llm puede encadenar varias herramientas (p. ej. cargar una skill y consultar la FAQ): más vueltas por turno.
    agente = Agente(ModeloReglas(), crear_herramientas(catalogo), registro, max_iteraciones=6, limite_tokens=limite)
    if "--web" in sys.argv[1:]:
        abrir_web(agente, fabrica_llm, registro_llm, sys.argv[1:])
    elif "--gui" in sys.argv[1:]:
        abrir_ventana(agente, fabrica_llm, registro_llm)
    else:
        ChatConsola(agente, RepositorioConversaciones(DATOS / "conversaciones"), registro,
                    modelo_llm=fabrica_llm, registro_llm=registro_llm, skills=catalogo).iniciar()
