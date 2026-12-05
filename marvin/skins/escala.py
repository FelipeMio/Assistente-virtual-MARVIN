"""
Escala das skins: o mesmo percentual = o mesmo tamanho na tela,
em qualquer skin.

Regra (uma so, para todas):
  1. Mede-se a parte VISIVEL (sem margem transparente) da imagem de
     referencia de cada skin (o primeiro idle).
  2. A referencia comum e o MARVIN: no percentual p, a parte visivel
     dele ocupa a area A(p). Toda skin, no mesmo p, ocupa a mesma
     area A(p) (sem esticar: a proporcao da imagem e mantida).
  3. Isso da um "fator-base" por skin, calculado uma vez. TODAS as
     imagens da skin (parado, poses, expressoes, manual) usam o mesmo
     fator, entao o personagem nao muda de tamanho entre estados.
  4. Limite: no maior percentual a referencia tem que caber na janela
     do MARVIN. Uma logo muito larga fica um pouco menor que o resto,
     mas na MESMA proporcao em todos os percentuais.
  5. Todas as imagens da skin sao cortadas logo abaixo do ponto mais
     baixo do personagem: os "pes" de qualquer skin ficam na mesma
     linha da tela.

O modo compacto tem regra propria (cabe numa caixa pequena).
"""

import logging
import math
from functools import lru_cache
from pathlib import Path

from PIL import Image

from . import catalogo

logger = logging.getLogger("marvin.skins")

LADO_100 = 150                    # lado do quadro do MARVIN em 100%
PERCENTUAL_MIN, PERCENTUAL_MAX = 60, 120
# Espaco para o desenho na janela do MARVIN (MarvinCompanion.W x H,
# menos as margens usadas pelo desenho e pelo "flutuar").
ESPACO_MAX = (176, 246)

COMPACTO_BASE = (92, 64)          # caixa do modo compacto em 100%

LADO_MAX_FONTE = 640
LIMITE_ALFA = 24

_cache_fontes = {}


# ------------------------------------------------------------------
# Imagens
# ------------------------------------------------------------------

def abrir_imagem(arquivo):
    """
    Abre a imagem uma vez (cache por arquivo + data). Imagens muito
    grandes (ex.: 2000 px) ficam guardadas em ate 640 px, mais do
    que o MARVIN usa (ate ~250 px).
    """
    arquivo = Path(arquivo)
    chave = (str(arquivo), arquivo.stat().st_mtime)

    imagem = _cache_fontes.get(chave)
    if imagem is None:
        with Image.open(arquivo) as original:
            imagem = original.convert("RGBA")
        if max(imagem.size) > LADO_MAX_FONTE:
            fator = LADO_MAX_FONTE / float(max(imagem.size))
            imagem = imagem.resize(
                (max(1, round(imagem.width * fator)), max(1, round(imagem.height * fator))),
                Image.Resampling.LANCZOS,
            )
        if len(_cache_fontes) > 64:
            _cache_fontes.clear()
        _cache_fontes[chave] = imagem

    return imagem


def area_opaca(imagem, limite=LIMITE_ALFA):
    """Caixa (x0, y0, x1, y1) da parte visivel da imagem."""
    return imagem.getchannel("A").point(
        lambda v: 255 if v > limite else 0
    ).getbbox()


def _caixa(arquivo):
    imagem = abrir_imagem(arquivo)
    return area_opaca(imagem) or (0, 0, imagem.width, imagem.height)


# ------------------------------------------------------------------
# Percentual -> tamanho
# ------------------------------------------------------------------

def _percentual(valor, padrao):
    try:
        numero = int(float(valor))
    except (TypeError, ValueError):
        numero = padrao
    return max(PERCENTUAL_MIN, min(PERCENTUAL_MAX, numero))


def lado_do_percentual(percentual):
    """Lado do quadro do MARVIN (px) no percentual."""
    return max(1, int(LADO_100 * _percentual(percentual, 90) / 100))


LADO_MAX = lado_do_percentual(PERCENTUAL_MAX)


# ------------------------------------------------------------------
# Fator-base de cada skin
# ------------------------------------------------------------------

def _assinatura(skin):
    """Muda quando alguma imagem da skin muda (invalida o cache)."""
    partes = [skin.id, str(skin.referencia)]
    for arquivo in skin.todas_as_imagens():
        try:
            partes.append(f"{arquivo}:{arquivo.stat().st_mtime}")
        except OSError:
            partes.append(str(arquivo))
    return "|".join(partes)


@lru_cache(maxsize=1)
def _area_de_referencia_cache(assinatura, referencia, lado_fonte):
    x0, y0, x1, y1 = _caixa(referencia)
    # O MARVIN usa a escala lado/lado_da_fonte (o desenho inteiro
    # vira o quadro). Area visivel dele, em "fracao do quadro":
    return ((x1 - x0) * (y1 - y0)) / float(lado_fonte * lado_fonte)


def area_de_referencia():
    """Fracao do quadro que a parte visivel do MARVIN ocupa (~0,49)."""
    try:
        marvin = catalogo.skin_padrao()
        fonte = abrir_imagem(marvin.referencia)
        return _area_de_referencia_cache(
            _assinatura(marvin), marvin.referencia, max(fonte.size)
        )
    except Exception:
        logger.exception("Nao consegui medir o MARVIN; usando 0,49.")
        return 0.49


@lru_cache(maxsize=32)
def _medidas_cache(assinatura, referencia, normais, area_ref):
    x0, y0, x1, y1 = _caixa(referencia)
    largura, altura = max(1, x1 - x0), max(1, y1 - y0)

    fator = math.sqrt(area_ref / float(largura * altura))
    fator = min(
        fator,
        ESPACO_MAX[0] / float(largura * LADO_MAX),
        ESPACO_MAX[1] / float(altura * LADO_MAX),
    )

    # ponto mais baixo do personagem em todas as imagens normais
    chao = max(_caixa(a)[3] for a in normais) if normais else y1
    return fator, chao


def medidas(skin):
    """
    (fator, chao): fator-base da skin (px na tela por px da imagem,
    em 1 px de "lado") e a linha mais baixa do desenho na imagem.
    """
    normais = tuple(
        a for estado in catalogo.ESTADOS if estado != "compact"
        for a in skin.imagens(estado)
    )
    return _medidas_cache(
        _assinatura(skin), skin.referencia, normais, area_de_referencia()
    )


def escala(skin, percentual):
    """Quantos px na tela por px da imagem, nesse percentual."""
    fator, _chao = medidas(skin)
    return fator * lado_do_percentual(percentual)


# ------------------------------------------------------------------
# Quadros prontos (PIL)
# ------------------------------------------------------------------

def quadro(skin, arquivo, percentual):
    """
    Uma imagem da skin pronta para a tela no modo normal: na escala
    da skin, cortada na linha do chao (os pes ficam embaixo).
    """
    fator, chao = medidas(skin)
    imagem = abrir_imagem(arquivo)

    corte = imagem.crop((0, 0, imagem.width, max(1, min(imagem.height, chao))))
    s = fator * lado_do_percentual(percentual)

    tamanho = (max(1, round(corte.width * s)), max(1, round(corte.height * s)))
    filtro = Image.Resampling.NEAREST if skin.pixel_art else Image.Resampling.LANCZOS
    return corte.resize(tamanho, filtro)


def quadro_parado(skin, percentual):
    """Como a skin aparece parada (previa das Configuracoes)."""
    return quadro(skin, skin.imagens("idle")[0], percentual)


def quadros_compactos(skin, percentual_compacto):
    """
    Imagens do modo compacto: corte comum (todas do mesmo tamanho)
    e cabem na caixa 92x64 x percentual. [] se a skin nao tem.
    """
    arquivos = skin.imagens("compact")
    if not arquivos:
        return []

    imagens = [abrir_imagem(a) for a in arquivos]
    caixas = [c for c in (area_opaca(i) for i in imagens) if c]
    if not caixas:
        return []

    corte = (
        min(c[0] for c in caixas), min(c[1] for c in caixas),
        max(c[2] for c in caixas), max(c[3] for c in caixas),
    )
    largura, altura = corte[2] - corte[0], corte[3] - corte[1]

    escala_compacta = _percentual(percentual_compacto, 85) / 100.0
    max_w = max(1, int(COMPACTO_BASE[0] * escala_compacta))
    max_h = max(1, int(COMPACTO_BASE[1] * escala_compacta))
    s = min(max_w / float(largura), max_h / float(altura))
    tamanho = (max(1, int(largura * s)), max(1, int(altura * s)))

    filtro = Image.Resampling.NEAREST if skin.pixel_art else Image.Resampling.LANCZOS
    return [i.crop(corte).resize(tamanho, filtro) for i in imagens]


def quadros_de_previa(skin):
    """Imagens originais para a previa da troca de skin (PIL)."""
    return [abrir_imagem(a) for a in skin.preview]
