"""
Caixa-branca com Tk real (precisa de tela, como a caixa-preta):
eventos e fechamento da janela "Trocar skin", sem o MARVIN inteiro.
"""

import json
import os
import sys

import pytest

from .conftest import criar_logo

# Abre janelas neste mesmo processo: precisa de uma tela de verdade
# (no Linux, rode o pytest com xvfb-run).
_TEM_TELA = (
    os.environ.get("MARVIN_TESTES_GUI") == "1"
    if sys.platform == "win32"
    else bool(os.environ.get("DISPLAY"))
)

pytestmark = pytest.mark.skipif(not _TEM_TELA, reason="precisa de tela")


@pytest.fixture(scope="module")
def raiz():
    # Uma raiz Tk so para o modulo: o icone do MARVIN fica em cache
    # e pertence a primeira raiz criada.
    import customtkinter as ctk

    r = ctk.CTk()
    r.withdraw()
    yield r
    r.destroy()


@pytest.fixture
def janela_skins(tmp_path, monkeypatch, raiz):
    from marvin import sprites
    from marvin.ui import skins as SK

    pasta = tmp_path / "skins"
    pasta.mkdir()
    criar_logo(pasta / "Logo.png")
    (pasta / "nomes.json").write_text(json.dumps({"Logo.png": "LG"}), "utf-8")
    monkeypatch.setattr(sprites, "PASTA_SKINS", pasta)
    monkeypatch.setattr(SK, "lista_skins", lambda: sprites.lista_skins(pasta))
    salvos = []
    monkeypatch.setattr(SK, "save_cfg", lambda cfg: salvos.append(dict(cfg)))

    root = raiz

    class Comp:
        def __init__(self):
            self.ordem = []

        def _reload_sprites(self):
            self.ordem.append(("recarregar", janela.win.winfo_exists()))

        def say(self, texto, *a):
            self.ordem.append(("falar", texto))

    comp = Comp()
    trocas = []
    cfg = {"skin": "gato", "tema": "claro"}
    janela = SK.TrocarSkinWindow(root, comp, cfg, ao_trocar=lambda s, n: trocas.append((s, n)))
    root.update()

    yield janela, comp, cfg, trocas, salvos, root

    try:
        janela.fechar()
    except Exception:
        pass


def test_cb33_usar_skin_nova_fecha_antes_de_recarregar(janela_skins):
    janela, comp, cfg, trocas, salvos, root = janela_skins

    janela.proxima()
    assert janela.nome.cget("text") == "LG"
    janela.usar()
    root.update()

    assert not janela.win.winfo_exists()
    assert cfg["skin"] == "Logo.png" and salvos[-1]["skin"] == "Logo.png"
    # a janela ja estava fechada quando o MARVIN recarregou
    assert comp.ordem[0] == ("recarregar", 0)
    assert trocas == [("Logo.png", "LG")]
    assert ("falar", "Skin trocada: LG!") in comp.ordem


def test_cb34_usar_a_skin_em_uso_so_fecha(janela_skins):
    janela, comp, cfg, trocas, salvos, root = janela_skins

    janela.usar()
    root.update()

    assert not janela.win.winfo_exists()
    assert comp.ordem == [] and trocas == [] and salvos == []


def test_cb35_setas_dao_a_volta(janela_skins):
    janela, *_ = janela_skins
    nomes = []
    for _ in range(3):
        nomes.append(janela.nome.cget("text"))
        janela.proxima()
    assert nomes == ["MARVIN (gato)", "LG", "MARVIN (gato)"]
    assert janela.nome.cget("text") == "LG"   # 3 x direita
    janela.anterior()
    assert janela.nome.cget("text") == "MARVIN (gato)"
    janela.anterior()                          # da volta pela esquerda
    assert janela.nome.cget("text") == "LG"


def test_cb36_erro_ao_recarregar_nao_deixa_a_janela_aberta(janela_skins):
    janela, comp, cfg, trocas, salvos, root = janela_skins

    def quebra():
        raise RuntimeError("falhou")

    comp._reload_sprites = quebra
    janela.proxima()
    janela.usar()
    root.update()

    assert not janela.win.winfo_exists()
    assert trocas == [("Logo.png", "LG")]
