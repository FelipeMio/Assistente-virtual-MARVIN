import csv
import datetime
import logging
import os
from pathlib import Path

from .history import registrar_leitura


logger = logging.getLogger(
    "marvin.extensions.goe.monitor"
)


# Horas que realmente possuem dados do monitoramento.
HORA_INICIO_GOE = 8
HORA_FIM_GOE = 20

# Durante a hora seguinte ainda permitimos a leitura
# para consolidar a ultima hora completa (20h).
HORA_CONSOLIDACAO_FINAL = HORA_FIM_GOE + 1


def caminho_csv_goe():
    personalizado = os.getenv(
        "MARVIN_GOE_CSV"
    )

    if personalizado:
        return Path(personalizado)

    return (
        Path.home()
        / "Desktop"
        / "MARVIN_GOE_MONITOR.csv"
    )


def _converter_data(valor):
    valor = str(valor).strip()

    for formato in (
        "%d/%m/%Y",
        "%Y-%m-%d",
    ):
        try:
            return datetime.datetime.strptime(
                valor,
                formato
            ).date()

        except ValueError:
            continue

    raise ValueError(
        f"Data invalida no CSV: {valor}"
    )


def ler_status_goe(arquivo=None):
    arquivo = Path(
        arquivo or caminho_csv_goe()
    )

    if not arquivo.exists():
        return {
            "ok": False,
            "motivo": "arquivo_nao_encontrado",
            "arquivo": str(arquivo),
        }

    with arquivo.open(
        "r",
        encoding="utf-8-sig",
        newline=""
    ) as f:
        leitor = csv.DictReader(f)
        linhas = list(leitor)

    if not linhas:
        return {
            "ok": False,
            "motivo": "csv_vazio",
            "arquivo": str(arquivo),
        }

    leituras = []

    try:
        for linha in linhas:
            data = _converter_data(
                linha["DTREFERENCIA"]
            )

            hora = int(
                str(
                    linha["HH"]
                ).strip()
            )

            qtde_txt = str(
                linha["QTDE"]
            ).strip()

            qtde_txt = (
                qtde_txt
                .replace(".", "")
                .replace(",", "")
            )

            qtde = int(
                qtde_txt
            )

            leituras.append({
                "ok": True,
                "data": data,
                "hora": hora,
                "qtde": qtde,
                "arquivo": str(arquivo),
            })

    except (
        KeyError,
        TypeError,
        ValueError
    ) as exc:
        return {
            "ok": False,
            "motivo": "csv_invalido",
            "erro": str(exc),
            "arquivo": str(arquivo),
        }

    agora = datetime.datetime.now()

    inicio_hora_atual = agora.replace(
        minute=0,
        second=0,
        microsecond=0
    )

    hora_final_esperada = (
        inicio_hora_atual
        - datetime.timedelta(hours=1)
    )

    leitura_final = None
    leitura_parcial = None

    for leitura in leituras:
        momento = datetime.datetime.combine(
            leitura["data"],
            datetime.time(
                hour=leitura["hora"]
            )
        )

        if momento == hora_final_esperada:
            leitura_final = leitura

        if momento == inicio_hora_atual:
            leitura_parcial = leitura

    # Mantemos compatibilidade com o restante
    # da extensao:
    #
    # o status principal continua representando
    # somente a ultima hora COMPLETA.
    if leitura_final is not None:
        status = dict(
            leitura_final
        )

        status["atual"] = True

    else:
        # Ainda nao existe a hora completa esperada.
        # Retornamos a leitura mais recente apenas
        # como informacao historica/parcial.
        status = dict(
            leituras[-1]
        )

        status["atual"] = False

    status["leituras"] = leituras
    status["parcial"] = leitura_parcial
    status["final"] = leitura_final

    return status


class GOEMonitor:

    def __init__(
        self,
        root,
        on_parou,
        on_voltou,
        on_ok=None,
        arquivo=None,
        intervalo_ms=30000,
    ):
        self.root = root

        self.on_parou = on_parou
        self.on_voltou = on_voltou
        self.on_ok = on_ok

        self.arquivo = Path(
            arquivo or caminho_csv_goe()
        )

        self.intervalo_ms = intervalo_ms

        self._ultimo_mtime = None

        # Evita executar duas vezes o mesmo resultado
        # quando o CSV e exportado mais de uma vez
        # dentro da mesma hora.
        self._ultima_leitura_processada = None

        self._em_alerta = False
        self._ativo = True

        # Versao do arquivo cuja leitura falhou; evita repetir
        # o mesmo aviso no log a cada 30 s.
        self._mtime_com_falha = None


    @property
    def em_alerta(self):
        return self._em_alerta


    def _falha_leitura(self, mtime, mensagem, detalhe):
        if mtime == self._mtime_com_falha:
            return

        self._mtime_com_falha = mtime

        logger.warning(
            mensagem,
            detalhe,
        )


    def start(self):
        self.root.after(
            1500,
            self._tick
        )


    def stop(self):
        self._ativo = False


    def _agendar(self):
        if not self._ativo:
            return

        try:
            self.root.after(
                self.intervalo_ms,
                self._tick
            )

        except Exception:
            pass


    def _tick(self):
        if not self._ativo:
            return

        try:
            # -------------------------------------------------
            # MODO DE TESTE
            # Permite simular o GOE sem alterar o CSV real.
            # -------------------------------------------------
            arquivo_teste = (
                Path(__file__).resolve().parent
                / ".goe_test_command"
            )

            if arquivo_teste.exists():
                comando = (
                    arquivo_teste
                    .read_text(encoding="utf-8-sig")
                    .strip()
                    .lower()
                )

                try:
                    arquivo_teste.unlink()
                except Exception:
                    pass

                agora = datetime.datetime.now()

                referencia = (
                    agora.replace(
                        minute=0,
                        second=0,
                        microsecond=0
                    )
                    - datetime.timedelta(hours=1)
                )

                status_teste = {
                    "ok": True,
                    "data": referencia.date(),
                    "hora": referencia.hour,
                    "atual": True,
                    "arquivo": "MODO_TESTE",
                }

                if comando == "parado":
                    status_teste["qtde"] = 0

                    logger.info(
                        "GOE TESTE %02dh -> PARADO",
                        referencia.hour,
                    )

                    self._em_alerta = True
                    self.on_parou(status_teste)

                elif comando == "normal":
                    status_teste["qtde"] = 123456

                    logger.info(
                        "GOE TESTE %02dh -> VOLTOU",
                        referencia.hour,
                    )

                    self._em_alerta = False
                    self.on_voltou(status_teste)

                elif comando == "ok":
                    status_teste["qtde"] = 123456

                    logger.info(
                        "GOE TESTE %02dh -> OK",
                        referencia.hour,
                    )

                    if self.on_ok is not None:
                        self.on_ok(status_teste)

                else:
                    logger.warning(
                        "GOE TESTE comando desconhecido: %s",
                        comando,
                    )

                self._agendar()
                return

            # -------------------------------------------------
            # JANELA OPERACIONAL
            #
            # O GOE possui dados de 08h a 20h.
            # Durante 21h ainda permitimos uma leitura para
            # consolidar a hora final das 20h.
            #
            # De 22h ate 07h o CSV e completamente ignorado.
            # -------------------------------------------------
            agora = datetime.datetime.now()

            if (
                agora.hour < HORA_INICIO_GOE
                or agora.hour > HORA_CONSOLIDACAO_FINAL
            ):
                # Absorve alteracoes feitas pelo agendador
                # durante a madrugada para que elas nao sejam
                # processadas quando a janela reabrir.
                try:
                    if self.arquivo.exists():
                        self._ultimo_mtime = (
                            self.arquivo
                            .stat()
                            .st_mtime_ns
                        )
                except Exception:
                    pass

                self._agendar()
                return

            if not self.arquivo.exists():
                self._agendar()
                return

            mtime = (
                self.arquivo
                .stat()
                .st_mtime_ns
            )

            # O Navicat ainda nao gerou
            # um novo resultado.
            if mtime == self._ultimo_mtime:
                self._agendar()
                return

            # O mtime so e marcado como processado depois de
            # uma leitura valida. Se o arquivo estiver bloqueado
            # (Excel/Navicat) ou ainda sendo gravado, a leitura
            # e repetida no proximo ciclo em vez de descartada.
            try:
                status = ler_status_goe(
                    self.arquivo
                )

            except OSError as exc:
                self._falha_leitura(
                    mtime,
                    "Nao foi possivel ler o CSV (nova tentativa "
                    "no proximo ciclo): %s",
                    exc,
                )

                self._agendar()
                return

            if not status.get("ok"):
                self._falha_leitura(
                    mtime,
                    "CSV invalido (nova tentativa no "
                    "proximo ciclo): %s",
                    status,
                )

                self._agendar()
                return

            self._ultimo_mtime = mtime
            self._mtime_com_falha = None

            # -------------------------------------------------
            # HISTORICO
            # Uma leitura valida deve ser preservada mesmo
            # quando ja nao e mais a ultima hora completa.
            # -------------------------------------------------
            try:
                # O CSV pode conter simultaneamente:
                #
                # - horas anteriores finalizadas;
                # - a hora atual ainda parcial.
                #
                # Todas entram no dashboard.
                # O alerta, porem, continua usando
                # somente a ultima hora completa.
                for leitura in status.get(
                    "leituras",
                    [status],
                ):
                    registrar_leitura(
                        leitura,
                        exigir_atual=False,
                    )

            except Exception:
                logger.exception(
                    "Erro ao salvar historico."
                )

            # -------------------------------------------------
            # DEDUPLICACAO
            #
            # Duas exportacoes podem conter exatamente a mesma
            # ultima hora completa. Nesse caso o historico ja
            # foi atualizado acima, mas nao repetimos log,
            # aviso nem callback.
            # -------------------------------------------------
            chave_leitura = (
                str(
                    status.get("data")
                ),
                status.get("hora"),
                status.get("qtde"),
                bool(
                    status.get("atual")
                ),
            )

            if (
                chave_leitura
                == self._ultima_leitura_processada
            ):
                self._agendar()
                return

            self._ultima_leitura_processada = (
                chave_leitura
            )

            # Resultado antigo pode entrar no historico,
            # mas nunca deve gerar alerta.
            if not status.get("atual"):
                parcial = status.get(
                    "parcial"
                )

                if parcial is not None:
                    logger.info(
                        "Parcial registrado: %02dh -> %s registros",
                        parcial.get("hora", 0),
                        parcial.get("qtde", 0),
                    )

                else:
                    logger.info(
                        "Leitura historica registrada: %02dh",
                        status.get("hora", 0),
                    )

                self._agendar()
                return

            qtde = status["qtde"]

            logger.info(
                "%02dh -> %s registros",
                status["hora"],
                qtde,
            )

            # -----------------------------------------
            # GOE PARADO
            # -----------------------------------------
            if qtde == 0:

                if not self._em_alerta:
                    self._em_alerta = True

                    self.on_parou(
                        status
                    )

            # -----------------------------------------
            # GOE FUNCIONANDO
            # -----------------------------------------
            else:

                if self._em_alerta:
                    self._em_alerta = False

                    self.on_voltou(
                        status
                    )

                elif self.on_ok is not None:
                    # Um novo CSV valido foi gerado e
                    # o GOE continua normal.
                    self.on_ok(
                        status
                    )

        except Exception:
            logger.exception(
                "Erro no monitor."
            )

        self._agendar()
