import datetime
import logging
import tkinter as tk


logger = logging.getLogger(
    "marvin.reminders"
)


class ReminderQueue:
    """
    Fila dos lembretes atualmente ativos.

    Implementa as operacoes basicas de uma lista
    para manter compatibilidade temporaria com
    componentes antigos do MARVIN.
    """

    def __init__(self):
        self._items = []


    def __bool__(self):
        return bool(
            self._items
        )


    def __len__(self):
        return len(
            self._items
        )


    def __iter__(self):
        return iter(
            self._items
        )


    def __getitem__(
        self,
        index,
    ):
        return self._items[
            index
        ]


    def append(
        self,
        row,
    ):
        self._items.append(
            row
        )


    def pop(
        self,
        index=-1,
    ):
        return self._items.pop(
            index
        )


    def clear(self):
        self._items.clear()


    def peek(self):
        if not self._items:
            return None

        return self._items[0]


    def pop_current(self):
        if not self._items:
            return None

        return self._items.pop(0)


    def contains_task_id(
        self,
        task_id,
    ):
        return any(
            row[0] == task_id
            for row in self._items
        )



class ReminderService:
    """
    Verifica periodicamente as tarefas pendentes e
    entrega os lembretes vencidos para a interface.

    Roda na thread principal do Tkinter, agendado com
    root.after(). Antes usava uma thread separada que
    chamava root.after() de fora da thread principal,
    o que o Tkinter nao garante e pode travar o app de
    forma rara e dificil de reproduzir. A consulta ao
    banco e instantanea, entao nao pesa na interface.
    """

    def __init__(
        self,
        root,
        *,
        list_tasks,
        on_due,
        poll_seconds=1.0,
    ):
        self.root = root
        self._list_tasks = list_tasks
        self._on_due = on_due

        # Fila dos lembretes entregues para a UI.
        self.queue = ReminderQueue()

        self.poll_seconds = float(
            poll_seconds
        )

        self._running = False
        self._job = None


    @property
    def running(self):
        return self._running


    def start(self):
        if self._running:
            return

        self._running = True
        self._schedule()


    def stop(self):
        self._running = False

        job = self._job
        self._job = None

        if job is None:
            return

        try:
            self.root.after_cancel(
                job
            )

        except Exception:
            pass


    def _schedule(self):
        try:
            self._job = self.root.after(
                max(1, int(self.poll_seconds * 1000)),
                self._tick,
            )

        except tk.TclError:
            # Janela ja destruida (encerrando o app).
            self._running = False
            self._job = None


    def _tick(self):
        self._job = None

        if not self._running:
            return

        try:
            self.check_now()

        except Exception:
            logger.exception(
                "Erro ao verificar lembretes."
            )

        finally:
            if self._running:
                self._schedule()


    def check_now(self, now=None):
        """
        Verifica as tarefas uma vez e entrega as vencidas.

        Um erro em uma tarefa nao impede as outras de
        serem lembradas.
        """
        now = now or datetime.datetime.now()

        try:
            rows = self._list_tasks(
                apenas_pendentes=True
            )

        except Exception:
            logger.exception(
                "Erro ao listar lembretes."
            )

            return

        for row in rows:
            if not self.is_due(row, now):
                continue

            try:
                self._on_due(row)

            except Exception:
                logger.exception(
                    "Erro ao exibir lembrete."
                )


    # Quanto tempo depois do horario uma ocorrencia
    # recorrente ainda e lembrada. Cobre o PC suspenso,
    # bloqueado ou o MARVIN fechado na hora exata.
    RECURRENT_GRACE_SECONDS = 2 * 60 * 60


    @staticmethod
    def _campos(row):
        """
        Separa a linha da tarefa.

        Aceita o formato de db_listar() (8 campos) ou o de
        db_listar_lembretes() (10 campos, com
        ultimo_lembrete e hora_base no fim).
        """
        (
            tid,
            texto,
            desc,
            data,
            hora,
            rep,
            conc,
            lemb,
        ) = row[:8]

        extra = len(row) >= 10

        ultimo = row[8] if extra else None
        hora_base = row[9] if extra else None

        return (
            data,
            hora,
            rep,
            lemb,
            extra,
            ultimo,
            hora_base,
        )


    @classmethod
    def occurrence(
        cls,
        row,
        now,
    ):
        """
        Data e hora da ocorrencia que vale para `now`,
        ou None se a tarefa nao tem ocorrencia hoje.

        - Tarefa comum: a data/hora gravadas.
        - Recorrente: hoje, no horario gravado se a
          ocorrencia de hoje foi adiada; senao no
          horario original (hora_base).
        """
        try:
            (
                data,
                hora,
                rep,
                _lemb,
                _extra,
                _ultimo,
                hora_base,
            ) = cls._campos(row)

            data_original = datetime.date.fromisoformat(data)

        except (TypeError, ValueError, IndexError):
            return None

        hoje_data = now.date()

        if hoje_data < data_original:
            return None

        if rep == "Nunca":
            data_lembrete = data_original
            hora_s = hora

        else:
            if not cls.should_remind(
                rep,
                data,
                now,
                now.strftime("%Y-%m-%d"),
            ):
                return None

            data_lembrete = hoje_data

            # Adiada num dia anterior e nao concluida:
            # volta ao horario original.
            if data_original < hoje_data and hora_base:
                hora_s = hora_base

            else:
                hora_s = hora

        try:
            hora_obj = (
                datetime.datetime
                .strptime(str(hora_s)[:5], "%H:%M")
                .time()
            )

        except (TypeError, ValueError):
            return None

        return datetime.datetime.combine(
            data_lembrete,
            hora_obj,
        )


    @classmethod
    def occurrence_key(
        cls,
        row,
        now,
    ):
        """Chave "AAAA-MM-DD HH:MM" da ocorrencia atual."""
        dt = cls.occurrence(row, now)

        if dt is None:
            return None

        return dt.strftime("%Y-%m-%d %H:%M")


    @classmethod
    def is_due(
        cls,
        row,
        now,
    ):
        """
        Decide se a tarefa `row` deve ser lembrada em `now`.

        Funcao pura (sem banco e sem Tk) para poder ser testada.
        """
        try:
            (
                _data,
                _hora,
                rep,
                lemb,
                extra,
                ultimo,
                _hora_base,
            ) = cls._campos(row)

        except (TypeError, ValueError, IndexError):
            return False

        task_dt = cls.occurrence(row, now)

        if task_dt is None:
            return False

        diff = (now - task_dt).total_seconds()

        # Tarefa comum:
        # depois que vence, continua pendente ate
        # o usuario concluir ou adiar.
        if rep == "Nunca":
            return diff >= 0

        # Tarefa recorrente: lembra uma vez por ocorrencia,
        # mesmo que o PC estivesse dormindo na hora exata.
        if not (0 <= diff <= cls.RECURRENT_GRACE_SECONDS):
            return False

        if extra:
            return ultimo != task_dt.strftime("%Y-%m-%d %H:%M")

        # Formato antigo (sem ultimo_lembrete).
        return not lemb


    @staticmethod
    def still_valid(
        stale_row,
        current_row,
    ):
        """
        Confere se um lembrete lido pela thread ainda vale.

        A thread le o banco e so depois a thread do Tk exibe
        o lembrete. Se nesse intervalo o usuario concluiu,
        adiou, editou ou excluiu a tarefa, `stale_row` esta
        desatualizada e o alerta nao deve aparecer.

        `current_row` e a mesma tarefa relida do banco
        (None se foi excluida). Funcao pura, testavel.
        """
        if current_row is None:
            return False

        try:
            data_antiga = stale_row[3]
            hora_antiga = stale_row[4]

            (
                _tid,
                _texto,
                _desc,
                data,
                hora,
                rep,
                conc,
                lemb,
            ) = current_row

        except Exception:
            return False

        if conc:
            return False

        # Adiada, editada ou recorrente ja avancada
        # para a proxima ocorrencia.
        if (data, hora) != (data_antiga, hora_antiga):
            return False

        # Recorrente cuja ocorrencia ja foi lembrada.
        if rep != "Nunca" and lemb:
            return False

        return True


    @staticmethod
    def should_remind(
        rep,
        data,
        now,
        today,
    ):
        if rep == "Nunca":
            return (
                data == today
            )

        if rep == "Todo dia":
            return True

        if rep == "Toda semana":
            try:
                return (
                    datetime.date
                    .fromisoformat(
                        data
                    )
                    .weekday()
                    == now.weekday()
                )

            except Exception:
                return False

        if rep == "Seg/Qua/Sex":
            return (
                now.weekday()
                in (
                    0,
                    2,
                    4,
                )
            )

        if rep == "Seg a Sex":
            return (
                now.weekday() < 5
            )

        if rep == "Fins de semana":
            return (
                now.weekday() >= 5
            )

        return False
