"""
Negrito no texto do manual: **assim**.

O texto fica salvo com as marcas ** no manuais.json; a janela
do manual mostra em negrito e esconde as marcas. No editor,
Ctrl+B (ou o botao "Negrito") poe/tira as marcas na selecao.

Modulo puro: sem Tk.
"""

MARCA = "**"


def partes_negrito(texto):
    """[(trecho, negrito)] na ordem. Marca sem par fica como texto."""
    pedacos = str(texto or "").split(MARCA)

    if len(pedacos) % 2 == 0:
        # Numero impar de marcas: a ultima nao fecha nada.
        pedacos[-2] = pedacos[-2] + MARCA + pedacos[-1]
        pedacos.pop()

    return [(p, i % 2 == 1) for i, p in enumerate(pedacos) if p]


def sem_marcas(texto):
    return "".join(p for p, _ in partes_negrito(texto))


def alternar_negrito(texto, inicio, fim):
    """
    Poe (ou tira, se ja estiver) negrito no trecho [inicio, fim).
    Sem selecao, insere **** e deixa o cursor no meio.
    Retorna (novo_texto, novo_inicio, novo_fim).
    """
    texto = str(texto or "")
    inicio, fim = sorted((max(0, inicio), min(len(texto), fim)))
    n = len(MARCA)

    if inicio == fim:
        novo = texto[:inicio] + MARCA * 2 + texto[inicio:]
        return novo, inicio + n, inicio + n

    trecho = texto[inicio:fim]

    # Selecionou so o miolo de um trecho ja em negrito: tira.
    if texto[inicio - n:inicio] == MARCA and texto[fim:fim + n] == MARCA:
        novo = texto[:inicio - n] + trecho + texto[fim + n:]
        return novo, inicio - n, fim - n

    # Selecionou junto com as marcas: tira.
    if len(trecho) >= 2 * n and trecho.startswith(MARCA) and trecho.endswith(MARCA):
        miolo = trecho[n:-n]
        novo = texto[:inicio] + miolo + texto[fim:]
        return novo, inicio, inicio + len(miolo)

    novo = texto[:inicio] + MARCA + trecho + MARCA + texto[fim:]
    return novo, inicio + n, fim + n
