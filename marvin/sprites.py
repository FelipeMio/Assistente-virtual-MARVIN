import json
import logging
import math

from pathlib import Path

from PIL import Image, ImageTk


logger = logging.getLogger(
    "marvin.sprites"
)


# ============================================================
# SKINS
#
# O gato e a skin padrao (assets do projeto). As outras ficam
# so no PC, em %USERPROFILE%\.marvin\skins (nunca no projeto):
#   - uma imagem .png (ex.: logo): a mesma imagem em todos os
#     estados;
#   - uma pasta com a mesma estrutura de assets/marvin
#     (idle/01.png, alert/01.png, compact/01.png...): skin
#     animada completa. Estado que faltar usa o idle.
# Em config.json: "skin" = "gato" ou o nome do arquivo/pasta.
#
# Nome curto opcional (aparece nas Configuracoes, ex.: "Tamanho
# do ..."): %USERPROFILE%\.marvin\skins\nomes.json com
#   {"arquivo.png": "Nome"}
# Sem ele, o nome e o do arquivo sem a extensao.
# ============================================================

PASTA_SKINS = Path.home() / ".marvin" / "skins"
SKIN_PADRAO = "gato"
ASSETS_GATO = Path(__file__).resolve().parent / "assets" / "marvin"


NOME_DO_GATO = "MARVIN"


def _nomes_da_pasta(pasta):
    """Nomes curtos definidos em nomes.json (se existir)."""
    try:
        with open(Path(pasta) / "nomes.json", encoding="utf-8") as f:
            nomes = json.load(f)
    except (OSError, ValueError):
        return {}

    if not isinstance(nomes, dict):
        return {}

    return {
        str(k): str(v).strip()
        for k, v in nomes.items()
        if str(v).strip()
    }


def lista_skins(pasta=None):
    """[(id, nome)] com o gato primeiro e depois as skins da pasta."""
    pasta = Path(pasta) if pasta else PASTA_SKINS
    nomes = _nomes_da_pasta(pasta)
    lista = [(SKIN_PADRAO, f"{NOME_DO_GATO} (gato)")]

    try:
        itens = sorted(pasta.iterdir(), key=lambda a: a.name.lower())
    except OSError:
        itens = []

    for item in itens:
        if item.is_dir() and (item / "idle" / "01.png").exists():
            lista.append((item.name, nomes.get(item.name, item.name)))
        elif item.is_file() and item.suffix.lower() == ".png":
            lista.append((item.name, nomes.get(item.name, item.stem)))

    return lista


def nome_curto_da_skin(skin_id, pasta=None):
    """Nome do que aparece na tela: "MARVIN" (gato) ou o nome da skin."""
    if not skin_id or skin_id == SKIN_PADRAO:
        return NOME_DO_GATO

    for sid, nome in lista_skins(pasta):
        if sid == skin_id:
            return nome

    return NOME_DO_GATO


def skin_configurada(config):
    # "personagem" era o nome antigo da opcao.
    return str(
        config.get("skin") or config.get("personagem") or SKIN_PADRAO
    )


def caminho_da_skin(skin_id, pasta=None):
    """Pasta de assets (skin animada) ou arquivo .png; None = gato."""
    if not skin_id or skin_id == SKIN_PADRAO:
        return None

    caminho = (Path(pasta) if pasta else PASTA_SKINS) / skin_id
    return caminho if caminho.exists() else None


def raiz_da_skin(skin_id, pasta=None):
    """Pasta no formato assets/marvin (gato ou skin animada); None = imagem unica."""
    caminho = caminho_da_skin(skin_id, pasta)

    if caminho is None:
        return ASSETS_GATO

    return caminho if caminho.is_dir() else None


def skin_tem_compacto(skin_id, pasta=None):
    """
    Modo compacto precisa de desenho proprio (compact/01.png).
    Skin de imagem unica (ex.: logo) nao tem.
    """
    raiz = raiz_da_skin(skin_id, pasta)
    return raiz is not None and (raiz / "compact" / "01.png").exists()


_cache_fontes = {}
LADO_MAX_FONTE = 640


def abrir_imagem_da_skin(arquivo):
    """
    Abre a imagem da skin uma vez so (em memoria). Imagens muito
    grandes (ex.: 2000 px) sao guardadas ja reduzidas para 640 px,
    mais que o MARVIN usa (ate 180 px): mudar o tamanho nas
    Configuracoes fica leve e o desenho e o mesmo.
    """
    arquivo = Path(arquivo)
    chave = (str(arquivo), arquivo.stat().st_mtime)

    imagem = _cache_fontes.get(chave)

    if imagem is None:
        with Image.open(arquivo) as original:
            imagem = original.convert("RGBA")

        if max(imagem.size) > LADO_MAX_FONTE:
            imagem = _caber(imagem, LADO_MAX_FONTE, LADO_MAX_FONTE)

        _cache_fontes.clear()
        _cache_fontes[chave] = imagem

    return imagem


def area_opaca(imagem, limite=24):
    """Caixa (x0, y0, x1, y1) da parte visivel da imagem."""
    return imagem.getchannel("A").point(
        lambda v: 255 if v > limite else 0
    ).getbbox()


_referencia_do_gato = None


def referencia_do_gato():
    """
    Quanto do quadro o gato realmente ocupa (sem a margem
    transparente), medido no desenho idle/01.png:
    (area visivel / area do quadro, margem de baixo / lado).

    E a regua de tamanho das skins de imagem: no mesmo percentual,
    a parte visivel da skin ocupa a mesma area que o gato.
    """
    global _referencia_do_gato

    if _referencia_do_gato is None:
        area, base = 0.49, 0.015  # caso o desenho nao abra

        try:
            with Image.open(ASSETS_GATO / "idle" / "01.png") as img:
                gato = img.convert("RGBA")

            caixa = area_opaca(gato)
            if caixa:
                lado_w, lado_h = gato.size
                area = (
                    (caixa[2] - caixa[0]) * (caixa[3] - caixa[1])
                ) / float(lado_w * lado_h)
                base = (lado_h - caixa[3]) / float(lado_h)
        except Exception:
            logger.exception("Nao consegui medir o desenho do gato.")

        _referencia_do_gato = (area, base)

    return _referencia_do_gato


def quadro_imagem_unica(imagem, tamanho):
    """
    A skin de imagem no quadro quadrado do MARVIN (lado `tamanho`,
    o mesmo do gato), apoiada embaixo.

    A margem transparente da imagem e ignorada na medida: a parte
    visivel e ajustada para ocupar a mesma area que o gato ocupa no
    mesmo percentual, sem passar da largura/altura do quadro. Assim
    o mesmo percentual da o mesmo tamanho visual em qualquer skin.
    """
    imagem = imagem.convert("RGBA")

    caixa = area_opaca(imagem)
    visivel = imagem.crop(caixa) if caixa else imagem

    fracao_area, fracao_base = referencia_do_gato()

    base = int(round(fracao_base * tamanho))

    area_alvo = fracao_area * tamanho * tamanho
    escala = math.sqrt(area_alvo / float(visivel.width * visivel.height))
    escala = min(
        escala,
        tamanho / float(visivel.width),
        # altura: o quadro menos a "linha do chao", igual ao gato
        (tamanho - base) / float(visivel.height),
    )

    largura = max(1, int(round(visivel.width * escala)))
    altura = max(1, int(round(visivel.height * escala)))
    figura = visivel.resize((largura, altura), Image.Resampling.LANCZOS)

    topo = max(0, tamanho - base - altura)

    quadro = Image.new("RGBA", (tamanho, tamanho), (0, 0, 0, 0))
    quadro.paste(figura, ((tamanho - largura) // 2, topo), figura)
    return quadro


def imagem_normal_da_skin(skin_id, tamanho, pasta=None):
    """Como a skin aparece no modo normal, no tamanho dado (PIL)."""
    raiz = raiz_da_skin(skin_id, pasta)

    if raiz is None:
        return quadro_imagem_unica(
            abrir_imagem_da_skin(caminho_da_skin(skin_id, pasta)), tamanho,
        )

    with Image.open(raiz / "idle" / "01.png") as img:
        return img.convert("RGBA").resize(
            (tamanho, tamanho), Image.Resampling.NEAREST,
        )


def quadros_de_previa(skin_id, pasta=None):
    """
    Imagens (PIL) para a previa da skin: olho aberto e, se tiver,
    olho fechado. Retorna (quadros, pixel_art).
    """
    caminho = caminho_da_skin(skin_id, pasta)

    if caminho is None:
        raiz, pixel_art = ASSETS_GATO, True
    elif caminho.is_dir():
        raiz, pixel_art = caminho, True
    else:
        with Image.open(caminho) as img:
            return [img.convert("RGBA")], False

    quadros = []
    for nome in ("01.png", "02.png"):
        arquivo = raiz / "idle" / nome
        if arquivo.exists():
            with Image.open(arquivo) as img:
                quadros.append(img.convert("RGBA"))

    return quadros, pixel_art


def preparar_skin(origem, pasta=None, nome=None):
    """
    Copia a imagem para a pasta de skins exatamente como ela e
    (sem recortar nem tirar fundo). So converte para PNG se vier
    em outro formato. Retorna o id (nome do arquivo).
    """
    pasta = Path(pasta) if pasta else PASTA_SKINS
    pasta.mkdir(parents=True, exist_ok=True)

    origem = Path(origem)

    base = "".join(
        c for c in (nome or origem.stem)
        if c.isalnum() or c in " -_"
    ).strip() or "skin"

    destino = pasta / f"{base}.png"
    n = 2
    while destino.exists():
        destino = pasta / f"{base} {n}.png"
        n += 1

    with Image.open(origem) as imagem:
        formato = imagem.format

        if formato == "PNG":
            destino.write_bytes(origem.read_bytes())
        else:
            imagem.save(destino, "PNG")

    return destino.name


def _caber(imagem, largura, altura):
    escala = min(largura / imagem.width, altura / imagem.height)
    tamanho = (
        max(1, int(imagem.width * escala)),
        max(1, int(imagem.height * escala)),
    )
    return imagem.resize(tamanho, Image.Resampling.LANCZOS)


class SpriteLoader:

    def __init__(
        self,
        *,
        config,
        asset_root=None,
    ):
        self.config = config

        self.asset_root = (
            Path(asset_root)
            if asset_root is not None
            else (
                Path(__file__)
                .resolve()
                .parent
                / "assets"
                / "marvin"
            )
        )


    # ========================================================
    # SIZE
    # ========================================================

    def normal_sprite_size(self):
        percentual = int(
            self.config.get(
                "tamanho_normal",
                100,
            )
        )

        percentual = max(
            60,
            min(
                120,
                percentual,
            ),
        )

        return max(
            1,
            int(
                150
                * percentual
                / 100
            ),
        )


    def compact_sprite_scale(self):
        percentual = int(
            self.config.get(
                "tamanho_compacto",
                85,
            )
        )

        percentual = max(
            60,
            min(
                120,
                percentual,
            ),
        )

        return (
            percentual / 100.0
        )


    # ========================================================
    # GENERIC LOADER
    # ========================================================

    def load_frames(
        self,
        subfolder,
        filenames,
        *,
        label,
        missing_label=None,
    ):
        pasta = (
            self.asset_root
            / subfolder
        )

        frames = []


        for filename in filenames:
            arquivo = (
                pasta / filename
            )

            if not arquivo.exists():
                descricao = (
                    missing_label
                    or f"Sprite {label}"
                )

                logger.warning(
                    "%s nao encontrado: %s",
                    descricao,
                    arquivo,
                )

                continue


            imagem = (
                Image.open(
                    arquivo
                )
                .convert("RGBA")
            )


            tamanho = (
                self.normal_sprite_size()
            )


            imagem = imagem.resize(
                (
                    tamanho,
                    tamanho,
                ),
                Image.Resampling.NEAREST,
            )


            frames.append(
                ImageTk.PhotoImage(
                    imagem
                )
            )


        logger.info(
            "%s frame(s) %s carregado(s).",
            len(frames),
            label,
        )


        return frames


    # ========================================================
    # NORMAL SPRITES
    # ========================================================

    def load_idle_frames(self):
        return self.load_frames(
            "idle",
            (
                "01.png",
                "02.png",
            ),
            label="idle",
            missing_label="Sprite",
        )


    def load_alert_frames(self):
        return self.load_frames(
            "alert",
            (
                "01.png",
                "02.png",
            ),
            label="alert",
            missing_label=(
                "Sprite de alerta"
            ),
        )


    def load_waiting_frames(self):
        return self.load_frames(
            "waiting",
            (
                "01.png",
                "02.png",
                "03.png",
            ),
            label="waiting",
            missing_label=(
                "Sprite waiting"
            ),
        )


    def load_reading_frames(self):
        # Usado enquanto o manual esta aberto.
        return self.load_frames(
            "reading",
            (
                "01.png",
                "02.png",
            ),
            label="reading",
            missing_label=(
                "Sprite reading"
            ),
        )


    def load_yawn_frames(self):
        return self.load_frames(
            "yawn",
            (
                "01.png",
                "02.png",
            ),
            label="yawn",
            missing_label=(
                "Sprite yawn"
            ),
        )


    # ========================================================
    # HAPPY
    # ========================================================

    def load_happy_frame(self):
        arquivo = (
            self.asset_root
            / "happy"
            / "01.png"
        )


        if not arquivo.exists():
            logger.warning(
                "Sprite happy nao encontrado: %s",
                arquivo,
            )

            return None


        imagem = (
            Image.open(
                arquivo
            )
            .convert("RGBA")
        )


        tamanho = (
            self.normal_sprite_size()
        )


        imagem = imagem.resize(
            (
                tamanho,
                tamanho,
            ),
            Image.Resampling.NEAREST,
        )


        frame = ImageTk.PhotoImage(
            imagem
        )


        logger.info(
            "Frame happy carregado."
        )


        return frame


    # ========================================================
    # COMPACT
    # ========================================================

    def load_compact_frames(self):
        pasta = (
            self.asset_root
            / "compact"
        )


        arquivos = [
            pasta / "01.png",
            pasta / "02.png",
            pasta / "03.png",
        ]


        imagens = []


        for arquivo in arquivos:

            if not arquivo.exists():
                logger.warning(
                    "Sprite compact nao encontrado: %s",
                    arquivo,
                )

                continue


            imagens.append(
                Image.open(
                    arquivo
                ).convert(
                    "RGBA"
                )
            )


        if not imagens:
            return []


        caixas = []


        for imagem in imagens:
            bbox = (
                imagem
                .getchannel("A")
                .getbbox()
            )

            if bbox:
                caixas.append(
                    bbox
                )


        if not caixas:
            return []


        left = min(
            b[0]
            for b in caixas
        )

        top = min(
            b[1]
            for b in caixas
        )

        right = max(
            b[2]
            for b in caixas
        )

        bottom = max(
            b[3]
            for b in caixas
        )


        crop_box = (
            left,
            top,
            right,
            bottom,
        )


        largura = right - left
        altura = bottom - top


        compact_scale = (
            self.compact_sprite_scale()
        )


        max_w = max(
            1,
            int(
                92
                * compact_scale
            ),
        )

        max_h = max(
            1,
            int(
                64
                * compact_scale
            ),
        )


        escala = min(
            max_w / largura,
            max_h / altura,
        )


        novo_w = max(
            1,
            int(
                largura
                * escala
            ),
        )

        novo_h = max(
            1,
            int(
                altura
                * escala
            ),
        )


        frames = []


        for imagem in imagens:
            imagem = imagem.crop(
                crop_box
            )

            imagem = imagem.resize(
                (
                    novo_w,
                    novo_h,
                ),
                Image.Resampling.NEAREST,
            )


            frames.append(
                ImageTk.PhotoImage(
                    imagem
                )
            )


        logger.info(
            "%s frame(s) compact carregado(s).",
            len(frames),
        )


        return frames


    # ========================================================
    # ALL
    # ========================================================

    def load_imagem_unica(self, arquivo):
        """
        Skin de uma imagem so (ex.: logo): a mesma imagem para
        todos os estados. O MARVIN continua animando (flutuar,
        tremer no alerta) igual.
        """
        # A imagem como ela e (sem recorte), no tamanho escolhido
        # nas Configuracoes, como o quadro do gato.
        quadro = quadro_imagem_unica(
            abrir_imagem_da_skin(arquivo), self.normal_sprite_size(),
        )

        # Parte visivel do quadro: o MARVIN usa para deixar toda
        # essa area "pegavel" com o mouse (nao so os tracos).
        self.area_opaca = area_opaca(quadro)

        normal = ImageTk.PhotoImage(quadro)

        logger.info("Skin carregada: %s", arquivo.name)

        return {
            "idle": [normal],
            "alert": [normal],
            "waiting": [normal],
            "happy": normal,
            # Sem desenho proprio de modo compacto: o modo fica
            # indisponivel nesta skin.
            "compact": [],
            "yawn": [normal],
            "reading": [normal],
        }

    def load_pasta(self, pasta):
        """Skin animada: pasta com a estrutura de assets/marvin."""
        outro = SpriteLoader(config=self.config, asset_root=pasta)
        assets = outro._load_assets()

        idle = assets.get("idle") or []
        if not idle:
            raise FileNotFoundError(pasta / "idle" / "01.png")

        # Estado sem desenho na skin: usa o parado.
        for estado in ("alert", "waiting", "yawn", "reading"):
            if not assets.get(estado):
                assets[estado] = [idle[0]]

        if not assets.get("happy"):
            assets["happy"] = idle[0]

        # Sem pasta compact/: o modo compacto fica indisponivel.
        assets["compact"] = assets.get("compact") or []

        logger.info("Skin carregada: %s", pasta.name)
        return assets

    def load_all(self):
        self.area_opaca = None
        caminho = caminho_da_skin(skin_configurada(self.config))

        if caminho is not None:
            try:
                if caminho.is_dir():
                    return self.load_pasta(caminho)
                return self.load_imagem_unica(caminho)
            except Exception:
                logger.exception("Erro ao carregar a skin; usando o gato.")

        return self._load_assets()

    def _load_assets(self):
        return {
            "idle":
                self.load_idle_frames(),

            "alert":
                self.load_alert_frames(),

            "waiting":
                self.load_waiting_frames(),

            "happy":
                self.load_happy_frame(),

            "compact":
                self.load_compact_frames(),

            "yawn":
                self.load_yawn_frames(),

            "reading":
                self.load_reading_frames(),
        }
