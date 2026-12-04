"""
Testes de caixa-preta do MARVIN (comportamento visto pelo usuario).

Cada teste abre o MARVIN de verdade num processo separado (veja
conftest.py / executor_marvin.py) e confere so o que aparece.
IDs (CP-xx) batem com o plano em docs/plano_de_testes.md.
"""

import sys

import pytest

from .conftest import MODO, NOME_LOGO, exige_resolucao

pytestmark = pytest.mark.skipif(
    MODO is None,
    reason="caixa-preta precisa de tela (xvfb no Linux ou MARVIN_TESTES_GUI=1 no Windows)",
)

RESOLUCOES = [(1024, 768), (1280, 720), (1366, 768), (1600, 900), (1920, 1080)]


def _area(caixa):
    return (caixa[2] - caixa[0]) * (caixa[3] - caixa[1])


def _dentro_da_tela(geo, tela):
    x, y, w, h = geo
    return x >= 0 and y >= 0 and x + w <= tela[0] and y + h <= tela[1]


def _sem_erros(r):
    assert r["erros_na_interface"] == [], r["erros_na_interface"]
    assert r["log_erros"] == [], r["log_erros"]


# ------------------------------------------------------------------
# Inicializacao
# ------------------------------------------------------------------

@pytest.mark.parametrize("resolucao", RESOLUCOES)
def test_cp01_inicia_visivel_no_canto_em_varias_resolucoes(marvin, resolucao):
    exige_resolucao()
    r = marvin("inicio", resolucao=resolucao)

    assert r["tela"] == list(resolucao)
    assert r["root_visivel"]
    assert _dentro_da_tela(r["root"], r["tela"])
    # canto inferior direito na primeira vez
    assert r["root"][0] > r["tela"][0] / 2
    assert r["root"][1] > r["tela"][1] / 3
    assert r["desenho"] is not None
    _sem_erros(r)


# ------------------------------------------------------------------
# Cliques e painel
# ------------------------------------------------------------------

def test_cp02_clique_direito_abre_um_painel_so(marvin):
    r = marvin("painel")

    # Clique esquerdo e para arrastar / botoes do balao.
    assert r["paineis_apos_clique_esquerdo"] == 0
    assert r["paineis_abertos"] == 1
    assert "+ Nova tarefa" in r["textos_painel"]
    assert "Central MARVIN" in r["textos_painel"]
    # clicar de novo com o painel aberto nao duplica
    assert r["paineis_apos_2_cliques"] == 1
    _sem_erros(r)


@pytest.mark.parametrize("resolucao", RESOLUCOES)
def test_cp03_painel_com_marvin_no_canto_fica_inteiro_e_afastado_da_barra(marvin, resolucao):
    exige_resolucao()
    r = marvin("painel", resolucao=resolucao)

    x, y, w, h = r["painel"]
    _, topo_util, _, base_util = r["area_util"]
    rx = r["root"][0]

    assert _dentro_da_tela(r["painel"], r["tela"])
    # do lado esquerdo do MARVIN (horizontal igual a antes)
    assert x + w <= rx
    # nao fica colado embaixo: sobra uma folga proporcional a tela
    folga = base_util - (y + h)
    assert folga >= max(16, min(72, int((base_util - topo_util) * 0.06))) - 1
    _sem_erros(r)


def test_cp04_painel_com_marvin_no_alto_continua_na_altura_dele(marvin):
    exige_resolucao()
    r = marvin("painel", config={"pos_x": 900, "pos_y": 200}, resolucao=(1366, 768))

    x, y, w, h = r["painel"]
    assert y == r["root"][1] + 15  # comportamento anterior preservado
    assert x + w <= r["root"][0]
    assert _dentro_da_tela(r["painel"], r["tela"])


def test_cp05_painel_com_marvin_no_canto_esquerdo_abre_a_direita(marvin):
    exige_resolucao()
    r = marvin("painel", config={"pos_x": 0, "pos_y": 300}, resolucao=(1366, 768))

    x, y, w, h = r["painel"]
    assert x >= r["root"][0] + r["root"][2]
    assert _dentro_da_tela(r["painel"], r["tela"])


def test_cp06_painel_com_marvin_colado_no_topo_nao_sai_da_tela(marvin):
    exige_resolucao()
    r = marvin("painel", config={"pos_x": 900, "pos_y": 0}, resolucao=(1024, 768))

    assert _dentro_da_tela(r["painel"], r["tela"])
    assert r["painel"][1] >= 16


# ------------------------------------------------------------------
# Skins
# ------------------------------------------------------------------

def test_cp07_trocar_skin_aplica_fecha_janela_e_troca_titulo(marvin):
    r = marvin("skins", {"alvo": NOME_LOGO})

    assert r["titulo_inicial"] == "Tamanho do MARVIN"
    assert r["em_uso_inicial"] == "Em uso: MARVIN (gato)"

    assert r["janela_skins_aberta"] is False
    assert r["titulo_depois"] == f"Tamanho do {NOME_LOGO}"
    assert r["em_uso_depois"] == f"Em uso: {NOME_LOGO}"
    assert r["config_skin"] == "Logo Teste.png"
    assert r["desenho_depois"] is not None
    assert r["desenho_depois"] != r["desenho_inicial"]
    assert r["config_skin_depois_de_salvar"] == "Logo Teste.png"
    # skin sem desenho de modo compacto: controle some
    assert r["compacto_visivel_nas_config"] is False

    assert r["botao_na_skin_em_uso"] == ["Em uso", "disabled"]
    assert r["janela_fecha_mesmo_skin_em_uso"]
    assert r["esc_fecha"]
    assert r["config_fechou_ao_salvar"]
    assert r["vivo"]
    _sem_erros(r)


def test_cp08_voltar_para_o_gato_restaura_titulo(marvin):
    r = marvin("skins", {"alvo": "MARVIN (gato)"}, config={"skin": "Logo Teste.png"})

    assert r["titulo_inicial"] == f"Tamanho do {NOME_LOGO}"
    assert r["titulo_depois"] == "Tamanho do MARVIN"
    assert r["config_skin"] == "gato"
    assert r["compacto_visivel_nas_config"] is True
    _sem_erros(r)


# ------------------------------------------------------------------
# Tamanho proporcional
# ------------------------------------------------------------------

PERCENTUAIS = [60, 80, 100, 120]


def test_cp09_mesmo_percentual_mesmo_tamanho_visual_em_todos_os_niveis(marvin):
    gato = marvin("tamanhos", {"percentuais": PERCENTUAIS}, config={"skin": "gato"})
    logo = marvin("tamanhos", {"percentuais": PERCENTUAIS},
                  config={"skin": "Logo Teste.png"}, home=None)

    razoes = []
    for g, l in zip(gato["medidas"], logo["medidas"]):
        assert g["salvo"] == g["pct"] and l["salvo"] == l["pct"]
        razoes.append(_area(l["desenho"]) / _area(g["desenho"]))

    # A proporcao logo/gato e a mesma em todos os tamanhos (+-12%)
    assert max(razoes) / min(razoes) <= 1.12, razoes
    # e o logo nao fica "minusculo": o logo de teste e muito largo
    # (3,2:1), entao e limitado pela largura do quadro do gato; mesmo
    # assim ocupa bem mais da metade da area (antes: ~0,26).
    assert min(razoes) >= 0.55, razoes


def test_cp10_tamanho_cresce_com_o_percentual(marvin):
    r = marvin("tamanhos", {"percentuais": PERCENTUAIS}, config={"skin": "Logo Teste.png"})
    areas = [_area(m["desenho"]) for m in r["medidas"]]
    assert areas == sorted(areas) and len(set(areas)) == len(areas)
    # 60% -> 120% = lado 2x -> area ~4x
    assert 3.2 <= areas[-1] / areas[0] <= 4.8, areas


# ------------------------------------------------------------------
# Persistencia
# ------------------------------------------------------------------

def test_cp11_configuracoes_continuam_depois_de_reabrir(marvin, tmp_path):
    home = tmp_path / "marvin_teste_persist"
    a = marvin("alterar_e_salvar",
               {"skin": NOME_LOGO, "tamanho": 110, "opacidade": 0.8}, home=home)

    assert a["config"]["skin"] == "Logo Teste.png"
    assert a["config"]["tamanho_normal"] == 110
    assert abs(a["config"]["opacidade"] - 0.8) < 0.03

    b = marvin("estado", home=home)  # novo processo = reabrir o app
    assert b["titulo"] == f"Tamanho do {NOME_LOGO}"
    assert b["em_uso"] == f"Em uso: {NOME_LOGO}"
    assert b["valor_slider"] == 110
    assert abs(b["opacidade_slider"] - 0.8) < 0.03
    if sys.platform == "win32":
        # No X11 (tela virtual) a transparencia so e aplicada pelo
        # gerenciador de janelas; o valor salvo/lido ja foi conferido.
        assert abs(b["alpha"] - 0.8) < 0.03
    # mesmo tamanho na tela (o MARVIN "flutua" 3 px para cima/baixo)
    la, lb = a["desenho"], b["desenho"]
    assert (la[2] - la[0], la[3] - la[1]) == (lb[2] - lb[0], lb[3] - lb[1]) or (
        abs((la[3] - la[1]) - (lb[3] - lb[1])) <= 4 and la[2] - la[0] == lb[2] - lb[0]
    ), (la, lb)
    _sem_erros(b)


def test_cp12_fechar_configuracoes_sem_salvar_desfaz_previa(marvin):
    r = marvin("fechar_sem_salvar", config={"opacidade": 1.0, "tamanho_normal": 90})

    assert abs(r["durante"] - 0.5) < 0.03   # previa ao vivo
    assert abs(r["depois"] - r["antes"]) < 0.01
    assert r["janela_fechou"]
    assert r["config"].get("tamanho_normal") == 90
    assert r["config"].get("opacidade") == 1.0


# ------------------------------------------------------------------
# Modo compacto
# ------------------------------------------------------------------

def test_cp13_skin_sem_compacto_recusa_modo_compacto(marvin):
    r = marvin("modo_compacto", config={"skin": "Logo Teste.png"})
    assert r["tem_compacto"] is False
    assert r["compacto_ativo"] is False
    assert r["vivo"]


def test_cp14_gato_entra_no_modo_compacto(marvin):
    r = marvin("modo_compacto", config={"skin": "gato"})
    assert r["tem_compacto"] is True
    assert r["compacto_ativo"] is True


# ------------------------------------------------------------------
# Situacoes ruins
# ------------------------------------------------------------------

def test_cp15_skin_apagada_volta_para_o_gato(marvin):
    r = marvin("estado", config={"skin": "nao existe mais.png"})
    assert r["titulo"] == "Tamanho do MARVIN"
    assert r["desenho"] is not None


@pytest.mark.parametrize("valor", ["abc", None, 500, -3, 85.5])
def test_cp16_tamanho_invalido_no_config_nao_impede_de_abrir(marvin, valor):
    r = marvin("estado", config={"tamanho_normal": valor})
    assert r["desenho"] is not None
    assert 60 <= r["valor_slider"] <= 120


def test_cp17_config_corrompido_abre_com_padroes(marvin):
    r = marvin("estado", config_texto="{ isto nao e json")
    assert r["desenho"] is not None
    _sem_erros_exceto_config(r)


def _sem_erros_exceto_config(r):
    assert r["erros_na_interface"] == []
    outros = [l for l in r["log_erros"] if "config.json invalido" not in l]
    assert outros == []


@pytest.mark.parametrize("pos", [(5000, 3000), (-4000, 200), (300, -900)])
def test_cp18_posicao_salva_fora_da_tela_traz_o_marvin_de_volta(marvin, pos):
    """Ex.: usou num monitor maior/segundo monitor e depois abriu no notebook."""
    exige_resolucao()
    r = marvin("estado", config={"pos_x": pos[0], "pos_y": pos[1]}, resolucao=(1366, 768))
    assert _dentro_da_tela(r["root"], r["tela"]), r["root"]
