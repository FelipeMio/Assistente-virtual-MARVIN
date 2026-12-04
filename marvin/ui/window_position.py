import sys


def position_near(
    window,
    anchor,
    anchor_width=None,
    anchor_height=None,
    gap=12,
    margin=8,
):
    """
    Posiciona uma janela ao lado do MARVIN,
    respeitando o monitor em que ele esta.
    """

    window.update_idletasks()
    anchor.update_idletasks()

    ww = window.winfo_width()
    wh = window.winfo_height()

    # Janela ainda escondida (withdraw): o Tk informa 1x1.
    # Usa o tamanho que ela vai pedir ao aparecer.
    if not window.winfo_ismapped():
        ww = max(ww, window.winfo_reqwidth())
        wh = max(wh, window.winfo_reqheight())

    rx = anchor.winfo_x()
    ry = anchor.winfo_y()

    rw = (
        anchor_width
        if anchor_width is not None
        else anchor.winfo_width()
    )

    rh = (
        anchor_height
        if anchor_height is not None
        else anchor.winfo_height()
    )

    # Fallback: monitor principal
    mon_left = 0
    mon_top = 0
    mon_right = anchor.winfo_screenwidth()
    mon_bottom = anchor.winfo_screenheight()

    # Windows: detecta o monitor onde o MARVIN esta
    if sys.platform == "win32":
        try:
            import ctypes
            from ctypes import wintypes

            class MONITORINFO(ctypes.Structure):
                _fields_ = [
                    ("cbSize", wintypes.DWORD),
                    ("rcMonitor", wintypes.RECT),
                    ("rcWork", wintypes.RECT),
                    ("dwFlags", wintypes.DWORD),
                ]

            user32 = ctypes.windll.user32

            monitor = user32.MonitorFromWindow(
                anchor.winfo_id(),
                2,
            )

            info = MONITORINFO()
            info.cbSize = ctypes.sizeof(
                MONITORINFO
            )

            if user32.GetMonitorInfoW(
                monitor,
                ctypes.byref(info),
            ):
                mon_left = info.rcWork.left
                mon_top = info.rcWork.top
                mon_right = info.rcWork.right
                mon_bottom = info.rcWork.bottom

        except Exception:
            pass

    # Folga para a janela nao ficar colada na borda
    # da tela nem na barra de tarefas.
    mon_left += margin
    mon_top += margin
    mon_right -= margin
    mon_bottom -= margin

    # Prefere abrir do lado esquerdo
    if rx - ww - gap >= mon_left:
        px = rx - ww - gap

    # Se nao couber, tenta direita
    elif rx + rw + gap + ww <= mon_right:
        px = rx + rw + gap

    # Se ainda nao couber, prende dentro do monitor
    else:
        px = max(
            mon_left,
            min(
                rx - ww - gap,
                mon_right - ww,
            ),
        )

    # Centraliza verticalmente no MARVIN
    py = ry + (rh - wh) // 2

    py = max(
        mon_top,
        min(
            py,
            mon_bottom - wh,
        ),
    )

    window.geometry(
        f"+{px}+{py}"
    )

def areas_dos_monitores(root):
    """
    Retangulos (esquerda, topo, direita, baixo) da area util de
    cada monitor ligado. Fora do Windows: a tela inteira.
    """
    areas = []

    if sys.platform == "win32":
        try:
            import ctypes
            from ctypes import wintypes

            class MONITORINFO(ctypes.Structure):
                _fields_ = [
                    ("cbSize", wintypes.DWORD),
                    ("rcMonitor", wintypes.RECT),
                    ("rcWork", wintypes.RECT),
                    ("dwFlags", wintypes.DWORD),
                ]

            user32 = ctypes.windll.user32

            CALLBACK = ctypes.WINFUNCTYPE(
                ctypes.c_int,
                ctypes.c_void_p,
                ctypes.c_void_p,
                ctypes.POINTER(wintypes.RECT),
                ctypes.c_void_p,
            )

            def guardar(monitor, _dc, _rect, _dados):
                info = MONITORINFO()
                info.cbSize = ctypes.sizeof(MONITORINFO)
                if user32.GetMonitorInfoW(
                    ctypes.c_void_p(monitor), ctypes.byref(info)
                ):
                    w = info.rcWork
                    areas.append((w.left, w.top, w.right, w.bottom))
                return 1

            user32.EnumDisplayMonitors(None, None, CALLBACK(guardar), 0)

        except Exception:
            areas = []

        if not areas:
            # Plano B: o retangulo que junta todos os monitores.
            try:
                import ctypes

                m = ctypes.windll.user32.GetSystemMetrics
                x, y = m(76), m(77)
                areas = [(x, y, x + m(78), y + m(79))]
            except Exception:
                areas = []

    if not areas:
        areas = [(0, 0, root.winfo_screenwidth(), root.winfo_screenheight())]

    return areas


def posicao_visivel(x, y, largura, altura, areas, padrao):
    """
    Devolve (x, y) se a janela fica visivel o bastante em algum
    monitor (pelo menos metade da largura e da altura); senao, a
    posicao `padrao`. Evita o MARVIN "sumir" quando a posicao salva
    era de um monitor que nao esta mais ligado ou de outra resolucao.
    """
    if not isinstance(x, int) or not isinstance(y, int):
        return padrao

    for esquerda, topo, direita, baixo in areas:
        visivel_x = min(x + largura, direita) - max(x, esquerda)
        visivel_y = min(y + altura, baixo) - max(y, topo)

        if visivel_x >= largura // 2 and visivel_y >= altura // 2:
            return x, y

    return padrao
