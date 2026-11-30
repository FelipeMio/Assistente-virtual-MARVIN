"""
Garante uma unica instancia do MARVIN por sessao do Windows.

Duas instancias abertas (ex.: inicializacao automatica + clique
no atalho) duplicavam lembretes e bipes, disputavam o mesmo bot
do Telegram (erro 409) e gravavam o config.json ao mesmo tempo.

Usa um mutex nomeado: o Windows o libera sozinho quando o
processo termina, inclusive se ele travar ou for finalizado.
Este modulo nao importa nada do MARVIN de proposito, para
poder rodar antes de qualquer outra inicializacao.
"""

import logging
import sys


logger = logging.getLogger(
    "marvin.single_instance"
)


# "Local\" = por sessao de usuario (cada usuario de um
# servidor de terminal tem o seu proprio MARVIN).
NOME_TRAVA = "Local\\MARVIN.AssistenteVirtual"

ERROR_ALREADY_EXISTS = 183

# Usado fora do Windows ou quando a trava nao pode ser criada:
# nesses casos o MARVIN abre normalmente.
SEM_TRAVA = object()

_trava_atual = None


def _kernel32():
    import ctypes
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL(
        "kernel32",
        use_last_error=True,
    )

    kernel32.CreateMutexW.argtypes = [
        ctypes.c_void_p,
        wintypes.BOOL,
        wintypes.LPCWSTR,
    ]
    kernel32.CreateMutexW.restype = wintypes.HANDLE

    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel32.CloseHandle.restype = wintypes.BOOL

    return ctypes, kernel32


def adquirir_trava(nome=NOME_TRAVA):
    """
    Devolve a trava se esta e a unica instancia, None se outra
    instancia ja esta aberta, ou SEM_TRAVA se nao ha como verificar.
    """
    if sys.platform != "win32":
        return SEM_TRAVA

    try:
        ctypes, kernel32 = _kernel32()

        handle = kernel32.CreateMutexW(None, False, nome)
        erro = ctypes.get_last_error()

    except Exception:
        logger.exception("Erro ao verificar instancia unica.")
        return SEM_TRAVA

    if not handle:
        # Falha inesperada: melhor abrir do que ficar sem MARVIN.
        logger.warning(
            "Nao foi possivel criar a trava de instancia unica "
            "(erro %s).",
            erro,
        )
        return SEM_TRAVA

    if erro == ERROR_ALREADY_EXISTS:
        kernel32.CloseHandle(handle)
        return None

    return handle


def liberar_trava(trava):
    if trava is None or trava is SEM_TRAVA:
        return

    try:
        _, kernel32 = _kernel32()
        kernel32.CloseHandle(trava)

    except Exception:
        logger.exception("Erro ao liberar a trava de instancia unica.")


def _avisar_ja_aberto():
    try:
        import ctypes

        MB_ICONINFORMATION = 0x40
        MB_SETFOREGROUND = 0x10000
        MB_TOPMOST = 0x40000

        ctypes.windll.user32.MessageBoxW(
            None,
            "O MARVIN já está aberto.\n\n"
            "Procure o ícone dele na bandeja do Windows, "
            "perto do relógio.",
            "MARVIN",
            MB_ICONINFORMATION | MB_SETFOREGROUND | MB_TOPMOST,
        )

    except Exception:
        pass


def garantir_instancia_unica(avisar=True):
    """
    True se esta instancia pode continuar. A trava fica guardada
    ate o fim do processo.
    """
    global _trava_atual

    if _trava_atual is not None:
        return True

    trava = adquirir_trava()

    if trava is None:
        logger.info(
            "MARVIN ja esta em execucao; "
            "esta nova instancia sera encerrada."
        )

        if avisar:
            _avisar_ja_aberto()

        return False

    _trava_atual = trava
    return True
