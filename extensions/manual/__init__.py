"""
Extensao "Manual": um manual por tarefa, com busca.

Pensada para quem cobre as ferias ou tem duvida sobre uma
demanda: digita a pergunta e ve o passo a passo da tarefa,
com os prints so como apoio para achar as opcoes no sistema.

O conteudo NAO fica no projeto. Fica em
    %USERPROFILE%\\.marvin\\manual\\manuais.json
    %USERPROFILE%\\.marvin\\manual\\imagens\\
(veja ferramentas/gerar_manual.py e o formato em indice.py).
"""

import logging
from pathlib import Path

from .indice import carregar_manuais


logger = logging.getLogger("marvin.extensions.manual")

PASTA_MANUAL = Path.home() / ".marvin" / "manual"


def iniciar_extensao(comp):
    dados = carregar_manuais(PASTA_MANUAL)

    if not dados:
        logger.info(
            "Manual nao configurado em %s (falta manuais.json).",
            PASTA_MANUAL,
        )
        return None

    def abrir(consulta=""):
        # Rele os manuais: uma edicao no manuais.json
        # ja aparece na proxima vez que abrir.
        atual = carregar_manuais(PASTA_MANUAL) or dados

        try:
            from .janela import abrir_manual

            abrir_manual(comp, atual, PASTA_MANUAL, consulta)

        except Exception:
            logger.exception("Erro ao abrir o manual.")

    comp.register_action("Manual", abrir)

    # Usado pelo painel do MARVIN e pela bandeja.
    try:
        comp.abrir_manual = abrir
    except Exception:
        pass

    logger.info(
        "Manual carregado: %s tarefas.",
        len(dados["manuais"]),
    )

    return None
