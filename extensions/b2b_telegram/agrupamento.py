"""
Junta varios avisos do B2B em uma unica mensagem.

Sem isso, cada aviso que chegava com o usuario fora
precisava do seu proprio "Entendi" (ex.: 25 cliques
seguidos ao voltar de manha).

Modulo sem Tk e sem import relativo, para ser testado
isoladamente (mesmo esquema de tests/test_b2b_parser.py).
"""

import datetime


MAX_OUTRA_MENSAGEM = 300


def _hora(epoch):
    return (
        datetime.datetime
        .fromtimestamp(epoch)
        .strftime("%d/%m %H:%M")
    )


def agrupar_avisos(itens, extrair_arquivos):
    """
    itens: lista de (texto_original, recebido_em_epoch).
    extrair_arquivos: parser.extrair_arquivos.

    Retorna o texto do aviso. A primeira linha e o titulo
    (B2BAlertWindow usa a 1a linha como titulo).
    """
    itens = list(itens)

    pastas = {}
    vistos = set()
    outras = []

    for texto, recebido_em in itens:
        arquivos = extrair_arquivos(texto)

        if not arquivos:
            limpo = " ".join(str(texto or "").split())

            if len(limpo) > MAX_OUTRA_MENSAGEM:
                limpo = limpo[: MAX_OUTRA_MENSAGEM - 3] + "..."

            outras.append((recebido_em, limpo))
            continue

        for item in arquivos:
            pasta = item.get("pasta") or "(sem pasta)"
            arquivo = item["arquivo"]

            chave = (pasta, arquivo)

            if chave in vistos:
                continue

            vistos.add(chave)
            pastas.setdefault(pasta, []).append(arquivo)

    linhas = [f"{len(itens)} avisos do B2B."]

    horarios = [recebido for _, recebido in itens]

    if horarios:
        inicio = _hora(min(horarios))
        fim = _hora(max(horarios))

        if inicio == fim:
            linhas.append(f"Recebidos em {inicio}.")
        else:
            linhas.append(f"Recebidos entre {inicio} e {fim}.")

    total_arquivos = len(vistos)

    if total_arquivos:
        linhas.append("")
        linhas.append(
            "1 arquivo novo:"
            if total_arquivos == 1
            else f"{total_arquivos} arquivos novos:"
        )

        for pasta, arquivos in pastas.items():
            linhas.append("")
            linhas.append(pasta)

            for arquivo in arquivos:
                linhas.append(f"  • {arquivo}")

    if outras:
        linhas.append("")
        linhas.append(
            "Outra mensagem:"
            if len(outras) == 1
            else "Outras mensagens:"
        )

        for recebido_em, texto in outras:
            hora = _hora(recebido_em)[-5:]
            linhas.append(f"• {hora} — {texto}")

    return "\n".join(linhas)
