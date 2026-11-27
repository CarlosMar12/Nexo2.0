from dominio.excepciones import ErrorAgente, LimiteContextoSuperado
from dominio.modelos import ModeloEco, ModeloReglas
from servicios.comandos_llm import AVISO_SOLO_LLM, PROMPT_PRESENTACION


class ChatConsola:
    """Capa de presentación: lee, delega en el agente y muestra."""

    MODELOS = {"eco": ModeloEco, "reglas": ModeloReglas}

    # Recibe el agente y lo opcional; entrada y salida se pueden cambiar en las pruebas.
    def __init__(self, agente, repositorio=None, registro_uso=None,
                 entrada=input, salida=print, modelo_llm=None, registro_llm=None, escribir=None, skills=None):
        self._agente = agente
        self._repositorio = repositorio
        self._registro = registro_uso
        self._entrada = entrada
        self._salida = salida
        self._escribir = escribir or (lambda texto: print(texto, end="", flush=True))
        self._fabrica_llm = modelo_llm      # función(al_fragmento, al_reintentar) -> ModeloLLM, o None
        self._registro_llm = registro_llm
        self._skills = skills               # CatalogoSkills para el comando /skills (opcional)
        self._linea_abierta = False         # True mientras se está escribiendo una respuesta en streaming
        self._streameado = False            # True si el turno actual se mostró en streaming
        self._activo = False
        self._comandos = {
            "/herramientas": self._cmd_herramientas,
            "/skills": self._cmd_skills,
            "/modelo": self._cmd_modelo,
            "/salir": self._cmd_salir,
            "/historial": self._cmd_historial,
            "/guardar": self._cmd_guardar,
            "/cargar": self._cmd_cargar,
            "/lista": self._cmd_lista,
            "/nueva": self._cmd_nueva,
            "/stats": self._cmd_stats,
            "/presentate": self._cmd_presentate,
            "/preséntate": self._cmd_presentate,
        }

    # Bucle del chat: lee, ejecuta un comando o una pregunta y muestra los errores sin cerrarse.
    def iniciar(self):
        self._banner()
        self._activo = True
        while self._activo:
            try:
                texto = self._entrada("tú > ").strip()
            except (EOFError, KeyboardInterrupt):
                self._salida("\n👋 ¡Hasta pronto!")
                break
            if not texto:
                continue
            try:
                if texto.startswith("/"):
                    self._ejecutar_comando(texto)
                else:
                    self._responder(texto)
            except LimiteContextoSuperado:
                self._salida("⚠ La conversación ha superado el límite de contexto. "
                             "Guárdala con /guardar y empieza otra con /nueva.")
            except ErrorAgente as e:
                self._salida(f"⚠ {e}")
            except Exception as e:  # el chat nunca se cierra por un fallo inesperado
                self._salida(f"⚠ Error inesperado: {e}")

    # Muestra el cartel de bienvenida.
    def _banner(self):
        self._salida("╭──────────────────────────────────────╮")
        self._salida("│ 🤖 NEXO · asistente de TechNova      │")
        self._salida("│ Escribe /herramientas o /salir       │")
        self._salida("╰──────────────────────────────────────╯")

    # Envía el texto al agente y muestra las herramientas usadas y la respuesta.
    def _responder(self, texto):
        resumida_antes = self._agente.conversacion.veces_resumida
        self._linea_abierta = self._streameado = False
        try:
            respuesta = self._agente.procesar(texto)
        finally:
            if self._linea_abierta:  # cierra la línea del streaming, también si falló a mitad
                self._escribir("\n")
                self._linea_abierta = False
        for nombre, argumentos in self._agente.herramientas_usadas:
            args = ", ".join(f"{k}={v!r}" for k, v in argumentos.items())
            self._salida(f"🔧 {nombre}({args})")
        if self._agente.conversacion.veces_resumida > resumida_antes:
            self._salida("🗜 He resumido los mensajes antiguos para no superar el límite de tokens")
        if not self._streameado:  # en streaming el texto ya salió trozo a trozo
            self._salida(f"NEXO > {respuesta}")
        self._mostrar_uso()

    # Escribe un trozo de la respuesta en streaming (abre la línea con «NEXO > » el primero).
    def _mostrar_fragmento(self, texto):
        if not self._linea_abierta:
            self._escribir("NEXO > ")
            self._linea_abierta = self._streameado = True
        self._escribir(texto)

    # Avisa de que la API falló y se va a reintentar.
    def _avisar_reintento(self, intento, error):
        self._salida(f"⏳ Fallo temporal ({error}); reintentando…")

    # Si el modelo informa de tokens (el LLM), los muestra; también avisa si no pudo registrarlos.
    def _mostrar_uso(self):
        modelo = self._agente.modelo
        uso = getattr(modelo, "ultimo_uso", None)
        if uso is None:
            return
        marca = " (estimados)" if uso.estimado else ""
        self._salida(f"   🧮 {uso.tokens_entrada} tokens de entrada + {uso.tokens_salida} de salida{marca}")
        error = getattr(modelo, "ultimo_error_registro", None)
        if error is not None:
            self._salida(f"⚠ No se pudo registrar el uso: {error}")

    # Separa el comando de su argumento y llama a la función que le toca.
    def _ejecutar_comando(self, texto):
        partes = texto.split(maxsplit=1)
        comando = partes[0].lower()
        argumento = partes[1].strip() if len(partes) > 1 else ""
        manejador = self._comandos.get(comando)
        if manejador is None:
            self._salida(f"Comando desconocido: {comando}")
            return
        manejador(argumento)

    # --- Nivel 1 ---
    # /herramientas: lista las herramientas disponibles.
    def _cmd_herramientas(self, _):
        for linea in self._agente.listar_herramientas():
            self._salida(linea)

    # /skills: lista las skills (guías) que el modelo llm puede cargar.
    def _cmd_skills(self, _):
        if self._skills is None or not len(self._skills):
            self._salida("No hay skills: crea archivos .md en la carpeta skills/ (mira docs/pasos/PASO_14.md).")
            return
        for skill in self._skills.todas():
            self._salida(str(skill))

    # /modelo eco|reglas|llm: cambia de modelo.
    def _cmd_modelo(self, argumento):
        nombre = argumento.lower()
        if nombre == "llm":
            self._cambiar_a_llm()
            return
        clase = self.MODELOS.get(nombre)
        if clase is None:
            self._salida("Uso: /modelo eco | /modelo reglas | /modelo llm")
            return
        self._agente.cambiar_modelo(clase())
        self._salida(f"✔ Modelo cambiado a {clase.__name__}")

    # Cambia al modelo real si hay clave configurada; si no, explica qué falta.
    def _cambiar_a_llm(self):
        if self._fabrica_llm is None:
            self._salida("⚠ El modelo llm no está disponible: copia .env.example como .env "
                         "y escribe tu LLM_API_KEY.")
            return
        modelo = self._fabrica_llm(self._mostrar_fragmento, self._avisar_reintento)
        self._agente.cambiar_modelo(modelo)
        self._salida(f"✔ Modelo cambiado a {modelo.__class__.__name__} "
                     "(respuesta en streaming; usa herramientas y skills)")

    # /presentate: el modelo llm se presenta al estilo de Tolkien contando lo que puede hacer (solo con el modelo llm).
    def _cmd_presentate(self, _):
        if self._agente.modelo.nombre != "llm":
            self._salida(AVISO_SOLO_LLM)
            return
        self._responder(PROMPT_PRESENTACION)

    # /salir: termina el chat.
    def _cmd_salir(self, _):
        self._salida("👋 ¡Hasta pronto!")
        self._activo = False

    # --- Nivel 2 ---
    # /historial: muestra los mensajes y los tokens estimados.
    def _cmd_historial(self, _):
        conversacion = self._agente.conversacion
        mensajes = conversacion.get_mensajes()
        if not mensajes:
            self._salida("La conversación está vacía.")
            return
        for i, mensaje in enumerate(mensajes, 1):
            self._salida(f"{i:>2}. {mensaje}")
        self._salida(f"Mensajes: {len(conversacion)} · "
                     f"Tokens estimados: {conversacion.tokens_estimados()}")

    # Avisa y devuelve False si no hay persistencia.
    def _hay_repositorio(self):
        if self._repositorio is None:
            self._salida("⚠ La persistencia no está disponible.")
            return False
        return True

    # /guardar: guarda la conversación actual.
    def _cmd_guardar(self, _):
        if not self._hay_repositorio():
            return
        conversacion = self._agente.conversacion
        self._repositorio.guardar(conversacion)
        self._salida(f"💾 Conversación {conversacion.id} guardada")

    # /cargar <id>: carga una conversación guardada.
    def _cmd_cargar(self, argumento):
        if not self._hay_repositorio():
            return
        if not argumento:
            self._salida("Uso: /cargar <id>")
            return
        conversacion = self._repositorio.cargar(argumento)
        self._agente.conversacion = conversacion
        self._salida(f"📂 Conversación {conversacion.id} cargada "
                     f"({len(conversacion)} mensajes)")

    # /lista: muestra las conversaciones guardadas.
    def _cmd_lista(self, _):
        if not self._hay_repositorio():
            return
        ids = self._repositorio.listar()
        if not ids:
            self._salida("No hay conversaciones guardadas.")
            return
        self._salida("Conversaciones guardadas:")
        for id_conv in ids:
            self._salida(f"  - {id_conv}")

    # /nueva: empieza una conversación nueva.
    def _cmd_nueva(self, _):
        self._agente.nueva_conversacion()
        self._salida(f"✨ Nueva conversación {self._agente.conversacion.id}")

    # /stats: muestra el resumen del registro de uso.
    def _cmd_stats(self, _):
        if self._registro is None and self._registro_llm is None:
            self._salida("⚠ El registro de uso no está disponible.")
            return
        if self._registro is not None:
            resumen = self._registro.resumen()
            self._salida(f"📊 Ejecuciones de herramientas: {resumen['total']}")
            for herramienta, usos in resumen["usos"].items():
                fallos = resumen["fallos"].get(herramienta, 0)
                self._salida(f"  - {herramienta}: {usos} usos, {fallos} fallos")
        if self._registro_llm is not None:
            llm = self._registro_llm.resumen()
            self._salida(f"🧠 LLM: {llm['peticiones']} peticiones · {llm['tokens_entrada']} tokens de entrada · "
                         f"{llm['tokens_salida']} de salida · coste {llm['coste']:.6f} {self._registro_llm.moneda}")
