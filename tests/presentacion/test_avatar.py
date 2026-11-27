from presentacion.avatar import AvatarRobot
from presentacion.maquina_chat import HABLANDO, PENSANDO, REPOSO

PERMITIDOS = {"delete", "create_polygon", "create_rectangle", "create_oval", "create_line", "create_arc", "create_text"}


class LienzoGrabador:
    """Anota cada llamada y rechaza cualquier método que tkinter.Canvas no tenga entre los que usamos."""

    def __init__(self):
        self.llamadas = []

    def __getattr__(self, nombre):
        if nombre in PERMITIDOS:
            return lambda *a, **k: self.llamadas.append((nombre, a, k))
        raise AttributeError(nombre)


def fotograma(estado, t):
    lienzo = LienzoGrabador()
    AvatarRobot(lienzo).dibujar(estado, t)
    return lienzo.llamadas


def test_todos_los_estados_dibujan_sin_error_y_empiezan_borrando():
    for estado in (REPOSO, PENSANDO, HABLANDO):
        for t in range(0, 400):
            llamadas = fotograma(estado, t)
            assert llamadas[0] == ("delete", ("all",), {}) and len(llamadas) > 10


def test_nada_se_sale_del_lienzo():
    for estado in (REPOSO, PENSANDO, HABLANDO):
        for t in range(0, 300, 3):
            for nombre, args, _ in fotograma(estado, t):
                if nombre in ("delete", "create_text"):
                    continue
                coords = args[0] if nombre == "create_polygon" else args
                assert all(-1 <= c <= AvatarRobot.ANCHO + 1 for c in coords), (estado, t, nombre, coords)


def test_los_tres_estados_se_ven_distintos():
    d = {e: fotograma(e, 40) for e in (REPOSO, PENSANDO, HABLANDO)}
    assert d[REPOSO] != d[PENSANDO] != d[HABLANDO] and d[REPOSO] != d[HABLANDO]


def test_la_etiqueta_dice_el_estado():
    textos = {e: [k["text"] for n, _, k in fotograma(e, 0) if n == "create_text"][0] for e in (REPOSO, PENSANDO, HABLANDO)}
    assert textos[REPOSO] == "Listo" and textos[PENSANDO].startswith("Pensando") and textos[HABLANDO] == "Hablando"


def test_pensando_aparecen_burbujas_de_una_en_una():
    ovalos = {t: sum(1 for n, _, _ in fotograma(PENSANDO, t) if n == "create_oval") for t in (0, 10, 20)}
    assert ovalos[0] < ovalos[10] < ovalos[20]


def test_pensando_la_antena_parpadea_y_hablando_es_verde():
    def antena(estado, t):
        return [k["fill"] for n, a, k in fotograma(estado, t) if n == "create_oval" and a[0] == 102][0]
    assert antena(PENSANDO, 0) != antena(PENSANDO, 8)
    assert antena(HABLANDO, 0) == "#35c46b" and antena(REPOSO, 0) == "#9aa7d6"


def test_hablando_la_boca_se_abre_y_se_cierra():
    alturas = set()
    for t in range(0, 120):
        for n, a, k in fotograma(HABLANDO, t):
            if n == "create_oval" and a[0] == 94:
                alturas.add(round(a[3] - a[1], 1))
    assert len(alturas) > 20 and max(alturas) > 12 and min(alturas) < 6


def test_en_reposo_parpadea_de_vez_en_cuando():
    def lineas(t):
        return sum(1 for n, _, _ in fotograma(REPOSO, t) if n == "create_line")
    assert lineas(0) == lineas(50) + 2          # al parpadear los ojos pasan a ser dos rayas
    assert lineas(110) == lineas(0) and lineas(50) == lineas(60)


def test_pensando_las_pupilas_se_mueven():
    def pupilas(t):
        return [a for n, a, k in fotograma(PENSANDO, t) if n == "create_oval" and k.get("fill") == "#1b2559" and a[2] - a[0] == 14]
    assert pupilas(0) != pupilas(12)
