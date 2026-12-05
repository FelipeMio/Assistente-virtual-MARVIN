"""
Carrega a skin em uso para o desenho na tela (PhotoImage do Tk).

Entrega ao SpriteRenderer o mesmo dicionario de sempre:
  idle, yawn, alert, waiting, reading, compact -> listas de quadros
  happy -> um quadro
Estado sem imagem propria usa o parado.
"""

import logging

from PIL import ImageTk

from . import catalogo, escala

logger = logging.getLogger("marvin.skins")


class SpriteLoader:
    def __init__(self, config):
        self.config = config
        # Parte visivel do quadro parado, so para skins de imagem
        # unica (ex.: logo): o MARVIN deixa essa area toda "pegavel".
        self.area_opaca = None
        self.skin = None

    # Tamanhos (usados tambem por quem desenha previas)
    def normal_sprite_size(self):
        return escala.lado_do_percentual(self.config.get("tamanho_normal", 90))

    def compact_sprite_scale(self):
        return escala._percentual(self.config.get("tamanho_compacto", 85), 85) / 100.0

    def _quadros(self, skin, estado, percentual):
        quadros = []
        for arquivo in skin.imagens(estado):
            try:
                quadros.append(
                    ImageTk.PhotoImage(escala.quadro(skin, arquivo, percentual))
                )
            except Exception:
                logger.exception("Skin %s: erro ao abrir %s", skin.id, arquivo)
        return quadros

    def _montar(self, skin):
        pct = self.config.get("tamanho_normal", 90)

        idle = self._quadros(skin, "idle", pct)
        if not idle:
            raise FileNotFoundError(f"Skin {skin.id} sem imagem de idle")

        assets = {"idle": idle}
        for estado in ("yawn", "alert", "waiting", "reading"):
            assets[estado] = self._quadros(skin, estado, pct) or [idle[0]]

        feliz = self._quadros(skin, "happy", pct)
        assets["happy"] = feliz[0] if feliz else idle[0]

        assets["compact"] = [
            ImageTk.PhotoImage(img)
            for img in escala.quadros_compactos(
                skin, self.config.get("tamanho_compacto", 85)
            )
        ]

        self.area_opaca = (
            escala.area_opaca(escala.quadro_parado(skin, pct))
            if skin.imagem_unica else None
        )

        logger.info(
            "Skin carregada: %s (%s quadros, compacto: %s)",
            skin.id,
            sum(len(v) if isinstance(v, list) else 1 for v in assets.values()),
            "sim" if assets["compact"] else "nao",
        )
        return assets

    def load_all(self):
        self.area_opaca = None
        skins = catalogo.todas_as_skins()
        skin = catalogo.skin_em_uso(self.config, skins)

        try:
            self.skin = skin
            return self._montar(skin)
        except Exception:
            logger.exception("Erro ao carregar a skin %s; usando o MARVIN.", skin.id)

        self.skin = catalogo.skin_padrao(skins)
        return self._montar(self.skin)
