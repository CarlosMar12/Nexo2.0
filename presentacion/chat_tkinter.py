"""Interfaz gráfica de escritorio (Tkinter). Reutiliza el mismo Agente que la consola."""
import queue
import threading
import tkinter as tk
from tkinter import ttk

from presentacion.avatar import AvatarRobot
from presentacion.chat_consola import ChatConsola
from presentacion.maquina_chat import MaquinaChat


class VentanaChat:
    """Ventana con el avatar animado a la izquierda y la conversación a la derecha.

    El agente se ejecuta en un hilo aparte (así la ventana no se congela mientras la red responde) y le
    pasa los resultados a la ventana por una cola; solo el hilo principal toca los widgets de Tkinter."""

    MS_FOTOGRAMA = 33   # ~30 fotogramas por segundo
    MS_COLA = 30        # cada cuánto se miran los avisos del hilo

    # Recibe el agente y, si hay clave, la función que crea el ModeloLLM; `raiz` solo se cambia en las pruebas.
    def __init__(self, agente, modelo_llm=None, registro_llm=None, raiz=None):
        self._agente = agente
        self._fabrica_llm = modelo_llm
        self._registro_llm = registro_llm
        self._raiz = raiz or tk.Tk()
        self._cola = queue.Queue()
        self._maquina = MaquinaChat()
        self._hilo = None
        self._fotograma_n = 0
        self._streameado = False        # True si el turno llegó por trozos (LLM) y no de golpe
        self._prefijo_pendiente = False  # «NEXO: » se escribe justo antes de la primera letra
        self._cierre_pendiente = False   # hay que cerrar el turno cuando se acabe de escribir el texto
        self._resumida_antes = 0
        self._construir()

    # Crea los widgets y arranca los dos «relojes» (animación y cola).
    def _construir(self):
        r = self._raiz
        r.title("NEXO · asistente de TechNova")
        r.geometry("880x560")
        r.minsize(680, 440)

        lateral = tk.Frame(r, padx=12, pady=12)
        lateral.pack(side="left", fill="y")
        self._lienzo = tk.Canvas(lateral, width=AvatarRobot.ANCHO, height=AvatarRobot.ALTO,
                                 bg=AvatarRobot.FONDO, highlightthickness=0)
        self._lienzo.pack()
        self._avatar = AvatarRobot(self._lienzo)

        tk.Label(lateral, text="Modelo").pack(anchor="w", pady=(14, 2))
        self._selector = ttk.Combobox(lateral, state="readonly", values=("reglas", "eco", "llm"), width=18)
        self._selector.set(self._agente.modelo.nombre)
        self._selector.bind("<<ComboboxSelected>>", self._cambiar_modelo)
        self._selector.pack(anchor="w")
        self._btn_nueva = tk.Button(lateral, text="Nueva conversación", command=self._nueva)
        self._btn_nueva.pack(anchor="w", pady=(12, 0), fill="x")
        self._lbl_uso = tk.Label(lateral, text="", justify="left", fg="#555555", wraplength=220)
        self._lbl_uso.pack(anchor="w", pady=(12, 0))

        derecha = tk.Frame(r)
        derecha.pack(side="right", fill="both", expand=True, padx=(0, 12), pady=12)
        marco = tk.Frame(derecha)
        marco.pack(fill="both", expand=True)
        self._texto = tk.Text(marco, wrap="word", state="disabled", padx=10, pady=10, font=("Helvetica", 11))
        barra = ttk.Scrollbar(marco, command=self._texto.yview)
        self._texto.configure(yscrollcommand=barra.set)
        barra.pack(side="right", fill="y")
        self._texto.pack(side="left", fill="both", expand=True)
        self._texto.tag_configure("usuario", foreground="#1b4fd8", font=("Helvetica", 11, "bold"))
        self._texto.tag_configure("bot", foreground="#1b7a43", font=("Helvetica", 11, "bold"))
        self._texto.tag_configure("nota", foreground="#777777", font=("Helvetica", 10, "italic"))
        self._texto.tag_configure("error", foreground="#c62828", font=("Helvetica", 10, "bold"))

        fila = tk.Frame(derecha)
        fila.pack(fill="x", pady=(10, 0))
        self._entrada = tk.Entry(fila, font=("Helvetica", 12))
        self._entrada.pack(side="left", fill="x", expand=True, ipady=5)
        self._entrada.bind("<Return>", lambda evento: self._enviar())
        self._btn_enviar = tk.Button(fila, text="Enviar", command=self._enviar, width=10)
        self._btn_enviar.pack(side="right", padx=(8, 0))

        self._nota("Escribe un mensaje y pulsa Enter. Prueba «2 + 2» o «cuánto tarda el envío?». "
                   "Con el modelo «llm» la respuesta se escribe a medida que llega.")
        self._entrada.focus_set()
        r.after(self.MS_FOTOGRAMA, self._fotograma)
        r.after(self.MS_COLA, self._atender_cola)

    # Abre la ventana y se queda esperando eventos hasta que el usuario la cierra.
    def iniciar(self):
        self._raiz.mainloop()

    # --- escribir en la conversación ---
    # Añade texto al final del cuadro de conversación (que es de solo lectura) con una etiqueta de estilo.
    def _escribir(self, texto, etiqueta=None):
        self._texto.configure(state="normal")
        self._texto.insert("end", texto, etiqueta)
        self._texto.configure(state="disabled")
        self._texto.see("end")

    # Línea pequeña en gris (avisos, herramientas usadas, tokens).
    def _nota(self, texto):
        self._escribir(texto + "\n", "nota")

    # Activa o desactiva todo lo que no debe tocarse mientras NEXO responde.
    def _bloquear(self, bloqueado):
        self._entrada.configure(state="disabled" if bloqueado else "normal")
        self._btn_enviar.configure(state="disabled" if bloqueado else "normal")
        self._btn_nueva.configure(state="disabled" if bloqueado else "normal")
        self._selector.configure(state="disabled" if bloqueado else "readonly")
        if not bloqueado:
            self._entrada.focus_set()

    # --- enviar y recibir ---
    # Toma el texto escrito, lo muestra y lanza el agente en un hilo aparte.
    def _enviar(self):
        texto = self._entrada.get().strip()
        if not texto or self._maquina.ocupado:
            return
        self._entrada.delete(0, "end")
        self._escribir("tú: ", "usuario")
        self._escribir(texto + "\n")
        self._bloquear(True)
        self._streameado = False
        self._prefijo_pendiente = True
        self._resumida_antes = self._agente.conversacion.veces_resumida
        self._maquina.iniciar_turno()
        self._hilo = threading.Thread(target=self._trabajar, args=(texto,), daemon=True)
        self._hilo.start()

    # (Hilo aparte) Ejecuta el agente y avisa del resultado por la cola; nunca toca widgets.
    def _trabajar(self, texto):
        try:
            self._cola.put(("fin", self._agente.procesar(texto)))
        except Exception as e:  # el hilo no debe morir sin avisar a la ventana
            self._cola.put(("error", e))

    # (Hilo aparte) El modelo llama aquí con cada trozo de la respuesta en streaming.
    def _encolar_trozo(self, texto):
        self._cola.put(("trozo", texto))

    # (Hilo aparte) El modelo llama aquí cuando va a reintentar tras un fallo temporal.
    def _encolar_reintento(self, intento, error):
        self._cola.put(("reintento", f"⏳ Fallo temporal ({error}); reintentando…"))

    # Cada pocos ms recoge lo que ha dejado el hilo en la cola y lo procesa.
    def _atender_cola(self):
        try:
            while True:
                tipo, dato = self._cola.get_nowait()
                self._procesar_evento(tipo, dato)
        except queue.Empty:
            pass
        self._raiz.after(self.MS_COLA, self._atender_cola)

    # Reacciona a un aviso del hilo: trozo de texto, reintento, respuesta final o error.
    def _procesar_evento(self, tipo, dato):
        if tipo == "trozo":
            self._streameado = True
            self._maquina.recibir_texto(dato)
        elif tipo == "reintento":
            self._nota(dato)
        elif tipo == "fin":
            if not self._streameado:  # modelos sin streaming: el texto llega entero y se «teclea» igualmente
                self._maquina.recibir_texto(dato or "")
            self._maquina.terminar_turno()
            self._cierre_pendiente = True
        elif tipo == "error":
            self._fallar(dato)

    # Error del agente: enseña lo que se alcanzó a recibir, muestra el aviso y desbloquea.
    def _fallar(self, error):
        resto = self._maquina.vaciar()
        if resto:
            self._empezar_linea_bot()
            self._escribir(resto)
        if not self._prefijo_pendiente:
            self._escribir("\n")
        self._prefijo_pendiente = False
        self._cierre_pendiente = False
        self._escribir(f"⚠ {error}\n\n", "error")
        self._bloquear(False)

    # Escribe «NEXO: » antes de la primera letra de la respuesta.
    def _empezar_linea_bot(self):
        if self._prefijo_pendiente:
            self._escribir("NEXO: ", "bot")
            self._prefijo_pendiente = False

    # Un fotograma: revela texto, cierra el turno si ya se escribió todo y redibuja el avatar.
    def _fotograma(self):
        self._fotograma_n += 1
        trozo = self._maquina.avanzar()
        if trozo:
            self._empezar_linea_bot()
            self._escribir(trozo)
        if self._cierre_pendiente and not self._maquina.ocupado:
            self._cierre_pendiente = False
            self._cerrar_turno()
        self._avatar.dibujar(self._maquina.estado, self._fotograma_n)
        self._raiz.after(self.MS_FOTOGRAMA, self._fotograma)

    # Tras escribir toda la respuesta: herramientas usadas, resumen automático, tokens y desbloqueo.
    def _cerrar_turno(self):
        if not self._prefijo_pendiente:
            self._escribir("\n")
        self._prefijo_pendiente = False
        for nombre, argumentos in self._agente.herramientas_usadas:
            args = ", ".join(f"{k}={v!r}" for k, v in argumentos.items())
            self._nota(f"🔧 {nombre}({args})")
        if self._agente.conversacion.veces_resumida > self._resumida_antes:
            self._nota("🗜 He resumido los mensajes antiguos para no superar el límite de tokens")
        uso = getattr(self._agente.modelo, "ultimo_uso", None)
        if uso is not None:
            marca = " (estimados)" if uso.estimado else ""
            self._nota(f"🧮 {uso.tokens_entrada} tokens de entrada + {uso.tokens_salida} de salida{marca}")
            self._actualizar_uso()
        self._escribir("\n")
        self._bloquear(False)

    # Muestra en el lateral el acumulado del LLM (peticiones, tokens y coste).
    def _actualizar_uso(self):
        if self._registro_llm is None:
            return
        r = self._registro_llm.resumen()
        self._lbl_uso.configure(text=f"LLM: {r['peticiones']} peticiones\n{r['tokens_entrada']} tokens de entrada · "
                                     f"{r['tokens_salida']} de salida\ncoste {r['coste']:.6f} {self._registro_llm.moneda}")

    # --- controles ---
    # Cambia de modelo con el desplegable (el «llm» solo si hay clave configurada).
    def _cambiar_modelo(self, evento=None):
        nombre = self._selector.get()
        if self._maquina.ocupado:
            self._selector.set(self._agente.modelo.nombre)
            return
        if nombre == "llm":
            if self._fabrica_llm is None:
                self._nota("⚠ El modelo llm no está disponible: copia .env.example como .env y escribe tu LLM_API_KEY.")
                self._selector.set(self._agente.modelo.nombre)
                return
            modelo = self._fabrica_llm(self._encolar_trozo, self._encolar_reintento)
        else:
            modelo = ChatConsola.MODELOS[nombre]()
        self._agente.cambiar_modelo(modelo)
        extra = " (respuesta en streaming; usa herramientas y skills)" if nombre == "llm" else ""
        self._nota(f"✔ Modelo cambiado a {modelo.__class__.__name__}{extra}")

    # Borra la pantalla y empieza una conversación nueva.
    def _nueva(self):
        if self._maquina.ocupado:
            return
        self._agente.nueva_conversacion()
        self._texto.configure(state="normal")
        self._texto.delete("1.0", "end")
        self._texto.configure(state="disabled")
        self._nota(f"✨ Nueva conversación {self._agente.conversacion.id}")
