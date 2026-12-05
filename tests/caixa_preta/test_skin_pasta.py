"""
Caixa-preta: skin de PASTA (personagem completo, como o gato), com
poses por estado, compacto e desenho proprio para o manual (leitura).

Usa um boneco neutro gerado no teste (cada estado com uma cor), no
lugar das imagens reais de qualquer pessoa.
"""

import sys

import pytest

from .conftest import CORES_BONECO, MODO, NOME_BONECO, NOME_LOGO

pytestmark = pytest.mark.skipif(MODO is None, reason="precisa de tela")


def _cor(nome):
    return list(CORES_BONECO[nome])


def _perto(a, b, tolerancia=12):
    return a is not None and all(abs(x - y) <= tolerancia for x, y in zip(a, b))


def test_cp19_trocar_para_skin_de_pasta(marvin):
    r = marvin("skins", {"alvo": NOME_BONECO})

    assert r["janela_skins_aberta"] is False
    assert r["titulo_depois"] == f"Tamanho do {NOME_BONECO}"
    assert r["em_uso_depois"] == f"Em uso: {NOME_BONECO}"
    assert r["config_skin"] == "boneco"
    assert r["config_skin_depois_de_salvar"] == "boneco"
    # tem desenho de compacto: o controle continua nas Configuracoes
    assert r["compacto_visivel_nas_config"] is True
    assert r["erros_na_interface"] == [] and r["log_erros"] == []


def test_cp20_cada_estado_usa_o_desenho_certo(marvin):
    r = marvin("estados", config={"skin": "boneco"})

    parado = (_cor("idle/01.png"), _cor("idle/02.png"))  # pode estar piscando
    assert any(_perto(r["idle"]["cor"], c) for c in parado), r["idle"]
    assert _perto(r["lendo"]["cor"], _cor("reading/01.png")), r["lendo"]
    assert _perto(r["feliz"]["cor"], _cor("happy/01.png")), r["feliz"]
    assert any(_perto(r["idle_de_novo"]["cor"], c) for c in parado)

    assert r["quadros_idle"] == 2          # aberto + olhos fechados
    assert r["quadros_bocejo"] == 2        # olhos fechados + careta
    assert r["quadros_alerta"] == 1
    assert r["quadros_leitura"] == 1
    assert r["quadros_compacto"] == 1

    assert r["compacto_ativo"] is True
    assert _perto(r["compacto"]["cor"], _cor("compact/01.png")), r["compacto"]
    d_idle, d_comp = r["idle"]["desenho"], r["compacto"]["desenho"]
    assert (d_comp[3] - d_comp[1]) < (d_idle[3] - d_idle[1]) / 2   # so a cabeca
    if sys.platform == "win32":
        # a janela encolhe (SetWindowPos, so existe no Windows)
        assert r["janela_compacta"][2] < r["janela_normal"][2]
    assert r["voltou_do_compacto"] is True
    assert r["erros_na_interface"] == [] and r["log_erros"] == []


def test_cp21_leitura_nao_aparece_fora_do_manual(marvin):
    r = marvin("estados", config={"skin": "boneco"})
    leitura = _cor("reading/01.png")
    for estado in ("idle", "feliz", "idle_de_novo"):
        assert not _perto(r[estado]["cor"], leitura)


def test_cp22_skin_de_pasta_tem_o_mesmo_tamanho_visual_do_marvin(marvin):
    pct = [60, 100, 120]
    gato = marvin("tamanhos", {"percentuais": pct}, config={"skin": "marvin"})
    boneco = marvin("tamanhos", {"percentuais": pct}, config={"skin": "boneco"})

    for g, b in zip(gato["medidas"], boneco["medidas"]):
        area_g = (g["desenho"][2] - g["desenho"][0]) * (g["desenho"][3] - g["desenho"][1])
        area_b = (b["desenho"][2] - b["desenho"][0]) * (b["desenho"][3] - b["desenho"][1])
        # mesma area visivel (o boneco e mais magro, entao fica mais alto)
        assert abs(area_b / area_g - 1) <= 0.06, (g, b)
        # e os pes na mesma linha da tela
        assert abs(g["desenho"][3] - b["desenho"][3]) <= 4, (g, b)


def test_cp23_skin_de_pasta_continua_depois_de_reabrir(marvin, tmp_path):
    home = tmp_path / "marvin_teste_pasta"
    a = marvin("alterar_e_salvar", {"skin": NOME_BONECO, "tamanho": 100}, home=home)
    assert a["config"]["skin"] == "boneco"

    b = marvin("estado", home=home)
    assert b["titulo"] == f"Tamanho do {NOME_BONECO}"
    assert b["valor_slider"] == 100


def test_cp24_trocar_entre_as_tres_skins(marvin, tmp_path):
    home = tmp_path / "marvin_teste_tres"
    for alvo, titulo in ((NOME_LOGO, NOME_LOGO), (NOME_BONECO, NOME_BONECO),
                         ("MARVIN (gato)", "MARVIN")):
        r = marvin("skins", {"alvo": alvo}, home=home)
        assert r["titulo_depois"] == f"Tamanho do {titulo}"
        assert r["janela_skins_aberta"] is False
        assert r["vivo"]


def test_cp25_cada_skin_tem_o_proprio_tamanho(marvin, tmp_path):
    home = tmp_path / "marvin_teste_tamanho_por_skin"
    marvin("alterar_e_salvar", {"tamanho": 90}, home=home)                 # gato 90
    b = marvin("alterar_e_salvar", {"skin": NOME_BONECO, "tamanho": 115}, home=home)
    assert b["config"]["tamanho_normal"] == 115

    g = marvin("skins", {"alvo": "MARVIN (gato)"}, home=home)
    assert g["titulo_depois"] == "Tamanho do MARVIN"
    gato = marvin("estado", home=home)
    assert gato["valor_slider"] == 90                                      # o do gato

    marvin("skins", {"alvo": NOME_BONECO}, home=home)
    boneco = marvin("estado", home=home)                                   # reabrir
    assert boneco["titulo"] == f"Tamanho do {NOME_BONECO}"
    assert boneco["valor_slider"] == 115                                   # o dele


def test_cp26_config_e_skins_antigos_sao_migrados(marvin, tmp_path):
    """Config de antes da reorganizacao ("gato", "Boneco"...) continua valendo."""
    home = tmp_path / "marvin_teste_migracao"
    pasta = home / ".marvin" / "skins"
    # skin no formato antigo, ja substituida por uma nova que a declara
    antiga = pasta / "Boneco" / "idle"
    antiga.mkdir(parents=True)
    from PIL import Image
    Image.new("RGBA", (64, 64), (9, 9, 9, 255)).save(antiga / "01.png")

    marvin("estado", home=home)  # cria as skins de teste
    import json
    manifesto = pasta / "boneco" / "skin.json"
    dados = json.loads(manifesto.read_text("utf-8"))
    dados["ids_antigos"] = ["Boneco"]
    manifesto.write_text(json.dumps(dados), "utf-8")

    r = marvin("estado", home=home, config={
        "skin": "Boneco", "tamanho_normal": 110,
        "tamanhos_por_skin": {"gato": 80, "Boneco": 110},
    })
    assert r["titulo"] == "Tamanho do Boneco"
    salvo = json.loads((home / ".marvin" / "config.json").read_text("utf-8"))
    assert salvo["skin"] == "boneco"
    assert salvo["tamanhos_por_skin"] == {"marvin": 80, "boneco": 110}

    lista = marvin("skins", {"alvo": "MARVIN (gato)"}, home=home)
    assert lista["config_skin"] == "marvin"
    # a pasta antiga "Boneco" nao aparece duplicada
    assert lista["lista"] == ["MARVIN (gato)", "LOGO", "Boneco"]
