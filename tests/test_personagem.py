"""Skins: gato, imagem unica (ex.: logo) ou pasta animada."""

import pytest
from PIL import Image

try:
    from marvin import sprites
except Exception:  # pragma: no cover - ambiente sem Tk
    sprites = None

pytestmark = pytest.mark.skipif(sprites is None, reason="sprites precisa do Tk")


def _logo_fundo_branco(caminho):
    img = Image.new("RGB", (200, 100), (255, 255, 255))
    for x in range(60, 140):
        for y in range(30, 70):
            img.putpixel((x, y), (200, 160, 40))
    img.save(caminho)


def _quadro(caminho, cor):
    caminho.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    for x in range(20, 44):
        for y in range(20, 60):
            img.putpixel((x, y), cor)
    img.save(caminho)


def test_preparar_skin_copia_a_imagem_exatamente(tmp_path):
    origem = tmp_path / "logo.png"
    _logo_fundo_branco(origem)

    nome = sprites.preparar_skin(origem, pasta=tmp_path / "s", nome="Empresa X")

    assert nome == "Empresa X.png"
    assert (tmp_path / "s" / nome).read_bytes() == origem.read_bytes()


def test_preparar_skin_converte_jpg_sem_mexer_no_desenho(tmp_path):
    origem = tmp_path / "logo.bmp"
    _logo_fundo_branco(origem)

    nome = sprites.preparar_skin(origem, pasta=tmp_path / "s")

    img = Image.open(tmp_path / "s" / nome)
    assert img.size == (200, 100)
    assert img.convert("RGB").getpixel((0, 0)) == (255, 255, 255)


def test_preparar_skin_nao_sobrescreve(tmp_path):
    origem = tmp_path / "logo.png"
    _logo_fundo_branco(origem)

    a = sprites.preparar_skin(origem, pasta=tmp_path / "s", nome="X")
    b = sprites.preparar_skin(origem, pasta=tmp_path / "s", nome="X")

    assert (a, b) == ("X.png", "X 2.png")


def test_lista_skins_gato_primeiro_e_pastas_validas(tmp_path):
    (tmp_path / "Zeta.png").write_bytes(b"")
    _quadro(tmp_path / "Robo" / "idle" / "01.png", (0, 0, 255, 255))
    (tmp_path / "pasta_vazia").mkdir()

    assert sprites.lista_skins(tmp_path) == [
        ("gato", "MARVIN (gato)"), ("Robo", "Robo"), ("Zeta.png", "Zeta"),
    ]


def test_skin_configurada_aceita_nome_antigo():
    assert sprites.skin_configurada({}) == "gato"
    assert sprites.skin_configurada({"personagem": "Logo.png"}) == "Logo.png"
    assert sprites.skin_configurada(
        {"skin": "Robo", "personagem": "Logo.png"}
    ) == "Robo"


def test_previa_de_pasta_tem_piscada(tmp_path):
    _quadro(tmp_path / "Robo" / "idle" / "01.png", (0, 0, 255, 255))
    _quadro(tmp_path / "Robo" / "idle" / "02.png", (0, 255, 0, 255))

    quadros, pixel_art = sprites.quadros_de_previa("Robo", pasta=tmp_path)

    assert len(quadros) == 2 and pixel_art


def test_previa_do_gato_usa_assets():
    quadros, pixel_art = sprites.quadros_de_previa("gato")
    assert quadros and pixel_art


def test_compacto_so_quando_a_skin_tem(tmp_path):
    (tmp_path / "Logo.png").write_bytes(b"")
    _quadro(tmp_path / "Robo" / "idle" / "01.png", (0, 0, 255, 255))
    _quadro(tmp_path / "Completo" / "idle" / "01.png", (0, 0, 255, 255))
    _quadro(tmp_path / "Completo" / "compact" / "01.png", (0, 0, 255, 255))

    assert sprites.skin_tem_compacto("gato")
    assert sprites.skin_tem_compacto("Completo", pasta=tmp_path)
    assert not sprites.skin_tem_compacto("Robo", pasta=tmp_path)
    assert not sprites.skin_tem_compacto("Logo.png", pasta=tmp_path)


def test_imagem_unica_segue_o_tamanho_e_nao_recorta(tmp_path):
    img = Image.new("RGBA", (400, 400), (0, 0, 0, 0))
    for x in range(100, 300):
        for y in range(150, 250):
            img.putpixel((x, y), (200, 160, 40, 255))
    img.save(tmp_path / "Logo.png")

    for tamanho in (90, 180):
        quadro = sprites.imagem_normal_da_skin("Logo.png", tamanho, pasta=tmp_path)
        assert quadro.size == (tamanho, tamanho)
        # A margem transparente da imagem continua la (sem recorte).
        assert quadro.getpixel((2, 2))[3] == 0
        assert quadro.getpixel((tamanho // 2, tamanho // 2))[3] == 255
