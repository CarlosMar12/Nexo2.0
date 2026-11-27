import pytest
from tenacity import wait_none

from dominio.excepciones import ErrorConfiguracion, ErrorProveedor
from dominio.modelos import ModeloLLM
from tests.dominio.test_modelo_llm import RespuestaFalsa, conversacion, ok

PREGUNTA = conversacion(("usuario", "hola"))


class ClienteSecuencia:
    """Devuelve (o lanza) lo que le toque en cada llamada; la última se repite."""

    def __init__(self, *pasos):
        self.pasos, self.llamadas = list(pasos), 0

    def post(self, url, json=None, headers=None, timeout=None):
        paso = self.pasos[min(self.llamadas, len(self.pasos) - 1)]
        self.llamadas += 1
        if isinstance(paso, Exception):
            raise paso
        return paso


def modelo(*pasos, **kw):
    cliente = ClienteSecuencia(*pasos)
    m = ModeloLLM("sk-secreta-1234", "https://api.test", cliente=cliente, espera=wait_none(), **kw)
    return m, cliente


def fallo(codigo):
    return RespuestaFalsa(codigo, {}, "error")


def test_reintentable_segun_codigo():
    assert ErrorProveedor("x", 429).reintentable and ErrorProveedor("x", 500).reintentable
    assert ErrorProveedor("x", 503).reintentable and ErrorProveedor("x").reintentable
    for codigo in (400, 401, 403, 404, 200):
        assert not ErrorProveedor("x", codigo).reintentable


def test_429_se_recupera_al_tercer_intento():
    m, c = modelo(fallo(429), fallo(429), ok("por fin"))
    assert m.responder(PREGUNTA, []).texto == "por fin"
    assert c.llamadas == 3


def test_5xx_se_reintenta():
    m, c = modelo(fallo(503), ok())
    m.responder(PREGUNTA, [])
    assert c.llamadas == 2


def test_429_permanente_agota_5_intentos_y_relanza_el_error():
    m, c = modelo(fallo(429))
    with pytest.raises(ErrorProveedor) as info:
        m.responder(PREGUNTA, [])
    assert c.llamadas == 5 and info.value.status_code == 429


def test_numero_de_intentos_configurable():
    m, c = modelo(fallo(500), reintentos=2)
    with pytest.raises(ErrorProveedor):
        m.responder(PREGUNTA, [])
    assert c.llamadas == 2


def test_errores_4xx_no_se_reintentan():
    for codigo in (400, 401, 403, 404):
        m, c = modelo(fallo(codigo))
        with pytest.raises(ErrorProveedor):
            m.responder(PREGUNTA, [])
        assert c.llamadas == 1


def test_respuesta_200_mal_formada_no_se_reintenta():
    m, c = modelo(RespuestaFalsa(200, {}))
    with pytest.raises(ErrorProveedor):
        m.responder(PREGUNTA, [])
    assert c.llamadas == 1


def test_corte_de_red_y_timeout_se_reintentan():
    m, c = modelo(TimeoutError("lento"), ConnectionError("caída"), ok("recuperado"))
    assert m.responder(PREGUNTA, []).texto == "recuperado"
    assert c.llamadas == 3


def test_red_caida_permanente_da_error_proveedor_sin_codigo():
    m, c = modelo(ConnectionError("caída"), reintentos=3)
    with pytest.raises(ErrorProveedor) as info:
        m.responder(PREGUNTA, [])
    assert c.llamadas == 3 and info.value.status_code is None
    assert "sk-secreta" not in str(info.value)


def test_aviso_al_reintentar():
    avisos = []
    m, _ = modelo(fallo(429), fallo(500), ok(), al_reintentar=lambda n, e: avisos.append((n, e.status_code)))
    m.responder(PREGUNTA, [])
    assert avisos == [(1, 429), (2, 500)]


def test_peticion_invalida_no_cuenta_como_intento():
    from dominio.excepciones import PeticionInvalida
    from dominio.mensaje import Conversacion
    m, c = modelo(ok())
    with pytest.raises(PeticionInvalida):
        m.responder(Conversacion(), [])
    assert c.llamadas == 0


def test_reintentos_invalidos():
    for valor in (0, -1, 2.5, True):
        with pytest.raises(ErrorConfiguracion):
            ModeloLLM("sk-secreta-1234", "https://api.test", reintentos=valor)
