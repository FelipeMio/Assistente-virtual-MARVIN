"""
Ferramenta de apoio para manter os manuais da extensao "Manual".

Os manuais (manuais.json) sao escritos a mao, uma tarefa por
manual, a partir do TEXTO do PDF. Esta ferramenta so ajuda:

  1) Extrair um rascunho quando o PDF mudar:
       python -m pip install pymupdf
       python ferramentas/gerar_manual.py rascunho "C:\\caminho\\manual.pdf"

     Cria em  %USERPROFILE%\\.marvin\\manual\\rascunho :
       rascunho.txt     texto de cada secao, em ordem, com a marca
                        <<IMG pNN_NNN.png>> onde aparece cada print
       prints/          so a regiao de cada print (nao a pagina inteira)

     Copie para  imagens/  os prints que for usar e cite-os no passo
     certo do manuais.json. Confira se o print nao mostra dados
     pessoais (CPF, nomes) antes de usar.

  2) Conferir o manuais.json depois de editar:
       python ferramentas/gerar_manual.py validar

     Mostra erros de formato e prints citados que nao existem.

Tudo fica so no seu PC (fora do projeto e do Git).
"""

import importlib.util
import shutil
import sys
from pathlib import Path


RAIZ = Path(__file__).resolve().parents[1]
DESTINO = Path.home() / ".marvin" / "manual"
ZOOM_PRINT = 2.5


def _modulo_indice():
    caminho = RAIZ / "extensions" / "manual" / "indice.py"
    spec = importlib.util.spec_from_file_location("manual_indice", caminho)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def _itens_da_pagina(pagina, numero, pasta_prints, contador, pymupdf):
    """Linhas de texto e prints da pagina, de cima para baixo."""
    itens = []

    for bloco in pagina.get_text("dict")["blocks"]:
        if bloco.get("type") == 1:
            x0, y0, x1, y1 = bloco["bbox"]
            if (x1 - x0) < 12 or (y1 - y0) < 12:
                continue

            contador[0] += 1
            nome = f"p{numero:02d}_{contador[0]:03d}.png"
            area = pymupdf.Rect(x0 - 2, y0 - 2, x1 + 2, y1 + 2) & pagina.rect
            pix = pagina.get_pixmap(
                matrix=pymupdf.Matrix(ZOOM_PRINT, ZOOM_PRINT), clip=area,
            )
            pix.save(str(pasta_prints / nome))
            itens.append((y0, numero, None, f"<<IMG {nome}>>"))
            continue

        for linha in bloco.get("lines", []):
            spans = [s for s in linha["spans"] if s["text"].strip()]
            if not spans:
                continue

            texto = "".join(s["text"] for s in linha["spans"]).strip()
            tamanho = max(spans, key=lambda s: len(s["text"]))["size"]
            itens.append((linha["bbox"][1], numero, round(tamanho, 1), texto))

    itens.sort(key=lambda i: i[0])
    return itens


def rascunho(caminho_pdf):
    try:
        import pymupdf
    except ImportError:
        print("Instale antes:  python -m pip install pymupdf")
        return 1

    pdf = Path(caminho_pdf).expanduser()

    if not pdf.exists():
        print(f"Arquivo nao encontrado: {pdf}")
        return 1

    indice = _modulo_indice()
    saida = DESTINO / "rascunho"
    prints = saida / "prints"

    if prints.exists():
        shutil.rmtree(prints)
    prints.mkdir(parents=True)

    doc = pymupdf.open(str(pdf))
    contador = [0]
    itens = []

    for numero, pagina in enumerate(doc, 1):
        itens += _itens_da_pagina(pagina, numero, prints, contador, pymupdf)

    # Imagens nao tem tamanho de fonte: usa o do corpo para
    # que nunca sejam tratadas como titulo.
    corpo = indice.tamanho_do_corpo([(p, t, x) for _y, p, t, x in itens if t])
    linhas = [(p, t or corpo, x) for _y, p, t, x in itens]
    secoes = indice.montar_secoes(linhas, total_paginas=doc.page_count)

    with open(saida / "rascunho.txt", "w", encoding="utf-8") as f:
        for s in secoes:
            grupo = f"{s['grupo']} / " if s["grupo"] else ""
            f.write(f"\n=== {grupo}{s['titulo']}  (pag. {s['pagina']})\n")
            f.write(s["texto"].strip() + "\n")

    shutil.copyfile(pdf, DESTINO / "manual.pdf")

    print(f"{len(secoes)} secoes e {contador[0]} prints em {saida}")
    print("O PDF tambem foi copiado para", DESTINO / "manual.pdf")
    return 0


def validar():
    indice = _modulo_indice()
    arquivo = DESTINO / indice.ARQUIVO_MANUAIS
    dados = indice.carregar_manuais(DESTINO)

    if dados is None:
        print(f"Nao consegui ler {arquivo} (falta, JSON invalido ou vazio).")
        return 1

    erros = []
    ids = set()
    pasta = DESTINO / indice.PASTA_IMAGENS
    passos = 0

    for m in dados["manuais"]:
        nome = m.get("id") or m.get("titulo") or "?"

        if not m.get("titulo"):
            erros.append(f"{nome}: sem titulo")
        if m["id"] in ids:
            erros.append(f"{nome}: id repetido")
        ids.add(m["id"])

        for etapa in m["etapas"]:
            for passo in etapa.get("passos") or []:
                passos += 1
                if not passo.get("texto"):
                    erros.append(f"{nome}: passo sem texto")
                for img in passo.get("imagens") or []:
                    if not (pasta / img).exists():
                        erros.append(f"{nome}: print nao encontrado: {img}")

    for e in erros:
        print("ERRO", e)

    print(f"{len(dados['manuais'])} manuais, {passos} passos, {len(erros)} erros.")
    return 1 if erros else 0


def main(argv):
    if len(argv) >= 3 and argv[1] == "rascunho":
        return rascunho(argv[2])

    if len(argv) >= 2 and argv[1] == "validar":
        return validar()

    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
