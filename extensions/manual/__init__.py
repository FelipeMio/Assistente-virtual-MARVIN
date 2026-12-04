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

import datetime
import logging
from pathlib import Path

from . import rotina

from .indice import carregar_manuais, manuais_do_arquivo


logger = logging.getLogger("marvin.extensions.manual")

PASTA_MANUAL = Path.home() / ".marvin" / "manual"

# Quanto tempo depois de iniciar o MARVIN a janela e montada (escondida).
PRE_CARREGAR_MS = 8000

# Rotina do dia: primeira verificacao e intervalo entre verificacoes.
ROTINA_INICIO_MS = 20 * 1000
ROTINA_INTERVALO_MS = 5 * 60 * 1000


def iniciar_extensao(comp):
    dados = carregar_manuais(PASTA_MANUAL)

    if not dados:
        logger.info(
            "Manual nao configurado em %s (falta manuais.json).",
            PASTA_MANUAL,
        )
        return None

    def abrir(consulta="", manual_id=None):
        # Rele os manuais: uma edicao no manuais.json
        # ja aparece na proxima vez que abrir.
        atual = carregar_manuais(PASTA_MANUAL) or dados

        try:
            from .janela import abrir_manual

            abrir_manual(comp, atual, PASTA_MANUAL, consulta, manual_id)

        except Exception:
            logger.exception("Erro ao abrir o manual.")

    def esta_aberto():
        from . import janela

        j = janela._janela_aberta

        try:
            return j is not None and j.esta_aberta()
        except Exception:
            return False

    def guias_para_arquivos(nomes):
        """
        [{"id", "titulo"}] dos manuais que explicam os arquivos
        (usado pelo aviso do B2B para mostrar "Como fazer").
        """
        atual = carregar_manuais(PASTA_MANUAL) or dados
        guias = []

        for nome in nomes or []:
            for manual in manuais_do_arquivo(atual, nome):
                if all(g["id"] != manual["id"] for g in guias):
                    guias.append({"id": manual["id"], "titulo": manual["titulo"]})

        return guias

    comp.register_action("Manual", abrir)

    # Usado pelo painel do MARVIN e pela bandeja.
    try:
        comp.abrir_manual = abrir
        comp.manual_para_arquivos = guias_para_arquivos
        comp.manual_esta_aberto = esta_aberto
    except Exception:
        pass

    def preparar():
        # Monta a janela escondida com o MARVIN ja aberto e
        # parado: o primeiro clique em "Manual" fica rapido.
        try:
            from .janela import preparar_manual

            preparar_manual(
                comp, carregar_manuais(PASTA_MANUAL) or dados, PASTA_MANUAL,
            )
        except Exception:
            logger.exception("Erro ao pre-carregar o manual.")

    try:
        comp.root.after(PRE_CARREGAR_MS, preparar)
    except Exception:
        pass

    _ligar_checklist(comp, abrir, dados)

    logger.info(
        "Manual carregado: %s tarefas.",
        len(dados["manuais"]),
    )

    return None


# ------------------------------------------------------------------
# Rotina do dia (checklist + manual)
# ------------------------------------------------------------------

def _ligar_checklist(comp, abrir, dados):
    try:
        from marvin import checklist
    except Exception:
        logger.info("Checklist indisponivel: rotina do manual desligada.")
        return

    def atuais():
        return carregar_manuais(PASTA_MANUAL) or dados

    registrar = getattr(checklist, "registrar_manual", None)

    if not callable(registrar):
        logger.info("Checklist sem ligacao com o manual (versao antiga).")
        return

    registrar(
        listar=lambda: [(m["id"], m["titulo"]) for m in atuais()["manuais"]],
        abrir=lambda manual_id: abrir(manual_id=manual_id),
        rotina=lambda: rotina.ler_rotina(atuais()),
    )

    def ocupado():
        try:
            return bool(getattr(comp, "_reminder_queue", None)) or (
                getattr(comp, "state", "") == "alert"
            )
        except Exception:
            return False

    def verificar():
        proxima = ROTINA_INTERVALO_MS

        try:
            if ocupado():
                proxima = 60 * 1000
                return

            agora = datetime.datetime.now()
            hoje = agora.date().isoformat()
            estado = rotina.ler_estado(PASTA_MANUAL)
            itens = checklist.listar_hoje()
            dados_atuais = atuais()
            textos = [i["texto"] for i in rotina.ler_rotina(dados_atuais)]

            acao = rotina.decidir(
                agora, estado, itens,
                rotina.hora_do_lembrete(dados_atuais), textos,
            )

            if acao == "abrir":
                estado["aberto_em"] = hoje
                rotina.salvar_estado(PASTA_MANUAL, estado)

                comp._show_marvin()
                checklist.abrir_checklist(comp.root)
                comp.say(
                    ("Bom dia! " if agora.hour < 12 else "")
                    + "Abri a rotina de hoje no checklist.",
                    "talking",
                    5000,
                )

            elif acao == "lembrar":
                estado["lembrado_em"] = hoje
                rotina.salvar_estado(PASTA_MANUAL, estado)

                comp._show_marvin()
                comp.say(
                    rotina.frase_do_lembrete(
                        rotina.pendentes_da_rotina(itens, textos)
                    ),
                    "talking",
                    10000,
                )

        except Exception:
            logger.exception("Erro na rotina do dia.")

        finally:
            try:
                comp.root.after(proxima, verificar)
            except Exception:
                pass

    try:
        comp.root.after(ROTINA_INICIO_MS, verificar)
    except Exception:
        pass
