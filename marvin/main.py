import logging
import tkinter as tk
import customtkinter as ctk
import time, datetime, sys, os
from tkinter import messagebox
from pathlib import Path

# ============================================================
# WIN32
# ============================================================

ctypes = None
wintypes = None
MONITORINFO = None

if sys.platform == "win32":
    try:
        import ctypes
        from ctypes import wintypes

    except ImportError:
        pass

    else:
        class MONITORINFO(ctypes.Structure):
            _fields_ = [
                ("cbSize", wintypes.DWORD),
                ("rcMonitor", wintypes.RECT),
                ("rcWork", wintypes.RECT),
                ("dwFlags", wintypes.DWORD),
            ]

from .config import load_cfg, save_cfg
from .theme import atualizar_paleta, get_palette, get_modern_palette
from .logging_config import configure_logging

from .notifications import NotificationManager
from .extension_loader import carregar_extensoes
from .ui.window_position import areas_dos_monitores, posicao_visivel
from .lifecycle import LifecycleController
from .tray import TrayController
from .personagem.compact_mode import CompactModeController
from .personagem.sprite_renderer import SpriteRenderer
from .personagem.bubble import BubbleRenderer
from .personagem.mouse_interaction import MouseInteractionController
from .personagem.interaction_actions import InteractionActionController
from .skins import catalogo as catalogo_de_skins
from .skins.carregador import SpriteLoader
from .reminders import ReminderQueue, ReminderService
from .routine import RoutineController
from .checklist import abrir_checklist
from .ui.home import abrir_home
from .ui.settings import SettingsWindow as SettingsWindowUI
from .ui.snooze import SnoozeWindow
from .ui.interaction_panel import InteractionPanel as InteractionPanelUI
from .ui.waiting_phrases import WaitingPhrasesWindow as WaitingPhrasesWindowUI
from .ui.edit_task import EditTaskWindow as EditTaskWindowUI
from .ui.new_task import NewTaskWindow as NewTaskWindowUI
from .ui.task_list import TaskWindow as TaskWindowUI
from .ui.quick_capture import QuickCaptureWindow as QuickCaptureWindowUI
from .hotkey import GlobalHotkey
from .away import AwayMonitor, montar_resumo
from .ui.away_summary import AwaySummaryWindow
from .checklist import listar_hoje as checklist_hoje

from marvin.database import (
    DB_F,
    db_listar,
    db_listar_com_prioridade,
    db_criar,
    db_concluir,
    db_desconcluir,
    db_excluir,
    db_alterar,
    db_obter,
    db_marcar_lembrado,
    db_reset_lembrado,
    db_reset_lembrado_recorrentes,
    db_obter_linha,
    db_listar_lembretes,
    db_normalizar_recorrentes,
    db_adiar,
    db_streak_hoje,
    db_limpar_antigas,
)



# CONFIGURAÇÃO

configure_logging()

logger = logging.getLogger(
    "marvin.main"
)


cfg = load_cfg()


#  SOM NATIVO


def _beep():
    try:
        if sys.platform == "win32":
            import winsound
            winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
        else:
            print("\a", end="", flush=True)
    except Exception:
        pass


#  INICIALIZACAO COM O WINDOWS


def _startup_file():
    """
    Retorna o arquivo usado para iniciar
    o MARVIN automaticamente com o Windows.
    """
    if sys.platform != "win32":
        return None

    appdata = os.environ.get("APPDATA")

    if not appdata:
        return None

    return (
        Path(appdata)
        / "Microsoft"
        / "Windows"
        / "Start Menu"
        / "Programs"
        / "Startup"
        / "MARVIN.cmd"
    )


def _startup_enabled():
    arquivo = _startup_file()

    return bool(
        arquivo
        and arquivo.exists()
    )


def _gravar_inicializacao(arquivo, conteudo):
    """
    So grava o MARVIN.cmd na pasta Inicializar se ele mudou.

    Antivirus/seguranca corporativa costumam encerrar na hora o
    programa que escreve na pasta Inicializar do Windows (parece
    virus se instalando). Antes, todo "Salvar alteracoes" regravava
    o arquivo e o MARVIN era derrubado sem nenhuma mensagem.
    """
    try:
        if arquivo.exists() and arquivo.read_text(encoding="utf-8") == conteudo:
            return
    except Exception:
        pass

    logger.info("Gravando inicializacao com o Windows: %s", arquivo)

    arquivo.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    arquivo.write_text(
        conteudo,
        encoding="utf-8"
    )


def _set_startup_enabled(enabled):
    """
    Cria ou remove o atalho de inicializacao
    automatica do MARVIN.
    """
    arquivo = _startup_file()

    if arquivo is None:
        return False

    try:
        if enabled and getattr(sys, "frozen", False):
            # Rodando pelo MARVIN.exe instalado:
            # inicia o proprio executavel.
            exe = Path(sys.executable)

            conteudo = (
                "@echo off\n"
                f'cd /d "{exe.parent}"\n'
                f'start "" "{exe}"\n'
            )

            _gravar_inicializacao(arquivo, conteudo)

        elif enabled:
            # Estrutura:
            # projeto/
            #   marvin/
            #       main.py
            projeto = (
                Path(__file__)
                .resolve()
                .parent
                .parent
            )

            python_exe = Path(sys.executable)

            # Usa pythonw para nao abrir o terminal
            # quando o Windows iniciar o MARVIN.
            pythonw = python_exe.with_name(
                "pythonw.exe"
            )

            if not pythonw.exists():
                pythonw = python_exe

            conteudo = (
                "@echo off\n"
                f'cd /d "{projeto}"\n'
                f'start "" "{pythonw}" -m marvin.main\n'
            )

            _gravar_inicializacao(arquivo, conteudo)

        else:
            if arquivo.exists():
                arquivo.unlink()

        return True

    except Exception:
        logger.exception(
            "Erro ao configurar inicio com Windows."
        )
        return False


#  PALETA

TK = "#010203"  # cor de transparencia Windows

C = get_palette(
    cfg.get(
        "tema",
        "escuro"
    )
)


#  FRASES IDLE

_IDLE_MSGS = [
    
    "Clique com botao direito para o menu.",
  
    
]

IDLE_FREQUENCY_OPTIONS = {
    "Nunca": 0,
    "1 minuto": 60,
    "5 minutos": 300,
    "15 minutos": 900,
    "30 minutos": 1800,
}


def _idle_frequency_label(seconds):
    try:
        seconds = int(seconds)
    except (TypeError, ValueError):
        seconds = 300

    for label, value in (
        IDLE_FREQUENCY_OPTIONS.items()
    ):
        if value == seconds:
            return label

    return "5 minutos"


def _frases_idle_ativas():
    """
    Retorna as frases personalizadas do MARVIN.
    Se nao houver nenhuma valida, usa as frases padrao.
    """
    frases = cfg.get("frases_idle", [])

    if isinstance(frases, list):
        frases = [
            str(frase).strip()
            for frase in frases
            if str(frase).strip()
        ]

    if frases:
        return frases

    return _IDLE_MSGS


def _frase_saudacao(n):
    hora = datetime.datetime.now().hour
    saud = "Bom dia" if hora < 12 else ("Boa tarde" if hora < 18 else "Boa noite")
    if n:
        return f"{saud}! {n} tarefa(s) pendente(s)."
    return f"{saud}! Sem tarefas pendentes."

#  HELPERS DE UI

REPEAT_OPTS = ["Nunca", "Todo dia", "Toda semana",
               "Seg/Qua/Sex", "Seg a Sex", "Fins de semana"]

PRIORITY_OPTS = [
    "Nenhuma",
    "Baixa",
    "Normal",
    "Alta",
]


def _make_win(parent, title, w, h, resizable=False):
    win = tk.Toplevel(parent)
    win.title(f"Marvin - {title}")
    win.configure(bg=C["win_bg"])
    win.geometry(f"{w}x{h}")
    win.attributes("-topmost", True)
    win.resizable(resizable, resizable)
    return win


def _position_near_marvin(win, companion):
    """Posiciona uma janela no mesmo monitor e perto do MARVIN."""

    root = companion.root

    win.update_idletasks()

    ww = win.winfo_width()
    wh = win.winfo_height()

    rx = root.winfo_x()
    ry = root.winfo_y()
    rw = companion.W
    rh = companion.H

    # Fallback para monitor principal
    mon_left = 0
    mon_top = 0
    mon_right = root.winfo_screenwidth()
    mon_bottom = root.winfo_screenheight()

    if sys.platform == "win32":
        try:


            user32 = ctypes.windll.user32

            monitor = user32.MonitorFromWindow(
                root.winfo_id(),
                2
            )

            info = MONITORINFO()
            info.cbSize = ctypes.sizeof(MONITORINFO)

            if user32.GetMonitorInfoW(
                monitor,
                ctypes.byref(info)
            ):
                mon_left = info.rcWork.left
                mon_top = info.rcWork.top
                mon_right = info.rcWork.right
                mon_bottom = info.rcWork.bottom

        except Exception:
            pass

    gap = 12

    # Tenta abrir do lado esquerdo
    if rx - ww - gap >= mon_left:
        px = rx - ww - gap

    # Senao abre do lado direito
    elif rx + rw + gap + ww <= mon_right:
        px = rx + rw + gap

    # Ultimo recurso: mantem dentro do monitor
    else:
        px = max(
            mon_left,
            min(
                rx + rw + gap,
                mon_right - ww
            )
        )

    # Centraliza verticalmente em relacao ao MARVIN
    py = ry + (rh - wh) // 2

    py = max(
        mon_top,
        min(
            py,
            mon_bottom - wh
        )
    )

    win.geometry(
        f"+{px}+{py}"
    )

def _header(win, title):
    hf = tk.Frame(win, bg=C["panel"], height=42)
    hf.pack(fill="x")
    hf.pack_propagate(False)
    tk.Label(hf, text=f"  {title}", bg=C["panel"], fg=C["accent"],
              font=("Consolas", 10, "bold")).pack(side="left", padx=10, pady=10)
    tk.Button(hf, text=" x ", bg=C["panel"], fg=C["dim"], bd=0,
               font=("Consolas", 10), cursor="hand2",
               activebackground=C["panel"], activeforeground=C["red"],
               command=win.destroy).pack(side="right", padx=8)
    tk.Frame(win, bg=C["border"], height=1).pack(fill="x")


def _lbl(parent, text):
    tk.Label(parent, text=text, bg=C["win_bg"], fg=C["dim"],
              font=("Consolas", 8, "bold")).pack(anchor="w", pady=(8, 2))


def _entry(parent, var, width=None):
    kw = {"width": width} if width else {}
    e = tk.Entry(parent, textvariable=var,
                  bg=C["panel"], fg=C["text"],
                  insertbackground=C["accent"],
                  font=("Consolas", 9), bd=0, relief="flat", **kw)
    e.pack(fill="x" if not width else None, ipady=6)
    return e


def _option_menu(parent, var):
    opt = tk.OptionMenu(parent, var, *REPEAT_OPTS)
    opt.config(bg=C["panel"], fg=C["text"],
                activebackground=C["border"],
                activeforeground=C["text"],
                font=("Consolas", 9),
                highlightthickness=0, bd=0)
    opt["menu"].config(bg=C["panel"], fg=C["text"],
                        activebackground=C["border"],
                        activeforeground=C["text"],
                        font=("Consolas", 9))
    opt.pack(fill="x", ipady=4)
    return opt


def _priority_menu(parent, var):
    opt = tk.OptionMenu(
        parent,
        var,
        *PRIORITY_OPTS
    )

    opt.config(
        bg=C["panel"],
        fg=C["text"],
        activebackground=C["border"],
        activeforeground=C["text"],
        font=("Consolas", 9),
        highlightthickness=0,
        bd=0
    )

    opt["menu"].config(
        bg=C["panel"],
        fg=C["text"],
        activebackground=C["border"],
        activeforeground=C["text"],
        font=("Consolas", 9)
    )

    opt.pack(
        fill="x",
        ipady=4
    )

    return opt


def _validate_date(s):
    try:
        return datetime.datetime.strptime(s.strip(), "%d/%m/%Y").strftime("%Y-%m-%d")
    except ValueError:
        return None


def _validate_time(s):
    try:
        datetime.datetime.strptime(s.strip(), "%H:%M")
        return s.strip()
    except ValueError:
        return None

def _bind_auto_time(entry, var):
    """
    Formata horario enquanto o usuario digita.

    Exemplos:
        14 + 40 -> 14:40
        1830    -> 18:30

    Mantem o cursor no final para evitar
    14:40 virar 14:04.
    """

    controle = {
        "alterando": False
    }

    def formatar(event=None):
        if controle["alterando"]:
            return

        atual = var.get()

        digitos = "".join(
            ch
            for ch in atual
            if ch.isdigit()
        )[:4]

        if len(digitos) <= 2:
            novo = digitos
        else:
            novo = (
                digitos[:2]
                + ":"
                + digitos[2:]
            )

        if novo != atual:
            controle["alterando"] = True

            try:
                var.set(novo)
            finally:
                controle["alterando"] = False

        # O ponto principal da correcao:
        # depois da formatacao, mantem o cursor
        # depois do ultimo caractere.
        try:
            entry.icursor("end")
        except Exception:
            pass

    # Formata somente depois da tecla ser processada.
    entry.bind(
        "<KeyRelease>",
        formatar,
        add="+"
    )

    # Tambem funciona ao colar um horario.
    entry.bind(
        "<<Paste>>",
        lambda e: entry.after_idle(
            formatar
        ),
        add="+"
    )

    # Garante formato correto ao sair do campo.
    entry.bind(
        "<FocusOut>",
        formatar,
        add="+"
    )




#  JANELA: NOVA TAREFA

def NewTaskWindow(
    parent,
    companion,
    prefill="",
):
    """
    Abre a janela de nova tarefa
    implementada em marvin.ui.new_task.
    """
    return NewTaskWindowUI(
        parent,
        companion,
        prefill,
        config=cfg,
        palette_factory=get_modern_palette,
        positioner=_position_near_marvin,
        repeat_options=REPEAT_OPTS,
        bind_auto_time=_bind_auto_time,
        validate_date=_validate_date,
        validate_time=_validate_time,
        db_create=db_criar,
    )


#  JANELA: CAPTURA RAPIDA

def QuickCaptureWindow(
    parent,
    companion,
):
    """
    Abre a captura rapida (uma instancia por vez).
    Se ja estiver aberta, apenas traz para frente.
    """
    atual = getattr(
        companion,
        "_quick_capture_window",
        None,
    )

    if atual is not None and atual.existe():
        atual.focar()
        return atual

    janela = QuickCaptureWindowUI(
        parent,
        companion,
        config=cfg,
        palette_factory=get_modern_palette,
        db_create=db_criar,
    )

    companion._quick_capture_window = janela

    return janela


#  JANELA: LISTA DE TAREFAS

def TaskWindow(
    parent,
    companion,
):
    """
    Abre a lista de tarefas implementada
    em marvin.ui.task_list.
    """
    return TaskWindowUI(
        parent,
        companion,
        config=cfg,
        palette_factory=get_modern_palette,
        positioner=_position_near_marvin,
        new_task_factory=NewTaskWindow,
        edit_task_factory=EditTaskWindow,
        db_list_prioritized=(
            db_listar_com_prioridade
        ),
        db_list=db_listar,
        db_complete=db_concluir,
        db_uncomplete=db_desconcluir,
        db_delete=db_excluir,
    )


def EditTaskWindow(
    parent,
    companion,
    tid,
    callback,
):
    """
    Abre a janela de edicao de tarefa
    implementada em marvin.ui.edit_task.
    """
    return EditTaskWindowUI(
        parent,
        companion,
        tid,
        callback,
        config=cfg,
        positioner=_position_near_marvin,
        repeat_options=REPEAT_OPTS,
        priority_options=PRIORITY_OPTS,
        bind_auto_time=_bind_auto_time,
        validate_time=_validate_time,
        validate_date=_validate_date,
        db_get=db_obter,
        db_update=db_alterar,
    )


#  JANELA: FRASES DE ESPERA

def WaitingPhrasesWindow(
    parent,
    companion,
):
    """
    Abre a janela de frases de espera
    implementada em marvin.ui.waiting_phrases.
    """
    return WaitingPhrasesWindowUI(
        parent,
        companion,
        config=cfg,
        positioner=_position_near_marvin,
        save_config=save_cfg,
    )


#  JANELA: CONFIGURACOES

def SettingsWindow(
    parent,
    companion,
):
    """
    Abre a janela de configuracoes implementada
    em marvin.ui.settings.
    """
    return SettingsWindowUI(
        parent,
        companion,
        config=cfg,
        positioner=_position_near_marvin,
        startup_enabled=_startup_enabled,
        set_startup_enabled=(
            _set_startup_enabled
        ),
        idle_frequency_options=(
            IDLE_FREQUENCY_OPTIONS
        ),
        idle_frequency_label=(
            _idle_frequency_label
        ),
        idle_msgs=_IDLE_MSGS,
        waiting_phrases_factory=(
            WaitingPhrasesWindow
        ),
        db_path=DB_F,
        db_cleaner=db_limpar_antigas,
    )


#  JANELA: PAINEL DE INTERACAO

def InteractionPanel(
    root,
    companion,
    mode="idle",
):
    """
    Abre o painel de interacao implementado
    em marvin.ui.interaction_panel.
    """
    return InteractionPanelUI(
        root,
        companion,
        mode=mode,
        settings_factory=SettingsWindow,
        task_factory=TaskWindow,
        new_task_factory=NewTaskWindow,
        snooze_factory=SnoozeWindow,
    )


#  JANELA: ADIAR TAREFA
#  Implementacao em marvin.ui.snooze.


class MarvinCompanion:

    # ========================================================
    # TIMINGS
    # ========================================================

    REMINDER_POLL_SECONDS = 1.0
    RECURRENT_REMINDER_RESET_MS = 95_000

    BLINK_MIN_SECONDS = 3.0
    BLINK_MAX_SECONDS = 6.0

    YAWN_MIN_SECONDS = 45.0
    YAWN_MAX_SECONDS = 90.0

    ALERT_FRAME_SECONDS = 0.18
    COMPACT_FRAME_SECONDS = 0.35

    ANIMATION_TICK_MS = 50
    W, H = 180, 260

    COMPACT_W = 100
    COMPACT_H = 80

    # Tempo total desde que o lembrete apareceu.
    # 1min -> imagem 01
    # 1min30 -> imagem 02
    # 2min -> imagem 03
    WAITING_TIMES = (30.0, 32.0, 60.0)

    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Marvin")

        # Erros em cliques e timers do Tk iam so para o console
        # (que nao existe quando o MARVIN roda pelo atalho).
        # Agora ficam registrados no log.
        self.root.report_callback_exception = (
            lambda exc, val, tb: logger.error(
                "Erro nao tratado na interface.",
                exc_info=(exc, val, tb),
            )
        )

        # Diagnostico: se a janela principal for fechada, registra
        # de onde veio (para achar fechamentos "do nada").
        _destruir_original = self.root.destroy

        def _destruir_com_registro():
            import traceback

            logger.info(
                "Janela principal fechada. Origem:\n%s",
                "".join(traceback.format_stack(limit=12)),
            )
            _destruir_original()

        self.root.destroy = _destruir_com_registro

        self._ligar_coleta_na_thread_principal()
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.config(bg=TK)

        try:
            self.root.wm_attributes("-transparentcolor", TK)
        except Exception:
            pass

        try:
            self.root.attributes("-alpha", cfg.get("opacidade", 1.0))
        except Exception:
            pass

        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        saved_x = cfg.get("pos_x")
        saved_y = cfg.get("pos_y")

        # Posicao salva so vale se o MARVIN ainda aparece em algum
        # monitor (resolucao/monitor podem ter mudado).
        sx, sy = posicao_visivel(
            saved_x,
            saved_y,
            self.W,
            self.H,
            areas_dos_monitores(self.root),
            (sw - self.W - 20, sh - self.H - 60),
        )

        if (sx, sy) != (saved_x, saved_y) and saved_x is not None:
            logger.info(
                "Posicao salva (%s, %s) fora da tela; voltando para o canto.",
                saved_x, saved_y,
            )
            cfg["pos_x"], cfg["pos_y"] = sx, sy

        self.root.geometry(f"{self.W}x{self.H}+{sx}+{sy}")

        self.cv = tk.Canvas(self.root, width=self.W, height=self.H,
                             bg=TK, highlightthickness=0)
        self.cv.pack()

        # Balao de fala e botoes interativos.
        self._bubble_renderer = BubbleRenderer(
            self.cv,
            palette=C,
            normal_size=(
                self.W,
                self.H,
            ),
        )

        # Ids antigos de skin no config ("gato", "Pedro"...) viram
        # os ids novos (pastas de assets/skins e .marvin/skins).
        try:
            if catalogo_de_skins.migrar_config(cfg):
                save_cfg(cfg)
                logger.info("Config de skins atualizado: %s", cfg.get("skin"))
        except Exception:
            logger.exception("Erro ao atualizar o config das skins.")

        # Sprites do MARVIN
        self._sprite_loader = SpriteLoader(
            config=cfg,
        )

        self._sprite_renderer = SpriteRenderer(
            self.cv,
            normal_size=(
                self.W,
                self.H,
            ),
            compact_size=(
                self.COMPACT_W,
                self.COMPACT_H,
            ),
            blink_min_seconds=(
                self.BLINK_MIN_SECONDS
            ),
            blink_max_seconds=(
                self.BLINK_MAX_SECONDS
            ),
            yawn_min_seconds=(
                self.YAWN_MIN_SECONDS
            ),
            yawn_max_seconds=(
                self.YAWN_MAX_SECONDS
            ),
            alert_frame_seconds=(
                self.ALERT_FRAME_SECONDS
            ),
            compact_frame_seconds=(
                self.COMPACT_FRAME_SECONDS
            ),
        )

        self._reload_sprites()

        # Momento em que o lembrete atual apareceu.
        self._reminder_started_at = None

        # Estagio da reacao ao ignorar o lembrete.
        # 0 = normal
        # 1 = waiting 01
        # 2 = waiting 02
        # 3 = waiting 03
        self._waiting_reaction_stage = 0

        # Layout, posicao e drag do modo compacto.
        self._compact = CompactModeController(
            self.root,
            self.cv,
            config=cfg,
            save_config=save_cfg,
            normal_size=(
                self.W,
                self.H,
            ),
            compact_size=(
                self.COMPACT_W,
                self.COMPACT_H,
            ),
            on_drag_distance=(
                self._on_compact_drag_distance
            ),
        )

        # Estado
        self.t               = 0.0
        self.state           = "thinking"
        self.bubble          = ""
        self.b_timer         = 0

        # Animation lifecycle.
        self._animation_running = False
        self._animation_job = None

        # Monitoramento de lembretes.
        self._reminders = ReminderService(
            self.root,
            list_tasks=db_listar_lembretes,
            on_due=self._enqueue,
            poll_seconds=(
                self.REMINDER_POLL_SECONDS
            ),
        )

        self._bubble_deadline = None

        # Bubble interaction state.
        self._bubble_mode = "normal"
        self._bubble_hover = None

        # Interaction actions.
        self._interaction_actions = (
            InteractionActionController(
                self.root,
                self,
                get_bubble_mode=lambda:
                    self._bubble_mode,
                set_bubble_mode=lambda value:
                    setattr(
                        self,
                        "_bubble_mode",
                        value,
                    ),
                set_bubble_hover=lambda value:
                    setattr(
                        self,
                        "_bubble_hover",
                        value,
                    ),
                reminder_active=lambda:
                    bool(
                        self._reminder_queue
                    ),
                current_reminder=lambda:
                    self.reminded_task,
                complete_task=(
                    self.complete_task
                ),
                next_reminder=(
                    self._next_reminder
                ),
                set_reminder_started_at=lambda value:
                    setattr(
                        self,
                        "_reminder_started_at",
                        value,
                    ),
                set_waiting_stage=lambda value:
                    setattr(
                        self,
                        "_waiting_reaction_stage",
                        value,
                    ),
                snooze_factory=(
                    SnoozeWindow
                ),
                panel_factory=(
                    InteractionPanel
                ),
                db_snooze=db_adiar,
            )
        )

        # Mouse interaction.
        self._mouse = MouseInteractionController(
            self.root,
            self.cv,
            config=cfg,
            save_config=save_cfg,
            compact=self._compact,
            compact_mode=lambda:
                self._compact_mode,
            bubble_button_at=lambda x, y:
                self._bubble_renderer.button_at(
                    x,
                    y,
                    t=self.t,
                    text=self.bubble,
                    mode=self._bubble_mode,
                    sprite_height=(
                        self._sprite_renderer
                        .reminder_frame_height()
                    ),
                ),
            get_hover=lambda:
                self._bubble_hover,
            set_hover=lambda value:
                setattr(
                    self,
                    "_bubble_hover",
                    value,
                ),
            on_button=(
                self._interaction_actions
                .handle_bubble_button
            ),
            on_right_click=(
                self._interaction_actions
                .open_panel
            ),
        )

        # Bandeja do Windows
        self._is_hidden = False

        self._tray = TrayController(
            self.root,
            on_show=self._show_marvin,
            on_new_task=self._tray_new_task,
            on_home=self._open_home,
            on_manual=self._open_manual,
            on_checklist=self._tray_checklist,
            compact_disponivel=self._tem_compacto,
            on_toggle_compact=self._toggle_np,
            compact_enabled=lambda:
                self._compact_enabled,
            on_settings=self._tray_settings,
            on_exit=self._on_close,
            on_quick_capture=self._open_quick_capture,
            quick_capture_hotkey=lambda:
                self._hotkey.atalho,
        )

        # Atalho global para a captura rapida.
        self._hotkey = GlobalHotkey(
            self.root,
            cfg.get(
                "atalho_captura",
                "Ctrl+Alt+M",
            ),
            self._open_quick_capture,
        )

        # "Enquanto voce estava fora"
        self._away = AwayMonitor(
            self.root,
            on_return=self._on_return_from_away,
            enabled=lambda:
                bool(cfg.get("resumo_ausencia", True)),
            limite_segundos=(
                max(1, int(cfg.get("ausencia_minutos", 10))) * 60
            ),
        )
        
        

        # Rotina diaria e frases idle.
        self._routine = RoutineController(
            self.root,
            config=cfg,
            save_config=save_cfg,
            list_tasks=db_listar,
            streak_today=db_streak_hoje,
            idle_phrases=(
                _frases_idle_ativas
            ),
            greeting_factory=(
                _frase_saudacao
            ),
            say=self.say,
            show_marvin=self._show_marvin,
            reminder_active=lambda:
                bool(
                    self._reminder_queue
                ),
            compact_active=lambda:
                self._compact_mode,
            expand_compact=(
                self._expand_compact_for_reminder
            ),
            can_idle_speak=lambda:
                (
                    self.state == "idle"
                    and not self.bubble
                ),
            set_state=lambda value:
                setattr(
                    self,
                    "state",
                    value,
                ),
            set_bubble_mode=lambda value:
                setattr(
                    self,
                    "_bubble_mode",
                    value,
                ),
            set_bubble_hover=lambda value:
                setattr(
                    self,
                    "_bubble_hover",
                    value,
                ),
        )

        # Eventos
        self._mouse.bind()

        self.root.protocol("WM_DELETE_WINDOW", self._hide_marvin)
        self.root.bind_all("<Control-Shift-N>",
                            lambda e: NewTaskWindow(self.root, self))

        # Ciclo de vida dos servicos principais.
        self._lifecycle = LifecycleController(
            self.root,
            self,
            tray=self._tray,
            reminders=self._reminders,
            routine=self._routine,
            notification_factory=(
                NotificationManager
            ),
            set_notifications=lambda value:
                setattr(
                    self,
                    "notifications",
                    value,
                ),
            load_extensions=(
                carregar_extensoes
            ),
            cleanup_database=(
                db_limpar_antigas
            ),
            start_day=(
                self._routine.start_day
            ),
            start_animation=(
                self._start_animation
            ),
            stop_animation=(
                self._stop_animation
            ),
            start_day_delay_ms=900,
            services=(
                self._hotkey,
                self._away,
            ),
        )

        # Recorrentes que ficaram marcadas como "lembrado"
        # porque o MARVIN fechou antes do reset de ~95 s.
        try:
            liberadas = db_reset_lembrado_recorrentes()

            if liberadas:
                logger.info(
                    "%s tarefa(s) recorrente(s) liberada(s) "
                    "para lembrar novamente.",
                    liberadas,
                )

        except Exception:
            logger.exception(
                "Erro ao liberar lembretes recorrentes."
            )

        # Recorrentes adiadas num dia anterior e nao
        # concluidas voltam ao horario original.
        try:
            ajustadas = db_normalizar_recorrentes()

            if ajustadas:
                logger.info(
                    "%s tarefa(s) recorrente(s) voltaram "
                    "ao horario original.",
                    ajustadas,
                )

        except Exception:
            logger.exception(
                "Erro ao normalizar tarefas recorrentes."
            )

        self._lifecycle.start()

        # Ponte temporaria usada pela Home.
        self._extensions = (
            self._lifecycle.extensions
        )

    # ── Bandeja do Windows ─────────────────────────────────────────────────

    def _show_marvin(self):
        try:
            self.root.deiconify()
            self.root.lift()

            self.root.attributes(
                "-topmost",
                True
            )

            self._is_hidden = False

        except tk.TclError:
            pass


    def _hide_marvin(self):
        """
        Esconde o personagem, mas mantem
        lembretes e bandeja funcionando.
        """
        try:
            if self._compact_mode:
                self._compact.save_position()
            else:
                cfg["pos_x"] = self.root.winfo_x()
                cfg["pos_y"] = self.root.winfo_y()
                save_cfg(cfg)

            self.root.withdraw()
            self._is_hidden = True
            self._esconder_area_de_toque()

        except tk.TclError:
            pass


    def _open_home(self):
        self._show_marvin()

        abrir_home(
            self.root,
            self,
            abrir_tarefas=lambda:
                TaskWindow(self.root, self),
            nova_tarefa=lambda:
                NewTaskWindow(self.root, self),
            abrir_checklist=lambda:
                abrir_checklist(self.root),
            abrir_resumo=self._routine.summary,
            abrir_config=lambda:
                SettingsWindow(self.root, self),
        )


    def set_reading(self, ativo):
        """
        MARVIN lendo enquanto o manual esta aberto
        (chamado pela extensao "manual").
        """
        self._reading = bool(ativo)

        if not self._reading:
            if self.state == "reading":
                self.state = "idle"
            return

        if self._reminder_queue:
            return

        if self.state in ("idle", "yawn"):
            self.state = "reading"

        # No modo compacto o gato some; abre para mostrar a leitura.
        if self._compact_mode:
            try:
                self._compact.expand_for_reminder()
            except Exception:
                logger.exception(
                    "Erro ao sair do modo compacto."
                )


    def _open_manual(self):
        """
        Abre a busca no manual (extensao "manual").

        A extensao registra self.abrir_manual ao carregar.
        """
        abrir = getattr(self, "abrir_manual", None)

        if callable(abrir):
            abrir()
            return

        self._show_marvin()
        self.say(
            "Manual nao configurado. "
            "Rode ferramentas/gerar_manual.py.",
            "talking",
            5000,
        )


    def _on_return_from_away(self, inicio, fim):
        notificacoes = []
        manager = getattr(self, "notifications", None)

        if manager is not None:
            try:
                notificacoes = manager.listar()
            except Exception:
                logger.exception("Erro ao ler notificacoes.")

        try:
            checklist_pendentes = sum(
                1
                for item in checklist_hoje()
                if not item["concluido"]
            )
        except Exception:
            checklist_pendentes = 0

        resumo = montar_resumo(
            inicio,
            fim,
            agora=datetime.datetime.now(),
            notificacoes=notificacoes,
            tarefas_pendentes=db_listar(apenas_pendentes=True),
            checklist_pendentes=checklist_pendentes,
        )

        # Nao atrapalha um lembrete ou aviso que ja esta no balao.
        pode_falar = self.state != "alert"

        if resumo.vazio:
            if pode_falar:
                self.say("Bem-vindo de volta!", "talking", 3000)
            return

        anterior = getattr(self, "_away_window", None)

        if anterior is not None and anterior.existe():
            anterior.fechar()

        self._away_window = AwaySummaryWindow(
            self.root,
            resumo,
            config=cfg,
            palette_factory=get_modern_palette,
            on_ver_avisos=self._open_notifications_history,
            on_ver_tarefas=lambda: TaskWindow(self.root, self),
            on_abrir_checklist=lambda: abrir_checklist(self.root),
        )

        if pode_falar:
            self.say(
                "Bem-vindo de volta! Separei um resumo.",
                "talking",
                4000,
            )


    def _open_notifications_history(self):
        from .ui.notifications_history import abrir_notificacoes

        abrir_notificacoes(self.root, self)


    def _open_quick_capture(self):
        QuickCaptureWindow(
            self.root,
            self,
        )


    def _tray_new_task(self):
        self._show_marvin()

        NewTaskWindow(
            self.root,
            self
        )


    def _tray_tasks(self):
        self._show_marvin()

        TaskWindow(
            self.root,
            self
        )


    def _tray_checklist(self):
        self._show_marvin()

        abrir_checklist(
            self.root
        )


    def _tray_summary(self):
        self._show_marvin()
        self._routine.summary()


    def _tray_settings(self):
        self._show_marvin()

        SettingsWindow(
            self.root,
            self
        )


    # ── Modo compacto nativo do Windows ─────────────────────────────────────

    # ========================================================
    # COMPATIBILIDADE DO MODO COMPACTO
    # ========================================================

    @property
    def _compact_enabled(self):
        return self._compact.enabled


    @_compact_enabled.setter
    def _compact_enabled(
        self,
        value,
    ):
        self._compact.enabled = bool(
            value
        )


    @property
    def _compact_mode(self):
        return self._compact.mode


    @_compact_mode.setter
    def _compact_mode(
        self,
        value,
    ):
        self._compact.mode = bool(
            value
        )


    def _expand_compact_for_reminder(
        self,
    ):
        """
        Ponte temporaria para extensoes.
        """
        self._compact.expand_for_reminder()


    def _on_compact_drag_distance(
        self,
        distance,
    ):
        mouse = getattr(
            self,
            "_mouse",
            None,
        )

        if mouse is not None:
            mouse.report_compact_drag_distance(
                distance
            )


    def _apply_theme(self, tema):
        """Aplica o tema na hora, sem reiniciar o MARVIN."""
        atualizar_paleta(C, tema)

        ctk.set_appearance_mode(
            "Light" if tema == "claro" else "Dark"
        )

        logger.info("Tema alterado para %s.", tema)


    def _reload_sprites(self):
        """
        Recarrega os assets e entrega ao renderer.
        """
        assets = (
            self._sprite_loader
            .load_all()
        )

        self._sprite_renderer.set_assets(
            assets
        )

        # Skin sem desenho de modo compacto (ex.: uma logo):
        # sai do compacto e desliga a opcao.
        # (Na abertura do MARVIN isto roda antes do modo
        # compacto existir: ai nao ha nada para desligar.)
        if (
            getattr(self, "_compact", None) is not None
            and not self._tem_compacto()
            and (self._compact_enabled or self._compact_mode)
        ):
            if self._compact_mode:
                try:
                    self._compact.restore()
                except Exception:
                    logger.exception("Erro ao sair do modo compacto.")

            self._compact_enabled = False

        # O menu da bandeja so muda se a skin trocou de "tem
        # compacto" para "nao tem" (ou o contrario).
        tem = self._tem_compacto()
        if tem != getattr(self, "_menu_tem_compacto", tem):
            try:
                self._tray.update_menu()
            except Exception:
                logger.exception("Erro ao atualizar o menu da bandeja.")
        self._menu_tem_compacto = tem

        # As imagens antigas sao liberadas aqui, na thread da
        # interface (depois que a janela de configuracoes fechar).
        try:
            self.root.after(400, self._coletar_memoria_agora)
        except tk.TclError:
            pass

    # ── Coleta de memoria ──────────────────────────────────────────────────
    #
    # Imagens do Tk (PhotoImage) so podem ser apagadas pela thread
    # da interface. A coleta automatica do Python pode rodar em
    # qualquer thread (monitor do Telegram, bandeja...) e, se ela
    # apagar uma imagem antiga (ex.: depois de trocar o tamanho ou a
    # skin), o Windows derruba o processo sem mensagem nenhuma.
    # Por isso a coleta automatica fica desligada e roda aqui, sempre
    # na thread principal.

    COLETA_RAPIDA_MS = 5_000
    COLETA_COMPLETA_A_CADA = 12  # 12 x 5 s = 1 min

    def _ligar_coleta_na_thread_principal(self):
        import gc

        gc.disable()
        self._coletas = 0
        self.root.after(self.COLETA_RAPIDA_MS, self._coletar_memoria)

    def _coletar_memoria(self):
        import gc

        try:
            self._coletas += 1
            if self._coletas >= self.COLETA_COMPLETA_A_CADA:
                self._coletas = 0
                gc.collect()
            else:
                gc.collect(0)
        except Exception:
            logger.exception("Erro na coleta de memoria.")

        try:
            self.root.after(self.COLETA_RAPIDA_MS, self._coletar_memoria)
        except tk.TclError:
            pass

    def _coletar_memoria_agora(self):
        import gc

        try:
            gc.collect()
        except Exception:
            logger.exception("Erro na coleta de memoria.")

    # ── Area de toque (skins de imagem) ────────────────────────────────────
    #
    # A janela do MARVIN e transparente pela cor-chave do Windows:
    # o clique so "pega" onde ha desenho. No gato isso e o corpo
    # todo; numa logo sao so os tracos das letras, e ficava dificil
    # arrastar. Uma janelinha quase invisivel (alpha 0,01, que o
    # Windows ainda deixa clicar) cobre a parte visivel da skin e
    # repassa os cliques para o MARVIN.

    def _area_de_toque(self):
        janela = getattr(self, "_toque_win", None)

        if janela is not None:
            return janela

        janela = tk.Toplevel(self.root)
        janela.withdraw()
        janela.overrideredirect(True)
        janela.configure(bg="#000000", cursor="hand2")

        try:
            janela.attributes("-topmost", True)
            janela.attributes("-alpha", 0.01)
        except tk.TclError:
            pass

        def repassar(metodo):
            def tratar(evento):
                if metodo is None:
                    return None
                return metodo(self._evento_no_canvas(evento))
            return tratar

        mouse = self._mouse
        janela.bind("<ButtonPress-1>", repassar(mouse.begin_drag))
        janela.bind("<B1-Motion>", repassar(mouse.drag))
        janela.bind("<ButtonRelease-1>", repassar(mouse.end_drag))
        janela.bind("<Motion>", repassar(mouse.mouse_motion))
        janela.bind("<Leave>", repassar(mouse.mouse_leave))
        janela.bind("<Button-3>", repassar(getattr(mouse, "_on_right_click", None)))

        self._toque_win = janela
        self._toque_geo = None
        return janela

    def _esconder_area_de_toque(self):
        janela = getattr(self, "_toque_win", None)

        if janela is not None:
            try:
                janela.withdraw()
            except tk.TclError:
                pass
            self._toque_geo = None

    def _evento_no_canvas(self, evento):
        """Mesmo evento, com x/y relativos ao canvas do MARVIN."""
        class _Evento:
            pass

        novo = _Evento()
        novo.widget = self.cv
        novo.x_root = evento.x_root
        novo.y_root = evento.y_root
        novo.x = evento.x_root - self.cv.winfo_rootx()
        novo.y = evento.y_root - self.cv.winfo_rooty()
        novo.num = getattr(evento, "num", 1)
        novo.state = getattr(evento, "state", 0)
        novo.delta = getattr(evento, "delta", 0)
        return novo

    def _posicionar_area_de_toque(self):
        area = getattr(self._sprite_loader, "area_opaca", None)
        janela = getattr(self, "_toque_win", None)

        visivel = (
            area is not None
            and not self._compact_mode
            and self.root.winfo_viewable()
        )

        if not visivel:
            if janela is not None and self._toque_geo is not None:
                janela.withdraw()
                self._toque_geo = None
            return

        janela = self._area_de_toque()

        frames = self._sprite_renderer.idle_frames
        if not frames:
            return

        lado = frames[0].width()
        x0, y0, x1, y1 = area

        # Mesmo calculo do _draw_normal_frame (centro e base do quadro).
        esquerda = self._sprite_renderer.normal_width // 2 - lado // 2
        topo = self._sprite_renderer.normal_height - 8 - frames[0].height()

        x = self.cv.winfo_rootx() + esquerda + x0
        y = self.cv.winfo_rooty() + topo + y0 - 4   # folga do "flutuar"
        geo = f"{max(1, x1 - x0)}x{max(1, y1 - y0 + 8)}+{x}+{y}"

        if geo != self._toque_geo:
            janela.geometry(geo)

            if self._toque_geo is None:
                janela.deiconify()
                janela.lift()

            self._toque_geo = geo

    def _tem_compacto(self):
        """A skin atual tem modo compacto?"""
        return bool(
            getattr(self._sprite_renderer, "compact_frames", None)
        )


    def _update_waiting_reaction(self):
        """Atualiza a fala enquanto o lembrete e ignorado."""

        atual = self._peek_reminder()

        if (
            atual is None
            or self._bubble_mode != "alert"
            or self._reminder_started_at is None
        ):
            return

        tempo = (
            time.monotonic()
            - self._reminder_started_at
        )

        t1, t2, t3 = self.WAITING_TIMES

        if tempo >= t3:
            stage = 3

        elif tempo >= t2:
            stage = 2

        elif tempo >= t1:
            stage = 1

        else:
            stage = 0

        if (
            stage
            == self._waiting_reaction_stage
        ):
            return

        self._waiting_reaction_stage = stage

        if stage == 0:
            return

        tarefa = atual[1]

        defaults = (
            WaitingPhrasesWindowUI.DEFAULTS
        )

        frases = cfg.get(
            "frases_waiting",
            defaults
        )

        if (
            not isinstance(frases, list)
            or len(frases) < 3
        ):
            frases = defaults

        try:
            frase = str(
                frases[stage - 1]
            ).strip()
        except Exception:
            frase = defaults[
                stage - 1
            ]

        if not frase:
            frase = defaults[
                stage - 1
            ]

        # Substitui apenas nosso marcador.
        # Outros caracteres { } permanecem intactos.
        self.bubble = frase.replace(
            "{tarefa}",
            tarefa
        )


    def _np_label(self):
        if self._compact_enabled and self._tem_compacto():
            return "Mostrar MARVIN"

        return "Modo compacto"

    def _toggle_np(self):
        ativando = not self._compact_enabled

        if ativando and not self._tem_compacto():
            self.say(
                "Esta skin não tem modo compacto.",
                "talking",
                3000,
            )
            return

        self._compact_enabled = ativando

        self.bubble = ""
        self.b_timer = 0
        self._bubble_mode = "normal"
        self._bubble_hover = None
        self.state = "idle"

        self._sprite_renderer.reset_compact_animation()

        if ativando:
            # Durante lembrete, apenas guarda
            # a preferencia para voltar depois.
            if not self._reminder_queue:
                self._compact.enter(
                    remember_normal=True
                )

        else:
            if self._compact_mode:
                self._compact.restore()

        try:
            self._tray.update_menu()
        except Exception:
            pass


    # ── Resumo do dia ───────────────────────────────────────────────────────

    def _schedule_idle(self):
        """
        Ponte temporaria usada pela janela
        de configuracoes.
        """
        self._routine.schedule_idle()


    def say(self, text, state="talking", duration=4000):
        self.bubble = text
        self.state = state

        try:
            duration = max(
                0,
                float(duration)
            )
        except (TypeError, ValueError):
            duration = 0

        self.b_timer = duration

        if duration > 0:
            self._bubble_deadline = (
                time.monotonic()
                + duration / 1000.0
            )
        else:
            self._bubble_deadline = None

    # ── Fila de lembretes ─────────────────────────────────────────────────────

    @property
    def _reminder_queue(self):
        """
        Ponte temporaria para componentes que ainda
        acessam a fila diretamente.
        """
        return self._reminders.queue


    def _peek_reminder(self):
        """
        Retorna o lembrete atualmente no topo
        da fila sem remove-lo.
        """
        return self._reminders.queue.peek()


    @property
    def reminded_task(self):
        return self._peek_reminder()

    def complete_task(self):
        atual = self._peek_reminder()

        if atual is not None:
            db_concluir(
                atual[0]
            )

        self._next_reminder()

        streak = db_streak_hoje()
        msg = "Tarefa concluida!"

        if streak and streak % 5 == 0:
            msg += f"  {streak} hoje!"

        # Se houver outro lembrete na fila,
        # mantem o proximo alerta visivel.
        if self._reminder_queue:
            return

        # Caso contrario, comemora por 3 segundos.
        self.say(msg, "happy", 2000)

    def _next_reminder(self):
        self._reminders.queue.pop_current()

        nxt = (
            self._reminders.queue.peek()
        )

        if nxt is not None:

            # A proxima tarefa acabou de virar o alerta ativo.
            if cfg.get("som", True):
                _beep()

            # Nova tarefa = novo contador de espera.
            self._reminder_started_at = time.monotonic()
            self._waiting_reaction_stage = 0

            self.state = "alert"
            self.b_timer = 0
            self.bubble = f"Hora de: {nxt[1]}"

            self._bubble_mode = "alert"
            self._bubble_hover = None

        else:
            self._reminder_started_at = None
            self._waiting_reaction_stage = 0
            self.state = "idle"
            self.bubble = ""
            self.b_timer = 0

            self._bubble_mode = "normal"
            self._bubble_hover = None

    # ── Animacao ──────────────────────────────────────────────────────────────

    def _start_animation(self):
        if self._animation_running:
            return

        self._animation_running = True
        self._animate()


    def _stop_animation(self):
        self._animation_running = False
        self._esconder_area_de_toque()

        job = self._animation_job
        self._animation_job = None

        if job is None:
            return

        try:
            self.root.after_cancel(
                job
            )

        except Exception:
            pass

    def _animate(self):
        """
        Executa um quadro da animacao.

        Se o quadro der erro, registra no log e agenda o
        proximo mesmo assim. Antes, qualquer excecao aqui
        interrompia o loop e o MARVIN ficava congelado.
        """
        try:
            self._animate_frame()

        except Exception as exc:
            msg = repr(exc)

            # Evita encher o log com o mesmo erro a cada 50 ms.
            if msg != getattr(self, "_last_animate_error", None):
                self._last_animate_error = msg
                logger.exception(
                    "Erro na animacao (o MARVIN continua rodando)."
                )

        if (
            self._animation_running
            and self._animation_job is None
        ):
            try:
                self._animation_job = (
                    self.root.after(
                        self.ANIMATION_TICK_MS,
                        self._animate,
                    )
                )

            except tk.TclError:
                self._animation_running = False


    def _animate_frame(self):
        if not self._animation_running:
            return

        self._animation_job = None

        self.t += 0.05

        try:
            self._posicionar_area_de_toque()
        except Exception:
            logger.exception("Erro na area de toque da skin.")

        # Manual aberto: quando nao tem mais nada acontecendo
        # (fala, lembrete, aviso), volta a ficar lendo.
        # Fica antes do modo compacto, que so entra no "idle".
        if (
            getattr(self, "_reading", False)
            and self.state == "idle"
            and not self._reminder_queue
        ):
            self.state = "reading"

        if (
            self._compact_enabled
            and not self._compact_mode
            and not self._reminder_queue
            and self.state == "idle"
            and not self.bubble
            and self._tem_compacto()
        ):
            self._sprite_renderer.reset_compact_animation()

            self._compact.enter(
                remember_normal=False
            )


        if self._compact_mode:
            self._sprite_renderer.draw_compact()

            try:
                self._animation_job = (
                    self.root.after(
                        self.ANIMATION_TICK_MS,
                        self._animate,
                    )
                )

            except tk.TclError:
                self._animation_job = None
                self._animation_running = False

            return


        now = time.monotonic()

        self._update_waiting_reaction()


        if (
            self.state == "idle"
            and not self.bubble
            and not self._reminder_queue
            and self._sprite_renderer.yawn_due(
                now
            )
        ):
            self.state = "yawn"

            self._sprite_renderer.start_yawn(
                now
            )


        if self.b_timer > 0:

            if self._bubble_deadline is None:
                self._bubble_deadline = (
                    now
                    + float(
                        self.b_timer
                    ) / 1000.0
                )

            restante_ms = max(
                0.0,
                (
                    self._bubble_deadline
                    - now
                ) * 1000.0,
            )

            self.b_timer = restante_ms


            if restante_ms <= 0:
                self._bubble_deadline = None

                if self._reminder_queue:
                    self.b_timer = 0

                else:
                    self.b_timer = 0
                    self.bubble = ""
                    self.state = "idle"


        if (
            self.state == "alert"
            and (
                self._sprite_renderer
                .has_alert_or_waiting
            )
        ):
            top_y = (
                self._sprite_renderer
                .draw_reminder(
                    self.t,
                    bubble_mode=(
                        self._bubble_mode
                    ),
                    reminder_started_at=(
                        self._reminder_started_at
                    ),
                    waiting_times=(
                        self.WAITING_TIMES
                    ),
                )
            )


        elif (
            self.state == "reading"
            and self._sprite_renderer.has_reading
        ):
            top_y = (
                self._sprite_renderer
                .draw_reading(
                    self.t
                )
            )

        elif (
            self.state == "happy"
            and self._sprite_renderer.has_happy
        ):
            top_y = (
                self._sprite_renderer
                .draw_happy(
                    self.t
                )
            )


        elif (
            self.state == "yawn"
            and self._sprite_renderer.has_yawn
        ):
            (
                top_y,
                yawn_finished,
            ) = (
                self._sprite_renderer
                .draw_yawn(
                    self.t
                )
            )

            if yawn_finished:
                self.state = "idle"


        elif (
            self.state
            in ("idle", "talking", "reading")
            and self._sprite_renderer.has_idle
        ):
            top_y = (
                self._sprite_renderer
                .draw_idle(
                    self.t
                )
            )


        else:
            self.cv.delete(
                "all"
            )

            top_y = (
                self.H - 8
            )


        if self.bubble:
            self._bubble_renderer.draw(
                top_y=top_y,
                text=self.bubble,
                mode=self._bubble_mode,
                hover=self._bubble_hover,
            )


        try:
            self._animation_job = (
                self.root.after(
                    self.ANIMATION_TICK_MS,
                    self._animate,
                )
            )

        except tk.TclError:
            self._animation_job = None
            self._animation_running = False



    def _enqueue(self, row):
        tid = row[0]
        rep = row[5]

        # Qual ocorrencia esta sendo lembrada
        # (ex.: "2026-11-30 10:00"). Gravada no banco
        # para a mesma ocorrencia nao aparecer de novo.
        ocorrencia = ReminderService.occurrence_key(
            row,
            datetime.datetime.now(),
        )

        # Evita colocar a mesma tarefa duas vezes na fila.
        if (
            self._reminders.queue
            .contains_task_id(tid)
        ):
            return

        # A linha veio da thread de lembretes e pode estar
        # desatualizada: confere no banco antes de exibir.
        try:
            atual = db_obter_linha(tid)

        except Exception:
            # Na duvida, mostrar e mais seguro que perder.
            logger.exception(
                "Erro ao revalidar lembrete %s.",
                tid,
            )
            atual = row

        if not ReminderService.still_valid(row, atual):
            return

        row = atual
        rep = row[5]

        logger.info(
            "Lembrete exibido: tarefa %s (%s).",
            tid,
            rep,
        )

        db_marcar_lembrado(tid, ocorrencia)

        # Tarefas recorrentes podem ser lembradas novamente
        if rep != "Nunca":
            self.root.after(
                self.RECURRENT_REMINDER_RESET_MS,
                lambda i=tid: db_reset_lembrado(i)
            )

        # Se o usuario estiver usando modo compacto,
        # mostra temporariamente o MARVIN inteiro durante o alerta.
        # A preferencia _compact_enabled continua ativa.
        if (
            self._compact_enabled
            and self._compact_mode
        ):
            self._expand_compact_for_reminder()

        # Se ja existe um alerta na tela,
        # apenas adiciona esta tarefa na fila.
        was_empty = not self._reminders.queue

        self._reminders.queue.append(
            row
        )

        if not was_empty:
            return

        # Se estava escondido, reaparece para o lembrete.
        self._show_marvin()

        # Som do lembrete.
        if cfg.get("som", True):
            _beep()

        # Comeca agora a contar quanto tempo
        # o usuario demora para responder.
        self._reminder_started_at = time.monotonic()
        self._waiting_reaction_stage = 0
        
        self._bubble_mode = "alert"
        self._bubble_hover = None
        self.state = "alert"

        # Lembretes nao possuem tempo para desaparecer.
        # Ficam visiveis ate concluir ou adiar.
        self.b_timer = 0
        self.bubble = f"Hora de: {row[1]}"

    def _on_close(self):
        """Encerra completamente o MARVIN."""

        try:
            self._lifecycle.stop()
        except Exception:
            pass

        # Cancela callbacks do drag compacto
        # antes de destruir o Tk.
        try:
            self._compact.finish_drag()
        except Exception:
            pass

        try:
            if self._compact_mode:
                self._compact.save_position()
            else:
                cfg["pos_x"] = self.root.winfo_x()
                cfg["pos_y"] = self.root.winfo_y()
                save_cfg(cfg)
        except Exception:
            pass

        try:
            self.root.destroy()
        except tk.TclError:
            pass


    def run(self):
        try:
            self.root.mainloop()
        except BaseException:
            logger.exception("O MARVIN parou com erro.")
            raise
        finally:
            logger.info("MARVIN encerrado.")

# =============================================================================
if __name__ == "__main__":
    # Caminho usado pelo atalho de inicializacao com o Windows
    # (pythonw -m marvin.main).
    from .single_instance import garantir_instancia_unica

    # Se o Python/Tk cair de vez (sem erro "normal"), registra
    # onde foi em .marvin/logs/travamentos.log para investigar.
    try:
        import faulthandler

        _pasta_logs = Path.home() / ".marvin" / "logs"
        _pasta_logs.mkdir(parents=True, exist_ok=True)
        _arquivo_travamento = open(
            _pasta_logs / "travamentos.log", "a", encoding="utf-8",
        )
        _arquivo_travamento.write(
            f"\n=== MARVIN iniciado {datetime.datetime.now():%d/%m %H:%M:%S} ===\n"
        )
        _arquivo_travamento.flush()
        faulthandler.enable(_arquivo_travamento, all_threads=True)

        # Mensagens de erro do proprio Tcl/Tk (em C) tambem vao
        # para este arquivo, em vez de sumirem com o terminal.
        try:
            os.dup2(_arquivo_travamento.fileno(), 2)
        except Exception:
            pass
    except Exception:
        pass

    # Erros em outras linhas de execucao (bandeja, monitores)
    # tambem vao para o log.
    try:
        import threading

        threading.excepthook = lambda a: logger.error(
            "Erro na thread %s", getattr(a.thread, "name", "?"),
            exc_info=(a.exc_type, a.exc_value, a.exc_traceback),
        )
    except Exception:
        pass

    if garantir_instancia_unica():
        MarvinCompanion().run()




