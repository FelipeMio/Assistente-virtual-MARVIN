import importlib
import json
import sys

import pytest


@pytest.fixture
def config(tmp_path, monkeypatch):
    """marvin.config apontando para uma HOME temporaria."""
    fake_home = tmp_path / "fake_user"
    fake_home.mkdir()

    monkeypatch.setenv("USERPROFILE", str(fake_home))
    monkeypatch.setenv("HOME", str(fake_home))

    sys.modules.pop("marvin.config", None)
    modulo = importlib.import_module("marvin.config")

    assert modulo.CFG_F.parent == fake_home / ".marvin"

    yield modulo

    sys.modules.pop("marvin.config", None)


def test_sem_arquivo_usa_padrao(config):
    assert config.load_cfg() == config.CFG_DEFAULTS


def test_salvar_e_carregar(config):
    cfg = config.load_cfg()
    cfg["tema"] = "claro"
    cfg["pos_x"] = 123

    config.save_cfg(cfg)

    lido = config.load_cfg()
    assert lido["tema"] == "claro"
    assert lido["pos_x"] == 123

    # Nenhum temporario sobra na pasta.
    assert not list(config.HOME.glob("*.tmp"))


def test_arquivo_corrompido_e_preservado(config):
    config.CFG_F.write_text('{"tema": "claro", "pos_', encoding="utf-8")

    assert config.load_cfg() == config.CFG_DEFAULTS

    copias = list(config.HOME.glob("config.corrompido-*.json"))
    assert len(copias) == 1
    assert copias[0].read_text(encoding="utf-8") == '{"tema": "claro", "pos_'


def test_json_que_nao_e_objeto_e_tratado_como_corrompido(config):
    config.CFG_F.write_text("[1, 2, 3]", encoding="utf-8")

    assert config.load_cfg() == config.CFG_DEFAULTS
    assert list(config.HOME.glob("config.corrompido-*.json"))


def test_aceita_arquivo_com_bom(config):
    config.CFG_F.write_text(
        json.dumps({"tema": "claro"}),
        encoding="utf-8-sig",
    )

    assert config.load_cfg()["tema"] == "claro"
