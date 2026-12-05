import logging
import queue
import sys
import tkinter as tk


from PIL import Image


logger = logging.getLogger(
    "marvin.tray"
)


try:
    import pystray

except ImportError:
    pystray = None


class TrayController:
    """
    Controla o icone da bandeja do Windows.

    Callbacks do pystray sao encaminhados
    para a thread principal do Tkinter.
    """

    def __init__(
        self,
        root,
        *,
        on_show,
        on_new_task,
        on_home,
        on_toggle_compact,
        compact_enabled,
        on_settings,
        on_exit,
        on_quick_capture=None,
        quick_capture_hotkey="",
        on_manual=None,
        on_checklist=None,
        compact_disponivel=None,
    ):
        self.root = root

        self._on_manual = on_manual
        self._on_checklist = on_checklist
        self._compact_disponivel = compact_disponivel

        self._on_quick_capture = on_quick_capture
        self._quick_capture_hotkey = quick_capture_hotkey

        self._on_show = on_show

        self._on_new_task = (
            on_new_task
        )

        self._on_home = on_home

        self._on_toggle_compact = (
            on_toggle_compact
        )

        self._compact_enabled = (
            compact_enabled
        )

        self._on_settings = (
            on_settings
        )

        self._on_exit = (
            on_exit
        )

        self._actions = (
            queue.Queue()
        )

        self._icon = None
        self._loop_started = False
        self._action_job = None
        self._stopped = False


    @property
    def running(self):
        return (
            self._icon is not None
        )


    def dispatch(
        self,
        callback,
    ):
        if self._stopped:
            return

        self._actions.put(
            callback
        )


    def _start_action_loop(self):

        if self._loop_started:
            return

        self._loop_started = True

        try:
            self._action_job = (
                self.root.after(
                    100,
                    self._process_actions,
                )
            )

        except tk.TclError:
            self._action_job = None
            self._loop_started = False



    def _process_actions(self):

        self._action_job = None

        if self._stopped:
            self._loop_started = False
            return

        try:
            while True:

                callback = (
                    self._actions
                    .get_nowait()
                )

                try:
                    callback()

                except Exception:
                    logger.exception(
                        "Erro em acao da bandeja."
                    )

        except queue.Empty:
            pass


        if self._stopped:
            self._loop_started = False
            return


        try:
            self._action_job = (
                self.root.after(
                    100,
                    self._process_actions,
                )
            )

        except tk.TclError:
            self._action_job = None
            self._loop_started = False



    def _image(self):

        # Icone da bandeja: o MARVIN (cabeca do modo compacto ou,
        # sem ela, o desenho parado). Caminhos ficam no catalogo.
        try:
            from .skins import catalogo

            marvin = catalogo.skin_padrao()
            arquivos = (
                marvin.imagens("compact")[:1]
                + marvin.imagens("idle")[:1]
            )
        except Exception:
            arquivos = []


        for arquivo in arquivos:

            if not arquivo.exists():
                continue

            try:
                imagem = (
                    Image.open(
                        arquivo
                    )
                    .convert(
                        "RGBA"
                    )
                )

                bbox = (
                    imagem
                    .getchannel("A")
                    .getbbox()
                )

                if bbox:
                    imagem = (
                        imagem.crop(
                            bbox
                        )
                    )

                imagem.thumbnail(
                    (56, 56),
                    Image.Resampling.NEAREST,
                )

                canvas = Image.new(
                    "RGBA",
                    (64, 64),
                    (0, 0, 0, 0),
                )

                x = (
                    64
                    - imagem.width
                ) // 2

                y = (
                    64
                    - imagem.height
                ) // 2

                canvas.paste(
                    imagem,
                    (x, y),
                    imagem,
                )

                return canvas

            except Exception:
                logger.exception(
                    "Erro ao carregar icone da bandeja."
                )


        return None


    def start(self):

        self._stopped = False

        self._start_action_loop()


        if self._icon is not None:
            return


        if pystray is None:
            logger.warning(
                "pystray nao instalado. "
                "Bandeja desativada."
            )

            return


        if sys.platform != "win32":
            return


        imagem = self._image()

        if imagem is None:
            logger.warning(
                "Nao foi possivel criar "
                "o icone da bandeja."
            )

            return


        menu = pystray.Menu(

            pystray.MenuItem(
                "Mostrar MARVIN",
                lambda icon, item:
                    self.dispatch(
                        self._on_show
                    ),
                default=True,
            ),

            pystray.MenuItem(
                lambda item: self._quick_capture_label(),
                lambda icon, item:
                    self.dispatch(
                        self._on_quick_capture
                    ),
                visible=self._on_quick_capture is not None,
            ),

            pystray.MenuItem(
                "Nova tarefa",
                lambda icon, item:
                    self.dispatch(
                        self._on_new_task
                    ),
            ),

            pystray.MenuItem(
                "Checklist",
                lambda icon, item:
                    self.dispatch(
                        self._on_checklist
                    ),
                visible=self._on_checklist is not None,
            ),
            pystray.MenuItem(
                "Manual",
                lambda icon, item:
                    self.dispatch(
                        self._on_manual
                    ),
                visible=self._on_manual is not None,
            ),
            pystray.MenuItem(
                "Central do MARVIN",
                lambda icon, item:
                    self.dispatch(
                        self._on_home
                    ),
            ),


            pystray.Menu.SEPARATOR,

            pystray.MenuItem(
                "Modo compacto",
                lambda icon, item:
                    self.dispatch(
                        self._on_toggle_compact
                    ),

                checked=lambda item:
                    bool(
                        self._compact_enabled()
                    ),
                # Skin sem modo compacto (ex.: logo): some do menu.
                visible=lambda item: self._compacto_disponivel(),
            ),

            pystray.MenuItem(
                "Configuracoes",
                lambda icon, item:
                    self.dispatch(
                        self._on_settings
                    ),
            ),

            pystray.Menu.SEPARATOR,

            pystray.MenuItem(
                "Sair",
                lambda icon, item:
                    self.dispatch(
                        self._on_exit
                    ),
            ),
        )


        self._icon = pystray.Icon(
            "MARVIN",
            imagem,
            "MARVIN",
            menu,
        )


        self._icon.run_detached()


        logger.info(
            "Icone da bandeja iniciado."
        )


    def _compacto_disponivel(self):
        if not callable(self._compact_disponivel):
            return True
        try:
            return bool(self._compact_disponivel())
        except Exception:
            return True

    def _quick_capture_label(self):
        atalho = self._quick_capture_hotkey

        if callable(atalho):
            try:
                atalho = atalho()
            except Exception:
                atalho = ""

        return (
            f"Captura rápida ({atalho})"
            if atalho
            else "Captura rápida"
        )


    def update_menu(self):

        icon = self._icon

        if icon is None:
            return

        try:
            icon.update_menu()

        except Exception:
            pass


    def stop(self):

        self._stopped = True
        self._loop_started = False

        job = self._action_job
        self._action_job = None

        if job is not None:
            try:
                self.root.after_cancel(
                    job
                )

            except Exception:
                pass


        icon = self._icon
        self._icon = None

        if icon is None:
            return

        try:
            icon.stop()

        except Exception:
            pass

