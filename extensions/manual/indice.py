"""
Dados da extensao "Manual".

Formato (em %USERPROFILE%\\.marvin\\manual):
    manuais.json   um manual por tarefa (texto em etapas)
    imagens/*.png  prints recortados, citados pelos passos
    manual.pdf     PDF original (opcional, so para consulta)

manuais.json:
{
  "fonte": "manual.pdf",
  "manuais": [
    {
      "id": "beta-baixas", "grupo": "Banco Beta", "titulo": "Baixas (Beta)",
      "pagina": 2, "resumo": "...", "quando": "...",
      "etapas": [
        {"titulo": "...", "passos": [
            {"texto": "...", "imagens": ["p02_002.png"], "nota": "..."}
        ]}
      ],
      "observacoes": ["..."], "palavras": ["..."],
      "arquivos": ["*_retorno_*.csv"]   (opcional: arquivos do B2B
                                         que pedem esta tarefa)
    }
  ]
}

Tambem tem montar_secoes(), usado por ferramentas/gerar_manual.py
para separar o PDF em tarefas pelo tamanho da fonte dos titulos.
Modulo puro: sem Tk e sem PyMuPDF.
"""

import collections
import fnmatch
import json
import re
from pathlib import Path


ARQUIVO_MANUAIS = "manuais.json"
PASTA_IMAGENS = "imagens"


# ------------------------------------------------------------------
# Leitura dos manuais
# ------------------------------------------------------------------

def carregar_manuais(pasta):
    """Le manuais.json, ou None se nao existir/for invalido."""
    arquivo = Path(pasta) / ARQUIVO_MANUAIS

    try:
        dados = json.loads(arquivo.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None

    if not isinstance(dados, dict):
        return None

    manuais = [
        m for m in dados.get("manuais") or []
        if isinstance(m, dict) and m.get("titulo")
    ]

    if not manuais:
        return None

    for i, m in enumerate(manuais, 1):
        m.setdefault("id", f"manual-{i}")
        m.setdefault("grupo", "")
        m.setdefault("etapas", [])

    dados["manuais"] = manuais

    return dados


def texto_do_manual(manual):
    """Todo o texto do manual, uma linha por item (para busca)."""
    linhas = []

    for chave in ("resumo", "quando"):
        if manual.get(chave):
            linhas.append(str(manual[chave]))

    for etapa in manual.get("etapas") or []:
        if etapa.get("titulo"):
            linhas.append(str(etapa["titulo"]))

        for passo in etapa.get("passos") or []:
            linhas.extend(str(passo.get("texto", "")).splitlines())

            if passo.get("nota"):
                linhas.append(str(passo["nota"]))

    linhas.extend(str(o) for o in manual.get("observacoes") or [])

    # Sem as marcas de negrito (**): nao atrapalham busca nem trecho.
    return "\n".join(l for l in linhas if l.strip()).replace("**", "")


def registros_de_busca(dados):
    """Converte os manuais no formato usado por busca.buscar()."""
    registros = []

    for manual in (dados or {}).get("manuais") or []:
        registros.append({
            "id": manual["id"],
            "titulo": manual.get("titulo", ""),
            "grupo": manual.get("grupo", ""),
            "palavras": " ".join(manual.get("palavras") or []),
            "texto": texto_do_manual(manual),
            "manual": manual,
        })

    return registros


def padroes_de_arquivo(manual):
    """Padroes (estilo *.csv) de arquivos que pedem esta tarefa."""
    return [
        str(p).strip()
        for p in manual.get("arquivos") or []
        if str(p).strip()
    ]


def manuais_do_arquivo(dados, nome_arquivo):
    """
    Manuais cujo padrao combina com o nome do arquivo
    (sem diferenciar maiusculas; ignora a pasta).
    """
    nome = re.split(r"[\\/]", str(nome_arquivo or "").strip())[-1].lower()

    if not nome:
        return []

    achados = []

    for manual in (dados or {}).get("manuais") or []:
        for padrao in padroes_de_arquivo(manual):
            if fnmatch.fnmatchcase(nome, padrao.lower()):
                achados.append(manual)
                break

    return achados


# ------------------------------------------------------------------
# Separacao do PDF em tarefas (usado pelo extrator)
# ------------------------------------------------------------------

def limpar_titulo(texto):
    """Tira marcadores (•, ➢, -) e o ':' do fim."""
    t = str(texto or "").strip()

    while len(t) > 1 and t[0] in "•➢-–*·▪◦ ":
        t = t[1:].strip()

    return " ".join(t.rstrip(":").split())


def tamanho_do_corpo(linhas):
    """Tamanho de fonte mais comum = texto normal."""
    contagem = collections.Counter(
        round(tamanho) for _p, tamanho, _t in linhas
    )

    if not contagem:
        return 12

    return contagem.most_common(1)[0][0]


def cabecalhos_repetidos(linhas, total_paginas):
    """Textos em mais da metade das paginas (cabecalho/rodape)."""
    paginas_por_texto = collections.defaultdict(set)

    for pagina, _tamanho, texto in linhas:
        paginas_por_texto[texto.strip()].add(pagina)

    limite = max(2, total_paginas // 2)

    return {
        texto
        for texto, paginas in paginas_por_texto.items()
        if len(paginas) > limite
    }


def nivel_do_titulo(tamanho, texto, corpo):
    """'grupo', 'secao' ou None, pelo tamanho da fonte."""
    if len(str(texto).strip()) > 90:
        return None

    if tamanho >= corpo + 6:
        return "grupo"

    if tamanho >= corpo + 2:
        return "secao"

    return None


def montar_secoes(linhas, total_paginas=None):
    """
    linhas: (pagina, tamanho_fonte, texto) na ordem do documento.
    Retorna [{id, grupo, titulo, pagina, pagina_fim, texto}].
    """
    if total_paginas is None:
        total_paginas = max((p for p, _s, _t in linhas), default=1)

    corpo = tamanho_do_corpo(linhas)
    ignorar = cabecalhos_repetidos(linhas, total_paginas)

    secoes = []
    grupo = ""
    atual = None

    def fechar():
        if atual is not None and (atual["texto"] or atual["titulo"]):
            atual["texto"] = "\n".join(atual["texto"]).strip()
            secoes.append(atual)

    for pagina, tamanho, texto in linhas:
        texto = str(texto or "").strip()

        if not texto or texto in ignorar:
            continue

        nivel = nivel_do_titulo(tamanho, texto, corpo)

        if nivel == "grupo":
            fechar()
            grupo = limpar_titulo(texto)
            atual = {"grupo": grupo, "titulo": grupo, "pagina": pagina,
                     "pagina_fim": pagina, "texto": [], "_so_grupo": True}
            continue

        if nivel == "secao":
            if atual is not None and atual.get("_so_grupo") and not atual["texto"]:
                atual = None
            else:
                fechar()

            atual = {"grupo": grupo, "titulo": limpar_titulo(texto),
                     "pagina": pagina, "pagina_fim": pagina, "texto": []}
            continue

        if atual is None:
            atual = {"grupo": grupo, "titulo": grupo or "Início",
                     "pagina": pagina, "pagina_fim": pagina, "texto": []}

        atual["texto"].append(texto)
        atual["pagina_fim"] = max(atual["pagina_fim"], pagina)

    fechar()

    for i, secao in enumerate(secoes, 1):
        secao.pop("_so_grupo", None)
        secao["id"] = i

    return secoes
