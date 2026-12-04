"""Negrito (**assim**) no manual."""

import importlib.util
import sys
from pathlib import Path

ARQ = Path(__file__).resolve().parents[1] / "extensions" / "manual" / "formatacao.py"
spec = importlib.util.spec_from_file_location("manual_formatacao_test", ARQ)
fmt = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = fmt
spec.loader.exec_module(fmt)


def test_partes_negrito():
    assert fmt.partes_negrito("Abra o **Setor** e clique em **OK**.") == [
        ("Abra o ", False), ("Setor", True), (" e clique em ", False),
        ("OK", True), (".", False),
    ]


def test_marca_sem_par_fica_como_texto():
    assert fmt.sem_marcas("custo ** sem fechar") == "custo ** sem fechar"
    assert fmt.partes_negrito("**a** e ** solto") == [
        ("a", True), (" e ** solto", False),
    ]


def test_sem_marcas():
    assert fmt.sem_marcas("**Atenção:** confira") == "Atenção: confira"
    assert fmt.sem_marcas("") == ""


def test_alternar_poe_negrito():
    texto = "Abra o Setor agora"
    novo, a, b = fmt.alternar_negrito(texto, 7, 12)
    assert novo == "Abra o **Setor** agora"
    assert novo[a:b] == "Setor"


def test_alternar_tira_negrito_selecionando_o_miolo():
    texto = "Abra o **Setor** agora"
    novo, a, b = fmt.alternar_negrito(texto, 9, 14)
    assert novo == "Abra o Setor agora"
    assert novo[a:b] == "Setor"


def test_alternar_tira_negrito_selecionando_com_marcas():
    texto = "Abra o **Setor** agora"
    novo, a, b = fmt.alternar_negrito(texto, 7, 16)
    assert novo == "Abra o Setor agora"
    assert novo[a:b] == "Setor"


def test_alternar_sem_selecao_insere_marcas():
    novo, a, b = fmt.alternar_negrito("Abra ", 5, 5)
    assert novo == "Abra ****"
    assert a == b == 7
