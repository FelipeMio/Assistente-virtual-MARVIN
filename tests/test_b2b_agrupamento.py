import datetime
import importlib.util
from pathlib import Path


def _load(nome):
    caminho = (
        Path(__file__).resolve().parents[1]
        / "extensions"
        / "b2b_telegram"
        / f"{nome}.py"
    )

    spec = importlib.util.spec_from_file_location(
        f"marvin_b2b_{nome}_test",
        caminho,
    )

    assert spec is not None
    assert spec.loader is not None

    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    return module


parser = _load("parser")
agrupamento = _load("agrupamento")


def _ts(dia, hora, minuto):
    return datetime.datetime(2026, 11, dia, hora, minuto).timestamp()


def _msg(*pares):
    linhas = ["\U0001f4e5 Novos arquivos encontrados:", ""]

    for pasta, arquivo in pares:
        linhas.append(f"\U0001f4c2 {pasta}")
        linhas.append(f"└── {arquivo}")
        linhas.append("")

    return "\n".join(linhas)


def _agrupar(itens):
    return agrupamento.agrupar_avisos(itens, parser.extrair_arquivos)


def test_titulo_na_primeira_linha_com_quantidade():
    texto = _agrupar([
        (_msg(("PASTA_A", "a.txt")), _ts(30, 16, 5)),
        (_msg(("PASTA_A", "b.txt")), _ts(30, 22, 0)),
    ])

    assert texto.splitlines()[0] == "2 avisos do B2B."
    assert "Recebidos entre 30/11 16:05 e 30/11 22:00." in texto


def test_arquivos_agrupados_por_pasta_sem_repetir():
    texto = _agrupar([
        (_msg(("PASTA_A", "a.txt"), ("PASTA_B", "c.txt")), _ts(30, 21, 0)),
        (_msg(("PASTA_A", "a.txt"), ("PASTA_A", "b.txt")), _ts(30, 22, 0)),
    ])

    assert "3 arquivos novos:" in texto
    assert texto.count("a.txt") == 1
    assert texto.count("PASTA_A") == 1

    linhas = texto.splitlines()
    i = linhas.index("PASTA_A")

    assert linhas[i + 1] == "  • a.txt"
    assert linhas[i + 2] == "  • b.txt"


def test_mensagem_que_nao_e_de_arquivo_aparece_com_horario():
    texto = _agrupar([
        (_msg(("PASTA_A", "a.txt")), _ts(30, 21, 0)),
        ("Robo reiniciado\ncom sucesso", _ts(30, 22, 15)),
    ])

    assert "1 arquivo novo:" in texto
    assert "Outra mensagem:" in texto
    assert "• 22:15 — Robo reiniciado com sucesso" in texto


def test_mensagem_longa_e_cortada():
    texto = _agrupar([
        ("x" * 1000, _ts(30, 21, 0)),
        ("ok", _ts(30, 21, 1)),
    ])

    linha = [l for l in texto.splitlines() if l.startswith("• 21:00")][0]

    assert linha.endswith("...")
    assert len(linha) < 340
