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


def _logo_com_margem(caminho, lado=400, caixa=(100, 150, 300, 250)):
    img = Image.new("RGBA", (lado, lado), (0, 0, 0, 0))
    for x in range(caixa[0], caixa[2]):
        for y in range(caixa[1], caixa[3]):
            img.putpixel((x, y), (200, 160, 40, 255))
    img.save(caminho)


def _area_visivel(quadro):
    x0, y0, x1, y1 = sprites.area_opaca(quadro)
    return (x1 - x0) * (y1 - y0)


def test_imagem_unica_fica_no_quadro_do_tamanho(tmp_path):
    _logo_com_margem(tmp_path / "Logo.png")

    for tamanho in (90, 180):
        quadro = sprites.imagem_normal_da_skin("Logo.png", tamanho, pasta=tmp_path)
        assert quadro.size == (tamanho, tamanho)
        assert quadro.getpixel((2, 2))[3] == 0


def test_margem_transparente_nao_muda_o_tamanho_visual(tmp_path):
    # Mesmo desenho, um com muita margem transparente e outro sem.
    _logo_com_margem(tmp_path / "Com margem.png", 800, (300, 350, 500, 450))
    _logo_com_margem(tmp_path / "Sem margem.png", 200, (0, 0, 200, 100))

    a = sprites.imagem_normal_da_skin("Com margem.png", 150, pasta=tmp_path)
    b = sprites.imagem_normal_da_skin("Sem margem.png", 150, pasta=tmp_path)

    assert abs(_area_visivel(a) - _area_visivel(b)) <= 0.03 * _area_visivel(b)


def test_skin_de_imagem_ocupa_a_area_do_gato_no_mesmo_percentual(tmp_path):
    # Desenho quase quadrado: cabe no quadro com a mesma area do gato.
    _logo_com_margem(tmp_path / "Quadrado.png", 400, (100, 100, 260, 300))
    area_do_gato, _base = sprites.referencia_do_gato()

    for tamanho in (90, 120, 150, 180):
        quadro = sprites.imagem_normal_da_skin("Quadrado.png", tamanho, pasta=tmp_path)
        esperado = area_do_gato * tamanho * tamanho
        assert abs(_area_visivel(quadro) - esperado) <= 0.06 * esperado


def test_logo_largo_cresce_na_mesma_proporcao_em_todos_os_tamanhos(tmp_path):
    # Muito largo: limitado pela largura do quadro, mas a proporcao
    # entre os tamanhos e mantida (dobra o lado -> 4x a area).
    _logo_com_margem(tmp_path / "Largo.png", 1000, (100, 450, 900, 550))

    pequeno = sprites.imagem_normal_da_skin("Largo.png", 90, pasta=tmp_path)
    grande = sprites.imagem_normal_da_skin("Largo.png", 180, pasta=tmp_path)

    assert sprites.area_opaca(grande)[2] - sprites.area_opaca(grande)[0] <= 180
    razao = _area_visivel(grande) / _area_visivel(pequeno)
    assert 3.6 <= razao <= 4.4


def test_nome_curto_da_skin(tmp_path):
    _logo_com_margem(tmp_path / "Empresa Exemplo.png")
    _logo_com_margem(tmp_path / "Outra.png")
    (tmp_path / "nomes.json").write_text(
        '{"Empresa Exemplo.png": "EXE"}', encoding="utf-8"
    )

    assert sprites.nome_curto_da_skin("gato") == "MARVIN"
    assert sprites.nome_curto_da_skin("Empresa Exemplo.png", pasta=tmp_path) == "EXE"
    assert sprites.nome_curto_da_skin("Outra.png", pasta=tmp_path) == "Outra"
    assert ("Empresa Exemplo.png", "EXE") in sprites.lista_skins(tmp_path)


def test_nomes_json_quebrado_e_ignorado(tmp_path):
    _logo_com_margem(tmp_path / "Logo.png")
    (tmp_path / "nomes.json").write_text("{nao e json", encoding="utf-8")

    assert sprites.nome_curto_da_skin("Logo.png", pasta=tmp_path) == "Logo"
