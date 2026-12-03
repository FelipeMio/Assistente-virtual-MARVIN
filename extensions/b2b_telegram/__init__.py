import json
import logging
import queue
import sys
import time
from collections import deque
from pathlib import Path

from .agrupamento import agrupar_avisos
from .alert import B2BAlertWindow
from .monitor import B2BTelegramMonitor
from .parser import extrair_arquivos


logger = logging.getLogger(
    "marvin.extensions.b2b_telegram"
)


CONFIG_FILE = (
    Path.home()
    / ".marvin"
    / "extensions"
    / "b2b_telegram"
    / "config.json"
)


# Um aviso B2B deixa de ocupar a interface
# depois de 24 horas sem confirmacao.
# A notificacao permanece no historico.
ALERT_TTL_SECONDS = 24 * 60 * 60

# No maximo quantos botoes "Como fazer" por aviso.
MAX_GUIAS = 3


def _carregar_config():
    if not CONFIG_FILE.exists():
        return None

    try:
        return json.loads(
            CONFIG_FILE.read_text(
                encoding="utf-8-sig"
            )
        )

    except Exception:
        logger.exception(
            "Erro ao carregar configuracao."
        )
        return None


def _beep():
    try:
        if sys.platform == "win32":
            import winsound

            winsound.MessageBeep(
                winsound.MB_ICONEXCLAMATION
            )

    except Exception:
        pass


def iniciar_extensao(comp):
    config = _carregar_config()

    if not config:
        logger.info(
            "Extensao instalada, mas nao configurada."
        )
        return []

    if not config.get(
        "enabled",
        False,
    ):
        logger.info(
            "Monitor desativado."
        )
        return []

    token = config.get("token")
    chat_id = config.get("chat_id")
    sender_username = config.get(
        "sender_username"
    )

    # Vazio = aceita qualquer mensagem
    # enviada pelo robo configurado.
    message_prefix = config.get(
        "message_prefix",
        "",
    )

    if not all(
        [
            token,
            chat_id,
            sender_username,
        ]
    ):
        logger.warning(
            "Configuracao incompleta."
        )
        return []

    entrada_thread = queue.Queue()
    pendentes = deque()

    estado = {
        "janela": None,
        "aviso_ativo": False,
        # Um aviso agrupado cobre varias notificacoes.
        "notification_ids": [],
        "expires_at": None,
    }

    def preparar_mensagem(texto):
        arquivos = extrair_arquivos(texto)

        if arquivos:
            if len(arquivos) == 1:
                item = arquivos[0]

                return (
                    "Chegou um novo arquivo no B2B.\n\n"
                    f"Arquivo:\n{item['arquivo']}\n\n"
                    f"Pasta:\n{item['pasta']}"
                )

            linhas = [
                f"{len(arquivos)} novos arquivos "
                "chegaram no B2B.\n"
            ]

            for item in arquivos:
                linhas.append(
                    f"• {item['arquivo']}"
                )

            return "\n".join(linhas)

        # Para qualquer outro tipo de mensagem
        # enviada pelo robo.
        texto_limpo = texto.strip()

        if len(texto_limpo) > 700:
            texto_limpo = (
                texto_limpo[:697]
                + "..."
            )

        return (
            "Nova mensagem recebida no B2B:\n\n"
            + texto_limpo
        )

    def limpar_balao():
        """
        Encerra o aviso visual do B2B.

        Se ja existir um lembrete de tarefa
        pendente, devolve o controle visual
        para esse lembrete.

        Caso contrario, MARVIN volta ao idle.
        """
        try:
            fila = getattr(
                comp,
                "_reminder_queue",
                [],
            )

            if fila:
                tarefa = fila[0]

                try:
                    titulo = tarefa[1]
                except Exception:
                    titulo = "tarefa pendente"

                comp._bubble_mode = "alert"
                comp._bubble_hover = None

                comp.state = "alert"
                comp.b_timer = 0
                comp.bubble = (
                    f"Hora de: {titulo}"
                )

                # Reinicia a contagem da
                # reacao de espera do lembrete.
                if hasattr(
                    comp,
                    "_reminder_started_at",
                ):
                    comp._reminder_started_at = (
                        time.monotonic()
                    )

                if hasattr(
                    comp,
                    "_waiting_reaction_stage",
                ):
                    comp._waiting_reaction_stage = 0

            else:
                comp._bubble_mode = "normal"
                comp._bubble_hover = None

                comp.bubble = ""
                comp.b_timer = 0
                comp.state = "idle"

        except Exception:
            logger.exception(
                "Erro ao limpar aviso."
            )

    def entendi():
        for notification_id in estado.get(
            "notification_ids"
        ) or []:
            if not notification_id:
                continue

            try:
                comp.notifications.marcar_como_lida(
                    notification_id
                )

            except Exception:
                logger.exception(
                    "Erro ao marcar notificacao como lida."
                )

        estado["janela"] = None
        estado["aviso_ativo"] = False
        estado["notification_ids"] = []
        estado["expires_at"] = None

        limpar_balao()

        # A proxima mensagem da fila sera
        # exibida no proximo ciclo.
        comp.root.after(
            100,
            processar_fila,
        )


    def expirar_aviso():
        """
        Remove apenas o aviso ativo da interface.

        A notificacao NAO e marcada como lida
        nem removida do historico.
        """
        janela = estado.get(
            "janela"
        )

        if janela is not None:
            try:
                janela.win.destroy()
            except Exception:
                pass

        estado["janela"] = None
        estado["aviso_ativo"] = False
        estado["notification_ids"] = []
        estado["expires_at"] = None

        limpar_balao()

        logger.info(
            "Aviso expirou apos 24 horas. "
            "Historico preservado."
        )


    def guias_do_manual(textos):
        """
        Botoes "Como fazer" para os arquivos citados nas mensagens.

        Quem sabe qual tarefa explica cada arquivo e a extensao
        "manual" (padroes no manuais.json local). Sem ela, ou se
        nenhum arquivo for reconhecido, o aviso fica como antes.
        """
        buscar = getattr(comp, "manual_para_arquivos", None)
        abrir = getattr(comp, "abrir_manual", None)

        if not callable(buscar) or not callable(abrir):
            return []

        nomes = []

        for texto in textos:
            for item in extrair_arquivos(texto):
                nomes.append(item["arquivo"])

        if not nomes:
            return []

        try:
            guias = buscar(nomes)
        except Exception:
            logger.exception("Erro ao procurar o arquivo no manual.")
            return []

        return [
            (
                guia["titulo"],
                lambda manual_id=guia["id"]: abrir(manual_id=manual_id),
            )
            for guia in guias[:MAX_GUIAS]
        ]

    def mostrar_aviso(
        mensagem,
        notification_ids=None,
        expira_em=None,
        restantes=0,
        quantidade=1,
        textos=(),
    ):
        if expira_em is None:
            expira_em = (
                time.time()
                + ALERT_TTL_SECONDS
            )

        estado["notification_ids"] = [
            nid
            for nid in (notification_ids or [])
            if nid
        ]

        estado["expires_at"] = (
            expira_em
        )

        try:
            comp._show_marvin()

            if (
                comp._compact_enabled
                and comp._compact_mode
            ):
                comp._expand_compact_for_reminder()

        except Exception:
            logger.exception(
                "Erro ao mostrar MARVIN."
            )

        _beep()

        try:
            comp._bubble_mode = "normal"
            comp._bubble_hover = None

            comp.say(
                (
                    "Novo aviso do B2B. "
                    if quantidade == 1
                    else f"{quantidade} avisos do B2B. "
                )
                + "Confirme quando visualizar.",
                "alert",
                2000000000,
            )

        except Exception:
            logger.exception(
                "Erro no balao."
            )

        estado["aviso_ativo"] = True

        estado["janela"] = (
            B2BAlertWindow(
                comp,
                mensagem,
                entendi,
                restantes=restantes,
                guias=guias_do_manual(textos),
            )
        )

        logger.info(
            "Aviso exibido no MARVIN (%s mensagem(ns)).",
            quantidade,
        )

    def processar_fila():
        try:
            while True:
                pendentes.append(
                    entrada_thread.get_nowait()
                )

        except queue.Empty:
            pass


        # Verifica se o aviso atualmente
        # exibido completou 24 horas.
        if estado["aviso_ativo"]:
            expira_em = estado.get(
                "expires_at"
            )

            if (
                expira_em is not None
                and time.time() >= expira_em
            ):
                expirar_aviso()


        # Procura a proxima mensagem ainda
        # dentro da janela de 24 horas.
        # Tudo que acumulou (ex.: durante a noite)
        # vira UM aviso, com um unico "Entendi".
        if not estado["aviso_ativo"] and pendentes:
            agora = time.time()
            validos = []

            while pendentes:
                item = pendentes.popleft()

                # A mensagem continua no historico,
                # mas nao deve mais abrir popup.
                if agora >= item[2]:
                    logger.info(
                        "Aviso pendente expirado. "
                        "Historico preservado."
                    )

                    continue

                validos.append(item)

            if len(validos) == 1:
                (
                    mensagem,
                    notification_id,
                    expira_em,
                    texto,
                ) = validos[0]

                mostrar_aviso(
                    mensagem,
                    [notification_id],
                    expira_em,
                    textos=[texto],
                )

            elif validos:
                try:
                    mensagem = agrupar_avisos(
                        [
                            (
                                texto,
                                expira_em - ALERT_TTL_SECONDS,
                            )
                            for _m, _nid, expira_em, texto in validos
                        ],
                        extrair_arquivos,
                    )

                except Exception:
                    logger.exception(
                        "Erro ao agrupar avisos."
                    )

                    mensagem = "\n\n".join(
                        [f"{len(validos)} avisos do B2B."]
                        + [m for m, *_ in validos]
                    )

                mostrar_aviso(
                    mensagem,
                    [nid for _m, nid, *_ in validos],
                    max(item[2] for item in validos),
                    quantidade=len(validos),
                    textos=[t for *_r, t in validos],
                )


        try:
            comp.root.after(
                250,
                processar_fila,
            )

        except Exception:
            pass


    def recebeu_mensagem(texto):
        # Esta funcao roda na thread
        # do Telegram.

        mensagem = preparar_mensagem(
            texto
        )

        # A validade visual conta a partir
        # do momento em que a mensagem
        # chega ao MARVIN.
        expira_em = (
            time.time()
            + ALERT_TTL_SECONDS
        )

        notification_id = None

        try:
            notification_id = (
                comp.notifications.adicionar(
                    origem="B2B",
                    titulo="Novo aviso B2B",
                    mensagem=mensagem,
                    metadata={
                        "extensao": "b2b_telegram",
                    },
                )
            )

        except Exception:
            logger.exception(
                "Erro ao registrar notificacao."
            )

        entrada_thread.put(
            (
                mensagem,
                notification_id,
                expira_em,
                texto,
            )
        )

    monitor = B2BTelegramMonitor(
        token=token,
        chat_id=chat_id,
        sender_username=sender_username,
        message_prefix=message_prefix,
        on_message=recebeu_mensagem,
    )

    # Inicia o consumidor da fila dentro
    # da thread principal do Tkinter.
    comp.root.after(
        250,
        processar_fila,
    )

    monitor.start()

    logger.info(
        "Extensao iniciada."
    )

    return [monitor]
