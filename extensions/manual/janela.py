"""Janela do manual: busca a esquerda, manual da tarefa a direita."""

import logging
import os
import sys
import tkinter as tk
import tkinter.font as tkfont
from tkinter import messagebox

import customtkinter as ctk
from PIL import Image, ImageTk

from marvin.config import load_cfg
from marvin.theme import get_modern_palette

from .busca import buscar, termos_da_consulta, trechos_para_grifar
from .formatacao import partes_negrito, sem_marcas
from .rolagem import Roda
from .indice import PASTA_IMAGENS, carregar_manuais, registros_de_busca


logger = logging.getLogger("marvin.extensions.manual")

_janela_aberta = None

# Prints ja redimensionados: reabrir uma tarefa nao decodifica
# e reduz a imagem de novo. Chave: (arquivo, data, largura).
_cache_prints = {}
MAX_CACHE_PRINTS = 160

# Os prints sao recortados em alta resolucao (2,5x o PDF).
# Na tela ficam ~1,4x o tamanho do PDF: nitidos e sem
# ocupar mais espaco que o necessario.
ESCALA_PRINT = 0.56

# Marca-texto das palavras pesquisadas.
GRIFO_FUNDO = "#F2C94C"
GRIFO_TEXTO = "#1A1915"


def _cores():
    tema = load_cfg().get("tema", "escuro")

    try:
        return get_modern_palette(tema, "task_form")
    except Exception:
        return {
            "bg": "#1A1915", "card": "#232220", "surface": "#2C2B28",
            "text": "#EFEDE8", "dim": "#9C9990", "border": "#34332F",
            "hover": "#2C2B28", "accent": "#D97757", "on_accent": "#FFFFFF",
            "input": "#2C2B28", "medium_bg": "#49351F", "medium_fg": "#E8B86D",
        }


def _fonte(tamanho, peso="normal", inclinada=False):
    return ctk.CTkFont(
        family="Segoe UI", size=tamanho, weight=peso,
        slant="italic" if inclinada else "roman",
    )


class JanelaManual:

    LARGURA = 1120
    ALTURA = 760
    LARGURA_LISTA = 330

    def __init__(self, comp, dados, pasta, visivel=True):
        self.comp = comp
        self.pasta = pasta
        self.c = _cores()

        self._manual = None
        self._cartoes = {}
        self._visiveis = []
        self._selecionado = None
        self._fotos = []
        self._conteudo = []
        self._busca_job = None
        self._resize_job = None
        self._largura_desenhada = 0
        self._editor = None
        self._aberta = False
        self.fonte = _fonte
        self._textos = []
        self._fontes_tk = {}

        self.win = ctk.CTkToplevel(comp.root)

        if not visivel:
            # Pre-carregamento: monta tudo sem aparecer na tela.
            self.win.withdraw()

        self.win.title("Manual - MARVIN")
        self.win.configure(fg_color=self.c["bg"])
        self.win.minsize(780, 480)

        self._centralizar()
        self._montar()
        self._definir_dados(dados)

        self.win.bind("<Escape>", lambda e: self.fechar())
        self.win.protocol("WM_DELETE_WINDOW", self.fechar)

        if visivel:
            self.mostrar_janela()

    def _definir_dados(self, dados):
        """Troca os manuais e remonta os cartoes da lista (uma vez)."""
        self.dados = dados
        self.registros = registros_de_busca(dados)

        self._construir_cartoes()

        atual = self._manual["id"] if self._manual else None
        self._manual = None
        self._buscar()

        if atual:
            self.mostrar_id(atual)

    # ---------------------------------------------------------
    # Janela
    # ---------------------------------------------------------

    def _centralizar(self):
        sw = self.win.winfo_screenwidth()
        sh = self.win.winfo_screenheight()
        w = min(self.LARGURA, sw - 80)
        h = min(self.ALTURA, sh - 120)
        self._largura_janela = w
        x = max(0, (sw - w) // 2)
        y = max(0, (sh - h) // 2 - 20)
        self.win.geometry(f"{w}x{h}+{x}+{y}")

    def _trazer_para_frente(self):
        try:
            self.win.deiconify()
            self.win.lift()
            self.win.attributes("-topmost", True)
            self.win.after(300, lambda: self.win.attributes("-topmost", False))
            self.entrada.focus_set()
        except tk.TclError:
            pass

    def mostrar_janela(self):
        if not self._aberta:
            self._aberta = True
            # MARVIN fica "lendo" enquanto o manual esta aberto.
            self._marvin_lendo(True)

        self.win.after(10, self._trazer_para_frente)

    def esta_aberta(self):
        try:
            return self._aberta and bool(self.win.winfo_exists())
        except tk.TclError:
            return False

    def fechar(self):
        """
        Esconde a janela (nao destroi): abrir de novo e imediato.
        """
        if self._editor is not None and self._editor.existe():
            if self._editor.alterado() and not messagebox.askyesno(
                "Descartar alterações",
                "A tarefa em edição tem alterações não salvas. Fechar mesmo assim?",
                parent=self._editor.win,
            ):
                return
            self._editor._fechar()

        try:
            self.win.withdraw()
        except tk.TclError:
            pass

        if self._aberta:
            self._aberta = False
            self._marvin_lendo(False)

    def destruir(self):
        global _janela_aberta

        self._limpar_conteudo()

        try:
            self.win.destroy()
        except tk.TclError:
            pass

        if _janela_aberta is self:
            _janela_aberta = None

        if self._aberta:
            self._aberta = False
            self._marvin_lendo(False)

    def _marvin_lendo(self, ativo):
        definir = getattr(self.comp, "set_reading", None)

        if not callable(definir):
            return

        try:
            definir(ativo)
        except Exception:
            logger.exception("Erro ao mudar a animacao do MARVIN.")

    # ---------------------------------------------------------
    # Layout
    # ---------------------------------------------------------

    def _montar(self):
        c = self.c

        self.win.grid_columnconfigure(1, weight=1)
        self.win.grid_rowconfigure(0, weight=1)

        # ---- busca
        esquerda = ctk.CTkFrame(
            self.win, width=self.LARGURA_LISTA,
            fg_color=c["card"], corner_radius=12,
        )
        esquerda.grid(row=0, column=0, sticky="nsew", padx=(14, 7), pady=14)
        esquerda.grid_propagate(False)
        esquerda.grid_columnconfigure(0, weight=1)
        esquerda.grid_rowconfigure(3, weight=1)

        ctk.CTkLabel(
            esquerda, text="Pergunte ao manual",
            text_color=c["text"], font=_fonte(15, "bold"), anchor="w",
        ).grid(row=0, column=0, sticky="ew", padx=16, pady=(16, 2))

        ctk.CTkLabel(
            esquerda,
            text="Digite a dúvida com suas palavras. Enter abre o primeiro resultado.",
            text_color=c["dim"], font=_fonte(10), anchor="w",
            justify="left", wraplength=self.LARGURA_LISTA - 36,
        ).grid(row=1, column=0, sticky="ew", padx=16)

        self.entrada = ctk.CTkEntry(
            esquerda,
            placeholder_text="Ex.: como fazer as baixas do dia",
            height=38, corner_radius=9,
            fg_color=c.get("input", c["surface"]),
            border_color=c["border"], text_color=c["text"],
            font=_fonte(12),
        )
        self.entrada.grid(row=2, column=0, sticky="new", padx=16, pady=(12, 8))
        self.entrada.bind("<KeyRelease>", self._agendar_busca)
        self.entrada.bind("<Return>", lambda e: self._abrir_primeiro())

        self.lista = ctk.CTkScrollableFrame(
            esquerda, fg_color="transparent", corner_radius=0,
        )
        self.lista.grid(row=3, column=0, sticky="nsew", padx=6, pady=(0, 6))

        self.contador = ctk.CTkLabel(
            esquerda, text="", text_color=c["dim"],
            font=_fonte(9), anchor="w",
        )
        self.contador.grid(row=4, column=0, sticky="ew", padx=16, pady=(0, 10))

        # ---- manual
        direita = ctk.CTkFrame(self.win, fg_color=c["card"], corner_radius=12)
        direita.grid(row=0, column=1, sticky="nsew", padx=(7, 14), pady=14)
        direita.grid_columnconfigure(0, weight=1)
        direita.grid_rowconfigure(1, weight=1)

        topo = ctk.CTkFrame(direita, fg_color="transparent")
        topo.grid(row=0, column=0, sticky="ew", padx=20, pady=(16, 8))
        topo.grid_columnconfigure(0, weight=1)

        self.titulo = ctk.CTkLabel(
            topo, text="", text_color=c["text"],
            font=_fonte(18, "bold"), anchor="w", justify="left",
        )
        self.titulo.grid(row=0, column=0, sticky="ew")

        self.meta = ctk.CTkLabel(
            topo, text="", text_color=c["accent"],
            font=_fonte(10, "bold"), anchor="w",
        )
        self.meta.grid(row=1, column=0, sticky="ew")

        self.botao_editar = ctk.CTkButton(
            topo, text="✎  Editar", width=92, height=32,
            corner_radius=8, fg_color="transparent",
            border_width=1, border_color=c["border"],
            hover_color=c["hover"], text_color=c["text"],
            font=_fonte(10, "bold"), command=self.editar,
        )
        self.botao_editar.grid(row=0, column=1, rowspan=2, sticky="e", padx=(8, 6))

        ctk.CTkButton(
            topo, text="PDF original", width=104, height=32,
            corner_radius=8, fg_color="transparent",
            border_width=1, border_color=c["border"],
            hover_color=c["hover"], text_color=c["dim"],
            font=_fonte(10, "bold"), command=self._abrir_pdf,
        ).grid(row=0, column=2, rowspan=2, sticky="e")

        self.corpo = ctk.CTkScrollableFrame(
            direita, fg_color="transparent", corner_radius=0,
        )
        self.corpo.grid(row=1, column=0, sticky="nsew", padx=8, pady=(0, 10))
        self.corpo.grid_columnconfigure(0, weight=1)

        # Observa a moldura externa: o <Configure> do frame interno
        # e o que o CTkScrollableFrame usa para atualizar a rolagem.
        self.corpo._parent_frame.bind(
            "<Configure>", self._ao_redimensionar, add="+",
        )

        self._roda = Roda(self.win, [self.corpo, self.lista], self._escala())

        self._vazio = ctk.CTkLabel(
            self.lista,
            text="Nada encontrado.\nTente outras palavras, como o nome "
                 "do cliente ou da tarefa.",
            text_color=c["dim"], font=_fonte(11), justify="left",
            wraplength=self.LARGURA_LISTA - 50,
        )

    # ---------------------------------------------------------
    # Busca
    # ---------------------------------------------------------

    def definir_consulta(self, consulta):
        self.entrada.delete(0, "end")

        if consulta:
            self.entrada.insert(0, consulta)

        self._buscar()

        if consulta:
            self._abrir_primeiro()

    def _agendar_busca(self, event=None):
        if event is not None and event.keysym in ("Return", "Escape"):
            return

        if self._busca_job is not None:
            self.win.after_cancel(self._busca_job)

        self._busca_job = self.win.after(180, self._buscar)

    def _resultados(self):
        return buscar(self.registros, self.entrada.get().strip(), limite=40)

    def _buscar(self):
        self._busca_job = None

        resultados = self._resultados()
        self._desenhar_lista(resultados)
        self._aplicar_grifo()

        if self.entrada.get().strip():
            n = len(resultados)
            self.contador.configure(
                text=f"{n} resultado" + ("" if n == 1 else "s")
            )
        else:
            self.contador.configure(
                text=f"{len(self.registros)} tarefas · {self.dados.get('fonte', '')}"
            )

        if self._manual is None and resultados:
            self.mostrar(resultados[0][0]["manual"])

    def _abrir_primeiro(self):
        if self._busca_job is not None:
            self.win.after_cancel(self._busca_job)
            self._buscar()

        resultados = self._resultados()

        if resultados:
            self.mostrar(resultados[0][0]["manual"])

    def _construir_cartoes(self):
        """Um cartao por tarefa, criado uma vez e so reorganizado na busca."""
        for cartao, _trecho, _m in self._cartoes.values():
            cartao.destroy()

        self._cartoes = {}
        self._visiveis = []
        self._selecionado = None

        for registro in self.registros:
            self._cartoes[registro["id"]] = self._cartao(registro["manual"])

    def _desenhar_lista(self, resultados):
        for cartao in self._visiveis:
            cartao.pack_forget()
        self._visiveis = []
        self._vazio.pack_forget()

        if not resultados:
            self._vazio.pack(anchor="w", padx=10, pady=12)
            return

        for registro, _pontos, trecho in resultados:
            item = self._cartoes.get(registro["id"])

            if item is None:
                continue

            cartao, rotulo, manual = item
            texto = trecho or sem_marcas(manual.get("resumo", ""))

            if rotulo.cget("text") != texto:
                rotulo.configure(text=texto)

            cartao.pack(fill="x", padx=4, pady=3)
            self._visiveis.append(cartao)

        try:
            self.lista._parent_canvas.yview_moveto(0)
        except Exception:
            pass

    def _cartao(self, manual):
        c = self.c

        cartao = ctk.CTkFrame(
            self.lista, corner_radius=9, fg_color="transparent",
            border_width=1, border_color=c["border"],
        )

        widgets = [
            ctk.CTkLabel(
                cartao, text=manual["titulo"], text_color=c["text"],
                font=_fonte(12, "bold"), anchor="w", justify="left",
                wraplength=self.LARGURA_LISTA - 60,
            ),
            ctk.CTkLabel(
                cartao, text=manual.get("grupo") or "", text_color=c["accent"],
                font=_fonte(9, "bold"), anchor="w",
            ),
        ]

        trecho = ctk.CTkLabel(
            cartao, text=sem_marcas(manual.get("resumo", "")), text_color=c["dim"],
            font=_fonte(10), anchor="w", justify="left",
            wraplength=self.LARGURA_LISTA - 60,
        )
        widgets.append(trecho)

        for i, w in enumerate(widgets):
            w.pack(fill="x", padx=12,
                   pady=(8 if i == 0 else 0, 8 if i == len(widgets) - 1 else 0))

        for w in [cartao] + widgets:
            w.bind("<Button-1>", lambda e, m=manual: self.mostrar(m))
            w.configure(cursor="hand2")

        return cartao, trecho, manual

    def _marcar_selecionado(self, manual_id):
        c = self.c

        anterior = self._cartoes.get(self._selecionado)
        if anterior is not None:
            anterior[0].configure(fg_color="transparent", border_color=c["border"])

        atual = self._cartoes.get(manual_id)
        if atual is not None:
            atual[0].configure(fg_color=c["hover"], border_color=c["accent"])

        self._selecionado = manual_id

    # ---------------------------------------------------------
    # Manual da tarefa
    # ---------------------------------------------------------

    def mostrar(self, manual, rolar_ate_grifo=True):
        self._manual = manual

        self.titulo.configure(text=sem_marcas(manual["titulo"]))

        meta = manual.get("grupo") or ""
        if manual.get("pagina"):
            meta = f"{meta} · pág. {manual['pagina']} do PDF" if meta else f"pág. {manual['pagina']} do PDF"
        self.meta.configure(text=meta)

        self._desenhar_manual()
        self._marcar_selecionado(manual["id"])

        if self._aplicar_grifo() and rolar_ate_grifo:
            # Leva direto ao primeiro trecho grifado.
            self.win.after(120, self._rolar_ate_grifo)

    def _limpar_conteudo(self):
        # Destroi os widgets ANTES de soltar as imagens
        # (evita TclError: image "pyimageNNN" doesn't exist).
        for w in self._conteudo:
            try:
                w.destroy()
            except tk.TclError:
                pass

        self._conteudo = []
        self._fotos = []
        self._textos = []

    def _escala(self):
        # Com zoom do Windows (125%, 150%...) o winfo_width vem em
        # pixels reais, mas wraplength do CTk e em unidades logicas.
        try:
            return max(0.5, float(ctk.ScalingTracker.get_widget_scaling(self.win)))
        except Exception:
            return 1.0

    def _largura_util(self):
        largura = self.corpo.winfo_width()

        if largura > 1:
            largura = largura / self._escala()
        else:
            # Ainda nao desenhada (ou escondida): estima pela geometria.
            largura = self._largura_janela - self.LARGURA_LISTA - 60

        return max(380, int(largura) - 40)

    def _ao_redimensionar(self, event=None):
        if self._manual is None:
            return

        if abs(self._largura_util() - self._largura_desenhada) < 60:
            return

        if self._resize_job is not None:
            self.win.after_cancel(self._resize_job)

        self._resize_job = self.win.after(300, self._redesenhar)

    def _redesenhar(self):
        self._resize_job = None

        if self._manual is not None:
            topo = self.corpo._parent_canvas.yview()[0]
            self._desenhar_manual()
            self.corpo._parent_canvas.yview_moveto(topo)

    def _add(self, widget, **pack):
        widget.pack(**pack)
        self._conteudo.append(widget)
        return widget

    def _desenhar_manual(self):
        c = self.c
        m = self._manual

        self._limpar_conteudo()

        largura = self._largura_util()
        self._largura_desenhada = largura
        quebra = largura - 70

        # Titulo longo quebra linha em vez de passar por baixo do botao.
        self.titulo.configure(wraplength=max(200, largura - 230))

        if m.get("resumo"):
            self._add(
                self._texto(self.corpo, m["resumo"], cor=c["dim"]),
                fill="x", padx=12, pady=(2, 6),
            )

        if m.get("quando"):
            self._add(
                ctk.CTkLabel(
                    self.corpo, text=f"  Quando: {sem_marcas(m['quando'])}  ",
                    fg_color=c.get("medium_bg", c["surface"]),
                    text_color=c.get("medium_fg", c["text"]),
                    corner_radius=6, font=_fonte(11, "bold"),
                ),
                anchor="w", padx=12, pady=(0, 8),
            )

        numero = 0

        for etapa in m.get("etapas") or []:
            if etapa.get("titulo"):
                self._add(
                    self._texto(self.corpo, etapa["titulo"], tamanho=14, peso="bold"),
                    fill="x", padx=12, pady=(16, 4),
                )

            for passo in etapa.get("passos") or []:
                numero += 1
                self._passo(numero, passo, quebra)

        observacoes = m.get("observacoes") or []

        if observacoes:
            self._add(
                ctk.CTkLabel(
                    self.corpo, text="Observações", text_color=c["text"],
                    font=_fonte(14, "bold"), anchor="w",
                ),
                fill="x", padx=12, pady=(16, 4),
            )

            for obs in observacoes:
                self._add(
                    self._texto(self.corpo, f"•  {obs}"),
                    fill="x", padx=16, pady=2,
                )

        self._add(ctk.CTkFrame(self.corpo, height=12, fg_color="transparent"), fill="x")

        try:
            self.corpo._parent_canvas.yview_moveto(0)
        except Exception:
            pass

    def _passo(self, numero, passo, quebra):
        c = self.c

        linha = self._add(
            ctk.CTkFrame(self.corpo, fg_color="transparent"),
            fill="x", padx=8, pady=(6, 2),
        )
        linha.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            linha, text=str(numero), width=26, height=26,
            corner_radius=13, fg_color=c["accent"],
            text_color=c.get("on_accent", "#FFFFFF"),
            font=_fonte(11, "bold"),
        ).grid(row=0, column=0, sticky="nw", padx=(4, 10), pady=(1, 0))

        self._texto(linha, passo.get("texto", "")).grid(
            row=0, column=1, sticky="ew", pady=(3, 0),
        )

        linha_atual = 1

        if passo.get("nota"):
            self._texto(
                linha, passo["nota"], tamanho=11, cor=c["dim"],
                fundo=c["surface"], inclinada=True, margem=8,
            ).grid(row=linha_atual, column=1, sticky="ew", pady=(4, 0))
            linha_atual += 1

        if str(passo.get("query") or "").strip():
            self._bloco_query(linha, linha_atual, passo["query"])
            linha_atual += 1

        for nome in passo.get("imagens") or []:
            foto = self._foto(nome, quebra)

            if foto is None:
                continue

            moldura = tk.Frame(linha, bg=c["border"], bd=0)
            tk.Label(moldura, image=foto, bd=0).pack(padx=1, pady=1)
            moldura.grid(row=linha_atual, column=1, sticky="w", pady=(8, 4))
            linha_atual += 1

    # ---------------------------------------------------------
    # Texto com marca-texto (tk.Text: da para grifar uma palavra)
    # ---------------------------------------------------------

    def _fonte_tk(self, tamanho, peso="normal", inclinada=False):
        chave = (tamanho, peso, inclinada)

        if chave not in self._fontes_tk:
            self._fontes_tk[chave] = tkfont.Font(
                family="Segoe UI",
                size=-max(1, round(tamanho * self._escala())),
                weight=peso,
                slant="italic" if inclinada else "roman",
            )

        return self._fontes_tk[chave]

    def _texto(self, pai, texto, tamanho=12, peso="normal", cor=None,
               fundo=None, inclinada=False, margem=0):
        c = self.c

        t = tk.Text(
            pai, wrap="word", width=1, height=1,
            bd=0, relief="flat", highlightthickness=0,
            padx=margem, pady=4 if margem else 0,
            bg=fundo or c["card"], fg=cor or c["text"],
            font=self._fonte_tk(tamanho, peso, inclinada),
            cursor="arrow", takefocus=0, insertwidth=0,
            selectbackground=c["hover"], exportselection=True,
        )
        # Negrito (**assim**): as marcas somem, o trecho fica em negrito.
        t.tag_configure("negrito", font=self._fonte_tk(tamanho, "bold", inclinada))

        for trecho, negrito in partes_negrito(texto):
            t.insert("end", trecho, ("negrito",) if negrito else ())

        # Criado depois do negrito: o grifo fica por cima.
        t.tag_configure("grifo", background=GRIFO_FUNDO, foreground=GRIFO_TEXTO)
        t.configure(state="disabled")

        # A altura acompanha as linhas quebradas pela largura.
        t.bind("<Configure>", lambda e, w=t: self._ajustar_texto(w), add="+")
        self._roda.ligar(t)
        self._textos.append(t)
        return t

    def _ajustar_texto(self, t):
        try:
            linhas = t.count("1.0", "end", "displaylines")
            linhas = linhas[0] if isinstance(linhas, tuple) else linhas
            linhas = max(1, int(linhas or 1))

            if int(t.cget("height")) != linhas:
                t.configure(height=linhas)
        except (tk.TclError, TypeError, ValueError):
            pass

    def _aplicar_grifo(self):
        """Grifa as palavras da busca no manual aberto. Retorna o 1o widget grifado."""
        termos = termos_da_consulta(self.entrada.get())
        primeiro = None

        for t in self._textos:
            try:
                t.tag_remove("grifo", "1.0", "end")

                if not termos:
                    continue

                for inicio, fim in trechos_para_grifar(t.get("1.0", "end-1c"), termos):
                    t.tag_add("grifo", f"1.0+{inicio}c", f"1.0+{fim}c")

                    if primeiro is None:
                        primeiro = t
            except tk.TclError:
                continue

        self._primeiro_grifo = primeiro
        return primeiro

    def _rolar_ate_grifo(self):
        alvo = getattr(self, "_primeiro_grifo", None)

        if alvo is None:
            return

        try:
            self.win.update_idletasks()
            y = alvo.winfo_rooty() - self.corpo.winfo_rooty()
            altura = max(1, self.corpo.winfo_height())
            self.corpo._parent_canvas.yview_moveto(max(0.0, (y - 90) / altura))
        except (tk.TclError, AttributeError):
            pass

    def _bloco_query(self, pai, linha, query):
        """Query do passo, com botao para copiar."""
        c = self.c
        query = str(query).strip("\n")

        bloco = ctk.CTkFrame(
            pai, fg_color=c["surface"], corner_radius=8,
            border_width=1, border_color=c["border"],
        )
        bloco.grid(row=linha, column=1, sticky="ew", pady=(8, 4))
        bloco.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            bloco, text="QUERY", text_color=c["dim"],
            font=_fonte(9, "bold"), anchor="w",
        ).grid(row=0, column=0, sticky="w", padx=12, pady=(8, 0))

        botao = ctk.CTkButton(
            bloco, text="Copiar query", width=110, height=28,
            corner_radius=7, fg_color=c["accent"], hover_color=c["accent"],
            text_color=c.get("on_accent", "#FFFFFF"),
            font=_fonte(10, "bold"),
        )
        botao.configure(command=lambda: self._copiar(query, botao))
        botao.grid(row=0, column=1, sticky="e", padx=8, pady=(8, 0))

        linhas = query.count("\n") + 1
        texto = ctk.CTkTextbox(
            bloco, wrap="none", corner_radius=6,
            height=min(linhas, 12) * 18 + 16,
            fg_color=c["bg"], text_color=c["text"],
            font=ctk.CTkFont(family="Consolas", size=11),
            activate_scrollbars=linhas > 12,
        )
        texto.insert("1.0", query)
        texto.configure(state="disabled")
        self._roda.ligar(texto)
        texto.grid(row=1, column=0, columnspan=2, sticky="ew", padx=8, pady=8)

    def _copiar(self, texto, botao):
        try:
            self.win.clipboard_clear()
            self.win.clipboard_append(texto)
            self.win.update()
        except tk.TclError:
            botao.configure(text="Não deu para copiar")
            return

        botao.configure(text="Copiada ✓")
        self.win.after(1800, lambda: _restaurar(botao))

    def _foto(self, nome, largura_max):
        arquivo = self.pasta / PASTA_IMAGENS / nome

        try:
            chave = (str(arquivo), arquivo.stat().st_mtime, int(largura_max))
            img = _cache_prints.get(chave)

            if img is None:
                with Image.open(arquivo) as original:
                    original = original.convert("RGB")
                    escala = min(ESCALA_PRINT, largura_max / original.width)
                    tamanho = (
                        max(1, int(original.width * escala)),
                        max(1, int(original.height * escala)),
                    )
                    img = original.resize(tamanho, Image.Resampling.LANCZOS)

                if len(_cache_prints) >= MAX_CACHE_PRINTS:
                    _cache_prints.pop(next(iter(_cache_prints)))
                _cache_prints[chave] = img

            foto = ImageTk.PhotoImage(img, master=self.win)

        except OSError:
            logger.warning("Print nao encontrado: %s", arquivo)
            return None

        self._fotos.append(foto)
        return foto

    # ---------------------------------------------------------
    # Edicao
    # ---------------------------------------------------------

    def editar(self):
        if self._manual is None:
            return

        if self._editor is not None and self._editor.existe():
            # Ja tem uma tarefa em edicao: so traz para frente.
            self._editor._trazer_para_frente()
            return

        from .editor import EditorManual

        # O editor monta escondido e aparece pronto; enquanto isso
        # o botao avisa que esta abrindo.
        self.botao_editar.configure(text="Abrindo...", state="disabled")
        self.win.configure(cursor="watch")

        try:
            self._editor = EditorManual(self, self._manual)
        except Exception:
            self._editor_aberto()
            raise

    def _editor_aberto(self):
        try:
            self.botao_editar.configure(text="✎  Editar", state="normal")
            self.win.configure(cursor="")
        except tk.TclError:
            pass

    def recarregar(self, manual_id=None):
        """Rele o manuais.json (depois de salvar) e mostra a tarefa."""
        dados = carregar_manuais(self.pasta)

        if not dados:
            return

        self._definir_dados(dados)

        if not self.mostrar_id(manual_id):
            if self.registros:
                self.mostrar(self.registros[0]["manual"])
            else:
                self._buscar()

    def mostrar_id(self, manual_id):
        """Mostra a tarefa pelo id. Retorna False se nao existir."""
        escolhido = next(
            (r["manual"] for r in self.registros if r["id"] == manual_id),
            None,
        )

        if escolhido is None:
            return False

        self.mostrar(escolhido)
        return True

    def _abrir_pdf(self):
        pdf = self.pasta / "manual.pdf"

        if not pdf.exists():
            return

        try:
            if sys.platform == "win32":
                os.startfile(str(pdf))
            else:
                import subprocess
                subprocess.Popen(["xdg-open", str(pdf)])
        except Exception:
            logger.exception("Erro ao abrir o PDF do manual.")


def _restaurar(botao):
    try:
        botao.configure(text="Copiar query")
    except tk.TclError:
        pass


def _janela_atual():
    janela = _janela_aberta

    try:
        if janela is not None and janela.win.winfo_exists():
            return janela
    except tk.TclError:
        pass

    return None


def preparar_manual(comp, dados, pasta):
    """
    Monta a janela escondida (chamado um pouco depois do MARVIN
    abrir), para o primeiro clique em "Manual" ja ser rapido.
    """
    global _janela_aberta

    if _janela_atual() is None:
        _janela_aberta = JanelaManual(comp, dados, pasta, visivel=False)

    return _janela_aberta


def abrir_manual(comp, dados, pasta, consulta="", manual_id=None):
    """Abre (ou traz para frente) a janela do manual."""
    global _janela_aberta

    janela = _janela_atual()

    if janela is not None and janela.c != _cores():
        # Tema mudou desde que a janela foi montada: monta de novo.
        janela.destruir()
        janela = None

    if janela is None:
        janela = JanelaManual(comp, dados, pasta)
        _janela_aberta = janela
    else:
        if dados != janela.dados:
            # manuais.json mudou (editado fora): atualiza a lista.
            janela._definir_dados(dados)
        janela.mostrar_janela()

    if manual_id and janela.mostrar_id(manual_id):
        return janela

    if consulta:
        janela.definir_consulta(consulta)

    return janela
