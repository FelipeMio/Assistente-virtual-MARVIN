"""
Testes de caixa-branca: configuracao, posicionamento de janelas,
cliques e painel. (Skins: tests/test_skins.py)

Nao abrem janelas (rodam em qualquer PC com `pytest`).
IDs (CB-xx) batem com docs/plano_de_testes.md.
"""

import importlib
import json
import sys

import pytest

# Skins (catalogo, escala, tamanho por skin): tests/test_skins.py


# ------------------------------------------------------------------
# Configuracao
# ------------------------------------------------------------------

@pytest.fixture
def config(tmp_path, monkeypatch):
    casa = tmp_path / "casa"
    casa.mkdir()
    monkeypatch.setenv("USERPROFILE", str(casa))
    monkeypatch.setenv("HOME", str(casa))
    sys.modules.pop("marvin.config", None)
    modulo = importlib.import_module("marvin.config")
    yield modulo
    sys.modules.pop("marvin.config", None)


@pytest.mark.parametrize(
    "valor, esperado",
    [
        (85, 85), ("100", 100), (85.7, 85), (500, 120), (-3, 60), (0, 60),
        ("abc", 90), (None, 90), ([], 90), ({}, 90), (True, 90),
        (float("nan"), 90), (float("inf"), 90),
    ],
)
def test_cb01_tamanho_normal_sempre_numero_na_faixa(config, valor, esperado):
    config.CFG_F.write_text(json.dumps({"tamanho_normal": valor}, allow_nan=True), "utf-8")
    assert config.load_cfg()["tamanho_normal"] == esperado


@pytest.mark.parametrize(
    "valor, esperado",
    [(0.8, 0.8), ("0.5", 0.5), (0.0, 0.3), (7, 1.0), ("x", 1.0), (None, 1.0)],
)
def test_cb02_opacidade_sempre_na_faixa(config, valor, esperado):
    config.CFG_F.write_text(json.dumps({"opacidade": valor}), "utf-8")
    assert config.load_cfg()["opacidade"] == pytest.approx(esperado)


@pytest.mark.parametrize(
    "valor, esperado",
    [(10, 10), (-1920, -1920), (12.9, 12), ("10", None), (None, None), (True, None)],
)
def test_cb03_posicao_salva_so_aceita_numero(config, valor, esperado):
    config.CFG_F.write_text(json.dumps({"pos_x": valor}), "utf-8")
    assert config.load_cfg()["pos_x"] == esperado


def test_cb04_config_valido_nao_e_alterado(config):
    dados = {"tamanho_normal": 110, "tamanho_compacto": 70, "opacidade": 0.85,
             "pos_x": 1402, "pos_y": 582, "skin": "Logo.png", "tema": "claro"}
    config.CFG_F.write_text(json.dumps(dados), "utf-8")
    lido = config.load_cfg()
    for chave, valor in dados.items():
        assert lido[chave] == valor


def test_cb05_salvar_e_ler_de_volta_mantem_tudo(config):
    cfg = config.load_cfg()
    cfg.update({"skin": "Logo.png", "tamanho_normal": 120, "opacidade": 0.7})
    config.save_cfg(cfg)
    assert config.load_cfg() == cfg


def test_cb06_config_com_bom_do_bloco_de_notas(config):
    config.CFG_F.write_bytes(b"\xef\xbb\xbf" + json.dumps({"tema": "claro"}).encode())
    assert config.load_cfg()["tema"] == "claro"


# ------------------------------------------------------------------
# Posicao das janelas
# ------------------------------------------------------------------

from marvin.ui.window_position import posicao_visivel  # noqa: E402

TELA = [(0, 0, 1366, 728)]  # area util com a barra de tarefas
DOIS_MONITORES = [(0, 0, 1920, 1040), (-1366, 0, 0, 728)]
PADRAO = (1166, 408)


@pytest.mark.parametrize(
    "x, y, areas, esperado",
    [
        (1000, 300, TELA, (1000, 300)),          # dentro
        (1300, 300, TELA, PADRAO),               # 66 de 180 px visiveis -> nao
        (1250, 300, TELA, (1250, 300)),          # 116 de 180 visiveis -> sim
        (5000, 3000, TELA, PADRAO),              # monitor maior que sumiu
        (-1200, 100, TELA, PADRAO),              # monitor da esquerda desligado
        (-1200, 100, DOIS_MONITORES, (-1200, 100)),  # ... e ligado
        (300, -900, TELA, PADRAO),
        (None, 300, TELA, PADRAO),
        (300, "a", TELA, PADRAO),
    ],
)
def test_cb07_posicao_salva_so_vale_se_o_marvin_aparece(x, y, areas, esperado):
    assert posicao_visivel(x, y, 180, 260, areas, PADRAO) == esperado


from marvin.ui.interaction_panel import (  # noqa: E402
    folga_vertical,
    posicao_vertical_do_painel,
)


@pytest.mark.parametrize("altura_tela", [600, 720, 768, 900, 1080, 1440, 2160])
def test_cb08_painel_sempre_dentro_e_com_folga(altura_tela):
    painel = 430
    folga = folga_vertical(0, altura_tela)
    assert 16 <= folga <= 72

    for ry in range(-300, altura_tela + 300, 7):
        y = posicao_vertical_do_painel(ry, painel, 0, altura_tela)
        assert 0 <= y and y + painel <= altura_tela
        if altura_tela - painel >= 2 * folga:
            assert y >= folga and y + painel <= altura_tela - folga


def test_cb09_painel_so_sobe_nunca_desce_em_relacao_ao_antigo():
    """Antes: y = max(topo, min(ry+15, baixo - altura)). Agora nunca fica mais baixo."""
    for altura_tela in (720, 900, 1080):
        for ry in range(0, altura_tela, 5):
            antigo = max(0, min(ry + 15, altura_tela - 430))
            novo = posicao_vertical_do_painel(ry, 430, 0, altura_tela)
            assert novo <= antigo or novo == folga_vertical(0, altura_tela)


def test_cb10_painel_maior_que_a_tela_fica_preso_no_topo():
    assert posicao_vertical_do_painel(500, 900, 0, 700) == 0


def test_cb11_painel_em_monitor_que_nao_comeca_no_zero():
    # monitor de cima (y negativo) com barra de tarefas no topo (40 px)
    y = posicao_vertical_do_painel(-200, 300, -1040, 0)
    assert -1040 + folga_vertical(-1040, 0) <= y <= -300


def test_cb12_marvin_no_canto_de_baixo_painel_sobe_a_folga():
    # Caso reportado: MARVIN no canto inferior direito.
    y = posicao_vertical_do_painel(582, 430, 0, 860)
    assert 860 - (y + 430) == folga_vertical(0, 860)


# ------------------------------------------------------------------
# Cliques (arrastar x clicar)
# ------------------------------------------------------------------

from marvin.personagem.mouse_interaction import MouseInteractionController  # noqa: E402


class _Raiz:
    def __init__(self):
        self.x, self.y = 100, 100

    def winfo_x(self):
        return self.x

    def winfo_y(self):
        return self.y

    def geometry(self, texto):
        _, x, y = texto.split("+")
        self.x, self.y = int(x), int(y)


class _Compacto:
    def __init__(self):
        self.posicoes = []

    def set_normal_position(self, x, y):
        self.posicoes.append((x, y))


class _Evento:
    def __init__(self, x, y):
        self.x, self.y = x, y


def _controle(botao_no_balao=None):
    salvos, botoes = [], []
    raiz = _Raiz()
    c = MouseInteractionController(
        raiz, None,
        config={}, save_config=lambda cfg: salvos.append(dict(cfg)),
        compact=_Compacto(), compact_mode=lambda: False,
        bubble_button_at=lambda x, y: botao_no_balao,
        get_hover=lambda: None, set_hover=lambda v: None,
        on_button=botoes.append, on_right_click=lambda e: None,
    )
    return c, raiz, salvos, botoes


def test_cb27_clique_parado_aciona_botao_do_balao():
    c, raiz, salvos, botoes = _controle("ok")
    c.begin_drag(_Evento(50, 50))
    c.end_drag(_Evento(50, 50))
    assert botoes == ["ok"]
    assert (raiz.x, raiz.y) == (100, 100)


def test_cb28_arrastar_move_e_salva_a_posicao_sem_clicar_no_balao():
    c, raiz, salvos, botoes = _controle("ok")
    c.begin_drag(_Evento(50, 50))
    c.drag(_Evento(70, 60))
    c.end_drag(_Evento(70, 60))
    assert (raiz.x, raiz.y) == (120, 110)
    assert salvos[-1]["pos_x"] == 120 and salvos[-1]["pos_y"] == 110
    assert botoes == []
    assert c.dragging is False


def test_cb29_tremidinha_menor_que_o_limite_ainda_e_clique():
    c, raiz, salvos, botoes = _controle("ok")
    c.begin_drag(_Evento(50, 50))
    c.drag(_Evento(51, 51))  # 2 px
    c.end_drag(_Evento(51, 51))
    assert botoes == ["ok"]


# ------------------------------------------------------------------
# Painel: estado "aberto" so muda quando o PAINEL fecha
# ------------------------------------------------------------------

def test_cb30_destruir_um_botao_do_painel_nao_libera_segundo_painel():
    from marvin.personagem.interaction_actions import InteractionActionController

    class _Widget:
        pass

    janela = _Widget()
    filho = _Widget()

    acoes = InteractionActionController.__new__(InteractionActionController)
    acoes._panel_open = True
    acoes._panel_win = janela

    class _Ev:
        widget = filho

    acoes._panel_destroyed(_Ev())
    assert acoes._panel_open is True

    _Ev.widget = janela
    acoes._panel_destroyed(_Ev())
    assert acoes._panel_open is False


# ------------------------------------------------------------------
# Inicializacao com o Windows: so grava se mudou
# ------------------------------------------------------------------

def test_cb31_arquivo_de_inicializacao_so_e_gravado_quando_muda(tmp_path, monkeypatch):
    main = pytest.importorskip("marvin.main")
    arquivo = tmp_path / "Startup" / "MARVIN.cmd"
    gravacoes = []

    original = type(arquivo).write_text

    def contar(self, *a, **k):
        gravacoes.append(self)
        return original(self, *a, **k)

    monkeypatch.setattr(type(arquivo), "write_text", contar)

    main._gravar_inicializacao(arquivo, "@echo off\n")
    main._gravar_inicializacao(arquivo, "@echo off\n")
    main._gravar_inicializacao(arquivo, "@echo off\nnovo\n")

    assert len(gravacoes) == 2
    assert arquivo.read_text("utf-8") == "@echo off\nnovo\n"


def test_cb32_frases_padrao_nao_mandam_usar_o_botao_errado(config):
    """O painel abre com o botao DIREITO; a dica nao pode dizer o contrario."""
    frases = " ".join(config.CFG_DEFAULTS["frases_idle"]).lower()
    assert "botao esquerdo para o menu" not in frases
