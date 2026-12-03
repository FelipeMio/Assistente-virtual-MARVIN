import datetime
import sqlite3
from pathlib import Path
from threading import Lock


# Diretório de dados do MARVIN
HOME = Path.home() / ".marvin"
HOME.mkdir(exist_ok=True)

DB_F = HOME / "marvin.db"

# Conexão com o banco
con = sqlite3.connect(str(DB_F), check_same_thread=False)
cursor = con.cursor()
_db_lock = Lock()


def _migrate():
    """Cria/atualiza o schema sem perder dados."""
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS tarefas (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            texto        TEXT    NOT NULL,
            descricao    TEXT    DEFAULT '',
            data         TEXT    NOT NULL,
            hora         TEXT    NOT NULL,
            recorrencia  TEXT    DEFAULT 'Nunca',
            concluida    INTEGER DEFAULT 0,
            lembrado     INTEGER DEFAULT 0,
            ativo        INTEGER DEFAULT 1,
            criado_em    TEXT    DEFAULT NULL,
            concluido_em TEXT    DEFAULT NULL,
            prioridade   TEXT    DEFAULT 'Normal',
            data_base    TEXT    DEFAULT NULL,
            hora_base    TEXT    DEFAULT NULL,
            ultimo_lembrete TEXT DEFAULT NULL
        )
    """)

    # Migração segura para bancos antigos.
    cols = {r[1] for r in cursor.execute("PRAGMA table_info(tarefas)")}

    for col in ("criado_em", "concluido_em"):
        if col not in cols:
            cursor.execute(
                f"ALTER TABLE tarefas ADD COLUMN {col} TEXT DEFAULT NULL"
            )

    if "prioridade" not in cols:
        cursor.execute(
            "ALTER TABLE tarefas "
            "ADD COLUMN prioridade TEXT DEFAULT 'Normal'"
        )

    if "data_base" not in cols:
        cursor.execute(
            "ALTER TABLE tarefas "
            "ADD COLUMN data_base TEXT DEFAULT NULL"
        )

    if "hora_base" not in cols:
        cursor.execute(
            "ALTER TABLE tarefas "
            "ADD COLUMN hora_base TEXT DEFAULT NULL"
        )

    # Ocorrencia ja lembrada ("AAAA-MM-DD HH:MM").
    # Evita repetir o mesmo lembrete recorrente sem
    # depender de um timer em memoria.
    if "ultimo_lembrete" not in cols:
        cursor.execute(
            "ALTER TABLE tarefas "
            "ADD COLUMN ultimo_lembrete TEXT DEFAULT NULL"
        )

    # Historico permanente de conclusoes.
    #
    # A tabela tarefas guarda apenas o estado atual.
    # Esta tabela guarda cada evento de conclusao,
    # inclusive de tarefas recorrentes.
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS historico_conclusoes (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            tarefa_id     INTEGER NOT NULL,
            texto         TEXT    NOT NULL,
            recorrencia   TEXT    DEFAULT 'Nunca',
            prioridade    TEXT    DEFAULT 'Normal',
            concluido_em  TEXT    NOT NULL,
            UNIQUE(tarefa_id, concluido_em)
        )
    """)

    cursor.execute(
        "CREATE INDEX IF NOT EXISTS "
        "idx_historico_concluido_em "
        "ON historico_conclusoes(concluido_em)"
    )

    cursor.execute(
        "CREATE INDEX IF NOT EXISTS "
        "idx_historico_tarefa_id "
        "ON historico_conclusoes(tarefa_id)"
    )

    # Tarefas antigas passam a usar sua data/hora atual
    # como programacao original.
    cursor.execute(
        "UPDATE tarefas "
        "SET data_base=data "
        "WHERE data_base IS NULL OR data_base=''"
    )

    cursor.execute(
        "UPDATE tarefas "
        "SET hora_base=hora "
        "WHERE hora_base IS NULL OR hora_base=''"
    )

    # Backfill do historico antigo.
    #
    # Para tarefas comuns recuperamos a conclusao
    # existente. Para tarefas recorrentes somente
    # a ultima conclusao ainda esta disponivel no
    # banco antigo, portanto e a unica recuperavel.
    cursor.execute("""
        INSERT OR IGNORE INTO historico_conclusoes (
            tarefa_id,
            texto,
            recorrencia,
            prioridade,
            concluido_em
        )
        SELECT
            id,
            texto,
            recorrencia,
            CASE
                WHEN prioridade IN (
                    'Nenhuma',
                    'Baixa',
                    'Normal',
                    'Alta'
                )
                THEN prioridade
                ELSE 'Normal'
            END,
            concluido_em
        FROM tarefas
        WHERE concluido_em IS NOT NULL
          AND concluido_em <> ''
    """)

    con.commit()


_migrate()


def db_criar(
    texto,
    descricao,
    data,
    hora,
    recorrencia,
    prioridade="Normal"
):
    with _db_lock:
        agora = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        cursor.execute(
            "INSERT INTO tarefas "
            "(texto,descricao,data,hora,recorrencia,criado_em,prioridade,"
            "data_base,hora_base) "
            "VALUES (?,?,?,?,?,?,?,?,?)",
            (
                texto,
                descricao,
                data,
                hora,
                recorrencia,
                agora,
                prioridade,
                data,
                hora,
            ),
        )

        con.commit()


def db_listar(apenas_pendentes=False):
    with _db_lock:
        q = (
            "SELECT id,texto,descricao,data,hora,recorrencia,"
            "concluida,lembrado "
            "FROM tarefas WHERE ativo=1"
        )

        if apenas_pendentes:
            q += " AND concluida=0"

        q += (
            " ORDER BY "
            "CASE prioridade "
            "WHEN 'Alta' THEN 0 "
            "WHEN 'Normal' THEN 1 "
            "WHEN 'Baixa' THEN 2 "
            "WHEN 'Nenhuma' THEN 3 "
            "ELSE 3 END, "
            "data,hora"
        )

        cursor.execute(q)
        return cursor.fetchall()


def db_listar_com_prioridade(
    apenas_pendentes=False
):
    """
    Listagem usada pelas interfaces que precisam
    da prioridade junto com os dados da tarefa.

    Mantem db_listar() inalterado com 8 campos.

    Retorno:
    id,texto,descricao,data,hora,recorrencia,
    concluida,lembrado,prioridade
    """
    with _db_lock:
        q = (
            "SELECT "
            "id,texto,descricao,data,hora,recorrencia,"
            "concluida,lembrado,"
            "CASE "
            "WHEN prioridade IN ('Nenhuma','Baixa','Normal','Alta') "
            "THEN prioridade "
            "ELSE 'Normal' "
            "END "
            "FROM tarefas WHERE ativo=1"
        )

        if apenas_pendentes:
            q += " AND concluida=0"

        q += (
            " ORDER BY "
            "CASE prioridade "
            "WHEN 'Alta' THEN 0 "
            "WHEN 'Normal' THEN 1 "
            "WHEN 'Baixa' THEN 2 "
            "WHEN 'Nenhuma' THEN 3 "
            "ELSE 3 END, "
            "data,hora"
        )

        cursor.execute(q)

        return cursor.fetchall()


def db_prioridade(tid):
    with _db_lock:
        cursor.execute(
            "SELECT prioridade FROM tarefas WHERE id=?",
            (tid,),
        )

        row = cursor.fetchone()

        if not row or not row[0]:
            return "Normal"

        prioridade = str(row[0]).strip()

        if prioridade not in (
            "Nenhuma",
            "Baixa",
            "Normal",
            "Alta",
        ):
            return "Normal"

        return prioridade


def _proxima_data_recorrente(
    data_atual,
    recorrencia,
    data_base=None,
    hoje=None,
):
    """
    Calcula a proxima ocorrencia de uma tarefa recorrente.

    A data salva na tarefa representa sempre a proxima
    ocorrencia que ainda precisa ser feita.

    `hoje` existe para os testes; no app e sempre a data atual.
    """
    hoje = hoje or datetime.date.today()

    try:
        original = datetime.date.fromisoformat(data_atual)
    except (TypeError, ValueError):
        original = hoje

    # Se a tarefa estiver atrasada, partimos de hoje.
    base = max(original, hoje)

    if recorrencia == "Todo dia":
        return base + datetime.timedelta(days=1)

    if recorrencia == "Toda semana":
        # Mantem o dia da semana original mesmo que
        # esta ocorrencia tenha sido adiada.
        try:
            ancora = datetime.date.fromisoformat(
                data_base
            )
        except (TypeError, ValueError):
            ancora = original

        alvo = ancora.weekday()

        candidato = base + datetime.timedelta(days=1)

        while candidato.weekday() != alvo:
            candidato += datetime.timedelta(days=1)

        return candidato

    if recorrencia == "Seg/Qua/Sex":
        permitidos = {0, 2, 4}

    elif recorrencia == "Seg a Sex":
        permitidos = {0, 1, 2, 3, 4}

    elif recorrencia == "Fins de semana":
        permitidos = {5, 6}

    else:
        return None

    candidato = base + datetime.timedelta(days=1)

    while candidato.weekday() not in permitidos:
        candidato += datetime.timedelta(days=1)

    return candidato


def db_concluir(tid):
    agora = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    with _db_lock:
        cursor.execute(
            "SELECT "
            "data,hora,recorrencia,data_base,hora_base,"
            "texto,prioridade "
            "FROM tarefas WHERE id=?",
            (tid,),
        )

        row = cursor.fetchone()

        if not row:
            return

        (
            data_atual,
            hora_atual,
            recorrencia,
            data_base,
            hora_base,
            texto,
            prioridade,
        ) = row

        # Registra o evento antes de avancar ou
        # finalizar a tarefa. INSERT OR IGNORE
        # protege contra duplicacao acidental.
        cursor.execute(
            "INSERT OR IGNORE INTO historico_conclusoes "
            "(tarefa_id,texto,recorrencia,prioridade,concluido_em) "
            "VALUES (?,?,?,?,?)",
            (
                tid,
                texto,
                recorrencia,
                prioridade or "Normal",
                agora,
            ),
        )

        # Tarefa comum: comportamento antigo.
        if recorrencia == "Nunca":
            cursor.execute(
                "UPDATE tarefas "
                "SET concluida=1, lembrado=1, concluido_em=? "
                "WHERE id=?",
                (agora, tid),
            )

        else:
            proxima = _proxima_data_recorrente(
                data_atual,
                recorrencia,
                data_base,
            )

            if proxima is None:
                # Protecao caso exista uma recorrencia desconhecida.
                cursor.execute(
                    "UPDATE tarefas "
                    "SET concluida=1, lembrado=1, concluido_em=? "
                    "WHERE id=?",
                    (agora, tid),
                )

            else:
                # A tarefa recorrente continua ativa.
                # Apenas avancamos para a proxima ocorrencia.
                cursor.execute(
                    "UPDATE tarefas "
                    "SET data=?, "
                    "hora=?, "
                    "concluida=0, "
                    "lembrado=0, "
                    "concluido_em=? "
                    "WHERE id=?",
                    (
                        proxima.isoformat(),
                        hora_base or hora_atual,
                        agora,
                        tid,
                    ),
                )

        con.commit()

def db_desconcluir(tid):
    with _db_lock:
        cursor.execute(
            "SELECT concluido_em "
            "FROM tarefas WHERE id=?",
            (tid,),
        )

        row = cursor.fetchone()

        concluido_em = (
            row[0]
            if row
            else None
        )

        cursor.execute(
            "UPDATE tarefas "
            "SET concluida=0, concluido_em=NULL "
            "WHERE id=?",
            (tid,),
        )

        # Desmarcar uma tarefa concluida desfaz
        # tambem o evento correspondente.
        if concluido_em:
            cursor.execute(
                "DELETE FROM historico_conclusoes "
                "WHERE tarefa_id=? "
                "AND concluido_em=?",
                (
                    tid,
                    concluido_em,
                ),
            )

        con.commit()

def db_excluir(tid):
    with _db_lock:
        cursor.execute(
            "UPDATE tarefas SET ativo=0 WHERE id=?",
            (tid,),
        )

        con.commit()


def db_alterar(tid, campo, valor):
    campos_validos = {
        "texto",
        "descricao",
        "data",
        "hora",
        "recorrencia",
        "prioridade",
        "lembrado",
        "ultimo_lembrete",
    }

    if campo not in campos_validos:
        raise ValueError(
            f"Campo invalido: {campo}"
        )

    with _db_lock:
        if campo == "data":
            cursor.execute(
                "UPDATE tarefas "
                "SET data=?,data_base=? "
                "WHERE id=?",
                (valor, valor, tid),
            )

        elif campo == "hora":
            cursor.execute(
                "UPDATE tarefas "
                "SET hora=?,hora_base=? "
                "WHERE id=?",
                (valor, valor, tid),
            )

        else:
            cursor.execute(
                f"UPDATE tarefas SET {campo}=? WHERE id=?",
                (valor, tid),
            )

        con.commit()


def db_marcar_lembrado(tid, ocorrencia=None):
    """
    Marca a tarefa como lembrada.

    `ocorrencia` ("AAAA-MM-DD HH:MM") registra qual
    ocorrencia foi exibida, para nao repeti-la.
    """
    with _db_lock:
        if ocorrencia is None:
            cursor.execute(
                "UPDATE tarefas SET lembrado=1 WHERE id=?",
                (tid,),
            )

        else:
            cursor.execute(
                "UPDATE tarefas "
                "SET lembrado=1, ultimo_lembrete=? "
                "WHERE id=?",
                (ocorrencia, tid),
            )

        con.commit()


def db_reset_lembrado(tid):
    with _db_lock:
        cursor.execute(
            "UPDATE tarefas SET lembrado=0 WHERE id=?",
            (tid,),
        )

        con.commit()


def db_reset_lembrado_recorrentes():
    """
    Libera a flag "lembrado" das tarefas recorrentes.

    A flag e zerada por um timer em memoria ~95 s depois do
    lembrete. Se o MARVIN fechar antes disso (desligar o PC,
    sair, travar), ela ficava gravada como 1 e a tarefa nunca
    mais era lembrada. Chamada uma vez na inicializacao.

    Retorna quantas tarefas foram liberadas.
    """
    with _db_lock:
        cursor.execute(
            "UPDATE tarefas SET lembrado=0 "
            "WHERE ativo=1 "
            "AND concluida=0 "
            "AND lembrado=1 "
            "AND recorrencia<>'Nunca'"
        )

        con.commit()

        return cursor.rowcount


def db_listar_lembretes(apenas_pendentes=True):
    """
    Tarefas para o servico de lembretes.

    Mesmo formato de db_listar() mais dois campos no fim:
    (..., concluida, lembrado, ultimo_lembrete, hora_base)
    """
    with _db_lock:
        q = (
            "SELECT id,texto,descricao,data,hora,recorrencia,"
            "concluida,lembrado,ultimo_lembrete,hora_base "
            "FROM tarefas WHERE ativo=1"
        )

        if apenas_pendentes:
            q += " AND concluida=0"

        cursor.execute(q)

        return cursor.fetchall()


def db_normalizar_recorrentes(hoje=None):
    """
    Devolve ao horario original as recorrentes que foram
    adiadas em um dia anterior e nao foram concluidas.

    Sem isso, adiar o "Lanche 10:00" para 10:15 e nao
    concluir deixava a lista mostrando 10:15 nos dias
    seguintes. Retorna quantas tarefas foram ajustadas.
    """
    hoje = (hoje or datetime.date.today()).isoformat()

    with _db_lock:
        cursor.execute(
            "UPDATE tarefas SET hora=hora_base "
            "WHERE ativo=1 "
            "AND concluida=0 "
            "AND recorrencia<>'Nunca' "
            "AND hora_base IS NOT NULL "
            "AND hora_base<>'' "
            "AND hora<>hora_base "
            "AND data<?",
            (hoje,),
        )

        con.commit()

        return cursor.rowcount


def db_obter_linha(tid):
    """
    Uma tarefa ativa no mesmo formato de db_listar()
    (id,texto,descricao,data,hora,recorrencia,concluida,lembrado),
    ou None se ela foi excluida.
    """
    with _db_lock:
        cursor.execute(
            "SELECT id,texto,descricao,data,hora,recorrencia,"
            "concluida,lembrado "
            "FROM tarefas WHERE id=? AND ativo=1",
            (tid,),
        )

        return cursor.fetchone()


def db_hora_original(tid):
    """
    Horario original da tarefa (antes de qualquer
    adiamento), ou None se ela nao existe mais.
    """
    with _db_lock:
        cursor.execute(
            "SELECT hora, hora_base FROM tarefas "
            "WHERE id=? AND ativo=1",
            (tid,),
        )

        row = cursor.fetchone()

    if not row:
        return None

    hora, hora_base = row

    return str(hora_base or hora)[:5]


def db_adiar(tid, nova_data, nova_hora):
    with _db_lock:
        cursor.execute(
            "UPDATE tarefas "
            "SET data=?,hora=?,lembrado=0 "
            "WHERE id=?",
            (nova_data, nova_hora, tid),
        )

        con.commit()


def db_streak_hoje():
    hoje = datetime.date.today().strftime(
        "%Y-%m-%d"
    )

    with _db_lock:
        cursor.execute(
            "SELECT COUNT(*) "
            "FROM historico_conclusoes "
            "WHERE substr(concluido_em,1,10)=?",
            (hoje,),
        )

        return cursor.fetchone()[0]


def db_historico_conclusoes(
    limite=100
):
    """
    Retorna as conclusoes mais recentes.

    Campos:
    id,
    tarefa_id,
    texto,
    recorrencia,
    prioridade,
    concluido_em
    """
    try:
        limite = int(limite)
    except (TypeError, ValueError):
        limite = 100

    limite = max(
        1,
        min(
            limite,
            1000,
        ),
    )

    with _db_lock:
        cursor.execute(
            "SELECT "
            "id,tarefa_id,texto,recorrencia,"
            "prioridade,concluido_em "
            "FROM historico_conclusoes "
            "ORDER BY concluido_em DESC,id DESC "
            "LIMIT ?",
            (limite,),
        )

        return cursor.fetchall()


def db_limpar_antigas(dias=30):
    corte = (
        datetime.date.today() -
        datetime.timedelta(days=dias)
    ).isoformat()

    with _db_lock:
        cursor.execute(
            "DELETE FROM tarefas "
            "WHERE concluida=1 "
            "AND concluido_em IS NOT NULL "
            "AND substr(concluido_em,1,10)<?",
            (corte,),
        )

        con.commit()

def db_obter(tid):
    with _db_lock:
        cursor.execute(
            "SELECT texto,descricao,data,hora,recorrencia,prioridade "
            "FROM tarefas WHERE id=?",
            (tid,),
        )

        return cursor.fetchone()