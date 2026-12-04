"""
Busca nas secoes do manual.

Sem internet e sem IA: compara palavras, ignorando acentos,
maiusculas e plural simples ("baixa" acha "Baixas").
"""

import re
import unicodedata


PALAVRAS_VAZIAS = {
    "a", "o", "as", "os", "e", "de", "da", "do", "das", "dos",
    "em", "no", "na", "nos", "nas", "um", "uma", "para", "pra",
    "por", "com", "que", "como", "faz", "fazer", "faco", "eu",
    "onde", "qual", "quais", "se", "ao", "aos", "ou", "me", "meu",
    "minha", "e", "esta", "ta", "tem", "ter", "sobre", "quando",
}

PESO_TITULO = 10
PESO_PALAVRAS = 5
PESO_GRUPO = 3
PESO_TEXTO = 1
MAX_OCORRENCIAS_TEXTO = 3


def normalizar(texto):
    texto = unicodedata.normalize("NFKD", str(texto or ""))
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", " ", texto.lower()).strip()


def _normalizar_letra(c):
    base = "".join(
        x for x in unicodedata.normalize("NFKD", c)
        if not unicodedata.combining(x)
    ).lower()
    return base if len(base) == 1 else c.lower()


def trechos_para_grifar(texto, termos):
    """
    [(inicio, fim)] das palavras do texto que combinam com os
    termos da busca (mesma regra da busca: sem acento, prefixo e
    plural simples). Posicoes no texto original.
    """
    if not texto or not termos:
        return []

    # Normaliza letra a letra para as posicoes baterem com o original.
    plano = "".join(_normalizar_letra(c) for c in str(texto))
    trechos = []

    for achado in re.finditer(r"[a-z0-9]+", plano):
        palavra = achado.group()
        if any(_combina(t, palavra) for t in termos):
            trechos.append((achado.start(), achado.end()))

    return trechos


def palavras(texto):
    return [p for p in normalizar(texto).split() if p]


def termos_da_consulta(consulta):
    return [
        p for p in palavras(consulta)
        if p not in PALAVRAS_VAZIAS and (len(p) >= 2 or p.isdigit())
    ]


def _combina(termo, palavra):
    if palavra == termo:
        return True

    # "baix" -> "baixas"; "baixa" -> "baixas"
    if len(termo) >= 3 and palavra.startswith(termo):
        return True

    # "baixas" -> "baixa" (plural/variacao simples)
    if len(palavra) >= 4 and termo.startswith(palavra) and len(termo) - len(palavra) <= 2:
        return True

    return False


def _conta(termo, lista):
    return sum(1 for p in lista if _combina(termo, p))


def _trecho(texto, termos, limite=140):
    for linha in str(texto or "").splitlines():
        lp = palavras(linha)
        if any(_combina(t, p) for t in termos for p in lp):
            linha = linha.strip(" •-➢\t")
            if len(linha) > limite:
                linha = linha[: limite - 3] + "..."
            return linha

    # Palavra so no titulo: mostra o comeco da secao.
    for linha in str(texto or "").splitlines():
        linha = linha.strip(" •-➢\t")
        if len(linha) >= 4:
            return linha[: limite - 3] + "..." if len(linha) > limite else linha

    return ""


def buscar(secoes, consulta, limite=30):
    """
    Retorna [(secao, pontos, trecho)] do mais relevante
    para o menos. Consulta vazia lista tudo, em ordem.
    """
    termos = termos_da_consulta(consulta)

    if not termos:
        return [(s, 0, "") for s in secoes][:limite]

    resultados = []

    for ordem, secao in enumerate(secoes):
        titulo = palavras(secao.get("titulo"))
        grupo = palavras(secao.get("grupo"))
        chaves = palavras(secao.get("palavras"))
        texto = palavras(secao.get("texto"))

        pontos = 0
        achados = 0

        for termo in termos:
            t = _conta(termo, titulo)
            g = _conta(termo, grupo)
            k = _conta(termo, chaves)
            x = min(_conta(termo, texto), MAX_OCORRENCIAS_TEXTO)

            if t or g or k or x:
                achados += 1

            pontos += (
                PESO_TITULO * min(t, 1)
                + PESO_PALAVRAS * min(k, 1)
                + PESO_GRUPO * min(g, 1)
                + PESO_TEXTO * x
            )

        if not pontos:
            continue

        # Titulo coberto pela pergunta ("baixa alfa" ->
        # "Baixas") ganha de titulo maior ("Baixa conferencia...").
        if titulo:
            cobertos = sum(
                1 for p in titulo
                if any(_combina(t, p) for t in termos)
            )
            pontos += round(4 * cobertos / len(titulo))

        # Secao que tem TODAS as palavras vem primeiro.
        if achados == len(termos):
            pontos += 5 * len(termos)

        resultados.append(
            (pontos, -ordem, secao, _trecho(secao.get("texto"), termos))
        )

    resultados.sort(key=lambda r: (r[0], r[1]), reverse=True)

    return [(s, p, tr) for p, _o, s, tr in resultados][:limite]
