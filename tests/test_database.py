import datetime
import importlib
import sys

import pytest


@pytest.fixture
def database(
    tmp_path,
    monkeypatch,
):
    """
    Importa marvin.database usando uma HOME
    temporaria.

    Assim nenhum teste acessa ~/.marvin
    real do usuario.
    """

    fake_home = (
        tmp_path
        / "fake_user"
    )

    fake_home.mkdir()

    # Windows.
    monkeypatch.setenv(
        "USERPROFILE",
        str(fake_home),
    )

    # Linux/macOS e fallback.
    monkeypatch.setenv(
        "HOME",
        str(fake_home),
    )

    # Garante import limpo.
    sys.modules.pop(
        "marvin.database",
        None,
    )

    db = importlib.import_module(
        "marvin.database"
    )

    expected_parent = (
        fake_home
        / ".marvin"
    )

    assert (
        db.DB_F.parent
        == expected_parent
    )

    yield db

    db.con.close()

    sys.modules.pop(
        "marvin.database",
        None,
    )


def _create_task(
    db,
    recurrence="Nunca",
    priority="Normal",
):
    date = (
        datetime.date.today()
        + datetime.timedelta(
            days=30
        )
    )

    db.db_criar(
        texto="Tarefa teste",
        descricao="",
        data=date.isoformat(),
        hora="09:30",
        recorrencia=recurrence,
        prioridade=priority,
    )

    rows = db.db_listar()

    assert len(rows) == 1

    return (
        rows[0][0],
        date,
    )


def test_complete_and_reopen_task(
    database
):
    db = database

    tid, _ = _create_task(
        db,
        recurrence="Nunca",
        priority="Alta",
    )

    db.db_concluir(tid)

    task = db.db_listar()[0]

    assert task[6] == 1
    assert task[7] == 1

    history = (
        db.db_historico_conclusoes()
    )

    assert len(history) == 1

    item = history[0]

    assert item[1] == tid
    assert item[2] == "Tarefa teste"
    assert item[3] == "Nunca"
    assert item[4] == "Alta"

    assert db.db_streak_hoje() == 1

    db.db_desconcluir(tid)

    task = db.db_listar()[0]

    assert task[6] == 0

    assert (
        db.db_historico_conclusoes()
        == []
    )

    assert db.db_streak_hoje() == 0


def test_daily_task_advances_date(
    database
):
    db = database

    tid, original = _create_task(
        db,
        recurrence="Todo dia",
    )

    db.db_concluir(tid)

    task = db.db_listar()[0]

    expected = (
        original
        + datetime.timedelta(days=1)
    )

    # Tarefa recorrente continua pendente.
    assert task[6] == 0

    # Deve poder lembrar novamente.
    assert task[7] == 0

    assert task[3] == expected.isoformat()
    assert task[4] == "09:30"

    history = (
        db.db_historico_conclusoes()
    )

    assert len(history) == 1
    assert history[0][1] == tid
    assert history[0][3] == "Todo dia"

    assert db.db_streak_hoje() == 1


@pytest.mark.parametrize(
    "recurrence,allowed",
    [
        (
            "Seg/Qua/Sex",
            {0, 2, 4},
        ),
        (
            "Seg a Sex",
            {0, 1, 2, 3, 4},
        ),
        (
            "Fins de semana",
            {5, 6},
        ),
    ],
)
def test_recurring_weekdays(
    database,
    recurrence,
    allowed,
):
    db = database

    original = (
        datetime.date.today()
        + datetime.timedelta(
            days=30
        )
    )

    result = (
        db._proxima_data_recorrente(
            original.isoformat(),
            recurrence,
            original.isoformat(),
        )
    )

    assert result is not None
    assert result > original
    assert result.weekday() in allowed


# ============================================================
# A-1: flag "lembrado" presa em tarefas recorrentes
# ============================================================

def test_reset_lembrado_recorrentes_libera_so_recorrentes_pendentes(
    database,
):
    db = database

    hoje = datetime.date.today().isoformat()

    for texto, recorrencia in (
        ("diaria", "Todo dia"),
        ("comum", "Nunca"),
        ("concluida", "Todo dia"),
    ):
        db.db_criar(texto, "", hoje, "09:00", recorrencia)

    ids = {row[1]: row[0] for row in db.db_listar()}

    for tid in ids.values():
        db.db_marcar_lembrado(tid)

    # Concluida: marca direto, sem avancar a recorrencia.
    db.cursor.execute(
        "UPDATE tarefas SET concluida=1 WHERE id=?",
        (ids["concluida"],),
    )
    db.con.commit()

    assert db.db_reset_lembrado_recorrentes() == 1

    lembrado = {row[1]: row[7] for row in db.db_listar()}

    assert lembrado["diaria"] == 0
    assert lembrado["comum"] == 1
    assert lembrado["concluida"] == 1

    # Idempotente.
    assert db.db_reset_lembrado_recorrentes() == 0


def test_obter_linha_mesmo_formato_de_listar(database):
    db = database

    tid, _ = _create_task(db)

    assert db.db_obter_linha(tid) == db.db_listar()[0]

    db.db_excluir(tid)

    assert db.db_obter_linha(tid) is None


def _id_por_texto(database, texto):
    return database.cursor.execute(
        "SELECT id FROM tarefas WHERE texto=?",
        (texto,),
    ).fetchone()[0]


def test_lembrete_registra_a_ocorrencia(database):
    database.db_criar("Lanche", "", "2026-11-13", "10:00", "Todo dia")
    tid = _id_por_texto(database, "Lanche")

    database.db_marcar_lembrado(tid, "2026-11-13 10:00")

    row = [r for r in database.db_listar_lembretes() if r[0] == tid][0]

    assert len(row) == 10
    assert row[7] == 1
    assert row[8] == "2026-11-13 10:00"
    assert row[9] == "10:00"


def test_recorrente_adiada_volta_ao_horario_original(database):
    database.db_criar("Lanche", "", "2026-11-13", "10:00", "Todo dia")
    tid = _id_por_texto(database, "Lanche")

    database.db_adiar(tid, "2026-11-13", "10:15")

    # No mesmo dia o adiamento continua valendo.
    assert database.db_normalizar_recorrentes(datetime.date(2026, 11, 13)) == 0

    # No dia seguinte volta para 10:00.
    assert database.db_normalizar_recorrentes(datetime.date(2026, 11, 14)) == 1
    assert database.db_obter_linha(tid)[4] == "10:00"


def test_comum_adiada_nao_e_normalizada(database):
    database.db_criar("Boleto", "", "2026-11-13", "10:00", "Nunca")
    tid = _id_por_texto(database, "Boleto")

    database.db_adiar(tid, "2026-11-13", "10:15")

    assert database.db_normalizar_recorrentes(datetime.date(2026, 11, 14)) == 0
    assert database.db_obter_linha(tid)[4] == "10:15"


def test_edicao_aceita_campos_de_lembrete(database):
    database.db_criar("Lanche", "", "2026-11-13", "10:00", "Todo dia")
    tid = _id_por_texto(database, "Lanche")

    database.db_alterar(tid, "lembrado", 0)
    database.db_alterar(tid, "ultimo_lembrete", "2026-11-13 10:00")

    with pytest.raises(ValueError):
        database.db_alterar(tid, "id", 99)


def test_hora_original_ignora_adiamento(database):
    database.db_criar("Lanche", "", "2026-11-13", "10:00", "Todo dia")
    tid = _id_por_texto(database, "Lanche")

    database.db_adiar(tid, "2026-11-13", "10:15")

    assert database.db_hora_original(tid) == "10:00"


def test_hora_original_de_tarefa_inexistente(database):
    assert database.db_hora_original(999999) is None

