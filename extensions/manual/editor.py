"""Janela para editar o manual de uma tarefa (aberta pelo lapis)."""

import copy
import time
import logging
import tkinter as tk
import tkinter.font as tkfont
from pathlib import Path
from tkinter import filedialog, messagebox

import customtkinter as ctk
from PIL import Image, ImageTk

from .edicao import limpar_manual, salvar_imagem, salvar_manual
from .indice import PASTA_IMAGENS
from .formatacao import alternar_negrito
from .rolagem import Roda


logger = logging.getLogger("marvin.extensions.manual")

LARGURA_MINIATURA = 260
ALTURA_MINIATURA = 150
# Miniaturas ja reduzidas (abrir o editor de novo nao decodifica tudo).
_cache_miniaturas = {}

TIPOS_IMAGEM = [
    ("Imagens", "*.png *.jpg *.jpeg *.bmp *.gif"),
    ("Todos os arquivos", "*.*"),
]


class EditorManual:

    LARGURA = 900
    ALTURA = 780

    def __init__(self, janela, manual):
        """janela: a JanelaManual que abriu o editor."""
        self.janela = janela
        self.pasta = janela.pasta
        self.c = janela.c
        self._fonte = janela.fonte

        self.original = limpar_manual(manual)
        self.m = copy.deepcopy(manual)
        self.m.setdefault("etapas", [])
        if not self.m["etapas"]:
            self.m["etapas"] = [{"titulo": "", "passos": [{"texto": ""}]}]

        self._widgets = {}
        self._miniaturas = []
        self._foco = None
        self._fontes_tk = {}
        self._geracao = 0
        self._construindo = False
        self._area = None
        self._cartoes = []
        self._linhas = []
        self._numeros = []

        self.win = ctk.CTkToplevel(janela.win)

        # So aparece depois de montado: nada de janela "pela metade".
        self.win.withdraw()
        self._mostrado = False

        self.win.title(f"Editar - {manual.get('titulo', '')}")
        self.win.configure(fg_color=self.c["bg"])
        self.win.minsize(640, 480)
        self.win.transient(janela.win)

        self._centralizar()
        self._montar()
        self._desenhar()

        self.win.bind("<Escape>", lambda e: self.cancelar())
        self.win.bind("<Control-s>", lambda e: self.salvar())
        self.win.protocol("WM_DELETE_WINDOW", self.cancelar)

    # ---------------------------------------------------------
    # Janela
    # ---------------------------------------------------------

    def _centralizar(self):
        sw = self.win.winfo_screenwidth()
        sh = self.win.winfo_screenheight()
        w = min(self.LARGURA, sw - 80)
        h = min(self.ALTURA, sh - 100)
        self.win.geometry(f"{w}x{h}+{max(0, (sw - w) // 2)}+{max(0, (sh - h) // 2 - 20)}")

    def _trazer_para_frente(self):
        try:
            self.win.deiconify()
            self.win.lift()
            self.win.focus_force()
        except tk.TclError:
            pass

    def existe(self):
        try:
            return bool(self.win.winfo_exists())
        except tk.TclError:
            return False

    def _fechar(self):
        self._limpar()
        try:
            self.win.destroy()
        except tk.TclError:
            pass
        self.janela._editor = None
        self.janela._editor_aberto()

    # ---------------------------------------------------------
    # Estrutura fixa
    # ---------------------------------------------------------

    def _montar(self):
        c = self.c
        f = self._fonte

        self.win.grid_columnconfigure(0, weight=1)
        self.win.grid_rowconfigure(1, weight=1)

        topo = ctk.CTkFrame(self.win, fg_color="transparent")
        topo.grid(row=0, column=0, sticky="ew", padx=22, pady=(16, 6))

        topo.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            topo, text="✎  Editar tarefa", text_color=c["text"],
            font=f(17, "bold"), anchor="w",
        ).grid(row=0, column=0, sticky="ew")

        ctk.CTkLabel(
            topo,
            text="Altere o texto, mude a ordem dos passos ou troque os prints. "
                 "Nada muda até você clicar em Salvar.",
            text_color=c["dim"], font=f(11), anchor="w",
        ).grid(row=1, column=0, sticky="ew")

        # Negrito: age no campo onde o cursor estava.
        ctk.CTkButton(
            topo, text="B  Negrito", width=104, height=32, corner_radius=8,
            fg_color="transparent", border_width=1, border_color=c["border"],
            hover_color=c["hover"], text_color=c["text"],
            font=f(12, "bold"), command=lambda: self._negrito(self._foco),
        ).grid(row=0, column=1, rowspan=2, sticky="e", padx=(8, 0))

        ctk.CTkLabel(
            topo,
            text="Negrito: selecione o texto e clique em Negrito (ou Ctrl+B).   "
                 "Passo novo no meio: \"+ abaixo\" no passo de cima.",
            text_color=c["dim"], font=f(10), anchor="w",
        ).grid(row=2, column=0, columnspan=2, sticky="ew", pady=(2, 0))

        self.corpo = ctk.CTkScrollableFrame(
            self.win, fg_color=c["card"], corner_radius=12,
        )
        self.corpo.grid(row=1, column=0, sticky="nsew", padx=14, pady=4)

        try:
            escala = float(ctk.ScalingTracker.get_widget_scaling(self.win))
        except Exception:
            escala = 1.0
        self._roda = Roda(self.win, [self.corpo], escala)

        rodape = ctk.CTkFrame(self.win, fg_color="transparent")
        rodape.grid(row=2, column=0, sticky="ew", padx=22, pady=(8, 14))
        rodape.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            rodape,
            text="Cada vez que salva, uma cópia da versão anterior fica em .marvin\\manual\\backups",
            text_color=c["dim"], font=f(9), anchor="w",
        ).grid(row=0, column=0, sticky="w")

        ctk.CTkButton(
            rodape, text="Cancelar", width=100, height=36, corner_radius=9,
            fg_color="transparent", border_width=1, border_color=c["border"],
            hover_color=c["hover"], text_color=c["text"],
            font=f(12, "bold"), command=self.cancelar,
        ).grid(row=0, column=1, padx=(8, 8))

        ctk.CTkButton(
            rodape, text="Salvar", width=120, height=36, corner_radius=9,
            fg_color=c["accent"], hover_color=c["accent"],
            text_color=c.get("on_accent", "#FFFFFF"),
            font=f(12, "bold"), command=self.salvar,
        ).grid(row=0, column=2)

    # ---------------------------------------------------------
    # Formulario (redesenhado a cada mudanca de estrutura)
    # ---------------------------------------------------------

    def _limpar(self):
        for w in self.corpo.winfo_children():
            try:
                w.destroy()
            except tk.TclError:
                pass
        self._miniaturas = []
        self._widgets = {}

    def _rotulo(self, pai, texto, topo=12):
        ctk.CTkLabel(
            pai, text=texto, text_color=self.c["dim"],
            font=self._fonte(10, "bold"), anchor="w",
        ).pack(fill="x", padx=14, pady=(topo, 2))

    def _entrada(self, pai, valor, dica="", padx=14):
        e = ctk.CTkEntry(
            pai, height=34, corner_radius=8, placeholder_text=dica,
            fg_color=self.c.get("input", self.c["surface"]),
            border_color=self.c["border"], text_color=self.c["text"],
            font=self._fonte(12),
        )
        if valor:
            e.insert(0, valor)
        e.pack(fill="x", padx=padx)
        return e

    def _caixa(self, pai, valor, linhas=1, fonte=None, quebra="word", negrito=True):
        """
        Caixa de texto (tk.Text puro). O CTkTextbox e bonito mas
        pesado: com dezenas de passos o editor demorava para abrir.
        """
        c = self.c
        t = tk.Text(
            pai, height=linhas, width=1, wrap=quebra, undo=True,
            bg=c.get("input", c["surface"]), fg=c["text"],
            insertbackground=c["text"], selectbackground=c["hover"],
            font=fonte or self._fonte_tk(12),
            relief="flat", bd=0, padx=9, pady=7,
            highlightthickness=1, highlightbackground=c["border"],
            highlightcolor=c["accent"],
        )
        t._textbox = t  # mesma interface usada para o CTkTextbox
        t._min_linhas = linhas if quebra == "none" else 1

        if valor:
            t.insert("1.0", valor)

        t.bind("<KeyRelease>", lambda e, w=t: self._ajustar_altura(w), add="+")
        # Montada escondida a largura ainda e minima: recalcula a
        # altura quando a caixa ganha o tamanho de verdade.
        t.bind("<Configure>", lambda e, w=t: self._ajustar_altura(w), add="+")
        self._roda.ligar(t)
        if negrito:
            self._ligar_negrito(t)
        self.win.after(80, lambda w=t: self._ajustar_altura(w))
        return t

    # ---------------------------------------------------------
    # Negrito (**assim**)
    # ---------------------------------------------------------

    def _ligar_negrito(self, campo):
        interno = getattr(campo, "_textbox", None) or getattr(campo, "_entry", None)

        if interno is None:
            return

        interno.bind("<FocusIn>", lambda e: setattr(self, "_foco", campo), add="+")
        interno.bind("<Control-b>", lambda e: self._negrito(campo) or "break")
        interno.bind("<Control-B>", lambda e: self._negrito(campo) or "break")

        if hasattr(campo, "_textbox"):
            interno.tag_configure("negrito", font=self._fonte_tk(12, "bold"))
            interno.tag_configure("marca", foreground=self.c["dim"])
            interno.bind("<KeyRelease>", lambda e: self._colorir(campo), add="+")
            self.win.after(90, lambda: self._colorir(campo))

    def _colorir(self, caixa):
        """Mostra em negrito o que esta entre ** no editor."""
        try:
            t = caixa._textbox
            t.tag_remove("negrito", "1.0", "end")
            t.tag_remove("marca", "1.0", "end")

            texto = t.get("1.0", "end-1c")
            pos = 0

            while True:
                a = texto.find("**", pos)
                if a < 0:
                    break
                b = texto.find("**", a + 2)
                if b < 0:
                    break

                t.tag_add("marca", f"1.0+{a}c", f"1.0+{a + 2}c")
                t.tag_add("negrito", f"1.0+{a + 2}c", f"1.0+{b}c")
                t.tag_add("marca", f"1.0+{b}c", f"1.0+{b + 2}c")
                pos = b + 2
        except (tk.TclError, AttributeError):
            pass

    def _negrito(self, campo):
        if campo is None:
            messagebox.showinfo(
                "Negrito",
                "Clique no texto que quer mudar, selecione as palavras "
                "e clique em Negrito de novo.",
                parent=self.win,
            )
            return

        try:
            if hasattr(campo, "_textbox"):
                t = campo._textbox
                texto = t.get("1.0", "end-1c")

                if t.tag_ranges("sel"):
                    ini = len(t.get("1.0", "sel.first"))
                    fim = len(t.get("1.0", "sel.last"))
                else:
                    ini = fim = len(t.get("1.0", "insert"))

                novo, a, b = alternar_negrito(texto, ini, fim)

                t.delete("1.0", "end")
                t.insert("1.0", novo)
                t.tag_remove("sel", "1.0", "end")
                if a != b:
                    t.tag_add("sel", f"1.0+{a}c", f"1.0+{b}c")
                t.mark_set("insert", f"1.0+{b}c")
                t.focus_set()
                self._colorir(campo)
                self._ajustar_altura(campo)

            else:
                if getattr(campo, "_placeholder_text_active", False):
                    campo._deactivate_placeholder()

                e = campo._entry
                if getattr(e, "mostrando_dica", False):
                    e.tirar_dica()
                texto = e.get()

                if e.selection_present():
                    ini, fim = e.index("sel.first"), e.index("sel.last")
                else:
                    ini = fim = e.index("insert")

                novo, a, b = alternar_negrito(texto, ini, fim)

                e.delete(0, "end")
                e.insert(0, novo)
                e.selection_clear()
                if a != b:
                    e.selection_range(a, b)
                e.icursor(b)
                e.focus_set()

        except (tk.TclError, AttributeError):
            pass

    def _ajustar_altura(self, caixa, maximo=14):
        minimo = getattr(caixa, "_min_linhas", 1)
        try:
            linhas = caixa.count("1.0", "end", "displaylines")
            linhas = linhas[0] if isinstance(linhas, tuple) else linhas
            linhas = max(minimo, min(int(linhas or 1), maximo))
            if int(caixa.cget("height")) != linhas:
                caixa.configure(height=linhas)
        except (tk.TclError, TypeError, ValueError):
            pass

    def _botao(self, pai, texto, comando, largura=30, destaque=False):
        return ctk.CTkButton(
            pai, text=texto, width=largura, height=28, corner_radius=7,
            fg_color=self.c["accent"] if destaque else "transparent",
            hover_color=self.c["hover"],
            border_width=0 if destaque else 1, border_color=self.c["border"],
            text_color=self.c.get("on_accent", "#FFFFFF") if destaque else self.c["text"],
            font=self._fonte(11, "bold"), command=comando,
        )

    def _fonte_mono(self):
        if "mono" not in self._fontes_tk:
            try:
                escala = float(ctk.ScalingTracker.get_widget_scaling(self.win))
            except Exception:
                escala = 1.0
            self._fontes_tk["mono"] = tkfont.Font(
                family="Consolas", size=-max(1, round(11 * escala)),
            )
        return self._fontes_tk["mono"]

    def _fonte_tk(self, tamanho, peso="normal", inclinada=False):
        """Fonte para widgets tk puros, com o mesmo zoom dos do CTk."""
        chave = (tamanho, peso, inclinada)

        if chave not in self._fontes_tk:
            try:
                escala = float(ctk.ScalingTracker.get_widget_scaling(self.win))
            except Exception:
                escala = 1.0

            self._fontes_tk[chave] = tkfont.Font(
                family="Segoe UI", size=-max(1, round(tamanho * escala)),
                weight=peso, slant="italic" if inclinada else "roman",
            )

        return self._fontes_tk[chave]

    def _leve(self, pai, texto, comando, ativo=True, fundo=None):
        """
        Botao leve (tk.Label). Os passos tem muitos botoes pequenos;
        com CTkButton o editor ficava lento para abrir e redesenhar.
        """
        c = self.c
        fundo = fundo or c["surface"]

        b = tk.Label(
            pai, text=texto, bg=fundo,
            fg=c["text"] if ativo else c["border"],
            font=self._fonte_tk(11, "bold"),
            padx=9, pady=3, bd=0,
            highlightthickness=1, highlightbackground=c["border"],
            cursor="hand2" if ativo else "arrow",
        )

        if ativo:
            b.bind("<Button-1>", lambda e: comando())
            b.bind("<Enter>", lambda e: b.configure(bg=c["hover"]))
            b.bind("<Leave>", lambda e: b.configure(bg=fundo))

        return b

    def _desenhar(self, manter_rolagem=False):
        try:
            rolagem = self.corpo._parent_canvas.yview()[0]
        except Exception:
            rolagem = 0

        self._limpar()
        self._geracao += 1

        c = self.c
        m = self.m
        w = self._widgets
        corpo = self.corpo

        self._rotulo(corpo, "TÍTULO", topo=14)
        w["titulo"] = self._entrada(corpo, m.get("titulo"), "Nome da tarefa")

        self._rotulo(corpo, "GRUPO")
        w["grupo"] = self._entrada(corpo, m.get("grupo"), "Ex.: nome do cliente ou área")

        self._rotulo(corpo, "RESUMO (aparece no topo e na busca)")
        w["resumo"] = self._caixa(corpo, m.get("resumo"))
        w["resumo"].pack(fill="x", padx=14)

        self._rotulo(corpo, "QUANDO FAZER (opcional)")
        w["quando"] = self._entrada(corpo, m.get("quando"), "Ex.: todo dia útil, às terças...")

        ctk.CTkLabel(
            corpo, text="Passo a passo", text_color=c["text"],
            font=self._fonte(15, "bold"), anchor="w",
        ).pack(fill="x", padx=14, pady=(22, 4))

        # As etapas entram aqui aos poucos (veja _construir_etapas),
        # para a janela aparecer na hora mesmo com muitos passos.
        self._area = ctk.CTkFrame(corpo, fg_color="transparent")
        self._area.pack(fill="x")

        total = len(m["etapas"])
        w["etapas"] = [None] * total
        self._cartoes = [None] * total
        self._linhas = [[] for _ in range(total)]
        self._numeros = [[] for _ in range(total)]

        self._botao(
            corpo, "+  Nova etapa", self._nova_etapa, largura=130,
        ).pack(anchor="w", padx=14, pady=(4, 6))

        self._rotulo(corpo, "OBSERVAÇÕES (uma por linha)", topo=20)
        w["observacoes"] = self._caixa(corpo, "\n".join(m.get("observacoes") or []))
        w["observacoes"].pack(fill="x", padx=14)

        self._rotulo(corpo, "PALAVRAS PARA A BUSCA (separadas por vírgula)")
        w["palavras"] = self._entrada(
            corpo, ", ".join(m.get("palavras") or []),
            "Outros nomes que alguém usaria para procurar esta tarefa",
        )

        self._rotulo(corpo, "ARQUIVOS DO B2B QUE PEDEM ESTA TAREFA (opcional, separados por vírgula)")
        w["arquivos"] = self._entrada(
            corpo, ", ".join(m.get("arquivos") or []),
            "Ex.: *_retorno_*.csv, RELATORIO.xlsx   (* = qualquer coisa)",
        )
        ctk.CTkLabel(
            corpo,
            text="Quando chegar pelo Telegram um arquivo com esse nome, "
                 "o aviso mostra o botão \"Como fazer\" desta tarefa.",
            text_color=c["dim"], font=self._fonte(10), anchor="w",
        ).pack(fill="x", padx=16, pady=(2, 0))

        ctk.CTkFrame(corpo, height=18, fg_color="transparent").pack()

        destino = rolagem if manter_rolagem else 0
        self._construir_etapas(0, self._geracao, destino)

    # Tempo maximo de cada fatia de desenho: entre uma fatia e outra
    # a janela atende a roda do mouse, cliques e digitacao.
    FATIA_MS = 25

    def _construir_etapas(self, i, geracao, rolagem):
        """Desenha as etapas aos poucos, passo a passo."""
        self._construindo = True

        def tudo():
            for k in range(len(self.m["etapas"])):
                yield from self._etapa_gen(k)

        fila = tudo()

        def fatia():
            if geracao != self._geracao or not self.existe():
                return

            limite = time.perf_counter() + self.FATIA_MS / 1000

            try:
                while time.perf_counter() < limite:
                    next(fila)
            except StopIteration:
                self._construindo = False

                if not self._mostrado:
                    self._mostrado = True
                    self.win.deiconify()
                    self._trazer_para_frente()
                    self.janela._editor_aberto()

                # So volta a posicao quando foi um redesenho; na
                # abertura nao mexe (a pessoa pode ja ter rolado).
                if rolagem:
                    try:
                        self.corpo._parent_canvas.yview_moveto(rolagem)
                    except Exception:
                        pass
                return

            self.win.after(1, fatia)

        fatia()

    def _inicio_da_etapa(self, i):
        return sum(len(e.get("passos") or []) for e in self.m["etapas"][:i])

    def _renumerar(self):
        n = 0
        for rotulos in self._numeros:
            for rotulo in rotulos:
                n += 1
                try:
                    rotulo.configure(text=str(n))
                except tk.TclError:
                    pass

    def _etapa(self, i, antes=None):
        """Desenha a etapa inteira de uma vez (redesenhos pontuais)."""
        cartao = None
        for cartao in self._etapa_gen(i, antes):
            pass
        return self._cartoes[i]

    def _etapa_gen(self, i, antes=None):
        c = self.c
        etapa = self.m["etapas"][i]
        total = len(self.m["etapas"])

        cartao = ctk.CTkFrame(
            self._area, fg_color=c["surface"], corner_radius=10,
            border_width=1, border_color=c["border"],
        )
        if antes is not None:
            cartao.pack(fill="x", padx=10, pady=6, before=antes)
        else:
            cartao.pack(fill="x", padx=10, pady=6)

        cab = ctk.CTkFrame(cartao, fg_color="transparent")
        cab.pack(fill="x", padx=10, pady=(10, 4))
        cab.grid_columnconfigure(0, weight=1)

        titulo = ctk.CTkEntry(
            cab, height=32, corner_radius=8,
            placeholder_text="Nome da etapa (opcional)",
            fg_color=c.get("input", c["bg"]), border_color=c["border"],
            text_color=c["text"], font=self._fonte(13, "bold"),
        )
        if etapa.get("titulo"):
            titulo.insert(0, etapa["titulo"])
        titulo.grid(row=0, column=0, sticky="ew", padx=(0, 8))

        botoes = [
            ("↑", lambda: self._mover_etapa(i, -1), i > 0),
            ("↓", lambda: self._mover_etapa(i, 1), i < total - 1),
            ("✕", lambda: self._remover_etapa(i), True),
        ]
        for col, (txt, cmd, ativo) in enumerate(botoes, 1):
            self._leve(cab, txt, cmd, ativo).grid(row=0, column=col, padx=2)

        registro = {"titulo": titulo, "passos": []}
        self._widgets["etapas"][i] = registro
        self._cartoes[i] = cartao
        self._linhas[i] = []
        self._numeros[i] = []

        passos = etapa.setdefault("passos", [])
        numero = self._inicio_da_etapa(i)

        mais = self._leve(
            cartao, "+  Passo no fim", lambda: self._novo_passo(i),
        )
        mais.pack(anchor="w", padx=46, pady=(4, 12))

        yield cartao

        for j, passo in enumerate(passos):
            numero += 1
            linha, reg, rotulo = self._passo(
                cartao, i, j, passo, numero, len(passos), antes=mais,
            )
            registro["passos"].append(reg)
            self._linhas[i].append(linha)
            self._numeros[i].append(rotulo)
            yield cartao

    def _refazer_etapa(self, i):
        """Redesenha so a etapa i (no mesmo lugar)."""
        antigo = self._cartoes[i]
        self._etapa(i, antes=antigo)
        antigo.destroy()
        self._renumerar()

    def _refazer_passo(self, i, j):
        """Redesenha so o passo j da etapa i (no mesmo lugar)."""
        antigo = self._linhas[i][j]
        passos = self.m["etapas"][i]["passos"]
        numero = self._inicio_da_etapa(i) + j + 1

        linha, reg, rotulo = self._passo(
            self._cartoes[i], i, j, passos[j], numero, len(passos), antes=antigo,
        )
        antigo.destroy()

        self._widgets["etapas"][i]["passos"][j] = reg
        self._linhas[i][j] = linha
        self._numeros[i][j] = rotulo

    def _passo(self, pai, i, j, passo, numero, total, antes=None):
        c = self.c
        linha = tk.Frame(pai, bg=c["surface"])
        if antes is not None:
            linha.pack(fill="x", padx=10, pady=(6, 4), before=antes)
        else:
            linha.pack(fill="x", padx=10, pady=(6, 4))
        linha.grid_columnconfigure(1, weight=1)

        rotulo = tk.Label(
            linha, text=str(numero), width=3, bg=c["accent"],
            fg=c.get("on_accent", "#FFFFFF"), font=self._fonte_tk(11, "bold"),
            bd=0, pady=3,
        )
        rotulo.grid(row=0, column=0, sticky="nw", padx=(0, 10), pady=(4, 0))

        texto = self._caixa(linha, passo.get("texto"))
        texto.grid(row=0, column=1, sticky="ew")

        lado = tk.Frame(linha, bg=c["surface"])
        lado.grid(row=0, column=2, sticky="n", padx=(8, 0))

        botoes = [
            ("↑", lambda: self._mover_passo(i, j, -1), j > 0),
            ("↓", lambda: self._mover_passo(i, j, 1), j < total - 1),
            ("+ abaixo", lambda: self._inserir_passo(i, j + 1), True),
            ("✕", lambda: self._remover_passo(i, j), True),
        ]
        for col, (txt, cmd, ativo) in enumerate(botoes):
            self._leve(lado, txt, cmd, ativo).grid(row=0, column=col, padx=2)

        nota = _EntradaComDica(
            linha, "Observação deste passo (opcional)", c,
            font=self._fonte_tk(11, "normal", True),
        )
        if passo.get("nota"):
            nota.definir(passo["nota"])
        nota.grid(row=1, column=1, sticky="ew", pady=(4, 0), ipady=4)
        self._ligar_negrito(nota)

        # Query: aparece quando o passo ja tem uma, ou depois de
        # clicar em "+ Query".
        query = None

        if passo.get("query") or passo.get("_com_query"):
            caixa_query = tk.Frame(linha, bg=c["surface"])
            caixa_query.grid(row=2, column=1, sticky="ew", pady=(6, 0))
            caixa_query.grid_columnconfigure(0, weight=1)

            tk.Label(
                caixa_query, text="QUERY (o manual mostra com o botão \"Copiar query\")",
                bg=c["surface"], fg=c["dim"], font=self._fonte_tk(9, "bold"),
                anchor="w",
            ).grid(row=0, column=0, sticky="w")

            self._leve(
                caixa_query, "Remover query", lambda: self._remover_query(i, j),
            ).grid(row=0, column=1, sticky="e")

            linhas = str(passo.get("query") or "").count("\n") + 1
            query = self._caixa(
                caixa_query, passo.get("query"),
                linhas=max(4, min(linhas, 14)),
                fonte=self._fonte_mono(), quebra="none", negrito=False,
            )
            query.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(2, 0))

            if passo.pop("_focar_query", False):
                self.win.after(50, query.focus_set)

        prints = tk.Frame(linha, bg=c["surface"])
        prints.grid(row=3, column=1, sticky="ew", pady=(6, 0))

        for k, nome in enumerate(passo.get("imagens") or []):
            self._miniatura(prints, i, j, k, nome)

        acoes = tk.Frame(prints, bg=c["surface"])
        acoes.pack(anchor="w", pady=(2, 0))

        self._leve(
            acoes, "Colar print", lambda: self._colar_print(i, j),
        ).pack(side="left", padx=(0, 6))
        self._leve(
            acoes, "Escolher imagem…", lambda: self._escolher_imagem(i, j),
        ).pack(side="left")

        if query is None:
            self._leve(
                acoes, "+ Query", lambda: self._nova_query(i, j),
            ).pack(side="left", padx=(6, 0))

        return linha, {"texto": texto, "nota": nota, "query": query}, rotulo

    def _miniatura(self, pai, i, j, k, nome):
        c = self.c
        caixa = tk.Frame(pai, bg=c["surface"])
        caixa.pack(anchor="w", pady=(0, 6))

        arquivo = self.pasta / PASTA_IMAGENS / nome

        try:
            chave = (str(arquivo), arquivo.stat().st_mtime)
            img = _cache_miniaturas.get(chave)

            if img is None:
                with Image.open(arquivo) as original:
                    img = original.convert("RGB")
                    img.thumbnail((LARGURA_MINIATURA, ALTURA_MINIATURA))
                _cache_miniaturas[chave] = img

            foto = ImageTk.PhotoImage(img, master=self.win)
            self._miniaturas.append(foto)

            moldura = tk.Frame(caixa, bg=c["border"], bd=0)
            tk.Label(moldura, image=foto, bd=0).pack(padx=1, pady=1)
            moldura.pack(side="left")

        except OSError:
            tk.Label(
                caixa, text=f"(print não encontrado: {nome})", bg=c["surface"],
                fg=c["dim"], font=self._fonte_tk(10),
            ).pack(side="left")

        self._leve(
            caixa, "Remover print", lambda: self._remover_imagem(i, j, k),
        ).pack(side="left", padx=8, anchor="n")

    # ---------------------------------------------------------
    # Ler o formulario para o modelo
    # ---------------------------------------------------------

    def _colher(self):
        w = self._widgets
        m = self.m

        if not w:
            return m

        def caixa(t):
            return t.get("1.0", "end").strip()

        m["titulo"] = w["titulo"].get().strip()
        m["grupo"] = w["grupo"].get().strip()
        m["resumo"] = caixa(w["resumo"])
        m["quando"] = w["quando"].get().strip()

        for etapa, reg in zip(m["etapas"], w["etapas"]):
            if reg is None:
                # Etapa ainda nao desenhada: nada mudou nela.
                continue

            etapa["titulo"] = reg["titulo"].get().strip()

            for passo, preg in zip(etapa["passos"], reg["passos"]):
                passo["texto"] = caixa(preg["texto"])
                passo["nota"] = preg["nota"].get().strip()

                if preg.get("query") is not None:
                    passo["query"] = preg["query"].get("1.0", "end").rstrip()

        m["observacoes"] = [
            l.strip() for l in caixa(w["observacoes"]).splitlines() if l.strip()
        ]
        m["palavras"] = [
            p.strip() for p in w["palavras"].get().split(",") if p.strip()
        ]
        m["arquivos"] = [
            p.strip() for p in w["arquivos"].get().split(",") if p.strip()
        ]

        return m

    # ---------------------------------------------------------
    # Mudancas de estrutura
    #   - etapas: redesenha o formulario
    #   - passos: redesenha so a etapa ou o passo mexido
    # ---------------------------------------------------------

    def _desenhado(self):
        return not self._construindo and all(
            r is not None for r in self._widgets.get("etapas") or []
        )

    def _alterar(self, funcao):
        self._colher()
        funcao(self.m["etapas"])
        self._desenhar(manter_rolagem=True)

    def _no_passo(self, i, j, funcao):
        if not self._desenhado():
            return
        self._colher()
        funcao(self.m["etapas"][i]["passos"][j])
        self._refazer_passo(i, j)

    def _na_etapa(self, i, funcao):
        if not self._desenhado():
            return
        self._colher()
        funcao(self.m["etapas"][i]["passos"])
        self._refazer_etapa(i)

    def _nova_etapa(self):
        if not self._desenhado():
            return
        self._colher()
        self.m["etapas"].append({"titulo": "", "passos": [{"texto": ""}]})
        i = len(self.m["etapas"]) - 1
        self._widgets["etapas"].append(None)
        self._cartoes.append(None)
        self._linhas.append([])
        self._numeros.append([])
        # A anterior perde o "ultimo" (seta para baixo passa a valer).
        if i > 0:
            self._refazer_etapa(i - 1)
        self._etapa(i)
        self._renumerar()

    def _mover_etapa(self, i, d):
        def f(e):
            e[i], e[i + d] = e[i + d], e[i]
        self._alterar(f)

    def _remover_etapa(self, i):
        self._colher()
        etapa = self.m["etapas"][i]
        tem_conteudo = any(
            p.get("texto") or p.get("imagens") or p.get("query")
            for p in etapa.get("passos") or []
        )
        if tem_conteudo and not messagebox.askyesno(
            "Remover etapa",
            f"Remover a etapa \"{etapa.get('titulo') or 'sem nome'}\" "
            f"e os {len(etapa['passos'])} passos dela?",
            parent=self.win,
        ):
            return
        self._alterar(lambda e: e.pop(i))

    def _novo_passo(self, i):
        self._inserir_passo(i, len(self.m["etapas"][i]["passos"]))

    def _inserir_passo(self, i, j):
        """Passo novo na posicao j (os de baixo descem um numero)."""
        if not self._desenhado():
            return

        self._na_etapa(i, lambda p: p.insert(j, {"texto": ""}))

        try:
            caixa = self._widgets["etapas"][i]["passos"][j]["texto"]
            self.win.after(30, caixa.focus_set)
        except (IndexError, KeyError, TypeError):
            pass

    def _mover_passo(self, i, j, d):
        if not self._desenhado():
            return
        self._colher()
        p = self.m["etapas"][i]["passos"]
        p[j], p[j + d] = p[j + d], p[j]
        self._refazer_passo(i, j)
        self._refazer_passo(i, j + d)

    def _remover_passo(self, i, j):
        self._colher()
        passo = self.m["etapas"][i]["passos"][j]
        if (
            passo.get("texto") or passo.get("imagens") or passo.get("query")
        ) and not messagebox.askyesno(
            "Remover passo", "Remover este passo?", parent=self.win,
        ):
            return
        self._na_etapa(i, lambda p: p.pop(j))

    def _nova_query(self, i, j):
        def f(passo):
            passo["_com_query"] = True
            passo["_focar_query"] = True
        self._no_passo(i, j, f)

    def _remover_query(self, i, j):
        self._colher()
        passo = self.m["etapas"][i]["passos"][j]

        if str(passo.get("query") or "").strip() and not messagebox.askyesno(
            "Remover query", "Remover a query deste passo?", parent=self.win,
        ):
            return

        def f(passo):
            passo["query"] = ""
            passo["_com_query"] = False
        self._no_passo(i, j, f)

    def _remover_imagem(self, i, j, k):
        self._no_passo(i, j, lambda passo: passo["imagens"].pop(k))

    def _adicionar_imagem(self, i, j, imagem):
        try:
            nome = salvar_imagem(self.pasta, imagem)
        except Exception:
            logger.exception("Erro ao salvar print do manual.")
            messagebox.showerror(
                "Print", "Não consegui salvar a imagem.", parent=self.win,
            )
            return

        self._no_passo(
            i, j, lambda passo: passo.setdefault("imagens", []).append(nome)
        )

    def _colar_print(self, i, j):
        try:
            from PIL import ImageGrab
            conteudo = ImageGrab.grabclipboard()
        except Exception:
            conteudo = None

        if isinstance(conteudo, list):
            for caminho in conteudo:
                try:
                    with Image.open(caminho) as img:
                        conteudo = img.copy()
                    break
                except OSError:
                    continue

        if not isinstance(conteudo, Image.Image):
            messagebox.showinfo(
                "Colar print",
                "Não há imagem copiada.\n\n"
                "Tire o print com Win + Shift + S (ou copie uma imagem) "
                "e clique em \"Colar print\" de novo.",
                parent=self.win,
            )
            return

        self._adicionar_imagem(i, j, conteudo)

    def _escolher_imagem(self, i, j):
        caminho = filedialog.askopenfilename(
            parent=self.win, title="Escolher imagem", filetypes=TIPOS_IMAGEM,
        )
        if not caminho:
            return

        try:
            with Image.open(Path(caminho)) as img:
                imagem = img.copy()
        except OSError:
            messagebox.showerror(
                "Imagem", "Esse arquivo não é uma imagem.", parent=self.win,
            )
            return

        self._adicionar_imagem(i, j, imagem)

    # ---------------------------------------------------------
    # Salvar / cancelar
    # ---------------------------------------------------------

    def alterado(self):
        return limpar_manual(self._colher()) != self.original

    def salvar(self):
        self._colher()

        try:
            gravado = salvar_manual(self.pasta, self.m)
        except ValueError as erro:
            messagebox.showwarning("Não deu para salvar", str(erro), parent=self.win)
            return
        except OSError:
            logger.exception("Erro ao gravar manuais.json.")
            messagebox.showerror(
                "Erro", "Não consegui gravar o arquivo do manual.", parent=self.win,
            )
            return

        self._fechar()
        self.janela.recarregar(gravado["id"])

    def cancelar(self):
        if self.alterado() and not messagebox.askyesno(
            "Descartar alterações",
            "Você fez alterações que não foram salvas. Sair mesmo assim?",
            parent=self.win,
        ):
            return

        self._fechar()


class _EntradaComDica(tk.Entry):
    """tk.Entry com texto de dica (o tk puro nao tem placeholder)."""

    def __init__(self, pai, dica, cores, font):
        self._cores = cores
        self._dica = dica
        self.mostrando_dica = False

        super().__init__(
            pai, font=font, relief="flat", bd=0,
            bg=cores.get("input", cores["surface"]), fg=cores["dim"],
            insertbackground=cores["text"], selectbackground=cores["hover"],
            highlightthickness=1, highlightbackground=cores["border"],
            highlightcolor=cores["accent"],
        )
        self._entry = self

        self.bind("<FocusIn>", lambda e: self.tirar_dica(), add="+")
        self.bind("<FocusOut>", lambda e: self._por_dica(), add="+")
        self._por_dica()

    def definir(self, texto):
        self.tirar_dica()
        self.delete(0, "end")
        self.insert(0, texto)

    def tirar_dica(self):
        if self.mostrando_dica:
            self.mostrando_dica = False
            tk.Entry.delete(self, 0, "end")
            self.configure(fg=self._cores["text"])

    def _por_dica(self):
        if not tk.Entry.get(self):
            self.mostrando_dica = True
            tk.Entry.insert(self, 0, self._dica)
            self.configure(fg=self._cores["dim"])

    def get(self):
        if self.mostrando_dica:
            return ""
        return tk.Entry.get(self)
