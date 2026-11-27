import re
import json
import unicodedata

from dominio.excepciones import ErrorConfiguracion, ErrorPersistencia, ErrorProveedor
from dominio.uso import UsoLLM, estimar_tokens
from dominio.validacion import validar_peticion


# Pasa el texto a minúsculas y le quita las tildes.
def _normalizar(texto):
    sin_tildes = unicodedata.normalize("NFD", texto.lower())
    return "".join(c for c in sin_tildes if unicodedata.category(c) != "Mn")


# Convierte un texto en número: int si es entero, float si no.
def _numero(texto):
    valor = float(texto.replace(",", "."))
    return int(valor) if valor.is_integer() else valor


class Respuesta:
    # Guarda una respuesta final (texto) o una petición de herramienta con sus argumentos.
    # `id_llamada` es el identificador que da la API a la llamada (solo lo usa el modelo llm).
    def __init__(self, texto=None, herramienta=None, argumentos=None, id_llamada=None):
        self.texto = texto
        self.herramienta = herramienta
        self.argumentos = argumentos or {}
        self.id_llamada = id_llamada

    # True si el modelo pide una herramienta en lugar de responder.
    def es_llamada_herramienta(self) -> bool:
        return self.herramienta is not None


class Modelo:
    """Clase base de los modelos: deciden si responder o pedir una herramienta."""

    # Guarda el nombre del modelo.
    def __init__(self, nombre):
        self.nombre = nombre

    # Método abstracto: cada modelo decide si responder o pedir una herramienta.
    def responder(self, conversacion, herramientas) -> Respuesta:
        raise NotImplementedError("Cada modelo debe implementar responder()")


class ModeloEco(Modelo):
    # Crea el modelo con el nombre "eco".
    def __init__(self):
        super().__init__("eco")

    # Repite el último mensaje del usuario.
    def responder(self, conversacion, herramientas) -> Respuesta:
        ultimo = ""
        for mensaje in reversed(conversacion.get_mensajes()):
            if mensaje.rol == "usuario":
                ultimo = mensaje.contenido
                break
        return Respuesta(texto=f"Has dicho: {ultimo}")


class ModeloReglas(Modelo):
    PATRON_OPERACION = re.compile(r"(\d+[.,]?\d*)\s*([+\-*/x])\s*(\d+[.,]?\d*)")
    MONEDAS = {
        "usd": "USD", "dolar": "USD", "dolares": "USD",
        "gbp": "GBP", "libra": "GBP", "libras": "GBP",
        "jpy": "JPY", "yen": "JPY", "yenes": "JPY",
        "eur": "EUR", "euro": "EUR", "euros": "EUR",
    }
    MONEDAS_DISPARADORAS = {"USD", "GBP", "JPY"}
    PALABRAS_FAQ = ("envi", "devol", "horario", "pag")  # stems: also match "enviar", "devolución", "pagar"
    SALUDOS = {"hola", "buenas", "buenos", "hey", "saludos"}
    # Reto 4: "...y multiplícalo por 3", "...y réstale 5", "...divídelo entre 2"
    PATRON_ENCADENADA = re.compile(
        r"\b(multiplic|divid|sum|rest)\w*\s+(?:por|entre|a|le|en)?\s*(\d+(?:[.,]\d+)?)"
    )
    OPERADOR_ENCADENADO = {"multiplic": "*", "divid": "/", "sum": "+", "rest": "-"}
    PATRON_RESULTADO = re.compile(r"=\s*(-?\d+(?:\.\d+)?)")
    PATRON_HORA = re.compile(r"\b(que hora (es|son)|la hora|hora actual|que dia es|a que dia estamos|fecha de hoy)\b")

    # Crea el modelo con el nombre "reglas".
    def __init__(self):
        super().__init__("reglas")

    # Pide una herramienta según el texto (operación, moneda o FAQ) o responde; tras un resultado, da la frase final.
    def responder(self, conversacion, herramientas) -> Respuesta:
        mensajes = conversacion.get_mensajes()
        if not mensajes:
            return Respuesta(texto="No estoy seguro, ¿puedes reformularlo?")
        ultimo = mensajes[-1]
        if ultimo.rol == "herramienta":
            pregunta, resultados = self._turno_actual(mensajes)
            siguiente = self._paso_encadenado(pregunta, resultados)
            if siguiente is not None:
                return siguiente
            return Respuesta(texto=self._frase_final(resultados))

        texto = ultimo.contenido
        normal = _normalizar(texto)
        palabras = re.findall(r"\w+", normal)

        m = self.PATRON_OPERACION.search(texto)
        if m:
            a, op, b = m.groups()
            op = "*" if op == "x" else op
            return Respuesta(
                herramienta="calculadora",
                argumentos={"a": _numero(a), "b": _numero(b), "operacion": op},
            )

        monedas = [self.MONEDAS[p] for p in palabras if p in self.MONEDAS]
        if self.MONEDAS_DISPARADORAS & set(monedas):
            origen = monedas[0]
            destino = next((x for x in monedas if x != origen), "EUR")
            cantidad = re.search(r"\d+(?:[.,]\d+)?", texto)
            return Respuesta(
                herramienta="conversor_moneda",
                argumentos={
                    "cantidad": _numero(cantidad.group()) if cantidad else None,
                    "origen": origen,
                    "destino": destino,
                },
            )

        if self.PATRON_HORA.search(normal):
            return Respuesta(herramienta="reloj", argumentos={})

        if any(p in normal for p in self.PALABRAS_FAQ):
            return Respuesta(herramienta="buscador_faq", argumentos={"pregunta": texto})

        if self.SALUDOS & set(palabras):
            return Respuesta(texto="¡Hola! Soy NEXO, ¿en qué te ayudo?")

        return Respuesta(texto="No estoy seguro, ¿puedes reformularlo?")

    # Devuelve la última pregunta del usuario y los resultados de herramientas que vinieron después.
    @staticmethod
    def _turno_actual(mensajes):
        """Last user message and the tool results that came after it."""
        for i in range(len(mensajes) - 1, -1, -1):
            if mensajes[i].rol == "usuario":
                return mensajes[i].contenido, [m.contenido for m in mensajes[i + 1:] if m.rol == "herramienta"]
        return "", [m.contenido for m in mensajes if m.rol == "herramienta"]

    # Reto 4: si se pide una segunda operación, vuelve a pedir la calculadora con el resultado anterior.
    def _paso_encadenado(self, pregunta, resultados):
        """Reto 4: if the question asks for a second operation, chain it onto the first result."""
        if len(resultados) != 1 or resultados[0].startswith("Error"):
            return None
        operacion = self.PATRON_ENCADENADA.search(_normalizar(pregunta))
        valor = self.PATRON_RESULTADO.search(resultados[0])
        if not operacion or not valor:
            return None
        verbo, numero = operacion.groups()
        return Respuesta(
            herramienta="calculadora",
            argumentos={"a": _numero(valor.group(1)), "b": _numero(numero),
                        "operacion": self.OPERADOR_ENCADENADO[verbo]},
        )

    # Construye la respuesta final a partir de los resultados de las herramientas.
    @classmethod
    def _frase_final(cls, resultados):
        if len(resultados) >= 2 and not any(r.startswith("Error") for r in resultados):
            return f"Primero, {resultados[-2]}; después, {resultados[-1]}. ¿Necesitas algo más?"
        return cls._frase_resultado(resultados[-1])

    # Convierte un único resultado de herramienta en una frase para el usuario.
    @staticmethod
    def _frase_resultado(contenido):
        if contenido.startswith("Error"):
            return f"No he podido completar la operación. {contenido}"
        if contenido == "No encontrado":
            return "No he encontrado información sobre eso. ¿Puedes reformular la pregunta?"
        if re.fullmatch(r"[\d.\s+\-*/=]+", contenido):
            return f"El resultado es {contenido}. ¿Necesitas algo más?"
        if contenido.startswith(("Son las", "Es la")):
            return contenido  # el reloj ya devuelve una frase completa
        if " = " in contenido:
            return f"{contenido}."
        return f"Según nuestra información: {contenido}"


class ModeloLLM(Modelo):
    """Modelo real: envía la conversación a una API de chat (compatible con OpenAI) y devuelve el texto.

    Reintenta con espera exponencial (tenacity) ante 429, 5xx y cortes de red.
    Si se le da `al_fragmento`, pide la respuesta en streaming (SSE) y la va entregando trozo a trozo.
    Funciona también con modelos de razonamiento (p. ej. openai/gpt-oss-120b en Groq): `reasoning_effort`
    ("low", "medium" o "high") controla cuánto piensan, y ese pensamiento NO se muestra (include_reasoning=false)
    pero SÍ gasta tokens del límite `max_tokens`.
    Usa las herramientas de verdad (function calling): envía su esquema JSON, y si el modelo responde con una
    llamada la devuelve como Respuesta(herramienta=..., argumentos=...) para que el Agente la ejecute y vuelva a
    preguntar con el resultado. `instrucciones` es el mensaje de sistema (quién es NEXO, qué skills hay).
    Si el modelo pide varias herramientas a la vez, se atiende la primera y el modelo pedirá las demás después."""

    ESFUERZOS = ("low", "medium", "high")
    CAMPOS_LIMITE = ("max_tokens", "max_completion_tokens")  # nombre del límite en la petición (Groq prefiere el 2.º)

    ESPERA_MIN, ESPERA_MAX = 1, 10  # segundos de espera exponencial entre intentos

    ROL_API = {"usuario": "user", "asistente": "assistant", "herramienta": "user"}

    # Guarda la configuración; `cliente` es opcional y permite inyectar uno falso en las pruebas.
    def __init__(self, api_key, url, modelo="gpt-4o", max_tokens=150, temperature=0.7,
                 timeout=30, cliente=None, reintentos=5, espera=None, al_reintentar=None, al_fragmento=None,
                 registro_uso=None, pedir_uso=True, reasoning_effort=None, campo_limite="max_tokens",
                 instrucciones=None, usar_herramientas=True):
        super().__init__("llm")
        if reasoning_effort is not None and reasoning_effort not in self.ESFUERZOS:
            raise ErrorConfiguracion(f"reasoning_effort debe ser uno de {self.ESFUERZOS} (recibido: {reasoning_effort!r})")
        if campo_limite not in self.CAMPOS_LIMITE:
            raise ErrorConfiguracion(f"campo_limite debe ser uno de {self.CAMPOS_LIMITE} (recibido: {campo_limite!r})")
        if not isinstance(reintentos, int) or isinstance(reintentos, bool) or reintentos < 1:
            raise ErrorConfiguracion("reintentos debe ser un entero >= 1")
        if not api_key or not str(api_key).strip():
            raise ErrorConfiguracion("ModeloLLM necesita una api_key")
        self._api_key = api_key
        self._url = url
        self.modelo_api = modelo
        self.max_tokens = max_tokens
        self.reasoning_effort = reasoning_effort  # solo se envía si no es None (los modelos normales no lo admiten)
        self.campo_limite = campo_limite
        self.temperature = temperature
        self._timeout = timeout
        self._cliente = cliente
        self._reintentos = reintentos
        self._espera = espera                # estrategia de espera de tenacity (None = exponencial)
        self._al_reintentar = al_reintentar  # opcional: función(intento, error) para avisar al usuario
        self._al_fragmento = al_fragmento    # opcional: función(texto) que recibe cada trozo en streaming
        self._registro_uso = registro_uso    # opcional: objeto con registrar(modelo, pregunta, uso)
        self._pedir_uso = pedir_uso          # en streaming, pide a la API que informe de los tokens
        self.instrucciones = instrucciones   # mensaje de sistema (None = sin él)
        self.usar_herramientas = usar_herramientas  # False: no envía herramientas (para proveedores que no las admiten)
        self.ultimo_uso = None               # UsoLLM de la última respuesta (suma de las vueltas del turno)
        self._uso_turno = None
        self.ultimo_error_registro = None    # ErrorPersistencia si falló el último registro

    # Crea el cliente HTTP la primera vez que hace falta (así el dominio no exige httpx hasta usarlo).
    def _obtener_cliente(self):
        if self._cliente is None:
            import httpx
            self._cliente = httpx.Client(timeout=self._timeout)
        return self._cliente

    # Traduce los mensajes de NEXO al formato de la API.
    # Con function calling, un resultado cuya llamada se conoce se convierte en el par que exige la API:
    # un mensaje "assistant" con la llamada (tool_calls) y un mensaje "tool" con el resultado.
    # Sin él (o si no se sabe qué llamada fue), el resultado va como texto etiquetado.
    @classmethod
    def _mensajes_api(cls, mensajes, con_herramientas=False):
        resultado = []
        for i, m in enumerate(mensajes):
            llamada = m.llamada if m.rol == "herramienta" else None
            if con_herramientas and llamada is not None:
                identificador = llamada["id"] or f"call_{i}"
                resultado.append({"role": "assistant", "content": None, "tool_calls": [{
                    "id": identificador, "type": "function",
                    "function": {"name": llamada["nombre"],
                                 "arguments": json.dumps(llamada["argumentos"], ensure_ascii=False)}}]})
                resultado.append({"role": "tool", "tool_call_id": identificador, "name": llamada["nombre"],
                                  "content": m.contenido})
                continue
            contenido = f"[Resultado de herramienta] {m.contenido}" if m.rol == "herramienta" else m.contenido
            resultado.append({"role": cls.ROL_API[m.rol], "content": contenido})
        return resultado

    # Valida la petición y la envía a la API. Devuelve el texto de la respuesta o, si el modelo decide usar una
    # herramienta, la petición de esa herramienta (el Agente la ejecuta y vuelve a llamar con el resultado).
    def responder(self, conversacion, herramientas) -> Respuesta:
        mensajes = conversacion.get_mensajes()
        self.ultimo_uso = None  # si esta petición falla, no debe quedar el uso de la anterior
        validar_peticion(mensajes, self.max_tokens, self.temperature)
        con_herramientas = self.usar_herramientas and bool(herramientas)
        mensajes_api = self._mensajes_api(mensajes, con_herramientas)
        if self.instrucciones:
            mensajes_api.insert(0, {"role": "system", "content": self.instrucciones})
        payload = {
            "model": self.modelo_api,
            "messages": mensajes_api,
            self.campo_limite: self.max_tokens,
            "temperature": self.temperature,
        }
        if con_herramientas:
            payload["tools"] = [h.esquema() for h in herramientas]
            payload["tool_choice"] = "auto"
        if self.reasoning_effort is not None:
            payload["reasoning_effort"] = self.reasoning_effort
            payload["include_reasoning"] = False  # no queremos recibir el "pensamiento", solo la respuesta
        if self._al_fragmento is None:
            resp = self._enviar_con_reintentos(payload)
            texto, llamada = self._extraer_mensaje(resp)
            datos = self._json_o_vacio(resp)
            uso = self._uso_de_datos(self._usage_de(datos))
            motivo = self._motivo_fin(datos)
        else:
            payload["stream"] = True
            if self._pedir_uso:
                payload["stream_options"] = {"include_usage": True}
            texto, uso, motivo, llamada = self._reintentador()(self._recibir_stream, payload)
        self._comprobar_no_cortada(texto, motivo)
        # Si el proveedor no informó de los tokens, se estiman (y queda marcado como estimado).
        uso = uso or UsoLLM(estimar_tokens(" ".join(m.contenido for m in mensajes)),
                            estimar_tokens(texto), estimado=True)
        self.ultimo_uso = self._acumular_uso(mensajes, uso)
        self._registrar(mensajes, uso)
        if llamada is not None:
            identificador, nombre, argumentos = llamada
            return Respuesta(herramienta=nombre, argumentos=argumentos, id_llamada=identificador)
        return Respuesta(texto=texto)

    # Suma los tokens de las vueltas de un mismo turno (pregunta -> herramientas -> respuesta) para mostrar y cobrar el total.
    # Un turno nuevo empieza cuando el último mensaje no es el resultado de una herramienta.
    def _acumular_uso(self, mensajes, uso):
        if mensajes[-1].rol == "herramienta" and self._uso_turno is not None:
            uso = UsoLLM(self._uso_turno.tokens_entrada + uso.tokens_entrada,
                         self._uso_turno.tokens_salida + uso.tokens_salida,
                         estimado=self._uso_turno.estimado or uso.estimado)
        self._uso_turno = uso
        return uso

    # Un modelo de razonamiento puede gastar TODO el límite pensando y no escribir nada: se avisa con el remedio.
    def _comprobar_no_cortada(self, texto, motivo):
        if motivo == "length" and not texto.strip():
            raise ErrorProveedor(
                f"El modelo agotó el límite de {self.max_tokens} tokens sin llegar a responder "
                "(los modelos de razonamiento gastan parte pensando). "
                "Sube LLM_MAX_TOKENS en .env o baja LLM_REASONING_EFFORT a low.",
                reintentable=False,
            )

    # Bloque de tokens de una respuesta: "usage" estándar, o "x_groq.usage" (formato antiguo de Groq en streaming).
    @staticmethod
    def _usage_de(datos):
        if not isinstance(datos, dict):
            return None
        x_groq = datos.get("x_groq")
        return datos.get("usage") or (x_groq.get("usage") if isinstance(x_groq, dict) else None)

    # Motivo por el que terminó la respuesta ("stop", "length"...) o None si no se informa.
    @staticmethod
    def _motivo_fin(datos):
        try:
            return datos["choices"][0].get("finish_reason")
        except (KeyError, IndexError, TypeError, AttributeError):
            return None

    # Anota el uso en el registro (si lo hay). Un fallo al anotar no debe perder una respuesta ya entregada.
    def _registrar(self, mensajes, uso):
        self.ultimo_error_registro = None
        if self._registro_uso is None:
            return
        pregunta = next((m.contenido for m in reversed(mensajes) if m.rol == "usuario"), "")
        try:
            self._registro_uso.registrar(self.modelo_api, pregunta, uso)
        except ErrorPersistencia as e:
            self.ultimo_error_registro = e

    # Convierte el bloque "usage" de la API en UsoLLM (None si falta o es inválido).
    @staticmethod
    def _uso_de_datos(usage):
        try:
            return UsoLLM(int(usage["prompt_tokens"]), int(usage["completion_tokens"]))
        except (KeyError, TypeError, ValueError):
            return None

    # El JSON de la respuesta como dict (vacío si no se puede leer).
    @staticmethod
    def _json_o_vacio(resp):
        try:
            datos = resp.json()
        except ValueError:
            return {}
        return datos if isinstance(datos, dict) else {}

    # Errores que significan "no hubo respuesta": cortes de conexión y timeouts (también los de httpx).
    @staticmethod
    def _errores_de_red():
        errores = (ConnectionError, TimeoutError)
        try:
            import httpx
            return errores + (httpx.TransportError,)
        except ImportError:
            return errores

    # Crea el reintentador de tenacity: solo reintenta ErrorProveedor.reintentable y relanza el último error.
    def _reintentador(self):
        from tenacity import Retrying, retry_if_exception, stop_after_attempt, wait_exponential
        return Retrying(
            stop=stop_after_attempt(self._reintentos),
            wait=self._espera or wait_exponential(multiplier=1, min=self.ESPERA_MIN, max=self.ESPERA_MAX),
            retry=retry_if_exception(lambda e: isinstance(e, ErrorProveedor) and e.reintentable),
            before_sleep=self._avisar_reintento,
            reraise=True,
        )

    # Avisa (si hay función registrada) de que va a reintentar: nº del intento que falló y su error.
    def _avisar_reintento(self, estado):
        if self._al_reintentar is not None:
            self._al_reintentar(estado.attempt_number, estado.outcome.exception())

    # Envía la petición; ante errores reintentables vuelve a intentarlo hasta agotar los intentos.
    def _enviar_con_reintentos(self, payload):
        return self._reintentador()(self._enviar, payload)

    # Un único intento: hace el POST y convierte fallos de red o códigos != 200 en ErrorProveedor.
    def _enviar(self, payload):
        cabeceras = {"Authorization": f"Bearer {self._api_key}"}
        try:
            resp = self._obtener_cliente().post(self._url, json=payload, headers=cabeceras,
                                                timeout=self._timeout)
        except self._errores_de_red() as e:
            raise ErrorProveedor(f"Error de red al contactar con la API ({type(e).__name__})") from e
        if resp.status_code != 200:
            raise self._error_http(resp)
        return resp

    # ErrorProveedor para una respuesta con código != 200. Un 400 «tool_use_failed» (el modelo escribió mal la
    # llamada a la herramienta) es un fallo del modelo, no de la petición: otro intento suele salir bien.
    @staticmethod
    def _error_http(resp):
        cuerpo = str(resp.text)
        fallo_de_llamada = resp.status_code == 400 and "tool_use_failed" in cuerpo
        return ErrorProveedor(f"La API respondió con el código {resp.status_code}: {cuerpo[:200]}",
                              resp.status_code, reintentable=True if fallo_de_llamada else None)

    # Un intento en streaming: abre la conexión, entrega cada fragmento a `al_fragmento` y devuelve
    # (texto completo, uso informado o None, motivo de fin o None, llamada a herramienta o None).
    # Solo se reintenta si el fallo ocurre ANTES de entregar texto (si no, el usuario vería trozos repetidos).
    def _recibir_stream(self, payload):
        cabeceras = {"Authorization": f"Bearer {self._api_key}"}
        partes, uso, motivo, llamadas = [], None, None, {}
        try:
            with self._obtener_cliente().stream("POST", self._url, json=payload, headers=cabeceras,
                                                timeout=self._timeout) as resp:
                if resp.status_code != 200:
                    resp.read()
                    raise self._error_http(resp)
                for linea in resp.iter_lines():
                    fragmento, uso_linea, fin, motivo_linea, trozos_llamada = self._interpretar_sse(linea)
                    if fragmento:
                        partes.append(fragmento)
                        self._al_fragmento(fragmento)
                    self._juntar_llamadas(llamadas, trozos_llamada)
                    uso = uso_linea or uso
                    motivo = motivo_linea or motivo
                    if fin:
                        break
        except self._errores_de_red() as e:
            raise ErrorProveedor(f"Error de red durante la respuesta ({type(e).__name__})",
                                 reintentable=not partes) from e
        llamada = None
        if llamadas:
            primera = llamadas[min(llamadas)]
            llamada = self._llamada_de(primera["id"], primera["nombre"], primera["argumentos"])
        return "".join(partes), uso, motivo, llamada

    # En streaming la llamada a una herramienta llega a trozos (el nombre primero y los argumentos poco a poco,
    # con un "index" por llamada): este método los va juntando en `acumuladas`.
    @staticmethod
    def _juntar_llamadas(acumuladas, trozos):
        for trozo in trozos:
            if not isinstance(trozo, dict):
                continue
            actual = acumuladas.setdefault(trozo.get("index") or 0, {"id": None, "nombre": "", "argumentos": ""})
            if trozo.get("id"):
                actual["id"] = trozo["id"]
            funcion = trozo.get("function") or {}
            if funcion.get("name") and not actual["nombre"]:
                actual["nombre"] = funcion["name"]
            if isinstance(funcion.get("arguments"), str):
                actual["argumentos"] += funcion["arguments"]

    # Convierte lo que informa la API (id, nombre y argumentos en JSON) en (id, nombre, dict de argumentos).
    # Argumentos ilegibles se tratan como vacíos: la herramienta responderá «falta el argumento…» y el modelo corregirá.
    @staticmethod
    def _llamada_de(identificador, nombre, argumentos):
        if not isinstance(nombre, str) or not nombre.strip():
            raise ErrorProveedor("La API pidió una herramienta sin indicar su nombre", reintentable=False)
        if isinstance(argumentos, str):
            try:
                argumentos = json.loads(argumentos) if argumentos.strip() else {}
            except ValueError:
                argumentos = {}
        if not isinstance(argumentos, dict):
            argumentos = {}
        nombre = nombre.strip().removeprefix("functions.")  # gpt-oss a veces escribe el nombre con este prefijo
        return (identificador if isinstance(identificador, str) else None), nombre, argumentos

    # Interpreta UNA línea SSE y devuelve (texto nuevo | None, UsoLLM | None, ¿es el «[DONE]» final?,
    # motivo de fin | None, trozos de llamada a herramienta).
    # Solo lee "content": el "reasoning" (pensamiento) de los modelos de razonamiento se ignora.
    @classmethod
    def _interpretar_sse(cls, linea):
        if isinstance(linea, bytes):
            linea = linea.decode("utf-8", errors="replace")
        linea = linea.strip()
        if not linea.startswith("data:"):
            return None, None, False, None, []  # línea vacía, comentario (":...") u otro campo SSE
        dato = linea[len("data:"):].strip()
        if dato == "[DONE]":
            return None, None, True, None, []
        try:
            datos = json.loads(dato)
        except ValueError as e:
            raise ErrorProveedor("La API envió un fragmento ilegible", reintentable=False) from e
        if not isinstance(datos, dict):
            return None, None, False, None, []
        if "error" in datos:
            raise ErrorProveedor(f"La API devolvió un error en el stream: {str(datos['error'])[:200]}",
                                 reintentable=False)
        uso = cls._uso_de_datos(cls._usage_de(datos))
        choices = datos.get("choices")
        delta = (choices[0].get("delta") or {}) if choices else {}
        trozos = delta.get("tool_calls")
        return (delta.get("content") or None, uso, False, cls._motivo_fin(datos),
                trozos if isinstance(trozos, list) else [])

    # Saca de choices[0].message el texto y la llamada a herramienta (None si no hay); si la forma no es la esperada,
    # lanza ErrorProveedor.
    @classmethod
    def _extraer_mensaje(cls, resp):
        try:
            mensaje = resp.json()["choices"][0]["message"]
            texto = mensaje.get("content") or ""
            llamadas = mensaje.get("tool_calls")
            primera = llamadas[0] if isinstance(llamadas, list) and llamadas else None
            if primera is None:
                return texto, None
            funcion = primera.get("function") or {}
            return texto, cls._llamada_de(primera.get("id"), funcion.get("name"), funcion.get("arguments"))
        except (ValueError, KeyError, IndexError, TypeError, AttributeError) as e:
            raise ErrorProveedor("La respuesta de la API no tiene el formato esperado", resp.status_code) from e
