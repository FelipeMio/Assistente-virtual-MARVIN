"""
Gravacao dos manuais editados pela janela do Manual.

Antes de gravar, guarda uma copia do manuais.json em
    %USERPROFILE%\\.marvin\\manual\\backups\\
(as ultimas MAX_BACKUPS), para desfazer uma edicao errada
e so copiar o backup de volta.

Modulo puro: sem Tk. Usa PIL so para salvar prints novos.
"""

import copy
import json
import os
from datetime import datetime
from pathlib import Path

from .indice import ARQUIVO_MANUAIS, PASTA_IMAGENS


PASTA_BACKUPS = "backups"
MAX_BACKUPS = 30
LARGURA_MAX_PRINT = 1800


def _texto(valor):
    return str(valor or "").strip()


def limpar_manual(manual):
    """Copia do manual sem campos vazios, passos vazios e espacos sobrando."""
    m = copy.deepcopy(manual)

    for chave in ("titulo", "grupo", "resumo", "quando"):
        m[chave] = _texto(m.get(chave))

    if not m["quando"]:
        m.pop("quando")

    etapas = []

    for etapa in m.get("etapas") or []:
        passos = []

        for passo in etapa.get("passos") or []:
            novo = {"texto": _texto(passo.get("texto"))}

            imagens = [i for i in passo.get("imagens") or [] if _texto(i)]
            if imagens:
                novo["imagens"] = imagens

            if _texto(passo.get("nota")):
                novo["nota"] = _texto(passo.get("nota"))

            # Query: mantem a formatacao (quebras e recuos), so
            # tira linhas em branco do comeco e do fim.
            query = str(passo.get("query") or "").strip("\n").rstrip()
            if query.strip():
                novo["query"] = query

            if novo["texto"] or imagens or novo.get("query"):
                passos.append(novo)

        titulo = _texto(etapa.get("titulo"))

        if passos or titulo:
            etapas.append({"titulo": titulo, "passos": passos})

    m["etapas"] = etapas

    observacoes = [_texto(o) for o in m.get("observacoes") or [] if _texto(o)]
    if observacoes:
        m["observacoes"] = observacoes
    else:
        m.pop("observacoes", None)

    palavras = []
    for p in m.get("palavras") or []:
        p = _texto(p)
        if p and p.lower() not in (x.lower() for x in palavras):
            palavras.append(p)
    m["palavras"] = palavras

    arquivos = []
    for p in m.get("arquivos") or []:
        p = _texto(p)
        if p and p not in arquivos:
            arquivos.append(p)
    if arquivos:
        m["arquivos"] = arquivos
    else:
        m.pop("arquivos", None)

    return m


def problemas_do_manual(manual):
    """Lista do que impede salvar (vazia = pode salvar)."""
    problemas = []

    if not _texto(manual.get("titulo")):
        problemas.append("Dê um título para a tarefa.")

    if not any(e.get("passos") for e in manual.get("etapas") or []):
        problemas.append("A tarefa precisa de pelo menos um passo.")

    return problemas


def _ler_arquivo(pasta):
    arquivo = Path(pasta) / ARQUIVO_MANUAIS

    try:
        dados = json.loads(arquivo.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        dados = None

    if not isinstance(dados, dict):
        dados = {}

    dados.setdefault("manuais", [])

    return dados


def fazer_backup(pasta, agora=None):
    """Copia o manuais.json atual para backups/. Retorna o caminho ou None."""
    pasta = Path(pasta)
    arquivo = pasta / ARQUIVO_MANUAIS

    if not arquivo.exists():
        return None

    destino_dir = pasta / PASTA_BACKUPS
    destino_dir.mkdir(parents=True, exist_ok=True)

    carimbo = (agora or datetime.now()).strftime("%Y%m%d-%H%M%S")
    destino = destino_dir / f"manuais-{carimbo}.json"

    n = 1
    while destino.exists():
        n += 1
        destino = destino_dir / f"manuais-{carimbo}-{n}.json"

    destino.write_bytes(arquivo.read_bytes())

    antigos = sorted(destino_dir.glob("manuais-*.json"))
    for velho in antigos[:-MAX_BACKUPS]:
        try:
            velho.unlink()
        except OSError:
            pass

    return destino


def _gravar(pasta, dados):
    arquivo = Path(pasta) / ARQUIVO_MANUAIS
    temporario = arquivo.with_suffix(".tmp")

    temporario.write_text(
        json.dumps(dados, ensure_ascii=False, indent=1),
        encoding="utf-8",
    )

    # Troca de uma vez: se der erro no meio, o arquivo antigo fica inteiro.
    os.replace(temporario, arquivo)


def salvar_manual(pasta, manual):
    """
    Grava o manual (substitui o de mesmo id, ou adiciona no fim).
    Retorna o manual limpo que foi gravado.
    """
    limpo = limpar_manual(manual)
    problemas = problemas_do_manual(limpo)

    if problemas:
        raise ValueError(" ".join(problemas))

    dados = _ler_arquivo(pasta)
    manuais = dados["manuais"]

    for i, atual in enumerate(manuais):
        if isinstance(atual, dict) and atual.get("id") == limpo.get("id"):
            manuais[i] = limpo
            break
    else:
        manuais.append(limpo)

    fazer_backup(pasta)
    _gravar(pasta, dados)

    return limpo


def nome_para_imagem(pasta, agora=None):
    """Nome livre em imagens/ para um print novo."""
    imagens = Path(pasta) / PASTA_IMAGENS
    carimbo = (agora or datetime.now()).strftime("%Y%m%d_%H%M%S")

    n = 1
    while True:
        nome = f"editado_{carimbo}_{n:02d}.png"
        if not (imagens / nome).exists():
            return nome
        n += 1


def salvar_imagem(pasta, imagem):
    """Grava uma imagem PIL em imagens/ e retorna o nome do arquivo."""
    imagens = Path(pasta) / PASTA_IMAGENS
    imagens.mkdir(parents=True, exist_ok=True)

    imagem = imagem.convert("RGB")

    if imagem.width > LARGURA_MAX_PRINT:
        escala = LARGURA_MAX_PRINT / imagem.width
        imagem = imagem.resize(
            (LARGURA_MAX_PRINT, max(1, int(imagem.height * escala)))
        )

    nome = nome_para_imagem(pasta)
    imagem.save(imagens / nome, "PNG", optimize=True)

    return nome
