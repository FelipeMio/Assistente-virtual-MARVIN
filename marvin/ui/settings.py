import tkinter as tk

import customtkinter as ctk

from .branding import round_window, title_icon

from pathlib import Path
from tkinter import messagebox

from PIL import Image, ImageTk
import warnings

# A previa usa PhotoImage de proposito: CTkImage amplia
# a imagem pela escala do Windows e borra o pixel art,
# e o MARVIN na tela nao e ampliado. Assim a previa
# mostra o tamanho real. Silencia so esse aviso.
warnings.filterwarnings(
    "ignore",
    message="CTkLabel Warning: Given image is not CTkImage",
    category=UserWarning,
)

from ..config import save_cfg

# Imagens da previa que sairam da tela: ficam guardadas uns
# segundos antes de serem apagadas. No Windows, apagar a imagem
# enquanto o Tk ainda redesenha/fecha o rotulo derruba o MARVIN
# sem mensagem (acontecia ao salvar depois de mexer no tamanho).
_IMAGENS_EM_ESPERA = []


def _descartar_depois(root, foto, ms=5000):
    if foto is None:
        return

    _IMAGENS_EM_ESPERA.append(foto)

    def soltar():
        try:
            _IMAGENS_EM_ESPERA.remove(foto)
        except ValueError:
            pass

    try:
        root.after(ms, soltar)
    except Exception:
        pass
from ..sprites import (
    imagem_normal_da_skin,
    lista_skins,
    nome_curto_da_skin,
    raiz_da_skin,
    skin_configurada,
    skin_tem_compacto,
)
from ..hotkey import atalho_de_evento
from ..theme import get_modern_palette


class SettingsWindow:

    WIDTH = 430
    HEIGHT = 680

    def __init__(
        self,
        parent,
        companion,
        *,
        config,
        positioner,
        startup_enabled,
        set_startup_enabled,
        idle_frequency_options,
        idle_frequency_label,
        idle_msgs,
        waiting_phrases_factory,
        db_path,
        db_cleaner,
    ):
        self.comp = companion

        self.cfg = config

        self._positioner = positioner
        self._startup_enabled = startup_enabled
        self._set_startup_enabled = set_startup_enabled

        self._idle_frequency_options = (
            idle_frequency_options
        )

        self._idle_frequency_label = (
            idle_frequency_label
        )

        self._idle_msgs = idle_msgs

        self._waiting_phrases_factory = (
            waiting_phrases_factory
        )

        self._db_path = db_path
        self._db_cleaner = db_cleaner

        tema = self.cfg.get("tema", "escuro")

        self.colors = get_modern_palette(tema, "settings")

        self.win = ctk.CTkToplevel(parent)

        self.win.withdraw()
        self.win.overrideredirect(True)

        self.win.geometry(
            f"{self.WIDTH}x{self.HEIGHT}"
        )

        round_window(self.win, self.colors)

        self.win.transient(parent)

        self._drag_x = 0
        self._drag_y = 0

        # Tamanho e opacidade so valem depois de "Salvar".
        # Se a janela fechar sem salvar, a opacidade
        # testada ao vivo volta ao valor anterior.
        self._salvo = False
        self._opacidade_original = float(
            self.cfg.get("opacidade", 1.0)
        )

        self.win.bind(
            "<Destroy>",
            self._ao_fechar_sem_salvar,
            add="+",
        )

        self._build()

        self.win.update_idletasks()

        self._positioner(
            self.win,
            self.comp
        )

        self.win.deiconify()
        self.win.lift()
        self.win.grab_set()
        self.win.focus_force()

        self.win.bind(
            "<Escape>",
            lambda e: self._fechar_janela()
        )

    # ==========================================================
    # JANELA
    # ==========================================================

    def _drag_start(self, event):
        self._drag_x = (
            event.x_root
            - self.win.winfo_x()
        )

        self._drag_y = (
            event.y_root
            - self.win.winfo_y()
        )

    def _drag_move(self, event):
        x = event.x_root - self._drag_x
        y = event.y_root - self._drag_y

        self.win.geometry(
            f"+{x}+{y}"
        )

    # ==========================================================
    # COMPONENTES
    # ==========================================================

    def _section_title(
        self,
        parent,
        texto
    ):
        ctk.CTkLabel(
            parent,
            text=texto.upper(),
            text_color=self.colors["dim"],
            anchor="w",
            font=ctk.CTkFont(
                family="Segoe UI",
                size=10,
                weight="bold"
            )
        ).pack(
            fill="x",
            pady=(18, 7)
        )

    def _toggle_row(
        self,
        parent,
        titulo,
        descricao,
        variable
    ):
        row = ctk.CTkFrame(
            parent,
            fg_color="transparent"
        )

        row.pack(
            fill="x",
            padx=12,
            pady=10
        )

        text_area = ctk.CTkFrame(
            row,
            fg_color="transparent"
        )

        text_area.pack(
            side="left",
            fill="x",
            expand=True
        )

        ctk.CTkLabel(
            text_area,
            text=titulo,
            text_color=self.colors["text"],
            anchor="w",
            font=ctk.CTkFont(
                family="Segoe UI",
                size=12,
                weight="bold"
            )
        ).pack(
            fill="x"
        )

        ctk.CTkLabel(
            text_area,
            text=descricao,
            text_color=self.colors["dim"],
            anchor="w",
            font=ctk.CTkFont(
                family="Segoe UI",
                size=9
            )
        ).pack(
            fill="x",
            pady=(1, 0)
        )

        switch = ctk.CTkSwitch(
            row,
            text="",
            variable=variable,
            width=42,
            progress_color=self.colors["accent"],
            button_color=self.colors["card"],
            button_hover_color=self.colors["accent_hover"]
        )

        switch.pack(
            side="right",
            padx=(12, 0)
        )

    def _slider_block(
        self,
        parent,
        titulo,
        variable,
        from_,
        to,
        steps,
        valor,
        command
    ):
        block = ctk.CTkFrame(
            parent,
            fg_color="transparent"
        )

        block.pack(
            fill="x",
            pady=(0, 14)
        )

        top = ctk.CTkFrame(
            block,
            fg_color="transparent"
        )

        top.pack(
            fill="x",
            pady=(0, 7)
        )

        titulo_label = ctk.CTkLabel(
            top,
            text=titulo,
            text_color=self.colors["text"],
            anchor="w",
            font=ctk.CTkFont(
                family="Segoe UI",
                size=12,
                weight="bold"
            )
        )

        titulo_label.pack(
            side="left"
        )

        badge = ctk.CTkLabel(
            top,
            text=valor,
            width=50,
            height=24,
            corner_radius=7,
            fg_color=self.colors["surface"],
            text_color=self.colors["accent"],
            font=ctk.CTkFont(
                family="Segoe UI",
                size=10,
                weight="bold"
            )
        )

        badge.pack(
            side="right"
        )

        slider = ctk.CTkSlider(
            block,
            variable=variable,
            from_=from_,
            to=to,
            number_of_steps=steps,
            fg_color=self.colors["border"],
            progress_color=self.colors["accent"],
            button_color=self.colors["card"],
            button_hover_color=self.colors["accent_hover"],
            height=18,
            command=lambda value: command(
                value,
                badge
            )
        )

        slider.pack(
            fill="x"
        )

        # Para trocar o titulo depois (ex.: nome da skin).
        slider.titulo_label = titulo_label

        # CustomTkinter nao rola o CTkScrollableFrame quando
        # o cursor esta sobre um CTkSlider.
        # Redirecionamos esse evento para o scroll da pagina.
        slider.bind(
            "<MouseWheel>",
            self._scroll_settings_from_control,
            add="+"
        )

        return slider

    # ==========================================================
    # CALLBACKS VISUAIS
    # ==========================================================

    def _tema_visual_changed(self, valor):
        if valor == "Claro":
            self.v_tema.set("claro")
        else:
            self.v_tema.set("escuro")

    def _toggle_size_edit(self):
        """
        Os controles de tamanho so podem ser alterados
        quando 'Editar tamanho' estiver marcado.
        """

        enabled = bool(
            self.v_edit_size.get()
        )

        state = (
            "normal"
            if enabled
            else "disabled"
        )

        for slider in (
            getattr(
                self,
                "size_normal_slider",
                None
            ),
            getattr(
                self,
                "size_compact_slider",
                None
            ),
            getattr(
                self,
                "opacity_slider",
                None
            ),
        ):
            if slider is None:
                continue

            slider.configure(
                state=state,
                progress_color=(
                    self.colors["accent"]
                    if enabled
                    else self.colors["border"]
                ),
                button_color=(
                    self.colors["card"]
                    if enabled
                    else self.colors["surface"]
                ),
                button_hover_color=(
                    self.colors["accent_hover"]
                    if enabled
                    else self.colors["surface"]
                )
            )

        if (
            not enabled
            and hasattr(
                self,
                "size_preview_image_label"
            )
        ):
            self._clear_size_preview()


    def _clear_size_preview(self):
        """
        Limpa a demonstracao visual dos tamanhos.
        """

        if not hasattr(
            self,
            "size_preview_image_label"
        ):
            return

        self._soltar_imagem_previa()

        self.size_preview_image_label.configure(
            text=(
                "Mova um dos controles de tamanho "
                "para visualizar."
            )
        )

        self.size_preview_title.configure(
            text="Prévia — ajuste um tamanho"
        )


    def _soltar_imagem_previa(self):
        """
        Tira a imagem do rotulo da previa ANTES de soltar a
        referencia a ela.

        configure(image=None) do customtkinter nao limpa o
        rotulo interno; se a PhotoImage for apagada antes,
        o Tk tenta desenhar uma imagem que nao existe mais
        (TclError: image "pyimageNNN" doesn't exist).
        """
        label = self.size_preview_image_label

        try:
            label._label.configure(image="")
        except Exception:
            pass

        try:
            label.configure(image=None)
        except Exception:
            pass

        _descartar_depois(self.comp.root, self._size_preview_photo)
        self._size_preview_photo = None

    def _fechar_janela(self):
        """Fecha as Configuracoes tirando antes a imagem da previa."""
        try:
            self._soltar_imagem_previa()
        except Exception:
            pass

        try:
            self.win.grab_release()
        except Exception:
            pass

        try:
            self.win.destroy()
        except tk.TclError:
            pass


    def _update_size_preview(
        self,
        modo,
        valor
    ):
        """
        Mostra nas Configuracoes uma demonstracao do
        tamanho real do MARVIN sem trocar o modo atual.
        """

        if not bool(
            self.v_edit_size.get()
        ):
            return

        try:
            percentual = int(
                round(float(valor))
            )
        except (TypeError, ValueError):
            return

        percentual = max(
            60,
            min(120, percentual)
        )

        base = (
            Path(__file__)
            .resolve()
            .parents[1]
            / "assets"
            / "marvin"
        )

        try:

            # ==================================================
            # MODO NORMAL
            # Mesma regra do MARVIN:
            # 150 px no tamanho 100%.
            # ==================================================

            if modo == "normal":

                tamanho = max(
                    1,
                    int(
                        150
                        * percentual
                        / 100
                    )
                )

                # A skin em uso (gato, logo ou outra).
                imagem = imagem_normal_da_skin(
                    skin_configurada(self.cfg),
                    tamanho,
                )

                titulo = (
                    f"Prévia — Modo normal · "
                    f"{percentual}%"
                )


            # ==================================================
            # MODO COMPACTO
            # Repete a mesma regra usada pelo carregador real:
            # crop comum + limite de 92x64.
            # ==================================================

            elif modo == "compact":

                pasta = (
                    (raiz_da_skin(skin_configurada(self.cfg)) or base)
                    / "compact"
                )

                arquivos = [
                    pasta / "01.png",
                    pasta / "02.png",
                    pasta / "03.png",
                ]

                imagens = []

                for arquivo in arquivos:
                    if arquivo.exists():
                        imagens.append(
                            Image.open(
                                arquivo
                            ).convert("RGBA")
                        )

                if not imagens:
                    raise FileNotFoundError(
                        pasta
                    )

                caixas = []

                for img in imagens:
                    bbox = (
                        img
                        .getchannel("A")
                        .getbbox()
                    )

                    if bbox:
                        caixas.append(
                            bbox
                        )

                if not caixas:
                    return

                left = min(
                    b[0]
                    for b in caixas
                )

                top = min(
                    b[1]
                    for b in caixas
                )

                right = max(
                    b[2]
                    for b in caixas
                )

                bottom = max(
                    b[3]
                    for b in caixas
                )

                crop_box = (
                    left,
                    top,
                    right,
                    bottom
                )

                largura = (
                    right
                    - left
                )

                altura = (
                    bottom
                    - top
                )

                escala_config = (
                    percentual
                    / 100.0
                )

                max_w = max(
                    1,
                    int(
                        92
                        * escala_config
                    )
                )

                max_h = max(
                    1,
                    int(
                        64
                        * escala_config
                    )
                )

                escala = min(
                    max_w / largura,
                    max_h / altura
                )

                novo_w = max(
                    1,
                    int(
                        largura
                        * escala
                    )
                )

                novo_h = max(
                    1,
                    int(
                        altura
                        * escala
                    )
                )

                imagem = (
                    imagens[0]
                    .crop(crop_box)
                    .resize(
                        (
                            novo_w,
                            novo_h
                        ),
                        Image.Resampling.NEAREST
                    )
                )

                titulo = (
                    f"Prévia — Modo compacto · "
                    f"{percentual}%"
                )

            else:
                return


            # ==================================================
            # MOSTRA A IMAGEM
            # ==================================================

            # A imagem anterior so e apagada depois de sair da tela.
            _descartar_depois(self.comp.root, self._size_preview_photo)

            self._size_preview_photo = (
                ImageTk.PhotoImage(
                    imagem,
                    master=self.win
                )
            )

            self.size_preview_image_label.configure(
                image=self._size_preview_photo,
                text=""
            )

            self.size_preview_title.configure(
                text=titulo
            )

        except Exception as exc:

            self._soltar_imagem_previa()

            self.size_preview_image_label.configure(
                text="Não foi possível carregar a prévia."
            )

            self.size_preview_title.configure(
                text="Prévia"
            )

            print(
                "[MARVIN] Erro na previa de tamanho: "
                f"{exc}"
            )


    def _size_normal_changed(
        self,
        value,
        badge
    ):
        # Segunda camada da trava:
        # impede alteracoes por scroll ou qualquer outro evento
        # enquanto "Editar tamanho" estiver desmarcado.
        if not bool(self.v_edit_size.get()):
            atual = int(
                self.cfg.get(
                    "tamanho_normal",
                    self.v_size_normal.get()
                )
            )

            self.v_size_normal.set(
                atual
            )

            badge.configure(
                text=str(atual)
            )

            return

        value = int(
            round(float(value) / 5) * 5
        )

        badge.configure(
            text=str(value)
        )

        self._update_size_preview(
            "normal",
            value
        )

    def _size_compact_changed(
        self,
        value,
        badge
    ):
        if not bool(self.v_edit_size.get()):
            atual = int(
                self.cfg.get(
                    "tamanho_compacto",
                    self.v_size_compact.get()
                )
            )

            self.v_size_compact.set(
                atual
            )

            badge.configure(
                text=str(atual)
            )

            return

        value = int(
            round(float(value) / 5) * 5
        )

        badge.configure(
            text=str(value)
        )

        self._update_size_preview(
            "compact",
            value
        )

    def _opacity_changed(
        self,
        value,
        badge
    ):
        if not bool(self.v_edit_size.get()):
            atual = float(
                self.cfg.get(
                    "opacidade",
                    self.v_op.get()
                )
            )

            self.v_op.set(
                atual
            )

            badge.configure(
                text=f"{atual:.2f}"
            )

            return

        value = round(
            float(value),
            2
        )

        badge.configure(
            text=f"{value:.2f}"
        )

        self._preview_opacity(
            value
        )

    # ==========================================================
    # INTERFACE
    # ==========================================================

    def _build(self):

        shell = ctk.CTkFrame(
            self.win,
            fg_color=self.colors["card"],
            corner_radius=16,
            border_width=1,
            border_color=self.colors["border"]
        )

        shell.pack(
            fill="both",
            expand=True,
            padx=2,
            pady=2
        )

        shell.grid_columnconfigure(
            0,
            weight=1
        )

        shell.grid_rowconfigure(
            2,
            weight=1
        )

        # ------------------------------------------------------
        # TITLEBAR
        # ------------------------------------------------------

        titlebar = ctk.CTkFrame(
            shell,
            height=48,
            corner_radius=0,
            fg_color="transparent"
        )

        titlebar.grid(
            row=0,
            column=0,
            sticky="ew",
            padx=12,
            pady=(4, 0)
        )

        titlebar.pack_propagate(False)

        mark = title_icon(

            titlebar,

            self.colors,

            padx=(2, 8),

        )

        titulo = ctk.CTkLabel(
            titlebar,
            text="CONFIGURAÇÕES",
            text_color=self.colors["dim"],
            font=ctk.CTkFont(
                family="Segoe UI",
                size=10,
                weight="bold"
            )
        )

        titulo.pack(
            side="left"
        )

        fechar = ctk.CTkButton(
            titlebar,
            text="×",
            width=28,
            height=28,
            corner_radius=7,
            fg_color="transparent",
            hover_color=self.colors["surface"],
            text_color=self.colors["dim"],
            font=ctk.CTkFont(
                family="Segoe UI",
                size=17,
                weight="bold"
            ),
            command=self._fechar_janela
        )

        fechar.pack(
            side="right"
        )

        for widget in (
            titlebar,
            mark,
            titulo
        ):
            widget.bind(
                "<ButtonPress-1>",
                self._drag_start
            )

            widget.bind(
                "<B1-Motion>",
                self._drag_move
            )

        ctk.CTkFrame(
            shell,
            height=1,
            corner_radius=0,
            fg_color=self.colors["border"]
        ).grid(
            row=1,
            column=0,
            sticky="ew"
        )

        # ------------------------------------------------------
        # CONTEUDO
        # ------------------------------------------------------

        body = ctk.CTkScrollableFrame(
            shell,
            fg_color="transparent",
            corner_radius=0,
            scrollbar_button_color=self.colors["border"],
            scrollbar_button_hover_color=self.colors["dim"]
        )

        # Usado para redirecionar a roda do mouse dos sliders
        # para a rolagem vertical das Configuracoes.
        self._settings_scroll = body

        body.grid(
            row=2,
            column=0,
            sticky="nsew",
            padx=(18, 8),
            pady=(14, 4)
        )

        ctk.CTkLabel(
            body,
            text="Configurações",
            text_color=self.colors["text"],
            anchor="w",
            font=ctk.CTkFont(
                family="Segoe UI",
                size=17,
                weight="bold"
            )
        ).pack(
            fill="x"
        )

        ctk.CTkLabel(
            body,
            text="Personalize a aparência e o comportamento do MARVIN.",
            text_color=self.colors["dim"],
            anchor="w",
            font=ctk.CTkFont(
                family="Segoe UI",
                size=10
            )
        ).pack(
            fill="x",
            pady=(2, 2)
        )

        # ======================================================
        # APARENCIA
        # ======================================================

        self._section_title(
            body,
            "Aparência"
        )

        self.v_tema = tk.StringVar(
            value=self.cfg.get(
                "tema",
                "escuro"
            )
        )

        tema_card = ctk.CTkFrame(
            body,
            fg_color=self.colors["surface"],
            corner_radius=10,
            border_width=1,
            border_color=self.colors["border"]
        )

        tema_card.pack(
            fill="x"
        )

        self.theme_selector = ctk.CTkSegmentedButton(
            tema_card,
            values=[
                "Escuro",
                "Claro"
            ],
            height=36,
            fg_color=self.colors["surface"],
            selected_color=self.colors["accent"],
            selected_hover_color=self.colors["accent_hover"],
            unselected_color=self.colors["surface"],
            unselected_hover_color=self.colors["border"],
            text_color=self.colors["text"],
            font=ctk.CTkFont(
                family="Segoe UI",
                size=11,
                weight="bold"
            ),
            command=self._tema_visual_changed
        )

        self.theme_selector.pack(
            fill="x",
            padx=4,
            pady=4
        )

        if self.v_tema.get() == "claro":
            self.theme_selector.set(
                "Claro"
            )
        else:
            self.theme_selector.set(
                "Escuro"
            )

        # Skin: o gato ou outros personagens (troca como num jogo).
        skin_card = ctk.CTkFrame(
            body,
            fg_color=self.colors["surface"],
            corner_radius=10,
            border_width=1,
            border_color=self.colors["border"],
        )
        skin_card.pack(fill="x", pady=(10, 0))
        skin_card.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            skin_card,
            text="Skin",
            text_color=self.colors["text"],
            anchor="w",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
        ).grid(row=0, column=0, sticky="w", padx=14, pady=(10, 0))

        self.skin_nome = ctk.CTkLabel(
            skin_card,
            text=self._nome_da_skin(),
            text_color=self.colors["dim"],
            anchor="w",
            font=ctk.CTkFont(family="Segoe UI", size=10),
        )
        self.skin_nome.grid(row=1, column=0, sticky="w", padx=14, pady=(0, 10))

        ctk.CTkButton(
            skin_card,
            text="Trocar skin",
            width=120,
            height=34,
            corner_radius=8,
            fg_color=self.colors["accent"],
            hover_color=self.colors["accent_hover"],
            text_color="#FFFFFF",
            font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"),
            command=self._trocar_skin,
        ).grid(row=0, column=1, rowspan=2, padx=12, pady=10)

        # ======================================================
        # COMPORTAMENTO
        # ======================================================

        self._section_title(
            body,
            "Comportamento"
        )

        self.v_som = tk.BooleanVar(
            value=self.cfg.get(
                "som",
                True
            )
        )

        self.v_startup = tk.BooleanVar(
            value=self._startup_enabled()
        )

        self.v_resumo = tk.BooleanVar(
            value=self.cfg.get(
                "resumo_ausencia",
                True
            )
        )

        behavior_card = ctk.CTkFrame(
            body,
            fg_color=self.colors["surface"],
            corner_radius=10,
            border_width=1,
            border_color=self.colors["border"]
        )

        behavior_card.pack(
            fill="x"
        )

        self._toggle_row(
            behavior_card,
            "Som ao receber lembrete",
            "Toca um aviso quando uma tarefa chegar.",
            self.v_som
        )

        ctk.CTkFrame(
            behavior_card,
            height=1,
            corner_radius=0,
            fg_color=self.colors["border"]
        ).pack(
            fill="x",
            padx=12
        )

        self._toggle_row(
            behavior_card,
            "Iniciar com o Windows",
            "Abre o MARVIN automaticamente ao entrar.",
            self.v_startup
        )

        ctk.CTkFrame(
            behavior_card,
            height=1,
            corner_radius=0,
            fg_color=self.colors["border"]
        ).pack(
            fill="x",
            padx=12
        )

        self._toggle_row(
            behavior_card,
            "Resumo ao voltar",
            "Mostra o que aconteceu enquanto você estava fora.",
            self.v_resumo
        )

        # ======================================================
        # ATALHOS
        # ======================================================

        self._section_title(
            body,
            "Atalhos"
        )

        self._shortcut_card(body)

        # ======================================================
        # TAMANHO
        # ======================================================

        self._section_title(
            body,
            "Tamanho e exibição"
        )

        self.v_size_normal = tk.IntVar(
            value=self.cfg.get(
                "tamanho_normal",
                100
            )
        )

        self.v_size_compact = tk.IntVar(
            value=self.cfg.get(
                "tamanho_compacto",
                85
            )
        )

        self.v_op = tk.DoubleVar(
            value=self.cfg.get(
                "opacidade",
                1.0
            )
        )


        # ------------------------------------------------------
        # PROTECAO DOS CONTROLES DE TAMANHO
        # ------------------------------------------------------

        self.v_edit_size = tk.BooleanVar(
            value=False
        )

        self.edit_size_check = ctk.CTkCheckBox(
            body,
            text="Editar tamanho",
            variable=self.v_edit_size,
            onvalue=True,
            offvalue=False,
            command=self._toggle_size_edit,
            height=26,
            checkbox_width=18,
            checkbox_height=18,
            corner_radius=5,
            border_width=1,
            fg_color=self.colors["accent"],
            hover_color=self.colors["accent_hover"],
            border_color=self.colors["border"],
            text_color=self.colors["text"],
            font=ctk.CTkFont(
                family="Segoe UI",
                size=11
            )
        )

        self.edit_size_check.pack(
            fill="x",
            pady=(0, 12)
        )

        self.size_normal_slider = self._slider_block(
            body,
            self._titulo_do_tamanho(),
            self.v_size_normal,
            60,
            120,
            12,
            str(self.v_size_normal.get()),
            self._size_normal_changed
        )

        self.size_compact_slider = self._slider_block(
            body,
            "Modo compacto",
            self.v_size_compact,
            60,
            120,
            12,
            str(self.v_size_compact.get()),
            self._size_compact_changed
        )

        # Skin sem modo compacto: o controle da lugar a um aviso.
        self.size_compact_bloco = self.size_compact_slider.master
        self.size_compact_aviso = ctk.CTkLabel(
            body,
            text="Modo compacto: esta skin não tem (só tamanho normal).",
            text_color=self.colors["dim"],
            anchor="w",
            font=ctk.CTkFont(family="Segoe UI", size=10),
        )
        self._atualizar_compacto_da_skin()

        # ------------------------------------------------------
        # PREVIA DE TAMANHO
        # ------------------------------------------------------

        self.size_preview_card = ctk.CTkFrame(
            body,
            fg_color=self.colors["surface"],
            corner_radius=10,
            border_width=1,
            border_color=self.colors["border"]
        )

        self.size_preview_card.pack(
            fill="x",
            pady=(12, 6)
        )

        self.size_preview_title = ctk.CTkLabel(
            self.size_preview_card,
            text="Prévia — ajuste um tamanho",
            text_color=self.colors["dim"],
            anchor="w",
            font=ctk.CTkFont(
                family="Segoe UI",
                size=10,
                weight="bold"
            )
        )

        self.size_preview_title.pack(
            fill="x",
            padx=14,
            pady=(10, 4)
        )

        self.size_preview_area = ctk.CTkFrame(
            self.size_preview_card,
            height=210,
            fg_color=self.colors["card"],
            corner_radius=8,
            border_width=1,
            border_color=self.colors["border"]
        )

        self.size_preview_area.pack(
            fill="x",
            padx=12,
            pady=(4, 12)
        )

        self.size_preview_area.pack_propagate(
            False
        )

        self.size_preview_image_label = ctk.CTkLabel(
            self.size_preview_area,
            text=(
                "Mova um dos controles de tamanho "
                "para visualizar."
            ),
            text_color=self.colors["dim"],
            font=ctk.CTkFont(
                family="Segoe UI",
                size=10
            )
        )

        self.size_preview_image_label.pack(
            expand=True
        )

        self._size_preview_photo = None

        self.opacity_slider = self._slider_block(
            body,
            "Opacidade",
            self.v_op,
            0.3,
            1.0,
            14,
            f"{self.v_op.get():.2f}",
            self._opacity_changed
        )

        # Os tres controles ja existem neste ponto.
        # Aplicamos a trava somente agora.
        self._toggle_size_edit()

        # ======================================================
        # FRASES
        # ======================================================

        self._section_title(
            body,
            "Frases do MARVIN"
        )

        ctk.CTkLabel(
            body,
            text=(
                "Uma frase por linha. "
                "O MARVIN escolhe uma aleatoriamente."
            ),
            text_color=self.colors["dim"],
            anchor="w",
            font=ctk.CTkFont(
                family="Segoe UI",
                size=10
            )
        ).pack(
            fill="x",
            pady=(0, 6)
        )

        self.txt_frases = ctk.CTkTextbox(
            body,
            height=92,
            corner_radius=9,
            fg_color=self.colors["surface"],
            text_color=self.colors["text"],
            border_width=1,
            border_color=self.colors["border"],
            font=ctk.CTkFont(
                family="Segoe UI",
                size=11
            ),
            wrap="word"
        )

        self.txt_frases.pack(
            fill="x"
        )


        ctk.CTkLabel(
            body,
            text="Frequ\u00eancia das falas",
            anchor="w",
            text_color=self.colors["text"],
            font=ctk.CTkFont(
                family="Segoe UI",
                size=10,
                weight="bold",
            ),
        ).pack(
            fill="x",
            pady=(14, 3),
        )


        ctk.CTkLabel(
            body,
            text=(
                "Define com que frequ\u00eancia "
                "o Marvin fala sozinho."
            ),
            anchor="w",
            text_color=self.colors["dim"],
            font=ctk.CTkFont(
                family="Segoe UI",
                size=9,
            ),
        ).pack(
            fill="x",
            pady=(0, 6),
        )


        self.v_idle_frequency = tk.StringVar(
            value=self._idle_frequency_label(
                self.cfg.get(
                    "idle_interval_seconds",
                    300,
                )
            )
        )


        self.idle_frequency_menu = (
            ctk.CTkOptionMenu(
                body,
                values=list(
                    self._idle_frequency_options.keys()
                ),
                variable=self.v_idle_frequency,
                height=34,
                corner_radius=8,
                fg_color=self.colors["surface"],
                button_color=self.colors["accent"],
                button_hover_color=self.colors[
                    "accent_hover"
                ],
                text_color=self.colors["text"],
                dropdown_fg_color=self.colors[
                    "surface"
                ],
                dropdown_text_color=self.colors[
                    "text"
                ],
                dropdown_hover_color=self.colors[
                    "accent_hover"
                ],
            )
        )

        self.idle_frequency_menu.pack(
            fill="x",
            pady=(0, 4),
        )

        frases_atuais = self.cfg.get(
            "frases_idle",
            self._idle_msgs
        )

        if not isinstance(
            frases_atuais,
            list
        ):
            frases_atuais = self._idle_msgs

        self.txt_frases.insert(
            "1.0",
            "\n".join(
                frases_atuais
            )
        )

        ctk.CTkButton(
            body,
            text="Personalizar frases de espera",
            height=36,
            corner_radius=8,
            fg_color=self.colors["surface"],
            hover_color=self.colors["border"],
            border_width=1,
            border_color=self.colors["border"],
            text_color=self.colors["accent"],
            font=ctk.CTkFont(
                family="Segoe UI",
                size=11,
                weight="bold"
            ),
            command=lambda: self._waiting_phrases_factory(
                self.win,
                self.comp
            )
        ).pack(
            fill="x",
            pady=(8, 0)
        )

        # ======================================================
        # DADOS
        # ======================================================

        self._section_title(
            body,
            "Dados"
        )

        ctk.CTkButton(
            body,
            text="Limpar tarefas concluídas há mais de 30 dias",
            height=38,
            corner_radius=8,
            fg_color=self.colors["danger_bg"],
            hover_color=self.colors["border"],
            border_width=1,
            border_color=self.colors["border"],
            text_color=self.colors["danger_fg"],
            font=ctk.CTkFont(
                family="Segoe UI",
                size=11,
                weight="bold"
            ),
            command=self._limpar
        ).pack(
            fill="x"
        )

        db_box = ctk.CTkFrame(
            body,
            fg_color=self.colors["surface"],
            corner_radius=8,
            border_width=1,
            border_color=self.colors["border"]
        )

        db_box.pack(
            fill="x",
            pady=(8, 18)
        )

        ctk.CTkLabel(
            db_box,
            text=f"DB: {self._db_path}",
            text_color=self.colors["dim"],
            anchor="w",
            justify="left",
            wraplength=350,
            font=ctk.CTkFont(
                family="Segoe UI",
                size=9
            )
        ).pack(
            fill="x",
            padx=10,
            pady=8
        )

        # ======================================================
        # FOOTER
        # ======================================================

        footer = ctk.CTkFrame(
            shell,
            fg_color=self.colors["card"],
            corner_radius=0
        )

        footer.grid(
            row=3,
            column=0,
            sticky="ew"
        )

        ctk.CTkFrame(
            footer,
            height=1,
            corner_radius=0,
            fg_color=self.colors["border"]
        ).pack(
            fill="x"
        )

        ctk.CTkButton(
            footer,
            text="Salvar alterações",
            height=42,
            corner_radius=9,
            fg_color=self.colors["accent"],
            hover_color=self.colors["accent_hover"],
            text_color="#FFFFFF",
            font=ctk.CTkFont(
                family="Segoe UI",
                size=12,
                weight="bold"
            ),
            command=self._salvar
        ).pack(
            fill="x",
            padx=18,
            pady=12
        )

    # ==========================================================
    # SCROLL
    # ==========================================================

    def _scroll_settings_from_control(
        self,
        event
    ):
        """
        Faz a roda do mouse sobre os sliders se comportar
        exatamente como a rolagem normal das Configuracoes.
        """

        try:
            canvas = getattr(
                self._settings_scroll,
                "_parent_canvas",
                None
            )

            if canvas is None:
                return "break"

            delta = getattr(
                event,
                "delta",
                0
            )

            if not delta:
                return "break"

            # Mesma formula usada internamente pelo
            # CTkScrollableFrame no Windows.
            unidades = -int(
                delta / 6
            )

            if unidades:
                canvas.yview(
                    "scroll",
                    unidades,
                    "units"
                )

        except Exception:
            pass

        return "break"

    # ==========================================================
    # PREVIEWS
    # ==========================================================

    def _preview_opacity(self, valor):
        try:
            valor = float(valor)
        except (TypeError, ValueError):
            return

        valor = max(
            0.3,
            min(1.0, valor)
        )

        # Mostra o efeito no MARVIN enquanto o controle
        # se move, mas so grava ao clicar em "Salvar".
        try:
            self.comp.root.attributes(
                "-alpha",
                valor
            )
        except Exception as exc:
            print(
                f"[MARVIN] Erro ao alterar opacidade: {exc}"
            )

    # ==========================================================
    # SALVAR
    # ==========================================================

    # ==========================================================
    # ATALHO DA CAPTURA RAPIDA
    # ==========================================================

    def _hotkey(self):
        return getattr(self.comp, "_hotkey", None)

    def _shortcut_card(self, parent):
        card = ctk.CTkFrame(
            parent,
            fg_color=self.colors["surface"],
            corner_radius=10,
            border_width=1,
            border_color=self.colors["border"]
        )
        card.pack(fill="x")

        row = ctk.CTkFrame(card, fg_color="transparent")
        row.pack(fill="x", padx=12, pady=(10, 4))

        textos = ctk.CTkFrame(row, fg_color="transparent")
        textos.pack(side="left", fill="x", expand=True)

        ctk.CTkLabel(
            textos,
            text="Captura rápida",
            text_color=self.colors["text"],
            anchor="w",
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold")
        ).pack(fill="x")

        ctk.CTkLabel(
            textos,
            text="Cria tarefas escrevendo, de qualquer programa.",
            text_color=self.colors["dim"],
            anchor="w",
            font=ctk.CTkFont(family="Segoe UI", size=9)
        ).pack(fill="x", pady=(1, 0))

        hk = self._hotkey()
        atual = hk.atalho if hk else self.cfg.get("atalho_captura", "Ctrl+Alt+M")

        self.btn_atalho = ctk.CTkButton(
            row,
            text=atual,
            width=120,
            height=32,
            corner_radius=8,
            fg_color=self.colors["card"],
            hover_color=self.colors["surface"],
            border_width=1,
            border_color=self.colors["border"],
            text_color=self.colors["text"],
            font=ctk.CTkFont(family="Segoe UI", size=10, weight="bold"),
            command=self._gravar_atalho
        )
        self.btn_atalho.pack(side="right", padx=(12, 0))

        self.lbl_atalho = ctk.CTkLabel(
            card,
            text="",
            anchor="w",
            justify="left",
            wraplength=self.WIDTH - 90,
            font=ctk.CTkFont(family="Segoe UI", size=9)
        )
        self.lbl_atalho.pack(fill="x", padx=12, pady=(0, 10))

        self._gravando = False
        self._status_atalho()

        self.win.bind("<Destroy>", self._ao_fechar_atalho, add="+")

    def _status_atalho(self, texto=None, erro=False):
        hk = self._hotkey()

        if texto is None:
            if hk is None:
                texto, erro = "Atalho global indisponível neste sistema.", True
            elif hk.registrado:
                texto = "Ativo. Clique no botão para trocar a combinação."
            else:
                texto = (
                    f"{hk.atalho} não pôde ser ativado: outro programa já usa. "
                    "Clique no botão para escolher outro."
                )
                erro = True

        self.lbl_atalho.configure(
            text=texto,
            text_color=(
                self.colors["danger_fg"] if erro else self.colors["dim"]
            )
        )

    def _gravar_atalho(self):
        if self._gravando:
            return

        hk = self._hotkey()

        if hk is None:
            return

        self._gravando = True

        # Solta o atalho atual para a combinacao chegar aqui.
        hk.stop()

        self.btn_atalho.configure(
            text="Pressione…",
            border_color=self.colors["accent"],
            text_color=self.colors["accent"]
        )

        self._status_atalho(
            "Pressione a nova combinação (Ctrl e/ou Alt + letra, número, "
            "F1–F12 ou espaço). Se nada acontecer, outro programa usa "
            "essa combinação: tente outra. Esc cancela."
        )

        self.win.unbind("<Escape>")
        self.win.bind("<KeyPress>", self._tecla_atalho)
        self.win.focus_force()

    def _tecla_atalho(self, event):
        if not self._gravando:
            return None

        if event.keysym == "Escape":
            self._fim_gravacao()
            self._status_atalho()
            return "break"

        novo = atalho_de_evento(event.keysym, event.state)

        if novo is None:
            # So modificadores por enquanto.
            return "break"

        if novo == "":
            self._status_atalho(
                "Use Ctrl e/ou Alt junto com uma letra, número, "
                "F1–F12 ou espaço.",
                erro=True
            )
            return "break"

        hk = self._hotkey()
        ok = hk.alterar(novo)

        self._fim_gravacao(reativar=False)

        if ok:
            self.cfg["atalho_captura"] = novo
            save_cfg(self.cfg)

            self._status_atalho(
                f"Pronto! Agora a captura rápida abre com {novo}."
            )

        else:
            self._status_atalho(
                f"{novo} já é usado por outro programa. "
                f"Continuando com {hk.atalho}.",
                erro=True
            )

        return "break"

    def _fim_gravacao(self, reativar=True):
        self._gravando = False

        try:
            self.win.unbind("<KeyPress>")
            self.win.bind("<Escape>", lambda e: self._fechar_janela())
        except Exception:
            pass

        hk = self._hotkey()

        if reativar and hk is not None and not hk.registrado:
            hk.start()

        try:
            self.btn_atalho.configure(
                text=hk.atalho if hk else "",
                border_color=self.colors["border"],
                text_color=self.colors["text"]
            )
        except Exception:
            pass

    def _ao_fechar_atalho(self, event):
        # Fechar a janela no meio da gravacao nao pode
        # deixar o MARVIN sem atalho.
        if event.widget is not self.win or not self._gravando:
            return

        self._gravando = False
        hk = self._hotkey()

        if hk is not None and not hk.registrado:
            hk.start()

    def _ao_fechar_sem_salvar(self, event):
        if event.widget is not self.win or self._salvo:
            return

        try:
            self.comp.root.attributes(
                "-alpha",
                self._opacidade_original,
            )
        except Exception:
            pass

    def _salvar(self):
        self._salvo = True

        tema_anterior = self.cfg.get(
            "tema",
            "escuro"
        )

        self.cfg["tema"] = self.v_tema.get()

        self.cfg["som"] = self.v_som.get()

        self.cfg["resumo_ausencia"] = self.v_resumo.get()

        self.cfg["opacidade"] = round(
            self.v_op.get(),
            2
        )

        self.cfg["tamanho_normal"] = int(
            self.v_size_normal.get()
        )

        self.cfg["tamanho_compacto"] = int(
            self.v_size_compact.get()
        )

        frases = [
            linha.strip()
            for linha in self.txt_frases.get(
                "1.0",
                "end"
            ).splitlines()
            if linha.strip()
        ]

        self.cfg["frases_idle"] = (
            frases
            if frases
            else list(self._idle_msgs)
        )

        self.cfg["idle_interval_seconds"] = (
            self._idle_frequency_options.get(
                self.v_idle_frequency.get(),
                300,
            )
        )

        save_cfg(self.cfg)

        # Aplica a nova frequencia imediatamente.
        try:
            self.comp._schedule_idle()
        except Exception:
            pass


        tema_mudou = (
            tema_anterior
            != self.cfg["tema"]
        )

        # So mexe na pasta Inicializar do Windows se a opcao mudou
        # (o antivirus da empresa derruba quem grava ali).
        startup_ok = True
        try:
            mudou = bool(self.v_startup.get()) != bool(self._startup_enabled())
        except Exception:
            mudou = True

        if mudou:
            startup_ok = self._set_startup_enabled(
                self.v_startup.get()
            )

        if not startup_ok:
            messagebox.showwarning(
                "MARVIN",
                "Nao foi possivel alterar a inicializacao com o Windows."
            )

        # Fecha a janela ANTES de recarregar o MARVIN: assim a
        # previa sai da tela antes das imagens novas entrarem.
        self._fechar_janela()

        self.comp._reload_sprites()

        try:
            self.comp.root.attributes(
                "-alpha",
                self.cfg["opacidade"]
            )
        except Exception:
            pass

        # O tema e aplicado na hora. Antes o MARVIN reiniciava o
        # processo (os.execl), e no Windows o novo processo podia
        # nao subir: o app simplesmente sumia ao salvar.
        if tema_mudou:
            try:
                self.comp._apply_theme(self.cfg["tema"])
            except Exception:
                pass

        self.comp.say(
            "Configurações salvas!",
            "talking",
            2500
        )

    def _atualizar_compacto_da_skin(self):
        tem = skin_tem_compacto(skin_configurada(self.cfg))

        try:
            if tem:
                self.size_compact_aviso.pack_forget()
                if not self.size_compact_bloco.winfo_manager():
                    self.size_compact_bloco.pack(
                        fill="x", pady=(0, 14), after=self.size_normal_slider.master,
                    )
            else:
                self.size_compact_bloco.pack_forget()
                if not self.size_compact_aviso.winfo_manager():
                    self.size_compact_aviso.pack(
                        fill="x", pady=(0, 14), after=self.size_normal_slider.master,
                    )
        except tk.TclError:
            pass

    def _nome_da_skin(self):
        atual = skin_configurada(self.cfg)
        nome = next(
            (n for sid, n in lista_skins() if sid == atual),
            "MARVIN (gato)",
        )
        return f"Em uso: {nome}"

    def _titulo_do_tamanho(self):
        return f"Tamanho do {nome_curto_da_skin(skin_configurada(self.cfg))}"

    def _skin_trocada(self):
        self.skin_nome.configure(text=self._nome_da_skin())

        try:
            self.size_normal_slider.titulo_label.configure(
                text=self._titulo_do_tamanho()
            )
        except (AttributeError, tk.TclError):
            pass
        self._atualizar_compacto_da_skin()

        try:
            self._clear_size_preview()
        except Exception:
            pass

    def _trocar_skin(self):
        from .skins import abrir_trocar_skin

        abrir_trocar_skin(
            self.win,
            self.comp,
            self.cfg,
            ao_trocar=lambda _sid, _nome: self._skin_trocada(),
        )

    def _limpar(self):
        self._db_cleaner(30)

        self.comp.say(
            "Limpeza concluída!",
            "talking",
            2500
        )

        self._fechar_janela()
