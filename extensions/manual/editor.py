"""Janela para editar o manual de uma tarefa (aberta pelo lapis)."""

import copy
import logging
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox

import customtkinter as ctk
from PIL import Image, ImageTk

from .edicao import limpar_manual, salvar_imagem, salvar_manual
from .indice import PASTA_IMAGENS


logger = logging.getLogger("marvin.extensions.manual")

LARGURA_MINIATURA = 260
ALTURA_MINIATURA = 150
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

        self.win = ctk.CTkToplevel(janela.win)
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
        self.win.after(150, self._trazer_para_frente)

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

        ctk.CTkLabel(
            topo, text="✎  Editar tarefa", text_color=c["text"],
            font=f(17, "bold"), anchor="w",
        ).pack(fill="x")

        ctk.CTkLabel(
            topo,
            text="Altere o texto, mude a ordem dos passos ou troque os prints. "
                 "Nada muda até você clicar em Salvar.",
            text_color=c["dim"], font=f(11), anchor="w",
        ).pack(fill="x")

        self.corpo = ctk.CTkScrollableFrame(
            self.win, fg_color=c["card"], corner_radius=12,
        )
        self.corpo.grid(row=1, column=0, sticky="nsew", padx=14, pady=4)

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

    def _caixa(self, pai, valor, linhas=2, **grid):
        t = ctk.CTkTextbox(
            pai, height=24 + 20 * linhas, corner_radius=8, wrap="word",
            fg_color=self.c.get("input", self.c["surface"]),
            border_color=self.c["border"], border_width=1,
            text_color=self.c["text"], font=self._fonte(12),
        )
        if valor:
            t.insert("1.0", valor)

        t.bind("<KeyRelease>", lambda e, w=t: self._ajustar_altura(w), add="+")
        self.win.after(80, lambda w=t: self._ajustar_altura(w))
        return t

    def _ajustar_altura(self, caixa):
        try:
            linhas = caixa._textbox.count("1.0", "end", "displaylines")
            linhas = linhas[0] if isinstance(linhas, tuple) else linhas
            linhas = max(1, min(int(linhas or 1), 14))
            caixa.configure(height=24 + 20 * linhas)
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

    def _desenhar(self, manter_rolagem=False):
        try:
            rolagem = self.corpo._parent_canvas.yview()[0]
        except Exception:
            rolagem = 0

        self._limpar()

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

        w["etapas"] = []
        numero = 0
        total = len(m["etapas"])

        for i, etapa in enumerate(m["etapas"]):
            numero = self._etapa(i, etapa, numero, total)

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

        def rolar():
            try:
                self.corpo._parent_canvas.yview_moveto(rolagem if manter_rolagem else 0)
            except Exception:
                pass

        self.win.after(60, rolar)

    def _etapa(self, i, etapa, numero, total):
        c = self.c
        cartao = ctk.CTkFrame(
            self.corpo, fg_color=c["surface"], corner_radius=10,
            border_width=1, border_color=c["border"],
        )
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
            b = self._botao(cab, txt, cmd)
            if not ativo:
                b.configure(state="disabled", text_color_disabled=self.c["border"])
            b.grid(row=0, column=col, padx=2)

        registro = {"titulo": titulo, "passos": []}
        self._widgets["etapas"].append(registro)

        passos = etapa.setdefault("passos", [])

        for j, passo in enumerate(passos):
            numero += 1
            registro["passos"].append(
                self._passo(cartao, i, j, passo, numero, len(passos))
            )

        self._botao(
            cartao, "+  Passo", lambda: self._novo_passo(i), largura=90,
        ).pack(anchor="w", padx=46, pady=(4, 12))

        return numero

    def _passo(self, pai, i, j, passo, numero, total):
        c = self.c
        linha = ctk.CTkFrame(pai, fg_color="transparent")
        linha.pack(fill="x", padx=10, pady=(6, 4))
        linha.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(
            linha, text=str(numero), width=26, height=26, corner_radius=13,
            fg_color=c["accent"], text_color=c.get("on_accent", "#FFFFFF"),
            font=self._fonte(11, "bold"),
        ).grid(row=0, column=0, sticky="nw", padx=(0, 10), pady=(4, 0))

        texto = self._caixa(linha, passo.get("texto"))
        texto.grid(row=0, column=1, sticky="ew")

        lado = ctk.CTkFrame(linha, fg_color="transparent")
        lado.grid(row=0, column=2, sticky="n", padx=(8, 0))

        botoes = [
            ("↑", lambda: self._mover_passo(i, j, -1), j > 0),
            ("↓", lambda: self._mover_passo(i, j, 1), j < total - 1),
            ("✕", lambda: self._remover_passo(i, j), True),
        ]
        for col, (txt, cmd, ativo) in enumerate(botoes):
            b = self._botao(lado, txt, cmd)
            if not ativo:
                b.configure(state="disabled", text_color_disabled=self.c["border"])
            b.grid(row=0, column=col, padx=2)

        nota = ctk.CTkEntry(
            linha, height=30, corner_radius=8,
            placeholder_text="Observação deste passo (opcional)",
            fg_color=c.get("input", c["bg"]), border_color=c["border"],
            text_color=c["dim"], font=self._fonte(11, inclinada=True),
        )
        if passo.get("nota"):
            nota.insert(0, passo["nota"])
        nota.grid(row=1, column=1, sticky="ew", pady=(4, 0))

        # Query: aparece quando o passo ja tem uma, ou depois de
        # clicar em "+ Query".
        query = None

        if passo.get("query") or passo.get("_com_query"):
            caixa_query = ctk.CTkFrame(linha, fg_color="transparent")
            caixa_query.grid(row=2, column=1, sticky="ew", pady=(6, 0))
            caixa_query.grid_columnconfigure(0, weight=1)

            ctk.CTkLabel(
                caixa_query, text="QUERY (o manual mostra com o botão \"Copiar query\")",
                text_color=c["dim"], font=self._fonte(9, "bold"), anchor="w",
            ).grid(row=0, column=0, sticky="w")

            self._botao(
                caixa_query, "Remover query",
                lambda: self._remover_query(i, j), largura=110,
            ).grid(row=0, column=1, sticky="e")

            linhas = str(passo.get("query") or "").count("\n") + 1
            query = ctk.CTkTextbox(
                caixa_query, wrap="none", corner_radius=8,
                height=max(4, min(linhas, 14)) * 18 + 16,
                fg_color=c.get("input", c["bg"]),
                border_color=c["border"], border_width=1,
                text_color=c["text"],
                font=ctk.CTkFont(family="Consolas", size=11),
            )
            if passo.get("query"):
                query.insert("1.0", passo["query"])
            query.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(2, 0))

        prints = ctk.CTkFrame(linha, fg_color="transparent")
        prints.grid(row=3, column=1, sticky="ew", pady=(6, 0))

        for k, nome in enumerate(passo.get("imagens") or []):
            self._miniatura(prints, i, j, k, nome)

        acoes = ctk.CTkFrame(prints, fg_color="transparent")
        acoes.pack(anchor="w", pady=(2, 0))

        self._botao(
            acoes, "Colar print", lambda: self._colar_print(i, j), largura=110,
        ).pack(side="left", padx=(0, 6))
        self._botao(
            acoes, "Escolher imagem…", lambda: self._escolher_imagem(i, j), largura=140,
        ).pack(side="left")

        if query is None:
            self._botao(
                acoes, "+ Query", lambda: self._nova_query(i, j), largura=80,
            ).pack(side="left", padx=(6, 0))

        return {"texto": texto, "nota": nota, "query": query}

    def _miniatura(self, pai, i, j, k, nome):
        c = self.c
        caixa = ctk.CTkFrame(pai, fg_color="transparent")
        caixa.pack(anchor="w", pady=(0, 6))

        arquivo = self.pasta / PASTA_IMAGENS / nome

        try:
            with Image.open(arquivo) as img:
                img = img.convert("RGB")
                img.thumbnail((LARGURA_MINIATURA, ALTURA_MINIATURA))
                foto = ImageTk.PhotoImage(img, master=self.win)
            self._miniaturas.append(foto)

            moldura = tk.Frame(caixa, bg=c["border"], bd=0)
            tk.Label(moldura, image=foto, bd=0).pack(padx=1, pady=1)
            moldura.pack(side="left")

        except OSError:
            ctk.CTkLabel(
                caixa, text=f"(print não encontrado: {nome})",
                text_color=c["dim"], font=self._fonte(10),
            ).pack(side="left")

        self._botao(
            caixa, "Remover print", lambda: self._remover_imagem(i, j, k), largura=110,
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
    # ---------------------------------------------------------

    def _alterar(self, funcao):
        self._colher()
        funcao(self.m["etapas"])
        self._desenhar(manter_rolagem=True)

    def _nova_etapa(self):
        self._alterar(lambda e: e.append({"titulo": "", "passos": [{"texto": ""}]}))

    def _mover_etapa(self, i, d):
        def f(e):
            e[i], e[i + d] = e[i + d], e[i]
        self._alterar(f)

    def _remover_etapa(self, i):
        self._colher()
        etapa = self.m["etapas"][i]
        tem_conteudo = any(
            p.get("texto") or p.get("imagens") for p in etapa.get("passos") or []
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
        self._alterar(lambda e: e[i]["passos"].append({"texto": ""}))

    def _mover_passo(self, i, j, d):
        def f(e):
            p = e[i]["passos"]
            p[j], p[j + d] = p[j + d], p[j]
        self._alterar(f)

    def _remover_passo(self, i, j):
        self._colher()
        passo = self.m["etapas"][i]["passos"][j]
        if (passo.get("texto") or passo.get("imagens")) and not messagebox.askyesno(
            "Remover passo", "Remover este passo?", parent=self.win,
        ):
            return
        self._alterar(lambda e: e[i]["passos"].pop(j))

    def _nova_query(self, i, j):
        def f(e):
            e[i]["passos"][j]["_com_query"] = True
        self._alterar(f)

    def _remover_query(self, i, j):
        self._colher()
        passo = self.m["etapas"][i]["passos"][j]

        if str(passo.get("query") or "").strip() and not messagebox.askyesno(
            "Remover query", "Remover a query deste passo?", parent=self.win,
        ):
            return

        def f(e):
            e[i]["passos"][j]["query"] = ""
            e[i]["passos"][j]["_com_query"] = False
        self._alterar(f)

    def _remover_imagem(self, i, j, k):
        self._alterar(lambda e: e[i]["passos"][j]["imagens"].pop(k))

    def _adicionar_imagem(self, i, j, imagem):
        try:
            nome = salvar_imagem(self.pasta, imagem)
        except Exception:
            logger.exception("Erro ao salvar print do manual.")
            messagebox.showerror(
                "Print", "Não consegui salvar a imagem.", parent=self.win,
            )
            return

        self._alterar(
            lambda e: e[i]["passos"][j].setdefault("imagens", []).append(nome)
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
