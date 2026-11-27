"""Interfaz web de NEXO con la biblioteca estándar (sin Flask ni dependencias nuevas).

Solo escucha en 127.0.0.1/localhost: no tiene autenticación y gasta tu saldo del LLM, así que no debe quedar expuesto.
"""
import json
import queue
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from dominio.excepciones import ErrorAgente, ErrorPersistencia
from presentacion.chat_consola import ChatConsola
from servicios.comandos_llm import AVISO_SOLO_LLM, PROMPT_PRESENTACION, es_presentate

CARPETA_WEB = Path(__file__).resolve().parent / "web"
ESTATICOS = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/static/estilo.css": ("estilo.css", "text/css; charset=utf-8"),
    "/static/nexo.js": ("nexo.js", "application/javascript; charset=utf-8"),
}
HOSTS_PERMITIDOS = {"127.0.0.1", "localhost", "[::1]"}
MAX_CUERPO = 20_000      # bytes que se aceptan en una petición POST
MAX_MENSAJE = 2_000      # caracteres de un mensaje del usuario
# Límites de los ajustes del modo admin (la temperatura va de 0 a 1 en la interfaz; max_tokens acotado para no gastar de más).
TEMPERATURA_MIN, TEMPERATURA_MAX = 0.0, 1.0
MAX_TOKENS_MIN, MAX_TOKENS_MAX = 16, 8192
ESFUERZOS = (None, "low", "medium", "high")
CABECERAS_SEGURIDAD = {
    "Content-Security-Policy": "default-src 'self'; img-src 'self' data:; base-uri 'none'; form-action 'self'; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
}


# Valida el cuerpo de /api/ajustes y devuelve solo los ajustes indicados, ya normalizados. Lanza ValueError con el motivo.
def validar_ajustes(datos):
    conocidos = {"temperatura", "max_tokens", "reasoning_effort"}
    if not datos or not set(datos) <= conocidos:
        raise ValueError("Indica temperatura, max_tokens y/o reasoning_effort")
    ajustes = {}
    if "temperatura" in datos:
        t = datos["temperatura"]
        if isinstance(t, bool) or not isinstance(t, (int, float)) or not TEMPERATURA_MIN <= t <= TEMPERATURA_MAX:
            raise ValueError(f"La temperatura debe ser un número entre {TEMPERATURA_MIN:g} y {TEMPERATURA_MAX:g}")
        ajustes["temperatura"] = round(float(t), 2)
    if "max_tokens" in datos:
        m = datos["max_tokens"]
        if isinstance(m, bool) or not isinstance(m, int) or not MAX_TOKENS_MIN <= m <= MAX_TOKENS_MAX:
            raise ValueError(f"max_tokens debe ser un entero entre {MAX_TOKENS_MIN} y {MAX_TOKENS_MAX}")
        ajustes["max_tokens"] = m
    if "reasoning_effort" in datos:
        e = datos["reasoning_effort"]
        e = None if e in (None, "") else e
        if e not in ESFUERZOS:
            raise ValueError("reasoning_effort debe ser vacío, low, medium o high")
        ajustes["reasoning_effort"] = e
    return ajustes


class ServidorWeb:
    """Une el Agente con el servidor HTTP. Atiende una conversación a la vez (aplicación local de un solo usuario)."""

    # `modelo_llm` es la misma función que usa la consola: (al_fragmento, al_reintentar) -> ModeloLLM, o None.
    def __init__(self, agente, modelo_llm=None, registro_llm=None, puerto=8000, host="127.0.0.1"):
        if host not in ("127.0.0.1", "localhost"):
            raise ValueError("Solo se permite 127.0.0.1 o localhost: el servidor no tiene autenticación")
        self.agente = agente
        self._fabrica_llm = modelo_llm
        self._registro_llm = registro_llm
        self._ocupado = threading.Lock()
        self._cola_actual = None
        self._ajustes = None  # ajustes del llm (temperatura, max_tokens, reasoning_effort); se leen del modelo la 1.ª vez
        manejador = type("Manejador", (_Manejador,), {"app": self})
        self._httpd = ThreadingHTTPServer((host, puerto), manejador)
        self._httpd.daemon_threads = True
        self.puerto = self._httpd.server_address[1]
        self.url = f"http://127.0.0.1:{self.puerto}"

    # Se queda atendiendo peticiones hasta que se llame a detener() o se pulse Ctrl+C.
    def iniciar(self):
        self._httpd.serve_forever()

    def detener(self):
        self._httpd.shutdown()
        self._httpd.server_close()

    # --- lo que consultan y piden los endpoints ---
    # Resumen del LLM para mostrar en la página (None si no hay registro o no se pudo leer).
    def _resumen_llm(self):
        if self._registro_llm is None:
            return None
        try:
            return {**self._registro_llm.resumen(), "moneda": self._registro_llm.moneda}
        except ErrorPersistencia:
            return None

    # Ajustes actuales del llm para el modo admin (None sin llm). La 1.ª vez se leen de un modelo recién creado (sin red).
    def ajustes_llm(self):
        if self._fabrica_llm is None:
            return None
        if self._ajustes is None:
            modelo = self._fabrica_llm(None, None)
            self._ajustes = {"temperatura": modelo.temperature, "max_tokens": modelo.max_tokens,
                             "reasoning_effort": modelo.reasoning_effort}
        return dict(self._ajustes)

    # Aplica ajustes validados al llm (también al modelo activo si ya es el llm). Lanza ValueError si no valen o no hay llm.
    def cambiar_ajustes(self, datos):
        if self._fabrica_llm is None:
            raise ValueError("El modelo llm no está disponible (falta LLM_API_KEY en .env)")
        nuevos = validar_ajustes(datos)
        self.ajustes_llm()
        self._ajustes.update(nuevos)
        self._aplicar_ajustes(self.agente.modelo)
        return dict(self._ajustes)

    # Copia los ajustes guardados a un ModeloLLM (los demás modelos no los tienen y se ignoran).
    def _aplicar_ajustes(self, modelo):
        if self._ajustes is None or modelo.nombre != "llm":
            return
        modelo.temperature = self._ajustes["temperatura"]
        modelo.max_tokens = self._ajustes["max_tokens"]
        modelo.reasoning_effort = self._ajustes["reasoning_effort"]

    def estado(self):
        disponibles = ["reglas", "eco"] + (["llm"] if self._fabrica_llm else [])
        return {"modelo": self.agente.modelo.nombre, "disponibles": disponibles,
                "llm_disponible": self._fabrica_llm is not None,
                "mensajes": len(self.agente.conversacion), "conversacion_id": self.agente.conversacion.id,
                "llm": self._resumen_llm(), "ajustes": self.ajustes_llm()}

    # Los callbacks del modelo llaman aquí desde el hilo del agente; el turno en curso recoge lo que dejan.
    def _al_trozo(self, texto):
        cola = self._cola_actual
        if cola is not None:
            cola.put(("trozo", texto))

    def _al_reintento(self, intento, error):
        cola = self._cola_actual
        if cola is not None:
            cola.put(("reintento", f"Fallo temporal ({error}); reintentando…"))

    # Cambia de modelo. Devuelve siempre un dict con ok/modelo/mensaje (llm sin clave es ok=False, no un error HTTP).
    def cambiar_modelo(self, nombre):
        actual = self.agente.modelo.nombre
        if nombre == "llm":
            if self._fabrica_llm is None:
                return {"ok": False, "modelo": actual,
                        "mensaje": "⚠ El modelo llm no está disponible: copia .env.example como .env y escribe tu LLM_API_KEY."}
            modelo = self._fabrica_llm(self._al_trozo, self._al_reintento)
            self.ajustes_llm()
            self._aplicar_ajustes(modelo)
        else:
            modelo = ChatConsola.MODELOS[nombre]()
        self.agente.cambiar_modelo(modelo)
        extra = " (respuesta en streaming; usa herramientas y skills)" if nombre == "llm" else ""
        return {"ok": True, "modelo": modelo.nombre, "mensaje": f"✔ Modelo cambiado a {modelo.__class__.__name__}{extra}"}

    def nueva_conversacion(self):
        self.agente.nueva_conversacion()
        return {"ok": True, "id": self.agente.conversacion.id}

    @staticmethod
    def _texto_error(error):
        if isinstance(error, ErrorAgente):
            return str(error)
        return f"Error inesperado ({type(error).__name__}): {error}"

    # Generador con los eventos de UN turno. Quien lo use debe haber tomado antes `self._ocupado`.
    def turno(self, mensaje):
        if es_presentate(mensaje):
            if self.agente.modelo.nombre != "llm":  # el comando es del mago: sin llm no se llama a nadie
                yield {"tipo": "aviso", "texto": AVISO_SOLO_LLM}
                yield {"tipo": "fin"}
                return
            mensaje = PROMPT_PRESENTACION
        cola = queue.Queue()
        self._cola_actual = cola
        resumida_antes = self.agente.conversacion.veces_resumida

        def trabajar():  # el agente se ejecuta aparte para poder ir enviando trozos mientras tanto
            try:
                cola.put(("fin", self.agente.procesar(mensaje)))
            except Exception as e:  # el hilo nunca debe morir sin avisar
                cola.put(("error", e))

        hilo = threading.Thread(target=trabajar, daemon=True)
        hilo.start()
        hubo_trozos = False
        try:
            while True:
                tipo, dato = cola.get()
                if tipo == "trozo":
                    hubo_trozos = True
                    yield {"tipo": "trozo", "texto": dato}
                elif tipo == "reintento":
                    yield {"tipo": "reintento", "texto": dato}
                elif tipo == "error":
                    yield {"tipo": "error", "texto": self._texto_error(dato)}
                    return
                else:  # "fin"
                    if dato and not hubo_trozos:  # modelos sin streaming: la respuesta llega entera
                        yield {"tipo": "trozo", "texto": dato}
                    yield from self._cierre(resumida_antes)
                    yield {"tipo": "fin"}
                    return
        finally:
            hilo.join()  # aunque el navegador se haya ido, no se libera el candado hasta que el agente acabe
            self._cola_actual = None

    # Eventos de después de responder: herramientas usadas, resumen automático, tokens y estadísticas.
    def _cierre(self, resumida_antes):
        for nombre, argumentos in self.agente.herramientas_usadas:
            yield {"tipo": "herramienta", "nombre": nombre, "argumentos": argumentos}
        if self.agente.conversacion.veces_resumida > resumida_antes:
            yield {"tipo": "resumen"}
        modelo = self.agente.modelo
        uso = getattr(modelo, "ultimo_uso", None)
        if uso is not None:
            yield {"tipo": "uso", "entrada": uso.tokens_entrada, "salida": uso.tokens_salida, "estimado": uso.estimado}
            error = getattr(modelo, "ultimo_error_registro", None)
            if error is not None:
                yield {"tipo": "aviso", "texto": f"No se pudo registrar el uso: {error}"}
            if self._registro_llm is not None:
                yield {"tipo": "estadisticas", "llm": self._resumen_llm()}


class _Manejador(BaseHTTPRequestHandler):
    """Un manejador por conexión. `app` lo añade ServidorWeb al crear la subclase."""

    app = None
    protocol_version = "HTTP/1.0"   # la respuesta en streaming termina al cerrar la conexión
    server_version = "NEXO"
    sys_version = ""

    def log_message(self, formato, *args):  # sin ruido en la terminal
        pass

    # --- respuestas ---
    def _cabeceras_comunes(self):
        for clave, valor in CABECERAS_SEGURIDAD.items():
            self.send_header(clave, valor)

    def _enviar(self, estado, cuerpo, tipo):
        self.send_response(estado)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(cuerpo)))
        self._cabeceras_comunes()
        self.end_headers()
        self.wfile.write(cuerpo)

    def _json(self, estado, datos):
        self._enviar(estado, json.dumps(datos, ensure_ascii=False, default=str).encode("utf-8"),
                     "application/json; charset=utf-8")

    def _error(self, estado, mensaje):
        self._json(estado, {"error": mensaje})

    # --- comprobaciones de seguridad ---
    # Solo se atiende si el navegador pide por 127.0.0.1/localhost (frena el «DNS rebinding»).
    def _host_valido(self):
        host = (self.headers.get("Host") or "").strip().lower()
        nombre = host.split("]")[0] + "]" if host.startswith("[") else host.rsplit(":", 1)[0]
        return nombre in HOSTS_PERMITIDOS

    # En POST: el origen debe ser esta misma página y el cuerpo, JSON (una web ajena no puede cumplir ambas cosas).
    def _post_valido(self):
        origen = self.headers.get("Origin")
        if origen and origen.lower() != f"http://{(self.headers.get('Host') or '').lower()}":
            return self._error(403, "Origen no permitido") or False
        if self.headers.get("Sec-Fetch-Site", "same-origin") not in ("same-origin", "none"):
            return self._error(403, "Petición de otro sitio no permitida") or False
        if not (self.headers.get("Content-Type") or "").lower().startswith("application/json"):
            return self._error(415, "El contenido debe ser application/json") or False
        return True

    # Lee el cuerpo JSON (diccionario). Devuelve None si ya contestó con un error.
    def _leer_json(self):
        largo = self.headers.get("Content-Length")
        if largo is None:
            return self._error(411, "Falta Content-Length")
        try:
            largo = int(largo)
        except ValueError:
            return self._error(400, "Content-Length no válido")
        if largo > MAX_CUERPO:
            return self._error(413, "La petición es demasiado grande")
        try:
            datos = json.loads(self.rfile.read(largo).decode("utf-8") or "{}")
        except (ValueError, UnicodeDecodeError):
            return self._error(400, "JSON no válido")
        if not isinstance(datos, dict):
            return self._error(400, "Se esperaba un objeto JSON")
        return datos

    # --- métodos HTTP ---
    def do_GET(self):
        if not self._host_valido():
            return self._error(403, "Host no permitido")
        ruta = self.path.split("?", 1)[0]
        if ruta in ESTATICOS:
            nombre, tipo = ESTATICOS[ruta]
            return self._enviar(200, (CARPETA_WEB / nombre).read_bytes(), tipo)
        if ruta == "/api/estado":
            return self._json(200, self.app.estado())
        return self._error(404, "No encontrado")

    def do_POST(self):
        if not self._host_valido():
            return self._error(403, "Host no permitido")
        ruta = self.path.split("?", 1)[0]
        if ruta not in ("/api/chat", "/api/modelo", "/api/nueva", "/api/ajustes"):
            return self._error(404, "No encontrado")
        if not self._post_valido():
            return
        datos = self._leer_json()
        if datos is None:
            return
        if ruta == "/api/chat":
            return self._chat(datos)
        nombre = datos.get("nombre")
        if ruta == "/api/modelo" and nombre not in ("reglas", "eco", "llm"):
            return self._error(400, "Modelo desconocido (usa reglas, eco o llm)")
        if not self.app._ocupado.acquire(blocking=False):
            return self._error(409, "NEXO está respondiendo; espera a que termine.")
        try:  # el candado se suelta ANTES de contestar: si no, la siguiente petición del navegador podría recibir un 409 falso
            if ruta == "/api/ajustes":
                try:
                    resultado = {"ok": True, "ajustes": self.app.cambiar_ajustes(datos)}
                except ValueError as e:
                    resultado = e
            else:
                resultado = self.app.nueva_conversacion() if ruta == "/api/nueva" else self.app.cambiar_modelo(nombre)
        finally:
            self.app._ocupado.release()
        if isinstance(resultado, ValueError):
            return self._error(400, str(resultado))
        return self._json(200, resultado)

    def _metodo_no_permitido(self):
        self._error(405, "Método no permitido")

    do_PUT = do_DELETE = do_PATCH = _metodo_no_permitido

    # Atiende un mensaje: respuesta en streaming, un evento JSON por línea (NDJSON).
    def _chat(self, datos):
        mensaje = str(datos.get("mensaje", "")).strip()
        if not mensaje:
            return self._error(400, "El mensaje está vacío")
        if len(mensaje) > MAX_MENSAJE:
            return self._error(400, f"El mensaje supera los {MAX_MENSAJE} caracteres")
        if not self.app._ocupado.acquire(blocking=False):
            return self._error(409, "NEXO está respondiendo; espera a que termine.")
        try:
            self.send_response(200)
            self.send_header("Content-Type", "application/x-ndjson; charset=utf-8")
            self.send_header("Connection", "close")
            self._cabeceras_comunes()
            self.end_headers()
            eventos = self.app.turno(mensaje)
            try:
                for evento in eventos:
                    linea = json.dumps(evento, ensure_ascii=False, default=str) + "\n"
                    self.wfile.write(linea.encode("utf-8"))
                    self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError):
                pass  # el navegador se fue; el turno acaba de todos modos (ver `finally` de turno)
            finally:
                eventos.close()
        finally:
            self.app._ocupado.release()
