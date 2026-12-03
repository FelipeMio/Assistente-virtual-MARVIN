"""Rotina do dia: checklist ligado ao manual."""

import datetime
import importlib.util
import sys
import types
from pathlib import Path

import pytest


PASTA = Path(__file__).resolve().parents[1] / "extensions" / "manual"


def _rotina():
    nome = "manual_rotina_test"
    if nome not in sys.modules:
        spec = importlib.util.spec_from_file_location(nome, PASTA / "rotina.py")
        mod = importlib.util.module_from_spec(spec)
        sys.modules[nome] = mod
        spec.loader.exec_module(mod)
    return sys.modules[nome]


SEG_9H = datetime.datetime(2026, 12, 7, 9, 0)      # segunda
SEG_18H = datetime.datetime(2026, 12, 7, 18, 0)


def _item(texto, manual_id=None, feito=False):
    return {"texto": texto, "manual_id": manual_id, "concluido": feito}


def test_ler_rotina_ignora_invalidos():
    r = _rotina()
    itens = r.ler_rotina({"rotina": [
        {"texto": " Baixas ", "manual": "baixas"},
        {"texto": ""},
        "lixo",
        {"texto": "Sem manual", "frequencia": "Terça"},
    ]})

    assert itens == [
        {"texto": "Baixas", "frequencia": "Seg a Sex", "manual": "baixas"},
        {"texto": "Sem manual", "frequencia": "Terça", "manual": None},
    ]


def test_hora_do_lembrete():
    r = _rotina()
    assert r.hora_do_lembrete({}) == datetime.time(17, 0)
    assert r.hora_do_lembrete({"lembrete_fim_do_dia": "16:30"}) == datetime.time(16, 30)
    assert r.hora_do_lembrete({"lembrete_fim_do_dia": ""}) is None
    assert r.hora_do_lembrete({"lembrete_fim_do_dia": "xx"}) == datetime.time(17, 0)


def test_pendentes_so_da_rotina():
    r = _rotina()
    itens = [
        _item("Beber agua"),                    # pessoal: fica de fora
        _item("Baixas", "baixas"),
        _item("Validar automacao"),             # da rotina pelo texto
        _item("D0", "d0", feito=True),
    ]

    nomes = [i["texto"] for i in r.pendentes_da_rotina(itens, ["validar automacao"])]
    assert nomes == ["Baixas", "Validar automacao"]


def test_decidir_abre_uma_vez_por_dia_e_lembra_depois_da_hora():
    r = _rotina()
    itens = [_item("Baixas", "baixas")]
    hora = datetime.time(17, 0)

    assert r.decidir(SEG_9H, {}, itens, hora) == "abrir"

    estado = {"aberto_em": "2026-12-07"}
    assert r.decidir(SEG_9H, estado, itens, hora) is None
    assert r.decidir(SEG_18H, estado, itens, hora) == "lembrar"

    estado["lembrado_em"] = "2026-12-07"
    assert r.decidir(SEG_18H, estado, itens, hora) is None

    # dia seguinte abre de novo
    assert r.decidir(SEG_9H + datetime.timedelta(days=1), estado, itens, hora) == "abrir"


def test_decidir_sem_pendentes_ou_sem_lembrete():
    r = _rotina()
    feito = [_item("Baixas", "baixas", feito=True)]
    assert r.decidir(SEG_9H, {}, feito, datetime.time(17, 0)) is None
    assert r.decidir(SEG_9H, {}, [_item("Pessoal")], datetime.time(17, 0)) is None

    estado = {"aberto_em": "2026-12-07"}
    assert r.decidir(SEG_18H, estado, [_item("B", "b")], None) is None


def test_frase_do_lembrete():
    r = _rotina()
    assert r.frase_do_lembrete([_item("A")]) == "Ainda falta 1 item da rotina de hoje: A."
    frase = r.frase_do_lembrete([_item(x) for x in "ABCDE"])
    assert frase == "Ainda faltam 5 itens da rotina de hoje: A, B, C e mais 2."


def test_estado_salvo_em_arquivo(tmp_path):
    r = _rotina()
    assert r.ler_estado(tmp_path) == {}
    r.salvar_estado(tmp_path, {"aberto_em": "2026-12-07"})
    assert r.ler_estado(tmp_path) == {"aberto_em": "2026-12-07"}


def test_checklist_importa_rotina_com_manual(tmp_path, monkeypatch):
    try:
        import marvin.checklist as ck
    except Exception:
        pytest.skip("checklist precisa do customtkinter")

    monkeypatch.setattr(ck, "DB_F", tmp_path / "t.db")
    ck.migrar()
    ck.criar_item("Beber agua", "Todo dia")

    rotina = [
        {"texto": "Baixas", "frequencia": "Todo dia", "manual": "baixas"},
        {"texto": "Validar", "frequencia": "Inexistente"},
        {"texto": "beber agua", "frequencia": "Todo dia"},   # ja existe
    ]

    assert [i["texto"] for i in ck.rotina_faltando(rotina)] == ["Baixas", "Validar"]
    assert ck.importar_rotina(rotina) == 2
    assert ck.importar_rotina(rotina) == 0

    itens = {i["texto"]: i for i in ck.listar_hoje()}
    assert itens["Baixas"]["manual_id"] == "baixas"
    assert itens["Beber agua"]["manual_id"] is None

    with ck.conectar() as con:
        freq = con.execute(
            "SELECT frequencia FROM checklist_itens WHERE texto='Validar'"
        ).fetchone()[0]
    assert freq == "Seg a Sex"
