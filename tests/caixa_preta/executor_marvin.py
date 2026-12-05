"""
Executor dos testes de caixa-preta.

Abre o MARVIN de verdade (Tk real) num processo separado, com uma
pasta de usuario falsa (HOME/USERPROFILE/APPDATA temporarios), faz o
que um usuario faria (clicar, abrir janelas, mexer nos controles,
salvar) e grava o que ficou VISIVEL num JSON: janelas abertas, onde
estao, textos, o tamanho do desenho na tela, o config.json salvo.

Uso (chamado pelos testes):
    python executor_marvin.py <cenario> <saida.json> '<parametros json>'

Seguranca: nada aqui toca no PC de verdade. Extensoes (Telegram,
GOE...) e o atalho global ficam desligados, e a "Iniciar com o
Windows" e trocada por uma versao que nao grava nada.
"""

import json
import os
import sys
import time
import traceback
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))

# Cobertura tambem dentro deste processo (pytest --cov com
# COVERAGE_PROCESS_START apontando para o .coveragerc).
if os.environ.get("COVERAGE_PROCESS_START"):
    try:
        import coverage

        coverage.process_startup()
    except Exception:
        pass

COR_CHAVE = (1, 2, 3)  # TK = "#010203", fundo transparente do MARVIN


# ------------------------------------------------------------------
# Preparacao (antes de importar o MARVIN: ele le o HOME ao importar)
# ------------------------------------------------------------------

def _preparar_ambiente():
    home = Path(os.environ["HOME"])
    assert "marvin_teste" in str(home), "HOME de teste obrigatorio"
    (home / ".marvin").mkdir(parents=True, exist_ok=True)


_preparar_ambiente()

import tkinter as tk  # noqa: E402

import marvin.main as M  # noqa: E402
from marvin.ui import interaction_panel as P  # noqa: E402
from marvin.ui import settings as S  # noqa: E402
from marvin.ui import trocar_skin as SK  # noqa: E402

# Nada de extensoes, atalho global ou pasta Inicializar.
M.carregar_extensoes = lambda companion: []


class _AtalhoDesligado:
    registrado = False
    atalho = ""

    def __init__(self, *a, **k):
        pass

    def start(self):
        return False

    def stop(self):
        pass

    def __getattr__(self, nome):
        return lambda *a, **k: None


M.GlobalHotkey = _AtalhoDesligado
M._set_startup_enabled = lambda enabled: True
M._startup_enabled = lambda: False
S.messagebox.showwarning = lambda *a, **k: None
S.messagebox.showerror = lambda *a, **k: None

# Guarda as janelas criadas, so para conseguir acha-las na tela.
PAINEIS, CONFIGS, SKINS = [], [], []


def _registrar(classe, lista):
    original = classe.__init__

    def init(self, *a, **k):
        lista.append(self)
        original(self, *a, **k)

    classe.__init__ = init


_registrar(P.InteractionPanel, PAINEIS)
_registrar(S.SettingsWindow, CONFIGS)
_registrar(SK.TrocarSkinWindow, SKINS)


# ------------------------------------------------------------------
# Ferramentas de "usuario"
# ------------------------------------------------------------------

class Usuario:
    def __init__(self, app):
        self.app = app
        self.root = app.root

    # tempo passando com a interface viva
    def esperar(self, ms):
        fim = time.monotonic() + ms / 1000.0
        while time.monotonic() < fim:
            self.root.update()
            time.sleep(0.01)

    # --- o que esta na tela ---------------------------------------

    def tela(self):
        return [self.root.winfo_screenwidth(), self.root.winfo_screenheight()]

    @staticmethod
    def geo(win):
        win.update_idletasks()
        return [win.winfo_rootx(), win.winfo_rooty(),
                win.winfo_width(), win.winfo_height()]

    @staticmethod
    def existe(win):
        try:
            return bool(win.winfo_exists()) and bool(win.winfo_ismapped())
        except tk.TclError:
            return False

    def desenho_na_tela(self):
        """Caixa (x0, y0, x1, y1) do que o MARVIN desenhou (sem balao)."""
        from PIL import ImageGrab

        self.app.bubble = ""
        self.esperar(250)
        # A "area de toque" das skins de imagem e uma janela quase
        # invisivel no Windows (alpha 0.01); no X11 sem compositor ela
        # aparece preta e esconderia o desenho na foto da tela.
        toque = getattr(self.app, "_toque_win", None)
        if toque is not None and sys.platform != "win32":
            toque.withdraw()
            self.root.update()
        x, y, w, h = self.geo(self.root)
        img = ImageGrab.grab(bbox=(x, y, x + w, y + h)).convert("RGB")
        if toque is not None and sys.platform != "win32":
            self.app._toque_geo = None  # o proximo quadro mostra de novo
        px = img.load()
        xs, ys = [], []
        for j in range(img.height):
            for i in range(img.width):
                r, g, b = px[i, j]
                if abs(r - COR_CHAVE[0]) + abs(g - COR_CHAVE[1]) + abs(b - COR_CHAVE[2]) > 30:
                    xs.append(i)
                    ys.append(j)
        if not xs:
            return None
        return [min(xs), min(ys), max(xs) + 1, max(ys) + 1]

    def cor_principal(self):
        """Cor mais comum do desenho (sem fundo e sem contorno preto)."""
        from PIL import ImageGrab

        self.app.bubble = ""
        self.esperar(250)
        toque = getattr(self.app, "_toque_win", None)
        if toque is not None and sys.platform != "win32":
            toque.withdraw()
            self.root.update()
        x, y, w, h = self.geo(self.root)
        img = ImageGrab.grab(bbox=(x, y, x + w, y + h)).convert("RGB")
        contagem = {}
        for cor in img.getdata():
            if sum(abs(a - b) for a, b in zip(cor, COR_CHAVE)) <= 30 or sum(cor) < 60:
                continue
            contagem[cor] = contagem.get(cor, 0) + 1
        if toque is not None and sys.platform != "win32":
            self.app._toque_geo = None
        return list(max(contagem, key=contagem.get)) if contagem else None

    def textos(self, widget):
        """Todos os textos visiveis dentro de uma janela."""
        achados = []

        def andar(w):
            for filho in w.winfo_children():
                try:
                    t = filho.cget("text")
                    if t:
                        achados.append(str(t))
                except (tk.TclError, ValueError, AttributeError):
                    pass
                andar(filho)

        andar(widget)
        return achados

    def achar(self, janela, texto, classe=None):
        """Widget com esse texto (ex.: um botao)."""
        def andar(w):
            for filho in w.winfo_children():
                try:
                    if filho.cget("text") == texto and (
                        classe is None or type(filho).__name__ == classe
                    ):
                        return filho
                except (tk.TclError, ValueError, AttributeError):
                    pass
                r = andar(filho)
                if r is not None:
                    return r
            return None

        return andar(janela)

    def clicar(self, botao):
        # CTkCheckBox nao tem invoke(): o clique nele e toggle().
        if hasattr(botao, "invoke"):
            botao.invoke()
        else:
            botao.toggle()
        self.esperar(400)

    # --- acoes ----------------------------------------------------

    def clique_direito_no_marvin(self):
        cv = self.app.cv
        x = self.app.W // 2
        y = self.app.H - 40
        cv.event_generate(
            "<Button-3>", x=x, y=y,
            rootx=self.root.winfo_rootx() + x,
            rooty=self.root.winfo_rooty() + y,
        )
        self.esperar(700)

    def clique_esquerdo_no_marvin(self):
        cv = self.app.cv
        x = self.app.W // 2
        y = self.app.H - 40
        kw = dict(x=x, y=y, rootx=self.root.winfo_rootx() + x,
                  rooty=self.root.winfo_rooty() + y)
        cv.event_generate("<ButtonPress-1>", **kw)
        cv.event_generate("<ButtonRelease-1>", **kw)
        self.esperar(700)

    def abrir_configuracoes(self):
        # Mesmo caminho do item "Configuracoes" do menu.
        self.app._tray_settings()
        self.esperar(1200)
        return CONFIGS[-1]

    def trocar_skin_pela_tela(self, nome_alvo):
        cfg = CONFIGS[-1]
        self.clicar(self.achar(cfg.win, "Trocar skin"))
        janela = SKINS[-1]
        for _ in range(len(janela.skins) + 1):
            if janela.nome.cget("text") == nome_alvo:
                break
            janela.win.event_generate("<Right>")
            self.esperar(150)
        assert janela.nome.cget("text") == nome_alvo, janela.nome.cget("text")
        self.clicar(janela.btn_usar)
        self.esperar(800)
        return janela

    def mudar_tamanho(self, cfg, valor):
        if not cfg.v_edit_size.get():
            self.clicar(cfg.edit_size_check)
        slider = cfg.size_normal_slider
        slider.set(valor)
        slider._command(valor)  # mesmo efeito de arrastar e soltar
        self.esperar(300)

    def mudar_opacidade(self, cfg, valor):
        if not cfg.v_edit_size.get():
            self.clicar(cfg.edit_size_check)
        slider = cfg.opacity_slider
        slider.set(valor)
        slider._command(valor)
        self.esperar(300)

    def salvar(self, cfg):
        self.clicar(self.achar(cfg.win, "Salvar alterações"))
        self.esperar(900)

    def config_salvo(self):
        caminho = Path(os.environ["HOME"]) / ".marvin" / "config.json"
        return json.loads(caminho.read_text("utf-8"))

    def titulo_do_tamanho(self, cfg):
        return cfg.size_normal_slider.titulo_label.cget("text")


# ------------------------------------------------------------------
# Cenarios
# ------------------------------------------------------------------

def cenario_inicio(u, p):
    u.esperar(2500)
    return {
        "tela": u.tela(),
        "root": u.geo(u.root),
        "root_visivel": bool(u.root.winfo_viewable()),
        "desenho": u.desenho_na_tela(),
        "skin_em_uso": str(M.cfg.get("skin", "marvin")),
    }


def cenario_painel(u, p):
    u.esperar(1500)
    resultado = {"tela": u.tela(), "root": u.geo(u.root)}

    u.clique_esquerdo_no_marvin()
    resultado["paineis_apos_clique_esquerdo"] = sum(u.existe(x.win) for x in PAINEIS)

    u.clique_direito_no_marvin()
    abertos = [x for x in PAINEIS if u.existe(x.win)]
    resultado["paineis_abertos"] = len(abertos)
    if abertos:
        painel = abertos[-1]
        resultado["painel"] = u.geo(painel.win)
        resultado["textos_painel"] = u.textos(painel.win)

    # segundo clique direito com o painel aberto: nao abre outro
    u.clique_direito_no_marvin()
    resultado["paineis_apos_2_cliques"] = sum(u.existe(x.win) for x in PAINEIS)

    resultado["area_util"] = list(_area_util(u))
    return resultado


def _area_util(u):
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        r = wintypes.RECT()
        ctypes.windll.user32.SystemParametersInfoW(48, 0, ctypes.byref(r), 0)
        return r.left, r.top, r.right, r.bottom
    w, h = u.tela()
    return 0, 0, w, h


def cenario_skins(u, p):
    u.esperar(1500)
    r = {}
    r["desenho_inicial"] = u.desenho_na_tela()
    cfg = u.abrir_configuracoes()
    r["titulo_inicial"] = u.titulo_do_tamanho(cfg)
    r["em_uso_inicial"] = cfg.skin_nome.cget("text")

    janela = u.trocar_skin_pela_tela(p["alvo"])
    r["lista"] = [nome for _sid, nome in janela.skins]
    r["janela_skins_aberta"] = u.existe(janela.win)
    r["titulo_depois"] = u.titulo_do_tamanho(cfg)
    r["em_uso_depois"] = cfg.skin_nome.cget("text")
    r["config_skin"] = u.config_salvo().get("skin")
    r["compacto_visivel_nas_config"] = bool(cfg.size_compact_bloco.winfo_ismapped())

    # Reabrir: a skin em uso aparece com o botao "Em uso" desligado;
    # Enter nela so fecha a janela.
    u.clicar(u.achar(cfg.win, "Trocar skin"))
    j2 = SKINS[-1]
    r["botao_na_skin_em_uso"] = [j2.btn_usar.cget("text"), str(j2.btn_usar.cget("state"))]
    j2.win.event_generate("<Return>")
    u.esperar(300)
    r["janela_fecha_mesmo_skin_em_uso"] = not u.existe(j2.win)

    # Esc tambem fecha
    u.clicar(u.achar(cfg.win, "Trocar skin"))
    j3 = SKINS[-1]
    j3.win.event_generate("<Escape>")
    u.esperar(300)
    r["esc_fecha"] = not u.existe(j3.win)

    # Configuracoes continuam funcionando depois da troca
    u.salvar(cfg)
    r["config_fechou_ao_salvar"] = not u.existe(cfg.win)
    r["desenho_depois"] = u.desenho_na_tela()
    r["config_skin_depois_de_salvar"] = u.config_salvo().get("skin")
    r["vivo"] = bool(u.root.winfo_exists())
    return r


def cenario_tamanhos(u, p):
    u.esperar(1500)
    medidas = []
    for pct in p["percentuais"]:
        cfg = u.abrir_configuracoes()
        u.mudar_tamanho(cfg, pct)
        u.salvar(cfg)
        medidas.append({
            "pct": pct,
            "desenho": u.desenho_na_tela(),
            "salvo": u.config_salvo().get("tamanho_normal"),
        })
    return {"medidas": medidas, "skin": u.config_salvo().get("skin")}


def cenario_alterar_e_salvar(u, p):
    u.esperar(1500)
    cfg = u.abrir_configuracoes()
    if p.get("skin"):
        u.trocar_skin_pela_tela(p["skin"])
    if p.get("tamanho"):
        u.mudar_tamanho(cfg, p["tamanho"])
    if p.get("opacidade") is not None:
        u.mudar_opacidade(cfg, p["opacidade"])
    u.salvar(cfg)
    return {
        "config": u.config_salvo(),
        "alpha": float(u.root.attributes("-alpha")),
        "desenho": u.desenho_na_tela(),
    }


def cenario_estado(u, p):
    """So abre e conta como esta (usado depois de reabrir)."""
    u.esperar(2000)
    desenho = u.desenho_na_tela()  # antes de abrir outra janela por cima
    cfg = u.abrir_configuracoes()
    r = {
        "alpha": float(u.root.attributes("-alpha")),
        "desenho": desenho,
        "titulo": u.titulo_do_tamanho(cfg),
        "valor_slider": int(cfg.v_size_normal.get()),
        "opacidade_slider": round(float(cfg.v_op.get()), 2),
        "em_uso": cfg.skin_nome.cget("text"),
        "root": u.geo(u.root),
        "tela": u.tela(),
    }
    cfg._fechar_janela()
    u.esperar(300)
    return r


def cenario_fechar_sem_salvar(u, p):
    u.esperar(1500)
    antes = float(u.root.attributes("-alpha"))
    cfg = u.abrir_configuracoes()
    u.mudar_opacidade(cfg, 0.5)
    durante = float(u.root.attributes("-alpha"))
    u.mudar_tamanho(cfg, 60)
    cfg.win.event_generate("<Escape>")
    u.esperar(600)
    return {
        "antes": antes,
        "durante": durante,
        "depois": float(u.root.attributes("-alpha")),
        "janela_fechou": not u.existe(cfg.win),
        "config": u.config_salvo() if (Path(os.environ["HOME"]) / ".marvin" / "config.json").exists() else {},
    }


def cenario_modo_compacto(u, p):
    u.esperar(1500)
    u.app._toggle_np()
    u.esperar(800)
    return {
        "compacto_ativo": bool(getattr(u.app, "_compact_mode", False)),
        "tem_compacto": bool(u.app._tem_compacto()),
        "vivo": bool(u.root.winfo_exists()),
    }


def cenario_estados(u, p):
    """Cada estado do personagem: o que aparece na tela."""
    app = u.app
    u.esperar(1500)
    r = {}

    def foto(nome):
        r[nome] = {"desenho": u.desenho_na_tela(), "cor": u.cor_principal()}

    app.state = "idle"
    u.esperar(400)
    foto("idle")

    app.set_reading(True)           # como o manual faz ao abrir
    u.esperar(500)
    foto("lendo")
    app.set_reading(False)
    u.esperar(400)

    app.say("Feito!", "happy", 60000)
    u.esperar(400)
    foto("feliz")

    app.state = "idle"
    app.bubble = ""
    u.esperar(400)
    foto("idle_de_novo")

    # piscar: idle/02 aparece de vez em quando
    renderer = app._sprite_renderer
    r["quadros_idle"] = len(renderer.idle_frames)
    r["quadros_bocejo"] = len(renderer.yawn_frames)
    r["quadros_alerta"] = len(renderer.alert_frames)
    r["quadros_leitura"] = len(renderer.reading_frames)
    r["quadros_compacto"] = len(renderer.compact_frames)

    app._toggle_np()
    u.esperar(800)
    r["compacto_ativo"] = bool(app._compact_mode)
    foto("compacto")
    r["janela_compacta"] = u.geo(u.root)
    app._toggle_np()
    u.esperar(800)
    r["voltou_do_compacto"] = not bool(app._compact_mode)
    r["janela_normal"] = u.geo(u.root)
    return r


CENARIOS = {
    "estados": cenario_estados,
    "inicio": cenario_inicio,
    "painel": cenario_painel,
    "skins": cenario_skins,
    "tamanhos": cenario_tamanhos,
    "alterar_e_salvar": cenario_alterar_e_salvar,
    "estado": cenario_estado,
    "fechar_sem_salvar": cenario_fechar_sem_salvar,
    "modo_compacto": cenario_modo_compacto,
}


def main():
    nome, saida = sys.argv[1], sys.argv[2]
    params = json.loads(sys.argv[3]) if len(sys.argv) > 3 else {}

    erros_tk = []
    resultado = {"cenario": nome}

    try:
        app = M.MarvinCompanion()
        app.root.report_callback_exception = (
            lambda exc, val, tb: erros_tk.append(
                "".join(traceback.format_exception(exc, val, tb))
            )
        )
        u = Usuario(app)
        u.app_cfg = lambda: M.cfg
        resultado.update(CENARIOS[nome](u, params))
        resultado["ok"] = True
    except Exception:
        resultado["ok"] = False
        resultado["excecao"] = traceback.format_exc()
    finally:
        resultado["erros_na_interface"] = erros_tk
        try:
            app._on_close()
        except Exception:
            pass

    log = Path(os.environ["HOME"]) / ".marvin" / "logs" / "marvin.log"
    try:
        texto = log.read_text("utf-8", errors="replace")
        resultado["log_erros"] = [
            linha for linha in texto.splitlines()
            if "| ERROR |" in linha or "| CRITICAL |" in linha
        ]
    except OSError:
        resultado["log_erros"] = []

    Path(saida).write_text(json.dumps(resultado, ensure_ascii=False, indent=1), "utf-8")


if __name__ == "__main__":
    main()
