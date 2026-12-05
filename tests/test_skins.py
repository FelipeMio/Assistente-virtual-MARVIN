"""
Skins: catalogo (pastas, skin.json, formatos antigos, ids), escala
padronizada (mesmo percentual = mesmo tamanho visual) e tamanho
proprio de cada skin. Caixa-branca, sem abrir janela.

IDs SK-xx: docs/plano_de_testes.md.
"""

import json
import os
import sys

import pytest
from PIL import Image

from marvin.skins import catalogo, escala


# ------------------------------------------------------------------
# Montagem de skins de teste (neutras)
# ------------------------------------------------------------------

def figura(caminho, lado=640, caixa=(170, 35, 460, 630), cor=(40, 160, 60)):
    """PNG transparente com um retangulo opaco (a "figura")."""
    caminho.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGBA", (lado, lado), (0, 0, 0, 0))
    x0, y0, x1, y1 = caixa
    img.paste(Image.new("RGBA", (x1 - x0, y1 - y0), cor + (255,)), (x0, y0))
    img.save(caminho)
    return caminho


def skin(pasta, sid, estados, **extra):
    """Cria <pasta>/<sid>/skin.json + imagens. estados: {estado: {arquivo: caixa}}."""
    raiz = pasta / sid
    manifesto = {"nome": extra.pop("nome", sid.title()), "estados": {}}
    lado = extra.pop("lado", 640)
    for estado, arquivos in estados.items():
        manifesto["estados"][estado] = []
        for nome, caixa in arquivos.items():
            if not (raiz / nome).exists():
                figura(raiz / nome, lado, caixa)
            manifesto["estados"][estado].append(nome)
    manifesto.update(extra)
    (raiz / "skin.json").write_text(json.dumps(manifesto), "utf-8")
    return raiz


@pytest.fixture
def pastas(tmp_path, monkeypatch):
    """Pasta pessoal vazia; a do app continua a real (com o MARVIN)."""
    pessoal = tmp_path / "pessoal"
    pessoal.mkdir()
    monkeypatch.setattr(catalogo, "PASTA_PESSOAL", pessoal)
    escala._cache_fontes.clear()
    return pessoal


def _area(img):
    x0, y0, x1, y1 = escala.area_opaca(img)
    return (x1 - x0) * (y1 - y0)


# ------------------------------------------------------------------
# Catalogo
# ------------------------------------------------------------------

def test_sk01_marvin_vem_com_o_app_e_e_o_primeiro(pastas):
    skins = catalogo.todas_as_skins()
    assert skins[0].id == "marvin" and skins[0].embutida
    assert skins[0].rotulo == "MARVIN (gato)"
    assert skins[0].tem_compacto
    # todas as imagens declaradas existem
    for estado in catalogo.ESTADOS:
        for arquivo in skins[0].estados.get(estado, []):
            assert arquivo.is_file()


def test_sk02_estrutura_da_skin_do_marvin():
    pasta = catalogo.PASTA_PADRAO / "marvin"
    assert sorted(p.name for p in pasta.iterdir() if p.is_dir()) == [
        "compact", "expressions", "idle", "poses",
    ]
    for arquivo in pasta.rglob("*.png"):
        nome = arquivo.name
        assert nome == nome.lower() and " " not in nome and nome.startswith("marvin_")


def test_sk03_skin_nova_aparece_com_nome_e_estados(pastas):
    skin(pastas, "ana", {
        "idle": {"idle/ana_idle.png": (170, 35, 460, 630)},
        "compact": {"compact/ana_compacto.png": (200, 200, 440, 420)},
        "reading": {"poses/ana_lendo.png": (100, 100, 540, 600)},
    }, nome="Ana")
    ana = catalogo.achar_skin("ana")
    assert ana.nome == "Ana" and ana.rotulo == "Ana" and ana.tem_compacto
    assert [a.name for a in ana.imagens("reading")] == ["ana_lendo.png"]
    # estado sem imagem: nada (o carregador usa o parado)
    assert ana.imagens("alert") == []
    assert catalogo.nome_curto_da_skin("ana") == "Ana"


def test_sk04_skin_sem_idle_ou_manifesto_quebrado_e_ignorada(pastas):
    skin(pastas, "sem_idle", {"compact": {"compact/a.png": (0, 0, 9, 9)}})
    (pastas / "quebrada").mkdir()
    (pastas / "quebrada" / "skin.json").write_text("{ nao e json", "utf-8")
    ids = [s.id for s in catalogo.todas_as_skins()]
    assert "sem_idle" not in ids and "quebrada" not in ids


def test_sk05_imagem_fora_da_pasta_da_skin_nao_e_aceita(pastas, tmp_path):
    figura(tmp_path / "fora.png")
    skin(pastas, "x", {"idle": {"idle/x.png": (170, 35, 460, 630)}})
    dados = json.loads((pastas / "x" / "skin.json").read_text("utf-8"))
    dados["estados"]["alert"] = ["../../fora.png"]
    (pastas / "x" / "skin.json").write_text(json.dumps(dados), "utf-8")
    assert catalogo.achar_skin("x").imagens("alert") == []


def test_sk06_formatos_antigos_continuam_funcionando(pastas):
    figura(pastas / "Logo Antiga.png", 300, (50, 120, 250, 180))
    figura(pastas / "Velho" / "idle" / "01.png")
    figura(pastas / "Velho" / "idle" / "02.png")
    figura(pastas / "Velho" / "compact" / "01.png")
    (pastas / "nomes.json").write_text('{"Logo Antiga.png": "LA"}', "utf-8")

    logo = catalogo.achar_skin("Logo Antiga.png")
    velho = catalogo.achar_skin("Velho")
    assert logo.imagem_unica and logo.nome == "LA" and not logo.tem_compacto
    assert len(velho.imagens("idle")) == 2 and velho.tem_compacto


def test_sk07_skin_nova_esconde_a_antiga_e_migra_o_config(pastas):
    figura(pastas / "Pessoa" / "idle" / "01.png")
    figura(pastas / "Marca.png", 300, (50, 120, 250, 180))
    skin(pastas, "pessoa", {"idle": {"idle/pessoa_idle.png": (170, 35, 460, 630)}},
         ids_antigos=["Pessoa"])
    skin(pastas, "marca", {"idle": {"idle/marca.png": (50, 120, 250, 180)}},
         lado=300, tipo="imagem", ids_antigos=["Marca.png"])

    ids = [s.id for s in catalogo.todas_as_skins()]
    assert "Pessoa" not in ids and "Marca.png" not in ids
    assert {"pessoa", "marca"} <= set(ids)

    cfg = {"skin": "Pessoa", "tamanho_normal": 100,
           "tamanhos_por_skin": {"gato": 90, "Pessoa": 110, "Marca.png": 80}}
    assert catalogo.migrar_config(cfg) is True
    assert cfg["skin"] == "pessoa"
    assert cfg["tamanhos_por_skin"] == {"marvin": 90, "pessoa": 110, "marca": 80}
    assert catalogo.migrar_config(cfg) is False  # ja migrado


def test_sk08_gato_e_personagem_antigos_viram_marvin(pastas):
    cfg = {"personagem": "gato"}
    catalogo.migrar_config(cfg)
    assert cfg == {"skin": "marvin"}
    assert catalogo.skin_configurada({"skin": "gato"}) == "marvin"


def test_sk09_skin_apagada_volta_para_o_marvin(pastas):
    assert catalogo.skin_configurada({"skin": "sumiu"}) == "marvin"
    cfg = {"skin": "sumiu"}
    catalogo.migrar_config(cfg)
    assert cfg["skin"] == "marvin"


def test_sk10_skin_pessoal_nao_substitui_a_do_app(pastas):
    skin(pastas, "marvin", {"idle": {"idle/falso.png": (0, 0, 9, 9)}})
    marvin = catalogo.achar_skin("marvin")
    assert marvin.embutida


def test_sk11_ordem_do_manifesto_e_depois_de_chegada(pastas):
    skin(pastas, "c", {"idle": {"idle/c.png": (170, 35, 460, 630)}}, ordem=2)
    skin(pastas, "a", {"idle": {"idle/a.png": (170, 35, 460, 630)}})
    skin(pastas, "b", {"idle": {"idle/b.png": (170, 35, 460, 630)}}, ordem=1)
    if sys.platform != "win32":
        os.utime(pastas / "a", (1000, 1000))
    ids = [s.id for s in catalogo.todas_as_skins()]
    assert ids[:4] == ["marvin", "b", "c", "a"]


def test_sk12_preparar_skin_cria_pasta_no_formato_novo(pastas, tmp_path):
    origem = figura(tmp_path / "Minha Logo.png", 300, (50, 120, 250, 180))
    sid = catalogo.preparar_skin(origem, nome="Minha Logo")
    assert sid == "minha_logo"
    assert (pastas / sid / "idle" / "minha_logo.png").read_bytes() == origem.read_bytes()
    nova = catalogo.achar_skin(sid)
    assert nova.nome == "Minha Logo" and nova.imagem_unica
    # de novo: nao sobrescreve
    assert catalogo.preparar_skin(origem, nome="Minha Logo") == "minha_logo_2"


def test_sk13_preparar_skin_converte_outro_formato(pastas, tmp_path):
    origem = tmp_path / "logo.bmp"
    Image.new("RGB", (40, 20), (200, 10, 10)).save(origem)
    sid = catalogo.preparar_skin(origem)
    with Image.open(pastas / sid / "idle" / f"{sid}.png") as img:
        assert img.format == "PNG" and img.size == (40, 20)


@pytest.mark.parametrize("nome, sid", [
    ("Mendes & Cunha 2", "mendes_cunha_2"), ("Ação Ótima", "acao_otima"), ("***", "skin"),
])
def test_sk14_id_em_minusculas_sem_espaco_nem_acento(nome, sid):
    assert catalogo.id_para(nome) == sid


# ------------------------------------------------------------------
# Escala padronizada
# ------------------------------------------------------------------

PERCENTUAIS = (60, 80, 100, 120)


def _tres_personagens(pastas):
    # mesma "pessoa" desenhada com margens diferentes na imagem
    skin(pastas, "magro", {"idle": {"idle/m.png": (230, 50, 410, 615)}})
    skin(pastas, "largo", {"idle": {"idle/l.png": (120, 120, 520, 600)}})
    skin(pastas, "pequeno", {"idle": {"idle/p.png": (290, 380, 350, 560)}})
    return [catalogo.achar_skin(s) for s in ("marvin", "magro", "largo", "pequeno")]


def test_sk15_mesmo_percentual_mesma_area_visivel(pastas):
    skins = _tres_personagens(pastas)
    for pct in PERCENTUAIS:
        areas = [_area(escala.quadro_parado(s, pct)) for s in skins]
        assert max(areas) / min(areas) <= 1.04, (pct, areas)


def test_sk16_area_cresce_com_o_quadrado_do_percentual(pastas):
    s = _tres_personagens(pastas)[2]
    a60 = _area(escala.quadro_parado(s, 60))
    a120 = _area(escala.quadro_parado(s, 120))
    assert 3.8 <= a120 / a60 <= 4.2


def test_sk17_marvin_nao_muda_de_tamanho():
    """O MARVIN e a referencia: 150 px de lado em 100%, como sempre."""
    marvin = catalogo.skin_padrao()
    for pct in PERCENTUAIS:
        lado = escala.lado_do_percentual(pct)
        assert escala.escala(marvin, pct) == pytest.approx(lado / 640.0)


def test_sk18_proporcao_da_imagem_e_mantida(pastas):
    skin(pastas, "f", {"idle": {"idle/f.png": (200, 100, 440, 580)}})  # 240x480 = 1:2
    q = escala.quadro_parado(catalogo.achar_skin("f"), 100)
    x0, y0, x1, y1 = escala.area_opaca(q)
    assert (y1 - y0) / (x1 - x0) == pytest.approx(2.0, rel=0.03)


def test_sk19_pes_na_mesma_linha_em_todas_as_skins(pastas):
    for s in _tres_personagens(pastas):
        q = escala.quadro_parado(s, 100)
        assert q.height - escala.area_opaca(q)[3] == 0, s.id


def test_sk20_todas_as_imagens_da_skin_na_mesma_escala(pastas):
    """Trocar de pose/expressao nao muda o tamanho do personagem."""
    skin(pastas, "poses", {
        "idle": {"idle/a.png": (230, 50, 410, 615)},
        "happy": {"poses/b.png": (150, 50, 490, 615)},     # bracos abertos
        "reading": {"poses/c.png": (100, 200, 540, 600)},  # sentado
    })
    s = catalogo.achar_skin("poses")
    f = escala.escala(s, 100)
    for estado, largura_fonte in (("idle", 180), ("happy", 340), ("reading", 440)):
        q = escala.quadro(s, s.imagens(estado)[0], 100)
        x0, _, x1, _ = escala.area_opaca(q)
        assert (x1 - x0) == pytest.approx(largura_fonte * f, abs=2), estado


def test_sk21_logo_muito_largo_fica_na_janela_e_na_mesma_proporcao(pastas):
    skin(pastas, "faixa", {"idle": {"idle/f.png": (20, 280, 620, 360)}},  # 7,5:1
         tipo="imagem")
    s = catalogo.achar_skin("faixa")
    marvin = catalogo.skin_padrao()
    razoes = []
    for pct in PERCENTUAIS:
        q = escala.quadro_parado(s, pct)
        x0, _, x1, _ = escala.area_opaca(q)
        assert x1 - x0 <= escala.ESPACO_MAX[0] + 3  # +3: borda suavizada
        razoes.append(_area(q) / _area(escala.quadro_parado(marvin, pct)))
    assert max(razoes) / min(razoes) <= 1.06, razoes


def test_sk22_cabe_na_janela_no_maior_percentual(pastas):
    skin(pastas, "alto", {"idle": {"idle/a.png": (300, 0, 340, 640)}})  # 1:16
    q = escala.quadro_parado(catalogo.achar_skin("alto"), 120)
    x0, y0, x1, y1 = escala.area_opaca(q)
    assert y1 - y0 <= escala.ESPACO_MAX[1] and x1 - x0 <= escala.ESPACO_MAX[0]


def test_sk23_imagem_transparente_ou_de_1_pixel_nao_quebra(pastas):
    raiz = pastas / "vazia"
    (raiz / "idle").mkdir(parents=True)
    Image.new("RGBA", (50, 50), (0, 0, 0, 0)).save(raiz / "idle" / "v.png")
    (raiz / "skin.json").write_text('{"estados": {"idle": ["idle/v.png"]}}', "utf-8")
    assert escala.quadro_parado(catalogo.achar_skin("vazia"), 100).size[0] >= 1

    raiz = pastas / "pixel"
    (raiz / "idle").mkdir(parents=True)
    Image.new("RGBA", (1, 1), (255, 0, 0, 255)).save(raiz / "idle" / "p.png")
    (raiz / "skin.json").write_text('{"estados": {"idle": ["idle/p.png"]}}', "utf-8")
    q = escala.quadro_parado(catalogo.achar_skin("pixel"), 100)
    assert q.size[0] == q.size[1] >= 1


@pytest.mark.parametrize("valor, lado", [(60, 90), (100, 150), (120, 180), (59, 90),
                                         (121, 180), ("abc", 135), (None, 135)])
def test_sk24_lado_pelo_percentual(valor, lado):
    assert escala.lado_do_percentual(valor) == lado


def test_sk25_compacto_cabe_na_caixa_e_todas_do_mesmo_tamanho():
    marvin = catalogo.skin_padrao()
    for pct in (60, 85, 120):
        quadros = escala.quadros_compactos(marvin, pct)
        assert len(quadros) == 3 and len({q.size for q in quadros}) == 1
        w, h = quadros[0].size
        assert w <= int(92 * pct / 100) and h <= int(64 * pct / 100)


def test_sk26_skin_sem_compacto_nao_tem_quadros(pastas):
    skin(pastas, "sem", {"idle": {"idle/s.png": (170, 35, 460, 630)}})
    assert escala.quadros_compactos(catalogo.achar_skin("sem"), 85) == []


def test_sk27_cache_recarrega_quando_a_imagem_muda(pastas):
    raiz = skin(pastas, "muda", {"idle": {"idle/m.png": (300, 300, 340, 630)}})
    s = catalogo.achar_skin("muda")
    antes = escala.escala(s, 100)
    figura(raiz / "idle" / "m.png", 640, (100, 35, 540, 630))
    os.utime(raiz / "idle" / "m.png", (5000, 5000))
    depois = escala.escala(catalogo.achar_skin("muda"), 100)
    assert depois < antes


def test_sk28_espaco_maximo_bate_com_a_janela_do_marvin():
    main = pytest.importorskip("marvin.main")
    w, h = main.MarvinCompanion.W, main.MarvinCompanion.H
    assert escala.ESPACO_MAX == (w - 4, h - 14)


# ------------------------------------------------------------------
# Tamanho proprio de cada skin
# ------------------------------------------------------------------

def test_sk29_cada_skin_guarda_o_proprio_tamanho(pastas):
    skin(pastas, "pessoa", {"idle": {"idle/p.png": (170, 35, 460, 630)}})
    skin(pastas, "logo", {"idle": {"idle/l.png": (50, 250, 590, 400)}}, tipo="imagem")
    cfg = {"skin": "marvin", "tamanho_normal": 90}

    catalogo.escolher_skin(cfg, "pessoa")
    assert cfg["tamanho_normal"] == 90
    cfg["tamanho_normal"] = 115
    catalogo.guardar_tamanho_da_skin(cfg)
    catalogo.escolher_skin(cfg, "marvin")
    assert cfg["tamanho_normal"] == 90
    catalogo.escolher_skin(cfg, "logo")
    catalogo.escolher_skin(cfg, "pessoa")
    assert cfg["tamanho_normal"] == 115
    assert cfg["tamanhos_por_skin"] == {"marvin": 90, "pessoa": 115, "logo": 90}


def test_sk30_titulo_do_tamanho_segue_a_skin(pastas):
    from marvin.ui import settings as S

    skin(pastas, "emp", {"idle": {"idle/e.png": (170, 35, 460, 630)}}, nome="EMP")

    class Janela:
        cfg = {"skin": "marvin"}

    assert S.SettingsWindow._titulo_do_tamanho(Janela) == "Tamanho do MARVIN"
    Janela.cfg = {"skin": "emp"}
    assert S.SettingsWindow._titulo_do_tamanho(Janela) == "Tamanho do EMP"
    Janela.cfg = {"skin": "gato"}
    assert S.SettingsWindow._titulo_do_tamanho(Janela) == "Tamanho do MARVIN"


def test_sk31_id_da_skin_nova_e_sempre_minusculo(pastas):
    """No Windows "Pedro" e "pedro" sao a mesma pasta: o id nao depende disso."""
    skin(pastas, "Pessoa Nova", {"idle": {"idle/p.png": (170, 35, 460, 630)}},
         ids_antigos=["Pessoa Nova"])
    figura(pastas / "Pessoa Nova" / "idle" / "01.png")   # sobra do formato antigo
    ids = [s.id for s in catalogo.todas_as_skins()]
    assert "pessoa_nova" in ids and "Pessoa Nova" not in ids
    cfg = {"skin": "Pessoa Nova"}
    catalogo.migrar_config(cfg)
    assert cfg["skin"] == "pessoa_nova"
    assert [a.name for a in catalogo.achar_skin("pessoa_nova").imagens("idle")] == ["p.png"]
