"""
Roda do mouse nas janelas do manual.

O CTkScrollableFrame rola pouco por clique da roda no Windows
(20 px) e ignora a roda quando o mouse esta sobre uma caixa de
texto. No manual quase tudo e texto, entao a pagina "travava"
ou descia devagar dependendo de onde estava o mouse.

Aqui a janela trata a roda sozinha: descobre qual area rolavel
esta embaixo do mouse e rola ela num passo confortavel.
"""

import sys
import tkinter as tk


PIXELS_POR_CLIQUE = 90


def _area_do_widget(widget, areas):
    while widget is not None:
        for area in areas:
            if widget is area or widget is getattr(area, "_parent_canvas", None):
                return area
        widget = getattr(widget, "master", None)
    return None


def _passos(event):
    if getattr(event, "num", None) == 4:
        return -1.0
    if getattr(event, "num", None) == 5:
        return 1.0

    delta = getattr(event, "delta", 0) or 0

    if sys.platform == "darwin":
        return -float(delta)

    return -delta / 120.0


class Roda:

    def __init__(self, janela, areas, escala=1.0):
        self.janela = janela
        self.areas = list(areas)
        self.escala = escala
        self._resto = 0.0

        for evento in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            janela.bind(evento, self.rolar, add="+")

        for area in self.areas:
            try:
                # Rola em pixels em qualquer sistema.
                area._parent_canvas.configure(yscrollincrement=1)
            except (tk.TclError, AttributeError):
                pass

    def ligar(self, widget):
        """
        Para caixas de texto: a roda sobre elas rola a pagina
        (e nao o texto por dentro).
        """
        alvo = getattr(widget, "_textbox", widget)

        for evento in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            try:
                alvo.bind(evento, self.rolar)
            except tk.TclError:
                pass

    def rolar(self, event):
        widget = event.widget

        if isinstance(widget, str):
            try:
                widget = self.janela.nametowidget(widget)
            except (KeyError, tk.TclError):
                return None

        area = _area_do_widget(widget, self.areas)

        if area is None:
            return None

        try:
            canvas = area._parent_canvas

            if canvas.yview() == (0.0, 1.0):
                return "break"

            pixels = _passos(event) * PIXELS_POR_CLIQUE * self.escala + self._resto
            inteiro = int(pixels)
            self._resto = pixels - inteiro

            if inteiro:
                canvas.yview_scroll(inteiro, "units")
        except (tk.TclError, AttributeError):
            return None

        # Impede a rolagem lenta do CTk e o texto rolando por dentro.
        return "break"
