"""Avatar del chatbot dibujado con formas (sin imágenes). Solo usa métodos de tkinter.Canvas."""
import math

from presentacion.maquina_chat import HABLANDO, PENSANDO, REPOSO


class AvatarRobot:
    """Robot que cambia según el estado: reposo (parpadea), pensando (mira alrededor, burbujas) y hablando (boca y ondas)."""

    ANCHO = ALTO = 220
    FONDO = "#f4f6ff"
    CABEZA, BORDE, OJO, PUPILA = "#5b7cfa", "#3a54b4", "#ffffff", "#1b2559"
    ANTENA = {"reposo": "#9aa7d6", "pensando": "#ffb020", "hablando": "#35c46b"}
    ETIQUETA = {"reposo": "Listo", "pensando": "Pensando", "hablando": "Hablando"}

    # Recibe el lienzo (un tkinter.Canvas o algo con los mismos métodos de dibujo).
    def __init__(self, lienzo):
        self._l = lienzo

    # Rectángulo con las esquinas redondeadas (polígono suavizado).
    def _redondeado(self, x0, y0, x1, y1, r, **estilo):
        p = [x0 + r, y0, x0 + r, y0, x1 - r, y0, x1 - r, y0, x1, y0, x1, y0 + r, x1, y0 + r, x1, y1 - r,
             x1, y1 - r, x1, y1, x1 - r, y1, x1 - r, y1, x0 + r, y1, x0 + r, y1, x0, y1, x0, y1 - r,
             x0, y1 - r, x0, y0 + r, x0, y0 + r, x0, y0]
        return self._l.create_polygon(p, smooth=True, **estilo)

    # Dibuja un fotograma completo según el estado y el número de fotograma (la animación).
    def dibujar(self, estado, fotograma):
        l, t = self._l, fotograma
        l.delete("all")
        dy = 3 * math.sin(t / 14)  # flotación suave

        # cuerpo, cuello y orejas
        self._redondeado(60, 168 + dy, 160, 205, 12, fill=self.BORDE, outline=self.BORDE)
        l.create_rectangle(98, 156 + dy, 122, 172 + dy, fill=self.BORDE, outline=self.BORDE)
        l.create_rectangle(28, 92 + dy, 42, 128 + dy, fill=self.BORDE, outline=self.BORDE)
        l.create_rectangle(178, 92 + dy, 192, 128 + dy, fill=self.BORDE, outline=self.BORDE)

        # cabeza
        self._redondeado(40, 62 + dy, 180, 162 + dy, 22, fill=self.CABEZA, outline=self.BORDE, width=3)

        # antena (pensando: parpadea entre dos colores)
        color = self.ANTENA[estado]
        if estado == PENSANDO and (t // 8) % 2:
            color = "#ffd666"
        l.create_line(110, 62 + dy, 110, 36 + dy, fill=self.BORDE, width=3)
        l.create_oval(102, 26 + dy, 118, 42 + dy, fill=color, outline=self.BORDE, width=2)

        self._ojos(estado, t, dy)
        self._boca(estado, t, dy)
        if estado == PENSANDO:
            self._burbujas(t, dy)
        if estado == HABLANDO:
            self._ondas(t, dy)

        puntos = "." * (1 + (t // 10) % 3) if estado == PENSANDO else ""
        l.create_text(110, 213, text=self.ETIQUETA[estado] + puntos, fill=self.BORDE, font=("Helvetica", 10, "bold"))

    # Ojos: parpadean en reposo, miran en círculo al pensar y se mueven poco al hablar.
    def _ojos(self, estado, t, dy):
        l = self._l
        parpadeo = estado == REPOSO and t % 110 < 5
        for cx in (80, 140):
            cy = 104 + dy
            if parpadeo:
                l.create_line(cx - 15, cy, cx + 15, cy, fill=self.PUPILA, width=3)
                continue
            l.create_oval(cx - 16, cy - 16, cx + 16, cy + 16, fill=self.OJO, outline=self.BORDE, width=2)
            if estado == PENSANDO:
                px, py = 8 * math.cos(t / 8), 5 * math.sin(t / 8)
            elif estado == HABLANDO:
                px, py = 2 * math.sin(t / 9), 0
            else:
                px, py = 0, 0
            l.create_oval(cx + px - 7, cy + py - 7, cx + px + 7, cy + py + 7, fill=self.PUPILA, outline=self.PUPILA)
        if estado == PENSANDO:  # una ceja levantada
            l.create_line(62, 78 + dy, 96, 71 + dy, fill=self.PUPILA, width=3)
            l.create_line(124, 72 + dy, 158, 79 + dy, fill=self.PUPILA, width=3)

    # Boca: sonrisa en reposo, «o» pequeña al pensar, abre y cierra al hablar.
    def _boca(self, estado, t, dy):
        l, y = self._l, 136 + dy
        if estado == HABLANDO:
            h = 4 + 12 * abs(math.sin(t / 2.7) * math.cos(t / 5.3))
            l.create_oval(94, y - h / 2, 126, y + h / 2, fill=self.PUPILA, outline=self.PUPILA)
        elif estado == PENSANDO:
            l.create_oval(103, y - 4, 117, y + 4, fill=self.PUPILA, outline=self.PUPILA)
        else:
            l.create_arc(92, y - 16, 128, y + 8, start=205, extent=130, style="arc", outline=self.PUPILA, width=3)

    # Burbujas de pensamiento que van apareciendo de una en una.
    def _burbujas(self, t, dy):
        cuantas = 1 + (t // 10) % 3
        for i, (x, y, r) in enumerate(((172, 52, 4), (186, 38, 6), (202, 20, 9))):
            if i < cuantas:
                self._l.create_oval(x - r, y - r + dy, x + r, y + r + dy, fill="#ffffff", outline=self.BORDE, width=2)

    # Ondas de sonido a los lados de la cabeza.
    def _ondas(self, t, dy):
        for i in range(1 + (t // 5) % 3):
            d = 8 * (i + 1)
            self._l.create_arc(28 - d, 98 + dy - d, 28 + d, 98 + dy + d + 30, start=125, extent=110,
                               style="arc", outline="#35c46b", width=2)
            self._l.create_arc(192 - d, 98 + dy - d, 192 + d, 98 + dy + d + 30, start=-55, extent=110,
                               style="arc", outline="#35c46b", width=2)
