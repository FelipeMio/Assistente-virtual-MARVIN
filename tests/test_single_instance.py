import sys
import uuid

import pytest

from marvin import single_instance


def _nome_unico():
    # Nome proprio do teste: nao interfere num MARVIN aberto.
    return f"Local\\MARVIN.Teste.{uuid.uuid4()}"


@pytest.mark.skipif(sys.platform != "win32", reason="mutex do Windows")
def test_segunda_instancia_e_recusada():
    nome = _nome_unico()

    primeira = single_instance.adquirir_trava(nome)

    try:
        assert primeira not in (None, single_instance.SEM_TRAVA)
        assert single_instance.adquirir_trava(nome) is None

    finally:
        single_instance.liberar_trava(primeira)

    # Depois que a primeira fecha, uma nova pode abrir.
    nova = single_instance.adquirir_trava(nome)

    try:
        assert nova not in (None, single_instance.SEM_TRAVA)

    finally:
        single_instance.liberar_trava(nova)


def test_fora_do_windows_nao_bloqueia(monkeypatch):
    monkeypatch.setattr(single_instance.sys, "platform", "linux")

    assert single_instance.adquirir_trava(_nome_unico()) is single_instance.SEM_TRAVA


def test_garantir_recusa_e_avisa_quando_ja_existe(monkeypatch):
    avisos = []

    monkeypatch.setattr(single_instance, "_trava_atual", None)
    monkeypatch.setattr(single_instance, "adquirir_trava", lambda: None)
    monkeypatch.setattr(single_instance, "_avisar_ja_aberto", lambda: avisos.append(1))

    assert single_instance.garantir_instancia_unica() is False
    assert avisos == [1]
