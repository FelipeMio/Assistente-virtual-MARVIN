from marvin.theme import DARK, LIGHT, atualizar_paleta, get_modern_palette, get_palette


def test_atualizar_paleta_mantem_o_mesmo_objeto():
    paleta = get_palette("escuro")
    referencia = paleta  # ex.: o balao de fala guarda esta referencia

    atualizar_paleta(paleta, "claro")

    assert referencia is paleta
    assert referencia == LIGHT

    atualizar_paleta(paleta, "escuro")

    assert referencia == DARK


def test_perfis_tem_as_mesmas_chaves_nos_dois_temas():
    for perfil in ("task_form", "task_list", "settings", "home", "interaction", "checklist"):
        claro = get_modern_palette("claro", perfil)
        escuro = get_modern_palette("escuro", perfil)

        assert set(claro) == set(escuro), perfil
