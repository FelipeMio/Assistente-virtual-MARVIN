import datetime
import importlib
import sys
import types

import pytest


# Horario fixo dentro da janela operacional do GOE (08h-21h).
AGORA = datetime.datetime(2026, 11, 13, 9, 5)


class _RelogioFixo(datetime.datetime):
    @classmethod
    def now(cls, tz=None):
        return AGORA


class _RootFalso:
    """Substitui o Tk: o teste chama _tick() manualmente."""

    def after(self, ms, callback):
        return None


@pytest.fixture
def goe(tmp_path, monkeypatch):
    """
    Importa extensions.goe.monitor com uma HOME temporaria
    (history.py cria o banco do GOE na importacao).
    """
    fake_home = tmp_path / "fake_user"
    fake_home.mkdir()

    monkeypatch.setenv("USERPROFILE", str(fake_home))
    monkeypatch.setenv("HOME", str(fake_home))

    for nome in list(sys.modules):
        if nome.startswith("extensions.goe"):
            sys.modules.pop(nome)

    modulo = importlib.import_module("extensions.goe.monitor")

    assert str(modulo.registrar_leitura.__globals__["DB_FILE"]).startswith(
        str(fake_home)
    )

    monkeypatch.setattr(
        modulo,
        "datetime",
        types.SimpleNamespace(
            datetime=_RelogioFixo,
            date=datetime.date,
            time=datetime.time,
            timedelta=datetime.timedelta,
        ),
    )

    yield modulo

    for nome in list(sys.modules):
        if nome.startswith("extensions.goe"):
            sys.modules.pop(nome)


def _monitor(goe, arquivo, eventos):
    return goe.GOEMonitor(
        _RootFalso(),
        on_parou=lambda status: eventos.append("parou"),
        on_voltou=lambda status: eventos.append("voltou"),
        on_ok=lambda status: eventos.append("ok"),
        arquivo=arquivo,
    )


def _csv(tmp_path, qtde):
    arquivo = tmp_path / "goe.csv"
    arquivo.write_text(
        f"DTREFERENCIA,HH,QTDE\n13/11/2026,8,{qtde}\n",
        encoding="utf-8",
    )
    return arquivo


def test_arquivo_bloqueado_e_lido_de_novo_no_proximo_ciclo(
    goe, tmp_path, monkeypatch
):
    eventos = []
    monitor = _monitor(goe, _csv(tmp_path, 0), eventos)

    leitura_real = goe.ler_status_goe

    def bloqueado(arquivo):
        raise PermissionError("arquivo em uso")

    monkeypatch.setattr(goe, "ler_status_goe", bloqueado)
    monitor._tick()

    assert eventos == []

    # O arquivo foi liberado, sem nova exportacao (mesmo mtime).
    monkeypatch.setattr(goe, "ler_status_goe", leitura_real)
    monitor._tick()

    assert eventos == ["parou"]


def test_csv_incompleto_nao_e_descartado(goe, tmp_path, monkeypatch):
    eventos = []
    monitor = _monitor(goe, _csv(tmp_path, 0), eventos)

    leitura_real = goe.ler_status_goe

    monkeypatch.setattr(
        goe,
        "ler_status_goe",
        lambda arquivo: {"ok": False, "motivo": "csv_invalido"},
    )
    monitor._tick()

    monkeypatch.setattr(goe, "ler_status_goe", leitura_real)
    monitor._tick()

    assert eventos == ["parou"]


def test_mesmo_arquivo_valido_nao_repete_alerta(goe, tmp_path):
    eventos = []
    monitor = _monitor(goe, _csv(tmp_path, 0), eventos)

    monitor._tick()
    monitor._tick()

    assert eventos == ["parou"]
