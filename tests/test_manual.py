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


# ---- edicao (lapis) ----

edicao = None


def _edicao():
    # edicao.py usa import relativo: carrega como pacote.
    import sys
    import types

    global edicao
    if edicao is None:
        pasta = Path(__file__).resolve().parents[1] / "extensions" / "manual"
        pacote = types.ModuleType("manual_pkg_test")
        pacote.__path__ = [str(pasta)]
        sys.modules["manual_pkg_test"] = pacote
        for nome in ("indice", "edicao"):
            spec = importlib.util.spec_from_file_location(
                f"manual_pkg_test.{nome}", pasta / f"{nome}.py"
            )
            mod = importlib.util.module_from_spec(spec)
            sys.modules[spec.name] = mod
            spec.loader.exec_module(mod)
        edicao = sys.modules["manual_pkg_test.edicao"]
    return edicao


def test_limpar_manual_tira_vazios():
    ed = _edicao()
    m = ed.limpar_manual({
        "id": "x", "titulo": "  Tarefa ", "quando": " ",
        "etapas": [
            {"titulo": "", "passos": [{"texto": " Faça ", "nota": ""}, {"texto": ""}]},
            {"titulo": "", "passos": [{"texto": " "}]},
            {"titulo": "", "passos": [{"texto": "", "imagens": ["a.png"]}]},
        ],
        "observacoes": ["", " Ok "],
        "palavras": ["a", "A", " b "],
    })

    assert m["titulo"] == "Tarefa"
    assert "quando" not in m
    assert m["etapas"] == [
        {"titulo": "", "passos": [{"texto": "Faça"}]},
        {"titulo": "", "passos": [{"texto": "", "imagens": ["a.png"]}]},
    ]
    assert m["observacoes"] == ["Ok"]
    assert m["palavras"] == ["a", "b"]


def test_problemas_do_manual():
    ed = _edicao()
    assert ed.problemas_do_manual({"titulo": "", "etapas": []}) == [
        "Dê um título para a tarefa.",
        "A tarefa precisa de pelo menos um passo.",
    ]


def test_salvar_manual_substitui_e_faz_backup(tmp_path):
    ed = _edicao()
    _gravar(tmp_path, MANUAIS)

    editado = json.loads(json.dumps(MANUAIS["manuais"][0]))
    editado["titulo"] = "Baixas (Alfa) novo"

    ed.salvar_manual(tmp_path, editado)

    dados = json.loads((tmp_path / "manuais.json").read_text(encoding="utf-8"))
    assert dados["manuais"][0]["titulo"] == "Baixas (Alfa) novo"
    assert len(dados["manuais"]) == 3          # mantem ate o invalido
    assert dados["fonte"] == "manual.pdf"

    backups = list((tmp_path / "backups").glob("manuais-*.json"))
    assert len(backups) == 1
    antigo = json.loads(backups[0].read_text(encoding="utf-8"))
    assert antigo["manuais"][0]["titulo"] == "Baixas (Alfa)"


def test_salvar_manual_novo_vai_para_o_fim(tmp_path):
    ed = _edicao()
    _gravar(tmp_path, MANUAIS)

    ed.salvar_manual(tmp_path, {
        "id": "nova", "titulo": "Nova",
        "etapas": [{"passos": [{"texto": "Passo"}]}],
    })

    dados = indice.carregar_manuais(tmp_path)
    assert dados["manuais"][-1]["id"] == "nova"


def test_salvar_manual_invalido_nao_grava(tmp_path):
    import pytest

    ed = _edicao()
    _gravar(tmp_path, MANUAIS)
    antes = (tmp_path / "manuais.json").read_bytes()

    with pytest.raises(ValueError):
        ed.salvar_manual(tmp_path, {"id": "x", "titulo": "", "etapas": []})

    assert (tmp_path / "manuais.json").read_bytes() == antes
    assert not (tmp_path / "backups").exists()


def test_backups_limitados(tmp_path):
    from datetime import datetime, timedelta

    ed = _edicao()
    _gravar(tmp_path, MANUAIS)
    base = datetime(2026, 1, 1)

    for i in range(ed.MAX_BACKUPS + 5):
        ed.fazer_backup(tmp_path, agora=base + timedelta(minutes=i))

    assert len(list((tmp_path / "backups").glob("*.json"))) == ed.MAX_BACKUPS


def test_salvar_imagem_nome_unico(tmp_path):
    from PIL import Image

    ed = _edicao()
    a = ed.salvar_imagem(tmp_path, Image.new("RGB", (3000, 100)))
    b = ed.salvar_imagem(tmp_path, Image.new("RGB", (10, 10)))

    assert a != b
    with Image.open(tmp_path / "imagens" / a) as img:
        assert img.width == ed.LARGURA_MAX_PRINT


# ---- arquivos do B2B -> "Como fazer" ----

def _dados_com_arquivos():
    return {"manuais": [
        {"id": "retorno", "titulo": "Retorno", "arquivos": ["*_retorno_*_out.csv"]},
        {"id": "relatorio", "titulo": "Relatorio", "arquivos": ["RELATORIO.xlsx", "RELATORIO_*.xlsx"]},
        {"id": "sem", "titulo": "Sem arquivos"},
    ]}


def test_manuais_do_arquivo_por_padrao():
    d = _dados_com_arquivos()
    ids = lambda nome: [m["id"] for m in indice.manuais_do_arquivo(d, nome)]

    assert ids("20261203_123_retorno_1618_out.csv") == ["retorno"]
    assert ids("relatorio.XLSX") == ["relatorio"]
    assert ids("RELATORIO_EXTRA.xlsx") == ["relatorio"]
    assert ids(r"PASTA\\sub/RELATORIO.xlsx") == ["relatorio"]
    assert ids("RELATORIO.csv") == []
    assert ids("") == []


def test_limpar_manual_guarda_padroes_de_arquivo():
    ed = _edicao()
    base = {"titulo": "T", "etapas": [{"passos": [{"texto": "p"}]}]}

    m = ed.limpar_manual(dict(base, arquivos=[" a*.csv ", "", "a*.csv"]))
    assert m["arquivos"] == ["a*.csv"]

    assert "arquivos" not in ed.limpar_manual(dict(base, arquivos=[" "]))


# ---- query por passo ----

def test_limpar_manual_guarda_query_com_formatacao():
    ed = _edicao()
    sql = "\n\nSELECT *\n  FROM tabela\n WHERE id = 1   \n\n"
    m = ed.limpar_manual({
        "titulo": "T",
        "etapas": [{"passos": [
            {"texto": "Rode a query", "query": sql},
            {"texto": "", "query": "SELECT 1"},     # so a query: fica
            {"texto": "Sem query", "query": "   \n "},
        ]}],
    })

    passos = m["etapas"][0]["passos"]
    assert passos[0]["query"] == "SELECT *\n  FROM tabela\n WHERE id = 1"
    assert passos[1] == {"texto": "", "query": "SELECT 1"}
    assert "query" not in passos[2]


def test_query_nao_entra_na_busca():
    manual = {"titulo": "T", "etapas": [{"passos": [
        {"texto": "Rode a consulta", "query": "SELECT segredo FROM tabela"},
    ]}]}

    assert "SELECT" not in indice.texto_do_manual(manual)


# ---- grifo das palavras pesquisadas ----

def _grifos(texto, consulta):
    termos = busca.termos_da_consulta(consulta)
    return [texto[a:b] for a, b in busca.trechos_para_grifar(texto, termos)]


def test_grifo_sem_acento_e_maiuscula():
    texto = "Abra a Gestão e confira a GESTAO do sistema."
    assert _grifos(texto, "gestao") == ["Gestão", "GESTAO"]


def test_grifo_prefixo_e_plural():
    texto = "Faça as baixas. Depois confira a baixa do dia."
    assert _grifos(texto, "baixa") == ["baixas", "baixa"]


def test_grifo_ignora_palavras_vazias_e_busca_vazia():
    texto = "Acesse o Navicat e rode a query."
    assert _grifos(texto, "como faço no navicat") == ["Navicat"]
    assert _grifos(texto, "") == []


def test_grifo_posicoes_batem_com_texto_original():
    texto = "Ação: ‘Id_ Gestão’, então rodar."
    for a, b in busca.trechos_para_grifar(texto, ["gestao"]):
        assert texto[a:b] == "Gestão"
