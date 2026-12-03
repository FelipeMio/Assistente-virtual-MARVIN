import importlib.util
from pathlib import Path


def _load(nome):
    caminho = (
        Path(__file__).resolve().parents[1]
        / "extensions" / "manual" / f"{nome}.py"
    )
    spec = importlib.util.spec_from_file_location(f"manual_{nome}_test", caminho)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


indice = _load("indice")
busca = _load("busca")


# (pagina, tamanho_fonte, texto) — imita um manual exportado do Word
LINHAS = [
    (1, 12, "Cabecalho"),
    (1, 16, "➢ Ordem das demandas:"),
    (1, 12, "1- Baixas (Alfa)"),
    (1, 12, "2- Baixas (Beta)"),
    (1, 18, "• Banco Beta"),
    (1, 14, "• Elegibilidade"),
    (1, 12, "Coletar dados do portal."),
    (2, 12, "Cabecalho"),
    (2, 14, "• Baixas"),
    (2, 12, "Abrir o Sigma"),
    (3, 12, "Cabecalho"),
    (3, 12, "Juntar os dados baixados"),
    (3, 20, "• Alfa"),
    (3, 14, "• Baixas"),
    (3, 12, "Importar arquivo de retorno"),
    (4, 12, "Cabecalho"),
    (4, 20, "Fórmulas/  atalhos"),
    (4, 12, "=PROCV(A2;B:B;1;0)"),
]


def _secoes():
    return indice.montar_secoes(LINHAS, total_paginas=4)


def test_divide_em_secoes_com_grupo():
    s = [(x["grupo"], x["titulo"]) for x in _secoes()]

    assert s == [
        ("", "Ordem das demandas"),
        ("Banco Beta", "Elegibilidade"),
        ("Banco Beta", "Baixas"),
        ("Alfa", "Baixas"),
        ("Fórmulas/ atalhos", "Fórmulas/ atalhos"),
    ]


def test_ignora_cabecalho_repetido():
    assert all("Cabecalho" not in x["texto"] for x in _secoes())


def test_secao_que_atravessa_paginas():
    baixas_beta = _secoes()[2]

    assert (baixas_beta["pagina"], baixas_beta["pagina_fim"]) == (2, 3)
    assert "Juntar os dados baixados" in baixas_beta["texto"]


def test_ids_sequenciais():
    assert [x["id"] for x in _secoes()] == [1, 2, 3, 4, 5]


def test_limpar_titulo():
    assert indice.limpar_titulo("➢ Marcação EA:") == "Marcação EA"
    assert indice.limpar_titulo("•  Outras  tarefas") == "Outras tarefas"


# ---- manuais.json (um manual por tarefa) ----

import json

MANUAIS = {
    "fonte": "manual.pdf",
    "manuais": [
        {
            "id": "alfa-baixas", "grupo": "Alfa", "titulo": "Baixas (Alfa)",
            "pagina": 12, "resumo": "Importar o retorno da Alfa.",
            "etapas": [
                {"titulo": "Importar no Sigma", "passos": [
                    {"texto": "Acesse o Sigma.", "imagens": ["p12_001.png"]},
                    {"texto": "Selecione os filtros.", "nota": "Somente o Bol."},
                ]},
            ],
            "observacoes": ["Conferir o total importado."],
            "palavras": ["retorno", "ret.txt"],
        },
        {
            "id": "beta-baixas", "grupo": "Banco Beta", "titulo": "Baixas (Beta)",
            "etapas": [{"passos": [{"texto": "Baixe os boletos do site."}]}],
        },
        {"id": "sem-titulo"},
    ],
}


def _gravar(pasta, dados):
    (pasta / indice.ARQUIVO_MANUAIS).write_text(
        json.dumps(dados, ensure_ascii=False), encoding="utf-8",
    )


def test_carregar_manuais_ignora_sem_titulo(tmp_path):
    _gravar(tmp_path, MANUAIS)

    dados = indice.carregar_manuais(tmp_path)

    assert [m["id"] for m in dados["manuais"]] == ["alfa-baixas", "beta-baixas"]


def test_carregar_manuais_ausente_ou_invalido(tmp_path):
    assert indice.carregar_manuais(tmp_path) is None

    (tmp_path / indice.ARQUIVO_MANUAIS).write_text("{nao e json", encoding="utf-8")
    assert indice.carregar_manuais(tmp_path) is None

    _gravar(tmp_path, {"manuais": []})
    assert indice.carregar_manuais(tmp_path) is None


def test_texto_do_manual_inclui_passos_notas_e_observacoes():
    texto = indice.texto_do_manual(MANUAIS["manuais"][0])

    for trecho in ("Importar o retorno", "Importar no Sigma", "Acesse o Sigma.",
                   "Somente o Bol.", "Conferir o total"):
        assert trecho in texto

    assert "p12_001.png" not in texto


def _registros():
    return indice.registros_de_busca(
        {"manuais": [m for m in MANUAIS["manuais"] if m.get("titulo")]}
    )


def _ids(consulta):
    return [r["id"] for r, _p, _t in busca.buscar(_registros(), consulta)]


def test_busca_nos_manuais_por_titulo_e_grupo():
    assert _ids("baixa alfa")[0] == "alfa-baixas"
    assert _ids("baixas beta")[0] == "beta-baixas"


def test_busca_nas_palavras_chave():
    assert _ids("retorno") == ["alfa-baixas"]


def test_busca_no_passo_mostra_o_trecho():
    registro, _p, trecho = busca.buscar(_registros(), "boletos site")[0]

    assert registro["id"] == "beta-baixas"
    assert trecho == "Baixe os boletos do site."
    assert registro["manual"]["titulo"] == "Baixas (Beta)"


def _titulos(consulta):
    return [
        (s["grupo"], s["titulo"])
        for s, _p, _t in busca.buscar(_secoes(), consulta)
    ]


def test_busca_ignora_acento_maiuscula_e_plural():
    assert _titulos("como fazer BAIXA da alfa")[0] == ("Alfa", "Baixas")
    assert _titulos("formulas")[0] == ("Fórmulas/ atalhos", "Fórmulas/ atalhos")


def test_busca_pelo_texto_da_secao():
    assert _titulos("sigma")[0] == ("Banco Beta", "Baixas")


def test_busca_vazia_lista_tudo_em_ordem():
    assert len(_titulos("")) == 5
    assert _titulos("")[0] == ("", "Ordem das demandas")


def test_busca_sem_resultado():
    assert _titulos("xyzw") == []


def test_trecho_mostra_a_linha_encontrada():
    _s, _p, trecho = busca.buscar(_secoes(), "retorno")[0]
    assert trecho == "Importar arquivo de retorno"
