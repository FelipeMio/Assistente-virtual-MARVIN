import datetime

import pytest

from marvin.reminders import ReminderQueue, ReminderService


# Datas de referencia (novembro de 2026)
SEX = datetime.date(2026, 11, 13)
SAB = datetime.date(2026, 11, 14)
DOM = datetime.date(2026, 11, 15)
SEG = datetime.date(2026, 11, 16)


def em(data, hora, minuto=0, segundo=0):
    return datetime.datetime.combine(
        data,
        datetime.time(hora, minuto, segundo),
    )


def tarefa(data, hora="10:00", rep="Nunca", lembrado=0):
    # (id, texto, descricao, data, hora, recorrencia, concluida, lembrado)
    return (1, "Tarefa", "", data.isoformat(), hora, rep, 0, lembrado)


due = ReminderService.is_due


# ============================================================
# TAREFAS COMUNS
# ============================================================

class TestTarefaComum:

    def test_antes_do_horario_nao_lembra(self):
        assert not due(tarefa(SEX), em(SEX, 9, 59))

    def test_no_horario_lembra(self):
        assert due(tarefa(SEX), em(SEX, 10, 0))

    def test_continua_lembrando_ate_concluir_ou_adiar(self):
        # Ex.: o computador ficou bloqueado a manha toda.
        assert due(tarefa(SEX), em(SEX, 15, 0))

    def test_vencida_ontem_continua_pendente(self):
        assert due(tarefa(SEX), em(SAB, 8, 0))

    def test_data_futura_nao_lembra(self):
        assert not due(tarefa(SAB), em(SEX, 23, 0))

    def test_flag_lembrado_nao_esconde_tarefa_comum(self):
        # Se o MARVIN foi fechado com o alerta aberto,
        # o lembrete precisa voltar na proxima execucao.
        assert due(tarefa(SEX, lembrado=1), em(SEX, 11, 0))


# ============================================================
# TAREFAS RECORRENTES
# ============================================================

class TestRecorrente:

    def test_todo_dia_lembra_na_janela_de_90_segundos(self):
        assert due(tarefa(SEX, rep="Todo dia"), em(SEX, 10, 0, 30))

    def test_todo_dia_lembra_se_o_pc_estava_dormindo(self):
        # Antes a janela era de 90 s: com o PC suspenso
        # as 10:00 o lembrete do dia se perdia.
        assert due(tarefa(SEX, rep="Todo dia"), em(SEX, 11, 30))

    def test_todo_dia_nao_lembra_horas_depois(self):
        assert not due(tarefa(SEX, rep="Todo dia"), em(SEX, 12, 1))

    def test_flag_lembrado_evita_repetir_a_mesma_ocorrencia(self):
        assert not due(
            tarefa(SEX, rep="Todo dia", lembrado=1),
            em(SEX, 10, 0, 10),
        )

    def test_toda_semana_lembra_no_mesmo_dia_da_semana(self):
        assert due(tarefa(SEX, rep="Toda semana"), em(SEX, 10, 0))

    def test_toda_semana_espera_a_proxima_data(self):
        proxima = SEX + datetime.timedelta(days=7)
        assert not due(tarefa(proxima, rep="Toda semana"), em(SEX, 10, 0))

    @pytest.mark.parametrize(
        "rep, dia, esperado",
        [
            ("Seg a Sex", SEG, True),
            ("Seg a Sex", SAB, False),
            ("Seg/Qua/Sex", SEX, True),
            ("Seg/Qua/Sex", SEG + datetime.timedelta(days=1), False),
            ("Fins de semana", DOM, True),
            ("Fins de semana", SEG, False),
        ],
    )
    def test_dias_permitidos(self, rep, dia, esperado):
        assert due(tarefa(SEX, rep=rep), em(dia, 10, 0)) is esperado

    def test_recorrencia_desconhecida_nao_lembra(self):
        assert not due(tarefa(SEX, rep="A cada lua cheia"), em(SEX, 10, 0))


# ============================================================
# RECORRENTES COM ultimo_lembrete (formato do servico)
# ============================================================

def lembrete(data, hora="10:00", rep="Todo dia", ultimo=None, hora_base="10:00"):
    # Formato de db_listar_lembretes(): + ultimo_lembrete, hora_base
    return tarefa(data, hora, rep) + (ultimo, hora_base)


class TestOcorrencia:

    def test_lembra_ocorrencia_ainda_nao_exibida(self):
        assert due(lembrete(SEX), em(SEX, 10, 30))

    def test_nao_repete_ocorrencia_ja_exibida(self):
        row = lembrete(SEX, ultimo="2026-11-13 10:00")
        assert not due(row, em(SEX, 10, 30))

    def test_lembra_no_dia_seguinte_mesmo_sem_concluir(self):
        # Ignorou ontem: a data gravada ficou para tras.
        row = lembrete(SEX, ultimo="2026-11-13 10:00")
        assert due(row, em(SAB, 10, 0))

    def test_adiada_hoje_lembra_no_novo_horario(self):
        row = lembrete(SEX, hora="10:15", ultimo="2026-11-13 10:00")
        assert not due(row, em(SEX, 10, 10))
        assert due(row, em(SEX, 10, 15))

    def test_adiada_ontem_volta_ao_horario_original(self):
        # Adiou para 10:15 na sexta e nao concluiu.
        row = lembrete(SEX, hora="10:15", ultimo="2026-11-13 10:15")
        assert due(row, em(SAB, 10, 0))
        assert ReminderService.occurrence_key(row, em(SAB, 10, 0)) == "2026-11-14 10:00"

    def test_chave_da_ocorrencia(self):
        assert ReminderService.occurrence_key(lembrete(SEX), em(SEX, 10, 0)) == "2026-11-13 10:00"
        assert ReminderService.occurrence_key(tarefa(SEX), em(SAB, 9, 0)) == "2026-11-13 10:00"

    def test_comum_ignora_ultimo_lembrete(self):
        row = tarefa(SEX) + ("2026-11-13 10:00", "10:00")
        assert due(row, em(SEX, 15, 0))


# ============================================================
# DADOS INVALIDOS
# ============================================================

@pytest.mark.parametrize(
    "row",
    [
        (1, "curta demais"),
        (1, "T", "", "2026-13-40", "10:00", "Nunca", 0, 0),
        (1, "T", "", "2026-11-13", "25:99", "Nunca", 0, 0),
        (1, "T", "", None, "10:00", "Nunca", 0, 0),
        (1, "T", "", "2026-11-13", None, "Nunca", 0, 0),
    ],
)
def test_linha_invalida_nao_quebra_o_servico(row):
    assert due(row, em(SEX, 12, 0)) is False


# ============================================================
# FILA
# ============================================================

def test_fila_de_lembretes():
    fila = ReminderQueue()

    assert not fila
    assert fila.peek() is None
    assert fila.pop_current() is None

    a = tarefa(SEX)
    b = (2,) + tarefa(SEX)[1:]

    fila.append(a)
    fila.append(b)

    assert len(fila) == 2
    assert fila.contains_task_id(2)
    assert not fila.contains_task_id(3)
    assert fila.peek() is a
    assert fila.pop_current() is a
    assert list(fila) == [b]

    fila.clear()
    assert not fila


# ============================================================
# M-3: lembrete lido pela thread pode estar desatualizado
# ============================================================

class TestStillValid:

    valido = staticmethod(ReminderService.still_valid)

    def test_sem_mudanca_continua_valido(self):
        row = tarefa(SEX)
        assert self.valido(row, row)

    def test_tarefa_excluida(self):
        assert not self.valido(tarefa(SEX), None)

    def test_tarefa_concluida(self):
        antiga = tarefa(SEX)
        atual = antiga[:6] + (1, 1)
        assert not self.valido(antiga, atual)

    def test_tarefa_adiada(self):
        assert not self.valido(tarefa(SEX), tarefa(SEX, hora="10:15"))

    def test_recorrente_avancou_para_proxima_data(self):
        antiga = tarefa(SEX, rep="Todo dia")
        atual = tarefa(SAB, rep="Todo dia")
        assert not self.valido(antiga, atual)

    def test_recorrente_ja_lembrada(self):
        antiga = tarefa(SEX, rep="Todo dia")
        atual = tarefa(SEX, rep="Todo dia", lembrado=1)
        assert not self.valido(antiga, atual)

    def test_comum_ja_lembrada_continua_valida(self):
        # Tarefa comum vencida volta a cada execucao
        # ate ser concluida ou adiada.
        antiga = tarefa(SEX)
        atual = tarefa(SEX, lembrado=1)
        assert self.valido(antiga, atual)


# ============================================================
# AGENDAMENTO (thread principal, via root.after)
# ============================================================

PASSADO = datetime.date(2000, 1, 1)
FUTURO = datetime.date(2999, 1, 1)


class FakeRoot:
    """Imita root.after/after_cancel sem abrir janela."""

    def __init__(self):
        self.jobs = {}
        self._next = 0
        self.destroyed = False

    def after(self, ms, func):
        if self.destroyed:
            import tkinter
            raise tkinter.TclError("application has been destroyed")

        self._next += 1
        job = f"after#{self._next}"
        self.jobs[job] = func
        return job

    def after_cancel(self, job):
        self.jobs.pop(job, None)

    def run_pending(self):
        jobs = list(self.jobs.items())
        self.jobs.clear()

        for _job, func in jobs:
            func()


def _service(rows, entregues, **kw):
    root = FakeRoot()

    service = ReminderService(
        root,
        list_tasks=lambda apenas_pendentes=True: rows,
        on_due=entregues.append,
        **kw,
    )

    return root, service


class TestAgendamento:

    def test_start_agenda_e_stop_cancela(self):
        root, service = _service([], [])

        service.start()
        assert service.running
        assert len(root.jobs) == 1

        service.stop()
        assert not service.running
        assert root.jobs == {}

    def test_start_duas_vezes_nao_duplica(self):
        root, service = _service([], [])

        service.start()
        service.start()

        assert len(root.jobs) == 1

    def test_ciclo_entrega_vencidas_e_reagenda(self):
        entregues = []
        vencida = tarefa(PASSADO)
        futura = tarefa(FUTURO)
        root, service = _service([vencida, futura], entregues)

        service.start()
        root.run_pending()

        assert entregues == [vencida]
        assert len(root.jobs) == 1

    def test_erro_ao_listar_nao_para_o_servico(self):
        root = FakeRoot()

        def quebra(apenas_pendentes=True):
            raise RuntimeError("banco ocupado")

        service = ReminderService(root, list_tasks=quebra, on_due=lambda r: None)

        service.start()
        root.run_pending()

        assert service.running
        assert len(root.jobs) == 1

    def test_erro_em_uma_tarefa_nao_bloqueia_as_outras(self):
        entregues = []
        a = tarefa(PASSADO, hora="09:00")
        b = tarefa(PASSADO, hora="10:00")

        def on_due(row):
            if row is a:
                raise RuntimeError("falhou")
            entregues.append(row)

        root = FakeRoot()
        service = ReminderService(
            root,
            list_tasks=lambda apenas_pendentes=True: [a, b],
            on_due=on_due,
        )

        service.check_now()

        assert entregues == [b]

    def test_janela_destruida_encerra_sem_erro(self):
        root, service = _service([], [])
        root.destroyed = True

        service.start()

        assert not service.running

    def test_stop_durante_o_ciclo_nao_reagenda(self):
        root = FakeRoot()
        service = None

        def on_due(row):
            service.stop()

        service = ReminderService(
            root,
            list_tasks=lambda apenas_pendentes=True: [tarefa(PASSADO)],
            on_due=on_due,
        )

        service.start()
        root.run_pending()

        assert root.jobs == {}

