"""Janela "Trocar skin": previa com setas, como escolher personagem num jogo."""

import logging
import tkinter as tk
from tkinter import filedialog, messagebox

import customtkinter as ctk
from PIL import Image, ImageTk

from ..config import save_cfg
from ..skins import escala
from ..skins.catalogo import (
    achar_skin,
    escolher_skin,
    lista_skins,
    preparar_skin,
    skin_configurada,
)
from ..theme import get_modern_palette
from .branding import round_window, title_icon


logger = logging.getLogger("marvin.skins")

LADO_PREVIA = 220
PISCAR_A_CADA_MS = 2600
PISCADA_MS = 160


class TrocarSkinWindow:

    WIDTH = 380
    HEIGHT = 470

    def __init__(self, parent, comp, cfg, ao_trocar=None):
        self.comp = comp
        self.cfg = cfg
        self.ao_trocar = ao_trocar

        self.c = get_modern_palette(cfg.get("tema", "escuro"), "settings")

        self.skins = lista_skins()
        atual = skin_configurada(cfg)
        self.indice = next(
            (i for i, (sid, _n) in enumerate(self.skins) if sid == atual), 0,
        )

        self._fotos = []
        self._quadros = []
        self._piscar_job = None

        self.win = ctk.CTkToplevel(parent)
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        round_window(self.win, self.c)

        sw, sh = self.win.winfo_screenwidth(), self.win.winfo_screenheight()
        self.win.geometry(
            f"{self.WIDTH}x{self.HEIGHT}+{(sw - self.WIDTH) // 2}+{(sh - self.HEIGHT) // 2}"
        )

        self._montar()
        self._mostrar()

        for tecla, acao in (
            ("<Left>", lambda e: self.anterior()),
            ("<Right>", lambda e: self.proxima()),
            ("<Return>", lambda e: self.usar()),
            ("<Escape>", lambda e: self.fechar()),
        ):
            self.win.bind(tecla, acao)

        self.win.after(60, self._focar)

    # ---------------------------------------------------------

    def _focar(self):
        try:
            self.win.lift()
            self.win.focus_force()
        except tk.TclError:
            pass

    def _fonte(self, tamanho, peso="normal"):
        return ctk.CTkFont(family="Segoe UI", size=tamanho, weight=peso)

    def _montar(self):
        c = self.c

        shell = ctk.CTkFrame(
            self.win, fg_color=c["bg"], corner_radius=14,
            border_width=1, border_color=c["border"],
        )
        shell.pack(fill="both", expand=True)

        topo = ctk.CTkFrame(shell, fg_color="transparent", height=44)
        topo.pack(fill="x", padx=6, pady=(6, 0))
        topo.pack_propagate(False)

        title_icon(topo, c, padx=(10, 0))
        ctk.CTkLabel(
            topo, text="TROCAR SKIN", text_color=c["dim"],
            font=self._fonte(10, "bold"),
        ).pack(side="left", padx=(8, 0))

        ctk.CTkButton(
            topo, text="×", width=28, height=28, corner_radius=7,
            fg_color="transparent", hover_color=c["border"],
            text_color=c["dim"], font=self._fonte(17, "bold"),
            command=self.fechar,
        ).pack(side="right", padx=6)

        corpo = ctk.CTkFrame(shell, fg_color="transparent")
        corpo.pack(fill="both", expand=True, padx=18, pady=(4, 16))

        # ---- vitrine: seta | previa | seta
        vitrine = ctk.CTkFrame(corpo, fg_color="transparent")
        vitrine.pack(fill="x")
        vitrine.grid_columnconfigure(1, weight=1)

        self.btn_esq = self._seta(vitrine, "‹", self.anterior)
        self.btn_esq.grid(row=0, column=0, padx=(0, 6))

        palco = ctk.CTkFrame(
            vitrine, fg_color=c["surface"], corner_radius=12,
            border_width=1, border_color=c["border"],
            width=LADO_PREVIA + 20, height=LADO_PREVIA + 20,
        )
        palco.grid(row=0, column=1)
        palco.pack_propagate(False)

        self.previa = tk.Label(palco, bg=c["surface"], bd=0)
        self.previa.place(relx=0.5, rely=0.5, anchor="center")

        self.btn_dir = self._seta(vitrine, "›", self.proxima)
        self.btn_dir.grid(row=0, column=2, padx=(6, 0))

        # ---- nome, posicao e "em uso"
        self.nome = ctk.CTkLabel(
            corpo, text="", text_color=c["text"], font=self._fonte(17, "bold"),
        )
        self.nome.pack(pady=(14, 0))

        self.posicao = ctk.CTkLabel(
            corpo, text="", text_color=c["dim"], font=self._fonte(10),
        )
        self.posicao.pack()

        self.em_uso = ctk.CTkLabel(
            corpo, text="", text_color=c["accent"], font=self._fonte(10, "bold"),
        )
        self.em_uso.pack(pady=(2, 0))

        # ---- acoes
        rodape = ctk.CTkFrame(corpo, fg_color="transparent")
        rodape.pack(side="bottom", fill="x")
        rodape.grid_columnconfigure((0, 1), weight=1, uniform="r")

        ctk.CTkButton(
            rodape, text="Adicionar skin…", height=36, corner_radius=9,
            fg_color="transparent", border_width=1, border_color=c["border"],
            hover_color=c["border"], text_color=c["text"],
            font=self._fonte(11, "bold"), command=self.adicionar,
        ).grid(row=0, column=0, sticky="ew", padx=(0, 4))

        self.btn_usar = ctk.CTkButton(
            rodape, text="Usar esta skin", height=36, corner_radius=9,
            fg_color=c["accent"], hover_color=c["accent_hover"],
            text_color="#FFFFFF", font=self._fonte(11, "bold"),
            command=self.usar,
        )
        self.btn_usar.grid(row=0, column=1, sticky="ew", padx=(4, 0))

        ctk.CTkLabel(
            corpo, text="← → para trocar · Enter para usar",
            text_color=c["dim"], font=self._fonte(9),
        ).pack(side="bottom", pady=(0, 10))

    def _seta(self, pai, texto, comando):
        return ctk.CTkButton(
            pai, text=texto, width=40, height=64, corner_radius=10,
            fg_color=self.c["surface"], hover_color=self.c["border"],
            border_width=1, border_color=self.c["border"],
            text_color=self.c["text"], font=self._fonte(26, "bold"),
            command=comando,
        )

    # ---------------------------------------------------------
    # Previa
    # ---------------------------------------------------------

    def _mostrar(self):
        skin_id, nome = self.skins[self.indice]

        self.nome.configure(text=nome)
        self.posicao.configure(text=f"{self.indice + 1} de {len(self.skins)}")

        em_uso = skin_id == skin_configurada(self.cfg)
        self.em_uso.configure(text="✓ EM USO" if em_uso else "")
        self.btn_usar.configure(
            text="Em uso" if em_uso else "Usar esta skin",
            state="disabled" if em_uso else "normal",
        )

        so_uma = len(self.skins) < 2
        for seta in (self.btn_esq, self.btn_dir):
            seta.configure(state="disabled" if so_uma else "normal")

        try:
            skin = achar_skin(skin_id)
            imagens = escala.quadros_de_previa(skin)
            pixel_art = skin.pixel_art
        except Exception:
            imagens, pixel_art = [], False

        self._quadros = [self._para_previa(img, pixel_art) for img in imagens]
        self._fotos = list(self._quadros)

        if self._quadros:
            self.previa.configure(image=self._quadros[0], text="")
        else:
            self.previa.configure(
                image="", text="(sem prévia)", fg=self.c["dim"],
            )

        self._agendar_piscada()

    def _para_previa(self, imagem, pixel_art):
        bbox = imagem.getchannel("A").getbbox()
        if bbox:
            imagem = imagem.crop(bbox)

        escala = min(LADO_PREVIA / imagem.width, LADO_PREVIA / imagem.height)
        if pixel_art and escala >= 1:
            escala = int(escala)  # pixel art nitido: multiplo inteiro

        tamanho = (
            max(1, int(imagem.width * escala)),
            max(1, int(imagem.height * escala)),
        )
        filtro = Image.Resampling.NEAREST if pixel_art else Image.Resampling.LANCZOS
        return ImageTk.PhotoImage(imagem.resize(tamanho, filtro), master=self.win)

    def _agendar_piscada(self):
        if self._piscar_job is not None:
            self.win.after_cancel(self._piscar_job)
            self._piscar_job = None

        if len(self._quadros) >= 2:
            self._piscar_job = self.win.after(PISCAR_A_CADA_MS, self._piscar)

    def _piscar(self):
        self._piscar_job = None
        try:
            self.previa.configure(image=self._quadros[1])
            self.win.after(
                PISCADA_MS, lambda: self.previa.configure(image=self._quadros[0]),
            )
        except (tk.TclError, IndexError):
            return
        self._agendar_piscada()

    # ---------------------------------------------------------
    # Acoes
    # ---------------------------------------------------------

    def anterior(self):
        self.indice = (self.indice - 1) % len(self.skins)
        self._mostrar()

    def proxima(self):
        self.indice = (self.indice + 1) % len(self.skins)
        self._mostrar()

    def usar(self):
        skin_id, nome = self.skins[self.indice]

        if skin_id == skin_configurada(self.cfg):
            # Ja e a skin em uso: so fecha a janela.
            self.fechar()
            return

        escolher_skin(self.cfg, skin_id)
        save_cfg(self.cfg)

        # Fecha a selecao antes de aplicar: a previa sai da tela
        # antes do MARVIN recarregar com a skin nova.
        self.fechar()

        try:
            self.comp._reload_sprites()
        except Exception:
            logger.exception("Erro ao aplicar a skin.")

        if callable(self.ao_trocar):
            try:
                self.ao_trocar(skin_id, nome)
            except Exception:
                logger.exception("Erro ao atualizar as Configuracoes.")

        try:
            self.comp.say(f"Skin trocada: {nome}!", "talking", 2500)
        except Exception:
            pass

    def adicionar(self):
        caminho = filedialog.askopenfilename(
            parent=self.win,
            title="Escolher imagem da skin",
            filetypes=[
                ("Imagens", "*.png *.jpg *.jpeg *.bmp *.gif *.webp"),
                ("Todos os arquivos", "*.*"),
            ],
        )

        if not caminho:
            return

        try:
            novo = preparar_skin(caminho)
        except Exception:
            messagebox.showerror(
                "MARVIN",
                "Não consegui usar essa imagem. Tente um PNG ou JPG.",
                parent=self.win,
            )
            return

        self.skins = lista_skins()
        self.indice = next(
            (i for i, (sid, _n) in enumerate(self.skins) if sid == novo),
            self.indice,
        )
        self._mostrar()

    def fechar(self):
        if self._piscar_job is not None:
            try:
                self.win.after_cancel(self._piscar_job)
            except tk.TclError:
                pass

        try:
            self.previa.configure(image="")
            self.win.destroy()
        except tk.TclError:
            pass

        self._fotos = []
        self._quadros = []


def abrir_trocar_skin(parent, comp, cfg, ao_trocar=None):
    return TrocarSkinWindow(parent, comp, cfg, ao_trocar)
